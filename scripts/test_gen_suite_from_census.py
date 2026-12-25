#!/usr/bin/env python3
"""Tests of the seed path of `scripts/gen_suite_from_census.py`.

The census is what standard `zqcbench verify` prints and writes: the runtime-only registry
of every row of the ZQCBench seed manifest (`row | tier | A+B+C | sel | here`) plus the
timing-v2 census CSV of the same run. These tests pin the reader against real report lines,
validate the census grid and statuses, and cover the refusals (a registry that differs
between thread budgets, an engine arm that disagreed, a row of tier 1 not run for an unknown
reason, a row of tier 2 that ran, a missing or malformed census cell, a registry whose names,
tiers or sizes are not the manifest's), the pinned corpus provenance (a file that is not the
pinned commit's bytes, an artifact that is not the evidence of the manifest, a README that
pins another corpus commit, an anchor binding that does not hold), the recomputed coverage
and blind spots, and the suite `main` emits from a stand-in harness.

No harness binary is needed. `REAL_*` below are excerpts of the registry the harness printed
(tcontract-rs `c1b22ac0`, the schema-2 contract: every row on the seed generator; the
registry prints only what the row is of itself, and what the evidence says of a row comes
from the corpus's provenance artifact at the pinned commit); everything else is built here,
in the table's own format, with a schema-2 manifest, a provenance artifact bound to it by the
manifest's SHA-256, and a stand-in corpus repository whose git objects hold the artifact and
the anchor index the artifact binds.

Run: python3 -m unittest scripts/test_gen_suite_from_census.py
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import csv
import hashlib
import importlib.util
import io
import json
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def load_generator():
    spec = importlib.util.spec_from_file_location(
        "gen_suite_from_census", ROOT / "scripts" / "gen_suite_from_census.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


gen = load_generator()
HARNESS = "zqcbench"
MEASURED, HELD = gen.HARNESSES[HARNESS]["regime"], gen.HARNESSES[HARNESS]["seed"]["not_run_group"]
COMMIT = "3ef447c1591ba60eec887eed10c4929e03554a04"

# ---- what a real report prints ------------------------------------------------------
# The head of the table and one row of each kind. The harness pads the `here` column, so
# its lines end in spaces; they are kept out of this file's literals (a trailing space in
# source is a `git diff --check` defect), and `test_trailing_spaces_are_tolerated` pins
# that the reader strips every cell. The registry is runtime-only: no scope, no recording,
# no calls -- those are the corpus provenance's, for the blind spots.
REAL_HEAD = """


== the manifest: 70 rows, tier by tier
                                                   row | tier |      A+B+C | sel |                            here
-------------------------------------------------------+------+------------+-----+---------------------------------
                pbc_r_ri_gdf_hf_corpus/exchange.matrix |    1 |   32.2 MiB | yes | seeded at the reference extents
            pbc_r_ri_gdf_hf_corpus/coulomb.aux_density |    1 |  234.2 MiB | yes | seeded at the reference extents
                pbc_r_ri_gdf_hf_corpus/coulomb.matrix |    1 |  234.2 MiB | yes | seeded at the reference extents
"""
REAL_TAIL = """                              pbc_rccsd_corpus/t2.vvvv |    2 |   93.4 GiB |     |     NOT RUN: plan only (tier 2)
                             pbc_rccsd_corpus/energy.w |    1 |   27.4 GiB | yes |        NOT RUN: above --max-gib
                  cd_x2camf_ccsd_t_corpus/T.energy.w_v |    2 |  100.2 TiB |     |                 NOT RUN: tier 2
tier 1: 34 row(s) runnable here, 29 not; tier 2: 0 row(s) runnable, 7 not

== not run here, and why
   tier 2 (7 rows): A+B+C at the reference extents is 93.4 GiB to 100.2 TiB, more than one host of this milestone holds.
