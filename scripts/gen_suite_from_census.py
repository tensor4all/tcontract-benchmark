#!/usr/bin/env python3
"""Turn the pinned harness's own census into a frozen timing-v2 suite declaration.

The census is the harness's declaration of the cell grid it covers: `verify` writes one
row per `(regime, family, dtype, order, m, n, k, batch, row, threads)` with a `status`
and a `note`, untimed and at the smallest setting. This script runs that census against
a built harness, folds it into a toolkit suite (one family per corpus case id, the
corpus group as the family group), and refuses to emit anything whose census does not
cover exactly the product the declaration would require a run to measure.

The generated file is committed and then frozen; nothing rebuilds it. Re-running the
script against the same binary emits a byte-identical file, so a diff is a real change
in the corpus or in the harness's census.

The `zqcbench` census is the standard `zqcbench verify` pass over the ZQCBench
seed manifest: the harness prints its registry of every manifest row and writes
the standard timing-v2 census CSV of the same run. Every row of tier 1 is a family
of the measured population; every row of tier 2 is declared in a family group of
its own that no population names, so the suite says it is not run. Every row runs
on the tensors the seed generator makes (the census is all-seeded); the operands
the application recorded are external statistical evidence, which the harness
names in its reports and does not load.

Run it from the campaign root with paths relative to it, as the committed suites' headers
record them, so that the same binary's header is the same on every host:

    python3 scripts/gen_suite_from_census.py \
        --harness tcbench \
        --binary target/tcontract-rev/<rev12>/release/tcbench \
        --revision "$(git -C extern/tcontract-rs-v2 rev-parse HEAD)" \
        --out benchmarks/suites-v2/tcbench.yaml

    python3 scripts/gen_suite_from_census.py \
        --harness zqcbench \
        --binary target/tcontract-rev/<rev12>/release/zqcbench \
        --revision "$(git -C extern/zqcbench-canonical-harness rev-parse HEAD)" \
        --seed-manifest ../tcontract-qcbench-canonical-call/corpus/seed_generator/zqcbench_seed_manifest.json \
        --seed-provenance ../tcontract-qcbench-canonical-call/corpus/seed_generator/zqcbench_seed_provenance.json \
        --seed-corpus ../tcontract-qcbench-canonical-call \
        --seed-corpus-commit "$(git -C ../tcontract-qcbench-canonical-call rev-parse HEAD)" \
        --out benchmarks/suites-v2/zqcbench.yaml

`extern/zqcbench-canonical-harness` is a link, made on the host, to the harness checkout the
binary was built from (`extern/` is not tracked).  The harness owns NO manifest artifact: its
runtime contract is fixed typed Rust (`benchmarks/src/seed/static_corpus.rs`), compiled in.  The
corpus repository alone keeps the manifest and the provenance evidence
(`corpus/seed_generator/{zqcbench_seed_manifest,zqcbench_seed_provenance}.json`), and this script
takes both from `--seed-corpus` at the explicitly pinned `--seed-corpus-commit` -- never from a
floating checkout, never from inside the harness.  It refuses either file whose bytes are not the
pinned commit's (`git show <commit>:...`), a provenance whose schema or `runtime_manifest`
SHA-256 binding does not match the pinned manifest's bytes, or whose rows are not the manifest's;
and it validates the provenance's anchor binding against `corpus/anchor_bundle/index.json` at the
same commit before the suite reports files or bytes.  The static link is checked against the
census itself: every standard `verify` report prints its compiled-in corpus's identity
(`seed corpus : source manifest <digest> from corpus commit <sha>`), and this script requires
every budget's report to agree and to equal the pinned corpus commit and the SHA-256 of the
pinned manifest's bytes (the fingerprint must be the harness's 16-digit prefix of that digest
or the full digest — no other length).
The registry the measured binary prints is runtime-only (`row | tier | A+B+C | sel | here`):
names, tiers and sizes are checked against the manifest, whose numbers this script derives from
each row's equation, index domains and system extents as the corpus's `derive.py` derives them;
scope, recording and calls are read from the pinned corpus provenance for the declaration's blind
spots, not expected in the harness report.  The suite body does not depend on the host: it is
read from those files, so two hosts' censuses of one revision emit one file.

The toolkit must be importable (it is pinned in `requirements.txt`); the declaration
check is the same `campaign_toolkit.timing_evidence.expected_cells` the recorder and the
validator use, not a re-implementation.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import pathlib
import re
import shlex
import subprocess
import sys

import yaml

CENSUS_HEADER = ["regime", "family", "dtype", "order", "m", "n", "k",
                 "batch", "row", "threads", "status", "note"]

# Every suite states the granularity its rows are measured at. The library rows exclude a plan
# built before the clock and record that work per row as `prepare_s`; every other row is one
# call of the reference's own entry point.
GRANULARITY_NOTE = (
    "The library rows time one execution of a plan built before the clock, so a single call also pays "
    "the preparation recorded as `prepare_s` in the run CSV, and the ratio applies when the same "
    "shape and layout recur. The reference rows time one call of their own entry point: `ttgt` has "
    "its offset tables and scratch prepared outside the clock, counted in its `prepare_s`; `tblis` "
    "exposes no prepared contraction, so the analysis it performs per call is inside its time."
)

COMMON = dict(
    dtypes=["f64", "c64"],
    n="1",
    batch="1",
    threads=[1, 4],
    cpu_sets=["4", "4-7"],
    stale_after=20,
    optional_profiles=["zen5-cpu", "zen2-cpu"],
)

HARNESSES = {
    "tcbench": dict(
        suite_id="tcbench",
        regime="tcbench",
        # The suite publishes plan, ttgt and tblis; `packed` is a diagnostic the
        # descriptor does not declare as an engine row, so it stays out of the census.
        rows=["plan", "ttgt", "tblis"],
        # `blas` builds the OpenBLAS-backed `ttgt` engine and `tblis` the external
        # baseline; the suite's `features` is what the recorder exports as
        # `BENCH_FEATURES`, so both have to be named or the harness refuses the row.
        features=["blas", "tblis"],
        optional_profiles=["zen5-cpu", "zen2-cpu", "epyc-9575f"],
        description=(
            "The TCCG 49-case tensor-contraction corpus, measured by `tcbench` out of the pinned "
            "`tcontract-rs` checkout. One family per case id. The declared identity shape is the "
            "numeric sentinel `n = 1`, a size spec rather than a matrix dimension: tcbench resolves "
            "its extents from a tensor-size target with rank-dependent rounding, so the resolved "
            "extents stay in the harness's own report and are not presented as geometry here."
        ),
        invalidated_by=[
            "crates/tcontract-kernel/**",
            "crates/tcontract/**",
            "crates/tcontract-exec/**",
            "benchmarks/benchmarks/tcbench/**",
            "benchmarks/src/**",
            "Cargo.toml",
            "Cargo.lock",
        ],
        workloads=dict(
            name="TCCG tensor-contraction corpus",
            description=(
                "One full tensor contraction per case, drawn from CCSD, CCSD(T), AO-to-MO "
                "integral transformation and tensor-times-matrix workloads. The cases are "
                "rank-3 to rank-6 contractions, so they exercise the packed driver's "
                "scatter path rather than a single matrix geometry."
            ),
            source=(
                "The corpus is defined by `benchmarks/benchmarks/tcbench/corpus.rs` in the "
                "measured revision (`pins/tcontract-rs-v2.rev`), after Springer & Bientinesi, "
                "\"Design of a High-Performance GEMM-like Tensor-Tensor Multiplication\" "
                "(arXiv:1607.00145) and the accompanying HPAC/tccg benchmark set."
            ),
            known_blind_spots=[
                "Every case is a full tensor contraction, not a matrix multiply; the declared "
                "`n` is a tensor-size spec, not a matrix dimension.",
                "Every case has unit batch, so a cost proportional to batch elements is invisible.",
                "`tblis` is an external baseline linked from its own prefix (`TBLIS_ROOT`, see "
                "`docs/v2-layout.md`), not the measured checkout; its revision is recorded through "
                "the campaign TBLIS collector (`scripts/tblis_providers_json.py`).",
                "The harness's census CSV carries no corpus `group` column and no resolved extents, "
                "so the corpus's own group labels and its resolved geometry are not part of this "
                "declaration; they remain facts of the recorded revision's `corpus.rs`.",
                GRANULARITY_NOTE,
            ],
        ),
        engines_doc={
            "plan": dict(
                provider="tprims",
                summary="This library, with its planner choosing the route per case: the packed "
                        "driver, the copy-free faer path, or the elementwise path for an all-batch "
                        "case.",
                identity="the measured tcontract-rs revision in this run's manifest "
                         "(`library.commit`), pinned by `pins/tcontract-rs-v2.rev`",
            ),
            "packed": dict(
                provider="tprims",
                summary="This library with the packed driver forced instead of chosen. A diagnostic "
                        "arm: it shows what the planner's other routes buy or cost on the same inputs.",
                identity="the measured tcontract-rs revision in this run's manifest "
                         "(`library.commit`), pinned by `pins/tcontract-rs-v2.rev`",
            ),
            "ttgt": dict(
                provider="openblas",
                summary="Transpose-transpose-GEMM-transpose against the CBLAS-compatible BLAS the "
                        "harness linked: permute the operands into dense matrices, call GEMM, permute "
                        "the result back. An engine row, not a vendor arm.",
                identity="the OpenBLAS the harness linked, read from the harness's `info` output",
                caveat="The transposition is the naive gather, so this is an upper bound on TTGT's "
                       "cost rather than a tuned HPTT implementation.",
            ),
            "tblis": dict(
                provider="tblis",
                summary="Actual C++ TBLIS through the direct FFI adapter, as the independent "
                        "third-party reference implementation. Pinned by release tag, not by a local "
                        "revision: `benchmarks/scripts/build_tblis.sh` of the measured checkout "
                        "builds it from the tag and writes the PROVENANCE this repository records.",
                identity="TBLIS v2.0-beta2 (the only tagged 2.0; its commit and the bundled BLIS "
                         "revision are recorded per run, from `scripts/tblis_providers_json.py`)",
                caveat="Needs an install prefix (`TBLIS_ROOT`), and TBLIS 2.x builds through CMake, "
                       "so the prefix cannot be made inside a bare checkout. The page repeats the "
                       "tag, commit, bundled BLIS revision and artifact hash the manifest recorded.",
            ),
        },
    ),
    "per-shape": dict(
        suite_id="per-shape",
        regime="per-shape",
        # plan and tblis only, matching the per-shape descriptor (no packed row).
        rows=["plan", "tblis"],
        features=["tblis"],
        optional_profiles=["zen5-cpu", "zen2-cpu", "epyc-9575f"],
        description=(
            "The 21-case per-shape contraction corpus, measured by `lukbench` out of the pinned "
            "`tcontract-rs` checkout. One family per case id. The cases are the shapes, so the "
            "declared identity shape is the numeric sentinel `n = 1`: a multi-step program (the "
            "MPS chain) has no single equivalent matrix shape, and the harness reports the final "
            "step's real extents in its own `case_m`/`case_n`/`case_k` columns. Each case fixes "
            "its own dtype, so the suite declares the whole rectangular f64 x c64 product and the "
            "harness reports the wrong-dtype cells as skipped."
        ),
        invalidated_by=[
            "crates/tcontract-kernel/**",
            "crates/tcontract/**",
            "crates/tcontract-exec/**",
            "benchmarks/benchmarks/lukbench/**",
            "benchmarks/src/**",
            "Cargo.toml",
            "Cargo.lock",
        ],
        workloads=dict(
            name="per-shape contraction set",
            description=(
                "Small and large batched GEMMs, a two-step chain and the steps of a 32-site MPS "
                "chain, at fixed extents. One timed call is the whole program (a chain of pairwise "
                "steps), not one step."
            ),
            source=(
                "The corpus is defined by `benchmarks/benchmarks/lukbench/corpus.rs` in the measured "
                "revision (`pins/tcontract-rs-v2.rev`); it carries the case definitions recorded "
                "from tensor4all/tcontract-rs#61."
            ),
            known_blind_spots=[
                "Each case fixes its own dtype (f64 or c64); the suite declares both, and lukbench's "
                "census reports the wrong-dtype cells as skipped rather than dropping the case.",
                "The declared identity is the numeric sentinel `n = 1`; the final step's real extents "
                "are the harness's own report, not the toolkit's identity.",
                "One size per case: a ratio here says nothing about a neighbouring size, and the set "
                "is not a sweep.",
                "`tblis` is an external baseline linked from its own prefix (`TBLIS_ROOT`, see "
                "`docs/v2-layout.md`), not the measured checkout; its revision is recorded through "
                "the campaign TBLIS collector (`scripts/tblis_providers_json.py`).",
                "The harness's census CSV carries no corpus `group` column, so the corpus's own "
                "group labels and each case's native dtype and final-step extents are not part of "
                "this declaration; they remain facts of the recorded revision's `corpus.rs`.",
                GRANULARITY_NOTE,
            ],
        ),
        engines_doc={
            "plan": dict(
                provider="tprims",
                summary="This library with its planner choosing the route per case.",
                identity="the measured tcontract-rs revision in this run's manifest "
                         "(`library.commit`), pinned by `pins/tcontract-rs-v2.rev`",
            ),
            "packed": dict(
                provider="tprims",
                summary="This library with the packed driver forced. A diagnostic arm: it shows what "
                        "the planner's other routes buy or cost on the same inputs.",
                identity="the measured tcontract-rs revision in this run's manifest "
                         "(`library.commit`), pinned by `pins/tcontract-rs-v2.rev`",
            ),
            "tblis": dict(
                provider="tblis",
                summary="Actual C++ TBLIS through the direct FFI adapter, as the independent "
                        "third-party reference implementation. Pinned by release tag, not by a local "
                        "revision: `benchmarks/scripts/build_tblis.sh` of the measured checkout "
                        "builds it from the tag and writes the PROVENANCE this repository records.",
                identity="TBLIS v2.0-beta2 (the only tagged 2.0; its commit and the bundled BLIS "
                         "revision are recorded per run, from `scripts/tblis_providers_json.py`)",
                caveat="Needs an install prefix (`TBLIS_ROOT`), and TBLIS 2.x builds through CMake, "
                       "so the prefix cannot be made inside a bare checkout. The page repeats the "
                       "tag, commit, bundled BLIS revision and artifact hash the manifest recorded.",
            ),
        },
    ),
    "qcbench": dict(
        suite_id="qcbench",
        regime="qcbench",
        rows=["plan", "tblis"],
        # The TBLIS baseline only: a `blas` build makes the shared verifier run its TTGT
        # arm unconditionally, which is a 2A+2B+3C peak and not this suite's declaration.
        features=["tblis"],
        optional_profiles=["zen5-cpu", "zen2-cpu", "epyc-9575f"],
        description=(
            "The 24-case QC binary-contraction corpus, measured by `qcbench` out of the pinned "
            "`tcontract-rs` checkout. One family per case id, three aspect-ratio classes "
            "(`ov_03`, `ov_10`, `ov_20`), f64 only. The extents are fixed by the harness's "
            "`EXTENTS` and are aspect-ratio classes, not molecules; the declared identity shape "
            "is the numeric sentinel `n = 1`, echoed into the census and not a matrix dimension."
        ),
        invalidated_by=[
            "crates/tcontract-kernel/**",
            "crates/tcontract/**",
            "crates/tcontract-exec/**",
            "benchmarks/benchmarks/qcbench/**",
            "benchmarks/src/**",
            "Cargo.toml",
            "Cargo.lock",
        ],
        workloads=dict(
            name="QC binary-contraction corpus",
            description=(
                "One binary (two-operand) contraction per case, transcribed from nine QC paper "
                "routes at fixed occupied/virtual/auxiliary extents: RCCSD, RCCSD(T), EOM-IP, "
                "EOM-EA, CCSD analytic gradient, RI-HF energy and gradients, TDHF/CIS response "
                "and MO RI-J/K response. The three ratios stand for the cc-pVDZ/cc-pVTZ/cc-pVQZ "
                "rung medians of a 5,239-molecule NAO statistics panel."
            ),
            source=(
                "The corpus is defined by `benchmarks/benchmarks/qcbench/corpus.rs` in the "
                "measured revision (`pins/tcontract-rs-v2.rev`); each case names the paper it "
                "was transcribed from in the corpus README, and the transcription material lives "
                "in the benchmark job's `out/real_corpus/*/CORPUS.md`."
            ),
            known_blind_spots=[
                "One binary contraction per timed call: permutations, denominators and forms with "
                "more than two operands are metadata, never separate timed cases.",
                "Every case is f64 with unit batch; a c64/c128 benchmark is out of scope, and a "
                "cost proportional to batch elements is invisible.",
                "The extents are aspect-ratio classes derived from an 8 GiB whole-binary budget, "
                "not a molecule; the binding case is the (T) o^3 v^3 output and the verify peak "
                "is A+B+2C (a blas build would add the TTGT arm).",
                "`tblis` is an external baseline linked from its own prefix (`TBLIS_ROOT`), not "
                "the measured checkout; its revision is recorded through the campaign TBLIS "
                "collector (`scripts/tblis_providers_json.py`).",
                "The harness's census CSV carries no corpus `group` column, so the ratio classes "
                "are declared by this suite and the resolved extents remain facts of the "
                "measured revision's `corpus.rs`.",
                GRANULARITY_NOTE,
            ],
        ),
        engines_doc={
            "plan": dict(
                provider="tprims",
                summary="This library with its planner choosing the route per case.",
                identity="the measured tcontract-rs revision in this run's manifest "
                         "(`library.commit`), pinned by `pins/tcontract-rs-v2.rev`",
            ),
            "tblis": dict(
                provider="tblis",
                summary="Actual C++ TBLIS through the direct FFI adapter, as the independent "
                        "third-party reference implementation. Pinned by release tag, not by a "
                        "local revision.",
                identity="TBLIS v2.0-beta2 (the only tagged 2.0; its commit and the bundled BLIS "
                         "revision are recorded per run, from `scripts/tblis_providers_json.py`)",
                caveat="Needs an install prefix (`TBLIS_ROOT`), and TBLIS 2.x builds through CMake. "
                       "The page repeats the tag, commit, bundled BLIS revision and artifact hash "
                       "the manifest recorded.",
            ),
        },
    ),
    # The rows of the ZQCBench seed manifest, through the standard `zqcbench run` and
    # `verify` paths. The verify report prints the harness's runtime-only registry of
    # every row of the manifest (`row | tier | A+B+C | sel | here`) and writes the
    # standard timing-v2 census CSV of the requested grid.
    "zqcbench": dict(
        suite_id="zqcbench",
        regime="zqcbench",
        seed=dict(
            command="verify",
            # `verify` exits 3 when a selected call was not run (a row above --max-gib, a
            # row of tier 2): that is the registry saying so, not a failed census.
            incomplete=3,
            # The family group of the tier-2 rows. No population names it, so the declaration
            # keeps every row and a run is never asked to measure one.
            not_run_group="zqcbench-tier-2",
            dtypes=["c64", "f64"],
        ),
        rows=["plan", "tblis"],
        # The TBLIS baseline only, as for the other suites in this directory.
        features=["tblis"],
        optional_profiles=["zen5-cpu", "zen2-cpu", "epyc-9575f", "epyc-7763-hpc2"],
        # Filled from the census: the counts are the harness's, never typed here.
        description=(
            "The {rows} rows of the ZQCBench seed manifest, declared for the standard `run` and "
            "`verify` paths of `zqcbench` out of the pinned `tcontract-rs` checkout: one family per row "
            "(`corpus/case`), at the reference extents the manifest gives it. {tier1} rows of "
            "tier 1 are the measured population (`{group}`). The {tier2} rows of tier 2 are "
            "declared in `{not_run_group}` and named by no population: no host is named for "
            "them, they are not shrunk, and they are not run. A row has one storage type of "
            "its own -- c64, or f64 where every operand of the row is a float64 tensor of an "
            "exactly-real scope -- so the suite declares both dtypes and a cell of the other "
            "is skipped, as `per-shape` declares its f64 x c64 product. The declared identity "
            "shape is the numeric sentinel `n = 1`: the extents are the manifest's and the "
            "harness reports them, so they are not presented as geometry here."
        ),
        invalidated_by=[
            "crates/tcontract-kernel/**",
            "crates/tcontract/**",
            "crates/tcontract-exec/**",
            "benchmarks/benchmarks/zqcbench/**",
            "benchmarks/src/**",
            "Cargo.toml",
            "Cargo.lock",
        ],
        workloads=dict(
            name="ZQCBench seed manifest: binary contractions at reference extents",
            description=(
                "One binary (two-operand) contraction per row -- or, for a realized row of a "
                "periodic CCSD or (T) corpus, one call of it at the k-points the harness names "
                "-- at the reference extents of the corpus's reference systems. Every row runs on "
                "the tensors the seed generator makes from the row's scope tables, as the ZQCBench "
                "seed contract names them; the operands the application recorded are external "
                "statistical evidence the harness reports about and does not load. The suite is "
                "neither uniformly unit-batch nor "
                "uniformly complex: rows carry k-point batches in their operands, and a row "
                "whose operands are all float64 tensors of an exactly-real scope runs in the "
                "real type, end to end."
            ),
            source=(
                "The rows are the corpus's runtime manifest "
                "(`corpus/seed_generator/zqcbench_seed_manifest.json` at the pinned corpus "
                "commit, a development source), compiled into the harness as generated Rust "
                "(`benchmarks/src/seed/static_corpus.rs`); that corpus repository alone "
                "keeps the provenance evidence of each row (scope provenance, recording, "
                "canonical call, the calls the route makes of it), which this generator "
                "reads at the pinned corpus commit and validates against the manifest's "
                "binding, and every standard `verify` report names the compiled-in "
                "corpus's identity (`seed corpus : source manifest … from corpus commit …`), "
                "checked here. What each row is of itself (tier, A+B+C) is the registry "
                "`zqcbench verify` prints in the measured revision "
                "(`row | tier | A+B+C | sel | here`, runtime-only), checked here against the "
                "manifest by deriving every row's size from its equation, index domains and "
                "system extents."
            ),
            known_blind_spots=[],  # written from the census by `seed_blind_spots`
        ),
        engines_doc={
            "plan": dict(
                provider="tprims",
                summary="This library with its planner choosing the route per row.",
                identity="the measured tcontract-rs revision in this run's manifest "
                         "(`library.commit`), pinned by `pins/tcontract-rs-v2.rev`",
            ),
            "tblis": dict(
                provider="tblis",
                summary="Actual C++ TBLIS through the direct FFI adapter, as the independent "
                        "third-party reference implementation. Pinned by release tag, not by a "
                        "local revision.",
                identity="TBLIS v2.0-beta2 (the only tagged 2.0; its commit and the bundled BLIS "
                         "revision are recorded per run, from `scripts/tblis_providers_json.py`)",
                caveat="Needs an install prefix (`TBLIS_ROOT`), and TBLIS 2.x builds through CMake. "
                       "The page repeats the tag, commit, bundled BLIS revision and artifact hash "
                       "the manifest recorded.",
            ),
        },
    ),
}


class Block(str):
    """A string emitted as a YAML block scalar, so generated prose stays readable."""


def block_representer(dumper, data):
    return dumper.represent_scalar("tag:yaml.org,2002:str", str(data), style="|")


yaml.add_representer(Block, block_representer, Dumper=yaml.SafeDumper)


def run_census(binary, harness, thread, args, out_path):
    """Run one untimed `verify` census pass and return the argv used."""
    spec = HARNESSES[harness]
    cmd = [str(binary), "verify",
           "--threads", str(thread),
           "--n", args.n,
           "--batch", args.batch,
           "--dtype", ",".join(args.dtypes),
           "--rows", ",".join(args.rows),
           "--regime", spec["regime"],
           "--census-csv", str(out_path)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        sys.exit(f"ERROR: census failed at {thread}T (exit {proc.returncode})\n"
                 f"{proc.stdout[-2000:]}\n{proc.stderr[-2000:]}")
    if "all comparisons within tolerance" not in proc.stdout:
        sys.exit(f"ERROR: census at {thread}T did not report a clean grid; refusing to emit a "
                 f"suite from an unverified census")
    return cmd


def read_census(path):
    with open(path, newline="") as handle:
        reader = csv.DictReader(handle)
        missing = [c for c in CENSUS_HEADER if c not in (reader.fieldnames or [])]
        if missing:
            sys.exit(f"ERROR: {path}: census is missing the column(s) {missing}; expected at "
                     f"least {CENSUS_HEADER}. The harness's census contract changed.")
        rows = list(reader)
    for row in rows:
        if row["status"] not in ("ok", "skipped"):
            sys.exit(f"ERROR: {path}: census cell {row} has status {row['status']!r}; a suite is "
                     f"generated only from a census whose cells are all ok or skipped")
    return rows


# ---- the seed path's registry (zqcbench) --------------------------------

# What `verify`'s registry says of a row the run did not execute. The first two are
# tier 2: declared, and no host is named for them. The third is a tier-1 row the census
# host did not hold under `--max-gib`: it stays in the measured population.
TIER_2 = ("NOT RUN: tier 2", "NOT RUN: plan only (tier 2)")
ABOVE_CAP = "NOT RUN: above --max-gib"
NO_PLAN = "NOT RUN: no plan"
NOT_RUN = "NOT RUN: "

SEED_SUMMARY = re.compile(
    r"^== (\d+) call\(s\) through the engines, (\d+) engine arm\(s\): (\d+) arm\(s\) disagreed, "
    r"(\d+) engine arm\(s\) did not take a conjugate view, (\d+) selected call\(s\) not run",
    re.M)


def run_seed_census(binary, harness, thread, args, workdir):
    """Run one untimed standard `verify`; return its argv, report and census CSV.

    The report is kept in the workdir (`<suite>-<thread>t.report.txt`) beside the
    timing-v2 census CSV of the same run. A status of `incomplete` (3) is the command
    saying that a selected row was not run -- one above `--max-gib`, or of tier 2 --
    which is what the registry is for; any other status is a failed census.
    """
    spec = HARNESSES[harness]
    stem = workdir / f"{spec['suite_id']}-{thread}t"
    calls_csv = stem.with_name(f"{stem.name}.verify.csv")
    cmd = [str(binary), spec["seed"]["command"],
           "--threads", str(thread),
           "--rows", ",".join(args.rows),
           "--dtype", ",".join(args.dtypes),
           "--max-gib", f"{args.max_gib:g}",
           "--csv", str(calls_csv)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode not in (0, spec["seed"]["incomplete"]):
        sys.exit(f"ERROR: census failed at {thread}T (exit {proc.returncode})\n"
                 f"{proc.stdout[-2000:]}\n{proc.stderr[-2000:]}")
    stem.with_name(f"{stem.name}.report.txt").write_text(proc.stdout)
    return cmd, proc.stdout, calls_csv


def parse_seed_registry(text):
    """The rows of the registry table of one `verify` report, in the harness's order.

    One line per row of the manifest, `row | tier | A+B+C | sel | here` -- the
    runtime-only registry: what a row is of itself (its tier and its derived size),
    not what the corpus's evidence says of it. The registry ends at the line that
    counts the tiers.
    """
    rows, inside = [], False
    for line in text.splitlines():
        if line.startswith("== the manifest:"):
            inside = True
            continue
        if not inside:
            continue
        if line.startswith("tier 1:"):
            break
        if " | " not in line:
            continue
        cells = [cell.strip() for cell in line.split(" | ")]
        if cells[0] == "row":
            continue
        if len(cells) != 5 or cells[1] not in ("1", "2"):
            sys.exit(f"ERROR: a line of the seed registry is not `row | tier | A+B+C | "
                     f"sel | here`: {line!r}. The harness's registry changed; this reader "
                     f"does not know it.")
        rows.append(dict(name=cells[0], tier=int(cells[1]), size=cells[2],
                         selected=cells[3], here=cells[4]))
    if not rows:
        sys.exit("ERROR: the verify report holds no registry of the manifest; refusing "
                 "to emit a suite from it")
    names = [row["name"] for row in rows]
    if len(set(names)) != len(names):
        sys.exit("ERROR: the seed registry lists a row twice")
    return rows


SEED_TIERS = re.compile(
    r"^tier 1: (\d+) row\(s\) runnable here, (\d+) not; tier 2: (\d+) row\(s\) runnable, "
    r"(\d+) not", re.M)


def check_seed_registry(rows, text):
    """The registry's own count of the tiers must agree with its table."""
    found = SEED_TIERS.findall(text)
    if not found:
        sys.exit("ERROR: the verify report does not count its tiers; refusing to emit a "
                 "suite from it")
    run1, not1, run2, not2 = map(int, found[-1])
    table = {tier: [sum(1 for r in rows if r["tier"] == tier and not r["here"].startswith(NOT_RUN)),
                    sum(1 for r in rows if r["tier"] == tier and r["here"].startswith(NOT_RUN))]
             for tier in (1, 2)}
    if table != {1: [run1, not1], 2: [run2, not2]}:
        sys.exit(f"ERROR: the seed registry's table and its tier line disagree: the table has "
                 f"{table}, the line says tier 1 {run1} runnable and {not1} not, tier 2 {run2} "
                 f"and {not2}")


