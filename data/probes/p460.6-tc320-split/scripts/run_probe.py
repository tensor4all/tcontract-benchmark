#!/usr/bin/env python3
"""Run the p460.6 BEFORE/AFTER alternating ABBA gate probe on evo2."""
from __future__ import annotations

import argparse
import csv
import os
import statistics
import subprocess
import sys
from pathlib import Path

REV_BEFORE = "1e2b24d1b504cfd065f23c428d91bab3ddfff75b"
REV_AFTER = "29bfcc1e5eea56146e1ccc68eec35b982fa7096c"

SHORT_CELLS = [
    "gemm_n2",
    "gemm_n32",
    "batch_gemm_many_small",
    "inner_product",
    "batched_inner_product",
    "permuted_nonfusable",
]
WIDE_CELLS = [
    "gemm_n16",
    "gemm_n64",
    "gemm_n128",
    "gemm_n512",
    "gemm_n2048",
    "batch_gemm_few_large",
    "permuted_fusable",
    "network_ijkl_klmn",
]
NEW_CELLS = [
    "gemv_axpy",
    "gemv_dot",
    "gemv_batched",
    "outer_1m",
    "outer_nt",
]
ALL_CELLS = [
    "gemm_n2",
    "gemm_n16",
    "gemm_n32",
    "gemm_n64",
    "gemm_n128",
    "gemm_n512",
    "gemm_n2048",
    "batch_gemm_many_small",
    "batch_gemm_few_large",
    "inner_product",
    "batched_inner_product",
    "permuted_fusable",
    "permuted_nonfusable",
    "network_ijkl_klmn",
] + NEW_CELLS

HEADER = [
    "rev", "side", "round", "host", "mhz", "nproc", "threads", "job_id",
    "dtype", "workload", "case", "m", "n", "k", "batch", "volume", "arm",
    "route_algorithm", "route_reason", "packed_family", "packed_mr_nr",
    "packed_swapped", "tuning_class", "verify_status", "verify_rel_err",
    "samples", "median_ns", "min_ns", "p25_ns", "p75_ns", "max_ns",
    "iqr_pct", "gflops", "samples_ns", "binary_sha256",
]


def parse_cpus_map(spec: str) -> dict[int, str]:
    out: dict[int, str] = {}
    for part in spec.split(";"):
        part = part.strip()
        if not part:
            continue
        k, v = part.split("=", 1)
        out[int(k.strip())] = v.strip()
    if not out:
        raise SystemExit("empty --cpus-map")
    return out


def run_checked(cmd: list[str], cwd: Path, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, env=env, text=True, capture_output=True)


def verify_cell(work: Path, args, binary: str, side: str, rev: str,
                cell: str, dtype: str, threads: int, measured: str) -> float:
    cmd = [
        "taskset", "-c", measured, binary,
        "--dtype", dtype,
        "--threads", str(threads),
        "--rev", rev,
        "--side", side,
        "--host", args.host,
        "--nproc", str(args.nproc),
        "--job-id", args.job_id,
        "--cell", cell,
        "--expected-cpus", measured,
        "--observer-cpus", args.observer_cpus,
        "--verify-only",
    ]
    res = run_checked(cmd, work)
    if res.returncode != 0:
        raise RuntimeError(
            f"verify failed side={side} cell={cell} dtype={dtype} threads={threads}: "
            f"rc={res.returncode}\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}"
        )
    rel = None
    for line in res.stdout.splitlines():
        if line.startswith("VERIFY,"):
            parts = [p.strip() for p in line.split(",")]
            if len(parts) == 6 and parts[1] == cell and parts[2] == dtype and parts[3] == str(threads):
                if parts[4] != "ok":
                    raise RuntimeError(f"verify not ok: {line}")
                rel = float(parts[5])
    if rel is None:
        raise RuntimeError(
            f"verify produced no VERIFY line side={side} cell={cell} dtype={dtype} threads={threads}\n"
            f"stdout:\n{res.stdout}\nstderr:\n{res.stderr}"
        )
    return rel


