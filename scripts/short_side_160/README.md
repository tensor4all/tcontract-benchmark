# Short-side routing sweep (`tcontract-rs#160`, step p264.1)

Standalone benchmark harness and `evo2` Slurm perf job templates for measuring
`tcontract-rs` automatic routing (`plan`) against forced `faer` (`FaerLimit::NONE`)
and forced `packed` (`PlanConfig::packed()`) across:

- Widths: `1T` and `4T`
- Dtypes: `f64`, `f32`, `c64`, `c32`
- Both short-side orientations (43 shapes per cell × 8 cells = 344 comparisons, 1,032 rows):
  - **Thin shapes (`thin`)**: `orientation ∈ {short_m, short_n}` with `short_side ≤ 16`
    (26 shapes/cell; 208 comparisons across 8 cells), probing the `#160` candidate
    threshold window `T ∈ [1, 16]`:
    - `tenferro_141x282_short_m` / `tenferro_141x282_short_n`: `s ∈ {1,2,3,4,6,8,12,16}`
    - `large_282x564_short_m` / `large_282x564_short_n`: `s ∈ {1,2,4,8,16}`
  - **Adjacent crossover shapes (`crossover`)**: `orientation ∈ {short_m, short_n}` with `short_side > 16`
    (12 shapes/cell; 96 comparisons across 8 cells):
    - `tenferro_141x282_short_m` / `tenferro_141x282_short_n`: `s ∈ {24,32,48,64}`
    - `large_282x564_short_m` / `large_282x564_short_n`: `s ∈ {32,64}`
  - **Thick / square candidate controls (`control`)**: `orientation = control`
    (5 shapes/cell; 40 comparisons across 8 cells):
    `141×141×282`, `282×141×282`, `128×128×128`, `256×256×256`, `512×512×512`.
    These are high-volume candidate controls expected to route to `packed`; whether
    `packed` beats `faer` on a given host/dtype is measured, not assumed.

## Scope

This directory provides the measurement harness, fail-closed `evo2` (Zen 5) Slurm
scripts, and Markdown analyzer. It changes **no automatic routing** in `tcontract-rs`.
Multi-CPU-family measurements (required by `tcontract-rs#160` before any routing
change) are tracked separately on `tensor4all/tcontract-rs#160` and `#156`.

## Verification and measurement protocol (fail-closed)

- Every arm (`plan`, `faer`, `packed`) is verified against an independent naive
  `f64`/`Complex64` triple-loop reference before any timing pass (`tol = 1e-10`
  for `f64`/`c64`, `2e-3` for `f32`/`c32`, matching `tcbench verify`).
- Time-based priming (`>= 500 ms`, default `600 ms`) is identical on every arm.
- Each `(dtype, threads)` cell runs as one exclusive `evo2` Slurm `perf` job
  (`cell.sbatch`), chained with `--dependency=afterany:<prev>`:
  - Verifies L3 domains `0` and `1` are **disjoint CPU sets** (not string inequality),
    that Slurm's cpuset grants both measured and observer CPUs, that the observer's
    effective `/proc/$$/status` `Cpus_allowed_list` equals L3 domain 1 after `taskset`,
    and that the measured process's effective CPU mask (checked via `taskset`
    probe, exact `/proc/self/status` equality, every OS thread in `/proc/self/task/*/status`
    confined to `--expected-cpus` with union == `--expected-cpus`, and `threadteam` `pin_skips() == 0`)
    matches `--expected-cpus` (`0` for `1T`, `0-3` for `4T`) and is disjoint from the observer.
  - Invokes `tcontract-rs/benchmarks/scripts/pinned.sh` through `run_pinned_b1.py`
    with `PINNED_BOUNDARY_FD` (boundary protocol `b1`), forbidding any unpinned
    fallback and requiring a completed `start -> stop -> accept` idle-guard cycle
    plus guard-log verification.
  - Stages CSV output to a temp file outside `results/` and publishes atomically
    to `~/work/p264.1/results/` only after the idle guard, post-run power check,
    row metadata/count check, and `analyze.py --check-only` all pass.
- `analyze.py` groups strictly by `(rev, host, nproc, threads, job_id, dtype, case)`,
  keeps hosts, revisions, and jobs distinct in summaries, and fails closed on
  duplicate arms, incomplete arm sets, unverified rows, or mismatched metadata.
- Every output row starts with the full 40-hex `tcontract-rs` revision followed
  by `host`, measured `mhz`, `nproc`, `threads`, and `job_id`.
- Results stay under `~/work/p264.1/` on `evo2` (never in a worker slot).
