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

# Verify disjoint L3 domains (set-based, not string inequality), verify Slurm's
# cpuset actually grants both measured and observer CPUs, then pin the observer
# shell and confirm the effective OS affinity mask after taskset.
l3_0=$(< /sys/devices/system/cpu/cpu0/cache/index3/shared_cpu_list)
observer=$(< /sys/devices/system/cpu/cpu8/cache/index3/shared_cpu_list)
evo2_cpu_lists_disjoint "$l3_0" "$observer" \
    || evo2_die "expected disjoint L3 domains, got cpu0=$l3_0 cpu8=$observer"
evo2_cpu_list_subset "$MEASURED_CPUS" "$l3_0" \
    || evo2_die "measured CPUs '$MEASURED_CPUS' not a subset of L3 domain 0 '$l3_0'"
evo2_cpu_lists_disjoint "$MEASURED_CPUS" "$observer" \
    || evo2_die "measured CPUs '$MEASURED_CPUS' overlap observer domain '$observer'"
measured_count="$(evo2_cpu_list_count "$MEASURED_CPUS")"
[[ "$measured_count" == "$THREADS" ]] \
    || evo2_die "measured CPU count $measured_count != requested threads $THREADS"

init_allowed="$(evo2_read_proc_cpus_allowed "$$" /)"
evo2_cpu_list_subset "$MEASURED_CPUS" "$init_allowed" \
    || evo2_die "Slurm cpuset '$init_allowed' does not contain all measured CPUs '$MEASURED_CPUS'"
evo2_cpu_list_subset "$observer" "$init_allowed" \
    || evo2_die "Slurm cpuset '$init_allowed' does not contain all observer CPUs '$observer'"

taskset -pc "$observer" "$$"
observer_eff="$(evo2_verify_effective_affinity "$$" "$observer" / observer)"
evo2_cpu_lists_disjoint "$observer_eff" "$MEASURED_CPUS" \
    || evo2_die "effective observer mask '$observer_eff' overlaps measured CPUs '$MEASURED_CPUS'"

# Confirm that taskset -c "$MEASURED_CPUS" yields the exact, unclipped measured mask
# disjoint from the effective observer mask (catches Slurm cpuset intersection before timing).
measured_probe_eff="$(taskset -c "$MEASURED_CPUS" python3 -c 'import pathlib; print(next(l.split(":", 1)[1].strip() for l in pathlib.Path("/proc/self/status").read_text().splitlines() if l.startswith("Cpus_allowed_list:")))')"
evo2_cpu_lists_equal "$measured_probe_eff" "$MEASURED_CPUS" \
    || evo2_die "taskset -c '$MEASURED_CPUS' yielded clipped effective mask '$measured_probe_eff'"
evo2_cpu_lists_disjoint "$measured_probe_eff" "$observer_eff" \
    || evo2_die "effective measured mask '$measured_probe_eff' overlaps observer mask '$observer_eff'"

evo2_check_power_state / before

mkdir -p "$WORK_DIR/results" "$WORK_DIR/logs"
OUT_CSV="$WORK_DIR/results/cell-${DTYPE}-${THREADS}t-job${SLURM_JOB_ID}.csv"
[[ ! -e "$OUT_CSV" ]] || evo2_die "refusing to overwrite existing output CSV $OUT_CSV"
TMP_CSV="$(mktemp "$WORK_DIR/logs/.tmp-cell-${DTYPE}-${THREADS}t-job${SLURM_JOB_ID}.XXXXXX.csv")"
trap 'rm -f "$TMP_CSV"' EXIT

GUARD_LOG="$WORK_DIR/logs/guard-${DTYPE}-${THREADS}t-job${SLURM_JOB_ID}.log"
HOST_NAME="$(hostname)"
read -r cur_khz < /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq
CUR_MHZ=$(( (cur_khz + 500) / 1000 ))

echo "$rev host=$HOST_NAME mhz=$CUR_MHZ nproc=$NPROC_VAL threads=$THREADS dtype=$DTYPE job=$SLURM_JOB_ID measured=$MEASURED_CPUS observer=$observer_eff"

