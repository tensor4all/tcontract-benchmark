"""Declarative L2 diagnostic plan loader, schema validator, and command generator.

A plan YAML file (`schema: zqcbench-l2-plan/v1`) declares diagnostic points
independent of `benchmarks/suites-v2/zqcbench.yaml` and independent of
`campaign_toolkit`. Validation fails closed on unknown keys or invalid values
with exact field locations.

Command generation emits explicit `zqcbench verify` / `zqcbench run` argv
vectors using `--engines` (never `--rows`) and expands multi-pass repetition
(`passes`, default 2) into separate runner invocations — never passing `--aa`
to the `zqcbench` binary.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
import pathlib
import re
import shlex
from typing import Any, Mapping, Sequence

import yaml

from . import CAP_BASIS, PLAN_SCHEMA

VALID_KNOBS: frozenset[str] = frozenset({
    "work",
    "footprint",
    "aspect",
    "layout",
    "dtype",
    "threads",
    "scale",
    "reference",
    "refusal",
    "guard",
})

VALID_DTYPES: frozenset[str] = frozenset({"c64", "f64"})
VALID_STATISTICS: frozenset[str] = frozenset({"median", "best"})
VALID_EXPECT_OUTCOMES: frozenset[str] = frozenset({"run", "refuse"})

_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_FAMILY_RE = re.compile(r"^[^\s/]+/[^\s/]+$")
_CALL_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_EQUATION_RE = re.compile(r"^([A-Za-z]+),([A-Za-z]+)->([A-Za-z]*)$")

_TOP_KEYS: frozenset[str] = frozenset({
    "schema",
    "name",
    "description",
    "defaults",
    "points",
})

_DEFAULT_KEYS: frozenset[str] = frozenset({
    "reps",
    "prime_ms",
    "passes",
    "engines",
    "threads",
    "dtypes",
    "statistic",
    "max_gib",
    "base_seed",
    "rotate_rows",
    "rotate_per_pass",
    "regime",
    "footprint_mismatch_tol",
    "min_levels",
    "allow_route_change_for_layout_packing",
})

_POINT_KEYS: frozenset[str] = frozenset({
    "id",
    "knob",
    "family",
    "tiers",
    "control",
    "base",
    "equation",
    "threads",
    "call",
    "max_gib",
    "expect",
    "pair_with",
    "question",
    "engines",
    "dtypes",
    "reps",
    "prime_ms",
    "passes",
    "statistic",
    "base_seed",
    "rotate_rows",
    "rotate_per_pass",
    "regime",
    "footprint_mismatch_tol",
    "min_levels",
    "allow_route_change_for_layout_packing",
    "notes",
})

_EXPECT_KEYS: frozenset[str] = frozenset({
    "outcome",
    "exit_codes",
    "reason_contains",
    "intrinsic_dtype",
    "is_reference",
})


class PlanValidationError(ValueError):
    """Raised when an L2 diagnostic plan YAML fails validation."""

    def __init__(self, errors: Sequence[str]) -> None:
        self.errors = tuple(errors)
        msg = "invalid L2 plan:\n" + "\n".join(f"  - {e}" for e in self.errors)
        super().__init__(msg)


@dataclass(frozen=True)
class ExpectSpec:
    """Expected execution outcome for one diagnostic point."""

    outcome: str  # "run" or "refuse"
    exit_codes: tuple[int, ...] = ()
    reason_contains: tuple[str, ...] = ()
    intrinsic_dtype: str | None = None
    is_reference: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "outcome": self.outcome,
            "exit_codes": list(self.exit_codes),
            "reason_contains": list(self.reason_contains),
            "intrinsic_dtype": self.intrinsic_dtype,
            "is_reference": self.is_reference,
        }


@dataclass(frozen=True)
class PlanDefaults:
    """Default protocol parameters inherited by points unless overridden."""

    reps: int = 5
    prime_ms: int = 1500
    passes: int = 2
    engines: tuple[str, ...] = ("plan", "tblis")
    threads: int | None = 1
    dtypes: tuple[str, ...] = ("c64", "f64")
    statistic: str = "median"
    max_gib: float | None = 48.0
    base_seed: int | None = None
    rotate_rows: int = 0
    rotate_per_pass: bool = False
    regime: str | None = None
    footprint_mismatch_tol: float = 0.01
    min_levels: int | None = None
    allow_route_change_for_layout_packing: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "reps": self.reps,
            "prime_ms": self.prime_ms,
            "passes": self.passes,
            "engines": list(self.engines),
            "threads": self.threads,
            "dtypes": list(self.dtypes),
            "statistic": self.statistic,
            "max_gib": self.max_gib,
            "base_seed": self.base_seed,
            "rotate_rows": self.rotate_rows,
            "rotate_per_pass": self.rotate_per_pass,
            "regime": self.regime,
            "footprint_mismatch_tol": self.footprint_mismatch_tol,
            "min_levels": self.min_levels,
            "allow_route_change_for_layout_packing": self.allow_route_change_for_layout_packing,
        }


@dataclass(frozen=True)
class DiagnosticPoint:
    """One validated L2 diagnostic point."""

    id: str
    knob: str
    family: str
    tiers: tuple[int, ...]
    threads: int
    max_gib: float
    expect: ExpectSpec
    question: str
    control: str | None = None
    base: str | None = None
    equation: str | None = None
    call: dict[str, int] = field(default_factory=dict)
    pair_with: str | None = None
    engines: tuple[str, ...] = ("plan", "tblis")
    dtypes: tuple[str, ...] = ("c64", "f64")
    reps: int = 5
    prime_ms: int = 1500
    passes: int = 2
    statistic: str = "median"
    base_seed: int | None = None
    rotate_rows: int = 0
    rotate_per_pass: bool = False
    regime: str | None = None
    footprint_mismatch_tol: float = 0.01
    min_levels: int | None = None
    allow_route_change_for_layout_packing: bool = False
    notes: str | None = None

    @property
    def is_control_diagnostic(self) -> bool:
        return self.control is not None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "knob": self.knob,
            "family": self.family,
            "tiers": list(self.tiers),
            "control": self.control,
            "base": self.base,
            "equation": self.equation,
            "threads": self.threads,
            "call": dict(self.call),
            "max_gib": self.max_gib,
            "cap_basis": CAP_BASIS,
            "expect": self.expect.to_dict(),
            "pair_with": self.pair_with,
            "question": self.question,
            "engines": list(self.engines),
            "dtypes": list(self.dtypes),
            "reps": self.reps,
            "prime_ms": self.prime_ms,
            "passes": self.passes,
            "statistic": self.statistic,
            "base_seed": self.base_seed,
            "rotate_rows": self.rotate_rows,
            "rotate_per_pass": self.rotate_per_pass,
            "regime": self.regime,
            "footprint_mismatch_tol": self.footprint_mismatch_tol,
            "min_levels": self.min_levels,
            "allow_route_change_for_layout_packing": self.allow_route_change_for_layout_packing,
            "notes": self.notes,
        }


@dataclass(frozen=True)
class DiagnosticPlan:
    """Validated L2 diagnostic plan."""

    schema: str
    name: str
    description: str
    defaults: PlanDefaults
    points: tuple[DiagnosticPoint, ...]
    source_path: str | None = None
    source_sha256: str | None = None
    seed_manifest_path: str | None = None
    seed_manifest_sha256: str | None = None

    def point_by_id(self, point_id: str) -> DiagnosticPoint:
        for pt in self.points:
            if pt.id == point_id:
                return pt
        raise KeyError(f"unknown point id: {point_id}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": self.schema,
            "name": self.name,
            "description": self.description,
            "cap_basis": CAP_BASIS,
            "defaults": self.defaults.to_dict(),
            "points": [pt.to_dict() for pt in self.points],
            "source_path": self.source_path,
            "source_sha256": self.source_sha256,
            "seed_manifest_path": self.seed_manifest_path,
            "seed_manifest_sha256": self.seed_manifest_sha256,
        }


@dataclass(frozen=True)
class PlannedCommand:
    """One concrete subprocess invocation generated for a point/phase/pass."""

    point_id: str
    knob: str
    family: str
    tiers: tuple[int, ...]
    threads: int
    phase: str  # "precheck" or "timing"
    pass_index: int
    zqcbench_argv: tuple[str, ...]
    argv: tuple[str, ...]
    output_dir: str
    csv_path: str | None
    census_csv_path: str
    stdout_path: str
    stderr_path: str
    guard_log_path: str | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "point_id": self.point_id,
            "knob": self.knob,
            "family": self.family,
            "tiers": list(self.tiers),
            "threads": self.threads,
            "phase": self.phase,
            "pass_index": self.pass_index,
            "zqcbench_argv": list(self.zqcbench_argv),
            "argv": list(self.argv),
            "shell_preview": " ".join(shlex.quote(tok) for tok in self.argv),
            "output_dir": self.output_dir,
            "csv_path": self.csv_path,
            "census_csv_path": self.census_csv_path,
            "stdout_path": self.stdout_path,
            "stderr_path": self.stderr_path,
            "guard_log_path": self.guard_log_path,
        }


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _check_unknown_keys(
    mapping: Mapping[str, Any],
    allowed: frozenset[str],
    prefix: str,
    errors: list[str],
) -> None:
    for key in mapping:
        if key not in allowed:
            errors.append(f"{prefix}.{key}: unknown key")


def _validate_positive_int(
    value: Any,
    path: str,
    errors: list[str],
    *,
    min_value: int = 1,
) -> int | None:
    if not _is_int(value) or value < min_value:
        errors.append(f"{path}: must be an integer >= {min_value}, got {value!r}")
        return None
    return int(value)


def _validate_positive_number(
    value: Any,
    path: str,
    errors: list[str],
    *,
    allow_zero: bool = False,
) -> float | None:
    if not _is_number(value):
        errors.append(f"{path}: must be a number, got {value!r}")
        return None
    num = float(value)
    if (allow_zero and num < 0.0) or (not allow_zero and num <= 0.0):
        bound = ">= 0" if allow_zero else "> 0"
        errors.append(f"{path}: must be {bound}, got {value!r}")
        return None
    return num


def _validate_str_list(
    value: Any,
    path: str,
    errors: list[str],
    *,
    allowed_values: frozenset[str] | None = None,
) -> tuple[str, ...] | None:
    if not isinstance(value, list) or not value:
        errors.append(f"{path}: must be a non-empty list of strings, got {value!r}")
        return None
    out: list[str] = []
    seen: set[str] = set()
    for idx, item in enumerate(value):
        if not isinstance(item, str) or not item.strip():
            errors.append(f"{path}[{idx}]: must be a non-empty string, got {item!r}")
            continue
        item_s = item.strip()
        if allowed_values is not None and item_s not in allowed_values:
            errors.append(
                f"{path}[{idx}]: unsupported value {item_s!r} "
                f"(allowed: {', '.join(sorted(allowed_values))})"
            )
            continue
        if item_s in seen:
            errors.append(f"{path}[{idx}]: duplicate value {item_s!r}")
            continue
        seen.add(item_s)
        out.append(item_s)
    return tuple(out) if out else None


def _validate_tiers(value: Any, path: str, errors: list[str]) -> tuple[int, ...] | None:
    if not isinstance(value, list) or not value:
        errors.append(f"{path}: must be a non-empty list of integers in {{1, 2}}, got {value!r}")
        return None
    out: list[int] = []
    seen: set[int] = set()
    for idx, item in enumerate(value):
        if not _is_int(item) or item not in (1, 2):
            errors.append(f"{path}[{idx}]: tier must be 1 or 2, got {item!r}")
            continue
        if item in seen:
            errors.append(f"{path}[{idx}]: duplicate tier {item}")
            continue
        seen.add(item)
        out.append(int(item))
    return tuple(out) if out else None


def _validate_call(value: Any, path: str, errors: list[str]) -> dict[str, int]:
    if value is None:
        return {}
    if not isinstance(value, Mapping):
        errors.append(f"{path}: must be a mapping of {{name: non-negative int}}, got {value!r}")
        return {}
    out: dict[str, int] = {}
    for k, v in value.items():
        if not isinstance(k, str) or not _CALL_KEY_RE.match(k):
            errors.append(f"{path}.{k!r}: call key must match {_CALL_KEY_RE.pattern}")
            continue
        if not _is_int(v) or v < 0:
            errors.append(f"{path}.{k}: call k-point index must be an integer >= 0, got {v!r}")
            continue
        out[k] = int(v)
    return out


def _validate_expect(
    value: Any,
    path: str,
    has_control: bool,
    errors: list[str],
) -> ExpectSpec | None:
    if isinstance(value, str):
        if value not in VALID_EXPECT_OUTCOMES:
            errors.append(
                f"{path}: must be 'run', 'refuse', or a mapping, got {value!r}"
            )
            return None
        default_codes = (1, 2, 3) if value == "refuse" else (0,)
        return ExpectSpec(
            outcome=value,
            exit_codes=default_codes,
            reason_contains=(),
            intrinsic_dtype=None,
            is_reference=(not has_control and value == "run"),
        )
    if not isinstance(value, Mapping):
        errors.append(f"{path}: must be 'run', 'refuse', or a mapping, got {value!r}")
        return None

    _check_unknown_keys(value, _EXPECT_KEYS, path, errors)
    outcome = value.get("outcome")
    if outcome not in VALID_EXPECT_OUTCOMES:
        errors.append(
            f"{path}.outcome: must be one of {sorted(VALID_EXPECT_OUTCOMES)}, got {outcome!r}"
        )
        return None

    exit_codes_raw = value.get("exit_codes")
    if exit_codes_raw is None:
        exit_codes = (1, 2, 3) if outcome == "refuse" else (0,)
    elif isinstance(exit_codes_raw, list) and exit_codes_raw and all(
        _is_int(c) and c >= 0 for c in exit_codes_raw
    ):
        exit_codes = tuple(int(c) for c in exit_codes_raw)
        if outcome == "refuse" and 0 in exit_codes:
            errors.append(f"{path}.exit_codes: refusal point cannot expect exit code 0")
    else:
        errors.append(
            f"{path}.exit_codes: must be a non-empty list of non-negative integers, "
            f"got {exit_codes_raw!r}"
        )
        exit_codes = ()

    reasons_raw = value.get("reason_contains", [])
    reasons: list[str] = []
    if isinstance(reasons_raw, str):
        if reasons_raw.strip():
            reasons.append(reasons_raw.strip())
        else:
            errors.append(f"{path}.reason_contains: string must be non-empty")
    elif isinstance(reasons_raw, list):
        for idx, item in enumerate(reasons_raw):
            if not isinstance(item, str) or not item.strip():
                errors.append(f"{path}.reason_contains[{idx}]: must be a non-empty string")
            else:
                reasons.append(item.strip())
    else:
        errors.append(
            f"{path}.reason_contains: must be a string or list of strings, got {reasons_raw!r}"
        )

    intrinsic_dtype = value.get("intrinsic_dtype")
    if intrinsic_dtype is not None and intrinsic_dtype not in VALID_DTYPES:
        errors.append(
            f"{path}.intrinsic_dtype: must be one of {sorted(VALID_DTYPES)}, got {intrinsic_dtype!r}"
        )

    is_reference_raw = value.get("is_reference")
    if is_reference_raw is None:
        is_reference = not has_control and outcome == "run"
    elif isinstance(is_reference_raw, bool):
        is_reference = is_reference_raw
    else:
        errors.append(f"{path}.is_reference: must be boolean, got {is_reference_raw!r}")
        is_reference = False

    return ExpectSpec(
        outcome=outcome,
        exit_codes=exit_codes,
        reason_contains=tuple(reasons),
        intrinsic_dtype=intrinsic_dtype,
        is_reference=is_reference,
    )


def _validate_defaults(raw: Any, errors: list[str]) -> PlanDefaults:
    if raw is None:
        return PlanDefaults()
    if not isinstance(raw, Mapping):
        errors.append(f"defaults: must be a mapping, got {type(raw).__name__}")
        return PlanDefaults()

    _check_unknown_keys(raw, _DEFAULT_KEYS, "defaults", errors)

    reps = _validate_positive_int(raw.get("reps", 5), "defaults.reps", errors) or 5
    prime_ms = _validate_positive_int(
        raw.get("prime_ms", 1500), "defaults.prime_ms", errors, min_value=0
    )
    if prime_ms is None:
        prime_ms = 1500
    passes = _validate_positive_int(raw.get("passes", 2), "defaults.passes", errors) or 2

    engines = (
        _validate_str_list(raw["engines"], "defaults.engines", errors)
        if "engines" in raw
        else ("plan", "tblis")
    ) or ("plan", "tblis")

    threads: int | None = 1
    if "threads" in raw:
        if raw["threads"] is None:
            threads = None
        else:
            threads = _validate_positive_int(raw["threads"], "defaults.threads", errors)

    dtypes = (
        _validate_str_list(
            raw["dtypes"], "defaults.dtypes", errors, allowed_values=VALID_DTYPES
        )
        if "dtypes" in raw
        else ("c64", "f64")
    ) or ("c64", "f64")

    statistic = raw.get("statistic", "median")
    if statistic not in VALID_STATISTICS:
        errors.append(
            f"defaults.statistic: must be one of {sorted(VALID_STATISTICS)}, got {statistic!r}"
        )
        statistic = "median"

    max_gib: float | None = 48.0
    if "max_gib" in raw:
        if raw["max_gib"] is None:
            max_gib = None
        else:
            max_gib = _validate_positive_number(raw["max_gib"], "defaults.max_gib", errors)

    base_seed: int | None = None
    if "base_seed" in raw and raw["base_seed"] is not None:
        base_seed = _validate_positive_int(
            raw["base_seed"], "defaults.base_seed", errors, min_value=0
        )

    rotate_rows = _validate_positive_int(
        raw.get("rotate_rows", 0), "defaults.rotate_rows", errors, min_value=0
    )
    if rotate_rows is None:
        rotate_rows = 0

    rotate_per_pass = raw.get("rotate_per_pass", False)
    if not isinstance(rotate_per_pass, bool):
        errors.append(f"defaults.rotate_per_pass: must be boolean, got {rotate_per_pass!r}")
        rotate_per_pass = False

    regime = raw.get("regime")
    if regime is not None and (not isinstance(regime, str) or not regime.strip()):
        errors.append(f"defaults.regime: must be a non-empty string, got {regime!r}")
        regime = None

    footprint_mismatch_tol = _validate_positive_number(
        raw.get("footprint_mismatch_tol", 0.01),
        "defaults.footprint_mismatch_tol",
        errors,
        allow_zero=True,
    )
    if footprint_mismatch_tol is None:
        footprint_mismatch_tol = 0.01

    min_levels: int | None = None
    if "min_levels" in raw and raw["min_levels"] is not None:
        min_levels = _validate_positive_int(
            raw["min_levels"], "defaults.min_levels", errors, min_value=2
        )

    allow_route_change = raw.get("allow_route_change_for_layout_packing", False)
    if not isinstance(allow_route_change, bool):
        errors.append(
            "defaults.allow_route_change_for_layout_packing: must be boolean, "
            f"got {allow_route_change!r}"
        )
        allow_route_change = False

    return PlanDefaults(
        reps=reps,
        prime_ms=prime_ms,
        passes=passes,
        engines=engines,
        threads=threads,
        dtypes=dtypes,
        statistic=statistic,
        max_gib=max_gib,
        base_seed=base_seed,
        rotate_rows=rotate_rows,
        rotate_per_pass=rotate_per_pass,
        regime=regime,
        footprint_mismatch_tol=footprint_mismatch_tol,
        min_levels=min_levels,
        allow_route_change_for_layout_packing=allow_route_change,
    )


def load_seed_manifest_equations(
    path: pathlib.Path | str,
) -> tuple[dict[str, str], str]:
    """Read `{corpus/case: equation}` from a pinned `zqcbench_seed_manifest.json`.

    Pure stdlib helper used to auto-populate missing plan point `equation` fields
    and cross-check hand-typed equations without adding runtime dependencies.
    """
    manifest_path = pathlib.Path(path)
    if not manifest_path.is_file():
        raise PlanValidationError([f"seed manifest file does not exist: {manifest_path}"])
    raw_bytes = manifest_path.read_bytes()
    digest = hashlib.sha256(raw_bytes).hexdigest()
    try:
        doc = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PlanValidationError(
            [f"failed to parse seed manifest JSON {manifest_path}: {exc}"]
        ) from exc
    if not isinstance(doc, Mapping) or not isinstance(doc.get("rows"), list):
        raise PlanValidationError(
            [f"seed manifest {manifest_path}: expected JSON object with a 'rows' list"]
        )
    equations: dict[str, str] = {}
    errors: list[str] = []
    for idx, row in enumerate(doc["rows"]):
        if not isinstance(row, Mapping):
            errors.append(f"seed manifest rows[{idx}]: expected object")
            continue
        corpus = row.get("corpus")
        case = row.get("case")
        eq = row.get("equation")
        if not (isinstance(corpus, str) and corpus and isinstance(case, str) and case):
            errors.append(f"seed manifest rows[{idx}]: missing non-empty 'corpus'/'case'")
            continue
        if not isinstance(eq, str) or not _EQUATION_RE.match(eq.strip()):
            errors.append(
                f"seed manifest rows[{idx}] ({corpus}/{case}): invalid equation {eq!r}"
            )
            continue
        family = f"{corpus}/{case}"
        if family in equations:
            errors.append(f"seed manifest rows[{idx}]: duplicate family {family!r}")
            continue
        equations[family] = eq.strip()
    if errors:
        raise PlanValidationError(errors)
    return equations, digest


def validate_plan_data(
    data: Any,
    *,
    source_path: str | None = None,
    source_sha256: str | None = None,
    seed_manifest_equations: Mapping[str, str] | None = None,
    seed_manifest_path: str | None = None,
    seed_manifest_sha256: str | None = None,
) -> DiagnosticPlan:
    """Validate an already-parsed plan dictionary against `zqcbench-l2-plan/v1`."""
    errors: list[str] = []
    if not isinstance(data, Mapping):
        raise PlanValidationError([f"root: expected YAML mapping, got {type(data).__name__}"])

    _check_unknown_keys(data, _TOP_KEYS, "root", errors)

    schema = data.get("schema")
    if schema != PLAN_SCHEMA:
        errors.append(
            f"schema: expected {PLAN_SCHEMA!r}, got {schema!r} "
            "(L1 suite declarations such as benchmarks/suites-v2/zqcbench.yaml are not valid L2 plans)"
        )

    name = data.get("name")
    if not isinstance(name, str) or not name.strip():
        errors.append(f"name: must be a non-empty string, got {name!r}")
        name = ""

    description = data.get("description", "")
    if not isinstance(description, str):
        errors.append(f"description: must be a string, got {type(description).__name__}")
        description = ""

    defaults = _validate_defaults(data.get("defaults"), errors)

    raw_points = data.get("points")
    if not isinstance(raw_points, list) or not raw_points:
        errors.append("points: must be a non-empty list of diagnostic points")
        raise PlanValidationError(errors)

    points: list[DiagnosticPoint] = []
    seen_ids: dict[str, int] = {}

    for idx, raw_pt in enumerate(raw_points):
        prefix = f"points[{idx}]"
        if not isinstance(raw_pt, Mapping):
            errors.append(f"{prefix}: must be a mapping, got {type(raw_pt).__name__}")
            continue
        _check_unknown_keys(raw_pt, _POINT_KEYS, prefix, errors)

        pt_id = raw_pt.get("id")
        if not isinstance(pt_id, str) or not _ID_RE.match(pt_id):
            errors.append(f"{prefix}.id: must match {_ID_RE.pattern}, got {pt_id!r}")
            pt_id = f"__invalid_{idx}"
        elif pt_id in seen_ids:
            errors.append(
                f"{prefix}.id: duplicate id {pt_id!r} (first declared at points[{seen_ids[pt_id]}])"
            )
        else:
            seen_ids[pt_id] = idx

        knob = raw_pt.get("knob")
        if not isinstance(knob, str) or knob not in VALID_KNOBS:
            errors.append(
                f"{prefix}.knob: must be one of {sorted(VALID_KNOBS)}, got {knob!r}"
            )
            knob = ""

        family = raw_pt.get("family")
        if not isinstance(family, str) or not _FAMILY_RE.match(family):
            errors.append(
                f"{prefix}.family: must be a full 'corpus/case' row name, got {family!r}"
            )
            family = ""

        if "tiers" not in raw_pt:
            errors.append(f"{prefix}.tiers: required (e.g. [1] or [2])")
            tiers = (1,)
        else:
            tiers = _validate_tiers(raw_pt["tiers"], f"{prefix}.tiers", errors) or (1,)

        control = raw_pt.get("control")
        if control is not None:
            if not isinstance(control, str) or not control.strip() or "=" not in control:
                errors.append(
                    f"{prefix}.control: must be a 'kind=value' string (e.g. 'work=59606'), "
                    f"got {control!r}"
                )
                control = None
            else:
                control = control.strip()

        base = raw_pt.get("base")
        if base is not None:
            if not isinstance(base, str) or "=" not in base:
                errors.append(
                    f"{prefix}.base: must be a 'kind=value' string (e.g. 'scale=0.25'), "
                    f"got {base!r}"
                )
                base = None
            else:
                base = base.strip()
                b_kind, b_val = base.split("=", 1)
                b_kind = b_kind.strip().lower()
                b_val = b_val.strip()
                valid_base = False
                if b_kind in ("scale", "aspect"):
                    try:
                        fv = float(b_val)
                        valid_base = b_val != "" and fv > 0.0 and fv == fv and fv != float("inf")
                    except ValueError:
                        valid_base = False
                elif b_kind in ("work", "footprint"):
                    valid_base = b_val.isdigit() and int(b_val) > 0
                if not valid_base:
                    errors.append(
                        f"{prefix}.base: expected scale=F, work=N, footprint=N or aspect=R "
                        f"with a positive value, got {base!r}"
                    )
                elif control is None or control.split("=", 1)[0].strip().lower() not in ("layout", "dtype"):
                    errors.append(
                        f"{prefix}.base: --base is only accepted with --control layout=... or "
                        f"--control dtype=..., got control={control!r}"
                    )
        equation = raw_pt.get("equation")
        if equation is not None:
            if not isinstance(equation, str) or not _EQUATION_RE.match(equation.strip()):
                errors.append(
                    f"{prefix}.equation: expected binary label equation 'a...b,...->...', "
                    f"got {equation!r}"
                )
                equation = None
            else:
                equation = equation.strip()
                m_eq = _EQUATION_RE.match(equation)
                ea, eb, ec = m_eq.group(1), m_eq.group(2), m_eq.group(3)
                if len(set(ea)) != len(ea) or len(set(eb)) != len(eb) or len(set(ec)) != len(ec):
                    errors.append(f"{prefix}.equation: duplicate label within one operand: {equation!r}")
                    equation = None

        if seed_manifest_equations is not None and family:
            manifest_eq = seed_manifest_equations.get(family)
            if manifest_eq is None:
                errors.append(
                    f"{prefix}.family: {family!r} not found in seed manifest"
                )
            elif equation is None:
                equation = manifest_eq
            elif equation != manifest_eq:
                errors.append(
                    f"{prefix}.equation: {equation!r} does not match seed manifest equation "
                    f"{manifest_eq!r} for family {family!r}"
                )

        if "threads" in raw_pt:
            threads = _validate_positive_int(raw_pt["threads"], f"{prefix}.threads", errors)
        elif defaults.threads is not None:
            threads = defaults.threads
        else:
            errors.append(f"{prefix}.threads: required (no default threads set)")
            threads = None

        call_map = _validate_call(raw_pt.get("call"), f"{prefix}.call", errors)

        if "max_gib" in raw_pt:
            max_gib = _validate_positive_number(raw_pt["max_gib"], f"{prefix}.max_gib", errors)
        elif defaults.max_gib is not None:
            max_gib = defaults.max_gib
        else:
            errors.append(f"{prefix}.max_gib: required (no default max_gib set)")
            max_gib = None

        if "expect" not in raw_pt:
            errors.append(f"{prefix}.expect: required ('run', 'refuse', or mapping)")
            expect = None
        else:
            expect = _validate_expect(
                raw_pt["expect"], f"{prefix}.expect", control is not None, errors
            )

        pair_with = raw_pt.get("pair_with")
        if pair_with is not None:
            if not isinstance(pair_with, str) or not pair_with.strip():
                errors.append(f"{prefix}.pair_with: must be a non-empty point id, got {pair_with!r}")
                pair_with = None
            elif pair_with == pt_id:
                errors.append(f"{prefix}.pair_with: point cannot pair with itself ({pt_id!r})")

        question = raw_pt.get("question")
        if not isinstance(question, str) or not question.strip():
            errors.append(f"{prefix}.question: must be a non-empty string")
            question = ""

        engines = (
            _validate_str_list(raw_pt["engines"], f"{prefix}.engines", errors)
            if "engines" in raw_pt
            else defaults.engines
        ) or defaults.engines

        dtypes = (
            _validate_str_list(
                raw_pt["dtypes"], f"{prefix}.dtypes", errors, allowed_values=VALID_DTYPES
            )
            if "dtypes" in raw_pt
            else defaults.dtypes
        ) or defaults.dtypes

        reps = (
            _validate_positive_int(raw_pt["reps"], f"{prefix}.reps", errors)
            if "reps" in raw_pt
            else defaults.reps
        ) or defaults.reps

        prime_ms = (
            _validate_positive_int(
                raw_pt["prime_ms"], f"{prefix}.prime_ms", errors, min_value=0
            )
            if "prime_ms" in raw_pt
            else defaults.prime_ms
        )
        if prime_ms is None:
            prime_ms = defaults.prime_ms

        passes = (
            _validate_positive_int(raw_pt["passes"], f"{prefix}.passes", errors)
            if "passes" in raw_pt
            else defaults.passes
        ) or defaults.passes

        statistic = raw_pt.get("statistic", defaults.statistic)
        if statistic not in VALID_STATISTICS:
            errors.append(
                f"{prefix}.statistic: must be one of {sorted(VALID_STATISTICS)}, got {statistic!r}"
            )
            statistic = defaults.statistic

        base_seed = defaults.base_seed
        if "base_seed" in raw_pt:
            if raw_pt["base_seed"] is None:
                base_seed = None
            else:
                base_seed = _validate_positive_int(
                    raw_pt["base_seed"], f"{prefix}.base_seed", errors, min_value=0
                )

        rotate_rows = defaults.rotate_rows
        if "rotate_rows" in raw_pt:
            rr = _validate_positive_int(
                raw_pt["rotate_rows"], f"{prefix}.rotate_rows", errors, min_value=0
            )
            if rr is not None:
                rotate_rows = rr

        rotate_per_pass = raw_pt.get("rotate_per_pass", defaults.rotate_per_pass)
        if not isinstance(rotate_per_pass, bool):
            errors.append(
                f"{prefix}.rotate_per_pass: must be boolean, got {rotate_per_pass!r}"
            )
            rotate_per_pass = defaults.rotate_per_pass

        regime = raw_pt.get("regime", defaults.regime)
        if regime is not None and (not isinstance(regime, str) or not regime.strip()):
            errors.append(f"{prefix}.regime: must be a non-empty string, got {regime!r}")
            regime = None

        tol = defaults.footprint_mismatch_tol
        if "footprint_mismatch_tol" in raw_pt:
            val = _validate_positive_number(
                raw_pt["footprint_mismatch_tol"],
                f"{prefix}.footprint_mismatch_tol",
                errors,
                allow_zero=True,
            )
            if val is not None:
                tol = val

        min_levels = defaults.min_levels
        if "min_levels" in raw_pt:
            if raw_pt["min_levels"] is None:
                min_levels = None
            else:
                ml = _validate_positive_int(
                    raw_pt["min_levels"], f"{prefix}.min_levels", errors, min_value=2
                )
                if ml is not None:
                    min_levels = ml

        allow_route_change = raw_pt.get(
            "allow_route_change_for_layout_packing",
            defaults.allow_route_change_for_layout_packing,
        )
        if not isinstance(allow_route_change, bool):
            errors.append(
                f"{prefix}.allow_route_change_for_layout_packing: must be boolean, "
                f"got {allow_route_change!r}"
            )
            allow_route_change = defaults.allow_route_change_for_layout_packing

        notes = raw_pt.get("notes")
        if notes is not None and not isinstance(notes, str):
            errors.append(f"{prefix}.notes: must be a string, got {type(notes).__name__}")
            notes = None

        if threads is not None and max_gib is not None and expect is not None:
            points.append(
                DiagnosticPoint(
                    id=pt_id,
                    knob=knob,
                    family=family,
                    tiers=tiers,
                    control=control,
                    base=base,
                    equation=equation,
                    threads=threads,
                    call=call_map,
                    max_gib=max_gib,
                    expect=expect,
                    pair_with=pair_with,
                    question=question.strip(),
                    engines=engines,
                    dtypes=dtypes,
                    reps=reps,
                    prime_ms=prime_ms,
                    passes=passes,
                    statistic=statistic,
                    base_seed=base_seed,
                    rotate_rows=rotate_rows,
                    rotate_per_pass=rotate_per_pass,
                    regime=regime,
                    footprint_mismatch_tol=tol,
                    min_levels=min_levels,
                    allow_route_change_for_layout_packing=allow_route_change,
                    notes=notes,
                )
            )

    # Cross-point validation: verify `pair_with` references exist.
    valid_ids = set(seen_ids.keys())
    for idx, pt in enumerate(points):
        if pt.pair_with is not None and pt.pair_with not in valid_ids:
            errors.append(
                f"points[{idx}].pair_with: references unknown point id {pt.pair_with!r}"
            )

    if errors:
        raise PlanValidationError(errors)

    return DiagnosticPlan(
        schema=schema,
        name=name.strip(),
        description=description,
        defaults=defaults,
        points=tuple(points),
        source_path=source_path,
        source_sha256=source_sha256,
        seed_manifest_path=seed_manifest_path,
        seed_manifest_sha256=seed_manifest_sha256,
    )


def load_plan(
    path: pathlib.Path | str,
    *,
    seed_manifest: pathlib.Path | str | None = None,
) -> DiagnosticPlan:
    """Load and strictly validate a `zqcbench-l2-plan/v1` YAML file.

    When `seed_manifest` (`zqcbench_seed_manifest.json`) is supplied, missing
    point `equation` fields are filled from the manifest by `corpus/case`, and
    any hand-written `equation` that disagrees with the manifest raises
    `PlanValidationError`.
    """
    plan_path = pathlib.Path(path)
    if not plan_path.exists():
        raise PlanValidationError([f"plan file does not exist: {plan_path}"])
    raw_bytes = plan_path.read_bytes()
    digest = hashlib.sha256(raw_bytes).hexdigest()
    try:
        data = yaml.safe_load(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, yaml.YAMLError) as exc:
        raise PlanValidationError([f"failed to parse YAML {plan_path}: {exc}"]) from exc
    manifest_eqs: dict[str, str] | None = None
    manifest_sha: str | None = None
    manifest_path_str: str | None = None
    if seed_manifest is not None:
        manifest_eqs, manifest_sha = load_seed_manifest_equations(seed_manifest)
        manifest_path_str = str(seed_manifest)
    return validate_plan_data(
        data,
        source_path=str(plan_path),
        source_sha256=digest,
        seed_manifest_equations=manifest_eqs,
        seed_manifest_path=manifest_path_str,
        seed_manifest_sha256=manifest_sha,
    )


def _format_number(val: float) -> str:
    if val.is_integer():
        return str(int(val))
    return f"{val:g}"


def _apply_wrapper(
    wrapper: Sequence[str] | str | None,
    zqcbench_argv: Sequence[str],
    context: Mapping[str, str],
) -> tuple[tuple[str, ...], str | None]:
    """Expand an optional external wrapper prefix around `zqcbench_argv`.

    Supports placeholders `{threads}`, `{point_id}`, `{pass_index}`, `{phase}`,
    `{guard_log}`, `{cpu_set}`. If `{guard_log}` appears in the wrapper, the
    resolved guard log path is returned for manifest tracking.
    """
    if not wrapper:
        return tuple(zqcbench_argv), None
    tokens = shlex.split(wrapper) if isinstance(wrapper, str) else list(wrapper)
    uses_guard = any("{guard_log}" in tok for tok in tokens)
    expanded: list[str] = []
    for tok in tokens:
        try:
            expanded.append(tok.format(**context))
        except KeyError as exc:
            raise ValueError(
                f"unknown placeholder {exc} in wrapper token {tok!r}; "
                f"supported: {', '.join(sorted(context))}"
            ) from exc
    return tuple(expanded) + tuple(zqcbench_argv), (
        context["guard_log"] if uses_guard else None
    )


def build_point_commands(
    point: DiagnosticPoint,
    *,
    binary: str | pathlib.Path,
    out_dir: str | pathlib.Path,
    phase: str,
    wrapper: Sequence[str] | str | None = None,
    cpu_sets: Mapping[int, str] | None = None,
) -> list[PlannedCommand]:
    """Build explicit `zqcbench` argv lists for one point and phase.

    - Uses `--engines` (never `--rows`).
    - One process per point and single thread budget (`--threads <P>`).
    - Expands `point.passes` into distinct `pass0..pass{K-1}` invocations for
      `timing`; never passes `--aa` to the `zqcbench` binary.
    """
    if phase not in ("precheck", "timing"):
        raise ValueError(f"phase must be 'precheck' or 'timing', got {phase!r}")

    subcmd = "verify" if phase == "precheck" else "run"
    num_passes = 1 if phase == "precheck" else point.passes
    out_root = pathlib.Path(out_dir)
    cpu_set_str = ""
    if cpu_sets and point.threads in cpu_sets:
        cpu_set_str = str(cpu_sets[point.threads])

    commands: list[PlannedCommand] = []
    for pass_idx in range(num_passes):
        pass_dir = (
            out_root
            / "runs"
            / point.id
            / f"t{point.threads}"
            / (f"verify" if phase == "precheck" else f"pass{pass_idx}")
        )
        census_path = pass_dir / (
            "census.csv" if phase == "precheck" else f"census-pass{pass_idx}.csv"
        )
        csv_path = (
            None
            if phase == "precheck"
            else pass_dir / f"timing-pass{pass_idx}.csv"
        )
        stdout_path = pass_dir / (
            "stdout.txt" if phase == "precheck" else f"stdout-pass{pass_idx}.txt"
        )
        stderr_path = pass_dir / (
            "stderr.txt" if phase == "precheck" else f"stderr-pass{pass_idx}.txt"
        )
        guard_path = pass_dir / (
            "guard.log" if phase == "precheck" else f"guard-pass{pass_idx}.log"
        )

        argv: list[str] = [
            str(binary),
            subcmd,
            "--engines",
            ",".join(point.engines),
            "--threads",
            str(point.threads),
            "--tiers",
            ",".join(str(t) for t in point.tiers),
            "--max-gib",
            _format_number(point.max_gib),
            "--family",
            point.family,
            "--dtype",
            ",".join(point.dtypes),
            "--n",
            "1",
            "--batch",
            "1",
        ]
        if point.control is not None:
            argv.extend(["--control", point.control])
        if point.base is not None:
            argv.extend(["--base", point.base])
        if point.call:
            call_spec = ",".join(f"{k}={v}" for k, v in point.call.items())
            argv.extend(["--call", call_spec])
        if point.base_seed is not None:
            argv.extend(["--base-seed", str(point.base_seed)])
        if point.regime is not None:
            argv.extend(["--regime", point.regime])

        if phase == "timing":
            argv.extend([
                "--reps",
                str(point.reps),
                "--prime-ms",
                str(point.prime_ms),
                "--statistic",
                point.statistic,
            ])
            rotate = point.rotate_rows + (pass_idx if point.rotate_per_pass else 0)
            if rotate > 0:
                argv.extend(["--rotate-rows", str(rotate)])
            argv.extend(["--csv", str(csv_path)])
            argv.extend(["--census-csv", str(census_path)])
        else:
            argv.extend(["--census-csv", str(census_path)])

        context = {
            "threads": str(point.threads),
            "point_id": point.id,
            "pass_index": str(pass_idx),
            "phase": phase,
            "guard_log": str(guard_path),
            "cpu_set": cpu_set_str,
        }
        full_argv, resolved_guard = _apply_wrapper(wrapper, argv, context)

        commands.append(
            PlannedCommand(
                point_id=point.id,
                knob=point.knob,
                family=point.family,
                tiers=point.tiers,
                threads=point.threads,
                phase=phase,
                pass_index=pass_idx,
                zqcbench_argv=tuple(argv),
                argv=full_argv,
                output_dir=str(pass_dir),
                csv_path=str(csv_path) if csv_path is not None else None,
                census_csv_path=str(census_path),
                stdout_path=str(stdout_path),
                stderr_path=str(stderr_path),
                guard_log_path=resolved_guard,
            )
        )
    return commands


def build_plan_commands(
    plan: DiagnosticPlan,
    *,
    binary: str | pathlib.Path,
    out_dir: str | pathlib.Path,
    phase: str = "timing",
    wrapper: Sequence[str] | str | None = None,
    cpu_sets: Mapping[int, str] | None = None,
    point_ids: Sequence[str] | None = None,
) -> list[PlannedCommand]:
    """Generate all commands for a plan across `precheck`, `timing`, or `both`."""
    if phase not in ("precheck", "timing", "both"):
        raise ValueError(f"phase must be 'precheck', 'timing', or 'both', got {phase!r}")

    selected_points = list(plan.points)
    if point_ids is not None:
        wanted = set(point_ids)
        unknown = sorted(wanted - {p.id for p in plan.points})
        if unknown:
            raise ValueError(f"unknown point id(s) in filter: {', '.join(unknown)}")
        selected_points = [p for p in plan.points if p.id in wanted]

    phases = ("precheck", "timing") if phase == "both" else (phase,)
    commands: list[PlannedCommand] = []
    for ph in phases:
        for point in selected_points:
            commands.extend(
                build_point_commands(
                    point,
                    binary=binary,
                    out_dir=out_dir,
                    phase=ph,
                    wrapper=wrapper,
                    cpu_sets=cpu_sets,
                )
            )
    return commands
