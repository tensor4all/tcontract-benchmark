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

`gemm_n2` f64 is measured and reported although it is deferred to the next
whole run; `batch_gemm_many_small` c64 4T is tracked with evo-w11 (p1160.3).

## Host and clocks

Host: **EVO-X2** (Ryzen AI MAX+ 395), **nproc 16**, boost off, max_freq
3000000, governor performance. Measurements were pinned by `pinned.sh`:
measured CPUs were 0 (1T, `taskset -c 0`), 0-3 (4T), 0-7 (8T); the observer
ran on CPUs 8-15 (disjoint L3 domains, verified before each job). Plain
environment (thread-limit variables unset). Per-job MHz over all raw rows
(nearest-rank p5/p95):

| job | threads | raw rows | cells | MHz median | MHz p5 | MHz p95 | MHz min-max |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 10900 | 1 | 236 | 38/38 | 2983 | 2977 | 2986 | 2973-2987 |
| 10901 | 4 | 236 | 38/38 | 2974 | 2485 | 2980 | 2000-2985 |
| 10902 | 8 | 228 | 38/38 | 2965 | 2482 | 2976 | 2000-2981 |

The low p5 values on 4T/8T come from short cells where the clock drops to
about 2.0-2.5 GHz; per-cell MHz median and per-side min-max are in the table
below.

## Protocol

- Host EVO-X2 (Ryzen AI MAX+ 395), Slurm partition `perf`, `--exclusive`.
- Fixed profile: governor `performance`, boost `0`, max_freq `3000000`;
  power state checked before and after every job.
- 3 s idle gate per invocation (`pinned.sh`); rows fsync'd per cell.
- BEFORE/AFTER ABBA order, 3 rounds per side, repeated to 7 rounds per side
  when the initial ratio exceeds 1.03; gate rule ratio AFTER/BEFORE <= 1.03
  PASS, else FAIL (per cell).
- MHz recorded per row; raw rows in `results/`, sanitized logs in `logs/`
  (campaign paths replaced with `<campaign>`).

## Jobs

| kind | job id | job name | state | exit | coverage |
| --- | ---: | --- | --- | --- | --- |
| build | 10899 | `A-p447.1-build-after` | COMPLETED | 0:0 | after binary sha256 + smoke verify |
| t1 | 10900 | `A-p447.1-t1` | FAILED | 2:0 (rc=2) | 38/38 cells, gate FAIL |
| t4 | 10901 | `A-p447.1-t4` | COMPLETED | 0:0 | 38/38 cells, gate PASS |
| t8 | 10902 | `A-p447.1-t8` | COMPLETED | 0:0 | 38/38 cells, gate PASS |

`jobs.tsv` is the authoritative submission record. The build job builds the
AFTER binary on EVO-X2 with 4 CPUs (`-j4`), verifies the BEFORE binary sha256,
and smoke-verifies `gemm_n2`, `gemv_axpy`, `gemv_dot`, `gemv_batched`,
`outer_1m`, `outer_nt` on both binaries. Job 10900 exits with code 2 when the
harness records at least one failed cell (`gate_failed=True`); it ran its full
cell list and the power check after the run. Job 10902 (Slurm jobcomp)
ran 2027-01-02T04:22:48-04:52:18. All 114 cells are complete (19 cells x 2
dtypes per job; 700 raw rows total in `results/` and 114 harvested rows in
`harvest-rows.csv`). No cell is missing.

## Gate status: FAILED

Gate rule: ratio AFTER/BEFORE <= 1.03 PASS, else FAIL (per cell). **1 of 114
cells FAIL**.

- **1T (job 10900): 1 FAIL** — `batch_gemm_many_small` c64 1.0472 (initial
  3-round ratio 1.0492 > 1.03, repeated to 7 rounds per side: 1.0472). The
  three previously failing 1T cells from p441.2 all PASS here: `outer_1m`
  f64 0.9885, `outer_1m` c64 1.0138, `gemm_n2` f64 0.9444.
- **4T (job 10901): 0 FAIL** — 38/38 PASS; `batch_gemm_many_small` c64 PASS
  (0.9907). `permuted_fusable` f64 was repeated to 7 rounds after an initial
  ratio above 1.03 and PASSED (1.0106).
