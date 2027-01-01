#!/usr/bin/env bash
#SBATCH -p perf
#SBATCH -N 1
#SBATCH -n 1
#SBATCH -c 16
#SBATCH --exclusive
#SBATCH --mem=29000M
#SBATCH -t 00:45:00
#SBATCH --nice=14500
#SBATCH --job-name=A-p447.1-cell
#SBATCH --output=logs/slurm-%j.out
#SBATCH --error=logs/slurm-%j.err

cd "$SLURM_SUBMIT_DIR"
set -euo pipefail
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
unset RAYON_NUM_THREADS OMP_NUM_THREADS OPENBLAS_NUM_THREADS MKL_NUM_THREADS VECLIB_MAXIMUM_THREADS

MODE="${1:?mode required: t1|t4|t8}"
case "$MODE" in
    t1)
        THREADS="1"
        CPUS_MAP="1=0"
        # Previously failed cells first: outer_1m f64, outer_1m c64, gemm_n2 f64.
        CELLS="outer_1m,gemm_n2,gemm_n16,gemm_n32,gemm_n64,gemm_n128,gemm_n512,gemm_n2048,batch_gemm_many_small,batch_gemm_few_large,inner_product,batched_inner_product,permuted_fusable,permuted_nonfusable,network_ijkl_klmn,gemv_axpy,gemv_dot,gemv_batched,outer_nt"
        ;;
    t4)
        THREADS="4"
        CPUS_MAP="4=0-3"
        # Previously failed cell first: batch_gemm_many_small c64.
        CELLS="batch_gemm_many_small,gemm_n2,gemm_n16,gemm_n32,gemm_n64,gemm_n128,gemm_n512,gemm_n2048,batch_gemm_few_large,inner_product,batched_inner_product,permuted_fusable,permuted_nonfusable,network_ijkl_klmn,gemv_axpy,gemv_dot,gemv_batched,outer_1m,outer_nt"
        ;;
    t8)
        THREADS="8"
        CPUS_MAP="8=0-7"
        # Previously failed cell first: outer_nt f64.
        CELLS="outer_nt,gemm_n2,gemm_n16,gemm_n32,gemm_n64,gemm_n128,gemm_n512,gemm_n2048,batch_gemm_many_small,batch_gemm_few_large,inner_product,batched_inner_product,permuted_fusable,permuted_nonfusable,network_ijkl_klmn,gemv_axpy,gemv_dot,gemv_batched,outer_1m"
        ;;
    *)
        echo "ERROR: unknown mode '$MODE'" >&2
        exit 2
        ;;
esac
OBSERVER="8-15"

source ./scripts/evo2_common.sh
evo2_check_slurm_perf
evo2_check_host_cpu /

[[ -r ./build-meta.env ]] || evo2_die "missing build-meta.env (run build job first)"
# shellcheck source=/dev/null
source ./build-meta.env
[[ -x "${BEFORE_BIN:-}" ]] || evo2_die "missing before binary"
[[ -x "${AFTER_BIN:-}" ]] || evo2_die "missing after binary"
[[ "$(sha256sum "$BEFORE_BIN" | awk '{print $1}')" == "$BEFORE_SHA256" ]] || evo2_die "before binary sha256 mismatch"
[[ "$(sha256sum "$AFTER_BIN" | awk '{print $1}')" == "$AFTER_SHA256" ]] || evo2_die "after binary sha256 mismatch"

NPROC_VAL="$(nproc --all)"
l3_0="$(< /sys/devices/system/cpu/cpu0/cache/index3/shared_cpu_list)"
l3_1="$(< /sys/devices/system/cpu/cpu8/cache/index3/shared_cpu_list)"
evo2_cpu_lists_disjoint "$l3_0" "$l3_1" || evo2_die "expected disjoint L3 domains, got $l3_0 and $l3_1"
evo2_cpu_list_subset "0-7" "$l3_0" || evo2_die "measured domain 0-7 not subset of L3 domain 0 '$l3_0'"
evo2_cpu_list_subset "$OBSERVER" "$l3_1" || evo2_die "observer domain $OBSERVER not subset of L3 domain 1 '$l3_1'"

init_allowed="$(evo2_read_proc_cpus_allowed "$$" /)"
evo2_cpu_list_subset "0-7" "$init_allowed" || evo2_die "Slurm cpuset '$init_allowed' does not contain 0-7"
evo2_cpu_list_subset "$OBSERVER" "$init_allowed" || evo2_die "Slurm cpuset '$init_allowed' does not contain $OBSERVER"

taskset -pc "$OBSERVER" "$$"
observer_eff="$(evo2_verify_effective_affinity "$$" "$OBSERVER" / observer)"
evo2_cpu_lists_disjoint "$observer_eff" "0-7" || evo2_die "observer mask '$observer_eff' overlaps measured domain 0-7"

evo2_check_power_state / before
mkdir -p logs results
GUARD_LOG="logs/guards-${SLURM_JOB_ID}.log"
OUT_CSV="results/${MODE}-job${SLURM_JOB_ID}.csv"

echo "p447.1 cell: job=$SLURM_JOB_ID mode=$MODE threads=$THREADS host=$(hostname) nproc=$NPROC_VAL observer=$observer_eff before_sha=$BEFORE_SHA256 after_sha=$AFTER_SHA256"
rc=0
python3 ./scripts/run_probe.py \
    --mode cells \
    --cells "$CELLS" \
    --threads "$THREADS" \
    --cpus-map "$CPUS_MAP" \
    --observer-cpus "$OBSERVER" \
    --bin-before "$BEFORE_BIN" \
    --bin-after "$AFTER_BIN" \
    --sha-before "$BEFORE_SHA256" \
    --sha-after "$AFTER_SHA256" \
    --rev-before "$BEFORE_REV" \
    --rev-after "$AFTER_REV" \
    --job-id "$SLURM_JOB_ID" \
    --host "$(hostname)" \
    --nproc "$NPROC_VAL" \
    --out "$OUT_CSV" \
    --guard-log "$GUARD_LOG" \
    --warmup-ms 1500 \
    --warmup 3 \
    --samples 5 \
    --rounds 3 \
    --repeat-rounds 4 \
    --repeat-threshold 1.03 \
    || rc=$?
evo2_check_power_state / after
if (( rc != 0 )); then
    echo "p447.1 cell job FAILED job=$SLURM_JOB_ID mode=$MODE rc=$rc" >&2
    exit "$rc"
fi
echo "p447.1 cell job DONE job=$SLURM_JOB_ID mode=$MODE out=$OUT_CSV"