"""

REAL_SUMMARY = ("== 34 call(s) through the engines, 76 engine arm(s): 0 arm(s) disagreed, 0 engine arm(s) "
                "did not take a conjugate view, 29 selected call(s) not run")

# ---- a small manifest, in the table's own format ------------------------------------
UNITS = {"KiB": 1, "MiB": 2, "GiB": 3, "TiB": 4}


def bytes_of(size: str) -> int:
    value, unit = size.split()
    return round(float(value) * 1024 ** UNITS[unit])


SEEDED = "seeded at the reference extents"

# Every row has its own system, so its derived footprint is its own: the equation
# `ijab,ijab->` over `i:o,j:o,a:v,b:v` gives A = B = o*o*v*v elements, a scalar output of
# one, and `m = n = batch = 1`, `k = o*o*v*v`. The sizes the tests assert are the derived
# ones (`SIZE`), never typed twice.
ROWS = [
    # name, tier, o, v, calls, what the run did with it
    ("demo1/anchor.c64", 1, 4, 8, 2, SEEDED),
    ("demo2/generated.c64", 1, 5, 9, 1, SEEDED),
    ("demo3/real.f64", 1, 3, 6, 1, SEEDED),
    ("demo4/too.big", 1, 6, 9, 1, "NOT RUN: above --max-gib"),
    ("demo5/t2.plan_only", 2, 7, 10, 27, "NOT RUN: plan only (tier 2)"),
    ("demo6/t2.huge", 2, 8, 11, 1, "NOT RUN: tier 2"),
]
SYSTEMS = {f"demo{i}": {"extents": {"o": o, "v": v}}
           for i, (_, _, o, v, _, _) in enumerate(ROWS, 1)}
OWN = {"demo1/anchor.c64": "c64", "demo2/generated.c64": "c64",
       "demo3/real.f64": "f64", "demo4/too.big": None}
# The third row's registry text, changed to taste by a test.
VIEWS = {"ok": SEEDED,
         "unknown": "NOT RUN: the host would not hold it",
         "ran": SEEDED}


def manifest_raw() -> dict:
    """The manifest the fixtures read, before `read_seed_manifest` checks it."""
    rows = []
    for name, tier, _, _, calls, here in ROWS:
        corpus, _, case = name.partition("/")
        row = {
            "corpus": corpus, "case": case, "tier": tier,
            "equation": "ijab,ijab->", "index_domains": "i:o,j:o,a:v,b:v",
            "operands": {"A": {"tensor": f"{corpus}:a"}, "B": {"tensor": f"{corpus}:b"}},
        }
        if "plan only" in here:
            row["realization"] = {"metadata": [], "reason": "tier 2: stated so that the plan "
                                    "covers it, and never generated, allocated or shrunk",
                                  "sites": []}
        rows.append(row)
    return {"schema": gen.SEED_MANIFEST_SCHEMA, "base_seed_default": 7,
            "systems": SYSTEMS, "rows": rows}


def manifest() -> dict:
    """The vendored manifest's rows by `corpus/case`, and its systems' extents."""
    data = manifest_raw()
    by_name = {f"{row['corpus']}/{row['case']}": row for row in data["rows"]}
    systems = {name: raw["extents"] for name, raw in data["systems"].items()}
    return by_name, systems


def numbers() -> dict:
    """The derived numbers of every fixture row (`gen.derive_row_numbers`)."""
    by_name, systems = manifest()
    return {name: gen.derive_row_numbers(row, systems) for name, row in by_name.items()}


def size_of(name: str) -> str:
    return gen.harness_size(numbers()[name]["footprint"])


SIZE = {name: size_of(name) for name, *_ in ROWS}


# The static-corpus identity the reports print: a 16-digit prefix of the fixture
# corpus manifest's digest, and the corpus commit. `IDENTITY` is set up once the
# fixture corpus exists (`set_identity`); until then the line is absent, which the
# negative tests exercise.
IDENTITY = {"fingerprint": None, "commit": None}


def set_identity(fingerprint: str, commit: str) -> None:
    IDENTITY["fingerprint"] = fingerprint
    IDENTITY["commit"] = commit


def identity_line(fingerprint: str | None = None, commit: str | None = None,
                  absent: bool = False) -> str:
    """The `seed corpus` line, as the report carries it (or not)."""
    if absent:
        return ""
    fp = fingerprint if fingerprint is not None else IDENTITY["fingerprint"]
    c = commit if commit is not None else IDENTITY["commit"]
    if fp is None or c is None:
        return ""
    return f"seed corpus : source manifest {fp} from corpus commit {c}\n"


def report(view: str = "ok", tier2_ran: bool = False, disagreed: int = 0,
           through: int = 4, identity: str | None = None) -> str:
    """A report in the harness's words, from `ROWS`."""
    if identity is None:
        identity = identity_line()
    lines = ["zqcbench: verify", ""]
    if identity:
        lines.append(identity.rstrip("\n"))
    lines += ["", "== the manifest: 6 rows, tier by tier",
             "   row | tier | A+B+C | sel | here",
             "---+---+---+---+---"]
    ran = [0, 0]
    not_run = [0, 0]
    for name, tier, _, _, _, here in ROWS:
        if name == "demo3/real.f64":
            here = VIEWS[view]
        if tier2_ran and tier == 2:
            here = "generated at the reference extents"
        lines.append(f"{name} | {tier} | {SIZE[name]} | "
                     f"{'yes' if tier == 1 else ''} | {here} ")
        (not_run if here.startswith("NOT RUN:") else ran)[tier - 1] += 1
    lines.append(f"tier 1: {ran[0]} row(s) runnable here, {not_run[0]} not; tier 2: "
                 f"{ran[1]} row(s) runnable, {not_run[1]} not")
    lines.append(f"== {through} call(s) through the engines, {through * 2} engine arm(s): "
                 f"{disagreed} arm(s) disagreed, 0 engine arm(s) did not take a conjugate view, "
                 f"29 selected call(s) not run")
    return "\n".join(lines) + "\n"


def calls_csv(threads: int, drop=None, ok_not_run=None) -> str:
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=gen.CENSUS_HEADER)
    writer.writeheader()
    for row in ROWS:
        if row[1] != 1:
            continue
        for dtype in ("c64", "f64"):
            for engine in ("plan", "tblis"):
                identity = (row[0], dtype, engine, str(threads))
                if identity == drop:
                    continue
                own = OWN[row[0]]
                status = "ok" if own == dtype else "skipped"
                note = "" if status == "ok" else (
                    f"not the row's storage type ({own})" if own else "above --max-gib")
                if identity == ok_not_run:
                    status, note = "ok", ""
                writer.writerow(dict(regime=gen.HARNESSES[HARNESS]["regime"], family=row[0],
                                     dtype=dtype, order="", m="1", n="1", k="", batch="1",
                                     row=engine, threads=str(threads), status=status, note=note))
    return out.getvalue()


def anchor_index() -> dict:
    """The corpus's anchor index as the fixture corpus holds it."""
    return {"schema": gen.ANCHOR_BUNDLE_SCHEMA, "name": "zqcbench-seed-v1",
            "files": [{"path": "a.c128"}, {"path": "b.c128"}, {"path": "c.f64"}],
            "total_bytes": 6 << 20, "rows_without_real_operands": []}


def provenance(manifest_sha256: str, index_sha256: str | None = None) -> dict:
    """The corpus's delta-only provenance artifact, bound to the manifest and the index.

    It carries no coverage block, and a row carries no number the runtime derives: what
    it says of a row is its evidence -- the calls, the scope provenance, the recording,
    the canonical call and outer momentum, the anchor record, the retired sites -- and
    the anchor binding names the corpus's anchor index (schema and SHA-256) alone.
    """
    rows = {}
    for name, tier, _, _, calls, _ in ROWS:
        rows[name] = {
            "entry_reason": "dominant", "calls": calls,
            "scope_provenance": "measured_reference" if name in ("demo1/anchor.c64",
                                                                 "demo3/real.f64") else "declared",
            "recording": {"status": {"demo1/anchor.c64": "exact_reference",
                                     "demo2/generated.c64": "none",
                                     "demo3/real.f64": "exact_reference",
                                     "demo4/too.big": "other_extents_only",
                                     "demo5/t2.plan_only": "other_extents_only",
                                     "demo6/t2.huge": "none"}[name], "sites": []},
            "canonical_call": {"site": None if calls == 1 else "k0",
                               "selection": "site_less_holder" if calls == 1 else
                               "sole_recorded_site",
                               "external_momentum": "not_applicable"},
            "retired_sites": [] if name != "demo1/anchor.c64" else [
                {"tag": "k1", "reason": "the lexicographically smaller tag is canonical"}],
            "anchor": {"eligible": name == "demo1/anchor.c64",
                       "available": name == "demo1/anchor.c64"},
            "away_from_reference_extents": "unverified",
        }
    return {
        "schema": gen.SEED_PROVENANCE_SCHEMA,
        "runtime_manifest": {"file": "zqcbench_seed_manifest.json",
                             "schema": gen.SEED_MANIFEST_SCHEMA,
                             "sha256": manifest_sha256},
        "tensors": {f"{system}:a": {"provenance": {"kind": "measured_reference"}}
                    for system in SYSTEMS},
        "rows": rows,
        "anchor_bundle": {"index": "anchor_bundle/index.json",
                          "schema": gen.ANCHOR_BUNDLE_SCHEMA,
                          "index_sha256": index_sha256 or hashlib.sha256(
                              json.dumps(anchor_index()).encode()).hexdigest()},
    }


