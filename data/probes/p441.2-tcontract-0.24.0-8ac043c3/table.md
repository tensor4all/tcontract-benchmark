# p441.2 tcontract 0.24.0 gate: v0.23.0 vs 8ac043c3

Whole 0.24.0 gate for tcontract-rs on EVO-X2: 19 cells x f64/c64 x 1T/4T/8T
(114 cells), BEFORE `v0.23.0` vs AFTER `8ac043c3`.

## Revisions

- **BEFORE v0.23.0**: `c773b3c0640d2c68795740dc1cef9bb4ea9dee32`
  (binary sha256
  `a9c1c23f3119273ef3f117ddbaa7f69402877070f1ffb2fede838ef693af33b2`)
- **AFTER 0.24.0**: `8ac043c38768076d76411cbde0160daef08744a8`
  (tcontract-rs#300, `release/tcontract-0.24.0-p1118.15` head; binary sha256
  `b11d1d69f3557e57fe1223c90af1fc7775072a5dfba05585002939c71c14744e`)

The two binaries were built manually on EVO-X1Pro with rustc 1.99.0 /
cargo 1.99.0 (see `build-meta.env`). Job 10864 on EVO-X2 verified both
sha256 values and smoke-verified six cells per binary (`gemm_n2`,
`gemv_axpy`, `gemv_dot`, `gemv_batched`, `outer_1m`, `outer_nt`); no compile
ran on evo2.

## Host and clocks

Host: **EVO-X2** (Ryzen AI MAX+ 395), **nproc 16**, boost off, max_freq
3000000, governor performance. Measurements were pinned by `pinned.sh`:
measured CPUs were 0 (1T), 0-3 (4T), 0-7 (8T); the observer ran on CPUs 8-15
(disjoint L3 domains, verified before each job). Per-job MHz over all raw
rows (nearest-rank p5/p95):

| job | threads | raw rows | cells | MHz median | MHz p5 | MHz p95 | MHz min-max |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 10865 | 1 | 252 | 38/38 | 2982 | 2977 | 2986 | 2973-2988 |
| 10866 | 4 | 244 | 38/38 | 2974 | 2490 | 2980 | 2000-2985 |
| 10867 | 8 | 236 | 38/38 | 2965 | 2480 | 2978 | 2000-2984 |

The low p5 values on 4T/8T come from short cells where the clock drops to
about 2.0-2.5 GHz; per-cell MHz median and per-side min-max are in the table
below.

## Jobs and coverage

| job | part | state | exit | coverage |
| ---: | --- | --- | --- | --- |
| 10864 | build verify (2 binaries) | COMPLETED | 0:0 | both binaries |
| 10865 | t1 | FAILED | 2:0 | 38/38 cells |
| 10866 | t4 | FAILED | 2:0 | 38/38 cells |
| 10867 | t8 | FAILED | 2:0 | 38/38 cells |

The t1/t4/t8 jobs exit with code 2 when the harness records at least one
failed cell (`gate_failed=True`); all three ran their full cell list and the
power check after the run. Job times (Slurm jobcomp): 10864
2027-01-01T23:39:52-23:39:53, 10865 2027-01-01T23:40:01-2027-01-02T00:13:27,
10866 2027-01-02T00:13:28-00:45:07, 10867 2027-01-02T00:45:07-01:15:38.

All 114 cells are complete (19 cells x 2 dtypes per job; 732 raw rows total
in `results/` and 114 harvested rows in `harvest-rows.csv`). No cell is
missing.

## Gate status: FAILED

Gate rule: ratio AFTER/BEFORE <= 1.03 PASS, else FAIL (per cell). **5 of 114
cells FAIL**: 3 on 1T, 1 on 4T, 1 on 8T.

- **1T (job 10865): 3 FAIL** — `outer_1m` f64 1.3379, `outer_1m` c64
  1.1484, `gemm_n2` f64 1.0428.
- **4T (job 10866): 1 FAIL** — `batch_gemm_many_small` c64 1.0666.
- **8T (job 10867): 1 FAIL** — `outer_nt` f64 1.6018.

The remaining 109 cells PASS. The five failed cells and one passing cell
(`gemm_n64` f64 4T, initial ratio 1.0536, final 1.0262) were repeated to 7
rounds per side after the initial ratio exceeded 1.03; the 4T `gemm_n64` f64
cell passed on the repeat.

