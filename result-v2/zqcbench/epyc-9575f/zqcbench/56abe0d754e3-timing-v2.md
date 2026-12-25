<!-- generated from data/v2-results/zqcbench/epyc-9575f/zqcbench/20261223T114818Z-pub-20261223-zqcbench-56abe0d7/report.md by scripts/publish_report.py; the report below is the source of truth -->

# `zqcbench` on `epyc-9575f`

## Summary

- hardware: `AMD EPYC 9575F 64-Core Processor`, `128` logical CPUs, L3 `256 MiB (8 instances)`, profile `epyc-9575f`, host `helium`
- timestamp: `2026-12-23T13:38:07.110734Z`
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
Spread guide (computed from this run's own rows): per-engine between-start range median 0.46%, worst 20.51% among cells of 1 us or more (a sub-microsecond row is timer and scheduler jitter, not kernel time); 7 of 220 engine cells exceed 5% and carry `!`; median within-process relative SD 0.15%. A cell whose `±`, `W` or between-start range (the magnitude behind `!` and `p`) is as large as the difference you are reading is not evidence of a regression.
Per-start ratios and every chronological sample are in the run directory named in the provenance section below (`run*.csv`).
How a cell, its `±`/`W` and its `vs` marks are decided, and what they cannot show: [measurement scope](https://github.com/tensor4all/campaign-toolkit/blob/main/docs/measurement-scope.md).
</details>

zqcbench: Not applicable to this population's shapes and reported as skipped: `cd_ri_ao2mo_corpus/df.mo_occ_left/1`, `cd_ri_ao2mo_corpus/df.mo_vir_left/1`, `cd_ri_ao2mo_corpus/df.mo_vo_right/1`, `cd_ri_ao2mo_corpus/df.mo_vv_right/1`, `cd_x2camf_ccsd_corpus/ao.virtual_transform_e/1`, `cd_x2camf_ccsd_corpus/energy.tau_oovv/1`, `cd_x2camf_ccsd_corpus/fae.cd_inner_v/1`, `cd_x2camf_ccsd_corpus/fae.cd_outer_o/1`, `cd_x2camf_ccsd_corpus/t1.cd_outer/1`, `cd_x2camf_ccsd_corpus/t2.ao_project_b/1`, `cd_x2camf_ccsd_corpus/t2.foo/1`, `cd_x2camf_ccsd_corpus/t2.ring_t1t1_outer/1`, `cd_x2camf_ccsd_corpus/t2.tprime_inner/1`, `cd_x2camf_eom_ccsd_corpus/ao.t1_correction/1`, `cd_x2camf_eom_ccsd_corpus/i7.t1_oovv/1`, `cd_x2camf_eom_ccsd_corpus/response.t2/1`, `cd_x2camf_eom_ccsd_corpus/response.t3/1`, `cd_x2camf_eom_ccsd_corpus/response.t4/1`, `cd_x2camf_eom_ccsd_corpus/sigma1.i7/1`, `cd_x2camf_eom_ccsd_corpus/sigma1.wovvo/1`, `cd_x2camf_eom_ccsd_corpus/sigma2.foo/1`, `cd_x2camf_eom_ccsd_corpus/sigma2.fvv/1`, `cd_x2camf_eom_ccsd_corpus/sigma2.i3/1`, `cd_x2camf_eom_ccsd_corpus/sigma2.t2/1`, `cd_x2camf_eom_ccsd_corpus/sigma2.wovoo/1`, `complex_jk_response_corpus/response.coulomb.matrix/1`, `complex_ri_ghf_gks_corpus/coulomb.aux_density/1`, `complex_ri_ghf_gks_corpus/coulomb.metric/1`, `complex_ri_ghf_gks_corpus/energy.trace/1`, `complex_ri_ghf_gks_corpus/exchange.matrix/1`, `complex_ri_ghf_gks_corpus/exchange.metric/1`, `complex_ri_ghf_gks_corpus/exchange.occupied_transform/1`, `pbc_r_ri_bse_corpus/bse.coulomb/1`, `pbc_r_ri_bse_corpus/bse.screened/1`, `pbc_r_ri_bse_corpus/bse.sigma/1`, `pbc_r_ri_bse_corpus/response.static/1`, `pbc_r_ri_bse_corpus/screened.left/1`, `pbc_r_ri_gdf_hf_corpus/coulomb.aux_density/1`, `pbc_r_ri_gdf_hf_corpus/coulomb.matrix/1`, `pbc_r_ri_gdf_hf_corpus/energy.coulomb/1`, `pbc_r_ri_gdf_hf_corpus/exchange.matrix/1`, `pbc_r_ri_gw_corpus/screened.left/1`, `pbc_r_ri_gw_corpus/sigma.contract/1`, `pbc_r_ri_gw_corpus/sigma.green/1`, `pbc_rccsd_corpus/energy.w/1`, `pbc_rccsd_corpus/lac.vovv/1`, `pbc_rccsd_corpus/t1.fov_theta/1`, `pbc_rccsd_corpus/t1.svovv/1`, `pbc_rccsd_corpus/t2.lvv/1`, `pbc_rccsd_corpus/t2.occupied/1`, `pbc_rccsd_corpus/tau.t1_outer/1`, `pbc_rccsd_corpus/wvovo.t1_virtual/1`, `pbc_rccsd_t_corpus/T.connected.occupied/1`, `pbc_rccsd_t_corpus/T.connected.virtual/1`, `pbc_rccsd_t_corpus/T.disconnected/1`.

Repeated process sets describe observed repeatability under the recorded order schedule; they are not a paired baseline/candidate experiment and do not establish equal performance between engines.

## Measurement conditions and provenance

<details markdown="1">
<summary>What this run measured, how, and on what hardware</summary>

- tprims rows: `tprims` (the provider in the measured revision; see library above)
- external providers: `tblis` 2.0 @ `b16a732939d8454021e0a0f0097cf1cc1dd3ab19` tag `v2.0-beta2` sha256 `a7ddb0fba1fcaf1d5b5661e2e3e9bdfaa6e718db48d692be4e1e98ce6dc09970` (TBLIS 2.0, configuration skx; bundled BLIS 358e689cadd6757f564a2992cf46a2f7d6fa6bb0; built with ./configure --prefix=/home/ningyuan/projects/t4a_bench/workspace/tcontract-benchmark/target/tblis-v2.0-beta2 --with-blis-config-family=skx (cmake, Unix Makefiles, Release); libtblis.so sha256 a7ddb0fba1fcaf1d)
- harness commit: `7a3a6e365380feab1096034f34a0d1acdfe9311f`
- toolkit commit: `fb9b11c9908df363edf9ab5ebd6a5d3a94ff6c01`
- measured binary SHA-256: `bdccfa90f91ea8e60dfbb1d98a7faf3e03532516fbc2c62da09f92e8dd5af09a`
- timing policy: v2, median of 5 reps, priming 1500 ms (time-based, identical on every row)
- guards: idle window 3 s, max busy 5.0% including SMT siblings, 3 attempts
- command: `scripts/v2/record_run.py zqcbench epyc-9575f zqcbench --external-provider-json target/tblis-providers.json --aa 2 --reps 5 --prime-ms 1500 --label pub-20261223-zqcbench-56abe0d7`
- raw data: `data/v2-results/zqcbench/epyc-9575f/zqcbench/20261223T114818Z-pub-20261223-zqcbench-56abe0d7/`

**What was measured**

The `ZQCBench seed manifest: binary contractions at reference extents` workload, declared in `benchmarks/suites-v2/zqcbench.yaml`: its blind spots and the notes for each engine row live there, once, rather than being repeated on every page. The lines below are what this run itself recorded.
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
  - 1T: min 3340071 kHz, mean 3349836.865 kHz, median 3350572.0 kHz; max 43.625 °C; observer `8-63, 72-127`; no frequency floor declared (2 cell(s), 3617 sample(s))
  - 4T: min 1772909 kHz, mean 3336529.446 kHz, median 3343119.5 kHz; max 48.125 °C; observer `8-63, 72-127`; no frequency floor declared (2 cell(s), 1487 sample(s))
</details>
