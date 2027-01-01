# p419.1 tcontract gate: v0.23.0 vs release/tcontract-0.24.0-p1118.15

## Gate status: NOT PASSED

The 3% per-cell regression gate is **not passed**. Four cells exceed the 1.03
threshold after repetition to 7 rounds per side:

- **8T `c64` `permuted_fusable`**: after/before = **1.4593** (1.46) — 105369.63 ns -> 153770.69 ns (job 10744)
- **8T `c64` `gemm_n64`**: after/before = **1.1118** (1.11) — 14489.40 ns -> 16110.00 ns (job 10744)
- **8T `f64` `permuted_nonfusable`**: after/before = **1.4268** (1.43) — 52627.58 ns -> 75086.56 ns (short partial, job 10726)
- **4T `c64` `batch_gemm_many_small`**: after/before = **1.0378** (1.04) — 1660058.00 ns -> 1722806.00 ns (short partial, job 10726)

The wide 1T and wide 4T parts pass all 16 cells each. The wide 8T part
completed all 16/16 cells; its job exited with rc=2 solely because the gate
failed on `permuted_fusable` c64 and `gemm_n64` c64. The earlier short-part job
(10726) timed out at 12:26 after 35/36 cells, with the `permuted_nonfusable`
f64 8T failure already recorded; the partial file was kept.

## Revisions

- **BEFORE**: tcontract-rs `v0.23.0` release commit
  `c773b3c0640d2c68795740dc1cef9bb4ea9dee32` (tcontract 0.23.0; binary
  sha256 `d544a3d00029d6f654a59bccaec5604346c9755599a9dbcf981d9722bda1d491`)
- **AFTER**: `3f389d28574d55015737bc3554ed86c3dddde0f1`, branch
  `release/tcontract-0.24.0-p1118.15` (tcontract 0.24.0; binary sha256
  `441cc166477c59f0db3b9597d286f4bad3091ee0178eb3c17572e95e33e8ca87`)

Both revisions were built in job 10725 on EVO-X2 with rustc 1.100.0 / cargo
1.100.0 (see `build-meta.env` and `logs/slurm-10725.out`).

## Jobs and coverage

Host: EVO-X2 (Ryzen AI MAX+ 395), nproc 16, boost off, max_freq 3000000,
governor performance. Measurements were pinned by `pinned.sh`; the observer ran
on CPUs 8-15. Observed clock values per cell are in the table (MHz median and
before/after min-max; cells range roughly 2000-2989 MHz).

| job | part | state | exit | coverage |
| ---: | --- | --- | --- | --- |
| 10725 | build | COMPLETED | 0:0 | both revisions |
| 10726 | short (1T/4T/8T) | TIMEOUT at 12:26 | 0:0 | 35/36 cells (missing 8T c64 `permuted_nonfusable`) |
| 10727 | wide-t1 (old chain) | CANCELLED | 0:0 | replaced after 10726 timeout |
| 10728 | wide-t4 (old chain) | CANCELLED | 0:0 | replaced after 10726 timeout |
| 10729 | wide-t8 (old chain) | CANCELLED | 0:0 | replaced after 10726 timeout |
| 10742 | wide-t1 | COMPLETED | 0:0 | 16/16 cells, gate passed |
| 10743 | wide-t4 | COMPLETED | 0:0 | 16/16 cells, gate passed |
| 10744 | wide-t8 | FAILED (gate) | 2:0 | 16/16 cells, gate failed (2 cells) |

The short part is a partial run: `results/short-partial-job10726.csv` has 235 raw
rows covering 35 complete cells (the 36th, 8T c64 `permuted_nonfusable`, has only
one side recorded). The wide parts are complete: `results/wide-t1-job10742.csv`
(96 rows, 16 cells), `results/wide-t4-job10743.csv` (96 rows, 16 cells), and
`results/wide-t8-job10744.csv` (112 rows, 16 cells; two cells repeated to 7
rounds per side). Harvested together: 539 raw rows, 83 complete cells.

## Method

Each cell compares the median `median_ns` of the BEFORE and AFTER binaries, with
3 rounds per side normally and 7 rounds per side when the first ratio exceeds
1.03. A cell passes when `after / before <= 1.03`. The harvest was produced by
the campaign's `scripts/harvest.py --out-prefix harvest` over
`results/*-job*.csv`. Raw per-round rows are in `results/`; the harvested
per-cell rows are in `harvest-rows.csv`; the full table is below and in
`harvest-table.md`. Sanitized job/guard logs are in `logs/` (paths and user
names removed; no binaries).