def parse_seed_summary(text):
    """What one `verify` report says went through the engines, as numbers."""
    found = SEED_SUMMARY.findall(text)
    if not found:
        sys.exit("ERROR: the verify report does not say what went through the engines; "
                 "refusing to emit a suite from it")
    calls, arms, disagreed, no_view, not_run = map(int, found[-1])
    return dict(calls=calls, arms=arms, disagreed=disagreed, no_view=no_view,
                not_run=not_run)


def read_calls(path):
    """The standard timing-v2 census CSV of one `verify`."""
    with open(path, newline="") as handle:
        reader = csv.DictReader(handle)
        missing = [c for c in CENSUS_HEADER if c not in (reader.fieldnames or [])]
        if missing:
            sys.exit(f"ERROR: {path}: the verify census is missing the column(s) {missing}. "
                     f"The harness's standard verify CSV changed.")
        rows = list(reader)
    if not rows:
        sys.exit(f"ERROR: {path}: the verify census is empty")
    return rows


def seed_census(harness, args, registries, summaries, calls):
    """Fold the seed registry and the calls' CSVs into census cells and the tier-2 rows.

    A row of tier 1 is a family, with one census cell per `(dtype, engine, thread
    budget)`. The cell of the row's own storage type is `ok` where a call of the row went
    through that engine at that budget, and `skipped` -- with the registry's reason --
    where none did; a cell of the other dtype is `skipped` always, as `lukbench`'s census
    reports a wrong-dtype cell. The identity is the sentinel the other fixed-shape suites
    declare (`m = n = 1`, no `k`, batch 1): the extents are the manifest's.

    A row of tier 2 is returned apart from the cells: it is declared, and no population
    measures it. The registry must say the same of every row at every thread budget, and
    every row it did not execute must be one it names a reason for.
    """
    spec = HARNESSES[harness]
    regime = spec["regime"]
    first = registries[args.threads[0]]
    for thread in args.threads[1:]:
        other = registries[thread]
        if [(r["name"], r["tier"], r["here"]) for r in other] != \
                [(r["name"], r["tier"], r["here"]) for r in first]:
            sys.exit(f"ERROR: the seed registry at {thread}T is not the one at "
                     f"{args.threads[0]}T; refusing to emit a suite from two registries")
    for thread in args.threads:
        if summaries[thread]["disagreed"] or summaries[thread]["no_view"]:
            sys.exit(f"ERROR: at {thread}T {summaries[thread]['disagreed']} engine arm(s) "
                     f"disagreed and {summaries[thread]['no_view']} did not take a conjugate "
                     f"view; refusing to emit a suite from an unverified census")
    tier1 = [r for r in first if r["tier"] == 1]
    tier2 = [r for r in first if r["tier"] == 2]
    if not tier1:
        sys.exit("ERROR: the seed registry has no row of tier 1; nothing to declare")
    for row in tier1:
        if row["here"].startswith(NOT_RUN) and not row["here"].startswith(
                (ABOVE_CAP, NO_PLAN)):
            sys.exit(f"ERROR: {row['name']}: the registry says {row['here']!r}. The census is "
                     f"not a whole statement of the row: the registry names no reason this "
                     f"reader knows for leaving it out.")
    for row in tier2:
        if not row["here"].startswith(TIER_2):
            sys.exit(f"ERROR: {row['name']} is of tier 2 and the registry says {row['here']!r}; "
                     f"a row of tier 2 is declared, never run or shrunk")

    tier1_names = {row["name"] for row in tier1}
    observed = {}
    for thread in args.threads:
        seen = set()
        for cell in calls[thread]:
            identity = tuple(cell.get(key, "") for key in CENSUS_HEADER[:-2])
            if identity in seen:
                sys.exit(f"ERROR: at {thread}T the verify census repeats cell {identity}")
            seen.add(identity)
            if cell["threads"] != str(thread) or cell["regime"] != regime:
                sys.exit(f"ERROR: at {thread}T the verify census holds {cell}")
            if cell["family"] not in tier1_names:
                sys.exit(f"ERROR: at {thread}T the verify census holds {cell['family']!r}, "
                         f"which is not a tier-1 manifest row")
            if cell["row"] not in args.rows or cell["dtype"] not in args.dtypes:
                sys.exit(f"ERROR: at {thread}T the verify census holds undeclared grid cell "
                         f"{identity}")
            if cell["status"] not in ("ok", "skipped"):
                sys.exit(f"ERROR: at {thread}T the verify census cell {identity} has status "
                         f"{cell['status']!r}")
            if (cell["order"], cell["m"], cell["n"], cell["k"], cell["batch"]) != \
                    ("", "1", "1", "", "1"):
                sys.exit(f"ERROR: at {thread}T the verify census cell {identity} does not "
                         f"carry the declared identity shape")
            observed[(cell["family"], cell["dtype"], cell["row"], str(thread))] = cell["status"]
        expected = len(tier1_names) * len(args.dtypes) * len(args.rows)
        if len(seen) != expected:
            sys.exit(f"ERROR: at {thread}T the verify census holds {len(seen)} cells, not the "
                     f"declared {expected}")
    cells = []
    for row in sorted(tier1, key=lambda r: r["name"]):
        own = set()
        runnable = not row["here"].startswith(NOT_RUN)
        for engine in args.rows:
            for thread in args.threads:
                ok_types = [dtype for dtype in args.dtypes
                            if observed[(row["name"], dtype, engine, str(thread))] == "ok"]
                if runnable and len(ok_types) != 1:
                    sys.exit(f"ERROR: {row['name']} at {thread}T through {engine} ran in "
                             f"storage type(s) {ok_types}, not exactly one")
                own.update(ok_types)
        why = ("" if runnable else
               f"{row['here'][len(NOT_RUN):]}; A+B+C {row['size']} at the reference extents")
        if runnable and len(own) != 1:
            sys.exit(f"ERROR: {row['name']} ran in storage type(s) {sorted(own)}, not exactly "
                     f"one")
        for dtype in args.dtypes:
            for engine in args.rows:
                for thread in args.threads:
                    through = observed[(row["name"], dtype, engine, str(thread))] == "ok"
                    if not runnable and through:
                        sys.exit(f"ERROR: {row['name']}: the verify census says it ran, while "
                                 f"the registry says {row['here']!r}")
                    if runnable and dtype in own:
                        status = "ok" if through else "skipped"
                        note = "" if through else (
                            why or "no call of the row went through this engine at this budget")
                    else:
                        status = "skipped"
                        note = (f"not the row's storage type ({', '.join(sorted(own))})"
                                if own else why)
                    cells.append(dict(regime=regime, family=row["name"], dtype=dtype, order="",
                                      m="1", n="1", k="", batch="1", row=engine,
                                      threads=str(thread), status=status, note=note))
    return cells, sorted(tier2, key=lambda r: r["name"])


