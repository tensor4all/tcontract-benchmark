# p437.1 tcontract gate: tcontract-rs#311 c64 probe

## Revisions

- **BEFORE v0.23.0**: `c773b3c0640d2c68795740dc1cef9bb4ea9dee32`
  (tcontract 0.23.0; binary sha256
  `7071cdd9b82f0e5fbd6ce1c51fa53d3e26346b97e03914feda07580a56a743d2`)
- **BEFORE base main**: `830b83cf1c64cd6da4ed8dfb712922a3c91b406e`,
  base of tcontract-rs#311 (binary sha256
  `bda1c1f3127f551a50894980d7db99887dfd967ea383452880dd068d1b5471a3`)
- **AFTER candidate**: `0eb9967f623d72e907b736b6996d872cccba2f8e`,
  head of tcontract-rs#311 (#308) (binary sha256
  `764e46fb2da42ac796911320ffb425b4bca73e7aa2520ef323fbe9c06e695da0`)

The three binaries were built manually on EVO-X1Pro with rustc 1.99.0 /
cargo 1.99.0 (see `build-meta.env`). Job 10842 on EVO-X2 verified the three
sha256 values, wrote `build-meta.env`, and smoke-verified one cell per binary;
no compile ran on evo2. The measured run was job 10843 on EVO-X2.

## Gate status: PASSED

The 3% per-cell regression gate (`after / v0.23.0 <= 1.03`) passes on all 132
rows, including the eight release-gate rows
(`gemm_batched_n64_b16` and `gemm_batched_n64_b64` x
`overwrite`/`accum` x `plain`/`a`):

- **8 gate rows**: after/v0.23.0 ranges **0.6865 to 0.8091**; after/base main
  ranges **0.6489 to 0.6828**.
- **Other 124 rows**: after/v0.23.0 ranges **0.2301 to 1.0053**; after/base
  main ranges **0.2249 to 1.0058**. No row exceeds 1.03 on either BEFORE
  column.
- One cell (`gemm_n256`, `overwrite`, `plain`) was repeated to 7 rounds per
  side; its final ratios are 0.9399 vs v0.23.0 and 1.0015 vs base main.

`harvest-rows.csv` carries both `ratio_after_v023` and `ratio_after_base`; its
`gate` column is computed against v0.23.0 (`ratio_after_v023 <= 1.03`).

## Jobs and coverage

Host: EVO-X2 (Ryzen AI MAX+ 395), nproc 16, boost off, max_freq 3000000,
governor performance. Measurements were pinned by `pinned.sh`; measured CPUs
were 0-7 (8T) and the observer ran on CPUs 8-15 (disjoint L3 domains, verified
before each job). Observed clock values per cell are in `table.md` (MHz median
and per-side min-max); overall median MHz is 2982.5 (range 2958-2989), and
2986 (2983-2989) on the eight gate rows.

| job | part | state | exit | coverage |
| ---: | --- | --- | --- | --- |
| 10842 | build/verify (3 binaries) | COMPLETED | 0:0 | all three binaries |
| 10843 | t8 | COMPLETED | 0:0 | 132/132 cells |

Job 10842 ran 2027-01-01T20:29:16-20:29:17; job 10843 ran
2027-01-01T20:29:19-21:14:01 (Slurm jobcomp). All 132 cells are complete:
1200 raw rows in `results/t8-job10843.csv` and 132 harvested rows in
`harvest-rows.csv`. Both jobs completed their full cell list and the power
check after the run.

## Method

Each cell compares the median `median_ns` of three sides — BEFORE v0.23.0
(`c773b3c0`), BEFORE base main (`830b83cf`), and AFTER (`0eb9967f`) — with 3
rounds per side normally and 7 rounds per side when the first ratio exceeds
1.03 on either BEFORE column. Rounds alternate in ABBA order inside one
`pinned.sh` idle-guarded window per cell block (initial 3-round block, and a
separate 4-round repeat block when repeated); each block verifies the guard
before and after the block. A cell passes when `after / before <= 1.03`. The
harvest was produced by the campaign's `scripts/harvest.py --out-prefix
harvest` over `results/*-job*.csv`. The full per-cell table is in `table.md`;
raw per-round rows are in `results/`; the harvested rows are in
`harvest-rows.csv`; sanitized job/guard/summary logs are in `logs/` (campaign
paths replaced with `<campaign>`; no binaries).