export PINNED_IDLE_SECONDS=3
export PINNED_MAX_BUSY=0.05
export PINNED_RETRIES=8
export PINNED_WAIT=30

PINNED_SH="$P264_TCONTRACT_DIR/benchmarks/scripts/pinned.sh"
evo2_check_idle_guard_prereqs / "$PINNED_SH"

rc=0
python3 "$SCRIPTS_DIR/run_pinned_b1.py" \
    --pinned-sh "$PINNED_SH" \
    --cpus "$MEASURED_CPUS" \
    --stdout "$TMP_CSV" \
    --stderr "$GUARD_LOG" \
    -- \
    "$P264_BIN" \
    --dtype "$DTYPE" \
    --threads "$THREADS" \
    --rev "$rev" \
    --host "$HOST_NAME" \
    --mhz "$CUR_MHZ" \
    --nproc "$NPROC_VAL" \
    --job-id "$SLURM_JOB_ID" \
    --expected-cpus "$MEASURED_CPUS" \
    --observer-cpus "$observer_eff" \
    --warmup-ms "${P264_WARMUP_MS:-600}" \
    --warmup "${P264_WARMUP_CALLS:-3}" \
    --runs "${P264_RUNS:-25}" \
    || rc=$?

if (( rc != 0 )); then
    echo "ERROR: cell ${DTYPE} ${THREADS}T failed with rc=$rc (see $GUARD_LOG)" >&2
    cat "$GUARD_LOG" >&2 || true
    exit "$rc"
fi

evo2_check_guard_log "$GUARD_LOG" "$MEASURED_CPUS" "$PINNED_IDLE_SECONDS" "$PINNED_MAX_BUSY" "$PINNED_RETRIES"
evo2_check_power_state / after

# Validate staged CSV thoroughly before publishing to $WORK_DIR/results/.
EXPECTED_CASES="${P264_EXPECTED_CASES:-43}"
python3 - "$TMP_CSV" "$rev" "$HOST_NAME" "$NPROC_VAL" "$DTYPE" "$THREADS" "$SLURM_JOB_ID" "$EXPECTED_CASES" <<'PY'
import csv
import sys
from pathlib import Path

path, rev, host, nproc, dtype, threads, job_id, expected_cases_s = sys.argv[1:]
expected_cases = int(expected_cases_s)
expected_rows = expected_cases * 3
with Path(path).open(newline="") as f:
    rows = list(csv.DictReader(f))
if len(rows) != expected_rows:
    sys.exit(f"ERROR: expected {expected_rows} rows ({expected_cases} cases x 3 arms) in {path}, got {len(rows)}")
for i, r in enumerate(rows, 1):
    if r["rev"] != rev:
        sys.exit(f"ERROR: row {i} rev={r['rev']} != {rev}")
    if r["host"] != host or r["nproc"] != nproc:
        sys.exit(f"ERROR: row {i} host/nproc mismatch: {r['host']}/{r['nproc']} != {host}/{nproc}")
    if r["dtype"] != dtype or r["threads"] != threads or r["job_id"] != job_id:
        sys.exit(f"ERROR: row {i} metadata mismatch: {r}")
    if r["verify_status"] != "ok":
        sys.exit(f"ERROR: row {i} verify_status={r['verify_status']}")
    if int(r["mhz"]) <= 0:
        sys.exit(f"ERROR: row {i} non-positive mhz={r['mhz']}")
    if float(r["median_ns"]) <= 0:
        sys.exit(f"ERROR: row {i} non-positive median_ns={r['median_ns']}")
print(f"validated {len(rows)} rows in staged {path} (rev={rev} dtype={dtype} threads={threads} job={job_id})")
PY

python3 "$SCRIPTS_DIR/analyze.py" --check-only "$TMP_CSV"

# Atomic publish only after idle guard, post-run power check, and CSV/analyzer validation all pass.
mv "$TMP_CSV" "$OUT_CSV"

echo "p264.1 cell DONE: dtype=$DTYPE threads=$THREADS job=$SLURM_JOB_ID csv=$OUT_CSV"