SEED_MANIFEST_SCHEMA = "zqcbench-seed-manifest/2"
SEED_PROVENANCE_SCHEMA = "zqcbench-seed-provenance/1"
ANCHOR_BUNDLE_SCHEMA = "zqcbench-anchor-bundle-index/1"
# Where the corpus keeps the provenance evidence and the anchor index, relative to
# the corpus repository root (`--seed-corpus`).
MANIFEST_IN_CORPUS = "corpus/seed_generator/zqcbench_seed_manifest.json"
PROVENANCE_IN_CORPUS = "corpus/seed_generator/zqcbench_seed_provenance.json"
ANCHOR_INDEX_IN_CORPUS = "corpus/anchor_bundle/index.json"
COMMIT = re.compile(r"[0-9a-f]{40}")
HEX = re.compile(r"[0-9a-f]+")
# What every standard `verify` report prints of its compiled-in corpus:
# `seed corpus : source manifest <digest or prefix> from corpus commit <sha>`.
SEED_CORPUS_LINE = re.compile(
    r"^seed corpus : source manifest ([0-9a-f]+) from corpus commit ([0-9a-f]{40})\s*$",
    re.M)
BYTES_PER_ELEMENT = 16


def parse_seed_manifest(data, origin):
    """The seed manifest's rows by `corpus/case`, and the extent of every index
    domain, per reference system.

    Schema 2, the runtime contract: a row names its equation, index domains, tier,
    operands and realization, and stores no number; every size and GEMM side is
    derived from the equation, the domains and the system's extents
    (`derive_row_numbers`), as the harness derives them. What the evidence says of a
    row (scope provenance, recording, calls, the anchor record) is the corpus's
    provenance artifact's, read by `read_seed_corpus`, never inferred from fields
    the manifest does not carry.
    """
    if data.get("schema") != SEED_MANIFEST_SCHEMA:
        sys.exit(f"ERROR: {origin}: the manifest is schema {data.get('schema')!r}, not "
                 f"{SEED_MANIFEST_SCHEMA!r}; this reader reads the runtime contract "
                 f"without the evidence, and the evidence from the corpus's provenance "
                 f"artifact")
    rows = data["rows"]
    by_name = {f"{row['corpus']}/{row['case']}": row for row in rows}
    if len(by_name) != len(rows):
        sys.exit(f"ERROR: {origin}: a row is listed twice")
    systems_raw = data["systems"]
    systems = {}
    for system, raw in systems_raw.items():
        extents = raw.get("extents") if isinstance(raw, dict) else None
        if not isinstance(extents, dict):
            sys.exit(f"ERROR: {origin}: system {system} states no extents")
        for domain, extent in extents.items():
            if not isinstance(extent, int) or extent <= 0:
                sys.exit(f"ERROR: {origin}: system {system} domain {domain} has extent "
                         f"{extent!r}, not a positive number")
        systems[system] = extents
    return by_name, systems


