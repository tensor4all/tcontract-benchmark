#!/usr/bin/env python3
"""Unit tests for declarative L2 plan validation and dry-run command generation.

Run: python3 -m unittest scripts/test_zqcbench_l2_plan.py
"""
from __future__ import annotations

import copy
import io
import json
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from zqcbench_l2 import CAP_BASIS, PLAN_SCHEMA  # noqa: E402
from zqcbench_l2.cli import main as cli_main  # noqa: E402
from zqcbench_l2.plan import (  # noqa: E402
    PlanValidationError,
    build_plan_commands,
    load_plan,
    validate_plan_data,
)


def sample_plan_dict() -> dict:
    return {
        "schema": PLAN_SCHEMA,
        "name": "plan32-knob-verification",
        "description": "Verify L2 control knobs before auto-research.",
        "defaults": {
            "reps": 5,
            "prime_ms": 1500,
            "passes": 2,
            "engines": ["plan", "tblis"],
            "threads": 1,
            "dtypes": ["c64", "f64"],
            "statistic": "median",
            "max_gib": 16.0,
            "footprint_mismatch_tol": 0.01,
        },
        "points": [
            {
                "id": "ref_coulomb_t1",
                "knob": "reference",
                "family": "pbc_r_ri_gdf_hf_corpus/coulomb.matrix",
                "tiers": [1],
                "threads": 1,
                "max_gib": 16.0,
                "expect": {"outcome": "run", "intrinsic_dtype": "c64", "is_reference": True},
                "question": "Same-session reference baseline for coulomb.matrix at 1 thread.",
            },
            {
                "id": "work_59606_t1",
                "knob": "work",
                "family": "pbc_r_ri_gdf_hf_corpus/coulomb.matrix",
                "tiers": [1],
                "control": "work=59606",
                "threads": 1,
                "max_gib": 16.0,
                "expect": "run",
                "pair_with": "ref_coulomb_t1",
                "question": "Does the work knob distinguish reduced MACs from reference?",
            },
            {
                "id": "t2_layout_rev_t4",
                "knob": "layout",
                "family": "pbc_rccsd_corpus/t2.vvvv",
                "tiers": [2],
                "control": "layout=reverse",
                "base": "scale=0.25",
                "threads": 4,
                "call": {"ka": 1, "kb": 2},
                "max_gib": 4.0,
                "expect": "run",
                "question": "Does tier-2 layout=reverse under base=scale=0.25 separate from base layout?",
            },
            {
                "id": "guard_above_cap",
                "knob": "guard",
                "family": "pbc_rccsd_corpus/energy.w",
                "tiers": [1],
                "control": "scale=1.0",
                "threads": 1,
                "max_gib": 0.01,
                "expect": {
                    "outcome": "refuse",
                    "exit_codes": [1, 3],
                    "reason_contains": ["above --max-gib"],
                },
                "question": "Does operand footprint guard refuse allocations above max_gib?",
            },
        ],
    }


class TestPlanValidation(unittest.TestCase):
    def test_valid_plan_loads_and_sets_cap_basis(self) -> None:
        plan = validate_plan_data(sample_plan_dict())
        self.assertEqual(plan.schema, PLAN_SCHEMA)
        self.assertEqual(len(plan.points), 4)
        self.assertEqual(plan.to_dict()["cap_basis"], CAP_BASIS)
        self.assertEqual(plan.points[0].to_dict()["cap_basis"], CAP_BASIS)
        self.assertEqual(plan.points[2].tiers, (2,))
        self.assertEqual(plan.points[2].call, {"ka": 1, "kb": 2})

    def test_rejects_unknown_keys_with_exact_position(self) -> None:
        bad = sample_plan_dict()
        bad["unexpected_top"] = 123
        bad["defaults"]["bad_default"] = True
        bad["points"][1]["bogus_field"] = "x"
        with self.assertRaises(PlanValidationError) as ctx:
            validate_plan_data(bad)
        msg = str(ctx.exception)
        self.assertIn("root.unexpected_top: unknown key", msg)
        self.assertIn("defaults.bad_default: unknown key", msg)
        self.assertIn("points[1].bogus_field: unknown key", msg)

    def test_rejects_l1_suite_yaml_as_l2_plan(self) -> None:
        l1_like = {"id": "zqcbench", "regime": "zqcbench", "families": ["a/b"]}
        with self.assertRaises(PlanValidationError) as ctx:
            validate_plan_data(l1_like)
        self.assertIn("benchmarks/suites-v2/zqcbench.yaml", str(ctx.exception))

    def test_rejects_bad_references_duplicates_and_bad_values(self) -> None:
        bad = sample_plan_dict()
        bad["points"][1]["pair_with"] = "does_not_exist"
        bad["points"][2]["id"] = bad["points"][0]["id"]  # duplicate
        bad["points"][3]["tiers"] = [3]
        bad["points"][3]["threads"] = 0
        bad["points"][3]["max_gib"] = -1.0
        bad["points"][3]["family"] = "missing_slash"
        with self.assertRaises(PlanValidationError) as ctx:
            validate_plan_data(bad)
        msg = str(ctx.exception)
        self.assertIn("points[1].pair_with", msg)
        self.assertIn("points[2].id: duplicate id", msg)
        self.assertIn("points[3].tiers[0]", msg)
        self.assertIn("points[3].threads", msg)
        self.assertIn("points[3].max_gib", msg)
        self.assertIn("points[3].family", msg)

    def test_rejects_self_pair_and_zero_exit_code_on_refuse(self) -> None:
        bad = sample_plan_dict()
        bad["points"][0]["pair_with"] = "ref_coulomb_t1"
        bad["points"][3]["expect"]["exit_codes"] = [0, 1]
        with self.assertRaises(PlanValidationError) as ctx:
            validate_plan_data(bad)
        msg = str(ctx.exception)
        self.assertIn("cannot pair with itself", msg)
        self.assertIn("refusal point cannot expect exit code 0", msg)


