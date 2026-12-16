#!/usr/bin/env python3
"""Tests of the seed path of `scripts/gen_suite_from_census.py`.

The census is what standard `zqcbench verify` prints and writes: the registry of every row
of the ZQCBench seed manifest plus the timing-v2 census CSV of the same run. These tests
pin the reader against a real report, validate the census grid and statuses, and cover the
refusals (a registry that differs between thread budgets, an engine arm that disagreed, a
row of tier 1 not run for an unknown reason, a row of tier 2 that ran, a missing or
malformed census cell, a registry and manifest from different revisions), and the suite
`main` emits from a stand-in harness.

No harness binary is needed. `REAL_*` below are excerpts of the registry the integrated
harness printed (tcontract-rs `3603cf56`); everything else is built here, in the table's
own format.

Run: python3 -m unittest scripts/test_gen_suite_from_census.py
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import csv
import importlib.util
import io
import json
import os
import pathlib
import tempfile
import unittest
from unittest import mock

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
# Verbatim, trailing spaces included: the head of the table, and one row of each kind.
REAL_HEAD = """


== the manifest: 70 rows, tier by tier
                                                   row | tier |              scope |          recording |    calls |      A+B+C | sel |                               here
-------------------------------------------------------+------+--------------------+--------------------+----------+------------+-----+------------------------------------
                pbc_r_ri_gdf_hf_corpus/exchange.matrix |    1 | measured_reference |    exact_reference |       27 |   32.2 MiB | yes |         recorded operands (anchor)
                pbc_r_ri_gdf_hf_corpus/coulomb.matrix |    1 | measured_reference |    exact_reference |        1 |  234.2 MiB | yes | generated at the reference extents
"""
REAL_TAIL = """                pbc_rccsd_corpus/energy.w |    1 |           declared |    other_extents_only |        1 |   27.4 GiB | yes |           NOT RUN: above --max-gib
                              pbc_rccsd_corpus/t2.vvvv |    2 |           declared |    other_extents_only |       27 |   93.4 GiB |     |        NOT RUN: plan only (tier 2)
  cd_x2camf_ccsd_t_corpus/T.energy.w_v |    2 |           declared |               none |        1 |  100.2 TiB |     |                    NOT RUN: tier 2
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


# name, tier, scope, recording, calls, A+B+C, what the run did with it
ROWS = [
    ("demo/anchor.c64", 1, "measured_reference", "exact_reference", 2, "12.0 MiB",
     "recorded operands (anchor)"),
    ("demo/generated.c64", 1, "declared", "none", 1, "500.0 MiB",
     "generated at the reference extents"),
    ("demo/real.f64", 1, "measured_reference", "exact_reference", 1, "3.4 MiB",
     "recorded operands (anchor)"),
    ("demo/too.big", 1, "declared", "other_extents_only", 1, "6.8 GiB",
     "NOT RUN: above --max-gib"),
    ("demo/t2.plan_only", 2, "declared", "other_extents_only", 27, "93.4 GiB",
     "NOT RUN: plan only (tier 2)"),
    ("demo/t2.huge", 2, "declared", "none", 1, "50.1 TiB", "NOT RUN: tier 2"),
]
OWN = {"demo/anchor.c64": "c64", "demo/generated.c64": "c64",
       "demo/real.f64": "f64", "demo/too.big": None}
