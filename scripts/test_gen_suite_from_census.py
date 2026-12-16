#!/usr/bin/env python3
"""Tests of the seed path of `scripts/gen_suite_from_census.py`.

The census is what standard `zqcbench verify` prints and writes: the registry of every row
of the ZQCBench seed manifest plus the timing-v2 census CSV of the same run. These tests
pin the reader against a real report, validate the census grid and statuses, and cover the
refusals (a registry that differs between thread budgets, an engine arm that disagreed, a
row of tier 1 not run for an unknown reason, a row of tier 2 that ran, a missing or
malformed census cell, a registry and the vendored files from different revisions, a
provenance artifact that is not the evidence of the manifest), and the suite `main` emits
from a stand-in harness.

No harness binary is needed. `REAL_*` below are excerpts of the registry the harness printed
(tcontract-rs `0fe1d4ea`, the schema-2 contract: every row on the seed generator, what the
evidence says of a row read from the vendored provenance artifact); everything else is built
here, in the table's own format, with a schema-2 manifest and a provenance artifact bound to
it by the manifest's SHA-256.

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

# ---- what a real report prints ------------------------------------------------------
# The head of the table and one row of each kind. The harness pads the `here` column, so
# its lines end in spaces; they are kept out of this file's literals (a trailing space in
# source is a `git diff --check` defect), and `test_trailing_spaces_are_tolerated` pins
# that the reader strips every cell.
REAL_HEAD = """


== the manifest: 70 rows, tier by tier
                                                   row | tier |              scope |          recording |    calls |      A+B+C | sel |                            here
-------------------------------------------------------+------+--------------------+--------------------+----------+------------+-----+---------------------------------
                pbc_r_ri_gdf_hf_corpus/exchange.matrix |    1 | measured_reference |    exact_reference |       27 |   32.2 MiB | yes | seeded at the reference extents
            pbc_r_ri_gdf_hf_corpus/coulomb.aux_density |    1 | measured_reference |    exact_reference |        1 |  234.2 MiB | yes | seeded at the reference extents
                pbc_r_ri_gdf_hf_corpus/coulomb.matrix |    1 | measured_reference |    exact_reference |        1 |  234.2 MiB | yes | seeded at the reference extents
"""
REAL_TAIL = """                              pbc_rccsd_corpus/t2.vvvv |    2 |           declared | other_extents_only |       27 |   93.4 GiB |     |     NOT RUN: plan only (tier 2)
                             pbc_rccsd_corpus/energy.w |    1 |           declared | other_extents_only |        1 |   27.4 GiB | yes |        NOT RUN: above --max-gib
                  cd_x2camf_ccsd_t_corpus/T.energy.w_v |    2 |           declared |               none |        1 |  100.2 TiB |     |                 NOT RUN: tier 2
tier 1: 34 row(s) runnable here, 29 not; tier 2: 0 row(s) runnable, 7 not

== not run here, and why
   tier 2 (7 rows): A+B+C at the reference extents is 93.4 GiB to 100.2 TiB, more than one host of this milestone holds.