def git_commit_corpus(corpus: pathlib.Path) -> str:
    """Commit `corpus` (a git repo with its files staged) and return the commit id."""
    def git(*args: str) -> str:
        run = subprocess.run(["git", "-C", str(corpus), "-c", "user.name=t",
                              "-c", "user.email=t@invalid", *args],
                             capture_output=True, text=True, check=True)
        return run.stdout.strip()
    git("add", "-A")
    git("commit", "-q", "--allow-empty", "-m", "the seed package")
    return git("rev-parse", "HEAD")


def make_corpus(base: pathlib.Path, manifest_bytes: bytes, artifact_bytes: bytes,
                index_bytes: bytes) -> tuple[pathlib.Path, str, str]:
    """A stand-in corpus repository: the runtime manifest (development source), the
    provenance artifact and the anchor index at `corpus/...`, committed; return the
    repo, its commit and the manifest digest."""
    corpus = base / f"corpus-repo-{len(list(base.glob('corpus-repo-*'))) if base.exists() else 0}"
    (corpus / "corpus" / "seed_generator").mkdir(parents=True)
    (corpus / "corpus" / "anchor_bundle").mkdir(parents=True)
    (corpus / gen.MANIFEST_IN_CORPUS).write_bytes(manifest_bytes)
    (corpus / gen.PROVENANCE_IN_CORPUS).write_bytes(artifact_bytes)
    (corpus / gen.ANCHOR_INDEX_IN_CORPUS).write_bytes(index_bytes)
    subprocess.run(["git", "-C", str(corpus), "init", "-q"], check=True)
    commit = git_commit_corpus(corpus)
    return corpus, commit, hashlib.sha256(manifest_bytes).hexdigest()


def fold(texts=None, calls=None, threads=(1, 4), rows=None, dtypes=None):
    """`seed_census` on a registry per thread budget and the calls' rows of each."""
    args = argparse.Namespace(threads=list(threads), rows=rows or ["plan", "tblis"],
                              dtypes=dtypes or ["c64", "f64"])
    texts = texts or {t: report() for t in threads}
    calls = calls or {t: [r for r in csv.DictReader(io.StringIO(calls_csv(t)))
                          if r["row"] in args.rows] for t in list(threads)}
    registries = {t: gen.parse_seed_registry(text) for t, text in texts.items()}
    summaries = {t: gen.parse_seed_summary(text) for t, text in texts.items()}
    return gen.seed_census(HARNESS, args, registries, summaries, calls)


def cell(row):
    """A cell's identity without its status and note, as the toolkit keys one."""
    return tuple(row[k] for k in gen.CENSUS_HEADER[:-2])


def exits(test, call, *args, **kwargs):
    with test.assertRaises(SystemExit) as caught:
        call(*args, **kwargs)
    return str(caught.exception)


class RegistryTest(unittest.TestCase):
    def test_real_lines_parse(self):
        rows = gen.parse_seed_registry(REAL_HEAD + REAL_TAIL)
        self.assertEqual([r["name"] for r in rows], [
            "pbc_r_ri_gdf_hf_corpus/exchange.matrix", "pbc_r_ri_gdf_hf_corpus/coulomb.aux_density",
            "pbc_r_ri_gdf_hf_corpus/coulomb.matrix", "pbc_rccsd_corpus/t2.vvvv",
            "pbc_rccsd_corpus/energy.w", "cd_x2camf_ccsd_t_corpus/T.energy.w_v"])
        self.assertEqual([(r["tier"], r["size"]) for r in rows], [
            (1, "32.2 MiB"), (1, "234.2 MiB"), (1, "234.2 MiB"),
            (2, "93.4 GiB"), (1, "27.4 GiB"), (2, "100.2 TiB")])
        self.assertTrue(all(r["here"] == SEEDED for r in rows[:3]))
        # The registry ends at the line that counts the tiers; what follows is not rows.
        self.assertTrue(all(r["here"] for r in rows))
        self.assertEqual(rows[3]["here"], "NOT RUN: plan only (tier 2)")
        self.assertEqual(rows[4]["here"], "NOT RUN: above --max-gib")
        self.assertEqual(rows[5]["here"], "NOT RUN: tier 2")
        # Runtime-only: no scope, recording or calls column to misread as evidence.
        self.assertEqual(sorted(rows[0]), ["here", "name", "selected", "size", "tier"])

    def test_the_tier_line_agrees_with_the_real_table(self):
        rows = gen.parse_seed_registry(REAL_HEAD + REAL_TAIL)
        exits(self, gen.check_seed_registry, rows, REAL_HEAD + REAL_TAIL)
        full = REAL_HEAD + REAL_TAIL.replace("tier 1: 34", "tier 1: 30")
        exits(self, gen.check_seed_registry, gen.parse_seed_registry(full), full)

    def test_trailing_spaces_are_tolerated(self):
        # The harness's table pads its last column: every line ends in spaces.
        padded = "\n".join(line + "  " for line in (REAL_HEAD + REAL_TAIL).splitlines()) + "\n"
        self.assertEqual(gen.parse_seed_registry(padded), gen.parse_seed_registry(REAL_HEAD + REAL_TAIL))
        check = REAL_HEAD + REAL_TAIL
        exits(self, gen.check_seed_registry, gen.parse_seed_registry(padded), padded)

    def test_no_registry_refuses(self):
        self.assertIn("no registry", exits(self, gen.parse_seed_registry, "nothing here\n"))

    def test_another_table_refuses(self):
        other = report().replace(f"| {SIZE['demo1/anchor.c64']} |",
                                 f"| {SIZE['demo1/anchor.c64']} | extra |", 1)
        self.assertIn("does not know it", exits(self, gen.parse_seed_registry, other))
        tier = report().replace("| 1 |", "| 3 |", 1)
        self.assertIn("does not know it", exits(self, gen.parse_seed_registry, tier))

    def test_a_row_twice_refuses(self):
        lines = report().splitlines()
        at = next(i for i, line in enumerate(lines) if line.startswith("demo1/"))
        lines.insert(at, lines[at])
        self.assertIn("twice", exits(self, gen.parse_seed_registry, "\n".join(lines)))

    def test_summary(self):
        self.assertEqual(gen.parse_seed_summary("x\n" + REAL_SUMMARY + "\n"),
                         dict(calls=34, arms=76, disagreed=0, no_view=0, not_run=29))
        self.assertIn("through the engines", exits(self, gen.parse_seed_summary, "== nothing"))

    def test_tier_line_missing_refuses(self):
        text = report()
        bare = "\n".join(line for line in text.splitlines() if not line.startswith("tier 1:"))
        self.assertIn("count its tiers", exits(self, gen.check_seed_registry,
                                              gen.parse_seed_registry(bare), bare))


