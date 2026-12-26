#!/usr/bin/env bash
#SBATCH -p perf
#SBATCH -N 1
#SBATCH -n 1
#SBATCH -c 16
#SBATCH --exclusive
#SBATCH -t 00:15:00
# Build job for p264.1 (tcontract-rs#160) on evo2.
# Stages and compiles the standalone short-side-160 harness against the clean
# tcontract-rs checkout without touching upstream tcontract-rs.
set -euo pipefail

export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
unset RUSTC_WRAPPER

WORK_DIR="${P264_WORK_DIR:-$HOME/work/p264.1}"
SCRIPTS_DIR="${P264_SCRIPTS_DIR:-$WORK_DIR/scripts}"
TCONTRACT_DIR="${P264_TCONTRACT_DIR:-$WORK_DIR/tcontract-rs}"

source "$SCRIPTS_DIR/evo2_common.sh"
evo2_check_slurm_perf
evo2_check_host_cpu /

[[ -d "$TCONTRACT_DIR/crates/tcontract" ]] || evo2_die "missing tcontract-rs checkout at $TCONTRACT_DIR"
dirty="$(git -C "$TCONTRACT_DIR" status --porcelain --untracked-files=no)"
[[ -z "$dirty" ]] || evo2_die "tcontract-rs checkout $TCONTRACT_DIR is dirty"
rev="$(git -C "$TCONTRACT_DIR" rev-parse HEAD)"
[[ ${#rev} -eq 40 ]] || evo2_die "expected 40-hex rev, got $rev"

BUILD_SRC="$WORK_DIR/harness-build"
TARGET_DIR="$WORK_DIR/target/${rev:0:12}"
rm -rf "$BUILD_SRC"
mkdir -p "$BUILD_SRC/src" "$WORK_DIR/results" "$WORK_DIR/logs"
cp "$SCRIPTS_DIR/harness/src/main.rs" "$BUILD_SRC/src/main.rs"

cat > "$BUILD_SRC/Cargo.toml" <<EOF
[package]
name = "short-side-160"
version = "0.1.0"
edition = "2021"
publish = false

[dependencies]
tcontract = { path = "$TCONTRACT_DIR/crates/tcontract" }
tcontract-exec = { path = "$TCONTRACT_DIR/crates/tcontract-exec" }
tcontract-kernel = { path = "$TCONTRACT_DIR/crates/tcontract-kernel", features = ["dtype-f64", "dtype-f32", "dtype-c64", "dtype-c32"] }
strided-view = "0.19"
threadteam = "0.7"
num-complex = "0.4"
rand = "0.8"
rand_chacha = "0.3"
EOF

if [[ -f "$TCONTRACT_DIR/Cargo.lock" ]]; then
    cp "$TCONTRACT_DIR/Cargo.lock" "$BUILD_SRC/Cargo.lock"
fi

echo "p264.1 build: rev=$rev host=$(hostname) nproc=$(nproc) job=$SLURM_JOB_ID"
CARGO_BUILD_JOBS=4 CARGO_TARGET_DIR="$TARGET_DIR" cargo build \
    --manifest-path "$BUILD_SRC/Cargo.toml" \
    --release

BIN="$TARGET_DIR/release/short-side-160"
[[ -x "$BIN" ]] || evo2_die "expected binary not found at $BIN"

# Quick verification smoke check across all 4 dtypes at 1T on a single small case
# (full verification of every shape also runs inside each measurement cell).
for dt in f64 f32 c64 c32; do
    "$BIN" --dtype "$dt" --threads 1 --rev "$rev" --host "$(hostname)" --nproc "$(nproc)" --job-id "$SLURM_JOB_ID" --case sm_4x141x282 --verify-only
done

{
    printf 'P264_REV=%q\n' "$rev"
    printf 'P264_BIN=%q\n' "$BIN"
    printf 'P264_TCONTRACT_DIR=%q\n' "$TCONTRACT_DIR"
    printf 'P264_BUILD_JOB_ID=%q\n' "$SLURM_JOB_ID"
} > "$WORK_DIR/build-meta.env"

echo "p264.1 build DONE: rev=$rev bin=$BIN"