- **8T (job 10902): 0 FAIL** — 38/38 PASS; `outer_nt` f64 PASS (0.4608).

The remaining 113 cells PASS. Worst PASS ratio per thread count: 1T
`outer_1m` c64 1.0138; 4T `gemm_n32` c64 1.0202; 8T `gemm_n32` f64 1.0153.

## Method

Each cell compares the median `median_ns` of three rounds per side normally,
and seven rounds per side when the initial ratio exceeds 1.03. Rounds
alternate in ABBA order inside one `pinned.sh` idle-guarded window per block
(initial 3-round block, and a separate 4-round repeat block when repeated);
each block verifies the idle guard and pinning before and after. A cell
passes when `after / before <= 1.03`. The harvest was produced by
`scripts/harvest.py --out-prefix harvest` over `results/*-job*.csv`; the
table below is ordered with the FAIL cell first per thread count (1T, 4T,
8T), then PASS by descending ratio. Raw per-round rows are in `results/`;
harvested rows are in `harvest-rows.csv`; sanitized job/guard/summary logs are
in `logs/`. `table.md` is byte-identical to this file.

## Table

| T | dtype | case | m x n x k x batch | before ns | after ns | after/before | gate | rounds | repeated | MHz med (before min-max / after min-max) | host / nproc | jobs |
| ---: | --- | --- | --- | ---: | ---: | ---: | --- | ---: | --- | --- | --- | --- |
| 1 | c64 | `batch_gemm_many_small` | 16x16x16x4096 | 6147344.00 | 6437627.00 | 1.0472 | FAIL | 7 | yes | 2984 (2981-2985 / 2982-2986) | EVO-X2 / 16 | 10900 |
| 1 | c64 | `outer_1m` | 256x512x1x1 | 72879.93 | 73882.11 | 1.0138 | PASS | 3 | no | 2981 (2980-2982 / 2978-2982) | EVO-X2 / 16 | 10900 |
| 1 | f64 | `gemm_n128` | 128x128x128x1 | 47737.55 | 47941.60 | 1.0043 | PASS | 3 | no | 2981 (2979-2982 / 2980-2986) | EVO-X2 / 16 | 10900 |
| 1 | f64 | `gemm_n2048` | 2048x2048x2048x1 | 197989113.00 | 198384540.00 | 1.0020 | PASS | 3 | no | 2980 (2978-2980 / 2979-2980) | EVO-X2 / 16 | 10900 |
| 1 | f64 | `gemm_n64` | 64x64x64x1 | 6443.55 | 6440.64 | 0.9995 | PASS | 3 | no | 2983 (2982-2984 / 2983-2983) | EVO-X2 / 16 | 10900 |
| 1 | f64 | `network_ijkl_klmn` | 256x256x256x1 | 378682.20 | 378196.40 | 0.9987 | PASS | 3 | no | 2983 (2981-2983 / 2983-2983) | EVO-X2 / 16 | 10900 |
| 1 | f64 | `gemm_n512` | 512x512x512x1 | 2945199.00 | 2939568.00 | 0.9981 | PASS | 3 | no | 2983 (2980-2983 / 2983-2985) | EVO-X2 / 16 | 10900 |
| 1 | f64 | `permuted_nonfusable` | 64x64x1024x1 | 143606.36 | 143253.43 | 0.9975 | PASS | 3 | no | 2984 (2984-2987 / 2983-2984) | EVO-X2 / 16 | 10900 |
| 1 | f64 | `permuted_fusable` | 64x64x1024x1 | 143011.50 | 142531.50 | 0.9966 | PASS | 3 | no | 2983 (2983-2984 / 2974-2985) | EVO-X2 / 16 | 10900 |
| 1 | f64 | `batch_gemm_few_large` | 512x512x512x4 | 11918394.00 | 11876105.00 | 0.9965 | PASS | 3 | no | 2981 (2979-2982 / 2980-2983) | EVO-X2 / 16 | 10900 |
| 1 | f64 | `inner_product` | 1x1x1048576x1 | 186938.64 | 186153.09 | 0.9958 | PASS | 3 | no | 2981 (2973-2981 / 2981-2982) | EVO-X2 / 16 | 10900 |
| 1 | c64 | `gemm_n32` | 32x32x32x1 | 3421.81 | 3405.07 | 0.9951 | PASS | 3 | no | 2983 (2982-2984 / 2982-2983) | EVO-X2 / 16 | 10900 |
| 1 | f64 | `outer_1m` | 256x512x1x1 | 37534.66 | 37103.28 | 0.9885 | PASS | 3 | no | 2982 (2977-2983 / 2982-2985) | EVO-X2 / 16 | 10900 |
| 1 | c64 | `gemm_n16` | 16x16x16x1 | 1452.70 | 1421.39 | 0.9784 | PASS | 3 | no | 2985 (2984-2987 / 2983-2987) | EVO-X2 / 16 | 10900 |
| 1 | f64 | `batch_gemm_many_small` | 16x16x16x4096 | 1119909.50 | 1089184.50 | 0.9726 | PASS | 3 | no | 2979 (2977-2984 / 2977-2982) | EVO-X2 / 16 | 10900 |
| 1 | c64 | `permuted_nonfusable` | 64x64x1024x1 | 490142.50 | 473410.50 | 0.9659 | PASS | 3 | no | 2985 (2983-2985 / 2985-2985) | EVO-X2 / 16 | 10900 |
| 1 | c64 | `network_ijkl_klmn` | 256x256x256x1 | 1530532.00 | 1470344.00 | 0.9607 | PASS | 3 | no | 2984 (2984-2987 / 2984-2985) | EVO-X2 / 16 | 10900 |
| 1 | f64 | `gemm_n32` | 32x32x32x1 | 1076.87 | 1034.58 | 0.9607 | PASS | 3 | no | 2984 (2983-2984 / 2981-2984) | EVO-X2 / 16 | 10900 |
| 1 | f64 | `gemm_n16` | 16x16x16x1 | 347.97 | 329.69 | 0.9475 | PASS | 3 | no | 2982 (2982-2983 / 2982-2984) | EVO-X2 / 16 | 10900 |
| 1 | f64 | `gemm_n2` | 2x2x2x1 | 100.26 | 94.69 | 0.9444 | PASS | 3 | no | 2983 (2982-2984 / 2983-2986) | EVO-X2 / 16 | 10900 |
| 1 | c64 | `gemm_n512` | 512x512x512x1 | 12213900.00 | 11505932.00 | 0.9420 | PASS | 3 | no | 2983 (2983-2985 / 2982-2984) | EVO-X2 / 16 | 10900 |
| 1 | c64 | `batch_gemm_few_large` | 512x512x512x4 | 51079115.00 | 46870022.00 | 0.9176 | PASS | 3 | no | 2981 (2980-2981 / 2981-2982) | EVO-X2 / 16 | 10900 |
| 1 | c64 | `gemm_n2048` | 2048x2048x2048x1 | 837420274.00 | 765293747.00 | 0.9139 | PASS | 3 | no | 2980 (2975-2984 / 2977-2984) | EVO-X2 / 16 | 10900 |
| 1 | c64 | `gemm_n2` | 2x2x2x1 | 112.10 | 101.96 | 0.9095 | PASS | 3 | no | 2983 (2982-2984 / 2983-2985) | EVO-X2 / 16 | 10900 |
| 1 | c64 | `gemm_n128` | 128x128x128x1 | 209173.40 | 186666.91 | 0.8924 | PASS | 3 | no | 2983 (2983-2987 / 2982-2983) | EVO-X2 / 16 | 10900 |
| 1 | c64 | `inner_product` | 1x1x1048576x1 | 696584.67 | 602707.67 | 0.8652 | PASS | 3 | no | 2981 (2981-2983 / 2975-2982) | EVO-X2 / 16 | 10900 |
| 1 | c64 | `batched_inner_product` | 1x1x1024x1024 | 918703.50 | 787748.33 | 0.8575 | PASS | 3 | no | 2979 (2976-2983 / 2979-2983) | EVO-X2 / 16 | 10900 |
| 1 | f64 | `batched_inner_product` | 1x1x1024x1024 | 288306.71 | 234483.78 | 0.8133 | PASS | 3 | no | 2975 (2973-2982 / 2973-2978) | EVO-X2 / 16 | 10900 |
| 1 | c64 | `gemm_n64` | 64x64x64x1 | 29272.47 | 23578.44 | 0.8055 | PASS | 3 | no | 2983 (2983-2984 / 2978-2983) | EVO-X2 / 16 | 10900 |
| 1 | c64 | `permuted_fusable` | 64x64x1024x1 | 506494.50 | 398833.80 | 0.7874 | PASS | 3 | no | 2985 (2985-2986 / 2983-2985) | EVO-X2 / 16 | 10900 |
| 1 | f64 | `outer_nt` | 1024x4096x1x1 | 2391944.00 | 1119669.50 | 0.4681 | PASS | 3 | no | 2984 (2984-2986 / 2982-2984) | EVO-X2 / 16 | 10900 |
| 1 | c64 | `gemv_batched` | 1x160x160x37 | 1055638.00 | 353502.33 | 0.3349 | PASS | 3 | no | 2980 (2982-2983 / 2979-2979) | EVO-X2 / 16 | 10900 |
| 1 | c64 | `gemv_axpy` | 268x1x64x1 | 12984.89 | 4179.32 | 0.3219 | PASS | 3 | no | 2983 (2984-2986 / 2981-2983) | EVO-X2 / 16 | 10900 |
| 1 | c64 | `outer_nt` | 1024x4096x1x1 | 7577911.00 | 2430933.00 | 0.3208 | PASS | 3 | no | 2979 (2979-2982 / 2977-2979) | EVO-X2 / 16 | 10900 |
| 1 | f64 | `gemv_axpy` | 268x1x64x1 | 7758.55 | 2295.16 | 0.2958 | PASS | 3 | no | 2984 (2981-2984 / 2982-2984) | EVO-X2 / 16 | 10900 |
| 1 | c64 | `gemv_dot` | 256x1x512x1 | 128338.00 | 35804.95 | 0.2790 | PASS | 3 | no | 2982 (2982-2986 / 2981-2982) | EVO-X2 / 16 | 10900 |
| 1 | f64 | `gemv_batched` | 1x160x160x37 | 861958.50 | 188023.36 | 0.2181 | PASS | 3 | no | 2982 (2983-2984 / 2980-2982) | EVO-X2 / 16 | 10900 |
| 1 | f64 | `gemv_dot` | 256x1x512x1 | 76868.73 | 15846.25 | 0.2061 | PASS | 3 | no | 2984 (2982-2987 / 2983-2985) | EVO-X2 / 16 | 10900 |
| 4 | c64 | `gemm_n32` | 32x32x32x1 | 1945.44 | 1984.66 | 1.0202 | PASS | 3 | no | 2973 (2484-2975 / 2973-2977) | EVO-X2 / 16 | 10901 |
| 4 | f64 | `permuted_fusable` | 64x64x1024x1 | 37550.15 | 37949.96 | 1.0106 | PASS | 7 | yes | 2977 (2974-2979 / 2973-2979) | EVO-X2 / 16 | 10901 |
| 4 | f64 | `inner_product` | 1x1x1048576x1 | 60097.52 | 60499.33 | 1.0067 | PASS | 3 | no | 2972 (2972-2977 / 2968-2973) | EVO-X2 / 16 | 10901 |
| 4 | f64 | `gemm_n512` | 512x512x512x1 | 781485.67 | 784299.00 | 1.0036 | PASS | 3 | no | 2976 (2973-2978 / 2974-2977) | EVO-X2 / 16 | 10901 |
| 4 | f64 | `network_ijkl_klmn` | 256x256x256x1 | 98894.95 | 98939.95 | 1.0005 | PASS | 3 | no | 2981 (2978-2985 / 2977-2983) | EVO-X2 / 16 | 10901 |
| 4 | f64 | `gemm_n128` | 128x128x128x1 | 14222.77 | 14227.13 | 1.0003 | PASS | 3 | no | 2976 (2973-2979 / 2974-2979) | EVO-X2 / 16 | 10901 |
| 4 | f64 | `gemm_n2048` | 2048x2048x2048x1 | 51129432.00 | 50925469.00 | 0.9960 | PASS | 3 | no | 2976 (2977-2982 / 2972-2975) | EVO-X2 / 16 | 10901 |
| 4 | c64 | `permuted_nonfusable` | 64x64x1024x1 | 153489.77 | 152848.31 | 0.9958 | PASS | 3 | no | 2974 (2970-2978 / 2974-2977) | EVO-X2 / 16 | 10901 |
| 4 | c64 | `outer_1m` | 256x512x1x1 | 35358.72 | 35179.62 | 0.9949 | PASS | 3 | no | 2975 (2971-2976 / 2971-2980) | EVO-X2 / 16 | 10901 |
| 4 | f64 | `batch_gemm_few_large` | 512x512x512x4 | 3168901.00 | 3146432.00 | 0.9929 | PASS | 3 | no | 2968 (2966-2971 / 2966-2976) | EVO-X2 / 16 | 10901 |
| 4 | c64 | `batch_gemm_many_small` | 16x16x16x4096 | 1683927.00 | 1668247.00 | 0.9907 | PASS | 3 | no | 2976 (2967-2977 / 2973-2977) | EVO-X2 / 16 | 10901 |
| 4 | f64 | `gemm_n32` | 32x32x32x1 | 1496.15 | 1482.23 | 0.9907 | PASS | 3 | no | 2978 (2485-2980 / 2489-2984) | EVO-X2 / 16 | 10901 |
| 4 | f64 | `permuted_nonfusable` | 64x64x1024x1 | 75185.73 | 74176.19 | 0.9866 | PASS | 3 | no | 2978 (2974-2980 / 2977-2979) | EVO-X2 / 16 | 10901 |
| 4 | c64 | `gemm_n16` | 16x16x16x1 | 1470.19 | 1437.87 | 0.9780 | PASS | 3 | no | 2492 (2492-2495 / 2000-2494) | EVO-X2 / 16 | 10901 |
| 4 | c64 | `batch_gemm_few_large` | 512x512x512x4 | 13254226.00 | 12712273.00 | 0.9591 | PASS | 3 | no | 2969 (2967-2976 / 2967-2971) | EVO-X2 / 16 | 10901 |
| 4 | f64 | `gemm_n16` | 16x16x16x1 | 374.16 | 356.84 | 0.9537 | PASS | 3 | no | 2490 (2000-2492 / 2000-2494) | EVO-X2 / 16 | 10901 |
| 4 | c64 | `network_ijkl_klmn` | 256x256x256x1 | 400671.60 | 381286.60 | 0.9516 | PASS | 3 | no | 2973 (2971-2974 / 2973-2981) | EVO-X2 / 16 | 10901 |
| 4 | f64 | `batch_gemm_many_small` | 16x16x16x4096 | 294239.57 | 279261.29 | 0.9491 | PASS | 3 | no | 2978 (2972-2979 / 2972-2980) | EVO-X2 / 16 | 10901 |
| 4 | f64 | `gemm_n2` | 2x2x2x1 | 126.57 | 120.02 | 0.9482 | PASS | 3 | no | 2488 (2000-2493 / 2000-2493) | EVO-X2 / 16 | 10901 |
| 4 | f64 | `gemm_n64` | 64x64x64x1 | 2987.08 | 2817.10 | 0.9431 | PASS | 3 | no | 2975 (2483-2979 / 2974-2978) | EVO-X2 / 16 | 10901 |
| 4 | c64 | `gemm_n512` | 512x512x512x1 | 3128053.00 | 2917019.00 | 0.9325 | PASS | 3 | no | 2977 (2977-2979 / 2973-2980) | EVO-X2 / 16 | 10901 |
| 4 | c64 | `gemm_n2` | 2x2x2x1 | 134.71 | 124.03 | 0.9207 | PASS | 3 | no | 2492 (2492-2494 / 2491-2494) | EVO-X2 / 16 | 10901 |
| 4 | f64 | `outer_1m` | 256x512x1x1 | 18606.58 | 17130.33 | 0.9207 | PASS | 3 | no | 2975 (2976-2976 / 2973-2975) | EVO-X2 / 16 | 10901 |
| 4 | c64 | `gemm_n2048` | 2048x2048x2048x1 | 213021787.00 | 190041167.00 | 0.8921 | PASS | 3 | no | 2971 (2967-2975 / 2485-2974) | EVO-X2 / 16 | 10901 |
| 4 | c64 | `inner_product` | 1x1x1048576x1 | 199061.90 | 163114.92 | 0.8194 | PASS | 3 | no | 2977 (2966-2978 / 2977-2979) | EVO-X2 / 16 | 10901 |
| 4 | c64 | `permuted_fusable` | 64x64x1024x1 | 158054.31 | 124667.31 | 0.7888 | PASS | 3 | no | 2975 (2973-2975 / 2976-2980) | EVO-X2 / 16 | 10901 |
| 4 | c64 | `gemm_n128` | 128x128x128x1 | 62311.16 | 47403.95 | 0.7608 | PASS | 3 | no | 2972 (2486-2980 / 2970-2978) | EVO-X2 / 16 | 10901 |
| 4 | c64 | `outer_nt` | 1024x4096x1x1 | 2177802.00 | 1046567.50 | 0.4806 | PASS | 3 | no | 2975 (2974-2977 / 2974-2977) | EVO-X2 / 16 | 10901 |
| 4 | c64 | `gemm_n64` | 64x64x64x1 | 16247.69 | 7528.70 | 0.4634 | PASS | 3 | no | 2975 (2971-2976 / 2485-2976) | EVO-X2 / 16 | 10901 |
| 4 | f64 | `outer_nt` | 1024x4096x1x1 | 659479.67 | 285338.29 | 0.4327 | PASS | 3 | no | 2975 (2975-2979 / 2967-2976) | EVO-X2 / 16 | 10901 |
| 4 | c64 | `gemv_batched` | 1x160x160x37 | 308638.83 | 95430.38 | 0.3092 | PASS | 3 | no | 2976 (2974-2977 / 2973-2978) | EVO-X2 / 16 | 10901 |
| 4 | f64 | `gemv_axpy` | 268x1x64x1 | 7860.62 | 2304.08 | 0.2931 | PASS | 3 | no | 2494 (2000-2495 / 2492-2975) | EVO-X2 / 16 | 10901 |
| 4 | c64 | `batched_inner_product` | 1x1x1024x1024 | 924521.00 | 233042.78 | 0.2521 | PASS | 3 | no | 2971 (2493-2968 / 2974-2977) | EVO-X2 / 16 | 10901 |
| 4 | f64 | `batched_inner_product` | 1x1x1024x1024 | 295409.43 | 63996.39 | 0.2166 | PASS | 3 | no | 2731 (2488-2491 / 2972-2977) | EVO-X2 / 16 | 10901 |
| 4 | f64 | `gemv_batched` | 1x160x160x37 | 238500.12 | 51172.26 | 0.2146 | PASS | 3 | no | 2972 (2971-2973 / 2972-2976) | EVO-X2 / 16 | 10901 |
| 4 | c64 | `gemv_dot` | 256x1x512x1 | 43405.61 | 8956.52 | 0.2063 | PASS | 3 | no | 2974 (2974-2977 / 2974-2975) | EVO-X2 / 16 | 10901 |
| 4 | c64 | `gemv_axpy` | 268x1x64x1 | 13190.07 | 2523.73 | 0.1913 | PASS | 3 | no | 2974 (2482-2975 / 2973-2980) | EVO-X2 / 16 | 10901 |
| 4 | f64 | `gemv_dot` | 256x1x512x1 | 31600.74 | 5189.11 | 0.1642 | PASS | 3 | no | 2974 (2969-2975 / 2974-2979) | EVO-X2 / 16 | 10901 |
| 8 | f64 | `gemm_n32` | 32x32x32x1 | 1568.43 | 1592.46 | 1.0153 | PASS | 3 | no | 2971 (2485-2976 / 2965-2976) | EVO-X2 / 16 | 10902 |
| 8 | f64 | `gemm_n64` | 64x64x64x1 | 3162.40 | 3187.98 | 1.0081 | PASS | 3 | no | 2961 (2482-2976 / 2482-2962) | EVO-X2 / 16 | 10902 |
| 8 | f64 | `permuted_fusable` | 64x64x1024x1 | 24262.66 | 24428.51 | 1.0068 | PASS | 3 | no | 2971 (2971-2973 / 2965-2974) | EVO-X2 / 16 | 10902 |
| 8 | f64 | `gemm_n2048` | 2048x2048x2048x1 | 25788105.00 | 25896992.00 | 1.0042 | PASS | 3 | no | 2973 (2970-2976 / 2971-2974) | EVO-X2 / 16 | 10902 |
| 8 | f64 | `network_ijkl_klmn` | 256x256x256x1 | 52239.16 | 52436.53 | 1.0038 | PASS | 3 | no | 2962 (2959-2962 / 2962-2973) | EVO-X2 / 16 | 10902 |
| 8 | f64 | `batch_gemm_few_large` | 512x512x512x4 | 1677898.00 | 1680818.00 | 1.0017 | PASS | 3 | no | 2963 (2961-2969 / 2962-2964) | EVO-X2 / 16 | 10902 |
| 8 | f64 | `gemm_n512` | 512x512x512x1 | 415829.00 | 416308.80 | 1.0012 | PASS | 3 | no | 2964 (2964-2966 / 2954-2965) | EVO-X2 / 16 | 10902 |
| 8 | f64 | `gemm_n128` | 128x128x128x1 | 8520.21 | 8501.23 | 0.9978 | PASS | 3 | no | 2970 (2485-2968 / 2973-2975) | EVO-X2 / 16 | 10902 |
| 8 | c64 | `permuted_nonfusable` | 64x64x1024x1 | 103127.26 | 102721.00 | 0.9961 | PASS | 3 | no | 2966 (2964-2968 / 2966-2967) | EVO-X2 / 16 | 10902 |
| 8 | c64 | `gemm_n32` | 32x32x32x1 | 2190.43 | 2135.94 | 0.9751 | PASS | 3 | no | 2970 (2481-2973 / 2967-2973) | EVO-X2 / 16 | 10902 |
| 8 | c64 | `gemm_n16` | 16x16x16x1 | 1510.22 | 1470.83 | 0.9739 | PASS | 3 | no | 2489 (2481-2491 / 2488-2493) | EVO-X2 / 16 | 10902 |
| 8 | f64 | `gemm_n2` | 2x2x2x1 | 156.76 | 152.18 | 0.9708 | PASS | 3 | no | 2489 (2000-2492 / 2487-2491) | EVO-X2 / 16 | 10902 |
| 8 | f64 | `inner_product` | 1x1x1048576x1 | 29331.00 | 28440.11 | 0.9696 | PASS | 3 | no | 2963 (2961-2968 / 2962-2969) | EVO-X2 / 16 | 10902 |
| 8 | f64 | `batch_gemm_many_small` | 16x16x16x4096 | 148780.69 | 143407.64 | 0.9639 | PASS | 3 | no | 2965 (2961-2966 / 2963-2967) | EVO-X2 / 16 | 10902 |
| 8 | f64 | `permuted_nonfusable` | 64x64x1024x1 | 53744.27 | 51507.10 | 0.9584 | PASS | 3 | no | 2969 (2964-2971 / 2963-2974) | EVO-X2 / 16 | 10902 |
| 8 | c64 | `batch_gemm_many_small` | 16x16x16x4096 | 873338.00 | 830659.50 | 0.9511 | PASS | 3 | no | 2971 (2970-2971 / 2971-2979) | EVO-X2 / 16 | 10902 |
| 8 | f64 | `gemm_n16` | 16x16x16x1 | 412.50 | 387.60 | 0.9396 | PASS | 3 | no | 2483 (2000-2495 / 2483-2488) | EVO-X2 / 16 | 10902 |
| 8 | c64 | `gemm_n512` | 512x512x512x1 | 1590785.00 | 1493617.00 | 0.9389 | PASS | 3 | no | 2962 (2954-2964 / 2958-2969) | EVO-X2 / 16 | 10902 |
| 8 | c64 | `network_ijkl_klmn` | 256x256x256x1 | 211979.00 | 197869.90 | 0.9334 | PASS | 3 | no | 2962 (2962-2965 / 2961-2966) | EVO-X2 / 16 | 10902 |
| 8 | c64 | `gemm_n2` | 2x2x2x1 | 167.64 | 155.54 | 0.9278 | PASS | 3 | no | 2487 (2000-2494 / 2485-2488) | EVO-X2 / 16 | 10902 |
| 8 | c64 | `batch_gemm_few_large` | 512x512x512x4 | 6728340.00 | 6240796.00 | 0.9275 | PASS | 3 | no | 2971 (2963-2973 / 2971-2974) | EVO-X2 / 16 | 10902 |
| 8 | c64 | `outer_1m` | 256x512x1x1 | 20143.41 | 18012.56 | 0.8942 | PASS | 3 | no | 2960 (2959-2970 / 2959-2962) | EVO-X2 / 16 | 10902 |
| 8 | c64 | `outer_nt` | 1024x4096x1x1 | 1175243.00 | 1045377.00 | 0.8895 | PASS | 3 | no | 2976 (2974-2981 / 2974-2977) | EVO-X2 / 16 | 10902 |
| 8 | c64 | `gemm_n2048` | 2048x2048x2048x1 | 112503300.00 | 95954401.00 | 0.8529 | PASS | 3 | no | 2484 (2482-2970 / 2481-2978) | EVO-X2 / 16 | 10902 |
| 8 | f64 | `outer_1m` | 256x512x1x1 | 16345.09 | 13818.82 | 0.8454 | PASS | 3 | no | 2963 (2955-2970 / 2960-2968) | EVO-X2 / 16 | 10902 |
| 8 | c64 | `inner_product` | 1x1x1048576x1 | 102183.30 | 85301.22 | 0.8348 | PASS | 3 | no | 2969 (2963-2981 / 2965-2977) | EVO-X2 / 16 | 10902 |
| 8 | c64 | `permuted_fusable` | 64x64x1024x1 | 105014.05 | 72884.04 | 0.6940 | PASS | 3 | no | 2968 (2966-2972 / 2968-2971) | EVO-X2 / 16 | 10902 |
| 8 | c64 | `gemm_n128` | 128x128x128x1 | 40055.74 | 24924.60 | 0.6222 | PASS | 3 | no | 2969 (2961-2970 / 2969-2978) | EVO-X2 / 16 | 10902 |
| 8 | f64 | `outer_nt` | 1024x4096x1x1 | 313006.67 | 144244.07 | 0.4608 | PASS | 3 | no | 2964 (2962-2967 / 2963-2970) | EVO-X2 / 16 | 10902 |
| 8 | c64 | `gemm_n64` | 64x64x64x1 | 14501.79 | 4727.50 | 0.3260 | PASS | 3 | no | 2964 (2962-2976 / 2479-2967) | EVO-X2 / 16 | 10902 |
| 8 | f64 | `gemv_axpy` | 268x1x64x1 | 7867.74 | 2356.26 | 0.2995 | PASS | 3 | no | 2488 (2000-2495 / 2485-2491) | EVO-X2 / 16 | 10902 |
| 8 | f64 | `gemv_batched` | 1x160x160x37 | 121141.88 | 25120.35 | 0.2074 | PASS | 3 | no | 2960 (2952-2969 / 2955-2974) | EVO-X2 / 16 | 10902 |
| 8 | f64 | `batched_inner_product` | 1x1x1024x1024 | 280096.86 | 55801.03 | 0.1992 | PASS | 3 | no | 2723 (2483-2483 / 2963-2966) | EVO-X2 / 16 | 10902 |
| 8 | c64 | `gemv_dot` | 256x1x512x1 | 34974.18 | 5985.19 | 0.1711 | PASS | 3 | no | 2960 (2958-2967 / 2960-2968) | EVO-X2 / 16 | 10902 |
| 8 | c64 | `gemv_axpy` | 268x1x64x1 | 14591.51 | 2395.61 | 0.1642 | PASS | 3 | no | 2966 (2961-2974 / 2483-2968) | EVO-X2 / 16 | 10902 |
| 8 | c64 | `gemv_batched` | 1x160x160x37 | 311946.83 | 46830.86 | 0.1501 | PASS | 3 | no | 2969 (2966-2972 / 2961-2971) | EVO-X2 / 16 | 10902 |
| 8 | f64 | `gemv_dot` | 256x1x512x1 | 28377.72 | 4019.75 | 0.1417 | PASS | 3 | no | 2967 (2966-2967 / 2961-2973) | EVO-X2 / 16 | 10902 |
| 8 | c64 | `batched_inner_product` | 1x1x1024x1024 | 917696.00 | 126659.12 | 0.1380 | PASS | 3 | no | 2729 (2484-2492 / 2967-2974) | EVO-X2 / 16 | 10902 |
