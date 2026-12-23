#!/usr/bin/env python3
"""Unit tests for loose `l2_evidence` parsing, adapter mapping, and 33-column CSV reading.

Run: python3 -m unittest scripts/test_zqcbench_l2_evidence.py
"""
from __future__ import annotations

import csv
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from zqcbench_l2.evidence import (  # noqa: E402
    EXPECTED_CENSUS_COLUMNS,
    EXPECTED_TIMING_COLUMNS,
    CsvFormatError,
    adapt_l2_evidence,
    extract_target_mismatch_rel,
    parse_notes_kv,
    read_census_csv,
    read_timing_csv,
)


class TestNotesAndAdapter(unittest.TestCase):
    def test_parse_notes_preserves_raw_and_semicolon_inside_layout(self) -> None:
        raw = (
            "call=pbc_r_ri_gdf_hf_corpus/exchange.matrix; source=seeded; "
            "l2_evidence=1; control=layout; layout=a=uiPr;b=rPiv;c=vu; "
            "planner_route_base=packed; planner_route_selected=faer; "
            "planner_route_changed=true; "
            "avx512.c64.planar.16x6 16x6 BA 128x256x768 policy=auto align=false"
        )
        parsed = parse_notes_kv(raw)
        self.assertEqual(parsed.raw_notes, raw)
        self.assertEqual(parsed.kv["layout"], "a=uiPr;b=rPiv;c=vu")
        self.assertEqual(parsed.kv["planner_route_base"], "packed")
        self.assertEqual(parsed.kv["planner_route_selected"], "faer")
        self.assertEqual(parsed.kv["planner_route_changed"], "true")
        self.assertEqual(
            parsed.free_tokens,
            ("avx512.c64.planar.16x6 16x6 BA 128x256x768 policy=auto align=false",),
        )

    def test_parameterized_current_and_planned_adapter_keys(self) -> None:
        cases = [
            (
                "current_tcontract_rs_keys",
                (
                    "call=pbc_r_ri_gdf_hf_corpus/coulomb.matrix; source=seeded; "
                    "l2_evidence=1; control=work; target=59606; base_control=none; "
                    "reference_tier=1; reference_blocker=none; "
                    "cap_policy=realized; max_gib=48; layout=base; dtype=c64; "
                    "value_source=seeded; away_from_reference_extents=unverified; "
                    "requested_extents=P:10,u:4,v:4; target_difference=rel=0.004; "
                    "realized_extents=P:10,u:4,v:4; mac=59840; footprint=4096; peak=4096; "
                    "intensity=14.609; planner_route_base=packed; "
                    "planner_route_selected=packed; planner_route_changed=false"
                ),
                {
                    "present": True,
                    "evidence_version": "1",
                    "control": "work",
                    "target": "59606",
                    "cap_policy": "realized",
                    "cap_basis": None,
                    "away_from_reference_extents": "unverified",
                    "planner_route_base": "packed",
                    "planner_route_selected": "packed",
                    "planner_route_changed": False,
                    "mac": 59840,
                    "footprint": 4096,
                    "duplicate_of": None,
                    "execution_status": None,
                    "mismatch_rel": 0.004,
                },
            ),
            (
                "planned_cleanup_pr_keys",
                (
                    "l2_evidence=1; control=layout; effective_target=reverse; "
                    "cap_basis=operand_footprint_ABC; diagnostic_basis=tier2_scaled; "
                    "execution_status=ok; duplicate_of=layout_base; "
                    "resolved_layout=A=vPu;B=vPu;C=vu; footprint_mismatch_rel=0.015; "
                    "planner_route_base=packed; planner_route_selected=packed; "
                    "planner_route_changed=false; future_extra_flag=experimental_v2"
                ),
                {
                    "present": True,
                    "evidence_version": "1",
                    "control": "layout",
                    "target": "reverse",
                    "cap_policy": None,
                    "cap_basis": "operand_footprint_ABC",
                    "diagnostic_basis": "tier2_scaled",
                    "layout": "A=vPu;B=vPu;C=vu",
                    "execution_status": "ok",
                    "duplicate_of": "layout_base",
                    "planner_route_changed": False,
                    "mismatch_rel": 0.015,
                    "extra_key": ("future_extra_flag", "experimental_v2"),
                },
            ),
            (
                "non_l2_reference_notes",
                "call=pbc_r_ri_gdf_hf_corpus/coulomb.matrix; source=seeded; avx512.c64.planar",
                {
                    "present": False,
                    "control": None,
                    "value_source": "seeded",
                    "call_name": "pbc_r_ri_gdf_hf_corpus/coulomb.matrix",
                },
            ),
        ]

        for label, raw_notes, expected in cases:
            with self.subTest(case=label):
                ev = adapt_l2_evidence(raw_notes)
                self.assertEqual(ev.raw_notes, raw_notes)
                for attr, exp_val in expected.items():
                    if attr == "mismatch_rel":
                        self.assertAlmostEqual(extract_target_mismatch_rel(ev), exp_val, places=6)
                    elif attr == "extra_key":
                        k, v = exp_val
                        self.assertEqual(ev.extra_fields.get(k), v)
                    else:
                        self.assertEqual(getattr(ev, attr), exp_val)