def read_seed_manifest(path):
    """A seed-manifest file (of the corpus checkout), parsed and checked."""
    return parse_seed_manifest(json.loads(pathlib.Path(path).read_text()), path)


def pinned_source_bytes(corpus, commit, relpath):
    """A corpus file's bytes at the pinned commit, straight from git objects."""
    run = subprocess.run(["git", "-C", str(corpus), "show", f"{commit}:{relpath}"],
                         capture_output=True, check=False)
    if run.returncode != 0:
        sys.exit(f"ERROR: git -C {corpus} show {commit}:{relpath} "
                 f"failed:\n{run.stderr.decode(errors='replace').strip()}")
    return run.stdout


def read_seed_corpus(args):
    """The corpus's manifest and provenance at the explicitly pinned commit, checked
    every way the pair can be silently mismatched, plus the anchor index the
    provenance binds, and the pinned manifest's SHA-256.

    The harness owns NO manifest artifact: its runtime contract is the generated
    `static_corpus.rs`, compiled in.  The manifest and the provenance are
    development/evidence sources the corpus repository keeps; each file
    `--seed-manifest`/`--seed-provenance` names is refused unless its bytes are
    exactly `git show <commit>:...` of the pinned `--seed-corpus-commit`.  The
    provenance's schema and its `runtime_manifest` SHA-256 binding must be the
    pinned manifest's bytes'; its rows must be the manifest's.  The delta-only
    artifact serializes no coverage; whatever the declaration reports is recomputed
    (`seed_blind_spots`).  Its `anchor_bundle` binds only
    `corpus/anchor_bundle/index.json` (schema and SHA-256), which is read at the
    pinned commit.  Returns (manifest by name, systems, artifact, anchor index,
    pinned manifest SHA-256).
    """
    commit = args.seed_corpus_commit
    corpus = pathlib.Path(args.seed_corpus)
    if not COMMIT.fullmatch(commit or ""):
        sys.exit("ERROR: --seed-corpus-commit takes a full 40-digit commit id of the "
                 "corpus repository; a floating checkout is not accepted")
    if not (corpus / ".git").exists():
        sys.exit(f"ERROR: no corpus repository at {corpus}; --seed-corpus names it")
    manifest_blob = pinned_source_bytes(corpus, commit, MANIFEST_IN_CORPUS)
    provenance_blob = pinned_source_bytes(corpus, commit, PROVENANCE_IN_CORPUS)
    manifest_sha256 = hashlib.sha256(manifest_blob).hexdigest()
    for what, given, blob, relpath in (
            ("manifest", args.seed_manifest, manifest_blob, MANIFEST_IN_CORPUS),
            ("provenance", args.seed_provenance, provenance_blob, PROVENANCE_IN_CORPUS)):
        path = pathlib.Path(given)
        if not path.is_file():
            sys.exit(f"ERROR: --seed-{what} names {path}, which does not exist; the "
                     f"corpus keeps it at {relpath}")
        if path.read_bytes() != blob:
            sys.exit(f"ERROR: {path} is not the {what} of corpus commit {commit}: its "
                     f"bytes differ from `git show {commit}:{relpath}`; pin the commit "
                     f"the file is of")
    by_name, systems = parse_seed_manifest(json.loads(manifest_blob),
                                           f"corpus commit {commit}:{MANIFEST_IN_CORPUS}")
    artifact = json.loads(provenance_blob)
    if artifact.get("schema") != SEED_PROVENANCE_SCHEMA:
        sys.exit(f"ERROR: the provenance of corpus commit {commit} is schema "
                 f"{artifact.get('schema')!r}, not {SEED_PROVENANCE_SCHEMA!r}")
    binding = artifact["runtime_manifest"]
    if binding.get("schema") != SEED_MANIFEST_SCHEMA or binding["sha256"] != manifest_sha256:
        sys.exit(f"ERROR: the provenance of corpus commit {commit} is bound to manifest "
                 f"schema {binding.get('schema')!r} with sha256 {binding['sha256']}, but "
                 f"the pinned manifest bytes hash to {manifest_sha256}: the two files "
                 f"are not of one build")
    rows = artifact["rows"]
    only_artifact = sorted(set(rows) - set(by_name))
    only_manifest = sorted(set(by_name) - set(rows))
    if only_artifact or only_manifest:
        sys.exit(f"ERROR: the provenance artifact and the manifest of corpus commit "
                 f"{commit} do not name the same rows: only in the artifact "
                 f"{only_artifact[:5]}, only in the manifest {only_manifest[:5]}")
    bundle = artifact["anchor_bundle"]
    if sorted(bundle) != ["index", "index_sha256", "schema"]:
        sys.exit(f"ERROR: the provenance artifact of corpus commit {commit}: the anchor "
                 f"binding carries {sorted(bundle)}, not the index, its schema and its "
                 f"SHA-256; this reader reads the delta-only artifact of the corpus "
                 f"that owns the bundle")
    index_path = corpus / ANCHOR_INDEX_IN_CORPUS
    index = json.loads(index_path.read_text())
    if index.get("schema") != bundle["schema"] or index.get("schema") != ANCHOR_BUNDLE_SCHEMA:
        sys.exit(f"ERROR: {index_path} is schema {index.get('schema')!r}, and the artifact "
                 f"binds schema {bundle['schema']!r}: the anchor binding does not hold")
    index_digest = hashlib.sha256(index_path.read_bytes()).hexdigest()
    if index_digest != bundle["index_sha256"]:
        sys.exit(f"ERROR: {index_path} hashes to {index_digest}, not the "
                 f"{bundle['index_sha256']} the provenance artifact binds: the anchor "
                 f"bundle is not the one of corpus commit {commit}")
    return by_name, systems, artifact, index, manifest_sha256


