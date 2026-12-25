#!/usr/bin/env python3
"""Summarize p264.1 (tcontract-rs#160) short-side sweep CSV files into Markdown tables."""
from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path
from typing import Any


def load_rows(paths: list[Path]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for p in sorted(paths):
        with p.open(newline="") as f:
            rows.extend(csv.DictReader(f))
    return rows


def summarize(rows: list[dict[str, str]]) -> str:
    if not rows:
        return "No rows found.\n"

    # Group by (rev, host, nproc, threads, dtype, workload, orientation, case, m, n, k, short_side, volume)
    grouped: dict[tuple[str, ...], dict[str, dict[str, str]]] = defaultdict(dict)
    meta_jobs: dict[tuple[str, str], dict[str, Any]] = {}
    for r in rows:
        key = (
            r["rev"],
            r["host"],
            r["nproc"],
            r["threads"],
            r["dtype"],
            r["workload"],
            r["orientation"],
            r["case"],
            r["m"],
            r["n"],
            r["k"],
            r["short_side"],
            r["volume"],
        )
        grouped[key][r["arm"]] = r
        cell_key = (r["dtype"], r["threads"])
        cell_info = meta_jobs.setdefault(
            cell_key,
            {
                "rev": r["rev"],
                "host": r["host"],
                "mhz": set(),
                "nproc": r["nproc"],
                "job_id": r["job_id"],
                "rows": 0,
            },
        )
        cell_info["mhz"].add(int(r["mhz"]))
        cell_info["rows"] += 1

    lines: list[str] = []
    lines.append("## Cell Summary")
    lines.append("")
    lines.append("| rev | host | MHz | nproc | threads | job_id | dtype | rows |")
    lines.append("| --- | --- | ---: | ---: | ---: | ---: | --- | ---: |")
    for (dtype, threads), info in sorted(meta_jobs.items(), key=lambda x: (x[0][0], int(x[0][1]))):
        mhz_vals = sorted(info["mhz"])
        mhz_str = str(mhz_vals[0]) if len(mhz_vals) == 1 else f"{mhz_vals[0]}-{mhz_vals[-1]}"
        lines.append(
            f"| `{info['rev']}` | `{info['host']}` | {mhz_str} | {info['nproc']} | "
            f"{threads} | `{info['job_id']}` | `{dtype}` | {info['rows']} |"
        )

    lines.append("")
    lines.append("## Per-Case Comparison (packed / faer, plan route, variance)")
    lines.append("")
    lines.append(
        "| rev | host | MHz | nproc | T | job | dtype | workload | orient | shape (m×k×n) | s | "
        "plan route | packed family | plan µs | faer µs | packed µs | packed/faer | plan/faer | "
        "IQR% (p/f/pk) | max rel err |"
    )
    lines.append(
        "| --- | --- | ---: | ---: | ---: | ---: | --- | --- | --- | --- | ---: | "
        "--- | --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |"
    )

    def sort_key(item: tuple[tuple[str, ...], dict[str, dict[str, str]]]) -> tuple[Any, ...]:
        k = item[0]
        return (k[4], int(k[3]), k[5], int(k[11]), int(k[8]), int(k[9]), int(k[10]))

    for k, arms in sorted(grouped.items(), key=sort_key):
        rev, host, nproc, threads, dtype, workload, orient, _case, m, n, kk, s, _vol = k
        plan_r = arms.get("plan")
        faer_r = arms.get("faer")
        pack_r = arms.get("packed")
        if not (plan_r and faer_r and pack_r):
            continue
        p_ns = float(plan_r["median_ns"])
        f_ns = float(faer_r["median_ns"])
        k_ns = float(pack_r["median_ns"])
        pk_over_f = k_ns / f_ns if f_ns > 0 else 0.0
        pl_over_f = p_ns / f_ns if f_ns > 0 else 0.0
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
            f"| `{rev}` | `{host}` | {plan_r['mhz']} | {nproc} | {threads} | `{plan_r['job_id']}` | "
            f"`{dtype}` | `{workload}` | `{orient}` | `{m}×{kk}×{n}` | {s} | `{route}` | `{pfam}` | "
            f"{p_ns / 1000:.2f} | {f_ns / 1000:.2f} | {k_ns / 1000:.2f} | "
            f"{pk_over_f:.2f}x | {pl_over_f:.2f}x | {iqr_str} | {max_err:.1e} |"
        )

    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("csvs", nargs="+", type=Path, help="Input cell CSV files")
    ap.add_argument("--out", type=Path, default=None, help="Optional output markdown path")
    args = ap.parse_args()
    rows = load_rows(args.csvs)
    md = summarize(rows)
    if args.out is not None:
        args.out.write_text(md)
    else:
        print(md, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