# The third row's registry text, changed to taste by a test.
VIEWS = {"ok": "recorded operands (anchor)",
         "no bundle": "NOT RUN: the anchor bundle was not given: an anchor row is not "
                      "regenerated in place of its recorded operands",
         "ran": "generated at the reference extents"}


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
    """A vendored manifest that says of each row what `ROWS` says."""
    rows = []
    for name, tier, scope, recording, calls, size, here in ROWS:
        corpus, _, case = name.partition("/")
        row = {
            "corpus": corpus, "case": case, "tier": tier, "calls": calls,
            "footprint_bytes": bytes_of(size), "scope_provenance": scope,
            "recording": {"status": recording, "sites": []},
            "equation": "ijab,ijab->", "index_domains": "i:o,j:o,a:v,b:v",
            "gemm": {"m": 432, "n": 432, "k": 20, "batch": 1},
            "anchor": {"available": here.startswith("recorded"),
                       "eligible": here.startswith("recorded")},
            "away_from_reference_extents": "unverified",
        }
        if "plan only" in here:
            row["realization"] = {"status": "plan_only",
                                  "reason": "tier 2: stated so that the plan covers it, and "
                                            "never generated, allocated or shrunk"}
        rows.append(row)
    return {"rows": rows}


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
            "pbc_r_ri_gdf_hf_corpus/exchange.matrix", "pbc_r_ri_gdf_hf_corpus/coulomb.matrix",
            "pbc_rccsd_corpus/energy.w", "pbc_rccsd_corpus/t2.vvvv",
            "cd_x2camf_ccsd_t_corpus/T.energy.w_v"])
        self.assertEqual([(r["tier"], r["calls"], r["size"]) for r in rows], [
            (1, "27", "32.2 MiB"), (1, "1", "234.2 MiB"), (1, "1", "27.4 GiB"),
            (2, "27", "93.4 GiB"), (2, "1", "100.2 TiB")])
        # The registry ends at the line that counts the tiers; what follows is not rows.
        self.assertTrue(all(r["here"] for r in rows))
        self.assertEqual(rows[2]["here"], "NOT RUN: above --max-gib")
        self.assertEqual(rows[3]["here"], "NOT RUN: plan only (tier 2)")

    def test_the_tier_line_agrees_with_the_real_table(self):
        rows = gen.parse_seed_registry(REAL_HEAD + REAL_TAIL)
        exits(self, gen.check_seed_registry, rows, REAL_HEAD + REAL_TAIL)
        full = REAL_HEAD + REAL_TAIL.replace("tier 1: 34", "tier 1: 30")
        exits(self, gen.check_seed_registry, gen.parse_seed_registry(full), full)

    def test_no_registry_refuses(self):
        self.assertIn("no registry", exits(self, gen.parse_seed_registry, "nothing here\n"))

    def test_another_table_refuses(self):
        other = report().replace("| yes | generated at the reference extents",
                                 "| yes | extra | generated at the reference extents", 1)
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
        texts = {1: report(), 4: report(view="no bundle")}
        self.assertIn("is not the one at 1T", exits(self, fold, texts=texts))

    def test_a_disagreement_refuses(self):
        self.assertIn("disagreed", exits(
            self, fold, texts={1: report(disagreed=1), 4: report(disagreed=1)}))

    def test_a_tier1_row_not_run_for_an_unknown_reason_refuses(self):
        self.assertIn("the anchor bundle was not given", exits(
            self, fold, texts={1: report(view="no bundle"), 4: report(view="no bundle")}))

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
        self.path = pathlib.Path(self.dir.name) / "manifest.json"
        self.manifest = manifest()
        self.registry = gen.parse_seed_registry(report())

    def write(self, change=None):
        data = copy.deepcopy(self.manifest)
        if change:
            change(data["rows"])
        self.path.write_text(json.dumps(data))
        return gen.read_seed_manifest(self.path)

    def test_agreeing(self):
        gen.check_against_manifest(self.registry, self.write(), self.path)
        self.assertEqual(len(self.manifest["rows"]), 6)

    def test_another_revision_refuses(self):
        self.assertIn("not of one revision", exits(
            self, gen.check_against_manifest, self.registry,
            self.write(lambda rows: rows[0].__setitem__("calls", 3)), self.path))
        self.assertIn("not of one revision", exits(
            self, gen.check_against_manifest, self.registry,
            self.write(lambda rows: rows[3].__setitem__("footprint_bytes", 7 << 30)), self.path))
        self.assertIn("not of one revision", exits(
            self, gen.check_against_manifest, self.registry,
            self.write(lambda rows: rows[3].__setitem__("scope_provenance", "measured_reference")),
            self.path))
        self.assertIn("not of one revision", exits(
            self, gen.check_against_manifest, self.registry,
            self.write(lambda rows: rows[4].__setitem__("tier", 1)), self.path))

    def test_another_row_set_refuses(self):
        self.assertIn("do not name the same rows", exits(
            self, gen.check_against_manifest, self.registry,
            self.write(lambda rows: rows.pop()), self.path))

    def test_harness_size(self):
        self.assertEqual(gen.harness_size(100268036352), "93.4 GiB")
        self.assertEqual(gen.harness_size(110174432000016), "100.2 TiB")
        self.assertEqual(gen.harness_size(5824), "5824 B")
        self.assertEqual(gen.harness_size(bytes_of("6.8 GiB")), "6.8 GiB")
        self.assertEqual(gen.size_bytes("100.2 TiB") > gen.size_bytes("93.4 GiB"), True)
        self.assertEqual(gen.size_bytes("5824 B"), 5824.0)