def check_report_identity(reports, commit, manifest_sha256):
    """The static-corpus identity the standard `verify` reports print: every
    budget's report must carry `seed corpus : source manifest <digest> from corpus
    commit <sha>`, all of them the same, the commit exactly the pinned corpus
    commit, and the fingerprint exactly the harness's 16-digit prefix of the pinned
    manifest's SHA-256 or that full 64-digit digest -- no other length (a truncated
    fingerprint of another corpus would name a corpus this run does not measure).
    The shared identity, on success.
    """
    if not reports:
        sys.exit("ERROR: no verify reports to read the static corpus identity from")
    identities = {}
    for thread, text in sorted(reports.items()):
        found = SEED_CORPUS_LINE.findall(text)
        if len(found) != 1:
            sys.exit(f"ERROR: the verify report at {thread}T prints {len(found)} "
                     f"`seed corpus` identity lines (expected exactly one): the binary "
                     f"does not name the corpus it compiles in, so the declaration "
                     f"cannot bind the census to a corpus")
        fingerprint, printed_commit = found[0]
        identities[thread] = (fingerprint, printed_commit)
    distinct = set(identities.values())
    if len(distinct) != 1:
        named = "; ".join(f"{t}T: manifest {fp} of {c}"
                          for t, (fp, c) in sorted(identities.items()))
        sys.exit(f"ERROR: the verify reports name different corpora ({named}); refusing "
                 f"to emit a suite from censuses of two")
    fingerprint, printed_commit = distinct.pop()
    if printed_commit != commit:
        sys.exit(f"ERROR: the binary compiles the corpus of commit {printed_commit}, not "
                 f"the pinned {commit}: the binary and the corpus are not of one "
                 f"revision")
    if not HEX.fullmatch(fingerprint):
        sys.exit(f"ERROR: the binary names the manifest fingerprint {fingerprint!r}, "
                 f"which is not lowercase hex")
    if len(fingerprint) not in (16, len(manifest_sha256)):
        sys.exit(f"ERROR: the binary names the manifest fingerprint {fingerprint} "
                 f"({len(fingerprint)} digits), not the 16-digit prefix the harness "
                 f"prints or a full {len(manifest_sha256)}-digit SHA-256: the identity "
                 f"is not one this reader accepts")
    if not manifest_sha256.startswith(fingerprint):
        sys.exit(f"ERROR: the binary names the manifest fingerprint {fingerprint}, which "
                 f"is not a prefix of the pinned manifest's SHA-256 {manifest_sha256}: "
                 f"the binary and the corpus are not of one manifest")
    return fingerprint, printed_commit


