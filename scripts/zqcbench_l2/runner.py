"""Safe executor for ZQCBench L2 diagnostic `precheck` (`verify`) and `timing` (`run`).

Safety boundaries enforced by this module:
- Refuses to launch any subprocess unless `execute=True` (`--execute`) is passed.
- In `real` mode, refuses execution without a declared host/profile identifier,
  and refuses `timing` without an explicit external wrapper/binding command
  (e.g. `pinned.sh` template or `srun`/`taskset` prefix; no host path is
  hardcoded in this package).
- Refuses to write artifacts into `data/v2-results/` or `result-v2/`.
- Strips inherited thread-budget environment variables before invoking
  `zqcbench` and records provenance (harness git commit/dirty, binary SHA-256,
  optional `TBLIS_ROOT` / `libtblis.so` SHA-256 / provider JSON copy, host
  metadata, CPU binding, and `cap_basis: operand_footprint_ABC`) into
  `<out>/manifest.json` (`schema: zqcbench-l2-run/v1`).
"""
from __future__ import annotations

from dataclasses import dataclass
import datetime as dt
import hashlib
import json
import os
import pathlib
import platform
import shutil
import subprocess
import time
from typing import Any, Mapping, Sequence

from . import CAP_BASIS, RUN_SCHEMA
from .evidence import (
    CensusRow,
    CsvDiagnostics,
    CsvFormatError,
    EXPECTED_EVIDENCE_VERSION,
    HARNESS_EXECUTION_STATUSES,
    L2Evidence,
    TimingRow,
    adapt_l2_evidence,
    read_census_csv,
    read_timing_csv,
)
from .plan import DiagnosticPlan, DiagnosticPoint, PlannedCommand, build_plan_commands

STRIPPED_THREAD_ENV_VARS: tuple[str, ...] = (
    "OMP_NUM_THREADS",
    "RAYON_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "MKL_NUM_THREADS",
)

# Execution statuses strictly separated from diagnostic verdicts.
EXECUTION_STATUS_OK = "ok"
EXECUTION_STATUS_REFUSED_EXPECTED = "refused_expected"
EXECUTION_STATUS_REFUSAL_MISMATCH = "refusal_mismatch"
EXECUTION_STATUS_REFUSED_BY_POLICY = "refused_by_policy"
EXECUTION_STATUS_ABOVE_CAP = "above_cap"
EXECUTION_STATUS_NOT_APPLICABLE = "not_applicable"
EXECUTION_STATUS_UNSOLVABLE = "unsolvable"
EXECUTION_STATUS_TIMEOUT = "timeout"
EXECUTION_STATUS_FAILED = "failed"


class ExecutionSafetyError(RuntimeError):
    """Raised when a safety precondition blocks launching `zqcbench`."""


@dataclass(frozen=True)
class RunConfig:
    """Configuration for executing a `precheck` or `timing` session."""

    plan: DiagnosticPlan
    binary: pathlib.Path
    out_dir: pathlib.Path
    phase: str  # "precheck" or "timing"
    execute: bool = False
    mode: str = "real"  # "real" or "mock"
    profile: str | None = None
    wrapper: Sequence[str] | str | None = None
    cpu_sets: Mapping[int, str] | None = None
    harness_dir: pathlib.Path | None = None
    harness_commit_override: str | None = None
    tblis_root: pathlib.Path | None = None
    tblis_providers_json: pathlib.Path | None = None
    cwd: pathlib.Path | None = None
    timeout_s: float | None = None
    point_ids: Sequence[str] | None = None


