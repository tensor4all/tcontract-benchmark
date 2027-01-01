# p429.2 tcontract gate: tcontract-rs#305+#306 together vs v0.23.0 (EVO-X2, 1/4/8T)

Focused gate for tcontract-rs#305+#306 together on EVO-X2: 4 cells x 1T/4T/8T
(12 cells), BEFORE `v0.23.0` vs AFTER `#305+#306` merged, with BEFORE base
`3f389d28`, `#306` alone, and `#305` alone measured in the same run.

This directory keeps the requested slug `c7f1c556`; the measured #305 checkout is
the later branch head `91900851` which contains `c7f1c556`.

## Revisions

- **BEFORE v0.23.0**: `c773b3c0640d2c68795740dc1cef9bb4ea9dee32`
  (tcontract 0.23.0; binary sha256
  `bedb2781b0add3fd55767e0cf1b598bf03e1983389cf42c6ac134b14c4c02aa7`)
- **BEFORE base main 3f389d28** (labelled): `3f389d28574d55015737bc3554ed86c3dddde0f1`
  (binary sha256
  `6a4195116aa379a4e0a8bcf80d6487204a70fac17bbd6a9faabe4f2ea88def77`)
- **AFTER #306 alone**: `6daed2cccb760ef5721d4aada5460c574235e652`
  (tcontract-rs#306 branch head; contains
  `32020cbf`; binary sha256
  `b878210c4c4ca67aa993a41dd229cd85ffc3555910ede9be96585050fc714d6b`)
- **AFTER #305 alone**: `91900851b378ccd5635c2d14409cdb9608b2bb5f`
  (tcontract-rs#305 branch head; contains
  `c7f1c556`; binary sha256
  `ce80ab45b87109f16ba5886df824f8a8baf9ec2c794c9b07250296fc3c352de8`)
- **AFTER #305+#306 merged**: `f38e60f263a3b3f630bd04ea110b02fe5fe81bc5`
  (local merge commit with parents `91900851` and `6daed2cc`, tree
  `f3af8d21fba2120f9c61be6a807e03c7805e1852`; binary sha256
  `511fe44f6e88c5163c8b35f9a2d13716209c64fe7266ca8e858edc50090341ad`)

