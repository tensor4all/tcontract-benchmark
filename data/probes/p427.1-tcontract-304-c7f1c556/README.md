# p427.1 tcontract gate: tcontract-rs#304/#305 c64 probe

## Revisions

- **BEFORE v0.23.0**: `c773b3c0640d2c68795740dc1cef9bb4ea9dee32`
  (tcontract 0.23.0; binary sha256
  `b4b04048de76283f8c66ef15356d609e61438162699b8a08d8cddd0ec5d29df5`)
- **BEFORE previous candidate (base)**: `3f389d28574d55015737bc3554ed86c3dddde0f1`,
  branch `release/tcontract-0.24.0-p1118.15` (tcontract 0.24.0; binary sha256
  `0a54b851887dd986c78ad9886ad1956a6a12cd84739ce1a14aeecbbd8f08c96c`)
- **AFTER candidate**: `c7f1c5569a5ddac163fb79d403201ff74af709c1` (tcontract-rs#305;
  binary sha256 `1152ee8a0d02f1c0541e4787c458c7265eb82ed289b9063bdca61b0101c20d73`)

The measured AFTER commit is `c7f1c5569a5ddac163fb79d403201ff74af709c1`. Note
that tcontract-rs#305 later moved to `91900851b378ccd5635c2d14409cdb9608b2bb5f`;
the delta since `c7f1c5569a5ddac163fb79d403201ff74af709c1` is the test-only
`packed_consumer.c`. tcontract-rs#305's PR base is `e110655a`;
`3f389d28574d55015737bc3554ed86c3dddde0f1` diverged from it by 3 release-prep
commits.

All three revisions were built in job 10764 on EVO-X2 with rustc 1.100.0 /
cargo 1.100.0 and `-C target-cpu=native` (see `build-meta.env` and
`logs/slurm-10764.out`). The build checked each checkout was clean and at the
expected 40-hex revision before compiling the probe against it.

## Gate status: NOT PASSED

The 3% per-cell regression gate is **not passed** against either BEFORE column.
The canonical 0.24.0 gate compares AFTER to BEFORE v0.23.0 (`c773b3c0`):

- **9 cells fail vs v0.23.0** (all also fail vs the previous candidate):
  - **4T `overwrite` `plain` `mps_site_chi32`**: after/v0.23.0 = **1.0554**
    (1.06), after/3f389d28 = **1.0397** (1.04) — 2867.98 ns -> 3026.78 ns
  - **8T `accum` `a` `gemm_batched_n64_b16`**: after/v0.23.0 = **1.0432**
    (1.04), after/3f389d28 = **1.0790** (1.08) — 71616.18 ns -> 74711.59 ns
  - **8T `accum` `plain` `gemm_batched_n64_b16`**: after/v0.23.0 = **1.0427**
    (1.04), after/3f389d28 = **1.0802** (1.08) — 71658.50 ns -> 74716.22 ns
  - **8T `overwrite` `a` `gemm_batched_n64_b16`**: after/v0.23.0 = **1.1528**
    (1.15), after/3f389d28 = **1.2002** (1.20) — 62973.97 ns -> 72598.14 ns
  - **8T `overwrite` `plain` `gemm_batched_n64_b16`**: after/v0.23.0 = **1.1376**
    (1.14), after/3f389d28 = **1.1910** (1.19) — 63063.16 ns -> 71741.46 ns
  - **8T `accum` `a` `gemm_batched_n64_b64`**: after/v0.23.0 = **1.1258**
    (1.13), after/3f389d28 = **1.1349** (1.13) — 278325.29 ns -> 313333.33 ns
  - **8T `accum` `plain` `gemm_batched_n64_b64`**: after/v0.23.0 = **1.1082**
    (1.11), after/3f389d28 = **1.1179** (1.12) — 277659.14 ns -> 307699.43 ns
  - **8T `overwrite` `a` `gemm_batched_n64_b64`**: after/v0.23.0 = **1.2377**
    (1.24), after/3f389d28 = **1.2428** (1.24) — 243669.88 ns -> 301589.14 ns
  - **8T `overwrite` `plain` `gemm_batched_n64_b64`**: after/v0.23.0 = **1.2269**
    (1.23), after/3f389d28 = **1.2390** (1.24) — 243830.62 ns -> 299155.86 ns

