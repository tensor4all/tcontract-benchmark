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
        --seed-manifest extern/zqcbench-canonical-harness/benchmarks/benchmarks/zqcbench/seed/zqcbench_seed_manifest.json \
        --seed-provenance extern/zqcbench-canonical-harness/benchmarks/benchmarks/zqcbench/seed/zqcbench_seed_provenance.json \
        --out benchmarks/suites-v2/zqcbench.yaml

`extern/zqcbench-canonical-harness` is a link, made on the host, to the harness checkout the
binary was built from (`extern/` is not tracked). Its vendored manifest is the runtime contract
the binary compiled in (schema 2: the rows, tensors, systems and the reference mesh), and its
provenance artifact is the evidence the manifest was selected from (scope provenance,
recordings, canonical calls, coverage), bound to the manifest by the manifest's SHA-256. The
generator reads the artifact for what the registry says of a row's scope, recording and
calls, and refuses an artifact that is not the evidence of that manifest. The suite body does
not depend on the host: it is read from those two files, so two hosts' censuses of one
revision emit one file.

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
    # `verify` paths. The verify report prints the harness's registry of every row of the
    # manifest (tier, scope, recording, calls, A+B+C, and what the run did with it) and
    # writes the standard timing-v2 census CSV of the requested grid.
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
                "The rows are `benchmarks/benchmarks/zqcbench/seed/zqcbench_seed_manifest.json` "
                "of the measured revision (`pins/tcontract-rs-v2.rev`), vendored from "
                "`tcontract-qcbench`'s `corpus/seed_generator/` at the commit that package's "
                "README pins, and the evidence of each row (scope provenance, recording, "
                "canonical call, the calls the route makes of it) is the provenance artifact "
                "vendored beside it; what each row is (tier, scope provenance, recording, calls, "
                "A+B+C) is the registry `zqcbench verify` prints in the measured revision, which "
                "the generator checks against both files."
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

    One line per row of the manifest, `row | tier | scope | recording | calls | A+B+C |
    sel | here`; the registry ends at the line that counts the tiers.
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
        if len(cells) != 8 or cells[1] not in ("1", "2"):
            sys.exit(f"ERROR: a line of the seed registry is not `row | tier | scope | "
                     f"recording | calls | A+B+C | sel | here`: {line!r}. The harness's "
                     f"registry changed; this reader does not know it.")
        rows.append(dict(name=cells[0], tier=int(cells[1]), scope=cells[2],
                         recording=cells[3], calls=cells[4], size=cells[5], here=cells[7]))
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


def read_seed_manifest(path):
    """The vendored seed manifest of the measured checkout, its rows by `corpus/case`.

    Schema 2, the runtime contract: a row names its equation, index domains, tier,
    operands, realization and derived numbers; what the evidence says of it (scope
    provenance, recording, calls, the anchor record) is the provenance artifact's,
    read by `read_seed_provenance`, never inferred from fields the manifest no
    longer carries.
    """
    data = json.loads(pathlib.Path(path).read_text())
    if data.get("schema") != SEED_MANIFEST_SCHEMA:
        sys.exit(f"ERROR: {path}: the manifest is schema {data.get('schema')!r}, not "
                 f"{SEED_MANIFEST_SCHEMA!r}; this reader reads the runtime contract "
                 f"without the evidence, and the evidence from the provenance artifact")
    rows = data["rows"]
    by_name = {f"{row['corpus']}/{row['case']}": row for row in rows}
    if len(by_name) != len(rows):
        sys.exit(f"ERROR: {path}: a row is listed twice")
    return by_name


def read_seed_provenance(path, manifest_path, manifest):
    """The vendored provenance artifact of the measured checkout, checked against the
    manifest it is the evidence of.

    The artifact names the runtime manifest's SHA-256 (`runtime_manifest.sha256`):
    the digest of the manifest file's bytes must equal it, or the two files are not
    of one build. Its rows must be the manifest's rows, by name. What it says of a
    row -- its calls, its scope provenance, its recording -- is what the registry
    is checked against; nothing is read from a field the manifest does not carry.
    """
    text = pathlib.Path(path).read_text()
    artifact = json.loads(text)
    if artifact.get("schema") != SEED_PROVENANCE_SCHEMA:
        sys.exit(f"ERROR: {path}: the artifact is schema {artifact.get('schema')!r}, not "
                 f"{SEED_PROVENANCE_SCHEMA!r}")
    binding = artifact["runtime_manifest"]
    digest = hashlib.sha256(pathlib.Path(manifest_path).read_bytes()).hexdigest()
    if binding.get("schema") != SEED_MANIFEST_SCHEMA or binding["sha256"] != digest:
        sys.exit(f"ERROR: {path}: the artifact is bound to manifest schema "
                 f"{binding.get('schema')!r} with sha256 {binding['sha256']}, but {manifest_path} "
                 f"is schema {SEED_MANIFEST_SCHEMA!r} with sha256 {digest}: the two files are "
                 f"not of one build")
    rows = artifact["rows"]
    only_artifact = sorted(set(rows) - set(manifest))
    only_manifest = sorted(set(manifest) - set(rows))
    if only_artifact or only_manifest:
        sys.exit(f"ERROR: the provenance artifact {path} and the manifest {manifest_path} do "
                 f"not name the same rows: only in the artifact {only_artifact[:5]}, only in "
                 f"the manifest {only_manifest[:5]}")
    return artifact


