# p447.1 tcontract-rs#315 gate: v0.23.0 vs e2c737e2

Whole 0.24.0 gate rows for tcontract-rs PR #315 on EVO-X2: 19 cells x
f64/c64 x 1T/4T/8T (114 cells), BEFORE `v0.23.0` vs AFTER `e2c737e2`.

## Revisions

- **BEFORE v0.23.0**: `c773b3c0640d2c68795740dc1cef9bb4ea9dee32`
  (binary sha256
  `a9c1c23f3119273ef3f117ddbaa7f69402877070f1ffb2fede838ef693af33b2`,
  existing p441.2 binary).
- **AFTER tcontract-rs#315 head**: `e2c737e203c02df7cf6b8da2599fd4818e406e2c`
  (binary built on EVO-X2 by build job 10899, sha256
  `597d6cf08cabe16e6007e3105e2a5d009738dbb03cd7ee7bd39680a35fc5be6c`;
  see `build-meta.env`).

## Cells

The 19 p441.2 cells, both dtypes, per thread count: `gemm_n2`, `gemm_n16`,
`gemm_n32`, `gemm_n64`, `gemm_n128`, `gemm_n512`, `gemm_n2048`,
`batch_gemm_many_small`, `batch_gemm_few_large`, `inner_product`,
`batched_inner_product`, `permuted_fusable`, `permuted_nonfusable`,
`network_ijkl_klmn`, `gemv_axpy`, `gemv_dot`, `gemv_batched`, `outer_1m`,
`outer_nt`.

Cell order puts the five previously failed p441.2 cells first per thread
count, then the rest:

- 1T: `outer_1m` f64, `outer_1m` c64, `gemm_n2` f64, then the rest.
- 4T: `batch_gemm_many_small` c64 first, then the rest.
- 8T: `outer_nt` f64 first, then the rest.

`gemm_n2` f64 is measured and reported although it is deferred to the next
whole run; `batch_gemm_many_small` c64 4T is tracked with evo-w11 (p1160.3).

## Protocol

- Host EVO-X2 (Ryzen AI MAX+ 395), Slurm partition `perf`, `--exclusive`.
- Fixed profile: governor `performance`, boost `0`, max_freq `3000000`;
  power state checked before and after every job.
- Measured CPUs: 0 (1T, `taskset -c 0`), 0-3 (4T), 0-7 (8T); observer on
  CPUs 8-15 (disjoint L3 domains, verified).
- Plain environment (thread-limit variables unset).
- 3 s idle gate per invocation (`pinned.sh`); rows fsync'd per cell.
- BEFORE/AFTER ABBA order, 3 rounds per side, repeated to 7 rounds per side
  when the initial ratio exceeds 1.03; gate PASS when after/before <= 1.03.
- MHz recorded per row; raw rows in `results/`, sanitized logs in `logs/`.

## Jobs

| kind | job id | job name | dependency | time limit | nice |
| --- | ---: | --- | --- | --- | ---: |
| build | 10899 | `A-p447.1-build-after` | - | 00:30:00 | 13000 |
| t1 | 10900 | `A-p447.1-t1` | `afterok:10899` | 00:45:00 | 14500 |
| t4 | 10901 | `A-p447.1-t4` | `afterany:10900,afterok:10899` | 00:45:00 | 14500 |
| t8 | 10902 | `A-p447.1-t8` | `afterany:10901,afterok:10899` | 00:45:00 | 14500 |

`jobs.tsv` is the authoritative submission record. The build job builds the
AFTER binary on EVO-X2 with 4 CPUs (`-j4`), verifies the BEFORE binary sha256,
and smoke-verifies `gemm_n2`, `gemv_axpy`, `gemv_dot`, `gemv_batched`,
`outer_1m`, `outer_nt` on both binaries.

## Harvest

From this probe directory after the jobs finish:

```sh
python3 scripts/harvest.py --out-prefix harvest
```
