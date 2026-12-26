#!/usr/bin/env python3
"""Validate and summarize p264.1 (tcontract-rs#160) short-side sweep CSV files into Markdown tables."""
from __future__ import annotations

import argparse
import csv
import math
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

EXPECTED_ARMS = frozenset({"plan", "faer", "packed"})
ALLOWED_DTYPES = frozenset({"f64", "f32", "c64", "c32"})
THIN_MAX_SHORT_SIDE = 16
HEX40_RE = re.compile(r"^[0-9a-fA-F]{40}$")

REQUIRED_COLUMNS = (
    "rev",
    "host",
    "mhz",
    "nproc",
    "threads",
    "job_id",
    "dtype",
    "workload",
    "orientation",
    "case",
    "m",
    "n",
    "k",
    "short_side",
    "volume",
    "arm",
    "route_algorithm",
    "route_reason",
    "packed_family",
    "packed_mr_nr",
    "packed_swapped",
    "tuning_class",
    "verify_status",
    "verify_rel_err",
    "samples",
    "median_ns",
    "min_ns",
    "p25_ns",
    "p75_ns",
    "max_ns",
    "iqr_pct",
    "gflops",
    "samples_ns",
)


def classify_regime(orientation: str, short_side: int) -> str:
    """Classify a shape into 'thin', 'crossover', or 'control'.

    Definition (tcontract-rs#160):
    - thin: orientation in {'short_m', 'short_n'} and short_side <= 16
      (probing the candidate threshold window T in [1, 16]).
    - crossover: orientation in {'short_m', 'short_n'} and short_side > 16
      (adjacent crossover sizes s in {24, 32, 48, 64}).
    - control: orientation == 'control' (thick/square candidate controls).
    """
    if orientation == "control":
        return "control"
    if orientation in ("short_m", "short_n"):
        return "thin" if short_side <= THIN_MAX_SHORT_SIDE else "crossover"
    raise ValueError(f"unexpected orientation {orientation!r}")