def harness_size(count):
    """A byte count as the harness's registry prints it (`93.4 GiB`, `557.4 MiB`, `12 B`)."""
    for power, unit in ((5, "PiB"), (4, "TiB"), (3, "GiB"), (2, "MiB")):
        if count >= 1024 ** power:
            return f"{count / 1024 ** power:.1f} {unit}"
    return f"{count} B"


def check_against_manifest(registry, manifest, provenance, manifest_path, provenance_path):
    """What the registry says of each row must be what the vendored files say.

    The tier is the manifest's; the size, the calls, the scope and the recording are the
    provenance artifact's, bound to the manifest. (Schema 2 derives a row's numbers at
    run time from its equation and system and stores none; the artifact carries the
    selection's numbers, which the harness checks its derived ones against in
    `seed-accept`, and the registry prints the derived ones.) The registry is the
    binary's own account of the manifest and the artifact it compiled in; a difference
    means the binary and the checkout are not of one revision, and nothing is emitted
    from two.
    """
    printed = {row["name"]: row for row in registry}
    only_printed = sorted(set(printed) - set(manifest))
    only_vendored = sorted(set(manifest) - set(printed))
    if only_printed or only_vendored:
        sys.exit(f"ERROR: the registry `verify` printed and the manifest {manifest_path} do not "
                 f"name the same rows: only printed {only_printed[:5]}, only vendored "
                 f"{only_vendored[:5]}")
    evidence = provenance["rows"]
    for name, row in sorted(printed.items()):
        vendored, record = manifest[name], evidence[name]
        said = (row["tier"], int(row["calls"]), row["size"], row["scope"], row["recording"])
        read = (vendored["tier"], record["calls"], harness_size(record["footprint_bytes"]),
                record["scope_provenance"], record["recording"]["status"])
        if said != read:
            sys.exit(f"ERROR: {name}: the registry says (tier, calls, A+B+C, scope, recording) "
                     f"{said}; the manifest {manifest_path} and the provenance artifact "
                     f"{provenance_path} say {read}. The binary and the files are not of one "
                     f"revision.")