- **10 cells fail vs the previous candidate `3f389d28`**. The one cell where the
  two BEFORE columns differ is **2T `accum` `a` `mps_env_chi16`**:
  after/v0.23.0 = **0.9704** (PASS vs v0.23.0), after/3f389d28 = **1.0357**
  (FAIL vs 3f389d28) — 1469.73 ns (v0.23.0) / 1376.97 ns (3f389d28) ->
  1426.19 ns (after).

`harvest-rows.csv` carries both `ratio_after_v023` and `ratio_after_base`; its
`gate` column is computed against the second BEFORE column (`3f389d28`), while
the canonical 0.24.0 gate is `ratio_after_v023 <= 1.03`.

## Jobs and coverage

Host: EVO-X2 (Ryzen AI MAX+ 395), nproc 16, boost off, max_freq 3000000,
governor performance. Measurements were pinned by `pinned.sh`; measured CPUs
were 0-7 (1T cpu0, 2T 0-1, 4T 0-3, 8T 0-7) and the observer ran on CPUs 8-15
(disjoint L3 domains, verified before each job). Observed clock values per cell
are in `table.md` (MHz median and per-side min-max).

| job | part | state | exit | coverage |
| ---: | --- | --- | --- | --- |
| 10764 | build (3 revisions) | COMPLETED | 0:0 | all three binaries |
| 10765 | t1 | COMPLETED | 0:0 | 124/124 cells |
| 10766 | t2 | FAILED (gate) | 2:0 | 124/124 cells (2 repeated) |
| 10767 | t4 | FAILED (gate) | 2:0 | 124/124 cells (5 repeated) |
| 10768 | t8 | FAILED (gate) | 2:0 | 124/124 cells (8 repeated) |

Each width covers 124 cells: 31 shapes (23 `#69` sweep shapes including
`gemm_n64`, 5 `#303` shapes, 4 `c64` release-gate cells:
`gemm_n64` shared, `permuted_fusable`, `network_ijkl_klmn`,
`batch_gemm_few_large`) x `overwrite`/`accum` x `plain`/`conjugated`, c64 only.
All 496 cells (1/2/4/8T) are complete: 4644 raw rows in `results/`
(t1 1116, t2 1140, t4 1176, t8 1212) and 496 harvested rows in
`harvest-rows.csv`. The nonzero exit of jobs 10766-10768 is only the gate
status; each job completed its full cell list and its power check after the
run.

## Method

Each cell compares the median `median_ns` of three sides — BEFORE v0.23.0
(`c773b3c0`), BEFORE previous candidate (`3f389d28`), and AFTER (`c7f1c556`) —
with 3 rounds per side normally and 7 rounds per side when the first ratio
exceeds 1.03 on either BEFORE column. Rounds alternate in ABBA order inside one
`pinned.sh` idle-guarded window per cell block (initial 3-round block, and a
separate 4-round repeat block when repeated); each block verifies the guard
before and after the block. A cell passes when `after / before <= 1.03`. The
harvest was produced by the campaign's `scripts/harvest.py --out-prefix
harvest` over `results/*-job*.csv`. The full per-cell table is in `table.md`;
raw per-round rows are in `results/`; the harvested rows are in
`harvest-rows.csv`; sanitized job/guard/summary logs are in `logs/` (campaign
paths replaced with `<campaign>`; no binaries).

## Recorder adaptation

The recorder used for this probe is the campaign's boundary-protocol `b1`
`pinned.sh` with the effective guard-policy reporting adapted back from
`tensor4all/tlinalg-rs` `benchmarks/scripts/pinned.sh` at `37d7195d` (and the
SMT sibling expansion in `idle_cpus.py` from the same revision), so the guard
log records the policy actually in force. A probe-specific `run_probe.py` /
`run_block.py` wrapper drives the three sides inside one idle-guarded window per
cell block: it pins the observer to CPUs 8-15, verifies effective affinity for
the measured thread set (0-7), verifies each side's binary against a naive
label oracle (`--verify-only`) before timing, runs 1500 ms warmup x3 and 5
samples per invocation, and enforces the b1 start/stop/accept cycle. The guard
used a 3 s idle window, max busy 0.05, 8 retries, and 30 s wait. The standalone
probe binary was built against each tcontract-rs checkout with
`-C target-cpu=native`; binaries are not committed.
