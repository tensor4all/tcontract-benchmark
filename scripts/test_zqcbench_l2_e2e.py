#!/usr/bin/env python3
"""End-to-end mock tests for ZQCBench L2 runner (`plan`, `precheck`, `timing`, `report`).

Uses a temporary fake `zqcbench` executable written inside `TemporaryDirectory`.
Never invokes any real benchmark binary or compiles Rust code.

Run: python3 -m unittest scripts/test_zqcbench_l2_e2e.py
"""
from __future__ import annotations

import csv
import io
import json
import os
import pathlib
import stat
import sys
import tempfile
import unittest
from unittest import mock

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from zqcbench_l2 import CAP_BASIS, PLAN_SCHEMA, REPORT_SCHEMA, RUN_SCHEMA  # noqa: E402
from zqcbench_l2.cli import main as cli_main  # noqa: E402
from zqcbench_l2.evidence import EXPECTED_CENSUS_COLUMNS, EXPECTED_TIMING_COLUMNS  # noqa: E402
from zqcbench_l2.plan import load_plan  # noqa: E402
from zqcbench_l2.report import (  # noqa: E402
    MOCK_BANNER,
    VERDICT_CONFIRMED,
    VERDICT_UNINFORMATIVE,
    VERDICT_UNRESOLVED,
    ReportError,
    build_report,
    render_markdown,
    write_report_outputs,
)
from zqcbench_l2.runner import (  # noqa: E402
    EXECUTION_STATUS_FAILED,
    EXECUTION_STATUS_OK,
    EXECUTION_STATUS_REFUSAL_MISMATCH,
    EXECUTION_STATUS_REFUSED_BY_POLICY,
    EXECUTION_STATUS_REFUSED_EXPECTED,
    EXECUTION_STATUS_TIMEOUT,
    ExecutionSafetyError,
    RunConfig,
    execute_session,
)

