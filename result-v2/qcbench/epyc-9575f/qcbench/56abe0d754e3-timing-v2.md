<!-- generated from data/v2-results/qcbench/epyc-9575f/qcbench/20261223T143022Z-pub-20261223-qcbench-56abe0d7/report.md by scripts/publish_report.py; the report below is the source of truth -->

# `qcbench` on `epyc-9575f`

## Summary

- hardware: `AMD EPYC 9575F 64-Core Processor`, `128` logical CPUs, L3 `256 MiB (8 instances)`, profile `epyc-9575f`, host `helium`
- timestamp: `2026-12-23T15:18:35.689633Z`
- tcontract-rs commit: `56abe0d754e399e1a91e343ea57bef6048788f25`, features `tblis`
- vendor arm: none (this run measured no vendor library)
- host role: `development` — **provisional**: recorded on a development host, superseded by the measurement host's dataset

## Charts

This campaign declares no throughput chart for this run to draw; the tables below are its dataset.
The campaign's site page groups whatever charts it does have under `epyc-9575f` ([`index.html`](../../index.html)).

## Results

Each value is milliseconds: the median of the process medians ± their sample SD, and `W`
the median within-process SD. A thread budget is a column. `vs <row>` is the
rotation-averaged ratio of that engine to the first row (`R > 1`: slower). `-` is not
measured, `*` a declared row with no measurement here, `!` a between-start range over 5%, `p` a position effect over 5%, and a `·` a difference inside the band.
How each mark is decided, and what these numbers cannot show: [measurement scope](https://github.com/tensor4all/campaign-toolkit/blob/main/docs/measurement-scope.md).

<details markdown="1">
<summary>How these numbers were verified, and what their spread means</summary>

Every timed cell matches a successful verification census, including operation variants.
Each process retains 5 chronological calls; 2 complete process sets were declared and recorded.
Spread guide (computed from this run's own rows): per-engine between-start range median 0.61%, worst 12.04% among cells of 1 us or more (a sub-microsecond row is timer and scheduler jitter, not kernel time); 9 of 288 engine cells exceed 5% and carry `!`; median within-process relative SD 0.49%. A cell whose `±`, `W` or between-start range (the magnitude behind `!` and `p`) is as large as the difference you are reading is not evidence of a regression.
Per-start ratios and every chronological sample are in the run directory named in the provenance section below (`run*.csv`).
How a cell, its `±`/`W` and its `vs` marks are decided, and what they cannot show: [measurement scope](https://github.com/tensor4all/campaign-toolkit/blob/main/docs/measurement-scope.md).
</details>

Repeated process sets describe observed repeatability under the recorded order schedule; they are not a paired baseline/candidate experiment and do not establish equal performance between engines.

## Measurement conditions and provenance

<details markdown="1">
<summary>What this run measured, how, and on what hardware</summary>

- tprims rows: `tprims` (the provider in the measured revision; see library above)
- external providers: `tblis` 2.0 @ `b16a732939d8454021e0a0f0097cf1cc1dd3ab19` tag `v2.0-beta2` sha256 `a7ddb0fba1fcaf1d5b5661e2e3e9bdfaa6e718db48d692be4e1e98ce6dc09970` (TBLIS 2.0, configuration skx; bundled BLIS 358e689cadd6757f564a2992cf46a2f7d6fa6bb0; built with ./configure --prefix=/home/ningyuan/projects/t4a_bench/workspace/tcontract-benchmark/target/tblis-v2.0-beta2 --with-blis-config-family=skx (cmake, Unix Makefiles, Release); libtblis.so sha256 a7ddb0fba1fcaf1d)
- harness commit: `7a3a6e365380feab1096034f34a0d1acdfe9311f`
- toolkit commit: `fb9b11c9908df363edf9ab5ebd6a5d3a94ff6c01`
- measured binary SHA-256: `6dfaac806908f5cf33385d4ad46f28dd7d3324ff3adcdc26b56132bca45cd4f7`
- timing policy: v2, median of 5 reps, priming 1500 ms (time-based, identical on every row)
- guards: idle window 3 s, max busy 5.0% including SMT siblings, 3 attempts
- command: `scripts/v2/record_run.py qcbench epyc-9575f qcbench --external-provider-json target/tblis-providers.json --aa 2 --reps 5 --prime-ms 1500 --label pub-20261223-qcbench-56abe0d7`
- raw data: `data/v2-results/qcbench/epyc-9575f/qcbench/20261223T143022Z-pub-20261223-qcbench-56abe0d7/`

**What was measured**

The `QC binary-contraction corpus` workload, declared in `benchmarks/suites-v2/qcbench.yaml`: its blind spots and the notes for each engine row live there, once, rather than being repeated on every page. The lines below are what this run itself recorded.
- `plan` as built in this run: `tprims` (the provider in the measured revision; see library above)
- `tblis` as built in this run: `tblis` 2.0 @ `b16a732939d8454021e0a0f0097cf1cc1dd3ab19` tag `v2.0-beta2` sha256 `a7ddb0fba1fcaf1d5b5661e2e3e9bdfaa6e718db48d692be4e1e98ce6dc09970` (TBLIS 2.0, configuration skx; bundled BLIS 358e689cadd6757f564a2992cf46a2f7d6fa6bb0; built with ./configure --prefix=/home/ningyuan/projects/t4a_bench/workspace/tcontract-benchmark/target/tblis-v2.0-beta2 --with-blis-config-family=skx (cmake, Unix Makefiles, Release); libtblis.so sha256 a7ddb0fba1fcaf1d)

**Hardware**

- CPU: `AMD EPYC 9575F 64-Core Processor`
- logical CPUs: `128`
- L3: `256 MiB (8 instances)`
- L3 domains: `32 MiB per 8-core CCX (CPUs 8k-8k+7 plus SMT siblings 8k+64-8k+71), 8 CCXs`
- OS / arch: `Linux 6.8.0-151-generic` / `x86_64`
- hostname: `helium`
- CPU sets: 1T -> `0`, 4T -> `0-3`
- CPU allocation: **not recorded** - the CPU sets above are the declared ones, never read back from the measured process
- CPU frequency / temperature: sampled every 1 s from sysfs: each measured CPU's cpufreq/scaling_cur_freq and the highest /sys/class/hwmon/hwmon*/temp*_input
  - 1T: min 3340528 kHz, mean 3347136.009 kHz, median 3345253.5 kHz; max 43.75 °C; observer `8-63, 72-127`; no frequency floor declared (2 cell(s), 1702 sample(s))
  - 4T: min 2150214 kHz, mean 3347426.549 kHz, median 3353427.0 kHz; max 47.875 °C; observer `8-63, 72-127`; no frequency floor declared (2 cell(s), 809 sample(s))
</details>