def derive_row_numbers(row, systems):
    """A row's bytes and GEMM sides, derived from its equation, index domains and its
    operands' system's extents: the corpus's `derive.py` is the definition, and the
    harness derives the same numbers at run time from the same fields (a label's role
    is `M` in A and C only, `N` in B and C only, `K` in A and B, `B` in all three,
    `S` in one operand only and on no side; a scalar output is one element)."""
    left, right = row["equation"].split("->")
    a, b = left.split(",")
    c = right or ""
    domains = dict(part.split(":", 1) for part in row["index_domains"].split(","))
    operand = row["operands"].get("A") or {}
    system = (operand.get("tensor") or "").split(":", 1)[0]
    extents = systems.get(system)
    if extents is None:
        sys.exit(f"ERROR: the row {row['corpus']}/{row['case']} names the system "
                 f"{system!r}, which the manifest does not hold")
    extents_by_label = {}
    for part in row["index_domains"].split(","):
        label, domain = part.split(":", 1)
        if domain not in extents:
            sys.exit(f"ERROR: {row['corpus']}/{row['case']}: the domain {domain!r} of "
                     f"label {label} has no extent in the system {system!r}")
        extents_by_label[label] = extents[domain]
    labels = dict.fromkeys(a + b + c)
    if any(label not in extents_by_label for label in labels):
        sys.exit(f"ERROR: {row['corpus']}/{row['case']}: a label of {row['equation']} "
                 f"has no index domain")
    role = {}
    for label in labels:
        in_a, in_b, in_c = (label in a, label in b, label in c)
        count = in_a + in_b + in_c
        role[label] = ("S" if count == 1 else "B" if count == 3
                       else "K" if in_a and in_b else "M" if in_a else "N")

    def elements(indices):
        product = 1
        for label in dict.fromkeys(indices):
            product *= extents_by_label[label]
        return product

    def side(letter):
        product = 1
        for label in labels:
            if role[label] == letter:
                product *= extents_by_label[label]
        return product

    bytes_of = {name: elements(indices) * BYTES_PER_ELEMENT
                for name, indices in zip("abc", (a, b, c))}
    footprint = sum(bytes_of.values())
    return dict(footprint=footprint,
                m=side("M"), n=side("N"), k=side("K"), batch=side("B"))


def harness_size(count):
    """A byte count as the harness's registry prints it (`93.4 GiB`, `557.4 MiB`, `12 B`)."""
    for power, unit in ((5, "PiB"), (4, "TiB"), (3, "GiB"), (2, "MiB")):
        if count >= 1024 ** power:
            return f"{count / 1024 ** power:.1f} {unit}"
    return f"{count} B"


def check_against_manifest(registry, manifest, systems, manifest_path):
    """What the registry says of each row of itself must be what the manifest says.

    The registry is runtime-only (`row | tier | A+B+C | sel | here`): the tier is the
    manifest's, and the size is derived here from the row's equation, index domains
    and system extents (`derive_row_numbers`), as the harness derives the number it
    prints. What the corpus's evidence says of a row -- scope provenance, recording,
    calls -- is not the registry's to say, and is not checked here: it comes from the
    pinned corpus provenance for the declaration's blind spots. The registry is the
    binary's own account of the manifest it compiled in; a difference means the binary
    and the checkout are not of one revision, and nothing is emitted from two.
    """
    printed = {row["name"]: row for row in registry}
    only_printed = sorted(set(printed) - set(manifest))
    only_vendored = sorted(set(manifest) - set(printed))
    if only_printed or only_vendored:
        sys.exit(f"ERROR: the registry `verify` printed and the manifest {manifest_path} do not "
                 f"name the same rows: only printed {only_printed[:5]}, only vendored "
                 f"{only_vendored[:5]}")
    for name, row in sorted(printed.items()):
        vendored = manifest[name]
        derived = derive_row_numbers(vendored, systems)
        said = (row["tier"], row["size"])
        read = (vendored["tier"], harness_size(derived["footprint"]))
        if said != read:
            sys.exit(f"ERROR: {name}: the registry says (tier, A+B+C) {said}; the manifest "
                     f"{manifest_path} derives {read}. The binary and the checkout are not "
                     f"of one revision.")


def seed_blind_spots(harness, tier1, tier2, manifest, provenance, index, numbers):
    """What the declaration must say of the seed rows and its schema has no field for.

    Every figure is recomputed here from the manifest, the pinned corpus provenance
    and the validated anchor index -- the delta-only artifact serializes no coverage,
    and the harness's runtime-only registry prints no scope, recording or calls. None
    of it depends on which rows the census host happened to run: the suite body is the
    same from any host's census. The granularity note is last, where
    `check_suite_declarations.py` reads it.
    """
    spec = HARNESSES[harness]
    group = spec["seed"]["not_run_group"]
    every = tier1 + tier2
    evidence = provenance["rows"]
    # The coverage of the pair, recomputed: rows and tensors by name, the evidence's
    # own words per row, nothing a corpus file summarizes.
    by_recording = {}
    by_provenance = {}
    by_selection = {}
    by_momentum = {}
    for record in evidence.values():
        by_recording[record["recording"]["status"]] = by_recording.get(
            record["recording"]["status"], 0) + 1
        by_provenance[record["scope_provenance"]] = by_provenance.get(
            record["scope_provenance"], 0) + 1
        by_selection[record["canonical_call"]["selection"]] = by_selection.get(
            record["canonical_call"]["selection"], 0) + 1
        by_momentum[record["canonical_call"]["external_momentum"]] = by_momentum.get(
            record["canonical_call"]["external_momentum"], 0) + 1
    retired = sum(len(record.get("retired_sites", [])) for record in evidence.values())
    anchor_rows = sum(1 for record in evidence.values() if record["anchor"]["eligible"])
    anchor_complete = sum(1 for record in evidence.values() if record["anchor"]["available"])
    scopes = sorted(by_provenance)
    if scopes != ["declared", "measured_reference"] and scopes != ["declared"] \
            and scopes != ["measured_reference"]:
        sys.exit(f"ERROR: the corpus provenance names the scope(s) {scopes}, which this "
                 f"reader does not know")
    largest = max(tier1, key=lambda row: size_bytes(row["size"]))
    spots = [
        f"Tier 2 is declared and outside routine L1: {len(tier2)} row(s) are in `{group}`, "
        f"which no population names. Ordinary reference tier-2 rows may run only in an "
        f"explicit `--tiers 2` run without a control, and only where `--max-gib` permits "
        f"and the row is not plan-only; L2 tier-2 control rules are unchanged. No tier-2 "
        f"row is shrunk, nor given other extents, to make it run. Per row, as the corpus "
        f"evidence and the manifest state it:",
    ]
    for row in tier2:
        vendored = manifest[row["name"]]
        record = evidence[row["name"]]
        sides = numbers[row["name"]]
        reason = f"not run: {row['here'][len(NOT_RUN):]}."
        realized = vendored.get("realization") or {}
        if realized.get("reason"):
            reason += f" The manifest: {realized['reason']}."
        spots.append(
            f"`{row['name']}`: A+B+C {row['size']} at the reference extents; {record['calls']} "
            f"call(s) of `{vendored['equation']}` over `{vendored['index_domains']}`, "
            f"{sides['m']} x {sides['n']} x {sides['k']} batch {sides['batch']}; scope "
            f"{record['scope_provenance']}, recording {record['recording']['status']}; {reason}")
    spots.append(
        f"Scope provenance is the evidence's, per row, as the corpus provenance records it: "
        f"{by_provenance.get('measured_reference', 0)} row(s) "
        f"`measured_reference` (every operand tensor of a recorded site was measured at the "
        f"reference extents) and {by_provenance.get('declared', 0)} "
        f"`declared` (the table was carried over from other extents, a related tensor or a "
        f"side file). What the seed generator reproduces for a declared row is a "
        f"description, not a measurement, and no figure of one is to be read as measured.")
    spots.append(
        f"Away from the reference extents, timing is unverified "
        f"(`away_from_reference_extents` is `unverified` for every one of the "
        f"{len(every)} row(s)): every cell of this suite is at the reference extents, and no "
        f"scaled call is a cell.")
    spots.append(
        f"The measured population is the {len(tier1)} row(s) of routine tier 1, which form "
        f"the L1 population, as large as A+B+C {largest['size']} (`{largest['name']}`); the "
        f"{len(tier2)} tier-2 row(s) (big-memory or big-compute) are outside routine L1. "
        f"A row is never shrunk to fit a host: one "
        f"the host does not hold is listed and not run, and a run there is partial by its own "
        f"account.")
    spots.append(
        f"Every row runs on the tensors the seed generator makes from its scope tables at the "
        f"reference extents: the standard `verify` census is all-seeded, and no recorded "
        f"operand is an input of the suite. What is recorded of the rows is external "
        f"statistical evidence the corpus repository keeps: {anchor_rows} row(s) are anchors "
        f"by size ({anchor_complete} with every operand recorded; a bundle of "
        f"{len(index['files'])} files, {harness_size(index['total_bytes'])}, outside git, "
        f"bound by the provenance artifact to the corpus's anchor index at the pinned "
        f"commit, which the harness does not load), and by recording status "
        f"{coverage_text(by_recording)} over the {len(evidence)} row(s).")
    spots.append(
        f"One call per row, as the evidence names it: the canonical call is chosen "
        f"{coverage_text(by_selection)} (a site-less row is a molecular "
        f"row or a whole-array call, named by no recorded site), and its outer momentum, read "
        f"off the recordings, is {coverage_text(by_momentum)}; "
        f"`unknown_fixed_representative` is a call made several times with nothing recorded, "
        f"for which no value is claimed. {retired} retired site(s) are kept "
        f"as audit provenance and are never cells. The PBC outer loops around a row (k-point "
        f"pairs, channels, momentum transfers, the conserving sextuples) belong to the "
        f"application and are not cells: a row's `calls` is what the route makes of it, and "
        f"one call is the cell.")
    spots.append(
        "Standard `zqcbench verify` checks the selected manifest rows and standard "
        "`zqcbench run` times one canonical call per selected row through both engines; "
        "the campaign recorder invokes those commands directly. Every engine arm of a "
        "`run` call writes its output into one buffer of the call's, so the arms share "
        "storage; the suite schema has no per-row field for that, and where a recorded "
        "cell's output was written is what that run's own record says. Experimental "
        "`seed-accept` and `seed-gen` are not normal suite entry points.")
    spots.append(
        "No timing gate has been run on this contract. The timing gate (`seed-gate`) and the "
        "output-placement experiment (`seed-align`) that compared recorded with seeded "
        "operands were removed with the anchor runtime; their reports and summarisers were "
        "made against the anchor/schema-1 contract at tcontract-rs `041bda27…` and do not "
        "cover the schema-2, all-seeded path this suite declares. Earlier smoke and "
        "standard-verify evidence at other harness revisions is tied to those revisions.")
    spots.append(
        "`tblis` is an external baseline linked from its own prefix (`TBLIS_ROOT`), not the "
        "measured checkout; its revision is recorded through the campaign TBLIS collector "
        "(`scripts/tblis_providers_json.py`), and its `config` is the host's: `zen3` on an "
        "AVX2 host and `skx` on an AVX-512 host. Pages of the two are not mixed.")
    spots.append(GRANULARITY_NOTE)
    return spots