# Standalone fake `zqcbench` Python script written to a temp dir during tests.
FAKE_ZQCBENCH_SCRIPT = f"""#!{sys.executable}
import argparse
import csv
import json
import os
import pathlib
import sys
import time

TIMING_COLS = {list(EXPECTED_TIMING_COLUMNS)!r}
CENSUS_COLS = {list(EXPECTED_CENSUS_COLUMNS)!r}


def parse_args(argv):
    subcmd = argv[1]
    ap = argparse.ArgumentParser()
    ap.add_argument("--engines", default="plan,tblis")
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--tiers", default="1")
    ap.add_argument("--max-gib", type=float, default=48.0)
    ap.add_argument("--family", required=True)
    ap.add_argument("--dtype", default="c64,f64")
    ap.add_argument("--n", default="1")
    ap.add_argument("--batch", default="1")
    ap.add_argument("--control", default=None)
    ap.add_argument("--base", default=None)
    ap.add_argument("--call", default=None)
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--prime-ms", type=int, default=1500)
    ap.add_argument("--statistic", default="median")
    ap.add_argument("--csv", default=None)
    ap.add_argument("--census-csv", default=None)
    ap.add_argument("--regime", default=None)
    ap.add_argument("--base-seed", default=None)
    ap.add_argument("--rotate-rows", type=int, default=0)
    args = ap.parse_args(argv[2:])
    return subcmd, args


def write_rows(path, cols, rows):
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({{c: r.get(c, "") for c in cols}})


def main():
    # Verify thread env vars were stripped by runner.
    for var in ("OMP_NUM_THREADS", "RAYON_NUM_THREADS", "MKL_NUM_THREADS"):
        if var in os.environ:
            sys.stderr.write(f"ERROR: inherited thread env var {{var}} was not stripped\\n")
            return 9

    subcmd, args = parse_args(sys.argv)
    engines = [e for e in args.engines.split(",") if e]
    dtypes = [d for d in args.dtype.split(",") if d]
    family = args.family
    control = args.control or ""

    # Scenario triggers by family / control / max_gib.
    if family == "sim/timeout_case":
        time.sleep(2.0)
        return 0

    if family == "sim/above_cap_expected" and args.max_gib <= 0.1:
        ev = (
            f"l2_evidence=2; execution_status=above_cap; diagnostic_basis=whole_tensor; "
            f"control=scale; target=1; base_control=none; reference_tier=1; "
            f"reference_blocker=none; reference_blocker_detail=none; cap_policy=realized; "
            f"max_gib={{args.max_gib}}; cap_basis=operand_footprint_ABC; layout=A=P;B=vuPr;C=vur; "
            f"dtype=c64; value_source=seeded; layout_relation=base; "
            f"away_from_reference_extents=no; reason=NOT RUN: above --max-gib ({{args.max_gib}} GiB)"
        )
        sys.stdout.write(f"NOT RUN: {{family}}: above --max-gib ({{args.max_gib}} GiB)\\n")
        sys.stdout.write(f"L2: {{family}}: {{ev}}\\n")
        if args.census_csv:
            write_rows(args.census_csv, CENSUS_COLS, [
                {{
                    "regime": "zqcbench-l2", "family": f"{{family}}@l2={{control}}",
                    "dtype": "c64", "m": "1", "n": "1", "batch": "1",
                    "row": e, "threads": str(args.threads),
                    "status": "skipped", "note": ev,
                }}
                for e in engines
            ])
        return 3

    if family == "sim/malformed_refusal":
        pathlib.Path(args.census_csv).write_text("invalid,header\\ninvalid,row\\n", encoding="utf-8")
        sys.stderr.write("NOT RUN: above --max-gib\\n")
        return 3

    if family == "sim/policy_refused_case":
        ev = (
            f"l2_evidence=2; execution_status=refused_by_policy; "
            f"diagnostic_basis=abstract_equation_not_route_slice; "
            f"control=scale; target=1; base_control=none; reference_tier=2; "
            f"reference_blocker=plan_only; reference_blocker_detail=plan only (tier 2); "
            f"cap_policy=realized; max_gib={{args.max_gib}}; cap_basis=operand_footprint_ABC; "
            f"layout=A=P;B=vuPr;C=vur; dtype=c64; value_source=seeded; layout_relation=base; "
            f"away_from_reference_extents=no; reason=plan-only diagnostic must leave reference extents; scale=1 refused"
        )
        sys.stdout.write(f"NOT RUN: {{family}}: plan-only diagnostic must leave reference extents\\n")
        sys.stdout.write(f"L2: {{family}}: {{ev}}\\n")
        if args.census_csv:
            write_rows(args.census_csv, CENSUS_COLS, [
                {{
                    "regime": "zqcbench-l2", "family": f"{{family}}@l2={{control}}",
                    "dtype": "c64", "m": "1", "n": "1", "batch": "1",
                    "row": e, "threads": str(args.threads),
                    "status": "skipped", "note": ev,
                }}
                for e in engines
            ])
        return 3

    if family == "sim/refusal_unexpected_ok":
        # Buggy harness: ran even though test expected refusal!
        pass

    if family == "sim/exit0_empty_ok":
        if args.csv:
            write_rows(args.csv, TIMING_COLS, [])
        if args.census_csv:
            write_rows(args.census_csv, CENSUS_COLS, [])
        return 0

    if family == "sim/partial_engine_fail":
        # `plan` succeeds, `tblis` fails/skips on intrinsic dtype.
        timing = []
        census = []
        for e in engines:
            if e == "plan":
                ev_ok = (
                    "l2_evidence=2; execution_status=ok; diagnostic_basis=whole_tensor; "
                    "control=work; target=50000; cap_basis=operand_footprint_ABC; "
                    "value_source=seeded; layout_relation=base; away_from_reference_extents=yes; "
                    "footprint=1024; planner_route_base=packed; planner_route_selected=packed; "
                    "planner_route_changed=false"
                )
                timing.append({{
                    "case": f"{{family}}@l2={{control}}", "group": "sim", "dtype": "c64",
                    "engine": "plan", "threads": str(args.threads), "m": "1", "n": "1",
                    "macs": "1000", "seconds": "0.010", "spread": "0.005", "prepare_s": "0.0001",
                    "gflops": "1.0", "notes": f"call={{family}}; source=seeded; {{ev_ok}}",
                    "regime": "zqcbench-l2", "family": f"{{family}}@l2={{control}}",
                    "batch": "1", "row": "plan", "status": "ok",
                    "total_ms": "10.0", "per_item_us": "10000.0", "samples_ms": "[10.0, 10.02]",
                    "rayon_threads": str(args.threads), "vendor_threads": str(args.threads),
                }})
                census.append({{
                    "regime": "zqcbench-l2", "family": f"{{family}}@l2={{control}}",
                    "dtype": "c64", "m": "1", "n": "1", "batch": "1",
                    "row": "plan", "threads": str(args.threads), "status": "ok",
                    "note": ev_ok,
                }})
            else:
                ev_fail = (
                    "l2_evidence=2; execution_status=failed; diagnostic_basis=whole_tensor; "
                    "control=work; target=50000; reason=engine error: tblis mismatch"
                )
                timing.append({{
                    "case": f"{{family}}@l2={{control}}", "group": "sim", "dtype": "c64",
                    "engine": e, "threads": str(args.threads), "m": "1", "n": "1",
                    "regime": "zqcbench-l2", "family": f"{{family}}@l2={{control}}",
                    "batch": "1", "row": e, "status": "skipped",
                    "note": ev_fail,
                }})
                census.append({{
                    "regime": "zqcbench-l2", "family": f"{{family}}@l2={{control}}",
                    "dtype": "c64", "m": "1", "n": "1", "batch": "1",
                    "row": e, "threads": str(args.threads), "status": "skipped",
                    "note": ev_fail,
                }})
        if args.csv:
            write_rows(args.csv, TIMING_COLS, timing)
        if args.census_csv:
            write_rows(args.census_csv, CENSUS_COLS, census)
        return 0

    # Normal reference or L2 control scenarios (real `l2_evidence=2` field shape).
    is_l2 = bool(control)
    regime = "zqcbench-l2" if is_l2 else "zqcbench"
    cell_id = f"{{family}}@l2={{control}}" if is_l2 else family
    intrinsic = "f64" if (control == "dtype=f64" or family.endswith(".real")) else "c64"
    if control == "dtype=c64":
        intrinsic = "c64"

    # Choose synthetic timings + l2_evidence=2 per scenario.
    ms_by_engine = {{"plan": 20.0, "tblis": 18.0}}
    spread_val = 0.004
    layout_tag = "A=P;B=vuPr;C=vur" if is_l2 else "base"
    layout_rel = "base"
    away_val = "yes" if is_l2 else "no"
    plan_route = ("packed", "packed", "false")
    diag_basis = "whole_tensor"
    ev_ver = "2"
    extra_kv = []

    if control == "work=50000":
        ms_by_engine = {{"plan": 8.0, "tblis": 7.5}}
        extra_kv = ["control=work", "target=50000", "realized_extents=P:8,u:4,v:4", "footprint=4096", "mac=50000"]
    elif control == "work=99999":
        # Noise-floor / unresolved case: within 0.3% of 20.0 ms while spread is 2%.
        ms_by_engine = {{"plan": 20.05, "tblis": 18.04}}
        spread_val = 0.02
        extra_kv = ["control=work", "target=99999", "realized_extents=P:15,u:8,v:8", "footprint=16384", "mac=99999"]
    elif control == "work=11111":
        # Legacy v1 evidence row: runner must reject (requires l2_evidence=2).
        ev_ver = "1"
        away_val = "unverified"
        ms_by_engine = {{"plan": 10.0, "tblis": 9.5}}
        extra_kv = ["control=work", "target=11111", "realized_extents=P:8,u:4,v:4", "footprint=4096", "mac=11111"]
    elif control == "footprint=10000":
        # Footprint mismatch > 1% (realized 12000 vs requested 10000 -> 20% mismatch -> uninformative).
        ms_by_engine = {{"plan": 12.0, "tblis": 11.0}}
        extra_kv = ["control=footprint", "target=10000", "realized_extents=P:10,u:5,v:5", "footprint=12000", "mac=60000"]
    elif control == "layout=reverse":
        # Route changed from packed -> faer on `plan` (`tblis` gets not_applicable).
        ms_by_engine = {{"plan": 14.0, "tblis": 17.0}}
        layout_tag = "A=P;B=rPuv;C=ruv"
        layout_rel = "distinct"
        away_val = "no"
        plan_route = ("packed", "faer", "true")
        extra_kv = ["control=layout", "target=reverse", "realized_extents=P:16,u:8,v:8", "footprint=16384"]
    elif control == "layout=canonical":
        # Resolves to reference base tag with v2 `layout_relation=same_as_base`.
        ms_by_engine = {{"plan": 19.0, "tblis": 17.5}}
        layout_tag = "A=P;B=vuPr;C=vur"
        layout_rel = "same_as_base"
        away_val = "no"
        extra_kv = ["control=layout", "target=canonical", "realized_extents=P:16,u:8,v:8", "footprint=16384"]
    elif control == "layout=grouped:0":
        # Equivalent to an earlier non-base preset (`duplicate_of:reverse`).
        ms_by_engine = {{"plan": 13.5, "tblis": 12.5}}
        layout_tag = "A=P;B=rPuv;C=ruv"
        layout_rel = "duplicate_of:reverse"
        away_val = "no"
        extra_kv = ["control=layout", "target=grouped:0", "realized_extents=P:16,u:8,v:8", "footprint=16384"]
    elif control == "layout=interleaved":
        ms_by_engine = {{"plan": 26.0, "tblis": 24.0}}
        layout_tag = "A=uPv;B=uPv;C=uv"
        layout_rel = "distinct"
        away_val = "no"
        extra_kv = ["control=layout", "target=interleaved", "realized_extents=P:16,u:8,v:8", "footprint=16384"]
    elif control == "dtype=f64":
        ms_by_engine = {{"plan": 11.0, "tblis": 10.5}}
        layout_rel = "base"
        away_val = "no"
        extra_kv = ["control=dtype", "target=f64", "realized_extents=P:16,u:8,v:8", "footprint=8192"]
    elif control == "work=77777":
        # Identical realized_extents as reference -> insufficient distinct levels.
        ms_by_engine = {{"plan": 10.0, "tblis": 9.0}}
        away_val = "no"
        extra_kv = ["control=work", "target=77777", "realized_extents=P:16,u:8,v:8", "footprint=16384", "mac=77777"]
    elif control == "work=88888":
        # Missing @l2= / zqcbench-l2 identity bug.
        regime = "zqcbench"
        cell_id = family
        ms_by_engine = {{"plan": 10.0, "tblis": 9.0}}
    elif not is_l2:
        # Reference baseline (real harness: non-control rows have NO l2_evidence).
        if args.threads == 4:
            ms_by_engine = {{"plan": 6.0, "tblis": 5.5}}
        else:
            ms_by_engine = {{"plan": 20.0, "tblis": 18.0}}

    def build_l2_core(status_str):
        fields = [
            f"l2_evidence={{ev_ver}}",
            f"execution_status={{status_str}}",
            f"diagnostic_basis={{diag_basis}}",
            *extra_kv,
            "base_control=" + (args.base or "none"),
            "reference_tier=" + str(args.tiers),
            "reference_blocker=none",
            "reference_blocker_detail=none",
            "cap_policy=realized",
            f"max_gib={{args.max_gib}}",
            "cap_basis=operand_footprint_ABC",
            f"layout={{layout_tag}}",
            f"dtype={{intrinsic}}",
            "value_source=seeded",
            f"layout_relation={{layout_rel}}",
            "reference_extents=P:16,u:8,v:8",
            f"away_from_reference_extents={{away_val}}",
        ]
        return "; ".join(fields)

    def route_note(eng_name):
        if eng_name == "plan":
            return (
                f"planner_route_base={{plan_route[0]}}; "
                f"planner_route_selected={{plan_route[1]}}; "
                f"planner_route_changed={{plan_route[2]}}"
            )
        return (
            "planner_route_base=not_applicable; "
            "planner_route_selected=not_applicable; "
            "planner_route_changed=not_applicable"
        )

    timing_rows = []
    census_rows = []

    for dt in dtypes:
        for eng in engines:
            if dt == intrinsic:
                ms = ms_by_engine.get(eng, 15.0)
                samples = [round(ms * (1.0 - spread_val / 2.0), 4), ms, round(ms * (1.0 + spread_val / 2.0), 4)]
                if is_l2 and control != "work=88888":
                    core = build_l2_core("ok")
                    rn = route_note(eng)
                    row_notes = f"call={{family}}; source=seeded; {{core}}; {{rn}}; avx512.c64.planar.16x6"
                    census_note = f"{{core}}; {{rn}}"
                else:
                    row_notes = f"call={{family}}; source=seeded; avx512.c64.planar.16x6"
                    census_note = ""
                timing_rows.append({{
                    "case": cell_id, "group": family.split("/")[0], "dtype": dt,
                    "engine": eng, "threads": str(args.threads),
                    "m": "1", "n": "1", "k": "", "macs": "100000",
                    "seconds": f"{{ms / 1000.0:.6f}}", "spread": f"{{spread_val:.4f}}",
                    "prepare_s": "0.000100", "gflops": "50.0",
                    "regular_a": "1.0", "regular_b": "1.0",
                    "notes": row_notes, "regime": regime, "family": cell_id,
                    "order": "", "batch": "1", "row": eng, "status": "ok", "note": "",
                    "total_ms": f"{{ms:.6f}}", "per_item_us": f"{{ms * 1000.0:.3f}}",
                    "samples_ms": json.dumps(samples),
                    "rayon_threads": str(args.threads), "vendor_threads": str(args.threads),
                    "case_m": "16", "case_n": "16", "case_k": "64",
                    "layout": layout_tag, "base_case": family,
                }})
                census_rows.append({{
                    "regime": regime, "family": cell_id, "dtype": dt, "order": "",
                    "m": "1", "n": "1", "k": "", "batch": "1", "row": eng,
                    "threads": str(args.threads), "status": "ok",
                    "note": census_note,
                }})
            else:
                if control.startswith("dtype="):
                    skip_reason = f"not the dtype control's target ({{intrinsic}})"
                else:
                    skip_reason = f"not the row's storage type ({{intrinsic}})"
                skip_note = (
                    f"{{build_l2_core('not_applicable')}}; reason={{skip_reason}}"
                    if (is_l2 and control != "work=88888")
                    else skip_reason
                )
                timing_rows.append({{
                    "case": cell_id, "group": family.split("/")[0], "dtype": dt,
                    "engine": eng, "threads": str(args.threads),
                    "m": "1", "n": "1", "k": "", "regime": regime, "family": cell_id,
                    "batch": "1", "row": eng, "status": "skipped", "note": skip_note,
                    "layout": layout_tag, "base_case": family,
                }})
                census_rows.append({{
                    "regime": regime, "family": cell_id, "dtype": dt, "order": "",
                    "m": "1", "n": "1", "k": "", "batch": "1", "row": eng,
                    "threads": str(args.threads), "status": "skipped", "note": skip_note,
                }})

    if subcmd == "run" and args.csv:
        write_rows(args.csv, TIMING_COLS, timing_rows)
    if args.census_csv:
        write_rows(args.census_csv, CENSUS_COLS, census_rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
"""


