# Short-side routing sweep (`tcontract-rs#160`, step p264.1)

Standalone benchmark harness and `evo2` Slurm perf job templates for measuring
`tcontract-rs` automatic routing (`plan`) against forced `faer` (`FaerLimit::NONE`)
and forced `packed` (`PlanConfig::packed()`) across:

- Widths: `1T` and `4T`
- Dtypes: `f64`, `f32`, `c64`, `c32`
- Both short-side orientations:
  - `short_m`: `s × k × L` (`tenferro_141x282_short_m` for `s ∈ {1,2,3,4,6,8,12,16,24,32,48,64}`,
    `large_282x564_short_m` for `s ∈ {1,2,4,8,16,32,64}`)
  - `short_n`: `L × k × s` (`tenferro_141x282_short_n` and `large_282x564_short_n`)
- Thick / square controls where the current planner wins:
  `141×141×282`, `282×141×282`, `128×128×128`, `256×256×256`, `512×512×512`

## Verification and measurement protocol

- Every arm (`plan`, `faer`, `packed`) is verified against an independent naive
  `f64`/`Complex64` triple-loop reference before any timing pass (`tol = 1e-10`
  for `f64`/`c64`, `2e-3` for `f32`/`c32`, matching `tcbench verify`).
- Time-based priming (`>= 500 ms`, default `600 ms`) is identical on every arm.
- Each `(dtype, threads)` cell runs as one exclusive `evo2` Slurm `perf` job
  (`cell.sbatch`), chained with `--dependency=afterany:<prev>`, with observer
  CPUs pinned to L3 domain 1 (`8-15`), measured CPUs pinned inside L3 domain 0
  (`0` for `1T`, `0-3` for `4T`) through `tcontract-rs/benchmarks/scripts/pinned.sh`,
  and fail-closed power/host checks before and after measurement.
- Every output row starts with the full 40-hex `tcontract-rs` revision followed
  by `host`, measured `mhz`, `nproc`, `threads`, and `job_id`.
- Results stay under `~/work/p264.1/` on `evo2` (never in a worker slot).
