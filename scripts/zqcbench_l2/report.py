"""Offline L2 diagnostic report generator (pure local computation).

Reads one or more `zqcbench-l2-run/v1` run directories (`manifest.json` + raw
33-column timing CSVs), preserves raw `samples_ms` and descriptive statistics,
performs same-session paired comparisons, and emits human-readable Markdown plus
machine-readable JSON and CSV summaries.

Key guarantees:
- Strictly separates `execution_status` from diagnostic `verdict`
  (`confirmed` / `unresolved` / `uninformative`).
- Only `execution_status == "ok"` invocations enter timing statistics or paired
  verdicts; failed, timed-out, or partial rows are never merged in.
- Differences within combined measurement spread are marked `unresolved` (never
  "no difference").
- Quality-gate failures (footprint mismatch > tolerance, duplicate or identical
  resolved layout, planner route change when pure packing attribution is
  required, insufficient overlap/levels) produce `uninformative` with a concrete
  reason; for layout route changes, descriptive "layout+route total effect"
  numbers are still reported alongside the `uninformative` pure-packing verdict.
- Refuses to mix `mock` and `real` runs, and stamps a prominent
  `MOCK / NOT MEASUREMENT EVIDENCE` banner on mock reports.
- Refuses cross-commit or cross-binary-SHA256 pairing by default unless an
  explicit override flag + reason are supplied (and marks the report visibly).
"""
from __future__ import annotations

import csv
import json
import pathlib
import re
import statistics
from typing import Any, Sequence

import yaml

from . import CAP_BASIS, REPORT_SCHEMA, RUN_SCHEMA
from .evidence import (
    EXPECTED_EVIDENCE_VERSION,
    LAYOUT_RELATION_DUPLICATE_PREFIX,
    L2Evidence,
    TimingRow,
    extract_target_mismatch_rel,
    read_timing_csv,
)
from .runner import (
    _check_out_dir_not_v2_publication,
    EXECUTION_STATUS_OK,
    EXECUTION_STATUS_REFUSAL_MISMATCH,
    EXECUTION_STATUS_REFUSED_EXPECTED,
)

VERDICT_CONFIRMED = "confirmed"
VERDICT_UNRESOLVED = "unresolved"
VERDICT_UNINFORMATIVE = "uninformative"

MOCK_BANNER = (
    "MOCK / NOT MEASUREMENT EVIDENCE — Generated from `mode: mock` runner "
    "artifacts. Numbers below are synthetic test fixtures, NOT real benchmark measurements."
)


class ReportError(ValueError):
    """Raised when report inputs violate provenance, mode, or schema rules."""


def _load_run_dir(run_dir: pathlib.Path) -> tuple[pathlib.Path, dict[str, Any]]:
    manifest_path = run_dir / "manifest.json"
    if not manifest_path.is_file():
        raise ReportError(f"missing manifest.json in run directory: {run_dir}")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ReportError(f"cannot read {manifest_path}: {exc}") from exc
    if manifest.get("schema") != RUN_SCHEMA:
        raise ReportError(
            f"{manifest_path}: expected schema {RUN_SCHEMA!r}, got {manifest.get('schema')!r}"
        )
    return run_dir, manifest