class DeriveTest(unittest.TestCase):
    def test_the_fixture_rows_derive_the_sizes_the_report_prints(self):
        for name, *_ in ROWS:
            self.assertEqual(SIZE[name], gen.harness_size(numbers()[name]["footprint"]), name)

    def test_sides_follow_the_label_roles(self):
        # `ijab,cd->abcd`: i, j are summed inside A (`S`, on no side); a, b are `M`;
        # c, d are `N`; no label is contracted or batched.
        systems = {"s1": {"o": 2, "v": 3, "w": 4}}
        row = {"corpus": "s1", "case": "x", "equation": "ijab,cd->abcd",
               "index_domains": "i:o,j:o,a:v,b:v,c:w,d:w",
               "operands": {"A": {"tensor": "s1:a"}, "B": {"tensor": "s1:b"}}}
        got = gen.derive_row_numbers(row, systems)
        self.assertEqual(got, dict(footprint=(36 + 16 + 144) * gen.BYTES_PER_ELEMENT,
                                   m=9, n=16, k=1, batch=1))

    def test_a_scalar_output_contracts_every_label(self):
        row = {"corpus": "demo1", "case": "x", "equation": "ijab,ijab->",
               "index_domains": "i:o,j:o,a:v,b:v",
               "operands": {"A": {"tensor": "demo1:a"}, "B": {"tensor": "demo1:b"}}}
        got = gen.derive_row_numbers(row, {"demo1": SYSTEMS["demo1"]["extents"]})
        self.assertEqual((got["m"], got["n"], got["k"], got["batch"]),
                         (1, 1, 4 * 4 * 8 * 8, 1))

    def test_a_label_without_an_extent_refuses(self):
        row = {"corpus": "demo1", "case": "x", "equation": "ij,ij->ij",
               "index_domains": "i:o,j:nowhere",
               "operands": {"A": {"tensor": "demo1:a"}, "B": {"tensor": "demo1:b"}}}
        self.assertIn("has no extent", exits(self, gen.derive_row_numbers, row, SYSTEMS))

    def test_an_unknown_system_refuses(self):
        row = {"corpus": "nowhere", "case": "x", "equation": "i,i->i",
               "index_domains": "i:o",
               "operands": {"A": {"tensor": "nowhere:a"}, "B": {"tensor": "nowhere:b"}}}
        self.assertIn("names the system", exits(self, gen.derive_row_numbers, row, SYSTEMS))


class FoldTest(unittest.TestCase):
    def test_cells(self):
        rows, tier2 = fold()
        self.assertEqual([r["name"] for r in tier2], ["demo5/t2.plan_only", "demo6/t2.huge"])
        by = {}
        for row in rows:
            by.setdefault(row["family"], []).append(row)
        self.assertEqual(sorted(by), ["demo1/anchor.c64", "demo2/generated.c64",
                                      "demo3/real.f64", "demo4/too.big"])
        self.assertEqual(len(rows), 4 * 2 * 2 * 2)
        # The identity is the sentinel: no extents of the row are presented as geometry.
        for row in rows:
            self.assertEqual(cell(row), (MEASURED, row["family"], row["dtype"], "", "1", "1", "",
                                         "1", row["row"], row["threads"]))
        # A row's own storage type ran through both engines at both budgets.
        for row in by["demo1/anchor.c64"]:
            same = row["dtype"] == "c64"
            self.assertEqual((row["status"], row["note"]), ("ok", "") if same else
                             ("skipped", "not the row's storage type (c64)"))
        for row in by["demo3/real.f64"]:
            same = row["dtype"] == "f64"
            self.assertEqual(row["status"], "ok" if same else "skipped")
            if not same:
                self.assertEqual(row["note"], "not the row's storage type (f64)")
        # A row the host did not hold is declared, and every cell says why it did not run.
        for row in by["demo4/too.big"]:
            self.assertEqual(row["status"], "skipped")
            self.assertEqual(row["note"],
                             f"above --max-gib; A+B+C {SIZE['demo4/too.big']} at the reference extents")

    def test_one_engine_only(self):
        rows, _ = fold(rows=["tblis"])
        self.assertEqual({row["row"] for row in rows}, {"tblis"})

    def test_the_registries_must_agree(self):
        texts = {1: report(), 4: report(view="unknown")}
        self.assertIn("is not the one at 1T", exits(self, fold, texts=texts))

    def test_a_disagreement_refuses(self):
        self.assertIn("disagreed", exits(
            self, fold, texts={1: report(disagreed=1), 4: report(disagreed=1)}))

    def test_a_tier1_row_not_run_for_an_unknown_reason_refuses(self):
        self.assertIn("names no reason this reader knows", exits(
            self, fold, texts={1: report(view="unknown"), 4: report(view="unknown")}))

    def test_a_tier2_row_that_ran_refuses(self):
        text = report(tier2_ran=True)
        self.assertIn("is of tier 2", exits(self, fold, texts={1: text, 4: text}))

    def test_a_census_missing_a_declared_cell_refuses(self):
        short = {t: list(csv.DictReader(io.StringIO(
            calls_csv(t, drop=("demo1/anchor.c64", "c64", "plan", str(t)))))) for t in (1, 4)}
        self.assertIn("not the declared", exits(self, fold, calls=short))

    def test_a_row_that_did_not_run_cannot_be_ok(self):
        bad = {t: list(csv.DictReader(io.StringIO(
            calls_csv(t, ok_not_run=("demo4/too.big", "c64", "plan", str(t)))))) for t in (1, 4)}
        self.assertIn("says it ran", exits(self, fold, calls=bad))

    def test_a_runnable_row_must_run_in_one_storage_type(self):
        bad = {t: list(csv.DictReader(io.StringIO(calls_csv(t, ok_not_run=(
            "demo1/anchor.c64", "f64", "plan", str(t)))))) for t in (1, 4)}
        self.assertIn("not exactly one", exits(self, fold, calls=bad))