def load_rows(paths: list[Path]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for p in sorted(paths):
        with p.open(newline="") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames is None:
                raise ValueError(f"empty CSV file (no header): {p}")
            missing_cols = [c for c in REQUIRED_COLUMNS if c not in reader.fieldnames]
            if missing_cols:
                raise ValueError(f"missing required columns in {p}: {missing_cols}")
            file_rows = list(reader)
            if not file_rows:
                raise ValueError(f"CSV file contains no data rows: {p}")
            for idx, r in enumerate(file_rows, 2):
                if None in r or any(r[c] is None for c in REQUIRED_COLUMNS):
                    raise ValueError(f"malformed CSV row {idx} in {p}")
            rows.extend(file_rows)
    return rows


def _parse_pos_int(value: str, field: str, ctx: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise ValueError(f"invalid integer {field}={value!r} ({ctx})") from exc
    if parsed <= 0:
        raise ValueError(f"non-positive {field}={parsed} ({ctx})")
    return parsed


def _parse_pos_float(value: str, field: str, ctx: str) -> float:
    try:
        parsed = float(value)
    except ValueError as exc:
        raise ValueError(f"invalid float {field}={value!r} ({ctx})") from exc
    if not math.isfinite(parsed) or parsed <= 0.0:
        raise ValueError(f"non-positive or non-finite {field}={value!r} ({ctx})")
    return parsed


def _parse_nonneg_float(value: str, field: str, ctx: str) -> float:
    try:
        parsed = float(value)
    except ValueError as exc:
        raise ValueError(f"invalid float {field}={value!r} ({ctx})") from exc
    if not math.isfinite(parsed) or parsed < 0.0:
        raise ValueError(f"negative or non-finite {field}={value!r} ({ctx})")
    return parsed


def validate_and_group(
    rows: list[dict[str, str]],
) -> tuple[
    dict[tuple[str, str, str, str, str, str], dict[str, Any]],
    dict[tuple[str, str, str, str, str, str, str], dict[str, dict[str, str]]],
]:
    """Validate rows fail-closed and group strictly by full run identity including job_id."""
    if not rows:
        raise ValueError("no rows found")

    grouped: dict[tuple[str, str, str, str, str, str, str], dict[str, dict[str, str]]] = defaultdict(dict)
    group_geom: dict[tuple[str, str, str, str, str, str, str], tuple[str, ...]] = {}
    meta_cells: dict[tuple[str, str, str, str, str, str], dict[str, Any]] = {}

    for i, r in enumerate(rows, 1):
        ctx = f"row {i}"
        rev = r["rev"].strip()
        host = r["host"].strip()
        job_id = r["job_id"].strip()
        dtype = r["dtype"].strip()
        arm = r["arm"].strip()
        case = r["case"].strip()

        if not HEX40_RE.match(rev):
            raise ValueError(f"invalid 40-hex rev={rev!r} ({ctx})")
        if not host:
            raise ValueError(f"empty host ({ctx})")
        if not job_id:
            raise ValueError(f"empty job_id ({ctx})")
        if dtype not in ALLOWED_DTYPES:
            raise ValueError(f"unsupported dtype={dtype!r} ({ctx})")
        if arm not in EXPECTED_ARMS:
            raise ValueError(f"unexpected arm={arm!r} ({ctx})")
        if r["verify_status"] != "ok":
            raise ValueError(f"unverified row verify_status={r['verify_status']!r} ({ctx})")

        mhz = _parse_pos_int(r["mhz"], "mhz", ctx)
        nproc = _parse_pos_int(r["nproc"], "nproc", ctx)
        threads = _parse_pos_int(r["threads"], "threads", ctx)
        m = _parse_pos_int(r["m"], "m", ctx)
        n = _parse_pos_int(r["n"], "n", ctx)
        k = _parse_pos_int(r["k"], "k", ctx)
        short_side = _parse_pos_int(r["short_side"], "short_side", ctx)
        volume = _parse_pos_int(r["volume"], "volume", ctx)
        _parse_pos_float(r["median_ns"], "median_ns", ctx)
        _parse_nonneg_float(r["verify_rel_err"], "verify_rel_err", ctx)
        _parse_nonneg_float(r["iqr_pct"], "iqr_pct", ctx)
        classify_regime(r["orientation"], short_side)

        if short_side != min(m, n):
            raise ValueError(f"short_side={short_side} != min(m={m}, n={n}) ({ctx})")
        if volume != m * n * k:
            raise ValueError(f"volume={volume} != m*n*k={m * n * k} ({ctx})")

        group_key = (rev, host, str(nproc), str(threads), job_id, dtype, case)
        geom = (r["workload"], r["orientation"], str(m), str(n), str(k), str(short_side), str(volume))

        if arm in grouped[group_key]:
            raise ValueError(
                f"duplicate arm {arm!r} for run/case rev={rev} host={host} job_id={job_id} "
                f"dtype={dtype} threads={threads} case={case}"
            )
        prev_geom = group_geom.get(group_key)
        if prev_geom is not None and prev_geom != geom:
            raise ValueError(
                f"conflicting shape metadata across arms for run/case {group_key}: "
                f"{prev_geom} vs {geom}"
            )
        group_geom[group_key] = geom
        grouped[group_key][arm] = r

        cell_key = (rev, host, str(nproc), str(threads), job_id, dtype)
        cell_info = meta_cells.setdefault(
            cell_key,
            {
                "mhz": set(),
                "rows": 0,
                "cases": set(),
            },
        )
        cell_info["mhz"].add(mhz)
        cell_info["rows"] += 1
        cell_info["cases"].add(case)

    for group_key, arms in sorted(grouped.items()):
        missing = sorted(EXPECTED_ARMS - set(arms.keys()))
        if missing:
            rev, host, nproc, threads, job_id, dtype, case = group_key
            raise ValueError(
                f"incomplete arm set for rev={rev} host={host} nproc={nproc} threads={threads} "
                f"job_id={job_id} dtype={dtype} case={case}: missing {missing}, present {sorted(arms.keys())}"
            )

    return meta_cells, grouped


def _fmt_range(values: list[int]) -> str:
    lo, hi = min(values), max(values)
    return str(lo) if lo == hi else f"{lo}-{hi}"


def summarize(rows: list[dict[str, str]]) -> str:
    meta_cells, grouped = validate_and_group(rows)

    lines: list[str] = []
    lines.append("## Cell Summary")
    lines.append("")
    lines.append("| rev | host | MHz | nproc | threads | job_id | dtype | cases | rows |")
    lines.append("| --- | --- | ---: | ---: | ---: | ---: | --- | ---: | ---: |")
    for cell_key, info in sorted(
        meta_cells.items(),
        key=lambda item: (
            item[0][0],
            item[0][1],
            int(item[0][2]),
            item[0][5],
            int(item[0][3]),
            item[0][4],
        ),
    ):
        rev, host, nproc, threads, job_id, dtype = cell_key
        mhz_str = _fmt_range(sorted(info["mhz"]))
        lines.append(
            f"| `{rev}` | `{host}` | {mhz_str} | {nproc} | "
            f"{threads} | `{job_id}` | `{dtype}` | {len(info['cases'])} | {info['rows']} |"
        )

    # Regime summary per distinct cell (rev, host, nproc, threads, job_id, dtype)
    regime_stats: dict[tuple[tuple[str, str, str, str, str, str], str], list[tuple[float, float]]] = defaultdict(list)
    for group_key, arms in grouped.items():
        rev, host, nproc, threads, job_id, dtype, _case = group_key
        cell_key = (rev, host, nproc, threads, job_id, dtype)
        plan_r = arms["plan"]
        faer_r = arms["faer"]
        pack_r = arms["packed"]
        p_ns = float(plan_r["median_ns"])
        f_ns = float(faer_r["median_ns"])
        k_ns = float(pack_r["median_ns"])
        pk_over_f = k_ns / f_ns
        pl_over_f = p_ns / f_ns
        regime = classify_regime(plan_r["orientation"], int(plan_r["short_side"]))
        regime_stats[(cell_key, regime)].append((pk_over_f, pl_over_f))
        regime_stats[(cell_key, "all")].append((pk_over_f, pl_over_f))

    lines.append("")
    lines.append(
        f"## Regime Summary (`thin`: `short_m`/`short_n` with `s <= {THIN_MAX_SHORT_SIDE}`; "
        f"`crossover`: `short_m`/`short_n` with `s > {THIN_MAX_SHORT_SIDE}`; "
        "`control`: thick/square candidate controls)"
    )
    lines.append("")
    lines.append(
        "| rev | host | nproc | T | job_id | dtype | regime | cases | packed>faer | "
        "packed/faer min–max (med) | plan/faer min–max (med) |"
    )
    lines.append("| --- | --- | ---: | ---: | ---: | --- | --- | ---: | ---: | ---: | ---: |")

    regime_order = {"thin": 0, "crossover": 1, "control": 2, "all": 3}
    for (cell_key, regime), pairs in sorted(
        regime_stats.items(),
        key=lambda item: (
            item[0][0][0],
            item[0][0][1],
            int(item[0][0][2]),
            item[0][0][5],
            int(item[0][0][3]),
            item[0][0][4],
            regime_order[item[0][1]],
        ),
    ):
        rev, host, nproc, threads, job_id, dtype = cell_key
        pk_vals = [p[0] for p in pairs]
        pl_vals = [p[1] for p in pairs]
        pk_slower = sum(1 for v in pk_vals if v > 1.0)
        lines.append(
            f"| `{rev}` | `{host}` | {nproc} | {threads} | `{job_id}` | `{dtype}` | `{regime}` | "
            f"{len(pairs)} | {pk_slower}/{len(pairs)} | "
            f"{min(pk_vals):.2f}x–{max(pk_vals):.2f}x ({statistics.median(pk_vals):.2f}x) | "
            f"{min(pl_vals):.2f}x–{max(pl_vals):.2f}x ({statistics.median(pl_vals):.2f}x) |"
        )

    lines.append("")
    lines.append("## Per-Case Comparison (packed / faer, plan route, variance)")
    lines.append("")
    lines.append(
        "| rev | host | MHz | nproc | T | job | dtype | regime | workload | orient | shape (m×k×n) | s | "
        "plan route | packed family | plan µs | faer µs | packed µs | packed/faer | plan/faer | "
        "IQR% (p/f/pk) | max rel err |"
    )
    lines.append(
        "| --- | --- | ---: | ---: | ---: | ---: | --- | --- | --- | --- | --- | ---: | "
        "--- | --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |"
    )

    def sort_key(item: tuple[tuple[str, str, str, str, str, str, str], dict[str, dict[str, str]]]) -> tuple[Any, ...]:
        rev, host, nproc, threads, job_id, dtype, _case = item[0]
        r0 = item[1]["plan"]
        return (
            rev,
            host,
            int(nproc),
            dtype,
            int(threads),
            job_id,
            r0["workload"],
            int(r0["short_side"]),
            int(r0["m"]),
            int(r0["n"]),
            int(r0["k"]),
        )

    for group_key, arms in sorted(grouped.items(), key=sort_key):
        rev, host, nproc, threads, job_id, dtype, _case = group_key
        plan_r = arms["plan"]
        faer_r = arms["faer"]
        pack_r = arms["packed"]
        workload = plan_r["workload"]
        orient = plan_r["orientation"]
        m, n, kk, s = plan_r["m"], plan_r["n"], plan_r["k"], plan_r["short_side"]
        regime = classify_regime(orient, int(s))
        p_ns = float(plan_r["median_ns"])
        f_ns = float(faer_r["median_ns"])
        k_ns = float(pack_r["median_ns"])
        pk_over_f = k_ns / f_ns
        pl_over_f = p_ns / f_ns
        mhz_str = _fmt_range([int(plan_r["mhz"]), int(faer_r["mhz"]), int(pack_r["mhz"])])
        max_err = max(
            float(plan_r["verify_rel_err"]),
            float(faer_r["verify_rel_err"]),
            float(pack_r["verify_rel_err"]),
        )
        iqr_str = (
            f"{float(plan_r['iqr_pct']):.1f}/"
            f"{float(faer_r['iqr_pct']):.1f}/"
            f"{float(pack_r['iqr_pct']):.1f}"
        )
        route = f"{plan_r['route_algorithm']} ({plan_r['route_reason']})"
        pfam = f"{pack_r['packed_family']} {pack_r['packed_mr_nr']} swap={pack_r['packed_swapped']}"
        lines.append(
            f"| `{rev}` | `{host}` | {mhz_str} | {nproc} | {threads} | `{job_id}` | "
            f"`{dtype}` | `{regime}` | `{workload}` | `{orient}` | `{m}×{kk}×{n}` | {s} | `{route}` | `{pfam}` | "
            f"{p_ns / 1000:.2f} | {f_ns / 1000:.2f} | {k_ns / 1000:.2f} | "
            f"{pk_over_f:.2f}x | {pl_over_f:.2f}x | {iqr_str} | {max_err:.1e} |"
        )

    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("csvs", nargs="+", type=Path, help="Input cell CSV files")
    ap.add_argument("--out", type=Path, default=None, help="Optional output markdown path")
    ap.add_argument(
        "--check-only",
        action="store_true",
        help="Validate inputs fail-closed without emitting Markdown output",
    )
    args = ap.parse_args(argv)
    try:
        rows = load_rows(args.csvs)
        if args.check_only:
            validate_and_group(rows)
            return 0
        md = summarize(rows)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    if args.out is not None:
        args.out.write_text(md)
    else:
        print(md, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