class SuiteTest(unittest.TestCase):
    def setUp(self):
        self.vendored = {f"{r['corpus']}/{r['case']}": r for r in manifest()["rows"]}
        self.args = argparse.Namespace(threads=[1, 4], rows=["plan", "tblis"], dtypes=["c64", "f64"],
                                       n="1", batch="1")
        self.rows, self.tier2 = fold()
        self.blind = gen.seed_blind_spots(HARNESS, [r for r in gen.parse_seed_registry(report()) if r["tier"] == 1],
                                          self.tier2, self.vendored)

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
        self.assertIn("2 row(s) of tier 1 have `anchor.available` true", text)
        self.assertIn("the other 2 row(s) of tier 1 run on the seed generator's tensors", text)
        self.assertIn("2 row(s) `measured_reference`", text)
        self.assertIn("4 `declared`", text)

    def test_an_unknown_scope_refuses(self):
        registry = gen.parse_seed_registry(report().replace("| declared |", "| guessed |"))
        self.assertIn("scope(s) ['guessed', 'measured_reference']", exits(
            self, gen.seed_blind_spots, HARNESS, [r for r in registry if r["tier"] == 1],
            [r for r in registry if r["tier"] == 2], self.vendored))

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
        self.bundle = base / "bundle"
        self.bundle.mkdir()
        (base / "report.txt").write_text(report())
        for t in (1, 4):
            (base / f"verify-{t}.csv").write_text(calls_csv(t))
        self.manifest = base / "manifest.json"
        self.manifest.write_text(json.dumps(manifest()))
        self.binary = base / "zqcbench"
        self.binary.write_text(
            "#!/usr/bin/env python3\n"
            "import pathlib, sys\n"
            "here = pathlib.Path(__file__).parent\n"
            "opts = dict(zip(sys.argv[2::2], sys.argv[3::2]))\n"
            "assert sys.argv[1] == 'verify' and opts['--rows'] == 'plan,tblis', opts\n"
            "assert opts['--dtype'] == 'c64,f64', opts\n"
            "sys.stdout.write((here / 'report.txt').read_text())\n"
            "pathlib.Path(opts['--csv']).write_text((here / f\"verify-{opts['--threads']}.csv\").read_text())\n"
            "sys.exit(3)\n")
        self.binary.chmod(0o755)

    def run_main(self, out, workdir):
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            code = gen.main([
                "--harness", HARNESS, "--binary", str(self.binary), "--revision", "0123456789ab",
                "--seed-manifest", str(self.manifest), "--anchor-bundle", str(self.bundle),
                "--out", str(out), "--workdir", str(workdir)])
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
        self.assertIn("# Anchor bundle: " + str(self.bundle) + "   Manifest: " + str(self.manifest), text)
        self.assertIn("verify --threads 4 --rows plan,tblis --dtype c64,f64 --max-gib 2 "
                      "--anchor-bundle " + str(self.bundle), text)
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
                 "--out", str(base / "s.yaml"), "--workdir", str(base / "census"),
                 "--seed-manifest", str(self.manifest), "--anchor-bundle", str(self.bundle)]
        # The bundle may be supplied by the environment instead of the option (the harness
        # reads ZQCBENCH_ANCHOR_BUNDLE too): a test of the missing option clears it first.
        with mock.patch.dict(os.environ):
            os.environ.pop("ZQCBENCH_ANCHOR_BUNDLE", None)
            for option, words in (("--seed-manifest", "needs --seed-manifest"),
                                  ("--anchor-bundle", "needs --anchor-bundle")):
                argv = list(whole)
                at = argv.index(option)
                del argv[at:at + 2]
                self.assertIn(words, exits(self, gen.main, argv))
        gone = list(whole)
        gone[gone.index(str(self.bundle))] = str(base / "nowhere")
        self.assertIn("is not a directory", exits(self, gen.main, gone))

    def test_anchor_bundle_from_the_environment(self):
        base = pathlib.Path(self.dir.name)
        argv = ["--harness", HARNESS, "--binary", str(self.binary), "--revision", "0123456789ab",
                "--seed-manifest", str(self.manifest), "--out", str(base / "env.yaml"),
                "--workdir", str(base / "envcensus")]
        with mock.patch.dict(os.environ, {"ZQCBENCH_ANCHOR_BUNDLE": str(self.bundle)}):
            printed = io.StringIO()
            with contextlib.redirect_stdout(printed):
                code = gen.main(argv)
        self.assertEqual(code, 0)
        self.assertIn("# Anchor bundle: " + str(self.bundle), (base / "env.yaml").read_text())

    def test_a_failed_census_refuses(self):
        base = pathlib.Path(self.dir.name)
        self.binary.write_text(self.binary.read_text().replace("sys.exit(3)", "sys.exit(1)"))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertIn("census failed at 1T (exit 1)", exits(
                self, gen.run_seed_census, self.binary, HARNESS, 1,
                argparse.Namespace(max_gib=2.0, rows=["plan", "tblis"], dtypes=["c64", "f64"],
                                   anchor_bundle=self.bundle),
                base / "census"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