def _load_external_l1_manifest(path: pathlib.Path) -> dict[str, Any]:
    if not path.is_file():
        raise ReportError(f"external L1 baseline manifest does not exist: {path}")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise ReportError(f"cannot read external L1 manifest {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ReportError(f"external L1 manifest {path} must be a YAML mapping")
    lib = data.get("library") or {}
    binary = data.get("binary") or {}
    return {
        "path": str(path),
        "commit": lib.get("commit"),
        "binary_sha256": binary.get("sha256"),
        "suite_id": data.get("suite_id"),
        "target_profile": data.get("target_profile"),
    }


def _check_modes_and_provenance(
    runs: Sequence[tuple[pathlib.Path, dict[str, Any]]],
    *,
    external_l1_manifests: Sequence[dict[str, Any]] = (),
    allow_cross_revision_override: bool,
    override_reason: str | None,
) -> tuple[str, dict[str, Any]]:
    modes = {m.get("mode") for _, m in runs}
    if not modes or not modes.issubset({"mock", "real"}):
        raise ReportError(f"invalid run mode(s) in manifests: {sorted(modes)}")
    if len(modes) > 1:
        raise ReportError(
            "refusing to mix 'mock' and 'real' L2 runs in the same report; "
            "keep mock validation artifacts completely separate from real measurements"
        )
    mode = next(iter(modes))

    identities: set[tuple[str | None, str | None]] = set()
    for _, m in runs:
        commit = (m.get("harness") or {}).get("commit")
        bin_sha = (m.get("binary") or {}).get("sha256")
        identities.add((commit, bin_sha))
    for ext in external_l1_manifests:
        identities.add((ext.get("commit"), ext.get("binary_sha256")))

    cross_rev_warning: str | None = None
    if len(identities) > 1:
        id_desc = ", ".join(
            f"(commit={c or 'unknown'}, binary_sha256={(s or 'unknown')[:12]})"
            for c, s in sorted(identities, key=lambda x: (x[0] or "", x[1] or ""))
        )
        if not allow_cross_revision_override:
            raise ReportError(
                "refusing direct pairing across different tcontract-rs commits or "
                f"binary SHA-256 hashes: {id_desc}. Prefer same-session reference "
                "baseline pairing, or pass --allow-cross-revision-override with "
                "--override-reason for an explicitly annotated comparison."
            )
        if not override_reason or not override_reason.strip():
            raise ReportError(
                "--allow-cross-revision-override requires a non-empty --override-reason"
            )
        cross_rev_warning = (
            f"CROSS-REVISION OVERRIDE ACTIVE ({override_reason.strip()}): "
            f"combined runs/baselines span distinct harness/binary identities: {id_desc}"
        )

    provenance_rows = []
    for run_dir, m in runs:
        provenance_rows.append({
            "run_dir": str(run_dir),
            "mode": m.get("mode"),
            "phase": m.get("phase"),
            "cap_basis": m.get("cap_basis", CAP_BASIS),
            "created_at": m.get("created_at"),
            "profile": (m.get("host") or {}).get("profile"),
            "hostname": (m.get("host") or {}).get("hostname"),
            "harness_commit": (m.get("harness") or {}).get("commit"),
            "harness_dirty": (m.get("harness") or {}).get("dirty"),
            "binary_path": (m.get("binary") or {}).get("path"),
            "binary_sha256": (m.get("binary") or {}).get("sha256"),
            "tblis_root": (m.get("tblis") or {}).get("root"),
            "libtblis_sha256": (m.get("tblis") or {}).get("libtblis_sha256"),
            "cpu_binding": m.get("cpu_binding"),
            "plan_name": (m.get("plan") or {}).get("name"),
            "plan_sha256": (m.get("plan") or {}).get("source_sha256"),
        })

    return mode, {
        "runs": provenance_rows,
        "external_l1_baselines": list(external_l1_manifests),
        "cross_revision_override": cross_rev_warning is not None,
        "cross_revision_warning": cross_rev_warning,
    }


def _median(vals: Sequence[float]) -> float:
    return float(statistics.median(vals))


def _relative_spread(vals: Sequence[float]) -> float:
    if len(vals) <= 1:
        return 0.0
    lo = min(vals)
    hi = max(vals)
    if lo <= 0.0:
        return 0.0
    return (hi - lo) / lo


def _requested_footprint_bytes(control: str | None) -> int | None:
    if not control:
        return None
    m = re.match(r"^footprint\s*=\s*(\d+)$", control.strip())
    if m:
        return int(m.group(1))
    return None


def _row_ms(row: TimingRow) -> float | None:
    if row.total_ms is not None:
        return row.total_ms
    if row.seconds is not None:
        return row.seconds * 1000.0
    return None


def _reference_base_tag(equation: Any) -> str | None:
    """Explicit tag of zqcbench's reference row-major `base_order` (fastest axis first).

    Harness `base_order` uses positions `(len-1..0)` of each role's equation labels,
    and `LayoutOrder::tag` prints `A=<labels>;B=<labels>;C=<labels>` (verified against
    real CSV output `P,rPuv->ruv` -> `A=P;B=vuPr;C=vur`).
    """
    if not isinstance(equation, str) or "->" not in equation:
        return None
    lhs, c = equation.split("->", 1)
    parts = lhs.split(",")
    if len(parts) != 2:
        return None
    a, b = parts[0].strip(), parts[1].strip()
    if not a or not b:
        return None
    return f"A={a[::-1]};B={b[::-1]};C={c.strip()[::-1]}"


def _ev_flag(ev: dict[str, Any], key: str) -> bool:
    val = ev.get(key)
    if val is None and isinstance(ev.get("extra_fields"), dict):
        val = ev["extra_fields"].get(key)
    if isinstance(val, bool):
        return val
    return isinstance(val, str) and val.strip().lower() in ("1", "true", "yes")


def _merge_evidence(ev_by_engine: Sequence[tuple[str, L2Evidence]]) -> dict[str, Any]:
    if not ev_by_engine:
        return {}
    # Prefer `plan` engine's evidence (its `planner_route_*` fields are real
    # signatures rather than `not_applicable`), falling back to first present.
    for eng, ev in ev_by_engine:
        if eng == "plan" and ev.present:
            return ev.to_dict()
    for _, ev in ev_by_engine:
        if ev.present:
            return ev.to_dict()
    return ev_by_engine[0][1].to_dict()


def build_report(
    run_dirs: Sequence[pathlib.Path | str],
    *,
    external_l1_baselines: Sequence[pathlib.Path | str] = (),
    allow_cross_revision_override: bool = False,
    override_reason: str | None = None,
) -> dict[str, Any]:
    """Compute structured offline L2 report data from one or more run directories."""
    if not run_dirs:
        raise ReportError("at least one --run-dir is required")

    loaded = [_load_run_dir(pathlib.Path(d)) for d in run_dirs]
    ext_l1 = [_load_external_l1_manifest(pathlib.Path(p)) for p in external_l1_baselines]
    mode, provenance = _check_modes_and_provenance(
        loaded,
        external_l1_manifests=ext_l1,
        allow_cross_revision_override=allow_cross_revision_override,
        override_reason=override_reason,
    )

    # Report IDs are unqualified; never combine data for an ID from multiple inputs.
    point_defs: dict[str, dict[str, Any]] = {}
    point_invocations: dict[str, list[tuple[pathlib.Path, dict[str, Any]]]] = {}
    point_runs: dict[str, pathlib.Path] = {}
    for run_dir, m in loaded:
        plan_def = (m.get("plan") or {}).get("definition") or {}
        declarations = {pt["id"]: pt for pt in plan_def.get("points") or ()}
        invocations = m.get("invocations") or ()
        for point_id in dict.fromkeys([*declarations, *(inv["point_id"] for inv in invocations)]):
            if point_id in point_runs:
                raise ReportError(
                    f"point ID {point_id!r} appears in both {point_runs[point_id]} and {run_dir}"
                )
            point_runs[point_id] = run_dir
        point_defs.update(declarations)
        for inv in invocations:
            point_invocations.setdefault(inv["point_id"], []).append((run_dir, inv))

    # Aggregate execution status, evidence, and raw timing samples per point.
    points_summary: list[dict[str, Any]] = []
    # (point_id, engine) -> aggregated timing dict (only from `ok` timing passes)
    timing_index: dict[tuple[str, str], dict[str, Any]] = {}
    engine_evidence_index: dict[tuple[str, str], dict[str, Any]] = {}
    point_status_index: dict[str, str] = {}
    point_evidence_index: dict[str, dict[str, Any]] = {}
    refusal_checks: list[dict[str, Any]] = []

    ordered_point_ids = list(point_defs.keys()) + [
        pid for pid in point_invocations if pid not in point_defs
    ]

    for pt_id in ordered_point_ids:
        pt_def = point_defs.get(pt_id, {})
        invs = point_invocations.get(pt_id, [])
        timing_invs = [(rd, inv) for rd, inv in invs if inv.get("phase") == "timing"]
        precheck_invs = [(rd, inv) for rd, inv in invs if inv.get("phase") == "precheck"]
        active_invs = timing_invs or precheck_invs

        expect_outcome = (pt_def.get("expect") or {}).get("outcome", "run")
        knob = pt_def.get("knob") or (active_invs[0][1].get("knob") if active_invs else "")
        family = pt_def.get("family") or (active_invs[0][1].get("family") if active_invs else "")
        threads = pt_def.get("threads") or (active_invs[0][1].get("threads") if active_invs else None)

        statuses = [inv.get("execution_status", "unknown") for _, inv in active_invs]
        status_reasons: list[str] = []
        for _, inv in active_invs:
            status_reasons.extend(inv.get("status_reasons") or ())

        if not statuses:
            point_exec_status = "not_run"
        elif expect_outcome == "refuse":
            if all(s == EXECUTION_STATUS_REFUSED_EXPECTED for s in statuses):
                point_exec_status = EXECUTION_STATUS_REFUSED_EXPECTED
            elif any(s == EXECUTION_STATUS_REFUSAL_MISMATCH for s in statuses):
                point_exec_status = EXECUTION_STATUS_REFUSAL_MISMATCH
            else:
                point_exec_status = statuses[0]
        else:
            if all(s == EXECUTION_STATUS_OK for s in statuses):
                point_exec_status = EXECUTION_STATUS_OK
            else:
                non_ok = [s for s in statuses if s != EXECUTION_STATUS_OK]
                point_exec_status = non_ok[0]

        point_status_index[pt_id] = point_exec_status

        # Collect refusal check entry.
        if expect_outcome == "refuse":
            ref_verdict = (
                VERDICT_CONFIRMED
                if point_exec_status == EXECUTION_STATUS_REFUSED_EXPECTED
                else VERDICT_UNINFORMATIVE
            )
            ref_reason = (
                "refusal/guard contract triggered as expected (mechanism confirmed)"
                if point_exec_status == EXECUTION_STATUS_REFUSED_EXPECTED
                else "; ".join(status_reasons) or f"unexpected status: {point_exec_status}"
            )
            refusal_checks.append({
                "point_id": pt_id,
                "knob": knob,
                "family": family,
                "threads": threads,
                "control": pt_def.get("control"),
                "max_gib": pt_def.get("max_gib"),
                "question": pt_def.get("question", ""),
                "execution_status": point_exec_status,
                "verdict": ref_verdict,
                "verdict_reason": ref_reason,
                "alert": point_exec_status != EXECUTION_STATUS_REFUSED_EXPECTED,
                "status_reasons": status_reasons,
            })

        # Read raw timing CSVs ONLY for `ok` timing invocations.
        per_engine_passes: dict[str, list[dict[str, Any]]] = {}
        evidences: list[tuple[str, L2Evidence]] = []
        csv_warnings: list[str] = []

        for run_dir, inv in timing_invs:
            if inv.get("execution_status") != EXECUTION_STATUS_OK:
                continue
            rel_csv = inv.get("csv_path")
            if not rel_csv:
                continue
            csv_path = run_dir / rel_csv
            rows, diag = read_timing_csv(csv_path)
            csv_warnings.extend(diag.warnings)
            for row in rows:
                if row.status != "ok":
                    continue
                ms = _row_ms(row)
                if ms is None:
                    continue
                eng = row.effective_engine
                evidences.append((eng, row.evidence))
                if (pt_id, eng) not in engine_evidence_index and row.evidence.present:
                    engine_evidence_index[(pt_id, eng)] = row.evidence.to_dict()
                per_engine_passes.setdefault(eng, []).append({
                    "pass_index": inv.get("pass_index"),
                    "dtype": row.dtype,
                    "threads": row.threads,
                    "seconds": row.seconds,
                    "total_ms": ms,
                    "spread": row.spread if row.spread is not None else _relative_spread(row.samples_ms),
                    "prepare_s": row.prepare_s,
                    "gflops": row.gflops,
                    "macs": row.macs,
                    "samples_ms": list(row.samples_ms),
                    "case": row.case,
                    "regime": row.regime,
                    "layout": row.layout,
                })

        # Fallback to manifest evidence_summary when no timing rows were ok (e.g. precheck-only or blocked).
        if evidences:
            ev_dict = _merge_evidence(evidences)
        else:
            ev_dict = next(
                (inv.get("evidence_summary") or {} for _, inv in active_invs if inv.get("evidence_summary")),
                {},
            )
        point_evidence_index[pt_id] = ev_dict

        harness_statuses = sorted({
            str(inv["harness_execution_status"])
            for _, inv in active_invs
            if inv.get("harness_execution_status")
        })
        if not harness_statuses and ev_dict.get("execution_status"):
            harness_statuses = [str(ev_dict["execution_status"])]
        csv_statuses_seen = sorted({
            str(st)
            for _, inv in active_invs
            for st in (inv.get("csv_statuses") or ())
        })

        engines_agg: dict[str, dict[str, Any]] = {}
        for eng, passes in sorted(per_engine_passes.items()):
            pass_totals = [p["total_ms"] for p in passes]
            pass_spreads = [p["spread"] for p in passes if p["spread"] is not None]
            aa_spread = _relative_spread(pass_totals)
            within_spread = max(pass_spreads) if pass_spreads else 0.0
            effective_spread = max(within_spread, aa_spread)
            all_samples = [s for p in passes for s in p["samples_ms"]]
            agg = {
                "engine": eng,
                "dtype": passes[0]["dtype"],
                "threads": passes[0]["threads"],
                "passes_ok": len(passes),
                "median_ms": _median(pass_totals),
                "best_ms": min(pass_totals),
                "seconds": _median(pass_totals) / 1000.0,
                "within_pass_spread": within_spread,
                "aa_spread": aa_spread,
                "effective_spread": effective_spread,
                "prepare_s": _median([p["prepare_s"] for p in passes if p["prepare_s"] is not None])
                if any(p["prepare_s"] is not None for p in passes)
                else None,
                "gflops": _median([p["gflops"] for p in passes if p["gflops"] is not None])
                if any(p["gflops"] is not None for p in passes)
                else None,
                "macs": passes[0]["macs"],
                "pass_medians_ms": pass_totals,
                "samples_ms_by_pass": [p["samples_ms"] for p in passes],
                "all_samples_ms": all_samples,
            }
            engines_agg[eng] = agg
            timing_index[(pt_id, eng)] = agg

        points_summary.append({
            "point_id": pt_id,
            "knob": knob,
            "family": family,
            "tiers": pt_def.get("tiers"),
            "control": pt_def.get("control"),
            "base": pt_def.get("base"),
            "threads": threads,
            "max_gib": pt_def.get("max_gib"),
            "cap_basis": CAP_BASIS,
            "expect_outcome": expect_outcome,
            "pair_with": pt_def.get("pair_with"),
            "question": pt_def.get("question", ""),
            "execution_status": point_exec_status,
            "harness_execution_status": harness_statuses[0] if len(harness_statuses) == 1 else (
                ",".join(harness_statuses) if harness_statuses else None
            ),
            "csv_statuses": csv_statuses_seen,
            "status_reasons": status_reasons,
            "passes_attempted": len(timing_invs),
            "passes_ok": sum(
                1 for _, inv in timing_invs if inv.get("execution_status") == EXECUTION_STATUS_OK
            ),
            "evidence": ev_dict,
            "engines": engines_agg,
            "csv_warnings": sorted(set(csv_warnings)),
        })

    def level_value(point: dict[str, Any], knob: str) -> str | int | float | None:
        if knob == "threads":
            return point.get("threads")
        if knob == "dtype":
            return next(iter(point.get("engines", {}).values()), {}).get("dtype")
        if knob in ("refusal", "guard"):
            return point.get("max_gib")
        return point.get("control")

    summaries_by_id = {pt["point_id"]: pt for pt in points_summary}
    ok_levels: dict[tuple[pathlib.Path, str, str], set[str | int | float | None]] = {}
    for pt_summary in points_summary:
        if pt_summary["execution_status"] == EXECUTION_STATUS_OK:
            pid = pt_summary["point_id"]
            knob = pt_summary["knob"]
            key = (point_runs[pid], knob, pt_summary["family"])
            level = level_value(pt_summary, knob)
            if level is not None or knob not in ("threads", "dtype", "guard", "refusal"):
                ok_levels.setdefault(key, set()).add(level)

    # Compute same-session paired comparisons & verdicts.
    pairs_report: list[dict[str, Any]] = []
    for pt_summary in points_summary:
        pair_id = pt_summary.get("pair_with")
        if not pair_id:
            continue
        pt_id = pt_summary["point_id"]
        pt_def = point_defs.get(pt_id, {})
        base_def = point_defs.get(pair_id, {})
        knob = pt_summary["knob"]
        tol = float(pt_def.get("footprint_mismatch_tol", 0.01))
        min_levels = pt_def.get("min_levels")
        allow_route_change = bool(pt_def.get("allow_route_change_for_layout_packing", False))

        base_status = point_status_index.get(pair_id, "not_run")
        target_status = point_status_index.get(pt_id, "not_run")
        base_ev = point_evidence_index.get(pair_id, {})
        target_ev = point_evidence_index.get(pt_id, {})

        # Determine engine list to evaluate.
        engines = sorted(
            set(pt_def.get("engines") or ())
            | {eng for (pid, eng) in timing_index if pid in (pt_id, pair_id)}
        )
        if not engines:
            engines = ["plan"]

        for eng in engines:
            base_m = timing_index.get((pair_id, eng))
            target_m = timing_index.get((pt_id, eng))

            entry: dict[str, Any] = {
                "target_id": pt_id,
                "baseline_id": pair_id,
                "knob": knob,
                "family": pt_summary["family"],
                "engine": eng,
                "baseline_threads": base_def.get("threads"),
                "target_threads": pt_summary["threads"],
                "question": pt_summary["question"],
                "baseline_execution_status": base_status,
                "target_execution_status": target_status,
                "baseline_ms": base_m["median_ms"] if base_m else None,
                "baseline_spread": base_m["effective_spread"] if base_m else None,
                "target_ms": target_m["median_ms"] if target_m else None,
                "target_spread": target_m["effective_spread"] if target_m else None,
                "relative_diff": None,
                "speedup_vs_baseline": None,
                "combined_spread": None,
                "layout_plus_route_effect": None,
                "verdict": VERDICT_UNINFORMATIVE,
                "verdict_reason": "",
            }

            if base_status != EXECUTION_STATUS_OK or target_status != EXECUTION_STATUS_OK:
                entry["verdict"] = VERDICT_UNINFORMATIVE
                entry["verdict_reason"] = (
                    f"excluded from verdict: baseline status={base_status}, "
                    f"target status={target_status} (both endpoints must be ok)"
                )
                pairs_report.append(entry)
                continue

            if base_m is None or target_m is None:
                entry["verdict"] = VERDICT_UNINFORMATIVE
                entry["verdict_reason"] = (
                    f"missing ok timing rows for engine={eng} on one or both endpoints"
                )
                pairs_report.append(entry)
                continue

            base_ms = base_m["median_ms"]
            target_ms = target_m["median_ms"]
            if base_ms <= 0.0 or target_ms <= 0.0:
                entry["verdict"] = VERDICT_UNINFORMATIVE
                entry["verdict_reason"] = "non-positive timing median"
                pairs_report.append(entry)
                continue

            rel_diff = (target_ms - base_ms) / base_ms
            speedup = base_ms / target_ms
            combined_spread = base_m["effective_spread"] + target_m["effective_spread"]
            entry["relative_diff"] = rel_diff
            entry["speedup_vs_baseline"] = speedup
            entry["combined_spread"] = combined_spread

            # Quality Gate 0: require `l2_evidence=2` on control points (never guess mixed v1 semantics).
            if pt_def.get("control") is not None:
                ev_ver = target_ev.get("evidence_version")
                if ev_ver != EXPECTED_EVIDENCE_VERSION:
                    entry["verdict"] = VERDICT_UNINFORMATIVE
                    entry["verdict_reason"] = (
                        f"unsupported l2_evidence version {ev_ver!r} "
                        f"(requires l2_evidence={EXPECTED_EVIDENCE_VERSION})"
                    )
                    pairs_report.append(entry)
                    continue

            # Quality Gate 1: layout_relation / duplicate / identical resolved layout.
            layout_rel = target_ev.get("layout_relation")
            dup_target = target_ev.get("duplicate_target") or target_ev.get("duplicate_of")
            if layout_rel and layout_rel.startswith(LAYOUT_RELATION_DUPLICATE_PREFIX):
                preset_name = layout_rel[len(LAYOUT_RELATION_DUPLICATE_PREFIX):].strip() or dup_target
                entry["verdict"] = VERDICT_UNINFORMATIVE
                entry["verdict_reason"] = (
                    f"duplicate layout: harness reported layout_relation={layout_rel} "
                    f"(equivalent to earlier preset {preset_name!r}; not independent layout evidence, "
                    "descriptive timing retained)"
                )
                pairs_report.append(entry)
                continue
            if dup_target:
                entry["verdict"] = VERDICT_UNINFORMATIVE
                entry["verdict_reason"] = f"duplicate diagnostic point (duplicate_of={dup_target})"
                pairs_report.append(entry)
                continue

            base_layout = base_ev.get("layout") or _reference_base_tag(base_def.get("equation"))
            target_layout = target_ev.get("layout")
            is_ref_baseline = not base_ev.get("present") and base_def.get("control") is None
            is_base_layout_baseline = is_ref_baseline or base_ev.get("layout_relation") == "base"
            same_as_base = (
                layout_rel == "same_as_base" or _ev_flag(target_ev, "same_as_base")
            )

            if knob == "layout":
                if layout_rel == "unavailable":
                    entry["verdict"] = VERDICT_UNINFORMATIVE
                    entry["verdict_reason"] = (
                        "layout identity gate failed: harness reported layout_relation=unavailable"
                    )
                    pairs_report.append(entry)
                    continue
                if is_base_layout_baseline and same_as_base:
                    entry["verdict"] = VERDICT_UNINFORMATIVE
                    entry["verdict_reason"] = (
                        "duplicate layout: harness reported layout_relation=same_as_base "
                        "relative to reference base layout"
                    )
                    pairs_report.append(entry)
                    continue
                if base_layout and target_layout and base_layout == target_layout:
                    entry["verdict"] = VERDICT_UNINFORMATIVE
                    entry["verdict_reason"] = (
                        f"duplicate layout: resolved layout tag identical to baseline ({target_layout})"
                    )
                    pairs_report.append(entry)
                    continue
                if not (base_layout and target_layout):
                    entry["verdict"] = VERDICT_UNINFORMATIVE
                    entry["verdict_reason"] = (
                        "layout identity gate not evaluable (missing explicit layout tag; supply "
                        "point equation / --seed-manifest for a reference baseline or pair with an explicit layout base)"
                    )
                    pairs_report.append(entry)
                    continue

            # Quality Gate 1b: insufficient distinct levels.
            if min_levels is not None:
                levels = ok_levels.get((point_runs[pt_id], knob, pt_summary["family"]), set())
                avail = len(levels | {level_value(summaries_by_id[pair_id], knob)})
                if avail < int(min_levels):
                    entry["verdict"] = VERDICT_UNINFORMATIVE
                    entry["verdict_reason"] = (
                        f"insufficient valid levels for knob={knob} "
                        f"({avail} < required min_levels={min_levels})"
                    )
                    pairs_report.append(entry)
                    continue

            t_ext = target_ev.get("realized_extents")
            b_ext = base_ev.get("realized_extents") or (
                target_ev.get("reference_extents") if is_ref_baseline else None
            )
            if knob in ("work", "footprint", "aspect"):
                if not (t_ext and b_ext):
                    entry["verdict"] = VERDICT_UNINFORMATIVE
                    entry["verdict_reason"] = (
                        "extent-identity gate not evaluable (missing realized_extents or "
                        "reference_extents evidence); refusing to pass gate silently"
                    )
                    pairs_report.append(entry)
                    continue
                if t_ext == b_ext:
                    entry["verdict"] = VERDICT_UNINFORMATIVE
                    entry["verdict_reason"] = (
                        f"insufficient distinct levels: realized_extents identical to baseline "
                        f"({t_ext})"
                    )
                    pairs_report.append(entry)
                    continue

            if knob == "threads" and base_def.get("threads") == pt_summary.get("threads"):
                entry["verdict"] = VERDICT_UNINFORMATIVE
                entry["verdict_reason"] = (
                    f"insufficient distinct thread levels (both {pt_summary.get('threads')} threads)"
                )
                pairs_report.append(entry)
                continue

            # Quality Gate 2: footprint mismatch tolerance (default 1%).
            ev_obj = L2Evidence(
                present=bool(target_ev.get("present")),
                raw_notes=target_ev.get("raw_notes", ""),
                target_difference=target_ev.get("target_difference"),
                footprint_mismatch_rel=target_ev.get("footprint_mismatch_rel"),
            )
            target_mismatch = extract_target_mismatch_rel(ev_obj)
            if target_mismatch is not None and target_mismatch > tol:
                entry["verdict"] = VERDICT_UNINFORMATIVE
                entry["verdict_reason"] = (
                    f"target/footprint mismatch {target_mismatch:.2%} exceeds "
                    f"predeclared tolerance {tol:.2%}"
                )
                pairs_report.append(entry)
                continue

            req_fp = _requested_footprint_bytes(pt_def.get("control"))
            realized_fp = target_ev.get("footprint")
            if req_fp and realized_fp:
                fp_err = abs(realized_fp - req_fp) / req_fp
                if fp_err > tol:
                    entry["verdict"] = VERDICT_UNINFORMATIVE
                    entry["verdict_reason"] = (
                        f"realized footprint {realized_fp} B vs requested {req_fp} B "
                        f"(mismatch {fp_err:.2%} > {tol:.2%})"
                    )
                    pairs_report.append(entry)
                    continue

            base_fp = base_ev.get("footprint")
            if knob == "layout":
                if base_fp and realized_fp and base_fp > 0:
                    pair_fp_err = abs(realized_fp - base_fp) / base_fp
                    if pair_fp_err > tol:
                        entry["verdict"] = VERDICT_UNINFORMATIVE
                        entry["verdict_reason"] = (
                            f"layout pair footprint mismatch {pair_fp_err:.2%} exceeds "
                            f"tolerance {tol:.2%} ({base_fp} B vs {realized_fp} B)"
                        )
                        pairs_report.append(entry)
                        continue
                if t_ext and b_ext:
                    if t_ext != b_ext:
                        entry["verdict"] = VERDICT_UNINFORMATIVE
                        entry["verdict_reason"] = (
                            f"layout pair realized extents differ from baseline extents "
                            f"({t_ext} vs {b_ext}); layout-only footprint equivalence fails"
                        )
                        pairs_report.append(entry)
                        continue
                else:
                    entry["verdict"] = VERDICT_UNINFORMATIVE
                    entry["verdict_reason"] = (
                        "layout extent-identity gate not evaluable (missing extents evidence); "
                        "refusing to pass gate silently"
                    )
                    pairs_report.append(entry)
                    continue

            # Quality Gate 3: layout planner route change (per-engine; ignore `not_applicable`).
            eng_ev = engine_evidence_index.get((pt_id, eng)) or target_ev
            route_base = eng_ev.get("planner_route_base")
            route_sel = eng_ev.get("planner_route_selected")
            route_changed = eng_ev.get("planner_route_changed")
            if route_base == "not_applicable" or route_sel == "not_applicable":
                route_changed = False
            elif route_changed is None and route_base and route_sel:
                route_changed = route_base != route_sel

            if knob == "layout" and route_changed:
                entry["layout_plus_route_effect"] = {
                    "route_base": route_base,
                    "route_selected": route_sel,
                    "relative_diff": rel_diff,
                    "speedup_vs_baseline": speedup,
                    "note": (
                        "Descriptive layout+route total effect; planner route changed "
                        "between baseline and layout variant."
                    ),
                }
                if not allow_route_change:
                    entry["verdict"] = VERDICT_UNINFORMATIVE
                    entry["verdict_reason"] = (
                        f"planner route changed ({route_base} -> {route_sel}); pure "
                        "packing attribution does not hold (descriptive layout+route "
                        f"total effect: {rel_diff:+.2%}, ratio {speedup:.3f}x)"
                    )
                    pairs_report.append(entry)
                    continue

            # Resolvability Gate: difference inside combined measurement spread.
            if abs(rel_diff) <= combined_spread:
                entry["verdict"] = VERDICT_UNRESOLVED
                entry["verdict_reason"] = (
                    f"effect ({rel_diff:+.2%}) falls within combined measurement "
                    f"spread ({combined_spread:.2%}); unresolved"
                )
                pairs_report.append(entry)
                continue

            # All gates passed and effect exceeds measurement spread.
            entry["verdict"] = VERDICT_CONFIRMED
            entry["verdict_reason"] = (
                f"diagnostic discrimination confirmed ({rel_diff:+.2%} exceeds "
                f"combined spread {combined_spread:.2%}; confirmed means the control "
                "validly answered its diagnostic question, not a speedup claim)"
            )
            pairs_report.append(entry)

    exec_status_counts: dict[str, int] = {}
    for pt in points_summary:
        st = pt["execution_status"]
        exec_status_counts[st] = exec_status_counts.get(st, 0) + 1

    verdict_counts: dict[str, int] = {}
    for pair in pairs_report:
        v = pair["verdict"]
        verdict_counts[v] = verdict_counts.get(v, 0) + 1
    for rc in refusal_checks:
        v = rc["verdict"]
        verdict_counts[v] = verdict_counts.get(v, 0) + 1

    return {
        "schema": REPORT_SCHEMA,
        "mode": mode,
        "is_mock": mode == "mock",
        "evidence_banner": MOCK_BANNER if mode == "mock" else None,
        "cap_basis": CAP_BASIS,
        "provenance": provenance,
        "summary": {
            "total_points": len(points_summary),
            "execution_status_counts": exec_status_counts,
            "paired_comparisons": len(pairs_report),
            "refusal_checks": len(refusal_checks),
            "refusal_mismatches": sum(1 for r in refusal_checks if r["alert"]),
            "verdict_counts": verdict_counts,
            "verdict_note": (
                "`confirmed` indicates that the diagnostic control validly answered "
                "its question (mechanism/discrimination verified), NOT that a candidate "
                "algorithm achieved a speedup. `unresolved` indicates an effect within "
                "measured spread, NOT absence of an effect."
            ),
        },
        "points": points_summary,
        "refusal_checks": refusal_checks,
        "pairs": pairs_report,
    }


def _fmt_ms(val: float | None) -> str:
    if val is None:
        return "—"
    return f"{val:.3f}"


def _fmt_pct(val: float | None, *, signed: bool = False) -> str:
    if val is None:
        return "—"
    return f"{val:+.2%}" if signed else f"{val:.2%}"


def render_markdown(report: dict[str, Any]) -> str:
    """Render a structured L2 report dictionary into human-readable Markdown."""
    lines: list[str] = []

    if report.get("is_mock"):
        lines.extend([
            "> [!CAUTION]",
            f"> **{MOCK_BANNER}**",
            "",
        ])

    cross_warn = (report.get("provenance") or {}).get("cross_revision_warning")
    if cross_warn:
        lines.extend([
            "> [!WARNING]",
            f"> **{cross_warn}**",
            "",
        ])

    lines.extend([
        "# ZQCBench L2 Diagnostic Report",
        "",
        f"- **Schema**: `{report['schema']}`",
        f"- **Mode**: `{report['mode']}`",
        f"- **Cap basis**: `{report['cap_basis']}`",
        f"- **Diagnostic interpretation note**: {report['summary']['verdict_note']}",
        "",
    ])

    # Provenance table
    lines.extend([
        "## Provenance",
        "",
        "| Run dir | Mode | Phase | Profile | Harness commit | Dirty | Binary SHA-256 | `libtblis.so` SHA-256 | Plan SHA-256 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ])
    for row in (report.get("provenance") or {}).get("runs") or ():
        h_commit = (row.get("harness_commit") or "—")[:12]
        b_sha = (row.get("binary_sha256") or "—")[:12]
        t_sha = (row.get("libtblis_sha256") or "—")[:12]
        p_sha = (row.get("plan_sha256") or "—")[:12]
        lines.append(
            f"| `{pathlib.Path(row['run_dir']).name}` | `{row.get('mode')}` | `{row.get('phase')}` | "
            f"`{row.get('profile') or '—'}` | `{h_commit}` | `{row.get('harness_dirty')}` | "
            f"`{b_sha}` | `{t_sha}` | `{p_sha}` |"
        )
    lines.append("")

    # Summary counts
    summ = report["summary"]
    lines.extend([
        "## Summary",
        "",
        f"- Points: **{summ['total_points']}**",
        f"- Execution statuses: `{json.dumps(summ['execution_status_counts'], sort_keys=True)}`",
        f"- Paired comparisons: **{summ['paired_comparisons']}**",
        f"- Refusal / guard checks: **{summ['refusal_checks']}** "
        f"(mismatches: **{summ['refusal_mismatches']}**)",
        f"- Verdicts: `{json.dumps(summ['verdict_counts'], sort_keys=True)}`",
        "",
    ])

    if summ["refusal_mismatches"] > 0:
        lines.extend([
            "> [!WARNING]",
            f"> **{summ['refusal_mismatches']} refusal/guard check(s) mismatched expected behavior!** See Refusal Checks below.",
            "",
        ])

    # Per-point execution & l2_evidence summary
    lines.extend([
        "## Point Execution & `l2_evidence=2` Summary",
        "",
        "(`away_from_reference_extents`: `yes` = differs from reference extents, `no` = equal, `unavailable` = no comparable plan.)",
        "",
        "| Point ID | Knob | Family | T | Runner `execution_status` | Harness `execution_status` | `away_from_reference_extents` | `diagnostic_basis` | `value_source` | `cap_basis` / `cap_policy` | Realized footprint (B) | Route (`base->sel`) | `layout_relation` |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ])
    for pt in report.get("points") or ():
        ev = pt.get("evidence") or {}
        cap_str = ev.get("cap_basis") or ev.get("cap_policy") or pt.get("cap_basis") or "—"
        route_str = "—"
        if ev.get("planner_route_base") or ev.get("planner_route_selected"):
            route_str = f"{ev.get('planner_route_base') or '?'}->{ev.get('planner_route_selected') or '?'}"
            if ev.get("planner_route_changed"):
                route_str += " (changed)"
        fp = ev.get("footprint")
        fp_str = str(fp) if fp is not None else "—"
        rel_str = ev.get("layout_relation") or ev.get("duplicate_of") or "—"
        h_st = pt.get("harness_execution_status") or ev.get("execution_status") or "—"
        lines.append(
            f"| `{pt['point_id']}` | `{pt['knob']}` | `{pt['family']}` | {pt['threads']} | "
            f"`{pt['execution_status']}` | `{h_st}` | `{ev.get('away_from_reference_extents') or '—'}` | "
            f"`{ev.get('diagnostic_basis') or '—'}` | `{ev.get('value_source') or '—'}` | `{cap_str}` | {fp_str} | "
            f"`{route_str}` | `{rel_str}` |"
        )
    lines.append("")

    # Refusal checks table
    if report.get("refusal_checks"):
        lines.extend([
            "## Refusal & Guard Checks",
            "",
            "| Point ID | Knob | Family | `execution_status` | `verdict` | Alert | Reason |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ])
        for rc in report["refusal_checks"]:
            alert_str = "ALERT" if rc["alert"] else "ok"
            lines.append(
                f"| `{rc['point_id']}` | `{rc['knob']}` | `{rc['family']}` | "
                f"`{rc['execution_status']}` | `{rc['verdict']}` | **{alert_str}** | "
                f"{rc['verdict_reason']} |"
            )
        lines.append("")

    # Paired comparisons table
    lines.extend([
        "## Paired Diagnostic Comparisons & Verdicts",
        "",
        "| Target | Baseline | Knob | Engine | Base ms (±spread) | Target ms (±spread) | Rel diff | Ratio (base/target) | `verdict` | Reason |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ])
    for pair in report.get("pairs") or ():
        b_cell = (
            f"{_fmt_ms(pair['baseline_ms'])} ({_fmt_pct(pair['baseline_spread'])})"
            if pair["baseline_ms"] is not None
            else "—"
        )
        t_cell = (
            f"{_fmt_ms(pair['target_ms'])} ({_fmt_pct(pair['target_spread'])})"
            if pair["target_ms"] is not None
            else "—"
        )
        ratio = (
            f"{pair['speedup_vs_baseline']:.3f}x"
            if pair["speedup_vs_baseline"] is not None
            else "—"
        )
        lines.append(
            f"| `{pair['target_id']}` | `{pair['baseline_id']}` | `{pair['knob']}` | "
            f"`{pair['engine']}` | {b_cell} | {t_cell} | "
            f"{_fmt_pct(pair['relative_diff'], signed=True)} | {ratio} | "
            f"`{pair['verdict']}` | {pair['verdict_reason']} |"
        )
    lines.append("")

    # Descriptive timing details table with raw samples retained
    lines.extend([
        "## Descriptive Timing Summary (Successful Passes Only)",
        "",
        "| Point ID | Engine | Dtype | T | Passes OK | Median ms | Within-pass spread | A/A spread | GFLOP/s |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ])
    for pt in report.get("points") or ():
        for eng, m in (pt.get("engines") or {}).items():
            gf = f"{m['gflops']:.2f}" if m.get("gflops") is not None else "—"
            lines.append(
                f"| `{pt['point_id']}` | `{eng}` | `{m['dtype']}` | {m['threads']} | "
                f"{m['passes_ok']} | {_fmt_ms(m['median_ms'])} | "
                f"{_fmt_pct(m['within_pass_spread'])} | {_fmt_pct(m['aa_spread'])} | {gf} |"
            )
    lines.append("")
    return "\n".join(lines)


def write_report_outputs(
    report: dict[str, Any],
    out_dir: pathlib.Path | str,
) -> dict[str, pathlib.Path]:
    """Write `report.md`, `summary.json`, `summary.csv`, and `pairs.csv` to `out_dir`."""
    dest = pathlib.Path(out_dir)
    _check_out_dir_not_v2_publication(dest)
    dest.mkdir(parents=True, exist_ok=True)

    md_path = dest / "report.md"
    json_path = dest / "summary.json"
    summary_csv_path = dest / "summary.csv"
    pairs_csv_path = dest / "pairs.csv"

    md_path.write_text(render_markdown(report), encoding="utf-8")
    json_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    # Machine-readable point/engine timing summary CSV.
    summary_fields = [
        "mode",
        "point_id",
        "knob",
        "family",
        "threads",
        "execution_status",
        "harness_execution_status",
        "csv_statuses",
        "engine",
        "dtype",
        "passes_ok",
        "median_ms",
        "best_ms",
        "seconds",
        "within_pass_spread",
        "aa_spread",
        "effective_spread",
        "prepare_s",
        "gflops",
        "macs",
        "away_from_reference_extents",
        "diagnostic_basis",
        "value_source",
        "cap_basis",
        "footprint",
        "planner_route_base",
        "planner_route_selected",
        "planner_route_changed",
        "layout_relation",
        "duplicate_of",
        "samples_ms_json",
    ]
    with summary_csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=summary_fields)
        writer.writeheader()
        for pt in report.get("points") or ():
            ev = pt.get("evidence") or {}
            engines = pt.get("engines") or {}
            h_st = pt.get("harness_execution_status") or ev.get("execution_status") or ""
            csv_st = ",".join(pt.get("csv_statuses") or ())
            if not engines:
                writer.writerow({
                    "mode": report["mode"],
                    "point_id": pt["point_id"],
                    "knob": pt["knob"],
                    "family": pt["family"],
                    "threads": pt["threads"],
                    "execution_status": pt["execution_status"],
                    "harness_execution_status": h_st,
                    "csv_statuses": csv_st,
                    "engine": "",
                    "dtype": "",
                    "passes_ok": 0,
                    "median_ms": "",
                    "best_ms": "",
                    "seconds": "",
                    "within_pass_spread": "",
                    "aa_spread": "",
                    "effective_spread": "",
                    "prepare_s": "",
                    "gflops": "",
                    "macs": "",
                    "away_from_reference_extents": ev.get("away_from_reference_extents") or "",
                    "diagnostic_basis": ev.get("diagnostic_basis") or "",
                    "value_source": ev.get("value_source") or "",
                    "cap_basis": ev.get("cap_basis") or pt.get("cap_basis") or "",
                    "footprint": ev.get("footprint") if ev.get("footprint") is not None else "",
                    "planner_route_base": ev.get("planner_route_base") or "",
                    "planner_route_selected": ev.get("planner_route_selected") or "",
                    "planner_route_changed": ev.get("planner_route_changed")
                    if ev.get("planner_route_changed") is not None
                    else "",
                    "layout_relation": ev.get("layout_relation") or "",
                    "duplicate_of": ev.get("duplicate_of") or "",
                    "samples_ms_json": "[]",
                })
                continue
            for eng, m in engines.items():
                writer.writerow({
                    "mode": report["mode"],
                    "point_id": pt["point_id"],
                    "knob": pt["knob"],
                    "family": pt["family"],
                    "threads": m["threads"],
                    "execution_status": pt["execution_status"],
                    "harness_execution_status": h_st,
                    "csv_statuses": csv_st,
                    "engine": eng,
                    "dtype": m["dtype"],
                    "passes_ok": m["passes_ok"],
                    "median_ms": m["median_ms"],
                    "best_ms": m["best_ms"],
                    "seconds": m["seconds"],
                    "within_pass_spread": m["within_pass_spread"],
                    "aa_spread": m["aa_spread"],
                    "effective_spread": m["effective_spread"],
                    "prepare_s": m["prepare_s"] if m["prepare_s"] is not None else "",
                    "gflops": m["gflops"] if m["gflops"] is not None else "",
                    "macs": m["macs"] if m["macs"] is not None else "",
                    "away_from_reference_extents": ev.get("away_from_reference_extents") or "",
                    "diagnostic_basis": ev.get("diagnostic_basis") or "",
                    "value_source": ev.get("value_source") or "",
                    "cap_basis": ev.get("cap_basis") or pt.get("cap_basis") or "",
                    "footprint": ev.get("footprint") if ev.get("footprint") is not None else "",
                    "planner_route_base": ev.get("planner_route_base") or "",
                    "planner_route_selected": ev.get("planner_route_selected") or "",
                    "planner_route_changed": ev.get("planner_route_changed")
                    if ev.get("planner_route_changed") is not None
                    else "",
                    "layout_relation": ev.get("layout_relation") or "",
                    "duplicate_of": ev.get("duplicate_of") or "",
                    "samples_ms_json": json.dumps(m["samples_ms_by_pass"]),
                })

    # Machine-readable paired verdict CSV.
    pair_fields = [
        "mode",
        "target_id",
        "baseline_id",
        "knob",
        "family",
        "engine",
        "baseline_threads",
        "target_threads",
        "baseline_execution_status",
        "target_execution_status",
        "baseline_ms",
        "baseline_spread",
        "target_ms",
        "target_spread",
        "relative_diff",
        "speedup_vs_baseline",
        "combined_spread",
        "verdict",
        "verdict_reason",
    ]
    with pairs_csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=pair_fields)
        writer.writeheader()
        for pair in report.get("pairs") or ():
            writer.writerow({
                "mode": report["mode"],
                **{k: ("" if pair.get(k) is None else pair.get(k)) for k in pair_fields if k != "mode"},
            })

    return {
        "markdown": md_path,
        "json": json_path,
        "summary_csv": summary_csv_path,
        "pairs_csv": pairs_csv_path,
    }