class CorpusTest(unittest.TestCase):
    """The pinned corpus provenance and the manifest it is evidence of."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.base = pathlib.Path(self.dir.name)
        self.registry = gen.parse_seed_registry(report())
        self.read()

    def read(self, manifest_changes=None, artifact_changes=None, commit=None,
             manifest_file_changes=None, index_changes=None):
        """Rewrite every input and read it as the generator does.

        The manifest (with `manifest_changes`), the artifact (with
        `artifact_changes`) and the index (with `index_changes`) are committed into
        a fresh stand-in corpus at one commit; `manifest_file_changes` rewrites the
        manifest file the arguments name WITHOUT recommitting, so the pinned-bytes
        check fires; `commit` asks for another commit id than the corpus's. A changed
        artifact or manifest is therefore the pinned commit's own bytes, and the
        deeper checks -- binding, rows, anchor -- fire past the pinned-bytes check.
        """
        data = copy.deepcopy(manifest_raw())
        if manifest_changes:
            manifest_changes(data["rows"])
        self.manifest_bytes = (json.dumps(data, indent=1) + "\n").encode()
        digest = hashlib.sha256(self.manifest_bytes).hexdigest()
        artifact = provenance(digest)
        if artifact_changes:
            artifact_changes(artifact)
        index = anchor_index()
        if index_changes:
            index_changes(index)
        self.corpus, self.commit, self.manifest_sha256 = make_corpus(
            self.base, self.manifest_bytes, json.dumps(artifact).encode(),
            json.dumps(index).encode())
        self.manifest_path = self.corpus / gen.MANIFEST_IN_CORPUS
        self.provenance_path = self.corpus / gen.PROVENANCE_IN_CORPUS
        if manifest_file_changes:
            manifest_file_changes(self.manifest_path)
        self.args = argparse.Namespace(seed_corpus=str(self.corpus),
                                       seed_corpus_commit=self.commit,
                                       seed_provenance=self.provenance_path,
                                       seed_manifest=self.manifest_path)
        by_name, systems = gen.read_seed_manifest(self.manifest_path)
        read_args = self.args if commit is None else argparse.Namespace(
            seed_corpus=str(self.corpus), seed_corpus_commit=commit,
            seed_provenance=self.provenance_path, seed_manifest=self.manifest_path)
        return by_name, systems, *gen.read_seed_corpus(read_args)[2:]

    def check(self, registry, by_name, systems):
        gen.check_against_manifest(registry, by_name, systems, self.manifest_path)

    def test_agreeing(self):
        by_name, systems, artifact, index, _msha = self.read()
        self.assertEqual(sorted(artifact["rows"]), sorted(by_name))
        self.assertEqual(index["total_bytes"], 6 << 20)
        self.check(self.registry, by_name, systems)

    def test_a_provenance_that_is_not_the_pinned_commit_s_refuses(self):
        self.read()
        self.provenance_path.write_text("{}")
        self.assertIn("is not the provenance of corpus commit", exits(
            self, gen.read_seed_corpus, self.args))

    def test_a_manifest_that_is_not_the_pinned_commit_s_refuses(self):
        self.read()
        self.manifest_path.write_text("{}")
        self.assertIn("is not the manifest of corpus commit", exits(
            self, gen.read_seed_corpus, self.args))

    def test_a_commit_that_has_no_corpus_files_refuses(self):
        self.read()
        other = argparse.Namespace(seed_corpus=str(self.corpus), seed_corpus_commit="1" * 40,
                                   seed_provenance=self.provenance_path,
                                   seed_manifest=self.manifest_path)
        self.assertIn("failed", exits(self, gen.read_seed_corpus, other))

    def test_an_unpinned_commit_refuses(self):
        self.read()
        for commit in ("", "3ef447c", "z" * 40, None):
            args = argparse.Namespace(seed_corpus=str(self.corpus), seed_corpus_commit=commit,
                                      seed_provenance=self.provenance_path,
                                      seed_manifest=self.manifest_path)
            self.assertIn("40-digit", exits(self, gen.read_seed_corpus, args))

    def test_a_nonpositive_extent_refuses_with_the_origin(self):
        # The manifest is read from the pinned corpus bytes; a malformed extent is
        # named with that origin (`corpus commit <sha>:<path>`), not a stale
        # `{path}` placeholder that would raise NameError.  The zero-extent manifest
        # is committed, so the pinned-bytes check passes and the parse fires.
        data = copy.deepcopy(manifest_raw())
        data["systems"]["demo1"]["extents"]["v"] = 0
        manifest_bytes = (json.dumps(data, indent=1) + "\n").encode()
        artifact = provenance(hashlib.sha256(manifest_bytes).hexdigest())
        corpus, commit, _ = make_corpus(
            self.base, manifest_bytes, json.dumps(artifact).encode(),
            json.dumps(anchor_index()).encode())
        args = argparse.Namespace(seed_corpus=str(corpus), seed_corpus_commit=commit,
                                  seed_provenance=corpus / gen.PROVENANCE_IN_CORPUS,
                                  seed_manifest=corpus / gen.MANIFEST_IN_CORPUS)
        self.assertIn("not a positive number", exits(self, gen.read_seed_corpus, args))

    def test_a_missing_manifest_file_refuses(self):
        self.read()
        args = argparse.Namespace(seed_corpus=str(self.corpus),
                                  seed_corpus_commit=self.commit,
                                  seed_provenance=self.provenance_path,
                                  seed_manifest=self.corpus / "elsewhere.json")
        self.assertIn("does not exist", exits(self, gen.read_seed_corpus, args))

    def test_an_artifact_of_another_manifest_refuses(self):
        for artifact_changes, words in (
                (lambda a: a["runtime_manifest"].__setitem__("sha256", "0" * 64),
                 "not of one build"),
                (lambda a: a["runtime_manifest"].__setitem__("schema",
                 "zqcbench-seed-manifest/1"), "not of one build"),
                (lambda a: a.__setitem__("schema", "zqcbench-seed-provenance/2"),
                 "not 'zqcbench-seed-provenance/1'"),
                (lambda a: a["rows"].pop("demo2/generated.c64"), "do not name the same rows"),
                (lambda a: a["anchor_bundle"].__setitem__("extra", 1), "anchor binding carries")):
            self.assertIn(words, exits(
                self, self.read, artifact_changes=artifact_changes))

    def test_an_anchor_index_of_another_content_refuses(self):
        self.assertIn("is not the one of corpus commit", exits(
            self, self.read,
            index_changes=lambda i: i.__setitem__("total_bytes", 7 << 20)))

    def test_an_anchor_index_of_another_schema_refuses(self):
        self.assertIn("does not hold", exits(
            self, self.read,
            index_changes=lambda i: i.__setitem__("schema", "zqcbench-anchor-bundle-index/2")))

    def test_a_row_set_of_another_manifest_refuses(self):
        self.assertIn("do not name the same rows", exits(
            self, self.read, manifest_changes=lambda rows: rows.pop()))

    def test_the_registry_against_the_manifest(self):
        by_name, systems, *_ = self.read()
        self.check(self.registry, by_name, systems)
        # A registry of another tier or another size is not the binary's own account.
        for line, words in (
                (report().replace(f"demo1/anchor.c64 | 1 |", f"demo1/anchor.c64 | 2 |", 1),
                 "not of one revision"),
                (report().replace(f"| {SIZE['demo1/anchor.c64']} |",
                                  f"| {SIZE['demo2/generated.c64']} |", 1),
                 "not of one revision"),
                (report().replace("demo2/generated.c64", "demo2/other.c64"),
                 "do not name the same rows")):
            self.assertIn(words, exits(
                self, self.check, gen.parse_seed_registry(line), by_name, systems))

    def test_the_evidence_is_not_the_registry_s_to_check(self):
        # What the corpus says of a row -- its scope, its recording, its calls -- is not
        # in the runtime registry: changing it cannot refuse the registry, which checks
        # names, tiers and derived sizes alone.
        by_name, systems, *_ = self.read()
        for artifact_changes in (
                lambda a: a["rows"]["demo1/anchor.c64"].__setitem__("calls", 3),
                lambda a: a["rows"]["demo1/anchor.c64"].__setitem__("scope_provenance",
                                                                    "declared"),
                lambda a: a["rows"]["demo1/anchor.c64"]["recording"].__setitem__(
                    "status", "none")):
            by_name, systems, *_ = self.read(artifact_changes=artifact_changes)
            self.check(self.registry, by_name, systems)


class IdentityTest(unittest.TestCase):
    """The static-corpus identity the reports print, held to the pinned corpus."""

    FP16 = "a" * 16
    SHA = "a" * 16 + "b" * 48
    COMMIT = "3" * 40

    def test_agreeing(self):
        reports = {1: report(identity=identity_line(self.FP16, self.COMMIT)),
                   4: report(identity=identity_line(self.FP16, self.COMMIT))}
        self.assertEqual(gen.check_report_identity(reports, self.COMMIT, self.SHA),
                         (self.FP16, self.COMMIT))

    def test_a_full_fingerprint_is_accepted(self):
        reports = {1: report(identity=identity_line(self.SHA, self.COMMIT)),
                   4: report(identity=identity_line(self.SHA, self.COMMIT))}
        self.assertEqual(gen.check_report_identity(reports, self.COMMIT, self.SHA),
                         (self.SHA, self.COMMIT))

    def test_a_missing_line_refuses(self):
        reports = {1: report(identity=""), 4: report(identity="")}
        self.assertIn("identity lines (expected exactly one)", exits(
            self, gen.check_report_identity, reports, self.COMMIT, self.SHA))

    def test_a_wrong_commit_refuses(self):
        reports = {1: report(identity=identity_line(self.FP16, "4" * 40)),
                   4: report(identity=identity_line(self.FP16, "4" * 40))}
        self.assertIn("not the pinned", exits(
            self, gen.check_report_identity, reports, self.COMMIT, self.SHA))

    def test_a_wrong_fingerprint_of_the_right_length_refuses_on_prefix(self):
        reports = {1: report(identity=identity_line("b" * 16, self.COMMIT)),
                   4: report(identity=identity_line("b" * 16, self.COMMIT))}
        self.assertIn("not a prefix", exits(
            self, gen.check_report_identity, reports, self.COMMIT, self.SHA))

    def test_a_fingerprint_of_another_length_refuses(self):
        for fp in (("a" * 1), ("a" * 15), ("a" * 17), ("a" * 63), ("a" * 65), ("a" * 64 + "b")):
            reports = {1: report(identity=identity_line(fp, self.COMMIT)),
                       4: report(identity=identity_line(fp, self.COMMIT))}
            self.assertIn("not the 16-digit prefix the harness prints", exits(
                self, gen.check_report_identity, reports, self.COMMIT, self.SHA), len(fp))

    def test_a_full_64_digit_fingerprint_is_accepted(self):
        reports = {1: report(identity=identity_line(self.SHA, self.COMMIT)),
                   4: report(identity=identity_line(self.SHA, self.COMMIT))}
        self.assertEqual(gen.check_report_identity(reports, self.COMMIT, self.SHA),
                         (self.SHA, self.COMMIT))

    def test_disagreeing_budgets_refuse(self):
        reports = {1: report(identity=identity_line(self.FP16, self.COMMIT)),
                   4: report(identity=identity_line(self.FP16, "4" * 40))}
        self.assertIn("name different corpora", exits(
            self, gen.check_report_identity, reports, self.COMMIT, self.SHA))

    def test_two_lines_in_one_report_refuse(self):
        doubled = (report(identity=identity_line(self.FP16, self.COMMIT))
                   + identity_line(self.FP16, self.COMMIT))
        reports = {1: doubled, 4: doubled}
        self.assertIn("identity lines (expected exactly one)", exits(
            self, gen.check_report_identity, reports, self.COMMIT, self.SHA))

    def test_no_reports_refuses(self):
        self.assertIn("no verify reports", exits(
            self, gen.check_report_identity, {}, self.COMMIT, self.SHA))


class BlindSpotsTest(unittest.TestCase):
    def setUp(self):
        self.by_name, self.systems = manifest()
        self.artifact = provenance("0" * 64)
        self.index = anchor_index()
        self.numbers = numbers()
        registry = gen.parse_seed_registry(report())
        self.tier1 = [r for r in registry if r["tier"] == 1]
        self.tier2 = [r for r in registry if r["tier"] == 2]

    def blind(self):
        return gen.seed_blind_spots(HARNESS, self.tier1, self.tier2, self.by_name,
                                    self.artifact, self.index, self.numbers)

    def test_blind_spots(self):
        blind = self.blind()
        self.assertEqual(blind[-1], gen.GRANULARITY_NOTE)
        text = "\n".join(blind)
        sides = self.numbers["demo5/t2.plan_only"]
        self.assertIn(f"`demo5/t2.plan_only`: A+B+C {SIZE['demo5/t2.plan_only']} at the reference "
                      f"extents; 27 call(s) of `ijab,ijab->` over `i:o,j:o,a:v,b:v`, "
                      f"{sides['m']} x {sides['n']} x {sides['k']} batch {sides['batch']}", text)
        self.assertIn("scope declared, recording other_extents_only; not run: plan only (tier 2). "
                      "The manifest: tier 2: stated so that the plan covers it, and never "
                      "generated, allocated or shrunk.", text)
        self.assertIn(f"`demo6/t2.huge`: A+B+C {SIZE['demo6/t2.huge']} at the reference extents; "
                      f"1 call(s) of `ijab,ijab->`", text)
        self.assertIn("scope declared, recording none; not run: tier 2.", text)
        self.assertIn("2 row(s) are in `zqcbench-tier-2`, which no population names", text)
        self.assertIn("Ordinary reference tier-2 rows may run only in an explicit `--tiers 2` "
                      "run without a control, and only where `--max-gib` permits and the row "
                      "is not plan-only; L2 tier-2 control rules are unchanged.", text)
        self.assertIn(f"the 4 row(s) of routine tier 1, which form the L1 population, as large "
                      f"as A+B+C {SIZE['demo4/too.big']} (`demo4/too.big`)", text)
        self.assertIn("2 tier-2 row(s) (big-memory or big-compute) are outside routine L1", text)
        self.assertIn("2 row(s) `measured_reference`", text)
        self.assertIn("4 `declared`", text)
        # The census is all-seeded; the recorded operands are external evidence, counted
        # as the recomputed coverage counts them, and the canonical calls and outer
        # momenta are the corpus evidence's.
        self.assertIn("Every row runs on the tensors the seed generator makes", text)
        self.assertIn("the standard `verify` census is all-seeded, and no recorded operand is "
                      "an input of the suite", text)
        self.assertIn("1 row(s) are anchors by size (1 with every operand recorded; a bundle of "
                      "3 files, 6.0 MiB, outside git, bound by the provenance artifact to the "
                      "corpus's anchor index at the pinned commit, which the harness does not "
                      "load)", text)
        self.assertIn("by recording status 2 `exact_reference`, 2 `none`, 2 "
                      "`other_extents_only` over the 6 row(s)", text)
        self.assertIn("the canonical call is chosen 4 `site_less_holder`, 2 `sole_recorded_site`",
                      text)
        self.assertIn("read off the recordings, is 6 `not_applicable`", text)
        self.assertIn("1 retired site(s) are kept as audit provenance", text)
        self.assertNotIn("coverage block", text)
        self.assertIn("No timing gate has been run on this contract", text)
        self.assertIn("`041bda27", text)
        self.assertIn("writes its output into one buffer of the call's", text)

    def test_an_unknown_scope_refuses(self):
        self.artifact["rows"]["demo2/generated.c64"]["scope_provenance"] = "guessed"
        self.assertIn("scope(s) ['declared', 'guessed', 'measured_reference']", exits(
            self, self.blind))


class SuiteTest(unittest.TestCase):
    def setUp(self):
        self.by_name, self.systems = manifest()
        self.artifact = provenance("0" * 64)
        self.index = anchor_index()
        self.numbers = numbers()
        self.args = argparse.Namespace(threads=[1, 4], rows=["plan", "tblis"], dtypes=["c64", "f64"],
                                       n="1", batch="1")
        self.rows, self.tier2 = fold()
        registry = gen.parse_seed_registry(report())
        self.blind = gen.seed_blind_spots(
            HARNESS, [r for r in registry if r["tier"] == 1], self.tier2, self.by_name,
            self.artifact, self.index, self.numbers)

    def test_build(self):
        suite, families, dtypes, threads = gen.build_suite(HARNESS, self.args, self.rows, self.tier2,
                                                           self.blind)
        self.assertEqual((len(families), dtypes, threads), (6, ["c64", "f64"], [1, 4]))
        self.assertEqual(sorted(suite["family_groups"]), [MEASURED, HELD])
        self.assertEqual(suite["family_groups"][HELD], ["demo5/t2.plan_only", "demo6/t2.huge"])
        self.assertEqual([p["groups"] for p in suite["runs"][0]["populations"]], [[MEASURED]])
        self.assertEqual(suite["runs"][0]["populations"][0], {
            "regime": MEASURED, "groups": [MEASURED], "n": ["1"], "batch": [1]})
        self.assertIn("The 6 rows of the ZQCBench seed manifest", suite["description"])
        self.assertIn("4 rows of tier 1 are the measured population (`zqcbench`). The 2 rows "
                      "of tier 2 are declared in `zqcbench-tier-2`", suite["description"])
        self.assertNotIn("{", suite["description"])
        # The product the declaration requires is the product the folded census holds.
        self.assertEqual(len(gen.check_coverage(suite, self.rows)), 4 * 2 * 2 * 2)
        self.assertEqual(len(gen.check_coverage(suite, self.rows)),
                         len({cell(row) for row in self.rows}))

    def test_the_schema_and_the_toolkit_accept_it(self):
        from campaign_toolkit import campaign, jsonschema_lite
        suite, *_ = gen.build_suite(HARNESS, self.args, self.rows, self.tier2, self.blind)
        schema = json.loads((pathlib.Path(campaign.__file__).parent.parent / "schemas" /
                             "benchmark-suite.schema.json").read_text())
        jsonschema_lite.validate(json.loads(json.dumps(suite)), schema)
        campaign.check_cpu_sets(suite)
        self.assertEqual(campaign.populations(suite), [{
            "regime": MEASURED, "families": suite["family_groups"][MEASURED],
            "n": ["1"], "batch": [1]}])

    def test_the_other_harnesses_declare_every_group(self):
        rows = [dict(regime="zqcbench", family="ov_03/b", dtype="c64", order="", m="1", n="1",
                     k="", batch="1", row="plan", threads="1", status="ok", note=""),
                dict(regime="zqcbench", family="ov_10/a", dtype="c64", order="", m="1", n="1",
                     k="", batch="1", row="plan", threads="1", status="ok", note="")]
        suite, *_ = gen.build_suite("tcbench", argparse.Namespace(
            threads=[1], rows=["plan"], dtypes=["c64"], n="1", batch="1"), rows)
        self.assertEqual([p["groups"] for p in suite["runs"][0]["populations"]], [["tcbench"]])
        self.assertEqual(suite["workloads"]["known_blind_spots"][-1], gen.GRANULARITY_NOTE)


class MainTest(unittest.TestCase):
    """`main` end to end, on a stand-in harness that prints a report and writes a CSV."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        base = pathlib.Path(self.dir.name)
        for t in (1, 4):
            (base / f"verify-{t}.csv").write_text(calls_csv(t))
        self.manifest_bytes = (json.dumps(manifest_raw(), indent=1) + "\n").encode()
        self.manifest_sha256 = hashlib.sha256(self.manifest_bytes).hexdigest()
        artifact = provenance(self.manifest_sha256)
        self.corpus, self.commit, self.manifest_sha256 = make_corpus(
            base, self.manifest_bytes, json.dumps(artifact).encode(),
            json.dumps(anchor_index()).encode())
        self.manifest = self.corpus / gen.MANIFEST_IN_CORPUS
        self.provenance = self.corpus / gen.PROVENANCE_IN_CORPUS
        # The stand-in binary reports the compiled-in corpus's identity, as the
        # real one does: the fixture manifest's digest prefix and commit.
        set_identity(self.manifest_sha256[:16], self.commit)
        (base / "report.txt").write_text(report())
        self.binary = base / "zqcbench"
        self.binary.write_text(
            "#!/usr/bin/env python3\n"
            "import pathlib, sys\n"
            "here = pathlib.Path(__file__).parent\n"
            "opts = dict(zip(sys.argv[2::2], sys.argv[3::2]))\n"
            "assert sys.argv[1] == 'verify' and opts['--rows'] == 'plan,tblis', opts\n"
            "assert opts['--dtype'] == 'c64,f64', opts\n"
            "assert not any('anchor' in key for key in opts), opts\n"
            "sys.stdout.write((here / 'report.txt').read_text())\n"
            "pathlib.Path(opts['--csv']).write_text((here / f\"verify-{opts['--threads']}.csv\").read_text())\n"
            "sys.exit(3)\n")
        self.binary.chmod(0o755)
        self.inputs = ["--seed-manifest", str(self.manifest),
                       "--seed-provenance", str(self.provenance),
                       "--seed-corpus", str(self.corpus),
                       "--seed-corpus-commit", self.commit]

    def write_reports(self, reports: dict[int, str]) -> None:
        """Point the stand-in binary at per-budget reports (identity negatives)."""
        base = pathlib.Path(self.dir.name)
        for t, text in reports.items():
            (base / f"report-{t}.txt").write_text(text)
        script = self.binary.read_text()
        script = script.replace("here / 'report.txt'",
                                "here / ('report-' + opts['--threads'] + '.txt')")
        self.binary.write_text(script)

    def run_main(self, out, workdir):
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            code = gen.main([
                "--harness", HARNESS, "--binary", str(self.binary), "--revision", "0123456789ab",
                *self.inputs, "--out", str(out), "--workdir", str(workdir)])
        return code, printed.getvalue()

    def test_the_suite_is_written_twice_identically(self):
        base = pathlib.Path(self.dir.name)
        # The header records the census command, its workdir included: the same arguments
        # again (the workdir rewritten) must give the same file, byte for byte.
        first, printed = self.run_main(base / "one" / "s.yaml", base / "census")
        self.assertEqual(first, 0)
        self.assertIn("wrote " + str(base / "one" / "s.yaml") + ": 6 families, 2 groups, 2 dtypes, "
                      "2 engines, 32 declared cells", printed)
        self.run_main(base / "two" / "s.yaml", base / "census")
        text = (base / "one" / "s.yaml").read_text()
        self.assertEqual(text, (base / "two" / "s.yaml").read_text())
        for line in ("# Rows: 6 of the manifest: 4 of tier 1, the measured population "
                     "(`zqcbench`);",
                     "#   2 of tier 2 (`zqcbench-tier-2`): declared, named by no population, "
                     "not run (no host).",
                     "#   through the engines at 1T: 4 call(s), 8 engine arm(s), 0 disagreed, 0 "
                     "without a conjugate view, 29 call(s) not run",
                     "#   of tier 1 not run at either budget: 1 row(s) -- demo4/too.big "
                     f"(above --max-gib, A+B+C {SIZE['demo4/too.big']})"):
            self.assertIn(line, text)
        # The corpus provenance and manifest are the inputs, at the pinned commit,
        # recorded in the header with the checked static identity.
        self.assertIn("# Provenance: " + str(self.provenance) + f" (corpus commit {self.commit})"
                      "   Manifest: " + str(self.manifest), text)
        self.assertIn(f"# Corpus: {self.corpus} at commit {self.commit}", text)
        self.assertIn("verify named this corpus's static identity (source manifest "
                      "fingerprint and commit)", text)
        self.assertIn("verify --threads 4 --rows plan,tblis --dtype c64,f64 --max-gib 2 "
                      "--csv ", text)
        self.assertNotIn("anchor-bundle", text)
        import yaml
        suite = yaml.safe_load(text)
        self.assertEqual([p["groups"] for p in suite["runs"][0]["populations"]], [[MEASURED]])
        # The folded census is kept beside the reports: what the notes of the cells not run say.
        with open(base / "census" / "zqcbench.census.csv", newline="") as handle:
            folded = list(csv.DictReader(handle))
        self.assertEqual(len(folded), 32)
        self.assertEqual({r["status"] for r in folded}, {"ok", "skipped"})
        # Three rows ran, each in its own storage type: 3 x 2 engines x 2 budgets.
        self.assertEqual(len([r for r in folded if r["status"] == "ok"]), 12)
        self.assertTrue((base / "census" / "zqcbench-1t.report.txt").exists())
        self.assertTrue((base / "census" / "zqcbench-4t.verify.csv").exists())

    def test_without_the_inputs_it_refuses(self):
        base = pathlib.Path(self.dir.name)
        whole = ["--harness", HARNESS, "--binary", str(self.binary), "--revision", "0123",
                 "--out", str(base / "s.yaml"), "--workdir", str(base / "census"), *self.inputs]
        for option, words in (("--seed-manifest", "needs --seed-manifest"),
                              ("--seed-provenance", "needs --seed-provenance"),
                              ("--seed-corpus-commit", "needs --seed-corpus-commit"),
                              ("--seed-corpus", "needs --seed-corpus")):
            argv = list(whole)
            at = argv.index(option)
            del argv[at:at + 2]
            self.assertIn(words, exits(self, gen.main, argv))
        # An artifact of another manifest is refused before any census runs.
        self.provenance.write_text(json.dumps(provenance("0" * 64)))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertIn("is not the provenance of corpus commit", exits(
                self, gen.main, whole))
        self.assertFalse((base / "census" / "zqcbench-1t.report.txt").exists())

    def _identity_negative(self, reports: dict[int, str], words: str) -> None:
        base = pathlib.Path(self.dir.name)
        whole = ["--harness", HARNESS, "--binary", str(self.binary), "--revision", "0123",
                 "--out", str(base / "s.yaml"), "--workdir", str(base / "census"), *self.inputs]
        self.write_reports(reports)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertIn(words, exits(self, gen.main, whole))
        self.assertFalse((base / "s.yaml").exists(),
                         "a suite was written from an identity that does not hold")

    def test_a_report_without_the_identity_line_refuses(self):
        self._identity_negative({1: report(identity=""), 4: report(identity="")},
                                "identity lines (expected exactly one)")

    def test_a_report_of_another_commit_refuses(self):
        wrong = identity_line(self.manifest_sha256[:16], "4" * 40)
        self._identity_negative({1: report(identity=wrong), 4: report(identity=wrong)},
                                "not the pinned")

    def test_a_report_of_another_fingerprint_refuses(self):
        wrong = identity_line("b" * 16, self.commit)
        self._identity_negative({1: report(identity=wrong), 4: report(identity=wrong)},
                                "not a prefix")

    def test_disagreeing_reports_refuse(self):
        self._identity_negative(
            {1: report(identity=identity_line(self.manifest_sha256[:16], self.commit)),
             4: report(identity=identity_line(self.manifest_sha256[:16], "4" * 40))},
            "name different corpora")

    def test_a_failed_census_refuses(self):
        base = pathlib.Path(self.dir.name)
        self.binary.write_text(self.binary.read_text().replace("sys.exit(3)", "sys.exit(1)"))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertIn("census failed at 1T (exit 1)", exits(
                self, gen.run_seed_census, self.binary, HARNESS, 1,
                argparse.Namespace(max_gib=2.0, rows=["plan", "tblis"], dtypes=["c64", "f64"]),
                base / "census"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