class TestCsvReaders(unittest.TestCase):
    def _write_csv(
        self, path: pathlib.Path, header: list[str], rows: list[list[str]]
    ) -> None:
        with path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(header)
            w.writerows(rows)

    def test_canonical_33_column_timing_csv_with_quotes_and_commas(self) -> None:
        self.assertEqual(len(EXPECTED_TIMING_COLUMNS), 33)
        with tempfile.TemporaryDirectory() as tmp:
            p = pathlib.Path(tmp) / "timing.csv"
            row_map = {col: "" for col in EXPECTED_TIMING_COLUMNS}
            row_map.update({
                "case": "pbc_r_ri_gdf_hf_corpus/exchange.matrix@l2=layout:explicit",
                "group": "pbc_r_ri_gdf_hf_corpus",
                "dtype": "c64",
                "engine": "plan",
                "threads": "4",
                "m": "1",
                "n": "1",
                "k": "",
                "macs": "100000",
                "seconds": "0.0125",
                "spread": "0.005",
                "prepare_s": "0.0001",
                "gflops": "64.0",
                "regular_a": "1.0",
                "regular_b": "1.0",
                "notes": (
                    "call=pbc_r_ri_gdf_hf_corpus/exchange.matrix; l2_evidence=1; "
                    "control=layout; layout=a=uiPr;b=rPiv;c=vu; "
                    "realized_extents=P:16,i:4,r:8,u:4,v:4; footprint=8192; "
                    "planner_route_base=packed; planner_route_selected=packed; "
                    "planner_route_changed=false"
                ),
                "regime": "zqcbench-l2",
                "family": "pbc_r_ri_gdf_hf_corpus/exchange.matrix@l2=layout:explicit",
                "batch": "1",
                "row": "plan",
                "status": "ok",
                "total_ms": "12.5",
                "per_item_us": "12500.0",
                "samples_ms": "[12.4, 12.5, 12.6, 12.5, 12.45]",
                "rayon_threads": "4",
                "vendor_threads": "4",
                "case_m": "16",
                "case_n": "16",
                "case_k": "64",
                "layout": "a=uiPr;b=rPiv;c=vu",
                "base_case": "pbc_r_ri_gdf_hf_corpus/exchange.matrix",
            })
            self._write_csv(
                p,
                list(EXPECTED_TIMING_COLUMNS),
                [[row_map[c] for c in EXPECTED_TIMING_COLUMNS]],
            )

            rows, diag = read_timing_csv(p)
            self.assertEqual(len(rows), 1)
            self.assertTrue(diag.order_matches_canonical)
            self.assertEqual(diag.missing_columns, ())
            self.assertEqual(diag.extra_columns, ())
            self.assertEqual(diag.warnings, ())
            self.assertEqual(rows[0].samples_ms, (12.4, 12.5, 12.6, 12.5, 12.45))
            self.assertEqual(rows[0].evidence.layout, "a=uiPr;b=rPiv;c=vu")
            self.assertEqual(rows[0].evidence.realized_extents, "P:16,i:4,r:8,u:4,v:4")
            self.assertEqual(rows[0].evidence.footprint, 8192)

    def test_extra_and_reordered_columns_emit_clear_diagnostics(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = pathlib.Path(tmp) / "extra.csv"
            cols = list(EXPECTED_TIMING_COLUMNS) + ["future_col_34"]
            row = [""] * len(cols)
            row[cols.index("case")] = "a/b"
            row[cols.index("dtype")] = "c64"
            row[cols.index("engine")] = "plan"
            row[cols.index("status")] = "ok"
            row[cols.index("samples_ms")] = "[1.0]"
            self._write_csv(p, cols, [row])

            rows, diag = read_timing_csv(p)
            self.assertEqual(len(rows), 1)
            self.assertEqual(diag.extra_columns, ("future_col_34",))
            self.assertFalse(diag.order_matches_canonical)
            self.assertTrue(any("extra 1 unexpected column" in w for w in diag.warnings))

    def test_missing_required_columns_raises_clear_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = pathlib.Path(tmp) / "bad.csv"
            self._write_csv(p, ["case", "dtype", "status"], [["a/b", "c64", "ok"]])
            with self.assertRaises(CsvFormatError) as ctx:
                read_timing_csv(p)
            self.assertIn("missing required column", str(ctx.exception))
            self.assertIn("samples_ms", str(ctx.exception))

    def test_census_csv_reader(self) -> None:
        self.assertEqual(len(EXPECTED_CENSUS_COLUMNS), 12)
        with tempfile.TemporaryDirectory() as tmp:
            p = pathlib.Path(tmp) / "census.csv"
            row = [
                "zqcbench-l2",
                "demo/case@l2=work:100",
                "c64",
                "",
                "1",
                "1",
                "",
                "1",
                "plan",
                "1",
                "ok",
                "l2_evidence=1; control=work; target=100",
            ]
            self._write_csv(p, list(EXPECTED_CENSUS_COLUMNS), [row])
            rows, diag = read_census_csv(p)
            self.assertEqual(len(rows), 1)
            self.assertTrue(diag.order_matches_canonical)
            self.assertTrue(rows[0].evidence.present)
            self.assertEqual(rows[0].evidence.control, "work")


if __name__ == "__main__":
    unittest.main()



class TestFreeTextDetailAndStatusOrder(unittest.TestCase):
    def test_blocker_detail_with_semicolon_space_is_preserved(self) -> None:
        raw = (
            "l2_evidence=1; control=work; "
            "reference_blocker_detail=A+B+C 1.2 GiB; 3 call site(s) stated, plan only: tier; "
            "cap_policy=realized; planner_route_changed=true"
        )
        kv = parse_notes_kv(raw).kv
        self.assertIn("1.2 GiB; 3 call site(s) stated", kv["reference_blocker_detail"])
        self.assertEqual(kv["cap_policy"], "realized")
        self.assertEqual(kv["planner_route_changed"], "true")

    def test_unsolvable_precedes_not_applicable_in_status_inference(self) -> None:
        from zqcbench_l2.runner import _infer_non_ok_status
        self.assertEqual(
            _infer_non_ok_status("NOT RUN: control not applicable or unsolvable"),
            "unsolvable",
        )
        self.assertEqual(
            _infer_non_ok_status("layout is not applicable here"),
            "not_applicable",
        )