def coverage_text(counts):
    """A coverage map (`{kind: rows}`) as prose, in a stable order: `30 exact_reference,
    15 other_extents_only, 25 none`."""
    return ", ".join(f"{count} `{kind}`" for kind, count in sorted(counts.items()))


def size_bytes(size):
    """A registry size (`557.4 MiB`, `93.4 GiB`, `3.0 TiB`, `12 B`) as bytes, for ordering."""
    found = re.fullmatch(r"([\d.]+) ([KMGTP]iB)", size)
    if found:
        return float(found[1]) * 1024 ** ("KMGTP".index(found[2][0]) + 1)
    if re.fullmatch(r"\d+ B", size):
        return float(size[:-2])
    sys.exit(f"ERROR: the seed registry prints a size this reader does not know: {size!r}")


def _cpu_set_for(thread):
    """The declared CPU set for one thread budget, from the repository's current suites."""
    if thread not in COMMON["threads"]:
        sys.exit(f"ERROR: no declared CPU set for a {thread}T budget; add it to COMMON")
    return COMMON["cpu_sets"][COMMON["threads"].index(thread)]


def build_suite(harness, args, rows, tier2=None, blind=None):
    spec = HARNESSES[harness]
    seed = spec.get("seed")
    families = {}
    if seed:
        # A row of tier 1 is a family of the measured population; a row of tier 2 is a
        # family of its own group, which no population names.
        families[spec["regime"]] = {row["family"] for row in rows}
        families[seed["not_run_group"]] = {row["name"] for row in tier2}
        measured_groups = [spec["regime"]]
    else:
        for row in rows:
            # The census CSV of the pinned harness carries no corpus `group` column (its
            # `CensusRow` has one, its `write_csv` does not emit it), so the family group is
            # the suite's own label here. If a future census emits `group`, it is honoured.
            group = row.get("group") or spec["regime"]
            families.setdefault(group, set()).add(row["family"])
        measured_groups = None
    if not families or not any(families.values()):
        sys.exit("ERROR: the census is empty; nothing to declare")
    family_groups = {group: sorted(families[group]) for group in sorted(families)}
    all_families = sorted({f for fams in family_groups.values() for f in fams})
    # Keep the requested dtype order (`[f64, c64]`), which is the order the recorder passes
    # to the harness and the order the declaration is expected to name.
    dtypes = list(dict.fromkeys(args.dtypes))
    seen_dtypes = {row["dtype"] for row in rows}
    if set(dtypes) != seen_dtypes:
        sys.exit(f"ERROR: the census covers dtypes {sorted(seen_dtypes)}, not the declared "
                 f"{dtypes}; refusing to emit a suite with a dtype the census does not cover")
    engines = list(args.rows)
    threads = sorted({int(row["threads"]) for row in rows})
    description = spec["description"]
    workloads = spec["workloads"]
    if seed:
        tier1 = len(family_groups[spec["regime"]])
        description = description.format(
            rows=len(all_families), tier1=tier1, tier2=len(family_groups[seed["not_run_group"]]),
            group=spec["regime"], not_run_group=seed["not_run_group"])
        workloads = dict(workloads, known_blind_spots=blind)
    suite = {
        "schema_version": 1,
        "id": spec["suite_id"],
        "description": Block(description),
        "invalidated_by": spec["invalidated_by"],
        "stale_after": COMMON["stale_after"],
        # No run exists yet, so the cell is optional; the first recorded cell moves it to required.
        "required_profiles": [],
        "optional_profiles": list(spec.get("optional_profiles", COMMON["optional_profiles"])),
        "features": list(spec["features"]),
        "family_groups": family_groups,
        "workloads": {k: Block(v) if isinstance(v, str) else v for k, v in workloads.items()},
        "runs": [
            {
                "threads": threads,
                # The sets are zen5-cpu's; every other profile is pinned by its own thread_rows.
                "cpu_sets": {"zen5-cpu": [_cpu_set_for(t) for t in threads]},
                "dtypes": dtypes,
                "engines": engines,
                "populations": [
                    {
                        "regime": spec["regime"],
                        "groups": measured_groups or sorted(family_groups),
                        "n": [args.n],
                        "batch": [int(args.batch)],
                    }
                ],
            }
        ],
        "engines_doc": spec["engines_doc"],
    }
    return suite, all_families, dtypes, threads


def check_coverage(suite, rows):
    """The census cell set must equal the product the declaration requires.

    The product is the toolkit's own `expected_cells`, computed over the suite being
    emitted, so the generator, the recorder and the validator cannot disagree about what
    the declaration covers.
    """
    from campaign_toolkit import timing_evidence

    spec = suite["runs"][0]
    manifest = {
        "run_spec": {
            "populations": [
                {"regime": p["regime"], "families": sorted(
                    f for g in p["groups"] for f in suite["family_groups"][g]),
                 "n": p["n"], "batch": p["batch"]}
                for p in spec["populations"]
            ],
            "dtypes": spec["dtypes"],
            "engines": spec["engines"],
        },
        "threads": {"counts": spec["threads"]},
    }
    expected = timing_evidence.expected_cells(manifest)
    observed = {timing_evidence.cell(row)[:-1] for row in rows}
    if observed != expected:
        missing = sorted(expected - observed)
        extra = sorted(observed - expected)
        sys.exit("ERROR: the census does not cover the declared product; refusing to emit a suite\n"
                 f"  {len(missing)} declared cell(s) absent from the census, up to 5: {missing[:5]}\n"
                 f"  {len(extra)} census cell(s) not declared, up to 5: {extra[:5]}")
    return expected