def write_fake_binary(path: pathlib.Path) -> pathlib.Path:
    path.write_text(FAKE_ZQCBENCH_SCRIPT, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


def full_e2e_plan_dict() -> dict:
    return {
        "schema": PLAN_SCHEMA,
        "name": "mock-l2-e2e",
        "defaults": {
            "reps": 3,
            "prime_ms": 100,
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
                "question": "Same-session 1-thread reference baseline.",
            },
            {
                "id": "work_confirmed",
                "knob": "work",
                "family": "pbc_r_ri_gdf_hf_corpus/coulomb.matrix",
                "tiers": [1],
                "control": "work=50000",
                "threads": 1,
                "max_gib": 16.0,
                "expect": "run",
                "pair_with": "ref_coulomb_t1",
                "question": "Work reduction clearly separates from reference.",
            },
            {
                "id": "work_unresolved",
                "knob": "work",
                "family": "pbc_r_ri_gdf_hf_corpus/coulomb.matrix",
                "tiers": [1],
                "control": "work=99999",
                "threads": 1,
                "max_gib": 16.0,
                "expect": "run",
                "pair_with": "ref_coulomb_t1",
                "question": "Small difference inside spread must be unresolved.",
            },
            {
                "id": "footprint_mismatch_gate",
                "knob": "footprint",
                "family": "pbc_r_ri_gdf_hf_corpus/coulomb.matrix",
                "tiers": [1],
                "control": "footprint=10000",
                "threads": 1,
                "max_gib": 16.0,
                "expect": "run",
                "pair_with": "ref_coulomb_t1",
                "question": "Footprint mismatch > 1% must be marked uninformative.",
            },
            {
                "id": "layout_route_changed",
                "knob": "layout",
                "family": "pbc_r_ri_gdf_hf_corpus/coulomb.matrix",
                "tiers": [1],
                "control": "layout=reverse",
                "threads": 1,
                "max_gib": 16.0,
                "expect": "run",
                "pair_with": "ref_coulomb_t1",
                "question": "Route change invalidates pure packing verdict but reports layout+route total effect.",
            },
            {
                "id": "layout_duplicate",
                "knob": "layout",
                "family": "pbc_r_ri_gdf_hf_corpus/coulomb.matrix",
                "tiers": [1],
                "control": "layout=canonical",
                "threads": 1,
                "max_gib": 16.0,
                "expect": "run",
                "pair_with": "ref_coulomb_t1",
                "question": "Duplicate layout must be marked uninformative.",
            },
            {
                "id": "threads_t4",
                "knob": "threads",
                "family": "pbc_r_ri_gdf_hf_corpus/coulomb.matrix",
                "tiers": [1],
                "threads": 4,
                "max_gib": 16.0,
                "expect": {"outcome": "run", "intrinsic_dtype": "c64", "is_reference": True},
                "pair_with": "ref_coulomb_t1",
                "question": "4-thread scaling distinguishes from 1-thread baseline.",
            },
            {
                "id": "guard_above_cap",
                "knob": "guard",
                "family": "sim/above_cap_expected",
                "tiers": [1],
                "control": "scale=1.0",
                "threads": 1,
                "max_gib": 0.05,
                "expect": {
                    "outcome": "refuse",
                    "exit_codes": [1, 3],
                    "reason_contains": ["above --max-gib"],
                },
                "question": "Operand footprint guard refuses above max_gib.",
            },
            {
                "id": "guard_refusal_mismatch",
                "knob": "refusal",
                "family": "sim/refusal_unexpected_ok",
                "tiers": [1],
                "control": "work=50000",
                "threads": 1,
                "max_gib": 16.0,
                "expect": {
                    "outcome": "refuse",
                    "exit_codes": [1, 2, 3],
                    "reason_contains": ["must refuse"],
                },
                "question": "Unexpectedly succeeding refusal point must trigger refusal_mismatch alert.",
            },
            {
                "id": "bug_exit0_empty",
                "knob": "work",
                "family": "sim/exit0_empty_ok",
                "tiers": [1],
                "control": "work=50000",
                "threads": 1,
                "max_gib": 16.0,
                "expect": "run",
                "pair_with": "ref_coulomb_t1",
                "question": "Exit 0 with 0 ok rows must be classified as failed.",
            },
            {
                "id": "bug_partial_engine",
                "knob": "work",
                "family": "sim/partial_engine_fail",
                "tiers": [1],
                "control": "work=50000",
                "threads": 1,
                "max_gib": 16.0,
                "expect": "run",
                "pair_with": "ref_coulomb_t1",
                "question": "Partial engine failure must never merge into timing stats.",
            },
        ],
    }