def seed_blind_spots(harness, tier1, tier2, manifest, provenance):
    """What the declaration must say of the seed rows and its schema has no field for.

    Every figure is the registry's, the manifest's or the provenance artifact's; none is
    typed here, and none depends on which rows the census host happened to run: the suite
    body is the same from any host's census. The granularity note is last, where
    `check_suite_declarations.py` reads it.
    """
    spec = HARNESSES[harness]
    group = spec["seed"]["not_run_group"]
    every = tier1 + tier2
    coverage = provenance["coverage"]
    scopes = sorted({row["scope"] for row in every})
    if scopes != ["declared", "measured_reference"] and scopes != ["declared"] \
            and scopes != ["measured_reference"]:
        sys.exit(f"ERROR: the seed registry names the scope(s) {scopes}, which this reader "
                 f"does not know")
    largest = max(tier1, key=lambda row: size_bytes(row["size"]))
    spots = [
        f"Tier 2 is declared and not run: {len(tier2)} row(s) are in `{group}`, which no "
        f"population names. No host is named for them; they are not shrunk, nor given other "
        f"extents, to make them run. Per row, as the harness's registry and the manifest "
        f"state it:",
    ]
    for row in tier2:
        vendored = manifest[row["name"]]
        gemm = provenance["rows"][row["name"]]["gemm"]
        reason = f"not run: {row['here'][len(NOT_RUN):]}."
        realized = vendored.get("realization") or {}
        if realized.get("reason"):
            reason += f" The manifest: {realized['reason']}."
        spots.append(
            f"`{row['name']}`: A+B+C {row['size']} at the reference extents; {row['calls']} "
            f"call(s) of `{vendored['equation']}` over `{vendored['index_domains']}`, "
            f"{gemm['m']} x {gemm['n']} x {gemm['k']} batch {gemm['batch']}; scope "
            f"{row['scope']}, recording {row['recording']}; {reason}")
    spots.append(
        f"Scope provenance is the evidence's, per row, as the provenance artifact records it: "
        f"{sum(row['scope'] == 'measured_reference' for row in every)} row(s) "
        f"`measured_reference` (every operand tensor of a recorded site was measured at the "
        f"reference extents) and {sum(row['scope'] == 'declared' for row in every)} "
        f"`declared` (the table was carried over from other extents, a related tensor or a "
        f"side file). What the seed generator reproduces for a declared row is a "
        f"description, not a measurement, and no figure of one is to be read as measured.")
    spots.append(
        f"Away from the reference extents, timing is unverified "
        f"(`away_from_reference_extents` is `unverified` for every one of the "
        f"{len(every)} row(s)): every cell of this suite is at the reference extents, and no "
        f"scaled call is a cell.")
    spots.append(
        f"The measured population is the {len(tier1)} row(s) of tier 1, as large as A+B+C "
        f"{largest['size']} (`{largest['name']}`). A row is never shrunk to fit a host: one "
        f"the host does not hold is listed and not run, and a run there is partial by its own "
        f"account.")
    anchors = coverage["anchor_rows"]
    complete = coverage["anchor_rows_with_every_operand_real"]
    bundle = provenance["anchor_bundle"]
    spots.append(
        f"Every row runs on the tensors the seed generator makes from its scope tables at the "
        f"reference extents: the standard `verify` census is all-seeded, and no recorded "
        f"operand is an input of the suite. What is recorded of the rows is external "
        f"statistical evidence the corpus repository keeps and the provenance artifact "
        f"summarizes: {anchors} row(s) are anchors by size ({complete} with every operand "
        f"recorded; a bundle of {bundle['files']} files, {harness_size(bundle['total_bytes'])}, "
        f"outside git, which the harness does not load), and by recording status "
        f"{coverage_text(coverage['rows_by_recording'])} over the {coverage['rows']} row(s).")
    spots.append(
        f"One call per row, as the evidence names it: the canonical call is chosen "
        f"{coverage_text(coverage['canonical_call_selection'])} (a site-less row is a molecular "
        f"row or a whole-array call, named by no recorded site), and its outer momentum, read "
        f"off the recordings, is {coverage_text(coverage['canonical_call_external_momentum'])}; "
        f"`unknown_fixed_representative` is a call made several times with nothing recorded, "
        f"for which no value is claimed. {coverage['retired_sites']} retired site(s) are kept "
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
            f"# Provenance: {args.seed_provenance}   Manifest: {args.seed_manifest}",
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
                    help="zqcbench: the vendored seed manifest of the measured checkout")
    ap.add_argument("--seed-provenance", type=pathlib.Path,
                    help="zqcbench: the vendored provenance artifact of the measured checkout")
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
    manifest = provenance = None
    if seed:
        if not args.seed_manifest:
            sys.exit("ERROR: --harness zqcbench needs --seed-manifest: the vendored seed "
                     "manifest of the measured checkout")
        if not args.seed_provenance:
            sys.exit("ERROR: --harness zqcbench needs --seed-provenance: the vendored "
                     "provenance artifact of the measured checkout, the evidence of what the "
                     "registry says of each row")
        # The vendored files are read before any census runs: a manifest or an artifact
        # that is not what the binary compiled in fails the run before a verify is spent.
        manifest = read_seed_manifest(args.seed_manifest)
        provenance = read_seed_provenance(args.seed_provenance, args.seed_manifest, manifest)

    workdir = args.workdir or pathlib.Path("target/census") / spec["suite_id"]
    workdir.mkdir(parents=True, exist_ok=True)
    commands, rows = [], []
    registries, summaries, calls, tier2 = {}, {}, {}, []
    for thread in args.threads:
        if seed:
            cmd, report, calls_csv = run_seed_census(args.binary, args.harness, thread, args,
                                                     workdir)
            commands.append(cmd)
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
        check_against_manifest(first, manifest, provenance, args.seed_manifest,
                               args.seed_provenance)
        blind = seed_blind_spots(args.harness, [r for r in first if r["tier"] == 1], tier2,
                                 manifest, provenance)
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