## Full table

BEFORE v0.23.0: `c773b3c0640d2c68795740dc1cef9bb4ea9dee32`
AFTER release/tcontract-0.24.0-p1118.15: `3f389d28574d55015737bc3554ed86c3dddde0f1`

| T | dtype | case | m x n x k x batch | before ns | after ns | after/before | gate | rounds | repeated | MHz med (before min-max / after min-max) | host / nproc | jobs |
| ---: | --- | --- | --- | ---: | ---: | ---: | --- | ---: | --- | --- | --- | --- |
| 1 | c64 | `batch_gemm_few_large` | 512x512x512x4 | 51436947.00 | 51361820.00 | 0.9985 | PASS | 3 | no | 2974 (2969-2977 / 2973-2982) | EVO-X2 / 16 | 10742 |
| 1 | c64 | `batch_gemm_many_small` | 16x16x16x4096 | 6462628.00 | 6451598.00 | 0.9983 | PASS | 7 | yes | 2976 (2974-2978 / 2974-2978) | EVO-X2 / 16 | 10726 |
| 1 | c64 | `batched_inner_product` | 1x1x1024x1024 | 884887.50 | 780912.33 | 0.8825 | PASS | 3 | no | 2972 (2972-2972 / 2971-2975) | EVO-X2 / 16 | 10726 |
| 1 | c64 | `gemm_n128` | 128x128x128x1 | 208343.40 | 208762.40 | 1.0020 | PASS | 3 | no | 2985 (2983-2989 / 2981-2986) | EVO-X2 / 16 | 10742 |
| 1 | c64 | `gemm_n16` | 16x16x16x1 | 1444.60 | 1409.62 | 0.9758 | PASS | 3 | no | 2988 (2985-2989 / 2988-2989) | EVO-X2 / 16 | 10742 |
| 1 | c64 | `gemm_n2` | 2x2x2x1 | 103.09 | 102.75 | 0.9967 | PASS | 3 | no | 2981 (2980-2982 / 2981-2982) | EVO-X2 / 16 | 10726 |
| 1 | c64 | `gemm_n2048` | 2048x2048x2048x1 | 844853114.00 | 842522247.00 | 0.9972 | PASS | 3 | no | 2973 (2972-2973 / 2974-2975) | EVO-X2 / 16 | 10742 |
| 1 | c64 | `gemm_n32` | 32x32x32x1 | 3386.80 | 3365.67 | 0.9938 | PASS | 3 | no | 2980 (2980-2980 / 2974-2981) | EVO-X2 / 16 | 10726 |
| 1 | c64 | `gemm_n512` | 512x512x512x1 | 12223861.00 | 12226299.00 | 1.0002 | PASS | 3 | no | 2985 (2983-2985 / 2985-2986) | EVO-X2 / 16 | 10742 |
| 1 | c64 | `gemm_n64` | 64x64x64x1 | 29055.75 | 29018.79 | 0.9987 | PASS | 3 | no | 2986 (2985-2987 / 2984-2987) | EVO-X2 / 16 | 10742 |
| 1 | c64 | `inner_product` | 1x1x1048576x1 | 697821.67 | 605521.00 | 0.8677 | PASS | 3 | no | 2973 (2972-2973 / 2973-2975) | EVO-X2 / 16 | 10726 |
| 1 | c64 | `network_ijkl_klmn` | 256x256x256x1 | 1538762.00 | 1538862.00 | 1.0001 | PASS | 3 | no | 2980 (2978-2981 / 2979-2987) | EVO-X2 / 16 | 10742 |
| 1 | c64 | `permuted_fusable` | 64x64x1024x1 | 505804.25 | 507394.25 | 1.0031 | PASS | 3 | no | 2980 (2980-2981 / 2977-2980) | EVO-X2 / 16 | 10742 |
| 1 | c64 | `permuted_nonfusable` | 64x64x1024x1 | 491517.25 | 492894.75 | 1.0028 | PASS | 3 | no | 2973 (2973-2976 / 2970-2973) | EVO-X2 / 16 | 10726 |
| 1 | f64 | `batch_gemm_few_large` | 512x512x512x4 | 11943198.00 | 12150841.00 | 1.0174 | PASS | 3 | no | 2979 (2970-2984 / 2976-2982) | EVO-X2 / 16 | 10742 |
| 1 | f64 | `batch_gemm_many_small` | 16x16x16x4096 | 1113545.00 | 1079591.00 | 0.9695 | PASS | 3 | no | 2977 (2977-2978 / 2976-2977) | EVO-X2 / 16 | 10726 |
| 1 | f64 | `batched_inner_product` | 1x1x1024x1024 | 278938.43 | 238086.25 | 0.8535 | PASS | 3 | no | 2972 (2971-2972 / 2971-2973) | EVO-X2 / 16 | 10726 |
| 1 | f64 | `gemm_n128` | 128x128x128x1 | 47856.81 | 47737.05 | 0.9975 | PASS | 3 | no | 2985 (2983-2985 / 2985-2986) | EVO-X2 / 16 | 10742 |
| 1 | f64 | `gemm_n16` | 16x16x16x1 | 343.44 | 328.76 | 0.9573 | PASS | 3 | no | 2988 (2988-2990 / 2987-2988) | EVO-X2 / 16 | 10742 |
| 1 | f64 | `gemm_n2` | 2x2x2x1 | 97.04 | 93.63 | 0.9649 | PASS | 3 | no | 2983 (2978-2984 / 2983-2986) | EVO-X2 / 16 | 10726 |
| 1 | f64 | `gemm_n2048` | 2048x2048x2048x1 | 199249565.00 | 201807356.00 | 1.0128 | PASS | 3 | no | 2979 (2979-2982 / 2973-2980) | EVO-X2 / 16 | 10742 |
| 1 | f64 | `gemm_n32` | 32x32x32x1 | 1062.14 | 1047.30 | 0.9860 | PASS | 3 | no | 2980 (2978-2980 / 2979-2982) | EVO-X2 / 16 | 10726 |
| 1 | f64 | `gemm_n512` | 512x512x512x1 | 2959857.00 | 2960446.00 | 1.0002 | PASS | 3 | no | 2983 (2983-2984 / 2976-2985) | EVO-X2 / 16 | 10742 |
| 1 | f64 | `gemm_n64` | 64x64x64x1 | 6310.34 | 6282.70 | 0.9956 | PASS | 3 | no | 2984 (2984-2987 / 2984-2984) | EVO-X2 / 16 | 10742 |
| 1 | f64 | `inner_product` | 1x1x1048576x1 | 187111.45 | 186933.27 | 0.9990 | PASS | 3 | no | 2972 (2972-2973 / 2972-2973) | EVO-X2 / 16 | 10726 |
| 1 | f64 | `network_ijkl_klmn` | 256x256x256x1 | 383250.00 | 379710.20 | 0.9908 | PASS | 3 | no | 2980 (2976-2983 / 2978-2985) | EVO-X2 / 16 | 10742 |
| 1 | f64 | `permuted_fusable` | 64x64x1024x1 | 148412.23 | 145132.64 | 0.9779 | PASS | 3 | no | 2978 (2975-2985 / 2977-2979) | EVO-X2 / 16 | 10742 |
| 1 | f64 | `permuted_nonfusable` | 64x64x1024x1 | 144933.36 | 144098.36 | 0.9942 | PASS | 3 | no | 2977 (2976-2977 / 2972-2977) | EVO-X2 / 16 | 10726 |
| 4 | c64 | `batch_gemm_few_large` | 512x512x512x4 | 13263507.00 | 13227157.00 | 0.9973 | PASS | 3 | no | 2968 (2970-2973 / 2964-2967) | EVO-X2 / 16 | 10743 |
| 4 | c64 | `batch_gemm_many_small` | 16x16x16x4096 | 1660058.00 | 1722806.00 | 1.0378 | FAIL | 7 | yes | 2971 (2968-2976 / 2965-2972) | EVO-X2 / 16 | 10726 |
| 4 | c64 | `batched_inner_product` | 1x1x1024x1024 | 971975.00 | 219403.11 | 0.2257 | PASS | 3 | no | 2729 (2487-2488 / 2970-2974) | EVO-X2 / 16 | 10726 |
| 4 | c64 | `gemm_n128` | 128x128x128x1 | 61887.44 | 60164.79 | 0.9722 | PASS | 3 | no | 2976 (2975-2979 / 2479-2979) | EVO-X2 / 16 | 10743 |
| 4 | c64 | `gemm_n16` | 16x16x16x1 | 1466.25 | 1436.49 | 0.9797 | PASS | 3 | no | 2493 (2000-2496 / 2000-2494) | EVO-X2 / 16 | 10743 |
| 4 | c64 | `gemm_n2` | 2x2x2x1 | 125.67 | 122.27 | 0.9729 | PASS | 3 | no | 2491 (2000-2491 / 2491-2975) | EVO-X2 / 16 | 10726 |
| 4 | c64 | `gemm_n2048` | 2048x2048x2048x1 | 216210263.00 | 214417368.00 | 0.9917 | PASS | 3 | no | 2966 (2964-2976 / 2479-2967) | EVO-X2 / 16 | 10743 |
| 4 | c64 | `gemm_n32` | 32x32x32x1 | 1994.55 | 1930.53 | 0.9679 | PASS | 3 | no | 2975 (2974-2977 / 2970-2980) | EVO-X2 / 16 | 10726 |
| 4 | c64 | `gemm_n512` | 512x512x512x1 | 3131505.00 | 3136024.00 | 1.0014 | PASS | 3 | no | 2973 (2973-2979 / 2971-2973) | EVO-X2 / 16 | 10743 |
| 4 | c64 | `gemm_n64` | 64x64x64x1 | 16146.54 | 14840.05 | 0.9191 | PASS | 3 | no | 2975 (2972-2980 / 2974-2976) | EVO-X2 / 16 | 10743 |
| 4 | c64 | `inner_product` | 1x1x1048576x1 | 198367.80 | 166898.17 | 0.8414 | PASS | 3 | no | 2974 (2974-2976 / 2967-2977) | EVO-X2 / 16 | 10726 |
| 4 | c64 | `network_ijkl_klmn` | 256x256x256x1 | 399747.60 | 400843.40 | 1.0027 | PASS | 3 | no | 2973 (2973-2975 / 2963-2977) | EVO-X2 / 16 | 10743 |
| 4 | c64 | `permuted_fusable` | 64x64x1024x1 | 155947.00 | 155379.00 | 0.9964 | PASS | 3 | no | 2969 (2965-2974 / 2968-2974) | EVO-X2 / 16 | 10743 |
| 4 | c64 | `permuted_nonfusable` | 64x64x1024x1 | 152938.31 | 153948.31 | 1.0066 | PASS | 3 | no | 2974 (2974-2976 / 2967-2976) | EVO-X2 / 16 | 10726 |
| 4 | f64 | `batch_gemm_few_large` | 512x512x512x4 | 3176231.00 | 3173682.00 | 0.9992 | PASS | 3 | no | 2964 (2963-2971 / 2962-2973) | EVO-X2 / 16 | 10743 |
| 4 | f64 | `batch_gemm_many_small` | 16x16x16x4096 | 295519.29 | 283804.00 | 0.9604 | PASS | 3 | no | 2970 (2961-2973 / 2969-2973) | EVO-X2 / 16 | 10726 |
| 4 | f64 | `batched_inner_product` | 1x1x1024x1024 | 314821.83 | 63771.87 | 0.2026 | PASS | 3 | no | 2726 (2483-2486 / 2967-2975) | EVO-X2 / 16 | 10726 |
| 4 | f64 | `gemm_n128` | 128x128x128x1 | 14238.20 | 14287.33 | 1.0035 | PASS | 3 | no | 2978 (2974-2978 / 2978-2980) | EVO-X2 / 16 | 10743 |
| 4 | f64 | `gemm_n16` | 16x16x16x1 | 372.29 | 356.87 | 0.9586 | PASS | 3 | no | 2494 (2000-2496 / 2493-2495) | EVO-X2 / 16 | 10743 |
| 4 | f64 | `gemm_n2` | 2x2x2x1 | 119.60 | 118.25 | 0.9887 | PASS | 3 | no | 2490 (2489-2490 / 2489-2491) | EVO-X2 / 16 | 10726 |
| 4 | f64 | `gemm_n2048` | 2048x2048x2048x1 | 50920395.00 | 51202043.00 | 1.0055 | PASS | 3 | no | 2975 (2972-2976 / 2973-2981) | EVO-X2 / 16 | 10743 |
| 4 | f64 | `gemm_n32` | 32x32x32x1 | 1500.12 | 1524.84 | 1.0165 | PASS | 3 | no | 2975 (2974-2977 / 2962-2977) | EVO-X2 / 16 | 10726 |
| 4 | f64 | `gemm_n512` | 512x512x512x1 | 782686.00 | 785053.00 | 1.0030 | PASS | 3 | no | 2975 (2975-2976 / 2973-2983) | EVO-X2 / 16 | 10743 |
| 4 | f64 | `gemm_n64` | 64x64x64x1 | 2886.74 | 2835.96 | 0.9824 | PASS | 3 | no | 2975 (2972-2983 / 2483-2979) | EVO-X2 / 16 | 10743 |
| 4 | f64 | `inner_product` | 1x1x1048576x1 | 61566.19 | 60631.15 | 0.9848 | PASS | 3 | no | 2970 (2970-2976 / 2968-2972) | EVO-X2 / 16 | 10726 |
| 4 | f64 | `network_ijkl_klmn` | 256x256x256x1 | 98897.40 | 98652.90 | 0.9975 | PASS | 3 | no | 2969 (2963-2983 / 2965-2974) | EVO-X2 / 16 | 10743 |
| 4 | f64 | `permuted_fusable` | 64x64x1024x1 | 37187.17 | 37358.65 | 1.0046 | PASS | 3 | no | 2967 (2966-2975 / 2481-2975) | EVO-X2 / 16 | 10743 |
| 4 | f64 | `permuted_nonfusable` | 64x64x1024x1 | 74141.25 | 72572.39 | 0.9788 | PASS | 3 | no | 2976 (2969-2979 / 2976-2978) | EVO-X2 / 16 | 10726 |
| 8 | c64 | `batch_gemm_few_large` | 512x512x512x4 | 6712086.00 | 6719062.00 | 1.0010 | PASS | 3 | no | 2970 (2969-2972 / 2969-2975) | EVO-X2 / 16 | 10744 |
| 8 | c64 | `batch_gemm_many_small` | 16x16x16x4096 | 818364.50 | 822319.50 | 1.0048 | PASS | 3 | no | 2970 (2968-2972 / 2969-2976) | EVO-X2 / 16 | 10726 |
| 8 | c64 | `batched_inner_product` | 1x1x1024x1024 | 947005.50 | 145359.71 | 0.1535 | PASS | 3 | no | 2727 (2484-2489 / 2966-2968) | EVO-X2 / 16 | 10726 |
| 8 | c64 | `gemm_n128` | 128x128x128x1 | 39567.61 | 36704.06 | 0.9276 | PASS | 3 | no | 2969 (2487-2970 / 2969-2975) | EVO-X2 / 16 | 10744 |
| 8 | c64 | `gemm_n16` | 16x16x16x1 | 1487.99 | 1479.02 | 0.9940 | PASS | 3 | no | 2492 (2482-2495 / 2490-2496) | EVO-X2 / 16 | 10744 |
| 8 | c64 | `gemm_n2` | 2x2x2x1 | 157.40 | 152.90 | 0.9714 | PASS | 3 | no | 2483 (2000-2485 / 2000-2495) | EVO-X2 / 16 | 10726 |
| 8 | c64 | `gemm_n2048` | 2048x2048x2048x1 | 112715145.00 | 112897579.00 | 1.0016 | PASS | 3 | no | 2481 (2478-2974 / 2480-2483) | EVO-X2 / 16 | 10744 |
| 8 | c64 | `gemm_n32` | 32x32x32x1 | 2163.42 | 2161.96 | 0.9993 | PASS | 3 | no | 2976 (2968-2980 / 2485-2982) | EVO-X2 / 16 | 10726 |
| 8 | c64 | `gemm_n512` | 512x512x512x1 | 1580103.00 | 1580683.00 | 1.0004 | PASS | 3 | no | 2967 (2956-2968 / 2964-2973) | EVO-X2 / 16 | 10744 |
| 8 | c64 | `gemm_n64` | 64x64x64x1 | 14489.40 | 16110.00 | 1.1118 | FAIL | 7 | yes | 2969 (2485-2976 / 2481-2979) | EVO-X2 / 16 | 10744 |
| 8 | c64 | `inner_product` | 1x1x1048576x1 | 102550.47 | 85689.96 | 0.8356 | PASS | 3 | no | 2977 (2976-2983 / 2967-2979) | EVO-X2 / 16 | 10726 |
| 8 | c64 | `network_ijkl_klmn` | 256x256x256x1 | 211078.00 | 209294.50 | 0.9916 | PASS | 3 | no | 2964 (2957-2965 / 2963-2973) | EVO-X2 / 16 | 10744 |
| 8 | c64 | `permuted_fusable` | 64x64x1024x1 | 105369.63 | 153770.69 | 1.4593 | FAIL | 7 | yes | 2959 (2955-2966 / 2952-2963) | EVO-X2 / 16 | 10744 |
| 8 | f64 | `batch_gemm_few_large` | 512x512x512x4 | 1688548.00 | 1681278.00 | 0.9957 | PASS | 3 | no | 2965 (2960-2972 / 2962-2969) | EVO-X2 / 16 | 10744 |
| 8 | f64 | `batch_gemm_many_small` | 16x16x16x4096 | 146656.14 | 142424.86 | 0.9711 | PASS | 3 | no | 2968 (2959-2969 / 2968-2969) | EVO-X2 / 16 | 10726 |
| 8 | f64 | `batched_inner_product` | 1x1x1024x1024 | 308150.33 | 56403.22 | 0.1830 | PASS | 3 | no | 2723 (2484-2485 / 2961-2966) | EVO-X2 / 16 | 10726 |
| 8 | f64 | `gemm_n128` | 128x128x128x1 | 8516.61 | 8495.62 | 0.9975 | PASS | 3 | no | 2968 (2482-2976 / 2483-2977) | EVO-X2 / 16 | 10744 |
| 8 | f64 | `gemm_n16` | 16x16x16x1 | 401.89 | 388.98 | 0.9679 | PASS | 3 | no | 2479 (2476-2495 / 2478-2479) | EVO-X2 / 16 | 10744 |
| 8 | f64 | `gemm_n2` | 2x2x2x1 | 150.75 | 148.38 | 0.9843 | PASS | 3 | no | 2486 (2000-2492 / 2486-2486) | EVO-X2 / 16 | 10726 |
| 8 | f64 | `gemm_n2048` | 2048x2048x2048x1 | 25734760.00 | 25746179.00 | 1.0004 | PASS | 3 | no | 2969 (2967-2978 / 2968-2970) | EVO-X2 / 16 | 10744 |
| 8 | f64 | `gemm_n32` | 32x32x32x1 | 1576.78 | 1597.50 | 1.0131 | PASS | 3 | no | 2973 (2482-2975 / 2972-2977) | EVO-X2 / 16 | 10726 |
| 8 | f64 | `gemm_n512` | 512x512x512x1 | 416529.00 | 416445.00 | 0.9998 | PASS | 3 | no | 2961 (2958-2963 / 2958-2965) | EVO-X2 / 16 | 10744 |
| 8 | f64 | `gemm_n64` | 64x64x64x1 | 3223.65 | 3240.82 | 1.0053 | PASS | 3 | no | 2730 (2485-2981 / 2485-2983) | EVO-X2 / 16 | 10744 |
| 8 | f64 | `inner_product` | 1x1x1048576x1 | 29436.74 | 28435.97 | 0.9660 | PASS | 3 | no | 2968 (2961-2968 / 2964-2973) | EVO-X2 / 16 | 10726 |
| 8 | f64 | `network_ijkl_klmn` | 256x256x256x1 | 52467.47 | 52369.97 | 0.9981 | PASS | 3 | no | 2963 (2956-2968 / 2962-2970) | EVO-X2 / 16 | 10744 |
| 8 | f64 | `permuted_fusable` | 64x64x1024x1 | 24068.70 | 23901.80 | 0.9931 | PASS | 3 | no | 2957 (2952-2958 / 2482-2965) | EVO-X2 / 16 | 10744 |
| 8 | f64 | `permuted_nonfusable` | 64x64x1024x1 | 52627.58 | 75086.56 | 1.4268 | FAIL | 7 | yes | 2963 (2957-2972 / 2958-2971) | EVO-X2 / 16 | 10726 |