"""

REAL_SUMMARY = ("== 34 call(s) through the engines, 76 engine arm(s): 0 arm(s) disagreed, 0 engine arm(s) "
                "did not take a conjugate view, 29 selected call(s) not run")

# ---- a small manifest, in the table's own format ------------------------------------
UNITS = {"MiB": 2, "GiB": 3, "TiB": 4}


def bytes_of(size: str) -> int:
    value, unit = size.split()
    return round(float(value) * 1024 ** UNITS[unit])


SEEDED = "seeded at the reference extents"

# name, tier, scope, recording, calls, A+B+C, what the run did with it. The scope, the
# recording and the calls are the provenance artifact's in the files; the tier and the
# size the manifest's; the registry prints all of them.
ROWS = [
    ("demo/anchor.c64", 1, "measured_reference", "exact_reference", 2, "12.0 MiB", SEEDED),
    ("demo/generated.c64", 1, "declared", "none", 1, "500.0 MiB", SEEDED),
    ("demo/real.f64", 1, "measured_reference", "exact_reference", 1, "3.4 MiB", SEEDED),
    ("demo/too.big", 1, "declared", "other_extents_only", 1, "6.8 GiB",
     "NOT RUN: above --max-gib"),
    ("demo/t2.plan_only", 2, "declared", "other_extents_only", 27, "93.4 GiB",
     "NOT RUN: plan only (tier 2)"),
    ("demo/t2.huge", 2, "declared", "none", 1, "50.1 TiB", "NOT RUN: tier 2"),
]
OWN = {"demo/anchor.c64": "c64", "demo/generated.c64": "c64",
       "demo/real.f64": "f64", "demo/too.big": None}
# The third row's registry text, changed to taste by a test.
VIEWS = {"ok": SEEDED,
         "unknown": "NOT RUN: the host would not hold it",
         "ran": SEEDED}


def report(view: str = "ok", tier2_ran: bool = False, disagreed: int = 0,
           through: int = 4) -> str:
    """A report in the harness's words, from `ROWS`."""
    lines = ["zqcbench: verify", "", "== the manifest: 6 rows, tier by tier",
             "   row | tier | scope | recording | calls | A+B+C | sel | here",
             "---+---+---+---+---+---+---+---"]
    ran = [0, 0]
    not_run = [0, 0]
    for name, tier, scope, recording, calls, size, here in ROWS:
        if name == "demo/real.f64":
            here = VIEWS[view]
        if tier2_ran and tier == 2:
            here = "generated at the reference extents"
        lines.append(f"{name} | {tier} | {scope} | {recording} | {calls} | {size} | "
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


def manifest() -> dict:
    """A vendored schema-2 manifest: the runtime contract, without the evidence.

    A row names its equation, index domains, tier and operands, and stores no number
    (the harness derives them); what the evidence says of it -- the selection's numbers
    (size, GEMM sides, calls), the scope, the recording, the anchor record -- is the
    provenance artifact's (`provenance`), never a field here.
    """
    rows = []
    for name, tier, scope, recording, calls, size, here in ROWS:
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
    return {"schema": "zqcbench-seed-manifest/2", "base_seed_default": 7, "rows": rows}


def provenance(manifest_sha256: str) -> dict:
    """The provenance artifact of `manifest()`, bound to it by `manifest_sha256`.

    What it says of each row is what `ROWS` says; the coverage block counts the rows
    as the corpus's builder would, and the anchor summary names the external bundle.
    """
    tier1 = [row for row in ROWS if row[1] == 1]
    rows = {}
    for name, tier, scope, recording, calls, size, here in ROWS:
        rows[name] = {
            "tier": tier, "calls": calls, "footprint_bytes": bytes_of(size),
            "gemm": {"m": 432, "n": 432, "k": 20, "batch": 1},
            "scope_provenance": scope, "recording": {"status": recording, "sites": []},
            "canonical_call": {"site": None if calls == 1 else "k0",
                               "selection": "site_less_holder" if calls == 1 else
                               "sole_recorded_site"},
            "anchor": {"eligible": name == "demo/anchor.c64", "available": name == "demo/anchor.c64"},
        }
    recording = {}
    for row in tier1:
        recording[row[3]] = recording.get(row[3], 0) + 1
    selection = {}
    for name, record in rows.items():
        if record["tier"] == 1:
            kind = record["canonical_call"]["selection"]
            selection[kind] = selection.get(kind, 0) + 1
    return {
        "schema": "zqcbench-seed-provenance/1",
        "runtime_manifest": {"file": "zqcbench_seed_manifest.json",
                             "schema": "zqcbench-seed-manifest/2",
                             "sha256": manifest_sha256},
        "rows": rows,
        "coverage": {"rows": len(ROWS), "rows_by_provenance": {"declared": 4, "measured_reference": 2},
                     "rows_by_recording": recording,
                     "anchor_rows": 1, "anchor_rows_with_every_operand_real": 1,
                     "canonical_call_selection": selection,
                     "canonical_call_external_momentum": {"not_applicable": 4},
                     "retired_sites": 0},
        "anchor_bundle": {"index": "anchor_bundle/index.json", "files": 3, "total_bytes": 6 << 20},
    }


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
        self.assertEqual([(r["tier"], r["calls"], r["size"]) for r in rows], [
            (1, "27", "32.2 MiB"), (1, "1", "234.2 MiB"), (1, "1", "234.2 MiB"),
            (2, "27", "93.4 GiB"), (1, "1", "27.4 GiB"), (2, "1", "100.2 TiB")])
        self.assertTrue(all(r["here"] == SEEDED for r in rows[:3]))
        # The registry ends at the line that counts the tiers; what follows is not rows.
        self.assertTrue(all(r["here"] for r in rows))
        self.assertEqual(rows[3]["here"], "NOT RUN: plan only (tier 2)")
        self.assertEqual(rows[4]["here"], "NOT RUN: above --max-gib")
        self.assertEqual(rows[5]["here"], "NOT RUN: tier 2")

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
        other = report().replace(f"| yes | {SEEDED}",
                                 f"| yes | extra | {SEEDED}", 1)
        self.assertIn("does not know it", exits(self, gen.parse_seed_registry, other))
        tier = report().replace("| 1 | declared | none", "| 3 | declared | none", 1)
        self.assertIn("does not know it", exits(self, gen.parse_seed_registry, tier))

    def test_a_row_twice_refuses(self):
        lines = report().splitlines()
        lines.insert(6, lines[6])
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


class FoldTest(unittest.TestCase):
    def test_cells(self):
        rows, tier2 = fold()
        self.assertEqual([r["name"] for r in tier2], ["demo/t2.huge", "demo/t2.plan_only"])
        by = {}
        for row in rows:
            by.setdefault(row["family"], []).append(row)
        self.assertEqual(sorted(by), ["demo/anchor.c64", "demo/generated.c64", "demo/real.f64",
                                      "demo/too.big"])
        self.assertEqual(len(rows), 4 * 2 * 2 * 2)
        # The identity is the sentinel: no extents of the row are presented as geometry.
        for row in rows:
            self.assertEqual(cell(row), (MEASURED, row["family"], row["dtype"], "", "1", "1", "",
                                         "1", row["row"], row["threads"]))
        # A row's own storage type ran through both engines at both budgets.
        for row in by["demo/anchor.c64"]:
            same = row["dtype"] == "c64"
            self.assertEqual((row["status"], row["note"]), ("ok", "") if same else
                             ("skipped", "not the row's storage type (c64)"))
        for row in by["demo/real.f64"]:
            same = row["dtype"] == "f64"
            self.assertEqual(row["status"], "ok" if same else "skipped")
            if not same:
                self.assertEqual(row["note"], "not the row's storage type (f64)")
        # A row the host did not hold is declared, and every cell says why it did not run.
        for row in by["demo/too.big"]:
            self.assertEqual(row["status"], "skipped")
            self.assertEqual(row["note"], "above --max-gib; A+B+C 6.8 GiB at the reference extents")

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
            calls_csv(t, drop=("demo/anchor.c64", "c64", "plan", str(t)))))) for t in (1, 4)}
        self.assertIn("not the declared", exits(self, fold, calls=short))

    def test_a_row_that_did_not_run_cannot_be_ok(self):
        bad = {t: list(csv.DictReader(io.StringIO(
            calls_csv(t, ok_not_run=("demo/too.big", "c64", "plan", str(t)))))) for t in (1, 4)}
        self.assertIn("says it ran", exits(self, fold, calls=bad))

    def test_a_runnable_row_must_run_in_one_storage_type(self):
        bad = {t: list(csv.DictReader(io.StringIO(calls_csv(t, ok_not_run=(
            "demo/anchor.c64", "f64", "plan", str(t)))))) for t in (1, 4)}
        self.assertIn("not exactly one", exits(self, fold, calls=bad))


class ManifestTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        base = pathlib.Path(self.dir.name)
        self.path = base / "zqcbench_seed_manifest.json"
        self.evidence = base / "zqcbench_seed_provenance.json"
        self.manifest = manifest()
        self.registry = gen.parse_seed_registry(report())

    def write(self, change=None, evidence_change=None):
        """Write the manifest (`change` applied) and the artifact bound to its bytes;
        return what the generator reads of the two."""
        data = copy.deepcopy(self.manifest)
        if change:
            change(data["rows"])
        self.path.write_text(json.dumps(data))
        digest = hashlib.sha256(self.path.read_bytes()).hexdigest()
        artifact = provenance(digest)
        if evidence_change:
            evidence_change(artifact)
        self.evidence.write_text(json.dumps(artifact))
        manifest = gen.read_seed_manifest(self.path)
        return manifest, gen.read_seed_provenance(self.evidence, self.path, manifest)

    def check(self, manifest, provenance):
        gen.check_against_manifest(self.registry, manifest, provenance, self.path, self.evidence)

    def test_agreeing(self):
        manifest, provenance = self.write()
        self.check(manifest, provenance)
        self.assertEqual(len(self.manifest["rows"]), 6)
        self.assertEqual(sorted(provenance["rows"]), sorted(manifest))

    def test_another_revision_refuses(self):
        for change in (lambda rows: rows[0].__setitem__("tier", 2),
                       lambda rows: rows[4].__setitem__("tier", 1)):
            self.assertIn("not of one revision", exits(self, self.check, *self.write(change)))
        for evidence_change in (
                lambda a: a["rows"]["demo/too.big"].__setitem__("footprint_bytes", 7 << 30),
                lambda a: a["rows"]["demo/anchor.c64"].__setitem__("calls", 3),
                lambda a: a["rows"]["demo/too.big"].__setitem__("scope_provenance",
                                                                "measured_reference"),
                lambda a: a["rows"]["demo/t2.plan_only"]["recording"].__setitem__("status", "none")):
            self.assertIn("not of one revision", exits(
                self, self.check, *self.write(evidence_change=evidence_change)))

    def test_another_row_set_refuses(self):
        # An artifact that is not the evidence of every row of the manifest is refused
        # when it is read, and a registry that names a row the files do not when it is
        # checked against them.
        self.assertIn("do not name the same rows", exits(
            self, self.write, lambda rows: rows.pop()))
        manifest, provenance = self.write()
        other = gen.parse_seed_registry(report().replace("demo/generated.c64", "demo/other.c64"))
        self.assertIn("do not name the same rows", exits(
            self, gen.check_against_manifest, other, manifest, provenance, self.path,
            self.evidence))

    def test_an_artifact_of_another_manifest_refuses(self):
        self.path.write_text(json.dumps(self.manifest))
        digest = hashlib.sha256(self.path.read_bytes()).hexdigest()
        for artifact, words in (
                (provenance("0" * 64), "not of one build"),
                (dict(provenance(digest), schema="zqcbench-seed-provenance/2"),
                 "not 'zqcbench-seed-provenance/1'"),
                (dict(provenance(digest), runtime_manifest={"file": "x", "schema":
                 "zqcbench-seed-manifest/1", "sha256": digest}), "not of one build")):
            self.evidence.write_text(json.dumps(artifact))
            self.assertIn(words, exits(self, gen.read_seed_provenance, self.evidence, self.path,
                                       gen.read_seed_manifest(self.path)))
        # The manifest's schema is the contract's too: the evidence is not read from a
        # schema-1 manifest's fields.
        self.path.write_text(json.dumps(dict(self.manifest, schema="zqcbench-seed-manifest/1")))
        self.assertIn("not 'zqcbench-seed-manifest/2'", exits(
            self, gen.read_seed_manifest, self.path))
        # An artifact whose rows are not the manifest's is not its evidence.
        self.path.write_text(json.dumps(self.manifest))
        digest = hashlib.sha256(self.path.read_bytes()).hexdigest()
        artifact = provenance(digest)
        del artifact["rows"]["demo/generated.c64"]
        self.evidence.write_text(json.dumps(artifact))
        self.assertIn("do not name the same rows", exits(
            self, gen.read_seed_provenance, self.evidence, self.path,
            gen.read_seed_manifest(self.path)))

    def test_harness_size(self):
        self.assertEqual(gen.harness_size(100268036352), "93.4 GiB")
        self.assertEqual(gen.harness_size(110174432000016), "100.2 TiB")
        self.assertEqual(gen.harness_size(5824), "5824 B")
        self.assertEqual(gen.harness_size(bytes_of("6.8 GiB")), "6.8 GiB")
        self.assertEqual(gen.size_bytes("100.2 TiB") > gen.size_bytes("93.4 GiB"), True)
        self.assertEqual(gen.size_bytes("5824 B"), 5824.0)
        self.assertEqual(gen.coverage_text({"none": 25, "exact_reference": 30,
                                            "other_extents_only": 15}),
                         "30 `exact_reference`, 25 `none`, 15 `other_extents_only`")


