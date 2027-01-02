# p460.6 tcontract-rs#320 split gate: 1e2b24d1 vs 29bfcc1e

Six requested cells for tcontract-rs PR #320 on EVO-X2 (`#301 execute_into_uninit`
only): `gemm_n16` f64, `batch_gemm_many_small` f64 and c64, each at 1T and 4T.
BEFORE is the PR merge base `1e2b24d1b504cfd065f23c428d91bab3ddfff75b`; AFTER is
the PR head `29bfcc1e5eea56146e1ccc68eec35b982fa7096c` (3 commits, all #301).

## Revisions (40-hex)

- **BEFORE merge base**: `1e2b24d1b504cfd065f23c428d91bab3ddfff75b`
  (binary sha256
  `abe23b4c36d353e5446b8d6164977c06bed1a4d38dfcf1b6e09b6760b956265a`,
  built on EVO-X2 by build job 11255; see `build-meta.env`).
- **AFTER tcontract-rs#320 head**: `29bfcc1e5eea56146e1ccc68eec35b982fa7096c`
  (binary sha256
  `70a0d27985afd276204acbcb4bbf358a25a34ff37ef538ea5c32bd7646102b73`,
  built on EVO-X2 by build job 11255; see `build-meta.env`).
- commits base..head (3, all #301):
  - `4102f068825f725d4532981c83569611b1dc1008` feat(tcontract): add SerialOneItem::execute_into_uninit (#301)
  - `585e94141a9bfb1a584bbebe3a91e34dd3a5b4cb` test(tcontract): cover f32/c32 uninit output and document #301
  - `29bfcc1e5eea56146e1ccc68eec35b982fa7096c` fix(tcontract): address review of #320 small-GEMM uninit entry
- files changed: `changelog.d/301-execute-into-uninit.md`,
  `crates/tcontract/src/api/scalar.rs`, `crates/tcontract/src/plan/serial.rs`,
  `crates/tcontract/src/strategy/faer.rs`,
  `crates/tcontract/tests/serial_one_item.rs`, `docs/architecture.md`.
  No inline-#317 change.
- threadteam pin: 0.7.4 (cargo checksum
  `cd58f18bef6775b85aed5f269a1d956a8c519d4efa3e6af8ca439f44a67a9139`,
  workspace Cargo.toml `threadteam = { version = "0.7.4" }`).

## Binaries and build meta

Built in job 11255 on EVO-X2 with `CARGO_BUILD_JOBS=4`, RUSTFLAGS
`-C target-cpu=native`, rustc/cargo 1.100.0 (`build-meta.env`):

- `BEFORE_REV=1e2b24d1b504cfd065f23c428d91bab3ddfff75b`
- `AFTER_REV=29bfcc1e5eea56146e1ccc68eec35b982fa7096c`
- `BEFORE_BIN=work/p460.6-tc320-split/bin/before/p4606_probe-before`
- `AFTER_BIN=work/p460.6-tc320-split/bin/after/p4606_probe-after`
- `BEFORE_SHA256=abe23b4c36d353e5446b8d6164977c06bed1a4d38dfcf1b6e09b6760b956265a`
- `AFTER_SHA256=70a0d27985afd276204acbcb4bbf358a25a34ff37ef538ea5c32bd7646102b73`
- `BUILD_HOST=EVO-X2`, `BUILD_JOB_ID=11255`, `VERIFY_JOB_ID=11255`,
  `VERIFY_HOST=EVO-X2`
- `BUILD_RUSTC=rustc 1.100.0 (0ef1bc386 2026-11-09)`
- `BUILD_CARGO=cargo 1.100.0 (3acc79c0c 2026-11-05)`

## Harness / toolkit sha256 (campaign folder)

- `harness/src/main.rs` `b0de7a92a1059d8ce4a215929bfc47a5234e4f20beda8bdd145673f2c4211bf6`
- `scripts/build_common.sh` `97b5a85b5bd27617bea842c3937d3483cb201a100741c59895c9ca572293e6af`
- `scripts/evo2_common.sh` `5d93a921f96a522f7b8dd191053d2c3ba5e72a1093d713b01fe27650d8db8ec5`
- `scripts/pinned.sh` `87af54a11d655663f87e065acabe906fda7c71a678b1819ea21511aeb912b95e`
- `scripts/idle_cpus.py` `2c4e73bbdbd71900e8231c5c224422a60dc48b1dbc1a407a173cfcd54b49a24b`
- `scripts/run_pinned_b1.py` `1dd385c90695852526dbbf5c8a4899ba93caf10961b3b0f9393f408f5c0dc38e`
- `scripts/run_probe.py` `ebdcedf6658b592634e856e2b4bd7793f0309933cb94bb88ded4da62416af16a`
- `scripts/harvest.py` `ccb49dff675df136041a756b6acd0640ba73a894e388577e252791948d33b8dd`
- `build.sbatch` `b9cc7967fc2fa8d4538f39572dd6fd4ab844238ba528dd301791737390f93053`
- `cell.sbatch` `056fb80e5780f9508d3b9613df562a1e9a7786170174acd996e2017d82fe2664`
- `submit_jobs.py` `e50b8cc45111cc491c745583ef86e48018548c86b43e1907712ea012f62a9ea2`
- `revisions.tsv` `9f76960e4314dd126985545d2f984b46234e9a4f71aff529ef1322799621a195`
- toolkit origin: pinned.sh b1 from tensor4all/campaign-toolkit
  `benchmarks/scripts/pinned.sh` at `a6bdb989082d46cb2524d4571279837a33fa26ee`;
  harness copied unchanged from `~/work/p460.3-tcontract-320-gate` (only
  `run_probe.py` default AFTER_REV/docstring updated).

## Host and clocks

Host: **EVO-X2** (Ryzen AI MAX+ 395), **nproc 16**, boost off, max_freq
3000000, governor performance. Measurements were pinned by `pinned.sh`:
measured CPUs were 0 (1T) and 0-3 (4T); the observer ran on CPUs 8-15
(disjoint L3 domains, verified before each job). Plain environment
(thread-limit variables unset). Per-job MHz over all raw rows
(nearest-rank p5/p95):

| job | threads | raw rows | cells | MHz median | MHz p5 | MHz p95 | MHz min-max |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 11256 | 1 | 18 | 3/3 | 2980 | 2977 | 2988 | 2977-2988 |
| 11257 | 4 | 18 | 3/3 | 2970 | 2492 | 2980 | 2492-2980 |

The low p5 on 4T comes from the short `gemm_n16` f64 cell, whose clock sits
around 2.49 GHz; per-cell MHz median and per-side min-max are in the table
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
  (`/home/<user>/` prefixes stripped).

## Jobs

| kind | job id | job name | state (logs) | coverage |
| --- | ---: | --- | --- | --- |
| build | 11255 | `A-p460.6-tc320-build` | DONE (log line `build/verify job DONE`) | both binaries sha256 + smoke verify (16/16 ok) |
| t1 | 11256 | `A-p460.6-tc320-t1` | DONE (log line `cell job DONE`; `.err` empty) | 3/3 cells, gate PASS |
| t4 | 11257 | `A-p460.6-tc320-t4` | DONE (log line `cell job DONE`; `.err` empty) | 3/3 cells, gate PASS |

`jobs.tsv` is the authoritative submission record: build 11255 limit 00:30:00
nice 11000; t1 11256 `afterok:11255`, t4 11257 `afterany:11256,afterok:11255`,
both `-c16` `--exclusive` limit 00:44:00 nice 11000; submitted
2027-01-02T22:33:07 JST. `scontrol show job` no longer lists the finished
jobs and `sacct` is disabled on this host, so state/coverage come from the
job logs (`slurm-11255/11256/11257.out`, empty cell `.err`, guards logs,
summary TSVs). All six cells are complete: 36 raw rows in `results/` and
6 harvested rows in `harvest-rows.csv`.

## Gate status: PASSED (6/6)

Gate rule: ratio AFTER/BEFORE <= 1.03 PASS, else FAIL (per cell). **0 of 6
cells FAIL**; all cells passed in the initial 3-round block (none repeated).
Worst ratio: 1T `batch_gemm_many_small` c64 1.0132.

| T | dtype | case | before median ns | after median ns | after/before | gate | per-round ratios (round 1,2,3) |
| ---: | --- | --- | ---: | ---: | ---: | --- | --- |
| 1 | c64 | `batch_gemm_many_small` | 6324618.00 | 6408195.00 | 1.0132 | PASS | 0.9251, 1.0181, 1.0963 |
| 1 | f64 | `batch_gemm_many_small` | 1088515.50 | 1086969.00 | 0.9986 | PASS | 1.0002, 0.9986, 1.0072 |
| 1 | f64 | `gemm_n16` | 330.41 | 328.02 | 0.9928 | PASS | 0.9918, 1.0008, 1.0016 |
| 4 | c64 | `batch_gemm_many_small` | 1701018.00 | 1657529.00 | 0.9744 | PASS | 0.9619, 1.0103, 0.9670 |
| 4 | f64 | `batch_gemm_many_small` | 285999.43 | 286949.43 | 1.0033 | PASS | 1.0226, 0.9946, 0.9927 |
| 4 | f64 | `gemm_n16` | 364.41 | 353.17 | 0.9692 | PASS | 0.9644, 1.0036, 0.9726 |

Per-round medians (`median_ns`) for the same cells:

| T | dtype | case | before rounds 1,2,3 ns | after rounds 1,2,3 ns |
| ---: | --- | --- | --- | --- |
| 1 | c64 | `batch_gemm_many_small` | 6566152.00, 6324618.00, 5845433.00 | 6074218.00, 6439314.00, 6408195.00 |
| 1 | f64 | `batch_gemm_many_small` | 1086399.50, 1088515.50, 1091365.50 | 1086599.00, 1086969.00, 1099190.00 |
| 1 | f64 | `gemm_n16` | 330.41, 332.62, 327.50 | 327.71, 332.90, 328.02 |
| 4 | c64 | `batch_gemm_many_small` | 1740657.00, 1640700.00, 1701018.00 | 1674379.00, 1657529.00, 1644960.00 |
| 4 | f64 | `batch_gemm_many_small` | 284215.29, 288495.00, 285999.43 | 290640.71, 286949.43, 283925.29 |
| 4 | f64 | `gemm_n16` | 364.68, 351.91, 364.41 | 351.69, 353.17, 354.41 |

## Method

Each cell compares the median `median_ns` of three rounds per side normally,
and seven rounds per side when the initial ratio exceeds 1.03. Rounds
alternate in ABBA order inside one `pinned.sh` idle-guarded window per block
(initial 3-round block, and a separate 4-round repeat block when repeated);
each block verifies the idle guard and pinning before and after. A cell
passes when `after / before <= 1.03`. The harvest was produced by
`cd ~/work/p460.6-tc320-split && python3 scripts/harvest.py --results-glob "results/*-job*.csv" --out-prefix harvest`
over the four results files (`harvested 36 raw rows from 4 files -> harvest-rows.csv, harvest-table.md; cells=6 fails=0`).
The raw harvest table is `harvest-table.md`; the README table above adds the
per-round ratios and medians from `results/`. Raw per-round rows are in
`results/`; harvested rows are in `harvest-rows.csv`; sanitized
job/guard/summary logs are in `logs/`. `table.md` is byte-identical to this
file.