def header_comment(harness, args, commands, families, dtypes, family_groups, threads,
                   census=None):
    """The comment above the suite: what ran, and how many of what it found.

    `census` is given for the seed path only: what went through the engines at each thread
    budget, and the tier-1 rows the host did not run. The suite body does not depend on it;
    the header says it so that a diff of two headers is read aright.
    """
    spec = HARNESSES[harness]
    groups = sorted(family_groups)
    lines = [
        "# GENERATED by scripts/gen_suite_from_census.py -- do not edit by hand.",
        f"# Harness: {args.binary} ({harness})   Source revision: {args.revision}",
    ]
    if census is None:
        lines.append("# Census (untimed `verify`, the smallest declared setting):")
    else:
        lines += [
            "# Census (untimed standard `verify`: the harness's registry of every row of "
            "the manifest,",
            f"# and the standard timing-v2 census CSV of the same run; a call above "
            f"--max-gib {args.max_gib:g}",
            "# is listed and not run):",
        ]
    for cmd in commands:
        lines.append(f"#   {shlex.join(cmd)}")
    if census is None:
        lines += [
            f"# Families: {len(families)} (one per case id); groups: {len(groups)} "
            f"({', '.join(groups)}); dtypes: {', '.join(dtypes)}; threads: "
            f"{', '.join(str(t) for t in threads)}.",
            f"# The declared identity shape is the numeric sentinel `n = {args.n}`: see the suite's "
            f"description and blind spots.",
        ]
    else:
        group, held = spec["regime"], spec["seed"]["not_run_group"]
        lines += [
            f"# Provenance: {args.seed_provenance} (corpus commit {args.seed_corpus_commit})"
            f"   Manifest: {args.seed_manifest}",
            f"# Corpus: {args.seed_corpus} at commit {args.seed_corpus_commit}: the corpus "
            f"repository alone keeps the manifest (a development source the harness compiles",
            f"#   into static_corpus.rs rather than vendors), the provenance evidence and "
            f"the anchor bundle; their",
            f"#   bytes were validated against the pinned commit's git objects, and every "
            f"budget's standard",
            f"#   verify named this corpus's static identity (source manifest fingerprint "
            f"and commit),",
            f"#   which was checked, before this suite was written.",
            f"# Rows: {len(families)} of the manifest: {len(family_groups[group])} of tier 1, the "
            f"measured population (`{group}`);",
            f"#   {len(family_groups[held])} of tier 2 (`{held}`): declared, named by no population, "
            f"not run (no host).",
            f"#   dtypes: {', '.join(dtypes)}; threads: {', '.join(str(t) for t in threads)}.",
        ]
        for thread in args.threads:
            got = census["summaries"][thread]
            lines.append(
                f"#   through the engines at {thread}T: {got['calls']} call(s), {got['arms']} "
                f"engine arm(s), {got['disagreed']} disagreed, {got['no_view']} without a "
                f"conjugate view, {got['not_run']} call(s) not run")
        lines += [
            f"#   of tier 1 not run at either budget: {len(census['not_run'])} row(s)"
            + ("" if not census["not_run"] else " -- " + "; ".join(
                f"{r['name']} ({r['here'][len(NOT_RUN):]}, A+B+C {r['size']})"
                for r in census["not_run"])),
            f"# The declared identity shape is the numeric sentinel `n = {args.n}`: the extents "
            f"are the manifest's; see the",
            "# suite's description and blind spots.",
        ]
    lines.append("")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--harness", required=True, choices=sorted(HARNESSES))
    ap.add_argument("--binary", required=True, type=pathlib.Path,
                    help="the built harness binary")
    ap.add_argument("--revision", required=True,
                    help="the measured revision the binary was built from (for the header)")
    ap.add_argument("--out", required=True, type=pathlib.Path,
                    help="the suite YAML to write")
    ap.add_argument("--rows", default=None, help="engine rows, comma separated")
    ap.add_argument("--dtype", dest="dtypes", default=None, help="dtypes, comma separated")
    ap.add_argument("--n", default=COMMON["n"], help="the declared size spec")
    ap.add_argument("--batch", default=COMMON["batch"], help="the declared batch")
    ap.add_argument("--threads", default=None, help="thread budgets, comma separated")
    ap.add_argument("--max-gib", type=float, default=2.0,
                    help="zqcbench: the census run's --max-gib (default: the harness's own, 2)")
    ap.add_argument("--seed-manifest", type=pathlib.Path,
                    help="zqcbench: the corpus's development-source manifest "
                         "(corpus/seed_generator/zqcbench_seed_manifest.json)")
    ap.add_argument("--seed-provenance", type=pathlib.Path,
                    help="zqcbench: the corpus's provenance artifact "
                         "(corpus/seed_generator/zqcbench_seed_provenance.json)")
    ap.add_argument("--seed-corpus", type=pathlib.Path,
                    help="zqcbench: the corpus repository (tcontract-qcbench checkout)")
    ap.add_argument("--seed-corpus-commit", default=None,
                    help="zqcbench: the pinned 40-digit corpus commit the provenance and "
                         "the anchor bundle are read at")
    ap.add_argument("--workdir", default=None, type=pathlib.Path,
                    help="where the temporary census files go (default: target/census/<suite>)")
    args = ap.parse_args(argv)

    spec = HARNESSES[args.harness]
    seed = spec.get("seed")
    if not args.binary.exists():
        sys.exit(f"ERROR: {args.binary} does not exist; build the harness first "
                 f"(scripts/build_for_tprims_rev.sh)")
    args.rows = [r for r in (args.rows.split(",") if args.rows else spec["rows"]) if r]
    args.dtypes = list(dict.fromkeys(
        d for d in (args.dtypes.split(",") if args.dtypes else
                    seed["dtypes"] if seed else COMMON["dtypes"]) if d))
    args.threads = [int(t) for t in (args.threads.split(",") if args.threads else COMMON["threads"])]
    unknown = [r for r in args.rows if r not in spec["rows"]]
    if unknown:
        sys.exit(f"ERROR: {unknown} is not one of this harness's measurable engine rows {spec['rows']}")
    manifest = provenance = index = None
    systems = None
    manifest_sha256 = None
    if seed:
        for option, what in (
                ("--seed-manifest", "the corpus's development-source manifest "
                 "(corpus/seed_generator/zqcbench_seed_manifest.json), which the corpus "
                 "repository alone keeps -- the harness compiles its static corpus in"),
                ("--seed-provenance", "the corpus's provenance artifact "
                 "(corpus/seed_generator/zqcbench_seed_provenance.json), which the corpus "
                 "repository alone keeps"),
                ("--seed-corpus", "the corpus repository the manifest and the provenance "
                 "are read from"),
                ("--seed-corpus-commit", "the pinned 40-digit corpus commit")):
            if not getattr(args, option.replace("--seed-", "seed_").replace("-", "_")):
                sys.exit(f"ERROR: --harness zqcbench needs {option}: {what}")
        # The corpus files are read before any census runs: a manifest or an artifact
        # that is not what the binary compiled in fails the run before a verify is
        # spent.
        manifest, systems, provenance, index, manifest_sha256 = read_seed_corpus(args)

    workdir = args.workdir or pathlib.Path("target/census") / spec["suite_id"]
    workdir.mkdir(parents=True, exist_ok=True)
    commands, rows = [], []
    registries, summaries, calls, tier2 = {}, {}, {}, []
    reports = {}
    for thread in args.threads:
        if seed:
            cmd, report, calls_csv = run_seed_census(args.binary, args.harness, thread, args,
                                                     workdir)
            commands.append(cmd)
            reports[thread] = report
            registries[thread] = parse_seed_registry(report)
            check_seed_registry(registries[thread], report)
            summaries[thread] = parse_seed_summary(report)
            calls[thread] = read_calls(calls_csv)
        else:
            census_path = workdir / f"{spec['suite_id']}-{thread}t.census.csv"
            commands.append(run_census(args.binary, args.harness, thread, args, census_path))
            rows.extend(read_census(census_path))
    census = None
    if seed:
        rows, tier2 = seed_census(args.harness, args, registries, summaries, calls)
        first = registries[args.threads[0]]
        # The static-corpus identity, from the reports themselves: every budget's
        # standard `verify` names the corpus it compiles in, and every budget must
        # name the pinned commit and manifest this suite is declared from.
        fingerprint, _ = check_report_identity(reports, args.seed_corpus_commit,
                                               manifest_sha256)
        check_against_manifest(first, manifest, systems, args.seed_manifest)
        numbers = {name: derive_row_numbers(row, systems) for name, row in manifest.items()}
        blind = seed_blind_spots(args.harness, [r for r in first if r["tier"] == 1], tier2,
                                 manifest, provenance, index, numbers)
        # The folded census, every budget in one file: it is what `read_census` would read
        # for the other harnesses, and what the notes of the cells not run say.
        with open(workdir / f"{spec['suite_id']}.census.csv", "w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=CENSUS_HEADER)
            writer.writeheader()
            writer.writerows(rows)
        census = dict(
            summaries=summaries,
            not_run=[r for r in first if r["tier"] == 1 and r["here"].startswith(NOT_RUN)])

    suite, families, dtypes, threads = build_suite(args.harness, args, rows, tier2,
                                                   blind if seed else None)
    expected = check_coverage(suite, rows)
    text = header_comment(args.harness, args, commands, families, dtypes, suite["family_groups"],
                          threads, census)
    text += yaml.safe_dump(suite, sort_keys=False, default_flow_style=False,
                           allow_unicode=True, width=100)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text)
    print(f"wrote {args.out}: {len(families)} families, {len(suite['family_groups'])} groups, "
          f"{len(dtypes)} dtypes, {len(args.rows)} engines, {len(expected)} declared cells")
    return 0


if __name__ == "__main__":
    sys.exit(main())