The task named `32020cbf` and `c7f1c556`; the checkouts actually built and
measured are the later branch heads `6daed2cc` (#306) and `91900851` (#305),
which contain those commits. All five binaries were built in job 10770 on
EVO-X2 with rustc 1.100.0 / cargo 1.100.0 (see `build-meta.env`); each
checkout was verified clean at its 40-hex revision before compiling, and no
compile ran outside job 10770.

## Host and clocks

Host: **EVO-X2** (Ryzen AI MAX+ 395), **nproc 16**, boost off, max_freq
3000000, governor performance. Measurements were pinned by `pinned.sh`:
measured CPUs were 0 (1T), 0-3 (4T), 0-7 (8T); the observer ran on CPUs 8-15
(disjoint L3 domains, verified before each job). Per-job MHz over all raw
rows (nearest-rank p5/p95):

| job | threads | raw rows | cells | MHz median | MHz p5 | MHz p95 | MHz min-max |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 10771 | 1 | 80 | 4/4 | 2977 | 2973 | 2979 | 2972-2980 |
| 10772 | 4 | 60 | 4/4 | 2979 | 2970 | 2985 | 2965-2986 |
| 10773 | 8 | 100 | 4/4 | 2979 | 2966 | 2988 | 2960-2993 |

## Jobs and coverage

| job | part | state | exit | coverage |
| ---: | --- | --- | --- | --- |
| 10770 | build (5 binaries) | COMPLETED | 0:0 | all five binaries |
| 10771 | t1 | COMPLETED | 0:0 | 4/4 cells |
| 10772 | t4 | COMPLETED | 0:0 | 4/4 cells |
| 10773 | t8 | COMPLETED | 0:0 | 4/4 cells (2 repeated) |

Slurm jobcomp times: 10770 2027-01-01T17:54:04-17:56:20; 10771
17:56:20-17:58:53; 10772 17:58:53-18:00:50; 10773 18:00:50-18:04:00. All
four jobs COMPLETED with exit 0:0; `squeue` had no p429 jobs left at harvest.
No separate p429.2 job exists in jobcomp: the same chain measured #305 alone
and #305+#306 merged alongside #306 alone. All 12 cells are complete: 240 raw
rows in `results/` (t1 80, t4 60, t8 100) and 12 harvested rows in
`harvest-rows.csv`. No cell is missing.

## Gate status: PASSED

Gate rule: ratio AFTER/BEFORE <= 1.03 PASS, else FAIL (per cell), BEFORE =
v0.23.0 `c773b3c0`. For p429.2 AFTER = #305+#306 merged `f38e60f2`.

- **#305+#306 merged vs v0.23.0**: all 12 cells PASS, ratio range
  **0.3344 to 1.0080**.
- **#306 alone vs v0.23.0** (also measured): all 12 cells PASS, ratio range
  **0.8995 to 1.0101**.
- **#305 alone vs v0.23.0** (also measured): 10 of 12 PASS; 8T
  `permuted_nonfusable` c64 = **1.4543** and f64 = **1.4345** exceed 1.03
  (these are not the p429.2 gate; the merged arm fixes them).
- Cells repeated to 7 rounds per side when the first block exceeded 1.03:
  1T c64 `permuted_nonfusable` (initial #306/v0.23.0 1.0341; final 1.0002),
  8T c64 and 8T f64 `permuted_nonfusable` (initial #305/v0.23.0 1.4529 /
  1.4579; final combined/v0.23.0 0.9733 / 0.9712).

## Method

Cells: `gemm_n64` c64, `permuted_fusable` c64, `permuted_nonfusable` c64 and
`permuted_nonfusable` f64, all `c_mode=overwrite`, `conj=plain`, at 1T/4T/8T
(4 cells x 3 widths = 12 cells). Each cell compares the median `median_ns` of
the five sides with 3 rounds per side normally and 7 rounds per side when the
initial 3-round block exceeded 1.03 on any AFTER side. Rounds alternate in
ABBA order inside one `pinned.sh` idle-guarded window per cell block (initial
3-round block, and a separate 4-round repeat block when repeated); each block
verifies the guard before and after the block (3 s idle window, max busy 0.05,
8 retries). Each side is verified against the label oracle before timing; each
invocation warms up 1500 ms x3 and takes 5 samples. A cell passes when
`after / before <= 1.03`. The harvest was produced by the campaign's
`scripts/harvest.py --out-prefix harvest` over `results/*-job*.csv`. The full
per-cell table is below and in `table.md`; raw per-round rows are in
`results/`; harvested rows are in `harvest-rows.csv`; sanitized
job/guard/summary logs are in `logs/` (campaign paths replaced with
`<campaign>`; no binaries).

## Full table

No cell fails the p429.2 (combined) or #306 gate; rows are grouped by thread
count with any failing side first, then PASS.

| T | dtype | c_mode | conj | class | case | m x n x k x batch | v0.23.0 ns | base ns | #306 ns | #305 ns | #305+#306 ns | #306/v0.23.0 | #306/base | #305/v0.23.0 | #305+#306/v0.23.0 | #305+#306/base | gate #306 | gate #305 | gate combined | rounds | repeated | route v0.23.0 | route #306 | route #305 | route combined | MHz med | host / nproc | jobs |
| ---: | --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | ---: | --- | --- | --- | --- | --- | ---: | --- | --- |
| 1 | c64 | overwrite | plain | g69+release | `gemm_n64` | 64x64x64x1 | 29119.12 | 29134.90 | 29414.40 | 23468.34 | 23559.62 | 1.0101 | 1.0096 | 0.8059 | 0.8091 | 0.8086 | PASS | PASS | PASS | 3 | no | packed:above_faer_limit(262144>131072) | packed:above_faer_limit(262144>131072) | faer:fused | faer:fused | 2975 (2974-2977 / 2974-2977 / 2974-2977 / 2972-2975 / 2973-2975) | EVO-X2 / 16 | 10771 |
| 1 | c64 | overwrite | plain | release | `permuted_fusable` | 64x64x1024x1 | 506719.25 | 506151.75 | 506194.00 | 401169.60 | 404903.60 | 0.9990 | 1.0001 | 0.7917 | 0.7991 | 0.8000 | PASS | PASS | PASS | 3 | no | packed:above_faer_limit(4194304>131072) | packed:above_faer_limit(4194304>131072) | faer:fused | faer:fused | 2977 (2976-2976 / 2975-2980 / 2977-2980 / 2975-2978 / 2977-2978) | EVO-X2 / 16 | 10771 |
| 1 | c64 | overwrite | plain | release | `permuted_nonfusable` | 64x64x1024x1 | 489419.75 | 485542.25 | 489517.25 | 491454.75 | 475115.25 | 1.0002 | 1.0082 | 1.0042 | 0.9708 | 0.9785 | PASS | PASS | PASS | 7 | yes | packed:not_fusable | packed:not_fusable | packed:not_fusable | packed:not_fusable | 2978 (2976-2979 / 2977-2978 / 2977-2980 / 2976-2979 / 2975-2980) | EVO-X2 / 16 | 10771 |
| 1 | f64 | overwrite | plain | release | `permuted_nonfusable` | 64x64x1024x1 | 143432.00 | 143312.71 | 144429.79 | 143195.57 | 144574.86 | 1.0070 | 1.0078 | 0.9984 | 1.0080 | 1.0088 | PASS | PASS | PASS | 3 | no | packed:not_fusable | packed:not_fusable | packed:not_fusable | packed:not_fusable | 2976 (2973-2976 / 2974-2976 / 2974-2977 / 2976-2977 / 2973-2977) | EVO-X2 / 16 | 10771 |
| 4 | c64 | overwrite | plain | g69+release | `gemm_n64` | 64x64x64x1 | 16265.73 | 14985.10 | 15315.06 | 7777.54 | 7831.53 | 0.9416 | 1.0220 | 0.4782 | 0.4815 | 0.5226 | PASS | PASS | PASS | 3 | no | packed:above_faer_limit(262144>131072) | packed:above_faer_limit(262144>131072) | faer:fused | faer:fused | 2980 (2965-2973 / 2970-2981 / 2969-2984 / 2980-2985 / 2975-2986) | EVO-X2 / 16 | 10772 |
| 4 | c64 | overwrite | plain | release | `permuted_fusable` | 64x64x1024x1 | 154804.46 | 156259.00 | 155263.69 | 124279.94 | 125252.38 | 1.0030 | 0.9936 | 0.8028 | 0.8091 | 0.8016 | PASS | PASS | PASS | 3 | no | packed:above_faer_limit(4194304>131072) | packed:above_faer_limit(4194304>131072) | faer:fused | faer:fused | 2980 (2970-2984 / 2976-2980 / 2975-2980 / 2982-2986 / 2981-2982) | EVO-X2 / 16 | 10772 |
| 4 | c64 | overwrite | plain | release | `permuted_nonfusable` | 64x64x1024x1 | 155153.69 | 156516.77 | 152445.31 | 152598.38 | 153740.69 | 0.9825 | 0.9740 | 0.9835 | 0.9909 | 0.9823 | PASS | PASS | PASS | 3 | no | packed:not_fusable | packed:not_fusable | packed:not_fusable | packed:not_fusable | 2976 (2975-2985 / 2973-2981 / 2975-2977 / 2973-2982 / 2974-2980) | EVO-X2 / 16 | 10772 |
| 4 | f64 | overwrite | plain | release | `permuted_nonfusable` | 64x64x1024x1 | 76806.50 | 75182.89 | 74161.78 | 73649.22 | 74011.78 | 0.9656 | 0.9864 | 0.9589 | 0.9636 | 0.9844 | PASS | PASS | PASS | 3 | no | packed:not_fusable | packed:not_fusable | packed:not_fusable | packed:not_fusable | 2977 (2970-2980 / 2975-2980 / 2973-2979 / 2977-2982 / 2972-2980) | EVO-X2 / 16 | 10772 |
| 8 | c64 | overwrite | plain | release | `permuted_nonfusable` | 64x64x1024x1 | 105695.68 | 150560.69 | 105018.55 | 153709.15 | 102871.58 | 0.9936 | 0.6975 | 1.4543 | 0.9733 | 0.6833 | PASS | FAIL | PASS | 7 | yes | packed:not_fusable | packed:not_fusable | packed:not_fusable | packed:not_fusable | 2981 (2964-2986 / 2980-2986 / 2971-2981 / 2977-2983 / 2975-2990) | EVO-X2 / 16 | 10773 |
| 8 | f64 | overwrite | plain | release | `permuted_nonfusable` | 64x64x1024x1 | 52788.84 | 75430.38 | 50467.64 | 75725.27 | 51268.62 | 0.9560 | 0.6691 | 1.4345 | 0.9712 | 0.6797 | PASS | FAIL | PASS | 7 | yes | packed:not_fusable | packed:not_fusable | packed:not_fusable | packed:not_fusable | 2977 (2972-2980 / 2969-2982 / 2960-2980 / 2965-2988 / 2967-2981) | EVO-X2 / 16 | 10773 |
| 8 | c64 | overwrite | plain | g69+release | `gemm_n64` | 64x64x64x1 | 14353.22 | 15961.60 | 12911.03 | 4769.06 | 4799.08 | 0.8995 | 0.8089 | 0.3323 | 0.3344 | 0.3007 | PASS | PASS | PASS | 3 | no | packed:above_faer_limit(262144>131072) | packed:above_faer_limit(262144>131072) | faer:fused | faer:fused | 2981 (2966-2983 / 2972-2976 / 2974-2988 / 2978-2985 / 2980-2987) | EVO-X2 / 16 | 10773 |
| 8 | c64 | overwrite | plain | release | `permuted_fusable` | 64x64x1024x1 | 105105.21 | 152606.85 | 102022.63 | 73044.41 | 72385.25 | 0.9707 | 0.6685 | 0.6950 | 0.6887 | 0.4743 | PASS | PASS | PASS | 3 | no | packed:above_faer_limit(4194304>131072) | packed:above_faer_limit(4194304>131072) | faer:fused | faer:fused | 2982 (2968-2989 / 2977-2977 / 2980-2983 / 2976-2990 / 2984-2993) | EVO-X2 / 16 | 10773 |