def check_guard(guard_text: str, measured: str, idle_seconds: str,
                max_busy: str, retries: str) -> None:
    if "running unpinned" in guard_text or "CPU pinning unavailable" in guard_text:
        raise RuntimeError("guard log indicates unpinned fallback")
    policy = f"pinned.sh: cpus={measured} idle_window={idle_seconds}s max_busy={max_busy} retries={retries}"
    if policy not in guard_text:
        raise RuntimeError(f"guard log missing policy line: {policy}")
    accept = f"pinned.sh: cpus {measured} idle before and after (attempt "
    if accept not in guard_text:
        raise RuntimeError(f"guard log missing idle-before-and-after acceptance line for cpus={measured}")
    affinity = f"# affinity: verified expected={measured} "
    if affinity not in guard_text:
        raise RuntimeError(f"guard log missing harness affinity verification line for cpus={measured}")


def run_timing(work: Path, args, binary: str, side: str, rev: str, sha: str,
               cell: str, dtype: str, threads: int, measured: str, round_no: int,
               rel_err: float) -> dict[str, str]:
    tmp_out = work / "logs" / f".tmp-{args.job_id}-out.csv"
    tmp_guard = work / "logs" / f".tmp-{args.job_id}-guard.log"
    cmd = [
        "python3", str(args.run_pinned),
        "--pinned-sh", str(args.pinned_sh),
        "--cpus", measured,
        "--stdout", str(tmp_out),
        "--stderr", str(tmp_guard),
        "--",
        binary,
        "--dtype", dtype,
        "--threads", str(threads),
        "--rev", rev,
        "--side", side,
        "--round", str(round_no),
        "--host", args.host,
        "--nproc", str(args.nproc),
        "--job-id", args.job_id,
        "--binary-sha256", sha,
        "--verify-rel-err", f"{rel_err:.12e}",
        "--cell", cell,
        "--expected-cpus", measured,
        "--observer-cpus", args.observer_cpus,
        "--warmup-ms", str(args.warmup_ms),
        "--warmup", str(args.warmup),
        "--samples", str(args.samples),
        "--header",
    ]
    env = os.environ.copy()
    env.update({
        "PINNED_IDLE_SECONDS": args.idle_seconds,
        "PINNED_MAX_BUSY": args.max_busy,
        "PINNED_RETRIES": args.retries,
        "PINNED_WAIT": args.wait,
    })
    res = run_checked(cmd, work, env=env)
    guard_text = tmp_guard.read_text(errors="replace") if tmp_guard.exists() else ""
    with (work / args.guard_log).open("a") as gf:
        gf.write(f"=== side={side} cell={cell} dtype={dtype} threads={threads} round={round_no} rc={res.returncode} ===\n")
        gf.write(guard_text)
        if not guard_text.endswith("\n"):
            gf.write("\n")
    if res.returncode != 0:
        raise RuntimeError(
            f"timing failed side={side} cell={cell} dtype={dtype} threads={threads} round={round_no}: "
            f"rc={res.returncode}\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}\nguard:\n{guard_text}"
        )
    check_guard(guard_text, measured, args.idle_seconds, args.max_busy, args.retries)
    if not tmp_out.exists():
        raise RuntimeError("timing produced no stdout file")
    lines = [ln for ln in tmp_out.read_text().splitlines() if ln and not ln.startswith("#")]
    if not lines:
        raise RuntimeError("timing produced no CSV output")
    reader = csv.DictReader(lines)
    rows = list(reader)
    if len(rows) != 1:
        raise RuntimeError(f"expected exactly one timing row, got {len(rows)}: {lines}")
    row = rows[0]
    expected = {
        "rev": rev, "side": side, "round": str(round_no), "host": args.host,
        "nproc": str(args.nproc), "threads": str(threads), "job_id": args.job_id,
        "dtype": dtype, "case": cell, "verify_status": "ok", "binary_sha256": sha,
    }
    for k, v in expected.items():
        if row.get(k) != v:
            raise RuntimeError(f"row metadata mismatch {k}: got {row.get(k)!r} expected {v!r}")
    if float(row["median_ns"]) <= 0:
        raise RuntimeError(f"non-positive median_ns: {row['median_ns']}")
    if int(row["mhz"]) <= 0:
        raise RuntimeError(f"non-positive mhz: {row['mhz']}")
    return row