def _utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _git_provenance(repo_dir: pathlib.Path) -> dict[str, Any]:
    info: dict[str, Any] = {
        "path": str(repo_dir.resolve()),
        "commit": None,
        "dirty": None,
        "error": None,
    }
    if not repo_dir.exists():
        info["error"] = f"directory does not exist: {repo_dir}"
        return info
    try:
        rev = subprocess.run(
            ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
        if rev.returncode != 0:
            info["error"] = rev.stderr.strip() or f"git rev-parse exited {rev.returncode}"
            return info
        info["commit"] = rev.stdout.strip()

        st = subprocess.run(
            ["git", "-C", str(repo_dir), "status", "--porcelain"],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
        if st.returncode == 0:
            info["dirty"] = bool(st.stdout.strip())
    except (OSError, subprocess.SubprocessError) as exc:
        info["error"] = str(exc)
    return info


def _find_libtblis(tblis_root: pathlib.Path) -> pathlib.Path | None:
    for rel in ("lib/libtblis.so", "lib64/libtblis.so"):
        candidate = tblis_root / rel
        if candidate.is_file():
            return candidate
    return None


def _collect_tblis_provenance(
    tblis_root: pathlib.Path | None,
    providers_json: pathlib.Path | None,
    out_dir: pathlib.Path,
) -> dict[str, Any]:
    info: dict[str, Any] = {
        "root": str(tblis_root) if tblis_root else None,
        "libtblis_path": None,
        "libtblis_sha256": None,
        "providers_json_source": str(providers_json) if providers_json else None,
        "providers_json_copy": None,
        "providers_json_sha256": None,
        "providers": None,
    }
    if tblis_root is not None:
        lib = _find_libtblis(tblis_root)
        if lib is not None:
            info["libtblis_path"] = str(lib)
            info["libtblis_sha256"] = _sha256_file(lib)
    if providers_json is not None:
        if not providers_json.is_file():
            raise ExecutionSafetyError(
                f"TBLIS providers JSON does not exist: {providers_json}"
            )
        raw = providers_json.read_bytes()
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ExecutionSafetyError(
                f"invalid TBLIS providers JSON {providers_json}: {exc}"
            ) from exc
        copy_path = out_dir / "tblis-providers.json"
        copy_path.write_bytes(raw)
        info["providers_json_copy"] = copy_path.name
        info["providers_json_sha256"] = hashlib.sha256(raw).hexdigest()
        info["providers"] = parsed
    return info


def _host_info(profile: str | None) -> dict[str, Any]:
    return {
        "profile": profile,
        "hostname": platform.node(),
        "os": f"{platform.system()} {platform.release()}",
        "arch": platform.machine(),
        "logical_cpus": os.cpu_count(),
    }


def _check_out_dir_not_v2_publication(out_dir: pathlib.Path) -> None:
    parts = out_dir.resolve().parts
    for idx, part in enumerate(parts):
        if part == "result-v2":
            raise ExecutionSafetyError(
                f"refusing to write L2 diagnostics inside result-v2/: {out_dir}"
            )
        if part == "data" and idx + 1 < len(parts) and parts[idx + 1] == "v2-results":
            raise ExecutionSafetyError(
                f"refusing to write L2 diagnostics inside data/v2-results/: {out_dir}"
            )


def validate_execution_safety(cfg: RunConfig) -> None:
    """Enforce all pre-execution safety boundaries before spawning any process."""
    if not cfg.execute:
        raise ExecutionSafetyError(
            "refusing to execute zqcbench without explicit --execute flag "
            "(use the `plan` subcommand for dry-run inspection)"
        )
    if cfg.mode not in ("real", "mock"):
        raise ExecutionSafetyError(f"mode must be 'real' or 'mock', got {cfg.mode!r}")
    if cfg.phase not in ("precheck", "timing"):
        raise ExecutionSafetyError(
            f"phase must be 'precheck' or 'timing', got {cfg.phase!r}"
        )
    _check_out_dir_not_v2_publication(cfg.out_dir)

    if not cfg.binary.is_file():
        raise ExecutionSafetyError(f"zqcbench binary does not exist: {cfg.binary}")
    if not os.access(cfg.binary, os.X_OK):
        raise ExecutionSafetyError(f"zqcbench binary is not executable: {cfg.binary}")

    if cfg.mode == "real":
        if not cfg.profile or not cfg.profile.strip():
            raise ExecutionSafetyError(
                "real execution requires an explicit host/profile identifier (--profile)"
            )
        if cfg.phase == "timing" and not cfg.wrapper:
            raise ExecutionSafetyError(
                "real timing execution requires an explicit external CPU binding / guard "
                "wrapper (--wrapper, e.g. pinned.sh template or taskset/srun prefix)"
            )


def _prepare_child_env(
    tblis_root: pathlib.Path | None,
) -> tuple[dict[str, str], dict[str, Any]]:
    env = dict(os.environ)
    stripped: dict[str, str | None] = {}
    for var in STRIPPED_THREAD_ENV_VARS:
        stripped[var] = env.pop(var, None)

    loader_added: list[str] = []
    if tblis_root is not None:
        env["TBLIS_ROOT"] = str(tblis_root)
        for sub in ("lib", "lib64"):
            cand = tblis_root / sub
            if cand.is_dir():
                loader_added.append(str(cand))
        if loader_added:
            prev = env.get("LD_LIBRARY_PATH", "")
            env["LD_LIBRARY_PATH"] = ":".join(
                loader_added + ([prev] if prev else [])
            )

    summary = {
        "stripped_thread_vars": {k: (v is not None) for k, v in stripped.items()},
        "tblis_root": str(tblis_root) if tblis_root else None,
        "loader_paths_prepended": loader_added,
    }
    return env, summary


def _infer_non_ok_status(text: str) -> str | None:
    """Fallback status inference used ONLY when no explicit `execution_status=` is present."""
    low = text.lower()
    if "refused_by_policy" in low or "plan only" in low or "tier 2" in low:
        return EXECUTION_STATUS_REFUSED_BY_POLICY
    if "above --max-gib" in low or "above_cap" in low or "exceeds --max-gib" in low:
        return EXECUTION_STATUS_ABOVE_CAP
    if "unsolvable" in low or "cannot solve" in low or "no solution" in low:
        return EXECUTION_STATUS_UNSOLVABLE
    if "not_applicable" in low or "not applicable" in low:
        return EXECUTION_STATUS_NOT_APPLICABLE
    return None


def _is_expected_dtype_skip(note: str) -> bool:
    low = (note or "").lower()
    return (
        "not the row's storage type" in low
        or "not the dtype control's target" in low
        or "wrong dtype" in low
    )


def _has_l2_identity(case_id: str, family: str, regime: str) -> bool:
    return "@l2=" in case_id or "@l2=" in family or regime == "zqcbench-l2"


def _extract_harness_evidence(
    timing_rows: Sequence[TimingRow] | None,
    census_rows: Sequence[CensusRow] | None,
    stdout_text: str,
) -> tuple[str | None, dict[str, Any], list[str]]:
    """Extract explicit `l2_evidence=2` `execution_status`, representative evidence, and CSV statuses.

    Prefer rows from the `plan` engine (whose `planner_route_*` fields are not
    `not_applicable`) and skip pure other-dtype skips when another row carries
    the real status. Falls back to `L2:` / `l2_evidence=` lines printed on stdout
    when no CSV row carried evidence.
    """
    csv_statuses: set[str] = set()
    candidates: list[tuple[int, L2Evidence]] = []

    for r in timing_rows or ():
        if r.status:
            csv_statuses.add(r.status)
        if r.evidence.present:
            is_dtype_skip = r.status != "ok" and _is_expected_dtype_skip(r.note)
            if is_dtype_skip:
                candidates.append((9, r.evidence))
            else:
                prio = 0 if (r.status == "ok" and r.effective_engine == "plan") else (
                    1 if r.status == "ok" else (2 if r.effective_engine == "plan" else 3)
                )
                candidates.append((prio, r.evidence))

    for cr in census_rows or ():
        if cr.status:
            csv_statuses.add(cr.status)
        if cr.evidence.present:
            is_dtype_skip = cr.status != "ok" and _is_expected_dtype_skip(cr.note)
            if is_dtype_skip:
                candidates.append((10, cr.evidence))
            else:
                prio = 4 if (cr.status == "ok" and cr.row == "plan") else (
                    5 if cr.status == "ok" else (6 if cr.row == "plan" else 7)
                )
                candidates.append((prio, cr.evidence))

    for line in (stdout_text or "").splitlines():
        stripped = line.strip()
        if "l2_evidence=" not in stripped:
            continue
        idx = stripped.find("l2_evidence=")
        ev = adapt_l2_evidence(stripped[idx:])
        if ev.present:
            candidates.append((8, ev))

    if not candidates:
        return None, {}, sorted(csv_statuses)

    candidates.sort(key=lambda item: item[0])
    chosen = candidates[0][1]
    explicit_status: str | None = None
    for _, ev in candidates:
        st = (ev.execution_status or "").strip().lower()
        if st in HARNESS_EXECUTION_STATUSES:
            explicit_status = st
            break

    return explicit_status, chosen.to_dict(), sorted(csv_statuses)


def classify_invocation(
    point: DiagnosticPoint,
    phase: str,
    *,
    exit_code: int | None,
    timed_out: bool,
    stdout_text: str,
    stderr_text: str,
    timing_rows: Sequence[TimingRow] | None,
    census_rows: Sequence[CensusRow] | None,
    csv_error: str | None,
) -> tuple[str, list[str], dict[str, Any]]:
    """Classify one invocation into a runner `execution_status` and concrete reasons.

    Strictly separates `execution_status` from diagnostic `verdict`. When
    `l2_evidence=2` emits an explicit `execution_status` (`ok`, `not_applicable`,
    `unsolvable`, `above_cap`, `refused_by_policy`, `failed`), that status takes
    precedence over free-text inference while preserving raw CSV `status`
    (`ok`/`skipped`) separately in `evidence_summary["csv_statuses"]`.
    """
    reasons: list[str] = []
    harness_status, base_ev_summary, csv_statuses = _extract_harness_evidence(
        timing_rows, census_rows, stdout_text
    )
    evidence_summary: dict[str, Any] = dict(base_ev_summary)
    evidence_summary["harness_execution_status"] = harness_status
    evidence_summary["csv_statuses"] = csv_statuses

    if timed_out:
        return EXECUTION_STATUS_TIMEOUT, ["process timed out"], evidence_summary

    all_notes = [stdout_text, stderr_text]
    if harness_status:
        all_notes.append(f"execution_status={harness_status}")
    if evidence_summary.get("reason"):
        all_notes.append(str(evidence_summary["reason"]))
    if census_rows:
        all_notes.extend(r.note for r in census_rows if r.note)
    if timing_rows:
        all_notes.extend(r.note for r in timing_rows if r.note)
        all_notes.extend(r.notes for r in timing_rows if r.notes)
    combined_text = "\n".join(all_notes)

    if point.expect.outcome == "refuse":
        if csv_error is not None:
            reasons.append(f"CSV parse error: {csv_error}")
        ok_timing = [r for r in (timing_rows or ()) if r.status == "ok"]
        ok_census = [r for r in (census_rows or ()) if r.status == "ok"]
        if exit_code == 0:
            reasons.append("expected refusal (non-zero exit), but command exited 0")
        elif exit_code not in point.expect.exit_codes:
            reasons.append(
                f"exit code {exit_code} not in expected refusal set {list(point.expect.exit_codes)}"
            )
        if ok_timing or ok_census:
            reasons.append(
                f"expected refusal, but produced {len(ok_timing)} ok timing / "
                f"{len(ok_census)} ok census row(s)"
            )
        low_combined = combined_text.lower()
        for substr in point.expect.reason_contains:
            if substr.lower() not in low_combined:
                reasons.append(
                    f"expected refusal reason substring {substr!r} not found in stdout/stderr/census"
                )
        if not reasons:
            detail = f"refused as expected (exit={exit_code}"
            if harness_status:
                detail += f", harness_execution_status={harness_status}"
            detail += ")"
            return EXECUTION_STATUS_REFUSED_EXPECTED, [detail], evidence_summary
        return EXECUTION_STATUS_REFUSAL_MISMATCH, reasons, evidence_summary

    # expect.outcome == "run"
    if csv_error is not None:
        return EXECUTION_STATUS_FAILED, [f"CSV parse error: {csv_error}"], evidence_summary

    if exit_code != 0:
        if harness_status and harness_status != EXECUTION_STATUS_OK:
            status = harness_status
            reasons.append(
                f"non-zero exit code {exit_code} with explicit harness execution_status={harness_status}"
            )
            if evidence_summary.get("reason"):
                reasons.append(f"reason: {evidence_summary['reason']}")
            return status, reasons, evidence_summary

        inferred = _infer_non_ok_status(combined_text)
        status = inferred or EXECUTION_STATUS_FAILED
        reasons.append(f"non-zero exit code {exit_code} (expected 0)")
        if inferred:
            reasons.append(f"diagnostic output indicates {inferred}")
        return status, reasons, evidence_summary

    # Exit code 0: inspect rows strictly.
    if phase == "timing":
        if timing_rows is None:
            reasons.append("exit code 0 but timing CSV was not created")
            if harness_status and harness_status != EXECUTION_STATUS_OK:
                reasons.append(f"harness execution_status={harness_status}")
            return EXECUTION_STATUS_FAILED, reasons, evidence_summary
        rows = list(timing_rows)
        ok_rows = [r for r in rows if r.status == "ok"]
        if not ok_rows:
            reasons.append("exit code 0 but timing CSV contains 0 ok rows")
            if harness_status and harness_status != EXECUTION_STATUS_OK:
                reasons.append(f"harness execution_status={harness_status}")
            return EXECUTION_STATUS_FAILED, reasons, evidence_summary

        # Check explicit non-ok execution_status reported inside l2_evidence.
        for r in ok_rows:
            ev_st = (r.evidence.execution_status or "").strip().lower()
            if ev_st and ev_st != "ok":
                ev_out = r.evidence.to_dict()
                ev_out["harness_execution_status"] = ev_st
                ev_out["csv_statuses"] = csv_statuses
                return (
                    ev_st,
                    [f"row {r.effective_case}/{r.effective_engine} reported execution_status={ev_st}"],
                    ev_out,
                )

        # Intrinsic dtype check.
        ok_dtypes = sorted({r.dtype for r in ok_rows if r.dtype})
        if point.expect.intrinsic_dtype is not None:
            if point.expect.intrinsic_dtype not in ok_dtypes:
                reasons.append(
                    f"expected intrinsic dtype {point.expect.intrinsic_dtype!r}, "
                    f"got ok dtypes {ok_dtypes}"
                )
            unexpected_dtypes = [d for d in ok_dtypes if d != point.expect.intrinsic_dtype]
            if unexpected_dtypes:
                reasons.append(
                    f"unexpected ok dtype(s) {unexpected_dtypes} (expected {point.expect.intrinsic_dtype!r})"
                )
            intrinsic_dtype = point.expect.intrinsic_dtype
        else:
            if len(ok_dtypes) != 1:
                reasons.append(f"expected exactly 1 intrinsic ok dtype, got {ok_dtypes}")
            intrinsic_dtype = ok_dtypes[0] if ok_dtypes else None

        # Verify every requested engine succeeded for the intrinsic dtype.
        if intrinsic_dtype is not None:
            ok_engines = {
                r.effective_engine for r in ok_rows if r.dtype == intrinsic_dtype
            }
            missing_engines = [e for e in point.engines if e not in ok_engines]
            if missing_engines:
                reasons.append(
                    f"missing ok timing row(s) for engine(s) {missing_engines} "
                    f"at intrinsic dtype {intrinsic_dtype}"
                )

        # Verify no unexpected skips on intrinsic dtype (in timing CSV or census CSV).
        for r in rows:
            if r.status != "ok":
                if intrinsic_dtype is not None and r.dtype == intrinsic_dtype:
                    reasons.append(
                        f"unexpected non-ok timing row status={r.status!r} for "
                        f"engine={r.effective_engine!r} dtype={r.dtype!r}: {r.note}"
                    )
                elif not _is_expected_dtype_skip(r.note):
                    reasons.append(
                        f"unexpected skip reason on dtype={r.dtype!r} engine={r.effective_engine!r}: {r.note!r}"
                    )
        for cr in census_rows or ():
            if cr.status != "ok":
                if intrinsic_dtype is not None and cr.dtype == intrinsic_dtype:
                    reasons.append(
                        f"unexpected non-ok census row status={cr.status!r} for "
                        f"engine={cr.row!r} dtype={cr.dtype!r}: {cr.note}"
                    )
                elif not _is_expected_dtype_skip(cr.note):
                    reasons.append(
                        f"unexpected census skip reason on dtype={cr.dtype!r} engine={cr.row!r}: {cr.note!r}"
                    )

        # Verify diagnostic identity, v2 contract version, and numeric samples on every ok row.
        for r in ok_rows:
            is_l2 = _has_l2_identity(r.case, r.family, r.regime)
            if point.is_control_diagnostic:
                if not is_l2:
                    reasons.append(
                        f"control point row missing '@l2=' or regime 'zqcbench-l2' "
                        f"(case={r.case!r}, regime={r.regime!r})"
                    )
                if not r.evidence.present:
                    reasons.append(
                        f"control point row missing l2_evidence in notes (engine={r.effective_engine!r})"
                    )
                elif r.evidence.evidence_version != EXPECTED_EVIDENCE_VERSION:
                    reasons.append(
                        f"control point row emitted l2_evidence={r.evidence.evidence_version!r} "
                        f"(requires l2_evidence={EXPECTED_EVIDENCE_VERSION}; engine={r.effective_engine!r})"
                    )
            elif point.expect.is_reference and is_l2:
                reasons.append(
                    f"reference point row unexpectedly marked as L2 diagnostic "
                    f"(case={r.case!r}, regime={r.regime!r})"
                )

            if r.total_ms is None and r.seconds is None:
                reasons.append(
                    f"ok timing row for engine={r.effective_engine!r} has neither total_ms nor seconds"
                )
            if not r.samples_ms:
                reasons.append(
                    f"ok timing row for engine={r.effective_engine!r} has empty samples_ms"
                )

        # Capture representative evidence summary (prefer `plan` engine if present).
        rep_row = next((r for r in ok_rows if r.effective_engine == "plan"), ok_rows[0])
        evidence_summary = rep_row.evidence.to_dict()
        evidence_summary["harness_execution_status"] = (
            rep_row.evidence.execution_status or harness_status
        )
        evidence_summary["csv_statuses"] = csv_statuses
        evidence_summary["intrinsic_dtype"] = intrinsic_dtype
        evidence_summary["ok_engines"] = sorted({r.effective_engine for r in ok_rows})

        if reasons:
            return EXECUTION_STATUS_FAILED, reasons, evidence_summary
        return EXECUTION_STATUS_OK, [], evidence_summary

    # phase == "precheck" (`verify`)
    c_rows = list(census_rows or ())
    ok_c = [r for r in c_rows if r.status == "ok"]
    if not ok_c:
        reasons.append("exit code 0 but verify census CSV contains 0 ok rows")
        if harness_status and harness_status != EXECUTION_STATUS_OK:
            reasons.append(f"harness execution_status={harness_status}")
        return EXECUTION_STATUS_FAILED, reasons, evidence_summary

    for cr in ok_c:
        ev_st = (cr.evidence.execution_status or "").strip().lower()
        if ev_st and ev_st != "ok":
            ev_out = cr.evidence.to_dict()
            ev_out["harness_execution_status"] = ev_st
            ev_out["csv_statuses"] = csv_statuses
            return (
                ev_st,
                [f"verify row {cr.family}/{cr.row} reported execution_status={ev_st}"],
                ev_out,
            )

    ok_dtypes = sorted({r.dtype for r in ok_c if r.dtype})
    if point.expect.intrinsic_dtype is not None:
        if point.expect.intrinsic_dtype not in ok_dtypes:
            reasons.append(
                f"expected intrinsic dtype {point.expect.intrinsic_dtype!r}, "
                f"got ok dtypes {ok_dtypes}"
            )
        intrinsic_dtype = point.expect.intrinsic_dtype
    else:
        if len(ok_dtypes) != 1:
            reasons.append(f"expected exactly 1 intrinsic ok dtype in verify, got {ok_dtypes}")
        intrinsic_dtype = ok_dtypes[0] if ok_dtypes else None

    if intrinsic_dtype is not None:
        ok_engines = {r.row for r in ok_c if r.dtype == intrinsic_dtype}
        missing_engines = [e for e in point.engines if e not in ok_engines]
        if missing_engines:
            reasons.append(
                f"verify missing ok census row(s) for engine(s) {missing_engines} "
                f"at intrinsic dtype {intrinsic_dtype}"
            )

    for cr in c_rows:
        if cr.status != "ok":
            if intrinsic_dtype is not None and cr.dtype == intrinsic_dtype:
                reasons.append(
                    f"unexpected non-ok verify census row status={cr.status!r} for "
                    f"engine={cr.row!r} dtype={cr.dtype!r}: {cr.note}"
                )
            elif not _is_expected_dtype_skip(cr.note):
                reasons.append(
                    f"unexpected verify skip reason on dtype={cr.dtype!r} engine={cr.row!r}: {cr.note!r}"
                )

    for cr in ok_c:
        is_l2 = _has_l2_identity(cr.family, cr.family, cr.regime)
        if point.is_control_diagnostic:
            if not is_l2:
                reasons.append(
                    f"control verify row missing '@l2=' or regime 'zqcbench-l2' "
                    f"(family={cr.family!r}, regime={cr.regime!r})"
                )
            if not cr.evidence.present:
                reasons.append(
                    f"control verify row missing l2_evidence in census note (engine={cr.row!r})"
                )
            elif cr.evidence.evidence_version != EXPECTED_EVIDENCE_VERSION:
                reasons.append(
                    f"control verify row emitted l2_evidence={cr.evidence.evidence_version!r} "
                    f"(requires l2_evidence={EXPECTED_EVIDENCE_VERSION}; engine={cr.row!r})"
                )
        elif point.expect.is_reference and is_l2:
            reasons.append(
                f"reference verify row unexpectedly marked as L2 diagnostic "
                f"(family={cr.family!r}, regime={cr.regime!r})"
            )

    rep_c = next((r for r in ok_c if r.row == "plan"), ok_c[0])
    evidence_summary = rep_c.evidence.to_dict()
    evidence_summary["harness_execution_status"] = (
        rep_c.evidence.execution_status or harness_status
    )
    evidence_summary["csv_statuses"] = csv_statuses
    evidence_summary["intrinsic_dtype"] = intrinsic_dtype
    evidence_summary["ok_engines"] = sorted({r.row for r in ok_c})

    if reasons:
        return EXECUTION_STATUS_FAILED, reasons, evidence_summary
    return EXECUTION_STATUS_OK, [], evidence_summary


def _relpath(path: pathlib.Path | str | None, root: pathlib.Path) -> str | None:
    if path is None:
        return None
    p = pathlib.Path(path)
    try:
        return str(p.relative_to(root))
    except ValueError:
        return str(p)


def execute_session(cfg: RunConfig) -> dict[str, Any]:
    """Run all planned invocations for `precheck` or `timing` and write `manifest.json`."""
    validate_execution_safety(cfg)

    out_dir = cfg.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    # Archive the exact plan YAML if loaded from disk.
    plan_copy_name: str | None = None
    if cfg.plan.source_path and pathlib.Path(cfg.plan.source_path).is_file():
        shutil.copy2(cfg.plan.source_path, out_dir / "plan.yaml")
        plan_copy_name = "plan.yaml"

    binary_sha256 = _sha256_file(cfg.binary)
    harness_prov: dict[str, Any]
    if cfg.harness_dir is not None:
        harness_prov = _git_provenance(cfg.harness_dir)
    else:
        harness_prov = {
            "path": None,
            "commit": cfg.harness_commit_override,
            "dirty": None,
            "error": None if cfg.harness_commit_override else "harness checkout not provided",
        }
    if cfg.harness_commit_override and not harness_prov.get("commit"):
        harness_prov["commit"] = cfg.harness_commit_override

    runner_repo_root = pathlib.Path(__file__).resolve().parents[2]
    runner_prov = _git_provenance(runner_repo_root)
    tblis_prov = _collect_tblis_provenance(
        cfg.tblis_root, cfg.tblis_providers_json, out_dir
    )

    commands = build_plan_commands(
        cfg.plan,
        binary=cfg.binary,
        out_dir=out_dir,
        phase=cfg.phase,
        wrapper=cfg.wrapper,
        cpu_sets=cfg.cpu_sets,
        point_ids=cfg.point_ids,
    )

    cwd_path = (cfg.cwd or pathlib.Path.cwd()).resolve()
    child_env, env_summary = _prepare_child_env(cfg.tblis_root)
    created_at = _utc_now()
    invocations: list[dict[str, Any]] = []

    for cmd in commands:
        point = cfg.plan.point_by_id(cmd.point_id)
        pass_dir = pathlib.Path(cmd.output_dir)
        pass_dir.mkdir(parents=True, exist_ok=True)

        started_at = _utc_now()
        t0 = time.monotonic()
        timed_out = False
        exit_code: int | None = None
        stdout_text = ""
        stderr_text = ""

        try:
            proc = subprocess.run(
                list(cmd.argv),
                cwd=str(cwd_path),
                env=child_env,
                capture_output=True,
                text=True,
                check=False,
                timeout=cfg.timeout_s,
            )
            exit_code = proc.returncode
            stdout_text = proc.stdout or ""
            stderr_text = proc.stderr or ""
        except subprocess.TimeoutExpired as exc:
            timed_out = True
            stdout_text = (
                exc.stdout.decode("utf-8", errors="replace")
                if isinstance(exc.stdout, bytes)
                else (exc.stdout or "")
            )
            stderr_text = (
                exc.stderr.decode("utf-8", errors="replace")
                if isinstance(exc.stderr, bytes)
                else (exc.stderr or "")
            )
        duration_s = round(time.monotonic() - t0, 6)
        ended_at = _utc_now()

        pathlib.Path(cmd.stdout_path).write_text(stdout_text, encoding="utf-8")
        pathlib.Path(cmd.stderr_path).write_text(stderr_text, encoding="utf-8")

        timing_rows: list[TimingRow] | None = None
        census_rows: list[CensusRow] | None = None
        csv_diags: dict[str, Any] = {}
        csv_error: str | None = None

        if cmd.csv_path and pathlib.Path(cmd.csv_path).is_file():
            try:
                timing_rows, t_diag = read_timing_csv(cmd.csv_path)
                csv_diags["timing"] = t_diag.to_dict()
            except CsvFormatError as exc:
                csv_error = str(exc)

        if cmd.census_csv_path and pathlib.Path(cmd.census_csv_path).is_file():
            try:
                census_rows, c_diag = read_census_csv(cmd.census_csv_path)
                csv_diags["census"] = c_diag.to_dict()
            except CsvFormatError as exc:
                if csv_error is None:
                    csv_error = str(exc)

        exec_status, status_reasons, ev_summary = classify_invocation(
            point,
            cmd.phase,
            exit_code=exit_code,
            timed_out=timed_out,
            stdout_text=stdout_text,
            stderr_text=stderr_text,
            timing_rows=timing_rows,
            census_rows=census_rows,
            csv_error=csv_error,
        )

        record: dict[str, Any] = {
            "point_id": cmd.point_id,
            "knob": cmd.knob,
            "family": cmd.family,
            "tiers": list(cmd.tiers),
            "threads": cmd.threads,
            "phase": cmd.phase,
            "pass_index": cmd.pass_index,
            "expect": point.expect.to_dict(),
            "argv": list(cmd.argv),
            "zqcbench_argv": list(cmd.zqcbench_argv),
            "cwd": str(cwd_path),
            "env_summary": env_summary,
            "started_at": started_at,
            "ended_at": ended_at,
            "duration_s": duration_s,
            "exit_code": exit_code,
            "timed_out": timed_out,
            "stdout_path": _relpath(cmd.stdout_path, out_dir),
            "stderr_path": _relpath(cmd.stderr_path, out_dir),
            "csv_path": _relpath(cmd.csv_path, out_dir)
            if cmd.csv_path and pathlib.Path(cmd.csv_path).is_file()
            else None,
            "census_csv_path": _relpath(cmd.census_csv_path, out_dir)
            if pathlib.Path(cmd.census_csv_path).is_file()
            else None,
            "guard_log_path": _relpath(cmd.guard_log_path, out_dir)
            if cmd.guard_log_path and pathlib.Path(cmd.guard_log_path).is_file()
            else None,
            "execution_status": exec_status,
            "harness_execution_status": ev_summary.get("harness_execution_status"),
            "csv_statuses": ev_summary.get("csv_statuses", []),
            "status_reasons": status_reasons,
            "csv_diagnostics": csv_diags,
            "evidence_summary": ev_summary,
        }
        (pass_dir / "meta.json").write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf-8"
        )
        invocations.append(record)

    status_counts: dict[str, int] = {}
    for inv in invocations:
        st = inv["execution_status"]
        status_counts[st] = status_counts.get(st, 0) + 1

    manifest: dict[str, Any] = {
        "schema": RUN_SCHEMA,
        "mode": cfg.mode,
        "phase": cfg.phase,
        "cap_basis": CAP_BASIS,
        "created_at": created_at,
        "completed_at": _utc_now(),
        "host": _host_info(cfg.profile),
        "cpu_binding": {
            "wrapper": list(cfg.wrapper)
            if isinstance(cfg.wrapper, (list, tuple))
            else cfg.wrapper,
            "cpu_sets": {str(k): v for k, v in (cfg.cpu_sets or {}).items()},
            "mode_note": "mock-unpinned" if cfg.mode == "mock" and not cfg.wrapper else "external-wrapper",
        },
        "harness": harness_prov,
        "runner_repo": runner_prov,
        "binary": {
            "path": str(cfg.binary.resolve()),
            "sha256": binary_sha256,
        },
        "tblis": tblis_prov,
        "plan": {
            "name": cfg.plan.name,
            "schema": cfg.plan.schema,
            "source_path": cfg.plan.source_path,
            "source_sha256": cfg.plan.source_sha256,
            "seed_manifest_path": cfg.plan.seed_manifest_path,
            "seed_manifest_sha256": cfg.plan.seed_manifest_sha256,
            "copy_path": plan_copy_name,
            "definition": cfg.plan.to_dict(),
        },
        "summary": {
            "total_invocations": len(invocations),
            "status_counts": status_counts,
            "refusal_mismatches": status_counts.get(EXECUTION_STATUS_REFUSAL_MISMATCH, 0),
        },
        "invocations": invocations,
    }

    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return manifest
