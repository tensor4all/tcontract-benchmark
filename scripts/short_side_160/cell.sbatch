#!/usr/bin/env bash
#SBATCH -p perf
#SBATCH -N 1
#SBATCH -n 1
#SBATCH -c 16
#SBATCH --exclusive
#SBATCH -t 00:05:00
# Single-cell exclusive perf job for p264.1 (tcontract-rs#160) on evo2.
# Usage: sbatch ... cell.sbatch <dtype: f64|f32|c64|c32> <threads: 1|4>
set -euo pipefail

DTYPE="${1:?dtype required (f64|f32|c64|c32)}"
THREADS="${2:?threads required (1|4)}"

case "$DTYPE" in
    f64|f32|c64|c32) ;;
    *) echo "ERROR: unsupported dtype '$DTYPE'" >&2; exit 2 ;;
esac
case "$THREADS" in
    1) MEASURED_CPUS="0" ;;
    4) MEASURED_CPUS="0-3" ;;
    *) echo "ERROR: unsupported threads '$THREADS' (expected 1 or 4)" >&2; exit 2 ;;
esac

export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
unset RAYON_NUM_THREADS OMP_NUM_THREADS OPENBLAS_NUM_THREADS MKL_NUM_THREADS VECLIB_MAXIMUM_THREADS

WORK_DIR="${P264_WORK_DIR:-$HOME/work/p264.1}"
SCRIPTS_DIR="${P264_SCRIPTS_DIR:-$WORK_DIR/scripts}"
META_FILE="$WORK_DIR/build-meta.env"

source "$SCRIPTS_DIR/evo2_common.sh"
evo2_check_slurm_perf
evo2_check_host_cpu /

[[ -r "$META_FILE" ]] || evo2_die "missing $META_FILE (run build.sbatch first)"
# shellcheck source=/dev/null
source "$META_FILE"
[[ -x "${P264_BIN:-}" ]] || evo2_die "missing built binary '${P264_BIN:-}'"
[[ -d "${P264_TCONTRACT_DIR:-}/crates/tcontract" ]] || evo2_die "missing tcontract-rs dir '${P264_TCONTRACT_DIR:-}'"

dirty="$(git -C "$P264_TCONTRACT_DIR" status --porcelain --untracked-files=no)"
[[ -z "$dirty" ]] || evo2_die "tcontract-rs checkout $P264_TCONTRACT_DIR is dirty"
rev="$(git -C "$P264_TCONTRACT_DIR" rev-parse HEAD)"
[[ "$rev" == "$P264_REV" ]] || evo2_die "checkout rev $rev != built rev $P264_REV"

# Capture total online host CPU count before pinning the observer shell to one L3 domain.
NPROC_VAL="$(nproc --all)"

# Pin the job shell / observer strictly to the OTHER L3 domain (CPUs 8-15 on evo2)
# so observer processes never touch the measured domain (CPUs 0-7).
l3_0=$(< /sys/devices/system/cpu/cpu0/cache/index3/shared_cpu_list)
observer=$(< /sys/devices/system/cpu/cpu8/cache/index3/shared_cpu_list)
[[ "$l3_0" != "$observer" ]] || evo2_die "expected disjoint L3 domains, got cpu0=$l3_0 cpu8=$observer"
taskset -pc "$observer" "$$"

evo2_check_power_state / before

mkdir -p "$WORK_DIR/results" "$WORK_DIR/logs"
OUT_CSV="$WORK_DIR/results/cell-${DTYPE}-${THREADS}t-job${SLURM_JOB_ID}.csv"
GUARD_LOG="$WORK_DIR/logs/guard-${DTYPE}-${THREADS}t-job${SLURM_JOB_ID}.log"
HOST_NAME="$(hostname)"
read -r cur_khz < /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq
CUR_MHZ=$(( (cur_khz + 500) / 1000 ))

echo "$rev host=$HOST_NAME mhz=$CUR_MHZ nproc=$NPROC_VAL threads=$THREADS dtype=$DTYPE job=$SLURM_JOB_ID measured=$MEASURED_CPUS observer=$observer"

export PINNED_IDLE_SECONDS=3
export PINNED_MAX_BUSY=0.05
export PINNED_RETRIES=8
export PINNED_WAIT=30

PINNED_SH="$P264_TCONTRACT_DIR/benchmarks/scripts/pinned.sh"
[[ -r "$PINNED_SH" ]] || evo2_die "missing $PINNED_SH"

rc=0
bash "$PINNED_SH" "$MEASURED_CPUS" -- \
    "$P264_BIN" \
    --dtype "$DTYPE" \
    --threads "$THREADS" \
    --rev "$rev" \
    --host "$HOST_NAME" \
    --mhz "$CUR_MHZ" \
    --nproc "$NPROC_VAL" \
    --job-id "$SLURM_JOB_ID" \
    --warmup-ms "${P264_WARMUP_MS:-600}" \
    --warmup "${P264_WARMUP_CALLS:-3}" \
    --runs "${P264_RUNS:-25}" \
    > "$OUT_CSV" 2> "$GUARD_LOG" || rc=$?

if (( rc != 0 )); then
    echo "ERROR: cell ${DTYPE} ${THREADS}T failed with rc=$rc (see $GUARD_LOG)" >&2
    cat "$GUARD_LOG" >&2 || true
    exit "$rc"
fi

evo2_check_power_state / after

# Sanity check output CSV: header + data rows all starting with 40-hex rev and verify_status=ok.
python3 - "$OUT_CSV" "$rev" "$DTYPE" "$THREADS" "$SLURM_JOB_ID" <<'PY'
import csv
import sys
from pathlib import Path

path, rev, dtype, threads, job_id = sys.argv[1:]
with Path(path).open(newline="") as f:
    rows = list(csv.DictReader(f))
if len(rows) < 3:
    sys.exit(f"ERROR: expected >= 3 rows in {path}, got {len(rows)}")
for i, r in enumerate(rows, 1):
    if r["rev"] != rev:
        sys.exit(f"ERROR: row {i} rev={r['rev']} != {rev}")
    if r["dtype"] != dtype or r["threads"] != threads or r["job_id"] != job_id:
        sys.exit(f"ERROR: row {i} metadata mismatch: {r}")
    if r["verify_status"] != "ok":
        sys.exit(f"ERROR: row {i} verify_status={r['verify_status']}")
    if float(r["median_ns"]) <= 0:
        sys.exit(f"ERROR: row {i} non-positive median_ns={r['median_ns']}")
print(f"validated {len(rows)} rows in {path} (rev={rev} dtype={dtype} threads={threads} job={job_id})")
PY

echo "p264.1 cell DONE: dtype=$DTYPE threads=$THREADS job=$SLURM_JOB_ID csv=$OUT_CSV"