## Method

Each cell compares the median `median_ns` of three rounds per side normally,
and seven rounds per side when the initial ratio exceeds 1.03. Rounds
alternate in ABBA order inside one `pinned.sh` idle-guarded window per block
(initial 3-round block, and a separate 4-round repeat block when repeated);
each block verifies the idle guard and pinning before and after. A cell
passes when `after / before <= 1.03`. The harvest was produced by
`scripts/harvest.py --out-prefix harvest` over `results/*-job*.csv`; the
table below is ordered with FAILED cells first per thread count (1T, 4T, 8T),
then the rest, by descending ratio. Raw per-round rows are in `results/`;
harvested rows are in `harvest-rows.csv`; sanitized job/guard/summary logs are
in `logs/` (campaign paths replaced with `<campaign>`; no binaries).

## Table

| T | dtype | case | m x n x k x batch | before ns | after ns | after/before | gate | rounds | repeated | MHz med (before min-max / after min-max) | host / nproc | jobs |
| ---: | --- | --- | --- | ---: | ---: | ---: | --- | ---: | --- | --- | --- | --- |
| 1 | f64 | `outer_1m` | 256x512x1x1 | 38590.90 | 51631.97 | 1.3379 | FAIL | 7 | yes | 2984 (2982-2984 / 2983-2986) | EVO-X2 / 16 | 10865 |
| 1 | c64 | `outer_1m` | 256x512x1x1 | 74076.22 | 85066.08 | 1.1484 | FAIL | 7 | yes | 2981 (2979-2982 / 2977-2982) | EVO-X2 / 16 | 10865 |
| 1 | f64 | `gemm_n2` | 2x2x2x1 | 101.30 | 105.64 | 1.0428 | FAIL | 7 | yes | 2982 (2982-2983 / 2982-2985) | EVO-X2 / 16 | 10865 |
| 1 | f64 | `gemm_n64` | 64x64x64x1 | 6472.49 | 6528.39 | 1.0086 | PASS | 3 | no | 2980 (2980-2981 / 2980-2982) | EVO-X2 / 16 | 10865 |
| 1 | f64 | `permuted_nonfusable` | 64x64x1024x1 | 143947.64 | 145067.57 | 1.0078 | PASS | 3 | no | 2984 (2982-2984 / 2984-2985) | EVO-X2 / 16 | 10865 |
| 1 | f64 | `batch_gemm_few_large` | 512x512x512x4 | 11884688.00 | 11950685.00 | 1.0056 | PASS | 3 | no | 2981 (2980-2982 / 2980-2981) | EVO-X2 / 16 | 10865 |
| 1 | c64 | `permuted_nonfusable` | 64x64x1024x1 | 473230.25 | 473922.50 | 1.0015 | PASS | 3 | no | 2985 (2984-2985 / 2985-2986) | EVO-X2 / 16 | 10865 |
| 1 | f64 | `permuted_fusable` | 64x64x1024x1 | 141912.71 | 141959.14 | 1.0003 | PASS | 3 | no | 2983 (2983-2984 / 2981-2984) | EVO-X2 / 16 | 10865 |
| 1 | f64 | `gemm_n512` | 512x512x512x1 | 2945897.00 | 2946388.00 | 1.0002 | PASS | 3 | no | 2980 (2980-2982 / 2980-2982) | EVO-X2 / 16 | 10865 |
| 1 | f64 | `gemm_n32` | 32x32x32x1 | 1064.68 | 1063.09 | 0.9985 | PASS | 3 | no | 2981 (2980-2982 / 2981-2983) | EVO-X2 / 16 | 10865 |
| 1 | f64 | `gemm_n2048` | 2048x2048x2048x1 | 198577630.00 | 198228951.00 | 0.9982 | PASS | 3 | no | 2979 (2978-2979 / 2975-2980) | EVO-X2 / 16 | 10865 |
| 1 | f64 | `outer_nt` | 1024x4096x1x1 | 2389145.00 | 2384155.00 | 0.9979 | PASS | 3 | no | 2985 (2984-2986 / 2984-2985) | EVO-X2 / 16 | 10865 |
| 1 | f64 | `gemm_n128` | 128x128x128x1 | 48207.76 | 47897.55 | 0.9936 | PASS | 3 | no | 2980 (2979-2980 / 2980-2982) | EVO-X2 / 16 | 10865 |
| 1 | c64 | `gemm_n32` | 32x32x32x1 | 3424.09 | 3400.22 | 0.9930 | PASS | 3 | no | 2982 (2982-2982 / 2981-2983) | EVO-X2 / 16 | 10865 |
| 1 | f64 | `gemm_n16` | 16x16x16x1 | 347.12 | 343.82 | 0.9905 | PASS | 3 | no | 2983 (2982-2983 / 2982-2983) | EVO-X2 / 16 | 10865 |
| 1 | f64 | `batch_gemm_many_small` | 16x16x16x4096 | 1117840.00 | 1105005.00 | 0.9885 | PASS | 3 | no | 2982 (2982-2984 / 2980-2982) | EVO-X2 / 16 | 10865 |
| 1 | f64 | `inner_product` | 1x1x1048576x1 | 188666.82 | 186141.45 | 0.9866 | PASS | 3 | no | 2975 (2975-2979 / 2973-2976) | EVO-X2 / 16 | 10865 |
| 1 | f64 | `network_ijkl_klmn` | 256x256x256x1 | 385014.00 | 379616.00 | 0.9860 | PASS | 3 | no | 2983 (2981-2985 / 2983-2983) | EVO-X2 / 16 | 10865 |
| 1 | c64 | `gemm_n16` | 16x16x16x1 | 1456.16 | 1430.12 | 0.9821 | PASS | 3 | no | 2983 (2983-2985 / 2982-2985) | EVO-X2 / 16 | 10865 |
| 1 | c64 | `batch_gemm_many_small` | 16x16x16x4096 | 6631463.00 | 6439478.00 | 0.9710 | PASS | 3 | no | 2982 (2980-2982 / 2981-2984) | EVO-X2 / 16 | 10865 |
| 1 | c64 | `network_ijkl_klmn` | 256x256x256x1 | 1531712.00 | 1465664.00 | 0.9569 | PASS | 3 | no | 2985 (2985-2986 / 2983-2986) | EVO-X2 / 16 | 10865 |
| 1 | c64 | `gemm_n512` | 512x512x512x1 | 12245627.00 | 11502760.00 | 0.9393 | PASS | 3 | no | 2980 (2980-2980 / 2980-2982) | EVO-X2 / 16 | 10865 |
| 1 | c64 | `batch_gemm_few_large` | 512x512x512x4 | 50930914.00 | 47046746.00 | 0.9237 | PASS | 3 | no | 2981 (2980-2982 / 2977-2983) | EVO-X2 / 16 | 10865 |
| 1 | c64 | `inner_product` | 1x1x1048576x1 | 665665.67 | 605201.00 | 0.9092 | PASS | 3 | no | 2980 (2980-2981 / 2980-2981) | EVO-X2 / 16 | 10865 |
| 1 | c64 | `gemm_n2048` | 2048x2048x2048x1 | 840281427.00 | 763094305.00 | 0.9081 | PASS | 3 | no | 2981 (2981-2983 / 2981-2982) | EVO-X2 / 16 | 10865 |
| 1 | c64 | `gemm_n2` | 2x2x2x1 | 114.01 | 103.12 | 0.9045 | PASS | 3 | no | 2982 (2982-2984 / 2979-2983) | EVO-X2 / 16 | 10865 |
| 1 | c64 | `gemm_n128` | 128x128x128x1 | 207322.50 | 186907.82 | 0.9015 | PASS | 3 | no | 2982 (2981-2983 / 2981-2982) | EVO-X2 / 16 | 10865 |
| 1 | c64 | `batched_inner_product` | 1x1x1024x1024 | 931390.50 | 784852.00 | 0.8427 | PASS | 3 | no | 2980 (2977-2979 / 2981-2983) | EVO-X2 / 16 | 10865 |
| 1 | f64 | `batched_inner_product` | 1x1x1024x1024 | 290270.86 | 237667.50 | 0.8188 | PASS | 3 | no | 2979 (2979-2981 / 2973-2979) | EVO-X2 / 16 | 10865 |
| 1 | c64 | `gemm_n64` | 64x64x64x1 | 29578.79 | 23636.20 | 0.7991 | PASS | 3 | no | 2980 (2975-2983 / 2980-2982) | EVO-X2 / 16 | 10865 |
| 1 | c64 | `permuted_fusable` | 64x64x1024x1 | 506689.25 | 399361.60 | 0.7882 | PASS | 3 | no | 2984 (2981-2986 / 2984-2986) | EVO-X2 / 16 | 10865 |
| 1 | c64 | `gemv_batched` | 1x160x160x37 | 993468.50 | 351997.17 | 0.3543 | PASS | 3 | no | 2979 (2979-2981 / 2977-2980) | EVO-X2 / 16 | 10865 |
| 1 | c64 | `outer_nt` | 1024x4096x1x1 | 7675840.00 | 2472503.00 | 0.3221 | PASS | 3 | no | 2979 (2980-2982 / 2976-2978) | EVO-X2 / 16 | 10865 |
| 1 | c64 | `gemv_axpy` | 268x1x64x1 | 13045.27 | 4092.82 | 0.3137 | PASS | 3 | no | 2983 (2982-2985 / 2982-2984) | EVO-X2 / 16 | 10865 |
| 1 | c64 | `gemv_dot` | 256x1x512x1 | 119843.94 | 36377.40 | 0.3035 | PASS | 3 | no | 2984 (2985-2987 / 2980-2983) | EVO-X2 / 16 | 10865 |
| 1 | f64 | `gemv_axpy` | 268x1x64x1 | 7725.13 | 2246.30 | 0.2908 | PASS | 3 | no | 2985 (2985-2987 / 2984-2988) | EVO-X2 / 16 | 10865 |
| 1 | f64 | `gemv_batched` | 1x160x160x37 | 867663.00 | 178735.27 | 0.2060 | PASS | 3 | no | 2982 (2984-2984 / 2980-2981) | EVO-X2 / 16 | 10865 |
| 1 | f64 | `gemv_dot` | 256x1x512x1 | 80163.92 | 15849.11 | 0.1977 | PASS | 3 | no | 2986 (2986-2986 / 2983-2987) | EVO-X2 / 16 | 10865 |
| 4 | c64 | `batch_gemm_many_small` | 16x16x16x4096 | 1678297.00 | 1790044.00 | 1.0666 | FAIL | 7 | yes | 2976 (2964-2978 / 2974-2979) | EVO-X2 / 16 | 10866 |
| 4 | f64 | `gemm_n64` | 64x64x64x1 | 3049.41 | 3129.42 | 1.0262 | PASS | 7 | yes | 2974 (2486-2977 / 2971-2979) | EVO-X2 / 16 | 10866 |
| 4 | f64 | `gemm_n2` | 2x2x2x1 | 125.22 | 127.63 | 1.0192 | PASS | 3 | no | 2493 (2489-2493 / 2493-2494) | EVO-X2 / 16 | 10866 |
| 4 | c64 | `gemm_n32` | 32x32x32x1 | 1953.72 | 1980.08 | 1.0135 | PASS | 3 | no | 2970 (2969-2975 / 2483-2973) | EVO-X2 / 16 | 10866 |
| 4 | f64 | `gemm_n2048` | 2048x2048x2048x1 | 50988916.00 | 51355105.00 | 1.0072 | PASS | 3 | no | 2978 (2976-2982 / 2972-2980) | EVO-X2 / 16 | 10866 |
| 4 | f64 | `permuted_nonfusable` | 64x64x1024x1 | 75973.77 | 76518.33 | 1.0072 | PASS | 3 | no | 2977 (2975-2979 / 2974-2979) | EVO-X2 / 16 | 10866 |
| 4 | f64 | `gemm_n128` | 128x128x128x1 | 14212.41 | 14265.41 | 1.0037 | PASS | 3 | no | 2972 (2970-2979 / 2486-2973) | EVO-X2 / 16 | 10866 |
| 4 | f64 | `gemm_n512` | 512x512x512x1 | 784145.33 | 786292.00 | 1.0027 | PASS | 3 | no | 2971 (2970-2975 / 2970-2975) | EVO-X2 / 16 | 10866 |
| 4 | f64 | `gemm_n32` | 32x32x32x1 | 1508.17 | 1506.49 | 0.9989 | PASS | 3 | no | 2977 (2976-2982 / 2977-2979) | EVO-X2 / 16 | 10866 |
| 4 | f64 | `network_ijkl_klmn` | 256x256x256x1 | 99961.90 | 99586.85 | 0.9962 | PASS | 3 | no | 2973 (2482-2981 / 2969-2979) | EVO-X2 / 16 | 10866 |
| 4 | f64 | `permuted_fusable` | 64x64x1024x1 | 37263.83 | 37039.22 | 0.9940 | PASS | 3 | no | 2978 (2974-2979 / 2973-2980) | EVO-X2 / 16 | 10866 |
| 4 | f64 | `inner_product` | 1x1x1048576x1 | 61063.85 | 60473.24 | 0.9903 | PASS | 3 | no | 2974 (2971-2977 / 2969-2977) | EVO-X2 / 16 | 10866 |
| 4 | c64 | `gemm_n16` | 16x16x16x1 | 1474.12 | 1455.60 | 0.9874 | PASS | 3 | no | 2492 (2490-2493 / 2490-2495) | EVO-X2 / 16 | 10866 |
| 4 | c64 | `permuted_nonfusable` | 64x64x1024x1 | 153972.85 | 151896.08 | 0.9865 | PASS | 3 | no | 2976 (2971-2982 / 2972-2978) | EVO-X2 / 16 | 10866 |
| 4 | f64 | `gemm_n16` | 16x16x16x1 | 378.10 | 371.45 | 0.9824 | PASS | 3 | no | 2491 (2491-2494 / 2484-2492) | EVO-X2 / 16 | 10866 |
| 4 | f64 | `batch_gemm_few_large` | 512x512x512x4 | 3178281.00 | 3094513.00 | 0.9736 | PASS | 3 | no | 2973 (2973-2975 / 2972-2980) | EVO-X2 / 16 | 10866 |
| 4 | c64 | `batch_gemm_few_large` | 512x512x512x4 | 13222317.00 | 12804430.00 | 0.9684 | PASS | 3 | no | 2973 (2973-2978 / 2969-2978) | EVO-X2 / 16 | 10866 |
| 4 | f64 | `batch_gemm_many_small` | 16x16x16x4096 | 292509.43 | 281392.71 | 0.9620 | PASS | 3 | no | 2973 (2973-2977 / 2970-2977) | EVO-X2 / 16 | 10866 |
| 4 | c64 | `gemm_n2` | 2x2x2x1 | 131.99 | 124.72 | 0.9449 | PASS | 3 | no | 2493 (2491-2494 / 2492-2493) | EVO-X2 / 16 | 10866 |
| 4 | c64 | `network_ijkl_klmn` | 256x256x256x1 | 401479.40 | 378430.20 | 0.9426 | PASS | 3 | no | 2974 (2974-2981 / 2972-2978) | EVO-X2 / 16 | 10866 |
| 4 | c64 | `gemm_n512` | 512x512x512x1 | 3117293.00 | 2922129.00 | 0.9374 | PASS | 3 | no | 2975 (2970-2979 / 2973-2976) | EVO-X2 / 16 | 10866 |
| 4 | c64 | `gemm_n2048` | 2048x2048x2048x1 | 214223364.00 | 190311901.00 | 0.8884 | PASS | 3 | no | 2975 (2975-2976 / 2973-2979) | EVO-X2 / 16 | 10866 |
| 4 | f64 | `outer_nt` | 1024x4096x1x1 | 654839.67 | 570192.33 | 0.8707 | PASS | 3 | no | 2976 (2974-2981 / 2975-2980) | EVO-X2 / 16 | 10866 |
| 4 | f64 | `outer_1m` | 256x512x1x1 | 17760.70 | 14781.47 | 0.8323 | PASS | 3 | no | 2975 (2969-2979 / 2973-2979) | EVO-X2 / 16 | 10866 |
| 4 | c64 | `inner_product` | 1x1x1048576x1 | 198815.80 | 163740.75 | 0.8236 | PASS | 3 | no | 2978 (2975-2979 / 2974-2981) | EVO-X2 / 16 | 10866 |
| 4 | c64 | `permuted_fusable` | 64x64x1024x1 | 154237.54 | 124320.44 | 0.8060 | PASS | 3 | no | 2974 (2970-2977 / 2973-2975) | EVO-X2 / 16 | 10866 |
| 4 | c64 | `gemm_n128` | 128x128x128x1 | 61375.06 | 47770.43 | 0.7783 | PASS | 3 | no | 2973 (2972-2980 / 2484-2979) | EVO-X2 / 16 | 10866 |
| 4 | c64 | `outer_1m` | 256x512x1x1 | 35963.34 | 23484.80 | 0.6530 | PASS | 3 | no | 2975 (2974-2976 / 2974-2985) | EVO-X2 / 16 | 10866 |
| 4 | c64 | `gemm_n64` | 64x64x64x1 | 16396.66 | 7827.62 | 0.4774 | PASS | 3 | no | 2974 (2968-2976 / 2973-2980) | EVO-X2 / 16 | 10866 |
| 4 | c64 | `outer_nt` | 1024x4096x1x1 | 2198011.00 | 1045147.50 | 0.4755 | PASS | 3 | no | 2977 (2969-2977 / 2977-2979) | EVO-X2 / 16 | 10866 |
| 4 | c64 | `gemv_batched` | 1x160x160x37 | 310593.67 | 103253.11 | 0.3324 | PASS | 3 | no | 2977 (2977-2980 / 2972-2977) | EVO-X2 / 16 | 10866 |
| 4 | f64 | `gemv_axpy` | 268x1x64x1 | 7778.35 | 2302.10 | 0.2960 | PASS | 3 | no | 2493 (2000-2492 / 2494-2497) | EVO-X2 / 16 | 10866 |
| 4 | c64 | `batched_inner_product` | 1x1x1024x1024 | 910491.50 | 217057.67 | 0.2384 | PASS | 3 | no | 2731 (2493-2494 / 2969-2977) | EVO-X2 / 16 | 10866 |
| 4 | f64 | `batched_inner_product` | 1x1x1024x1024 | 294546.43 | 68287.86 | 0.2318 | PASS | 3 | no | 2730 (2491-2492 / 2969-2977) | EVO-X2 / 16 | 10866 |
| 4 | c64 | `gemv_dot` | 256x1x512x1 | 44456.00 | 9160.31 | 0.2061 | PASS | 3 | no | 2976 (2973-2976 / 2973-2977) | EVO-X2 / 16 | 10866 |
| 4 | f64 | `gemv_batched` | 1x160x160x37 | 242297.50 | 49351.45 | 0.2037 | PASS | 3 | no | 2974 (2973-2975 / 2970-2977) | EVO-X2 / 16 | 10866 |
| 4 | c64 | `gemv_axpy` | 268x1x64x1 | 13306.88 | 2584.29 | 0.1942 | PASS | 3 | no | 2975 (2975-2978 / 2975-2976) | EVO-X2 / 16 | 10866 |
| 4 | f64 | `gemv_dot` | 256x1x512x1 | 30433.67 | 5175.04 | 0.1700 | PASS | 3 | no | 2973 (2972-2977 / 2973-2977) | EVO-X2 / 16 | 10866 |
| 8 | f64 | `outer_nt` | 1024x4096x1x1 | 297934.86 | 477227.50 | 1.6018 | FAIL | 7 | yes | 2968 (2953-2979 / 2480-2973) | EVO-X2 / 16 | 10867 |
| 8 | f64 | `gemm_n2` | 2x2x2x1 | 155.96 | 159.99 | 1.0258 | PASS | 3 | no | 2491 (2000-2494 / 2000-2495) | EVO-X2 / 16 | 10867 |
| 8 | f64 | `gemm_n128` | 128x128x128x1 | 8442.75 | 8486.91 | 1.0052 | PASS | 3 | no | 2969 (2480-2978 / 2968-2975) | EVO-X2 / 16 | 10867 |
| 8 | f64 | `gemm_n32` | 32x32x32x1 | 1564.97 | 1571.43 | 1.0041 | PASS | 3 | no | 2968 (2973-2984 / 2488-2963) | EVO-X2 / 16 | 10867 |
| 8 | f64 | `gemm_n64` | 64x64x64x1 | 3182.61 | 3185.20 | 1.0008 | PASS | 3 | no | 2726 (2486-2979 / 2481-2966) | EVO-X2 / 16 | 10867 |
| 8 | f64 | `batch_gemm_few_large` | 512x512x512x4 | 1673828.00 | 1674928.00 | 1.0007 | PASS | 3 | no | 2963 (2956-2970 / 2960-2970) | EVO-X2 / 16 | 10867 |
| 8 | f64 | `gemm_n2048` | 2048x2048x2048x1 | 25829692.00 | 25825332.00 | 0.9998 | PASS | 3 | no | 2971 (2969-2976 / 2968-2977) | EVO-X2 / 16 | 10867 |
| 8 | f64 | `gemm_n512` | 512x512x512x1 | 416297.00 | 416091.00 | 0.9995 | PASS | 3 | no | 2967 (2962-2975 / 2963-2970) | EVO-X2 / 16 | 10867 |
| 8 | f64 | `network_ijkl_klmn` | 256x256x256x1 | 52427.58 | 52323.63 | 0.9980 | PASS | 3 | no | 2963 (2948-2970 / 2957-2972) | EVO-X2 / 16 | 10867 |
| 8 | c64 | `gemm_n16` | 16x16x16x1 | 1503.20 | 1498.07 | 0.9966 | PASS | 3 | no | 2243 (2000-2489 / 2000-2487) | EVO-X2 / 16 | 10867 |
| 8 | f64 | `permuted_fusable` | 64x64x1024x1 | 24106.95 | 23998.89 | 0.9955 | PASS | 3 | no | 2958 (2957-2959 / 2482-2965) | EVO-X2 / 16 | 10867 |
| 8 | c64 | `batch_gemm_many_small` | 16x16x16x4096 | 822044.50 | 816994.50 | 0.9939 | PASS | 3 | no | 2974 (2972-2979 / 2971-2979) | EVO-X2 / 16 | 10867 |
| 8 | c64 | `permuted_nonfusable` | 64x64x1024x1 | 104102.00 | 103047.32 | 0.9899 | PASS | 3 | no | 2958 (2953-2960 / 2954-2963) | EVO-X2 / 16 | 10867 |
| 8 | f64 | `gemm_n16` | 16x16x16x1 | 410.38 | 402.83 | 0.9816 | PASS | 3 | no | 2491 (2000-2494 / 2491-2493) | EVO-X2 / 16 | 10867 |
| 8 | c64 | `gemm_n32` | 32x32x32x1 | 2173.37 | 2129.75 | 0.9799 | PASS | 3 | no | 2725 (2482-2978 / 2483-2980) | EVO-X2 / 16 | 10867 |
| 8 | f64 | `batch_gemm_many_small` | 16x16x16x4096 | 146248.29 | 142312.71 | 0.9731 | PASS | 3 | no | 2969 (2960-2970 / 2969-2971) | EVO-X2 / 16 | 10867 |
| 8 | f64 | `inner_product` | 1x1x1048576x1 | 29552.91 | 28452.97 | 0.9628 | PASS | 3 | no | 2966 (2966-2972 / 2961-2968) | EVO-X2 / 16 | 10867 |
| 8 | f64 | `permuted_nonfusable` | 64x64x1024x1 | 53314.00 | 50769.18 | 0.9523 | PASS | 3 | no | 2969 (2961-2970 / 2963-2973) | EVO-X2 / 16 | 10867 |
| 8 | c64 | `gemm_n2` | 2x2x2x1 | 166.24 | 157.77 | 0.9490 | PASS | 3 | no | 2491 (2000-2495 / 2490-2495) | EVO-X2 / 16 | 10867 |
| 8 | c64 | `gemm_n512` | 512x512x512x1 | 1584590.00 | 1497973.00 | 0.9453 | PASS | 3 | no | 2972 (2964-2975 / 2972-2974) | EVO-X2 / 16 | 10867 |
| 8 | c64 | `network_ijkl_klmn` | 256x256x256x1 | 212166.67 | 198307.80 | 0.9347 | PASS | 3 | no | 2960 (2958-2961 / 2957-2966) | EVO-X2 / 16 | 10867 |
| 8 | c64 | `batch_gemm_few_large` | 512x512x512x4 | 6719660.00 | 6241795.00 | 0.9289 | PASS | 3 | no | 2973 (2968-2977 / 2972-2983) | EVO-X2 / 16 | 10867 |
| 8 | c64 | `outer_nt` | 1024x4096x1x1 | 1171168.00 | 1050611.50 | 0.8971 | PASS | 3 | no | 2971 (2964-2976 / 2970-2977) | EVO-X2 / 16 | 10867 |
| 8 | c64 | `gemm_n2048` | 2048x2048x2048x1 | 112327186.00 | 95762775.00 | 0.8525 | PASS | 3 | no | 2968 (2966-2968 / 2969-2971) | EVO-X2 / 16 | 10867 |
| 8 | c64 | `inner_product` | 1x1x1048576x1 | 102115.30 | 85458.17 | 0.8369 | PASS | 3 | no | 2970 (2969-2981 / 2965-2976) | EVO-X2 / 16 | 10867 |
| 8 | c64 | `permuted_fusable` | 64x64x1024x1 | 104707.79 | 74186.19 | 0.7085 | PASS | 3 | no | 2962 (2959-2961 / 2963-2966) | EVO-X2 / 16 | 10867 |
| 8 | c64 | `gemm_n128` | 128x128x128x1 | 40001.96 | 24989.96 | 0.6247 | PASS | 3 | no | 2968 (2963-2969 / 2478-2979) | EVO-X2 / 16 | 10867 |
| 8 | c64 | `outer_1m` | 256x512x1x1 | 20098.36 | 12020.30 | 0.5981 | PASS | 3 | no | 2961 (2960-2966 / 2954-2962) | EVO-X2 / 16 | 10867 |
| 8 | f64 | `outer_1m` | 256x512x1x1 | 15958.53 | 8017.37 | 0.5024 | PASS | 3 | no | 2965 (2482-2970 / 2964-2966) | EVO-X2 / 16 | 10867 |
| 8 | c64 | `gemm_n64` | 64x64x64x1 | 14546.24 | 4765.20 | 0.3276 | PASS | 3 | no | 2970 (2967-2972 / 2481-2975) | EVO-X2 / 16 | 10867 |
| 8 | f64 | `gemv_axpy` | 268x1x64x1 | 7851.30 | 2300.22 | 0.2930 | PASS | 3 | no | 2484 (2473-2485 / 2481-2488) | EVO-X2 / 16 | 10867 |
| 8 | f64 | `gemv_batched` | 1x160x160x37 | 121111.25 | 25082.84 | 0.2071 | PASS | 3 | no | 2969 (2966-2970 / 2964-2972) | EVO-X2 / 16 | 10867 |
| 8 | f64 | `batched_inner_product` | 1x1x1024x1024 | 292229.43 | 57237.63 | 0.1959 | PASS | 3 | no | 2723 (2477-2486 / 2961-2970) | EVO-X2 / 16 | 10867 |
| 8 | c64 | `gemv_dot` | 256x1x512x1 | 35673.36 | 5989.21 | 0.1679 | PASS | 3 | no | 2965 (2953-2973 / 2958-2965) | EVO-X2 / 16 | 10867 |
| 8 | c64 | `gemv_batched` | 1x160x160x37 | 309852.00 | 50404.93 | 0.1627 | PASS | 3 | no | 2963 (2961-2970 / 2961-2966) | EVO-X2 / 16 | 10867 |
| 8 | c64 | `gemv_axpy` | 268x1x64x1 | 14640.74 | 2294.05 | 0.1567 | PASS | 3 | no | 2959 (2959-2970 / 2480-2960) | EVO-X2 / 16 | 10867 |
| 8 | f64 | `gemv_dot` | 256x1x512x1 | 28457.23 | 4005.72 | 0.1408 | PASS | 3 | no | 2962 (2952-2969 / 2954-2963) | EVO-X2 / 16 | 10867 |
| 8 | c64 | `batched_inner_product` | 1x1x1024x1024 | 901706.50 | 124256.06 | 0.1378 | PASS | 3 | no | 2971 (2487-2971 / 2972-2976) | EVO-X2 / 16 | 10867 |
