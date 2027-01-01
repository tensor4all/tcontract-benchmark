#!/usr/bin/env bash
#SBATCH -p perf
#SBATCH -N 1
#SBATCH -n 1
#SBATCH -c 4
#SBATCH --exclusive
#SBATCH --mem=29000M
#SBATCH -t 00:30:00
#SBATCH --nice=13000
#SBATCH --job-name=A-p447.1-build-after
#SBATCH --output=logs/slurm-%j.out
#SBATCH --error=logs/slurm-%j.err

# p447.1: build the AFTER probe binary for tcontract-rs#315 (e2c737e2) on evo2
# with 4 CPUs (-j4), verify the BEFORE binary sha256, write build-meta.env,
# and smoke-verify one cell per side on both binaries.
cd "$SLURM_SUBMIT_DIR"
set -euo pipefail
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
unset RAYON_NUM_THREADS OMP_NUM_THREADS OPENBLAS_NUM_THREADS MKL_NUM_THREADS VECLIB_MAXIMUM_THREADS

source ./scripts/evo2_common.sh
evo2_check_slurm_perf
evo2_check_host_cpu /
evo2_check_power_state / before

BEFORE_REV=c773b3c0640d2c68795740dc1cef9bb4ea9dee32
AFTER_REV=e2c737e203c02df7cf6b8da2599fd4818e406e2c
BEFORE_BIN="$PWD/bin/p441_probe-before"
AFTER_BIN="$PWD/bin/p441_probe-after"
BEFORE_SHA_EXPECTED=a9c1c23f3119273ef3f117ddbaa7f69402877070f1ffb2fede838ef693af33b2

[[ -x "$BEFORE_BIN" ]] || evo2_die "missing before binary $BEFORE_BIN"
got="$(sha256sum "$BEFORE_BIN" | awk '{print $1}')"
[[ "$got" == "$BEFORE_SHA_EXPECTED" ]] || evo2_die "before binary sha256 mismatch: got $got expected $BEFORE_SHA_EXPECTED"

# Build AFTER e2c737e2 on evo2 (4 CPUs, -j4); CARGO_TARGET_DIR stays inside the work folder.
CARGO_BUILD_JOBS=4 bash ./scripts/build_common.sh evo2 after tcontract-after target/after bin/p441_probe-after "$AFTER_REV"

AFTER_SHA="$(sha256sum "$AFTER_BIN" | awk '{print $1}')"
{
  printf 'BEFORE_REV=%q\n' "$BEFORE_REV"
  printf 'AFTER_REV=%q\n' "$AFTER_REV"
  printf 'BEFORE_BIN=%q\n' "$BEFORE_BIN"
  printf 'AFTER_BIN=%q\n' "$AFTER_BIN"
  printf 'BEFORE_SHA256=%q\n' "$BEFORE_SHA_EXPECTED"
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
  for cell in gemm_n2 gemv_axpy gemv_dot gemv_batched outer_1m outer_nt; do
    taskset -c 0 "$bin" --dtype f64 --threads 1 --rev "$rev" --side "$side" \
      --host "$(hostname)" --nproc "$NPROC_VAL" --job-id "$SLURM_JOB_ID" \
      --cell "$cell" --expected-cpus 0 --observer-cpus 8-15 --verify-only
  done
done
evo2_check_power_state / after
echo "p447.1 build/verify job DONE job=$SLURM_JOB_ID"