def _full_plan() -> dict:
    plan = full_e2e_plan_dict()
    for pt in plan["points"]:
        if pt["family"] == "pbc_r_ri_gdf_hf_corpus/coulomb.matrix":
            pt["equation"] = "P,rPuv->ruv"
    plan["points"].extend([
        {
            "id": "work_same_extents", "knob": "work",
            "family": "pbc_r_ri_gdf_hf_corpus/coulomb.matrix", "tiers": [1],
            "control": "work=77777", "threads": 1, "max_gib": 16.0, "expect": "run",
            "pair_with": "ref_coulomb_t1", "equation": "P,rPuv->ruv",
            "question": "Realized extents equal to reference must be uninformative.",
        },
        {
            "id": "layout_interleaved_ok", "knob": "layout",
            "family": "pbc_r_ri_gdf_hf_corpus/coulomb.matrix", "tiers": [1],
            "control": "layout=interleaved", "threads": 1, "max_gib": 16.0, "expect": "run",
            "pair_with": "ref_coulomb_t1", "equation": "P,rPuv->ruv",
            "question": "Same-route non-duplicate layout pair with equation passes identity gates.",
        },
    ])
    return plan


class TestSafetyBoundaries(unittest.TestCase):
    def test_refuses_without_execute_flag(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = pathlib.Path(tmp)
            fake_bin = write_fake_binary(t / "zqcbench")
            plan_path = t / "plan.yaml"
            plan_path.write_text(yaml.safe_dump(_full_plan()), encoding="utf-8")
            plan = load_plan(plan_path)
            with self.assertRaises(ExecutionSafetyError) as ctx:
                execute_session(
                    RunConfig(
                        plan=plan,
                        binary=fake_bin,
                        out_dir=t / "out",
                        phase="timing",
                        execute=False,
                        mode="mock",
                    )
                )
            self.assertIn("--execute", str(ctx.exception))

    def test_real_mode_requires_profile_and_wrapper(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = pathlib.Path(tmp)
            fake_bin = write_fake_binary(t / "zqcbench")
            plan_path = t / "plan.yaml"
            plan_path.write_text(yaml.safe_dump(_full_plan()), encoding="utf-8")
            plan = load_plan(plan_path)

            with self.assertRaises(ExecutionSafetyError) as ctx1:
                execute_session(
                    RunConfig(
                        plan=plan,
                        binary=fake_bin,
                        out_dir=t / "out1",
                        phase="precheck",
                        execute=True,
                        mode="real",
                        profile=None,
                    )
                )
            self.assertIn("--profile", str(ctx1.exception))

            with self.assertRaises(ExecutionSafetyError) as ctx2:
                execute_session(
                    RunConfig(
                        plan=plan,
                        binary=fake_bin,
                        out_dir=t / "out2",
                        phase="timing",
                        execute=True,
                        mode="real",
                        profile="epyc-9575f",
                        wrapper=None,
                    )
                )
            self.assertIn("--wrapper", str(ctx2.exception))

    def test_refuses_output_inside_v2_results_or_result_v2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = pathlib.Path(tmp)
            fake_bin = write_fake_binary(t / "zqcbench")
            plan_path = t / "plan.yaml"
            plan_path.write_text(yaml.safe_dump(_full_plan()), encoding="utf-8")
            plan = load_plan(plan_path)
            for forbidden in (t / "data" / "v2-results" / "zqcbench" / "x", t / "result-v2" / "x"):
                with self.assertRaises(ExecutionSafetyError):
                    execute_session(
                        RunConfig(
                            plan=plan,
                            binary=fake_bin,
                            out_dir=forbidden,
                            phase="precheck",
                            execute=True,
                            mode="mock",
                        )
                    )

    def test_report_output_refuses_v2_publication_paths(self) -> None:
        from zqcbench_l2.report import write_report_outputs
        from zqcbench_l2.runner import RunConfig, execute_session
        from zqcbench_l2.plan import load_plan
        with tempfile.TemporaryDirectory() as tmp:
            t = pathlib.Path(tmp)
            for forbidden in (t / "result-v2" / "x", t / "data" / "v2-results" / "x"):
                with self.assertRaises(ExecutionSafetyError):
                    write_report_outputs({}, forbidden)
                self.assertFalse(forbidden.exists())
            fake_bin = write_fake_binary(t / "zqcbench")
            plan_path = t / "plan.yaml"
            plan_path.write_text(yaml.safe_dump(_full_plan()), encoding="utf-8")
            run_dir = t / "ok-run"
            execute_session(RunConfig(
                plan=load_plan(plan_path), binary=fake_bin, out_dir=run_dir,
                phase="timing", execute=True, mode="mock",
            ))
            buf = io.StringIO()
            with mock.patch("sys.stderr", buf):
                rc = cli_main([
                    "report", "--run-dir", str(run_dir),
                    "--out-dir", str(t / "result-v2" / "out"),
                ])
            self.assertEqual(rc, 2)
            self.assertIn("refusing to write", buf.getvalue())


class TestMockEndToEndWorkflow(unittest.TestCase):
    def _setup_fake_tblis(self, base: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path]:
        tblis_root = base / "tblis"
        (tblis_root / "lib").mkdir(parents=True)
        (tblis_root / "lib" / "libtblis.so").write_bytes(b"FAKE_TBLIS_SO_BYTES_V2")
        providers = base / "tblis-providers.json"
        providers.write_text(
            json.dumps([{"name": "tblis", "version": "2.0", "commit": "abc123"}]),
            encoding="utf-8",
        )
        return tblis_root, providers

    def _run_points(self, out: pathlib.Path, points: list[dict]) -> dict:
        plan = _full_plan()
        plan["points"] = points
        path = out.with_suffix(".yaml")
        path.write_text(yaml.safe_dump(plan), encoding="utf-8")
        return execute_session(RunConfig(
            plan=load_plan(path), binary=write_fake_binary(out.parent / "zqcbench"),
            out_dir=out, phase="timing", execute=True, mode="mock",
        ))

    def test_report_rejects_point_id_collision(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            one, two = pathlib.Path(tmp) / "one", pathlib.Path(tmp) / "two"
            point = _full_plan()["points"][0]
            self._run_points(one, [point])
            self._run_points(two, [dict(point, threads=4)])
            with self.assertRaises(ReportError) as error:
                build_report([one, two])
            for text in (point["id"], str(one), str(two)):
                self.assertIn(text, str(error.exception))

    def test_duplicate_thread_levels_do_not_satisfy_min_levels(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp) / "run"
            points = {p["id"]: p for p in _full_plan()["points"]}
            target = dict(points["threads_t4"], min_levels=3)
            self._run_points(out, [points[target["pair_with"]], target,
                                   dict(target, id="threads_t4_duplicate")])
            pair = next(p for p in build_report([out])["pairs"]
                        if p["target_id"] == target["id"] and p["engine"] == "plan")
            self.assertEqual(pair["verdict"], VERDICT_UNINFORMATIVE)
            self.assertIn("2 < required min_levels=3", pair["verdict_reason"])

    def test_dtype_levels_use_timing_rows_without_dtype_expectations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp) / "run"
            base = dict(_full_plan()["points"][0], expect="run")
            target = dict(base, id="dtype_f64", knob="dtype", control="dtype=f64",
                          pair_with=base["id"], min_levels=2)
            self._run_points(out, [base, target])
            pair = next(p for p in build_report([out])["pairs"] if p["engine"] == "plan")
            self.assertIn(pair["verdict"], (VERDICT_CONFIRMED, VERDICT_UNRESOLVED))

    def test_equal_footprint_does_not_hide_layout_extent_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp) / "run"
            points = {p["id"]: p for p in _full_plan()["points"]}
            base = dict(points["layout_route_changed"], pair_with=None)
            target = dict(points["layout_interleaved_ok"], pair_with=base["id"])
            manifest = self._run_points(out, [base, target])
            for inv in manifest["invocations"]:
                if inv["point_id"] == base["id"]:
                    path = out / inv["csv_path"]
                    text = path.read_text(encoding="utf-8")
                    self.assertIn("realized_extents=P:16,u:8,v:8", text)
                    path.write_text(text.replace("realized_extents=P:16,u:8,v:8",
                                                 "realized_extents=P:16,u:4,v:16"), encoding="utf-8")
            report = build_report([out])
            self.assertEqual([p["evidence"]["footprint"] for p in report["points"]], [16384, 16384])
            pair = next(p for p in report["pairs"] if p["engine"] == "plan")
            self.assertEqual(pair["verdict"], VERDICT_UNINFORMATIVE)
            self.assertIn("realized extents differ", pair["verdict_reason"])

    def test_expected_refusal_rejects_unparseable_csv(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp) / "run"
            point = next(p for p in _full_plan()["points"] if p["id"] == "guard_above_cap")
            manifest = self._run_points(out, [dict(point, family="sim/malformed_refusal")])
            inv = manifest["invocations"][0]
            self.assertEqual(inv["execution_status"], EXECUTION_STATUS_REFUSAL_MISMATCH)
            self.assertIn("CSV parse error", " ".join(inv["status_reasons"]))
            self.assertTrue(build_report([out])["refusal_checks"][0]["alert"])

    def test_full_mock_precheck_timing_and_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = pathlib.Path(tmp)
            fake_bin = write_fake_binary(t / "zqcbench")
            plan_path = t / "plan.yaml"
            plan_path.write_text(yaml.safe_dump(_full_plan()), encoding="utf-8")
            tblis_root, providers_json = self._setup_fake_tblis(t)

            precheck_out = t / "run-precheck"
            timing_out = t / "run-timing"
            report_out = t / "report-out"

            # Inject thread env vars to confirm runner strips them from child env.
            with mock.patch.dict(os.environ, {"OMP_NUM_THREADS": "12", "RAYON_NUM_THREADS": "12"}):
                rc_pre = cli_main([
                    "precheck",
                    "--plan", str(plan_path),
                    "--binary", str(fake_bin),
                    "--out", str(precheck_out),
                    "--execute",
                    "--mode", "mock",
                    "--profile", "wsl-mock",
                    "--harness-commit", "deadbeef1234567890",
                    "--tblis-root", str(tblis_root),
                    "--tblis-providers-json", str(providers_json),
                ])
                self.assertEqual(rc_pre, 0)

                rc_tim = cli_main([
                    "timing",
                    "--plan", str(plan_path),
                    "--binary", str(fake_bin),
                    "--out", str(timing_out),
                    "--execute",
                    "--mode", "mock",
                    "--profile", "wsl-mock",
                    "--harness-commit", "deadbeef1234567890",
                    "--tblis-root", str(tblis_root),
                    "--tblis-providers-json", str(providers_json),
                ])
                self.assertEqual(rc_tim, 0)

            manifest = json.loads((timing_out / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["schema"], RUN_SCHEMA)
            self.assertEqual(manifest["mode"], "mock")
            self.assertEqual(manifest["cap_basis"], CAP_BASIS)
            self.assertIsNotNone(manifest["binary"]["sha256"])
            self.assertIsNotNone(manifest["tblis"]["libtblis_sha256"])
            self.assertTrue((timing_out / "tblis-providers.json").is_file())
            self.assertFalse((timing_out / "run.yaml").exists())

            # Check execution statuses in manifest.
            by_point = {}
            for inv in manifest["invocations"]:
                by_point.setdefault(inv["point_id"], []).append(inv)
            self.assertEqual(by_point["ref_coulomb_t1"][0]["execution_status"], EXECUTION_STATUS_OK)
            self.assertEqual(by_point["guard_above_cap"][0]["execution_status"], EXECUTION_STATUS_REFUSED_EXPECTED)
            self.assertEqual(by_point["guard_refusal_mismatch"][0]["execution_status"], EXECUTION_STATUS_REFUSAL_MISMATCH)
            self.assertEqual(by_point["bug_exit0_empty"][0]["execution_status"], EXECUTION_STATUS_FAILED)
            self.assertEqual(by_point["bug_partial_engine"][0]["execution_status"], EXECUTION_STATUS_FAILED)

            # Generate offline report via CLI.
            rc_rep = cli_main([
                "report",
                "--run-dir", str(timing_out),
                "--out-dir", str(report_out),
            ])
            self.assertEqual(rc_rep, 0)

            md = (report_out / "report.md").read_text(encoding="utf-8")
            summary = json.loads((report_out / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["schema"], REPORT_SCHEMA)
            self.assertTrue(summary["is_mock"])
            self.assertIn("MOCK / NOT MEASUREMENT EVIDENCE", md)
            self.assertIn(MOCK_BANNER, md)
            self.assertIn("confirmed", summary["summary"]["verdict_note"])
            self.assertNotIn("no difference", md.lower())
            self.assertNotIn("无差异", md)

            # Verify partial/failed rows were NEVER merged into timing summary!
            pts = {p["point_id"]: p for p in summary["points"]}
            self.assertEqual(pts["bug_exit0_empty"]["engines"], {})
            self.assertEqual(pts["bug_partial_engine"]["engines"], {})
            self.assertTrue(pts["work_confirmed"]["engines"]["plan"]["samples_ms_by_pass"])

            # Verify pair verdicts.
            pairs = {(p["target_id"], p["engine"]): p for p in summary["pairs"]}
            self.assertEqual(pairs[("work_confirmed", "plan")]["verdict"], VERDICT_CONFIRMED)
            self.assertEqual(pairs[("threads_t4", "plan")]["verdict"], VERDICT_CONFIRMED)
            self.assertEqual(pairs[("work_unresolved", "plan")]["verdict"], VERDICT_UNRESOLVED)
            self.assertEqual(pairs[("footprint_mismatch_gate", "plan")]["verdict"], VERDICT_UNINFORMATIVE)
            self.assertIn("mismatch", pairs[("footprint_mismatch_gate", "plan")]["verdict_reason"])
            self.assertEqual(pairs[("layout_duplicate", "plan")]["verdict"], VERDICT_UNINFORMATIVE)
            self.assertIn("duplicate", pairs[("layout_duplicate", "plan")]["verdict_reason"])
            self.assertEqual(pairs[("work_same_extents", "plan")]["verdict"], VERDICT_UNINFORMATIVE)
            self.assertEqual(pairs[("layout_interleaved_ok", "plan")]["verdict"], VERDICT_CONFIRMED)

            # Layout route change: pure packing verdict is uninformative, but descriptive total effect is present!
            route_pair = pairs[("layout_route_changed", "plan")]
            self.assertEqual(route_pair["verdict"], VERDICT_UNINFORMATIVE)
            self.assertIsNotNone(route_pair["layout_plus_route_effect"])
            self.assertEqual(route_pair["layout_plus_route_effect"]["route_base"], "packed")
            self.assertEqual(route_pair["layout_plus_route_effect"]["route_selected"], "faer")

            # Failed endpoints excluded from timing verdicts.
            self.assertEqual(pairs[("bug_exit0_empty", "plan")]["verdict"], VERDICT_UNINFORMATIVE)
            self.assertEqual(pairs[("bug_partial_engine", "plan")]["verdict"], VERDICT_UNINFORMATIVE)

            # Refusal checks: 1 expected, 1 mismatch alert.
            ref_by_id = {r["point_id"]: r for r in summary["refusal_checks"]}
            self.assertEqual(ref_by_id["guard_above_cap"]["verdict"], VERDICT_CONFIRMED)
            self.assertFalse(ref_by_id["guard_above_cap"]["alert"])
            self.assertEqual(ref_by_id["guard_refusal_mismatch"]["verdict"], VERDICT_UNINFORMATIVE)
            self.assertTrue(ref_by_id["guard_refusal_mismatch"]["alert"])

            # CSV files exist and parse cleanly.
            with (report_out / "summary.csv").open("r", encoding="utf-8") as fh:
                s_rows = list(csv.DictReader(fh))
            self.assertTrue(all(r["mode"] == "mock" for r in s_rows))
            with (report_out / "pairs.csv").open("r", encoding="utf-8") as fh:
                p_rows = list(csv.DictReader(fh))
            self.assertTrue(len(p_rows) >= 6)

    def test_layout_gate_uninformative_when_reference_tag_missing(self) -> None:
        from zqcbench_l2.plan import load_plan
        from zqcbench_l2.report import build_report
        from zqcbench_l2.runner import RunConfig, execute_session
        with tempfile.TemporaryDirectory() as tmp:
            t = pathlib.Path(tmp)
            fake_bin = write_fake_binary(t / "zqcbench")
            pd = _full_plan()
            for pt in pd["points"]:
                pt.pop("equation", None)
            pp = t / "plan.yaml"
            pp.write_text(yaml.safe_dump(pd), encoding="utf-8")
            run_dir = t / "run"
            execute_session(RunConfig(
                plan=load_plan(pp), binary=fake_bin, out_dir=run_dir,
                phase="timing", execute=True, mode="mock",
            ))
            rep = build_report([run_dir])
            pairs = {(p["target_id"], p["engine"]): p for p in rep["pairs"]}
            self.assertEqual(pairs[("layout_interleaved_ok", "plan")]["verdict"], VERDICT_UNINFORMATIVE)
            self.assertIn("not evaluable", pairs[("layout_interleaved_ok", "plan")]["verdict_reason"])

    def test_timeout_handling(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = pathlib.Path(tmp)
            fake_bin = write_fake_binary(t / "zqcbench")
            plan_dict = {
                "schema": PLAN_SCHEMA,
                "name": "timeout-test",
                "defaults": {"passes": 1, "engines": ["plan"], "threads": 1, "max_gib": 4.0},
                "points": [{
                    "id": "slow_pt",
                    "knob": "work",
                    "family": "sim/timeout_case",
                    "tiers": [1],
                    "control": "work=1",
                    "expect": "run",
                    "question": "Verify timeout classification.",
                }],
            }
            plan_path = t / "plan.yaml"
            plan_path.write_text(yaml.safe_dump(plan_dict), encoding="utf-8")
            manifest = execute_session(
                RunConfig(
                    plan=load_plan(plan_path),
                    binary=fake_bin,
                    out_dir=t / "out",
                    phase="timing",
                    execute=True,
                    mode="mock",
                    timeout_s=0.2,
                )
            )
            self.assertEqual(manifest["invocations"][0]["execution_status"], EXECUTION_STATUS_TIMEOUT)
            self.assertTrue(manifest["invocations"][0]["timed_out"])

    def test_report_refuses_mixing_mock_and_real_and_cross_revision(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = pathlib.Path(tmp)
            fake_bin = write_fake_binary(t / "zqcbench")
            plan_dict = {
                "schema": PLAN_SCHEMA,
                "name": "isolation-test",
                "defaults": {"passes": 1, "engines": ["plan"], "threads": 1, "max_gib": 4.0},
                "points": [{
                    "id": "ref_pt",
                    "knob": "reference",
                    "family": "pbc_r_ri_gdf_hf_corpus/coulomb.matrix",
                    "tiers": [1],
                    "expect": {"outcome": "run", "intrinsic_dtype": "c64", "is_reference": True},
                    "question": "Reference baseline.",
                }],
            }
            plan_path = t / "plan.yaml"
            plan_path.write_text(yaml.safe_dump(plan_dict), encoding="utf-8")
            plan = load_plan(plan_path)

            run_mock = t / "run-mock"
            execute_session(
                RunConfig(
                    plan=plan, binary=fake_bin, out_dir=run_mock, phase="timing",
                    execute=True, mode="mock", harness_commit_override="aaaa1111",
                )
            )
            run_mock_rev2 = t / "run-mock-rev2"
            execute_session(
                RunConfig(
                    plan=plan, binary=fake_bin, out_dir=run_mock_rev2, phase="timing",
                    execute=True, mode="mock", harness_commit_override="bbbb2222",
                )
            )

            # Synthesize a "real" manifest copy to test strict mock+real refusal.
            run_real = t / "run-real"
            run_real.mkdir()
            m_real = json.loads((run_mock / "manifest.json").read_text(encoding="utf-8"))
            m_real["mode"] = "real"
            (run_real / "manifest.json").write_text(json.dumps(m_real), encoding="utf-8")

            with self.assertRaises(ReportError) as ctx_mix:
                build_report([run_mock, run_real])
            self.assertIn("refusing to mix 'mock' and 'real'", str(ctx_mix.exception))

            # Cross-revision pairing refused by default.
            with self.assertRaises(ReportError) as ctx_rev:
                build_report([run_mock, run_mock_rev2])
            self.assertIn("different tcontract-rs commits or binary SHA-256", str(ctx_rev.exception))

            # External L1 run.yaml with mismatched commit refused by default.
            ext_l1 = t / "l1-run.yaml"
            ext_l1.write_text(
                yaml.safe_dump({
                    "library": {"commit": "cccc3333"},
                    "binary": {"sha256": "0" * 64},
                    "suite_id": "zqcbench",
                    "target_profile": "epyc-9575f",
                }),
                encoding="utf-8",
            )
            with self.assertRaises(ReportError):
                build_report([run_mock], external_l1_baselines=[ext_l1])

            # Explicit override with reason succeeds and stamps prominent warning.
            rep = build_report(
                [run_mock],
                external_l1_baselines=[ext_l1],
                allow_cross_revision_override=True,
                override_reason="manual diagnostic cross-check approved by maintainer",
            )
            self.assertTrue(rep["provenance"]["cross_revision_override"])
            md = render_markdown(rep)
            self.assertIn("CROSS-REVISION OVERRIDE ACTIVE", md)
            self.assertIn("manual diagnostic cross-check", md)

    def test_insufficient_levels_missing_l2_tag_and_route_override(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = pathlib.Path(tmp)
            fake_bin = write_fake_binary(t / "zqcbench")
            plan_dict = {
                "schema": PLAN_SCHEMA,
                "name": "edge-gates-test",
                "defaults": {
                    "passes": 1,
                    "engines": ["plan"],
                    "threads": 1,
                    "max_gib": 16.0,
                },
                "points": [
                    {
                        "id": "ref_pt",
                        "knob": "reference",
                        "family": "pbc_r_ri_gdf_hf_corpus/coulomb.matrix",
                        "tiers": [1],
                        "equation": "P,rPuv->ruv",
                        "expect": {"outcome": "run", "intrinsic_dtype": "c64", "is_reference": True},
                        "question": "Reference baseline.",
                    },
                    {
                        "id": "same_extents_work",
                        "knob": "work",
                        "family": "pbc_r_ri_gdf_hf_corpus/coulomb.matrix",
                        "tiers": [1],
                        "control": "work=77777",
                        "expect": "run",
                        "pair_with": "ref_pt",
                        "question": "Identical realized extents should be uninformative.",
                    },
                    {
                        "id": "missing_l2_identity",
                        "knob": "work",
                        "family": "pbc_r_ri_gdf_hf_corpus/coulomb.matrix",
                        "tiers": [1],
                        "control": "work=88888",
                        "expect": "run",
                        "question": "Control point missing @l2= / zqcbench-l2 must fail.",
                    },
                    {
                        "id": "min_levels_not_met",
                        "knob": "aspect",
                        "family": "pbc_r_ri_gdf_hf_corpus/coulomb.matrix",
                        "tiers": [1],
                        "control": "work=50000",
                        "expect": "run",
                        "pair_with": "ref_pt",
                        "min_levels": 3,
                        "question": "Only 2 levels present when 3 required -> uninformative.",
                    },
                    {
                        "id": "layout_route_allowed",
                        "knob": "layout",
                        "family": "pbc_r_ri_gdf_hf_corpus/coulomb.matrix",
                        "tiers": [1],
                        "control": "layout=reverse",
                        "expect": "run",
                        "pair_with": "ref_pt",
                        "allow_route_change_for_layout_packing": True,
                        "equation": "P,rPuv->ruv",
                        "question": "Explicitly allowing route change permits confirmed verdict.",
                    },
                ],
            }
            plan_path = t / "plan.yaml"
            plan_path.write_text(yaml.safe_dump(plan_dict), encoding="utf-8")
            run_out = t / "run-edge"
            manifest = execute_session(
                RunConfig(
                    plan=load_plan(plan_path),
                    binary=fake_bin,
                    out_dir=run_out,
                    phase="timing",
                    execute=True,
                    mode="mock",
                )
            )
            by_pt = {inv["point_id"]: inv for inv in manifest["invocations"]}
            self.assertEqual(by_pt["missing_l2_identity"]["execution_status"], EXECUTION_STATUS_FAILED)
            self.assertTrue(
                any("@l2=" in r for r in by_pt["missing_l2_identity"]["status_reasons"])
            )

            rep = build_report([run_out])
            pairs = {(p["target_id"], p["engine"]): p for p in rep["pairs"]}
            self.assertEqual(pairs[("same_extents_work", "plan")]["verdict"], VERDICT_UNINFORMATIVE)
            self.assertIn("identical", pairs[("same_extents_work", "plan")]["verdict_reason"])
            self.assertEqual(pairs[("min_levels_not_met", "plan")]["verdict"], VERDICT_UNINFORMATIVE)
            self.assertIn("min_levels=3", pairs[("min_levels_not_met", "plan")]["verdict_reason"])
            self.assertEqual(pairs[("layout_route_allowed", "plan")]["verdict"], VERDICT_CONFIRMED)
            self.assertIsNotNone(pairs[("layout_route_allowed", "plan")]["layout_plus_route_effect"])

    def test_v2_layout_relation_refused_by_policy_dtype_and_v1_rejection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = pathlib.Path(tmp)
            fake_bin = write_fake_binary(t / "zqcbench")
            plan_dict = {
                "schema": PLAN_SCHEMA,
                "name": "v2-contract-test",
                "defaults": {
                    "passes": 1,
                    "engines": ["plan", "tblis"],
                    "threads": 1,
                    "max_gib": 16.0,
                },
                "points": [
                    {
                        "id": "ref_pt",
                        "knob": "reference",
                        "family": "pbc_r_ri_gdf_hf_corpus/coulomb.matrix",
                        "tiers": [1],
                        "equation": "P,rPuv->ruv",
                        "expect": {"outcome": "run", "intrinsic_dtype": "c64", "is_reference": True},
                        "question": "Reference baseline.",
                    },
                    {
                        "id": "layout_same_base",
                        "knob": "layout",
                        "family": "pbc_r_ri_gdf_hf_corpus/coulomb.matrix",
                        "tiers": [1],
                        "control": "layout=canonical",
                        "equation": "P,rPuv->ruv",
                        "expect": "run",
                        "pair_with": "ref_pt",
                        "question": "layout_relation=same_as_base must be uninformative.",
                    },
                    {
                        "id": "layout_dup_preset",
                        "knob": "layout",
                        "family": "pbc_r_ri_gdf_hf_corpus/coulomb.matrix",
                        "tiers": [1],
                        "control": "layout=grouped:0",
                        "equation": "P,rPuv->ruv",
                        "expect": "run",
                        "pair_with": "ref_pt",
                        "question": "layout_relation=duplicate_of:reverse must be uninformative but keep timing.",
                    },
                    {
                        "id": "policy_refused_unexpected_run",
                        "knob": "scale",
                        "family": "sim/policy_refused_case",
                        "tiers": [2],
                        "control": "scale=1",
                        "expect": "run",
                        "question": "Explicit refused_by_policy must not be downgraded to failed.",
                    },
                    {
                        "id": "policy_refused_expected",
                        "knob": "refusal",
                        "family": "sim/policy_refused_case",
                        "tiers": [2],
                        "control": "scale=1",
                        "expect": {
                            "outcome": "refuse",
                            "exit_codes": [3],
                            "reason_contains": ["refused_by_policy", "leave reference extents"],
                        },
                        "question": "Expected policy refusal at exit 3 is confirmed.",
                    },
                    {
                        "id": "dtype_f64_control",
                        "knob": "dtype",
                        "family": "pbc_r_ri_gdf_hf_corpus/coulomb.matrix",
                        "tiers": [1],
                        "control": "dtype=f64",
                        "expect": "run",
                        "pair_with": "ref_pt",
                        "question": "Other-dtype skip note 'not the dtype control's target' must succeed.",
                    },
                    {
                        "id": "legacy_v1_rejected",
                        "knob": "work",
                        "family": "pbc_r_ri_gdf_hf_corpus/coulomb.matrix",
                        "tiers": [1],
                        "control": "work=11111",
                        "expect": "run",
                        "question": "Legacy l2_evidence=1 must be rejected by v2 runner.",
                    },
                ],
            }
            plan_path = t / "plan.yaml"
            plan_path.write_text(yaml.safe_dump(plan_dict), encoding="utf-8")
            run_out = t / "run-v2"
            manifest = execute_session(
                RunConfig(
                    plan=load_plan(plan_path),
                    binary=fake_bin,
                    out_dir=run_out,
                    phase="timing",
                    execute=True,
                    mode="mock",
                )
            )
            by_pt = {inv["point_id"]: inv for inv in manifest["invocations"]}
            self.assertEqual(
                by_pt["policy_refused_unexpected_run"]["execution_status"],
                EXECUTION_STATUS_REFUSED_BY_POLICY,
            )
            self.assertEqual(
                by_pt["policy_refused_unexpected_run"]["harness_execution_status"],
                "refused_by_policy",
            )
            self.assertEqual(by_pt["policy_refused_unexpected_run"]["csv_statuses"], ["skipped"])
            self.assertEqual(
                by_pt["policy_refused_expected"]["execution_status"],
                EXECUTION_STATUS_REFUSED_EXPECTED,
            )
            self.assertEqual(
                by_pt["policy_refused_expected"]["harness_execution_status"],
                "refused_by_policy",
            )
            self.assertEqual(by_pt["dtype_f64_control"]["execution_status"], EXECUTION_STATUS_OK)
            self.assertEqual(by_pt["legacy_v1_rejected"]["execution_status"], EXECUTION_STATUS_FAILED)
            self.assertTrue(
                any("requires l2_evidence=2" in r for r in by_pt["legacy_v1_rejected"]["status_reasons"])
            )

            rep = build_report([run_out])
            pts = {p["point_id"]: p for p in rep["points"]}
            pairs = {(p["target_id"], p["engine"]): p for p in rep["pairs"]}

            # `same_as_base` -> uninformative with explicit layout_relation reason.
            self.assertEqual(pairs[("layout_same_base", "plan")]["verdict"], VERDICT_UNINFORMATIVE)
            self.assertIn("layout_relation=same_as_base", pairs[("layout_same_base", "plan")]["verdict_reason"])

            # `duplicate_of:reverse` -> uninformative naming preset, but descriptive timing retained!
            self.assertEqual(pairs[("layout_dup_preset", "plan")]["verdict"], VERDICT_UNINFORMATIVE)
            self.assertIn("duplicate_of:reverse", pairs[("layout_dup_preset", "plan")]["verdict_reason"])
            self.assertIn("plan", pts["layout_dup_preset"]["engines"])
            self.assertEqual(pts["layout_dup_preset"]["evidence"]["layout_relation"], "duplicate_of:reverse")

            # `dtype_f64_control` succeeded cleanly across both engines.
            self.assertEqual(pairs[("dtype_f64_control", "plan")]["verdict"], VERDICT_CONFIRMED)
            self.assertEqual(pairs[("dtype_f64_control", "tblis")]["verdict"], VERDICT_CONFIRMED)

            # Policy refusal did not enter timing stats.
            self.assertEqual(pts["policy_refused_unexpected_run"]["engines"], {})


if __name__ == "__main__":
    unittest.main()