class SuiteTest(unittest.TestCase):
    def setUp(self):
        self.vendored = {f"{r['corpus']}/{r['case']}": r for r in manifest()["rows"]}
        self.provenance = provenance("0" * 64)
        self.args = argparse.Namespace(threads=[1, 4], rows=["plan", "tblis"], dtypes=["c64", "f64"],
                                       n="1", batch="1")
        self.rows, self.tier2 = fold()
        self.blind = gen.seed_blind_spots(HARNESS, [r for r in gen.parse_seed_registry(report()) if r["tier"] == 1],
                                          self.tier2, self.vendored, self.provenance)

    def test_blind_spots(self):
        self.assertEqual(self.blind[-1], gen.GRANULARITY_NOTE)
        text = "\n".join(self.blind)
        self.assertIn("`demo/t2.plan_only`: A+B+C 93.4 GiB at the reference extents; 27 call(s) of "
                      "`ijab,ijab->` over `i:o,j:o,a:v,b:v`, 432 x 432 x 20 batch 1", text)
        self.assertIn("scope declared, recording other_extents_only; not run: plan only (tier 2). "
                      "The manifest: tier 2: stated so that the plan covers it, and never "
                      "generated, allocated or shrunk.", text)
        self.assertIn("`demo/t2.huge`: A+B+C 50.1 TiB at the reference extents; 1 call(s) of "
                      "`ijab,ijab->` over `i:o,j:o,a:v,b:v`, 432 x 432 x 20 batch 1; scope "
                      "declared, recording none; not run: tier 2.", text)
        self.assertIn("2 row(s) are in `zqcbench-tier-2`, which no population names", text)
        self.assertIn("the 4 row(s) of tier 1, as large as A+B+C 6.8 GiB (`demo/too.big`)", text)
        self.assertIn("2 row(s) `measured_reference`", text)
        self.assertIn("4 `declared`", text)
        # The census is all-seeded; the recorded operands are external evidence, counted
        # as the artifact counts them, and the canonical calls and outer momenta are its.
        self.assertIn("Every row runs on the tensors the seed generator makes", text)
        self.assertIn("the standard `verify` census is all-seeded, and no recorded operand is "
                      "an input of the suite", text)
        self.assertIn("1 row(s) are anchors by size (1 with every operand recorded; a bundle of "
                      "3 files, 6.0 MiB, outside git, which the harness does not load)", text)
        self.assertIn("by recording status 2 `exact_reference`, 1 `none`, 1 `other_extents_only` "
                      "over the 6 row(s)", text)
        self.assertIn("the canonical call is chosen 3 `site_less_holder`, 1 `sole_recorded_site`",
                      text)
        self.assertIn("read off the recordings, is 4 `not_applicable`", text)
        self.assertNotIn("anchor.available", text)
        self.assertNotIn("one_buffer", text)
        self.assertIn("No timing gate has been run on this contract", text)
        self.assertIn("`041bda27", text)
        self.assertIn("writes its output into one buffer of the call's", text)

    def test_an_unknown_scope_refuses(self):
        registry = gen.parse_seed_registry(report().replace("| declared |", "| guessed |"))
        self.assertIn("scope(s) ['guessed', 'measured_reference']", exits(
            self, gen.seed_blind_spots, HARNESS, [r for r in registry if r["tier"] == 1],
            [r for r in registry if r["tier"] == 2], self.vendored, self.provenance))

    def test_build(self):
        suite, families, dtypes, threads = gen.build_suite(HARNESS, self.args, self.rows, self.tier2,
                                                           self.blind)
        self.assertEqual((len(families), dtypes, threads), (6, ["c64", "f64"], [1, 4]))
        self.assertEqual(sorted(suite["family_groups"]), [MEASURED, HELD])
        self.assertEqual(suite["family_groups"][HELD], ["demo/t2.huge", "demo/t2.plan_only"])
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
        (base / "report.txt").write_text(report())
        for t in (1, 4):
            (base / f"verify-{t}.csv").write_text(calls_csv(t))
        self.manifest = base / "zqcbench_seed_manifest.json"
        self.manifest.write_text(json.dumps(manifest()))
        self.provenance = base / "zqcbench_seed_provenance.json"
        self.provenance.write_text(json.dumps(provenance(
            hashlib.sha256(self.manifest.read_bytes()).hexdigest())))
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
                       "--seed-provenance", str(self.provenance)]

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
                     "#   of tier 1 not run at either budget: 1 row(s) -- demo/too.big "
                     "(above --max-gib, A+B+C 6.8 GiB)"):
            self.assertIn(line, text)
        self.assertIn("# Provenance: " + str(self.provenance) + "   Manifest: " + str(self.manifest),
                      text)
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
                              ("--seed-provenance", "needs --seed-provenance")):
            argv = list(whole)
            at = argv.index(option)
            del argv[at:at + 2]
            self.assertIn(words, exits(self, gen.main, argv))
        # An artifact of another manifest is refused before any census runs.
        self.provenance.write_text(json.dumps(provenance("0" * 64)))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertIn("not of one build", exits(self, gen.main, whole))
        self.assertFalse((base / "census" / "zqcbench-1t.report.txt").exists())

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