class TestCommandGeneration(unittest.TestCase):
    def test_uses_engines_never_rows_never_aa_and_expands_passes(self) -> None:
        plan = validate_plan_data(sample_plan_dict())
        cmds = build_plan_commands(
            plan,
            binary="/opt/bin/zqcbench",
            out_dir="/tmp/l2-out",
            phase="both",
            wrapper="pinned.sh --cpus {cpu_set} --guard {guard_log} --",
            cpu_sets={1: "0", 4: "0-3"},
        )
        # 4 precheck commands + 4 * 2 timing commands = 12
        self.assertEqual(len(cmds), 12)
        precheck_cmds = [c for c in cmds if c.phase == "precheck"]
        timing_cmds = [c for c in cmds if c.phase == "timing"]
        self.assertEqual(len(precheck_cmds), 4)
        self.assertEqual(len(timing_cmds), 8)

        for cmd in cmds:
            self.assertIn("--engines", cmd.zqcbench_argv)
            self.assertNotIn("--rows", cmd.zqcbench_argv)
            self.assertNotIn("--aa", cmd.zqcbench_argv)
            self.assertNotIn("--aa", cmd.argv)
            self.assertIn("--threads", cmd.zqcbench_argv)
            self.assertIn("--max-gib", cmd.zqcbench_argv)
            self.assertIn("--family", cmd.zqcbench_argv)

        # Verify tier-2, control, base, call, and distinct pass stems.
        t2_timing = [c for c in timing_cmds if c.point_id == "t2_layout_rev_t4"]
        self.assertEqual(len(t2_timing), 2)
        self.assertNotEqual(t2_timing[0].csv_path, t2_timing[1].csv_path)
        self.assertNotEqual(t2_timing[0].stdout_path, t2_timing[1].stdout_path)
        self.assertNotEqual(t2_timing[0].guard_log_path, t2_timing[1].guard_log_path)

        z_argv = t2_timing[0].zqcbench_argv
        self.assertEqual(z_argv[1], "run")
        self.assertEqual(z_argv[z_argv.index("--tiers") + 1], "2")
        self.assertEqual(z_argv[z_argv.index("--threads") + 1], "4")
        self.assertEqual(z_argv[z_argv.index("--control") + 1], "layout=reverse")
        self.assertEqual(z_argv[z_argv.index("--base") + 1], "scale=0.25")
        self.assertEqual(z_argv[z_argv.index("--call") + 1], "ka=1,kb=2")
        self.assertEqual(z_argv[z_argv.index("--max-gib") + 1], "4")
        self.assertEqual(z_argv[z_argv.index("--reps") + 1], "5")
        self.assertEqual(z_argv[z_argv.index("--prime-ms") + 1], "1500")
        self.assertEqual(t2_timing[0].argv[:4], ("pinned.sh", "--cpus", "0-3", "--guard"))

    def test_cli_plan_dry_run_never_spawns_subprocess(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            plan_path = pathlib.Path(tmp) / "plan.yaml"
            plan_path.write_text(yaml.safe_dump(sample_plan_dict()), encoding="utf-8")
            buf = io.StringIO()
            with (
                mock.patch("subprocess.run", side_effect=AssertionError("dry-run must not spawn")),
                mock.patch("sys.stdout", buf),
            ):
                rc = cli_main([
                    "plan",
                    "--plan",
                    str(plan_path),
                    "--binary",
                    "/fake/zqcbench",
                    "--out",
                    str(pathlib.Path(tmp) / "out"),
                    "--phase",
                    "timing",
                    "--format",
                    "json",
                ])
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            self.assertTrue(payload["dry_run"])
            self.assertEqual(payload["command_count"], 8)
            for item in payload["commands"]:
                self.assertNotIn("--aa", item["argv"])
                self.assertIn("--engines", item["zqcbench_argv"])


class TestHarnessAlignedValidation(unittest.TestCase):
    def _validate_points(self, pts: list[dict]) -> None:
        d = sample_plan_dict()
        d["points"] = pts
        validate_plan_data(d)

    def _point(self, **kw) -> dict:
        p = {
            "id": "p1", "knob": "layout", "family": "sim/row", "tiers": [1],
            "threads": 1, "max_gib": 4.0, "expect": "run",
            "control": "layout=reverse", "question": "q",
        }
        p.update(kw)
        return p

    def test_base_requires_layout_or_dtype_control_and_extent_kind(self) -> None:
        with self.assertRaises(PlanValidationError):
            self._validate_points([self._point(control="work=50000", base="scale=0.25")])
        with self.assertRaises(PlanValidationError):
            self._validate_points([self._point(base="layout=reverse")])
        with self.assertRaises(PlanValidationError):
            self._validate_points([self._point(base="scale=0")])
        self._validate_points([self._point(base="scale=0.25")])
        self._validate_points([self._point(control="dtype=c64", base="work=1000")])

    def test_call_key_matches_harness_identifier_rule(self) -> None:
        for bad in ("1bad", "a-b", "a.b"):
            with self.assertRaises(PlanValidationError):
                self._validate_points([self._point(call={bad: 0})])
        self._validate_points([self._point(call={"ka_1": 0})])

    def test_optional_equation_validated_and_carried(self) -> None:
        d = sample_plan_dict()
        d["points"][1]["equation"] = "P,rPuv->ruv"
        plan = validate_plan_data(d)
        to_dict = [p.to_dict() for p in plan.points if p.id == d["points"][1]["id"]][0]
        self.assertEqual(to_dict["equation"], "P,rPuv->ruv")
        with self.assertRaises(PlanValidationError):
            self._validate_points([self._point(equation="bad")])

    def test_seed_manifest_autofills_and_cross_checks_equations(self) -> None:
        manifest_doc = {
            "schema": "zqcbench-seed-manifest/2",
            "rows": [
                {
                    "corpus": "pbc_r_ri_gdf_hf_corpus",
                    "case": "coulomb.matrix",
                    "equation": "P,rPuv->ruv",
                },
                {
                    "corpus": "pbc_rccsd_corpus",
                    "case": "t2.vvvv",
                    "equation": "ijcd,abcd->ijab",
                },
                {
                    "corpus": "pbc_rccsd_corpus",
                    "case": "energy.w",
                    "equation": "ijab,ijab->",
                },
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            t = pathlib.Path(tmp)
            manifest_path = t / "zqcbench_seed_manifest.json"
            manifest_path.write_text(json.dumps(manifest_doc), encoding="utf-8")

            # Auto-fill missing equations cleanly.
            plan_path = t / "plan.yaml"
            plan_path.write_text(yaml.safe_dump(sample_plan_dict()), encoding="utf-8")
            loaded = load_plan(plan_path, seed_manifest=manifest_path)
            self.assertEqual(loaded.point_by_id("ref_coulomb_t1").equation, "P,rPuv->ruv")
            self.assertEqual(loaded.point_by_id("t2_layout_rev_t4").equation, "ijcd,abcd->ijab")
            self.assertEqual(loaded.point_by_id("guard_above_cap").equation, "ijab,ijab->")
            self.assertIsNotNone(loaded.seed_manifest_sha256)

            # Matching explicit equation succeeds.
            d_ok = sample_plan_dict()
            d_ok["points"][0]["equation"] = "P,rPuv->ruv"
            p_ok = t / "plan_ok.yaml"
            p_ok.write_text(yaml.safe_dump(d_ok), encoding="utf-8")
            self.assertEqual(
                load_plan(p_ok, seed_manifest=manifest_path).point_by_id("ref_coulomb_t1").equation,
                "P,rPuv->ruv",
            )

            # Mismatched explicit equation raises PlanValidationError.
            d_bad = sample_plan_dict()
            d_bad["points"][0]["equation"] = "rPiu,rPiv->uv"
            p_bad = t / "plan_bad.yaml"
            p_bad.write_text(yaml.safe_dump(d_bad), encoding="utf-8")
            with self.assertRaises(PlanValidationError) as ctx:
                load_plan(p_bad, seed_manifest=manifest_path)
            self.assertIn("does not match seed manifest equation", str(ctx.exception))

            # Unknown family not in manifest raises PlanValidationError.
            d_unknown = sample_plan_dict()
            d_unknown["points"][0]["family"] = "unknown_corpus/missing_case"
            p_unk = t / "plan_unk.yaml"
            p_unk.write_text(yaml.safe_dump(d_unknown), encoding="utf-8")
            with self.assertRaises(PlanValidationError) as ctx2:
                load_plan(p_unk, seed_manifest=manifest_path)
            self.assertIn("not found in seed manifest", str(ctx2.exception))


if __name__ == "__main__":
    unittest.main()
