#!/usr/bin/env bash
#SBATCH -p perf
#SBATCH -N 1
#SBATCH -n 1
#SBATCH -c 4
#SBATCH --exclusive
#SBATCH --mem=29000M
#SBATCH -t 00:30:00
#SBATCH --nice=11000
#SBATCH --job-name=A-p460.6-tc320-build
#SBATCH --output=logs/slurm-%j.out
#SBATCH --error=logs/slurm-%j.err

# p460.6: build BEFORE (merge base) and AFTER (tcontract-rs#320 head, #301 only)
# probe binaries on evo2 with 4 CPUs (-j4), write build-meta.env, smoke-verify.
cd "$SLURM_SUBMIT_DIR"
set -euo pipefail
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
export GIT_TERMINAL_PROMPT=0
unset RAYON_NUM_THREADS OMP_NUM_THREADS OPENBLAS_NUM_THREADS MKL_NUM_THREADS VECLIB_MAXIMUM_THREADS

source ./scripts/evo2_common.sh
evo2_check_slurm_perf
evo2_check_host_cpu /
evo2_check_power_state / before

BEFORE_REV=1e2b24d1b504cfd065f23c428d91bab3ddfff75b
AFTER_REV=29bfcc1e5eea56146e1ccc68eec35b982fa7096c
BEFORE_BIN="$PWD/bin/before/p4606_probe-before"
AFTER_BIN="$PWD/bin/after/p4606_probe-after"
mkdir -p logs bin/before bin/after build target

prepare_checkout() {
    local side=$1 rev=$2 dir="tcontract-$1"
    if [[ ! -d "$dir/.git" ]]; then
        rm -rf "$dir"
        git init "$dir"
        git -C "$dir" remote add origin https://github.com/tensor4all/tcontract-rs.git
    fi
    if ! git -C "$dir" cat-file -e "$rev^{commit}" 2>/dev/null; then
        git -C "$dir" fetch --depth 1 origin "$rev" || true
    fi
    if ! git -C "$dir" cat-file -e "$rev^{commit}" 2>/dev/null; then
        git -C "$dir" fetch origin
    fi
    if ! git -C "$dir" cat-file -e "$rev^{commit}" 2>/dev/null; then
        git -C "$dir" fetch origin refs/pull/320/head
    fi
    git -C "$dir" cat-file -e "$rev^{commit}"
    git -C "$dir" checkout --detach --force "$rev"
    git -C "$dir" reset --hard "$rev"
    echo "checkout $dir at $(git -C "$dir" rev-parse HEAD)"
}
prepare_checkout before "$BEFORE_REV"
prepare_checkout after "$AFTER_REV"

CARGO_BUILD_JOBS=4 bash ./scripts/build_common.sh evo2 before tcontract-before target/before "$BEFORE_BIN" "$BEFORE_REV"
CARGO_BUILD_JOBS=4 bash ./scripts/build_common.sh evo2 after tcontract-after target/after "$AFTER_BIN" "$AFTER_REV"

[[ -x "$BEFORE_BIN" ]] || { echo "ERROR: before binary missing at $BEFORE_BIN" >&2; exit 2; }
[[ -x "$AFTER_BIN" ]] || { echo "ERROR: after binary missing at $AFTER_BIN" >&2; exit 2; }
BEFORE_SHA="$(sha256sum "$BEFORE_BIN" | awk '{print $1}')"
AFTER_SHA="$(sha256sum "$AFTER_BIN" | awk '{print $1}')"
{
  printf 'BEFORE_REV=%q\n' "$BEFORE_REV"
  printf 'AFTER_REV=%q\n' "$AFTER_REV"
  printf 'BEFORE_BIN=%q\n' "$BEFORE_BIN"
  printf 'AFTER_BIN=%q\n' "$AFTER_BIN"
  printf 'BEFORE_SHA256=%q\n' "$BEFORE_SHA"
  printf 'AFTER_SHA256=%q\n' "$AFTER_SHA"
  printf 'BUILD_HOST=%q\n' "$(hostname)"
  printf 'BUILD_JOB_ID=%q\n' "$SLURM_JOB_ID"
  printf 'BUILD_RUSTC=%q\n' "$(rustc --version)"
  printf 'BUILD_CARGO=%q\n' "$(cargo --version)"
  printf 'VERIFY_JOB_ID=%q\n' "$SLURM_JOB_ID"
  printf 'VERIFY_HOST=%q\n' "$(hostname)"
} > build-meta.env
cat build-meta.env

NPROC_VAL="$(nproc --all)"
for pair in \
  "before:$BEFORE_REV:$BEFORE_BIN" \
  "after:$AFTER_REV:$AFTER_BIN"; do
  side=${pair%%:*}; rest=${pair#*:}; rev=${rest%%:*}; bin=${rest#*:}
  for dtype in f64 c64; do
    for cell in gemm_n16 batch_gemm_many_small; do
      taskset -c 0 "$bin" --dtype "$dtype" --threads 1 --rev "$rev" --side "$side" \
        --host "$(hostname)" --nproc "$NPROC_VAL" --job-id "$SLURM_JOB_ID" \
        --cell "$cell" --expected-cpus 0 --observer-cpus 8-15 --verify-only
    done
  done
done
evo2_check_power_state / after
echo "p460.6 build/verify job DONE job=$SLURM_JOB_ID"
