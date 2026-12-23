"""Loose `l2_evidence` parser, centralized field adapter, and 33-column CSV reader.

The parallel `tcontract-rs` L2 cleanup PR is still finalizing exact enum and key
names inside the `notes` column's `l2_evidence` payload. To avoid rewriting the
runner when those keys settle, this module:

1. Parses CSVs exclusively via the standard library `csv` module, keeping the
   canonical 33-column timing header order intact while diagnosing missing,
   extra, or reordered columns clearly.
2. Parses `notes` loosely by splitting on `"; "` and partitioning each token on
   the first `"="`, while keeping `raw_notes` verbatim.
3. Concentrates all known key mappings (both current `tcontract-rs` keys and
   planned cleanup-PR keys) in one small adapter table (`ADAPTER_KEY_MAP`).
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
import json
import pathlib
import re
from typing import Any, Mapping, Sequence

# Exact 33-column timing CSV header emitted by `zqcbench run` (see
# `tcontract-rs/benchmarks/benchmarks/tcbench/report.rs`). Never reorder.
EXPECTED_TIMING_COLUMNS: tuple[str, ...] = (
    "case",
    "group",
    "dtype",
    "engine",
    "threads",
    "m",
    "n",
    "k",
    "macs",
    "seconds",
    "spread",
    "prepare_s",
    "gflops",
    "regular_a",
    "regular_b",
    "notes",
    "regime",
    "family",
    "order",
    "batch",
    "row",
    "status",
    "note",
    "total_ms",
    "per_item_us",
    "samples_ms",
    "rayon_threads",
    "vendor_threads",
    "case_m",
    "case_n",
    "case_k",
    "layout",
    "base_case",
)

# Minimum columns required to interpret a timing CSV row safely.
REQUIRED_TIMING_COLUMNS: frozenset[str] = frozenset({
    "case",
    "dtype",
    "engine",
    "threads",
    "seconds",
    "spread",
    "notes",
    "regime",
    "family",
    "row",
    "status",
    "note",
    "total_ms",
    "samples_ms",
})

# Exact 12-column census CSV header emitted by `zqcbench verify` / `--census-csv`.
EXPECTED_CENSUS_COLUMNS: tuple[str, ...] = (
    "regime",
    "family",
    "dtype",
    "order",
    "m",
    "n",
    "k",
    "batch",
    "row",
    "threads",
    "status",
    "note",
)

REQUIRED_CENSUS_COLUMNS: frozenset[str] = frozenset({
    "regime",
    "family",
    "dtype",
    "row",
    "threads",
    "status",
    "note",
})

_KEY_RE = re.compile(r"^[A-Za-z0-9_.-]+$")

# Merged `tcontract-rs` `815b8b75` (`l2_evidence=2`) contract constants.
EXPECTED_EVIDENCE_VERSION = "2"
HARNESS_EXECUTION_STATUSES: frozenset[str] = frozenset({
    "ok",
    "not_applicable",
    "unsolvable",
    "above_cap",
    "refused_by_policy",
    "failed",
})
VALID_DIAGNOSTIC_BASES: frozenset[str] = frozenset({
    "whole_tensor",
    "route_slice",
    "abstract_equation_not_route_slice",
    "reference_declaration",
})
VALID_AWAY_VALUES: frozenset[str] = frozenset({"yes", "no", "unavailable"})
LAYOUT_RELATION_DUPLICATE_PREFIX = "duplicate_of:"

# Centralized adapter mapping: normalized attribute -> ordered candidate raw keys
# (earlier keys take precedence when multiple aliases appear in the same note).
# Targets merged `tcontract-rs` `815b8b75` (`l2_evidence=2`) keys.
ADAPTER_KEY_MAP: dict[str, tuple[str, ...]] = {
    "evidence_version": ("l2_evidence",),
    "execution_status": ("execution_status",),
    "diagnostic_basis": ("diagnostic_basis",),
    "control": ("control",),
    "target": ("target", "effective_target"),
    "base_control": ("base_control", "base"),
    "reference_tier": ("reference_tier",),
    "reference_blocker": ("reference_blocker",),
    "reference_blocker_detail": ("reference_blocker_detail",),
    "cap_policy": ("cap_policy",),
    "max_gib": ("max_gib",),
    "cap_basis": ("cap_basis",),
    "layout": ("resolved_layout", "layout"),
    "layout_relation": ("layout_relation",),
    "dtype": ("dtype",),
    "value_source": ("value_source", "source"),
    "reference_extents": ("reference_extents",),
    "reference_c64_footprint": ("reference_c64_footprint",),
    "away_from_reference_extents": ("away_from_reference_extents",),
    "requested_extents": ("requested_extents",),
    "target_difference": ("target_difference",),
    "footprint_mismatch_rel": ("footprint_mismatch_rel",),
    "naux_policy": ("naux_policy",),
    "realized_extents": ("realized_extents",),
    "mac": ("mac", "macs"),
    "operand_bytes": ("operand_bytes",),
    "footprint": ("footprint",),
    "peak": ("peak",),
    "intensity": ("intensity",),
    "evidence_error": ("evidence_error",),
    "planner_route_base": ("planner_route_base",),
    "planner_route_selected": ("planner_route_selected",),
    "planner_route_changed": ("planner_route_changed",),
    "duplicate_of": ("duplicate_of", "layout_duplicate_of"),
    "reason": ("reason",),
    "refusal_reason": ("refusal_reason",),
    "call_name": ("call",),
}

_KNOWN_RAW_KEYS: frozenset[str] = frozenset(
    raw_key for keys in ADAPTER_KEY_MAP.values() for raw_key in keys
)


class CsvFormatError(ValueError):
    """Raised when a timing or census CSV cannot be parsed or lacks required columns."""


@dataclass(frozen=True)
class CsvDiagnostics:
    """Structural diagnostics for a parsed CSV file."""

    path: str
    kind: str  # "timing" or "census"
    actual_columns: tuple[str, ...]
    expected_columns: tuple[str, ...]
    missing_columns: tuple[str, ...]
    extra_columns: tuple[str, ...]
    order_matches_canonical: bool
    row_count: int
    warnings: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "kind": self.kind,
            "column_count": len(self.actual_columns),
            "expected_column_count": len(self.expected_columns),
            "missing_columns": list(self.missing_columns),
            "extra_columns": list(self.extra_columns),
            "order_matches_canonical": self.order_matches_canonical,
            "row_count": self.row_count,
            "warnings": list(self.warnings),
        }


@dataclass(frozen=True)
class ParsedNotes:
    """Result of loosely splitting a `notes` / `note` string into key=value pairs."""

    raw_notes: str
    kv: dict[str, str]
    free_tokens: tuple[str, ...] = ()


@dataclass(frozen=True)
class L2Evidence:
    """Normalized view of `l2_evidence` fields extracted via the central adapter."""

    present: bool
    raw_notes: str
    evidence_version: str | None = None
    control: str | None = None
    target: str | None = None
    base_control: str | None = None
    reference_tier: int | None = None
    reference_blocker: str | None = None
    reference_blocker_detail: str | None = None
    cap_policy: str | None = None
    cap_basis: str | None = None
    diagnostic_basis: str | None = None
    max_gib: float | None = None
    layout: str | None = None
    layout_relation: str | None = None
    dtype: str | None = None
    value_source: str | None = None
    reference_extents: str | None = None
    reference_c64_footprint: int | None = None
    away_from_reference_extents: str | None = None
    requested_extents: str | None = None
    target_difference: str | None = None
    footprint_mismatch_rel: float | None = None
    naux_policy: str | None = None
    realized_extents: str | None = None
    mac: int | None = None
    operand_bytes: str | None = None
    footprint: int | None = None
    peak: int | None = None
    intensity: float | None = None
    evidence_error: str | None = None
    planner_route_base: str | None = None
    planner_route_selected: str | None = None
    planner_route_changed: bool | None = None
    execution_status: str | None = None
    duplicate_of: str | None = None
    reason: str | None = None
    refusal_reason: str | None = None
    call_name: str | None = None
    extra_fields: dict[str, str] = field(default_factory=dict)
    free_tokens: tuple[str, ...] = ()

    @property
    def duplicate_target(self) -> str | None:
        """Preset name duplicated by this layout, derived from `layout_relation=duplicate_of:<preset>`."""
        if self.layout_relation and self.layout_relation.startswith(
            LAYOUT_RELATION_DUPLICATE_PREFIX
        ):
            target = self.layout_relation[len(LAYOUT_RELATION_DUPLICATE_PREFIX):].strip()
            if target:
                return target
        return self.duplicate_of

    @property
    def is_same_as_base(self) -> bool:
        """True when `layout_relation=same_as_base` (equivalent to reference base order)."""
        return self.layout_relation == "same_as_base"

    @property
    def is_v2(self) -> bool:
        """True when this evidence payload explicitly declares `l2_evidence=2`."""
        return self.evidence_version == EXPECTED_EVIDENCE_VERSION

    def to_dict(self) -> dict[str, Any]:
        return {
            "present": self.present,
            "evidence_version": self.evidence_version,
            "control": self.control,
            "target": self.target,
            "base_control": self.base_control,
            "reference_tier": self.reference_tier,
            "reference_blocker": self.reference_blocker,
            "reference_blocker_detail": self.reference_blocker_detail,
            "cap_policy": self.cap_policy,
            "cap_basis": self.cap_basis,
            "diagnostic_basis": self.diagnostic_basis,
            "max_gib": self.max_gib,
            "layout": self.layout,
            "layout_relation": self.layout_relation,
            "dtype": self.dtype,
            "value_source": self.value_source,
            "reference_extents": self.reference_extents,
            "reference_c64_footprint": self.reference_c64_footprint,
            "away_from_reference_extents": self.away_from_reference_extents,
            "requested_extents": self.requested_extents,
            "target_difference": self.target_difference,
            "footprint_mismatch_rel": self.footprint_mismatch_rel,
            "naux_policy": self.naux_policy,
            "realized_extents": self.realized_extents,
            "mac": self.mac,
            "operand_bytes": self.operand_bytes,
            "footprint": self.footprint,
            "peak": self.peak,
            "intensity": self.intensity,
            "evidence_error": self.evidence_error,
            "planner_route_base": self.planner_route_base,
            "planner_route_selected": self.planner_route_selected,
            "planner_route_changed": self.planner_route_changed,
            "execution_status": self.execution_status,
            "duplicate_of": self.duplicate_target,
            "duplicate_target": self.duplicate_target,
            "reason": self.reason,
            "refusal_reason": self.refusal_reason,
            "call_name": self.call_name,
            "extra_fields": dict(self.extra_fields),
            "free_tokens": list(self.free_tokens),
            "raw_notes": self.raw_notes,
        }


@dataclass(frozen=True)
class TimingRow:
    """One parsed row from a 33-column `zqcbench run` CSV."""

    case: str
    group: str
    dtype: str
    engine: str
    threads: int | None
    m: str
    n: str
    k: str
    macs: int | None
    seconds: float | None
    spread: float | None
    prepare_s: float | None
    gflops: float | None
    regular_a: float | None
    regular_b: float | None
    notes: str
    regime: str
    family: str
    order: str
    batch: str
    row: str
    status: str
    note: str
    total_ms: float | None
    per_item_us: float | None
    samples_ms: tuple[float, ...]
    rayon_threads: int | None
    vendor_threads: int | None
    case_m: int | None
    case_n: int | None
    case_k: int | None
    layout: str
    base_case: str
    evidence: L2Evidence
    raw_row: dict[str, str] = field(default_factory=dict)

    @property
    def effective_engine(self) -> str:
        return self.engine or self.row

    @property
    def effective_case(self) -> str:
        return self.case or self.family


@dataclass(frozen=True)
class CensusRow:
    """One parsed row from a 12-column `zqcbench verify` / `--census-csv` file."""

    regime: str
    family: str
    dtype: str
    order: str
    m: str
    n: str
    k: str
    batch: str
    row: str
    threads: int | None
    status: str
    note: str
    evidence: L2Evidence
    raw_row: dict[str, str] = field(default_factory=dict)


def parse_notes_kv(notes: str) -> ParsedNotes:
    """Loosely parse `key=value` entries separated by `"; "` (first `=` splits key/value).

    Splitting strictly on `"; "` (semicolon followed by space) preserves bare `;`
    delimiters inside values such as `layout=a=uiPr;b=rPiv;c=vu`. Any segment
    without `=` or whose left side is not a clean identifier (e.g., an engine
    kernel summary string containing spaces) is kept in `free_tokens`.
    Continuation fragments of free-text fields (`reference_blocker_detail`,
    `refusal_reason`) that themselves contain `"; "` are rejoined to that field.
    In `l2_evidence=2`, `reason=` is always the terminal field of a skipped note,
    so once `reason=` starts, every remaining `"; "` segment is preserved
    verbatim as part of `reason` (even if it contains `=`). Other non-key
    segments stay in `free_tokens`. The original `notes` string is always stored
    verbatim in `raw_notes`.
    """
    raw = notes or ""
    kv: dict[str, str] = {}
    free_tokens: list[str] = []
    if not raw.strip():
        return ParsedNotes(raw_notes=raw, kv=kv, free_tokens=())

    last_free_text_key: str | None = None
    in_terminal_reason = False
    for segment in raw.split("; "):
        token = segment.strip()
        if not token:
            continue
        if in_terminal_reason:
            kv["reason"] = kv["reason"] + "; " + token
            continue
        if "=" in token:
            key, val = token.split("=", 1)
            key_s = key.strip()
            if _KEY_RE.match(key_s):
                if key_s not in kv or kv[key_s] == "":
                    kv[key_s] = val.strip()
                if key_s == "reason":
                    in_terminal_reason = True
                    last_free_text_key = None
                elif key_s in ("reference_blocker_detail", "refusal_reason"):
                    last_free_text_key = key_s
                else:
                    last_free_text_key = None
                continue
        if last_free_text_key is not None:
            kv[last_free_text_key] = kv[last_free_text_key] + "; " + token
        else:
            free_tokens.append(token)

    return ParsedNotes(raw_notes=raw, kv=kv, free_tokens=tuple(free_tokens))


def _first_present(kv: Mapping[str, str], keys: Sequence[str]) -> str | None:
    for key in keys:
        if key in kv and kv[key] != "":
            return kv[key]
    return None


def _parse_int(val: str | None) -> int | None:
    if val is None or val == "":
        return None
    try:
        return int(val)
    except ValueError:
        return None


def _parse_float(val: str | None) -> float | None:
    if val is None or val == "":
        return None
    try:
        return float(val)
    except ValueError:
        return None


def _parse_bool(val: str | None) -> bool | None:
    if val is None or val == "":
        return None
    low = val.strip().lower()
    if low in ("true", "yes", "1"):
        return True
    if low in ("false", "no", "0"):
        return False
    return None


def _parse_samples_ms(raw: str) -> tuple[float, ...]:
    text = (raw or "").strip()
    if not text:
        return ()
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise CsvFormatError(f"malformed samples_ms JSON {text!r}: {exc}") from exc
    if not isinstance(parsed, list):
        raise CsvFormatError(f"samples_ms must be a JSON list, got {type(parsed).__name__}")
    out: list[float] = []
    for item in parsed:
        if isinstance(item, bool) or not isinstance(item, (int, float)):
            raise CsvFormatError(f"non-numeric sample in samples_ms: {item!r}")
        out.append(float(item))
    return tuple(out)


def adapt_l2_evidence(notes: str) -> L2Evidence:
    """Adapt a raw `notes` or `note` string into a normalized `L2Evidence` object."""
    parsed = parse_notes_kv(notes)
    kv = parsed.kv

    extracted: dict[str, str | None] = {
        attr: _first_present(kv, raw_keys)
        for attr, raw_keys in ADAPTER_KEY_MAP.items()
    }
    extra_fields = {k: v for k, v in kv.items() if k not in _KNOWN_RAW_KEYS}

    present = bool(
        extracted["evidence_version"] is not None
        or extracted["control"] is not None
        or extracted["diagnostic_basis"] is not None
        or extracted["cap_basis"] is not None
    )

    return L2Evidence(
        present=present,
        raw_notes=parsed.raw_notes,
        evidence_version=extracted["evidence_version"],
        control=extracted["control"],
        target=extracted["target"],
        base_control=extracted["base_control"],
        reference_tier=_parse_int(extracted["reference_tier"]),
        reference_blocker=extracted["reference_blocker"],
        reference_blocker_detail=extracted["reference_blocker_detail"],
        cap_policy=extracted["cap_policy"],
        cap_basis=extracted["cap_basis"],
        diagnostic_basis=extracted["diagnostic_basis"],
        max_gib=_parse_float(extracted["max_gib"]),
        layout=extracted["layout"],
        layout_relation=extracted["layout_relation"],
        dtype=extracted["dtype"],
        value_source=extracted["value_source"],
        reference_extents=extracted["reference_extents"],
        reference_c64_footprint=_parse_int(extracted["reference_c64_footprint"]),
        away_from_reference_extents=extracted["away_from_reference_extents"],
        requested_extents=extracted["requested_extents"],
        target_difference=extracted["target_difference"],
        footprint_mismatch_rel=_parse_float(extracted["footprint_mismatch_rel"]),
        naux_policy=extracted["naux_policy"],
        realized_extents=extracted["realized_extents"],
        mac=_parse_int(extracted["mac"]),
        operand_bytes=extracted["operand_bytes"],
        footprint=_parse_int(extracted["footprint"]),
        peak=_parse_int(extracted["peak"]),
        intensity=_parse_float(extracted["intensity"]),
        evidence_error=extracted["evidence_error"],
        planner_route_base=extracted["planner_route_base"],
        planner_route_selected=extracted["planner_route_selected"],
        planner_route_changed=_parse_bool(extracted["planner_route_changed"]),
        execution_status=extracted["execution_status"],
        duplicate_of=extracted["duplicate_of"],
        reason=extracted["reason"],
        refusal_reason=extracted["refusal_reason"],
        call_name=extracted["call_name"],
        extra_fields=extra_fields,
        free_tokens=parsed.free_tokens,
    )


def _diagnose_header(
    path: pathlib.Path,
    kind: str,
    header: Sequence[str],
    expected: tuple[str, ...],
    required: frozenset[str],
    row_count: int,
) -> CsvDiagnostics:
    actual = tuple(header)
    actual_set = set(actual)
    expected_set = set(expected)
    missing = tuple(c for c in expected if c not in actual_set)
    extra = tuple(c for c in actual if c not in expected_set)
    order_matches = actual == expected

    warnings: list[str] = []
    if missing:
        warnings.append(
            f"{kind} CSV {path.name}: missing {len(missing)} canonical column(s): {', '.join(missing)}"
        )
    if extra:
        warnings.append(
            f"{kind} CSV {path.name}: extra {len(extra)} unexpected column(s): {', '.join(extra)}"
        )
    if not missing and not extra and not order_matches:
        warnings.append(
            f"{kind} CSV {path.name}: column order differs from canonical {len(expected)}-column schema"
        )

    missing_required = sorted(c for c in required if c not in actual_set)
    if missing_required:
        raise CsvFormatError(
            f"{kind} CSV {path}: missing required column(s): {', '.join(missing_required)} "
            f"(got {len(actual)} columns: {', '.join(actual)})"
        )

    return CsvDiagnostics(
        path=str(path),
        kind=kind,
        actual_columns=actual,
        expected_columns=expected,
        missing_columns=missing,
        extra_columns=extra,
        order_matches_canonical=order_matches,
        row_count=row_count,
        warnings=tuple(warnings),
    )


def _read_csv_rows(path: pathlib.Path) -> tuple[list[str], list[dict[str, str]]]:
    if not path.exists():
        raise CsvFormatError(f"CSV file does not exist: {path}")
    with path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.reader(fh)
        try:
            header = next(reader)
        except StopIteration as exc:
            raise CsvFormatError(f"CSV file is empty (no header): {path}") from exc
        if len(set(header)) != len(header):
            raise CsvFormatError(f"CSV file has duplicate header names: {header}")
        rows: list[dict[str, str]] = []
        for idx, raw_fields in enumerate(reader, start=2):
            if not raw_fields or all(cell == "" for cell in raw_fields):
                continue
            if len(raw_fields) != len(header):
                raise CsvFormatError(
                    f"CSV {path} line {idx}: expected {len(header)} columns, got {len(raw_fields)}"
                )
            rows.append(dict(zip(header, raw_fields)))
    return header, rows


def read_timing_csv(path: pathlib.Path | str) -> tuple[list[TimingRow], CsvDiagnostics]:
    """Read a `zqcbench run` timing CSV using stdlib `csv` and attach diagnostics."""
    csv_path = pathlib.Path(path)
    header, raw_rows = _read_csv_rows(csv_path)
    diag = _diagnose_header(
        csv_path,
        kind="timing",
        header=header,
        expected=EXPECTED_TIMING_COLUMNS,
        required=REQUIRED_TIMING_COLUMNS,
        row_count=len(raw_rows),
    )

    out: list[TimingRow] = []
    for raw in raw_rows:
        notes_text = raw.get("notes", "")
        note_text = raw.get("note", "")
        # `zqcbench run` writes L2 evidence in `notes` for measured rows and in
        # `note` (from census) for skipped rows; parse `notes` first, falling
        # back to `note` when `notes` has no L2 evidence.
        evidence = adapt_l2_evidence(notes_text)
        if not evidence.present and note_text:
            alt = adapt_l2_evidence(note_text)
            if alt.present:
                evidence = alt

        out.append(
            TimingRow(
                case=raw.get("case", ""),
                group=raw.get("group", ""),
                dtype=raw.get("dtype", ""),
                engine=raw.get("engine", ""),
                threads=_parse_int(raw.get("threads")),
                m=raw.get("m", ""),
                n=raw.get("n", ""),
                k=raw.get("k", ""),
                macs=_parse_int(raw.get("macs")),
                seconds=_parse_float(raw.get("seconds")),
                spread=_parse_float(raw.get("spread")),
                prepare_s=_parse_float(raw.get("prepare_s")),
                gflops=_parse_float(raw.get("gflops")),
                regular_a=_parse_float(raw.get("regular_a")),
                regular_b=_parse_float(raw.get("regular_b")),
                notes=notes_text,
                regime=raw.get("regime", ""),
                family=raw.get("family", ""),
                order=raw.get("order", ""),
                batch=raw.get("batch", ""),
                row=raw.get("row", ""),
                status=raw.get("status", ""),
                note=note_text,
                total_ms=_parse_float(raw.get("total_ms")),
                per_item_us=_parse_float(raw.get("per_item_us")),
                samples_ms=_parse_samples_ms(raw.get("samples_ms", "")),
                rayon_threads=_parse_int(raw.get("rayon_threads")),
                vendor_threads=_parse_int(raw.get("vendor_threads")),
                case_m=_parse_int(raw.get("case_m")),
                case_n=_parse_int(raw.get("case_n")),
                case_k=_parse_int(raw.get("case_k")),
                layout=raw.get("layout", ""),
                base_case=raw.get("base_case", ""),
                evidence=evidence,
                raw_row=dict(raw),
            )
        )
    return out, diag


def read_census_csv(path: pathlib.Path | str) -> tuple[list[CensusRow], CsvDiagnostics]:
    """Read a `zqcbench verify` or `--census-csv` file using stdlib `csv`."""
    csv_path = pathlib.Path(path)
    header, raw_rows = _read_csv_rows(csv_path)
    diag = _diagnose_header(
        csv_path,
        kind="census",
        header=header,
        expected=EXPECTED_CENSUS_COLUMNS,
        required=REQUIRED_CENSUS_COLUMNS,
        row_count=len(raw_rows),
    )

    out: list[CensusRow] = []
    for raw in raw_rows:
        note_text = raw.get("note", "")
        out.append(
            CensusRow(
                regime=raw.get("regime", ""),
                family=raw.get("family", ""),
                dtype=raw.get("dtype", ""),
                order=raw.get("order", ""),
                m=raw.get("m", ""),
                n=raw.get("n", ""),
                k=raw.get("k", ""),
                batch=raw.get("batch", ""),
                row=raw.get("row", ""),
                threads=_parse_int(raw.get("threads")),
                status=raw.get("status", ""),
                note=note_text,
                evidence=adapt_l2_evidence(note_text),
                raw_row=dict(raw),
            )
        )
    return out, diag


def extract_target_mismatch_rel(evidence: L2Evidence) -> float | None:
    """Return relative target mismatch if directly reported or parseable from `target_difference`.

    Supports both an explicit `footprint_mismatch_rel` float (planned cleanup PR)
    and existing `target_difference` encodings such as `rel=0.0042`, `+0.42%`,
    or `diff=...,rel=0.025`.
    """
    if evidence.footprint_mismatch_rel is not None:
        return abs(evidence.footprint_mismatch_rel)
    td = (evidence.target_difference or "").strip()
    if not td or td in ("not_applicable", "none", "0", "0.0"):
        return None
    m_rel = re.search(r"rel=([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)", td)
    if m_rel:
        return abs(float(m_rel.group(1)))
    m_pct = re.search(r"([+-]?\d+(?:\.\d+)?)\s*%", td)
    if m_pct:
        return abs(float(m_pct.group(1))) / 100.0
    return None