def medians_for(rows: list[dict[str, str]], cell: str, dtype: str, threads: int) -> tuple[float, float, int]:
    before = [float(r["median_ns"]) for r in rows if r["case"] == cell and r["dtype"] == dtype
              and int(r["threads"]) == threads and r["side"] == "before"]
    after = [float(r["median_ns"]) for r in rows if r["case"] == cell and r["dtype"] == dtype
             and int(r["threads"]) == threads and r["side"] == "after"]
    if not before or not after:
        raise RuntimeError(f"missing sides for {cell} {dtype} {threads}T")
    return statistics.median(before), statistics.median(after), min(len(before), len(after))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["short", "wide", "all", "cells"], default="cells")
    ap.add_argument("--cells", default="")
    ap.add_argument("--threads", default="1,4,8")
    ap.add_argument("--dtypes", default="f64,c64")
    ap.add_argument("--cpus-map", required=True)
    ap.add_argument("--observer-cpus", required=True)
    ap.add_argument("--bin-before", required=True)
    ap.add_argument("--bin-after", required=True)
    ap.add_argument("--sha-before", required=True)
    ap.add_argument("--sha-after", required=True)
    ap.add_argument("--rev-before", default=REV_BEFORE)
    ap.add_argument("--rev-after", default=REV_AFTER)
    ap.add_argument("--job-id", required=True)
    ap.add_argument("--host", required=True)
    ap.add_argument("--nproc", type=int, required=True)
    ap.add_argument("--pinned-sh", default="./scripts/pinned.sh")
    ap.add_argument("--run-pinned", default="./scripts/run_pinned_b1.py")
    ap.add_argument("--out", required=True)
    ap.add_argument("--guard-log", default="logs/guards.log")
    ap.add_argument("--idle-seconds", default="3")
    ap.add_argument("--max-busy", default="0.05")
    ap.add_argument("--retries", default="8")
    ap.add_argument("--wait", default="30")
    ap.add_argument("--warmup-ms", type=int, default=1500)
    ap.add_argument("--warmup", type=int, default=3)
    ap.add_argument("--samples", type=int, default=5)
    ap.add_argument("--rounds", type=int, default=3)
    ap.add_argument("--repeat-rounds", type=int, default=4)
    ap.add_argument("--repeat-threshold", type=float, default=1.03)
    ap.add_argument("--allow-nonzero-gate", action="store_true")
    args = ap.parse_args()

    work = Path.cwd()
    cpus_map = parse_cpus_map(args.cpus_map)
    threads_list = [int(x) for x in args.threads.split(",") if x.strip()]
    dtypes = [x.strip() for x in args.dtypes.split(",") if x.strip()]
    if args.mode == "short":
        cells = SHORT_CELLS
    elif args.mode == "wide":
        cells = WIDE_CELLS
    elif args.mode == "all":
        cells = ALL_CELLS
    else:
        cells = [x.strip() for x in args.cells.split(",") if x.strip()]
    if not cells:
        raise SystemExit("no cells selected")

    out_path = work / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    staging = work / "logs" / f".tmp-{args.job_id}-{out_path.name}"
    staging.parent.mkdir(parents=True, exist_ok=True)
    summary_path = work / "logs" / f"summary-{args.job_id}-{out_path.stem}.tsv"
    guard_log = work / args.guard_log
    guard_log.parent.mkdir(parents=True, exist_ok=True)

    all_rows: list[dict[str, str]] = []
    summary_rows: list[list[str]] = []
    gate_failed = False

    # Publish each finished cell to results/ immediately so a timeout never
    # costs rows; the staging file is only a scratch copy of the same rows.
    out_f = out_path.open("w", newline="")
    writer_out = csv.DictWriter(out_f, fieldnames=HEADER)
    writer_out.writeheader()
    out_f.flush()
    os.fsync(out_f.fileno())

    with staging.open("w", newline="") as sf:
        writer = csv.DictWriter(sf, fieldnames=HEADER)
        writer.writeheader()
        sf.flush()
        for threads in threads_list:
            if threads not in cpus_map:
                raise SystemExit(f"missing --cpus-map entry for threads={threads}")
            measured = cpus_map[threads]
            for cell in cells:
                for dtype in dtypes:
                    rel_before = verify_cell(work, args, args.bin_before, "before",
                                             args.rev_before, cell, dtype, threads, measured)
                    rel_after = verify_cell(work, args, args.bin_after, "after",
                                            args.rev_after, cell, dtype, threads, measured)
                    cell_rows: list[dict[str, str]] = []
                    # Initial rounds, alternating order AB, BA, AB...
                    for r in range(1, args.rounds + 1):
                        order = [("before", args.bin_before, args.rev_before, args.sha_before, rel_before),
                                 ("after", args.bin_after, args.rev_after, args.sha_after, rel_after)]
                        if r % 2 == 0:
                            order = list(reversed(order))
                        for side, binary, rev, sha, rel in order:
                            row = run_timing(work, args, binary, side, rev, sha, cell, dtype,
                                             threads, measured, r, rel)
                            writer.writerow(row)
                            sf.flush()
                            cell_rows.append(row)
                            all_rows.append(row)
                    bmed, amed, nr = medians_for(cell_rows, cell, dtype, threads)
                    ratio = amed / bmed
                    repeated = False
                    if ratio > args.repeat_threshold:
                        repeated = True
                        print(f"REPEAT {cell} {dtype} {threads}T ratio={ratio:.4f} > {args.repeat_threshold}", flush=True)
                        for r in range(args.rounds + 1, args.rounds + args.repeat_rounds + 1):
                            order = [("before", args.bin_before, args.rev_before, args.sha_before, rel_before),
                                     ("after", args.bin_after, args.rev_after, args.sha_after, rel_after)]
                            if r % 2 == 0:
                                order = list(reversed(order))
                            for side, binary, rev, sha, rel in order:
                                row = run_timing(work, args, binary, side, rev, sha, cell, dtype,
                                                 threads, measured, r, rel)
                                writer.writerow(row)
                                sf.flush()
                                cell_rows.append(row)
                                all_rows.append(row)
                        bmed, amed, nr = medians_for(cell_rows, cell, dtype, threads)
                        ratio = amed / bmed
                    gate = "PASS" if ratio <= args.repeat_threshold else "FAIL"
                    if gate == "FAIL":
                        gate_failed = True
                    bmed_r, amed_r, nr = medians_for(all_rows, cell, dtype, threads)
                    summary_rows.append([
                        str(threads), cell, dtype, f"{bmed_r:.2f}", f"{amed_r:.2f}",
                        f"{ratio:.4f}", gate, "yes" if repeated else "no", str(nr),
                    ])
                    for r in cell_rows:
                        if len(r) != len(HEADER):
                            raise RuntimeError(f"row column count mismatch: {r}")
                        if r["verify_status"] != "ok":
                            raise RuntimeError(f"unverified row: {r}")
                        if r["side"] not in ("before", "after"):
                            raise RuntimeError(f"bad side: {r}")
                        if len(r["rev"]) != 40:
                            raise RuntimeError(f"bad rev: {r}")
                        writer_out.writerow(r)
                    out_f.flush()
                    os.fsync(out_f.fileno())
                    print(
                        f"CELL threads={threads} cell={cell} dtype={dtype} "
                        f"before={bmed_r:.2f} after={amed_r:.2f} ratio={ratio:.4f} "
                        f"gate={gate} repeated={repeated} rounds_per_side={nr}",
                        flush=True,
                    )

    out_f.close()
    with summary_path.open("w", newline="") as f:
        f.write("threads\tcell\tdtype\tbefore_median_ns\tafter_median_ns\tratio_after_over_before\tgate\trepeated\trounds_per_side\n")
        for row in summary_rows:
            f.write("\t".join(row) + "\n")

    # Validate every row before publishing.
    if not all_rows:
        raise RuntimeError("no rows produced")
    for r in all_rows:
        if len(r) != len(HEADER):
            raise RuntimeError(f"row column count mismatch: {r}")
        if r["verify_status"] != "ok":
            raise RuntimeError(f"unverified row: {r}")
        if r["side"] not in ("before", "after"):
            raise RuntimeError(f"bad side: {r}")
        if len(r["rev"]) != 40:
            raise RuntimeError(f"bad rev: {r}")
    print(f"PUBLISHED {out_path} rows={len(all_rows)} gate_failed={gate_failed}", flush=True)
    if gate_failed and not args.allow_nonzero_gate:
        return 2
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
