#!/usr/bin/env python3
"""Harvest p460.6 result CSVs: per-cell BEFORE/AFTER medians and 3% gate."""
from __future__ import annotations

import argparse
import csv
import pathlib
import statistics
import sys
from collections import defaultdict

BEFORE_REV = "1e2b24d1b504cfd065f23c428d91bab3ddfff75b"
AFTER_REV = "29bfcc1e5eea56146e1ccc68eec35b982fa7096c"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-glob", default="results/*-job*.csv")
    ap.add_argument("--out-prefix", default="harvest")
    ap.add_argument("--threshold", type=float, default=1.03)
    args = ap.parse_args()
    work = pathlib.Path.cwd()
    files = sorted(work.glob(args.results_glob))
    if not files:
        sys.exit(f"no result files match {args.results_glob} in {work}")
    rows: list[dict[str, str]] = []
    for p in files:
        with p.open(newline="") as f:
            rows.extend(csv.DictReader(f))
    if not rows:
        sys.exit("no rows in result files")
    groups: dict[tuple[int, str, str, str], list[dict[str, str]]] = defaultdict(list)
    for r in rows:
        groups[(int(r["threads"]), r["dtype"], r["case"], r["side"])].append(r)
    keys = sorted({(k[0], k[1], k[2]) for k in groups}, key=lambda x: (x[0], x[1], x[2]))
    out_rows = []
    for threads, dtype, case in keys:
        b = groups.get((threads, dtype, case, "before"), [])
        a = groups.get((threads, dtype, case, "after"), [])
        if not b or not a:
            print(f"WARN missing side for {threads}T {dtype} {case}", file=sys.stderr)
            continue
        bmed = statistics.median(float(r["median_ns"]) for r in b)
        amed = statistics.median(float(r["median_ns"]) for r in a)
        ratio = amed / bmed
        gate = "PASS" if ratio <= args.threshold else "FAIL"
        mhz_vals = [int(r["mhz"]) for r in (b + a)]
        jobs = sorted({r["job_id"] for r in (b + a)})
        rounds = sorted({int(r["round"]) for r in (b + a)})
        out_rows.append({
            "threads": threads, "dtype": dtype, "case": case,
            "workload": b[0]["workload"], "m": b[0]["m"], "n": b[0]["n"],
            "k": b[0]["k"], "batch": b[0]["batch"],
            "before_rev": b[0]["rev"], "after_rev": a[0]["rev"],
            "before_median_ns": f"{bmed:.2f}", "after_median_ns": f"{amed:.2f}",
            "ratio_after_over_before": f"{ratio:.4f}", "gate": gate,
            "rounds_per_side": min(len(b), len(a)), "rounds": ",".join(map(str, rounds)),
            "repeated": "yes" if max(rounds) > 3 else "no",
            "before_mhz_min": min(int(r["mhz"]) for r in b),
            "before_mhz_max": max(int(r["mhz"]) for r in b),
            "after_mhz_min": min(int(r["mhz"]) for r in a),
            "after_mhz_max": max(int(r["mhz"]) for r in a),
            "mhz_median": int(statistics.median(mhz_vals)),
            "host": b[0]["host"], "nproc": b[0]["nproc"],
            "job_ids": ",".join(jobs),
            "before_binary_sha256": b[0]["binary_sha256"],
            "after_binary_sha256": a[0]["binary_sha256"],
            "before_route": b[0]["route_algorithm"],
            "after_route": a[0]["route_algorithm"],
        })
    out_rows.sort(key=lambda r: (r["threads"], r["dtype"], r["case"]))
    fields = list(out_rows[0].keys())
    csv_path = work / f"{args.out_prefix}-rows.csv"
    with csv_path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(out_rows)
    md_path = work / f"{args.out_prefix}-table.md"
    with md_path.open("w") as f:
        f.write(f"BEFORE merge base: `{BEFORE_REV}`\nAFTER tcontract-rs#320 head: `{AFTER_REV}`\n\n")
        f.write("| T | dtype | case | m x n x k x batch | before ns | after ns | after/before | gate | rounds | repeated | MHz med (before min-max / after min-max) | host / nproc | jobs |\n")
        f.write("| ---: | --- | --- | --- | ---: | ---: | ---: | --- | ---: | --- | --- | --- | --- |\n")
        for r in out_rows:
            f.write(
                f"| {r['threads']} | {r['dtype']} | `{r['case']}` | "
                f"{r['m']}x{r['n']}x{r['k']}x{r['batch']} | {r['before_median_ns']} | "
                f"{r['after_median_ns']} | {r['ratio_after_over_before']} | {r['gate']} | "
                f"{r['rounds_per_side']} | {r['repeated']} | {r['mhz_median']} "
                f"({r['before_mhz_min']}-{r['before_mhz_max']} / {r['after_mhz_min']}-{r['after_mhz_max']}) | "
                f"{r['host']} / {r['nproc']} | {r['job_ids']} |\n"
            )
    fails = [r for r in out_rows if r["gate"] == "FAIL"]
    print(f"harvested {len(rows)} raw rows from {len(files)} files -> {csv_path.name}, {md_path.name}")
    print(f"cells={len(out_rows)} fails={len(fails)}")
    for r in fails:
        print(f"FAIL {r['threads']}T {r['dtype']} {r['case']} ratio={r['ratio_after_over_before']} rounds={r['rounds_per_side']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
