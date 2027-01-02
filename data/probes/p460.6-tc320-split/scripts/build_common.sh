#!/usr/bin/env bash
# Build the p447.1 probe against one tcontract-rs checkout.
# Usage (from the campaign work folder): build_common.sh TAG SIDE CHECKOUT_REL TARGET_REL OUTBIN_REL EXPECT_REV
set -euo pipefail

TAG="${1:?tag required}"
SIDE="${2:?side required}"
CHECKOUT_REL="${3:?checkout relative path required}"
TARGET_REL="${4:?target relative path required}"
OUTBIN_REL="${5:?output binary relative path required}"
EXPECT_REV="${6:?expected 40-hex revision required}"

WORK="$PWD"
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
unset RUSTC_WRAPPER

if [[ "$OUTBIN_REL" = /* ]]; then
    OUTBIN="$OUTBIN_REL"
else
    OUTBIN="$WORK/$OUTBIN_REL"
fi

[[ -d "$WORK/$CHECKOUT_REL/crates/tcontract" ]] || { echo "ERROR: missing checkout $WORK/$CHECKOUT_REL" >&2; exit 2; }
dirty="$(git -C "$WORK/$CHECKOUT_REL" status --porcelain --untracked-files=no)"
[[ -z "$dirty" ]] || { echo "ERROR: checkout $CHECKOUT_REL is dirty: $dirty" >&2; exit 2; }
rev="$(git -C "$WORK/$CHECKOUT_REL" rev-parse HEAD)"
[[ "$rev" == "$EXPECT_REV" ]] || { echo "ERROR: $CHECKOUT_REL HEAD=$rev != $EXPECT_REV" >&2; exit 2; }

BUILD_DIR="$WORK/build/$TAG-$SIDE"
rm -rf "$BUILD_DIR"
mkdir -p "$BUILD_DIR/src" "$WORK/$(dirname "$TARGET_REL")" "$(dirname "$OUTBIN")"
cp "$WORK/harness/src/main.rs" "$BUILD_DIR/src/main.rs"
cat > "$BUILD_DIR/Cargo.toml" <<TOML
[package]
name = "p441_probe"
version = "0.1.0"
edition = "2021"
publish = false

[dependencies]
tcontract = { path = "../../$CHECKOUT_REL/crates/tcontract" }
tcontract-exec = { path = "../../$CHECKOUT_REL/crates/tcontract-exec" }
tcontract-kernel = { path = "../../$CHECKOUT_REL/crates/tcontract-kernel", features = ["dtype-f64", "dtype-f32", "dtype-c64", "dtype-c32"] }
strided-view = "0.19"
threadteam = "0.7"
num-complex = "0.4"
TOML
if [[ -f "$WORK/$CHECKOUT_REL/Cargo.lock" ]]; then
    cp "$WORK/$CHECKOUT_REL/Cargo.lock" "$BUILD_DIR/Cargo.lock"
fi

echo "p447.1 build: tag=$TAG side=$SIDE rev=$rev host=$(hostname) job=${SLURM_JOB_ID:-manual} target=$TARGET_REL"
CARGO_BUILD_JOBS="${CARGO_BUILD_JOBS:-16}" \
CARGO_TARGET_DIR="$WORK/$TARGET_REL" \
RUSTFLAGS="-C target-cpu=native" \
    cargo build --manifest-path "$BUILD_DIR/Cargo.toml" --release

BIN="$WORK/$TARGET_REL/release/p441_probe"
[[ -x "$BIN" ]] || { echo "ERROR: expected binary not found at $BIN" >&2; exit 2; }
cp "$BIN" "$OUTBIN"
chmod +x "$OUTBIN"
sha="$(sha256sum "$OUTBIN" | awk '{print $1}')"
echo "p447.1 build DONE: tag=$TAG side=$SIDE rev=$rev bin=$OUTBIN sha256=$sha"
