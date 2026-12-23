<!-- generated from data/v2-results/per-shape/epyc-9575f/per-shape/20261223T133852Z-pub-20261223-per-shape-56abe0d7/report.md by scripts/publish_report.py; the report below is the source of truth -->

# `per-shape` on `epyc-9575f`

## Summary

- hardware: `AMD EPYC 9575F 64-Core Processor`, `128` logical CPUs, L3 `256 MiB (8 instances)`, profile `epyc-9575f`, host `helium`
- timestamp: `2026-12-23T13:43:43.447208Z`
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
Spread guide (computed from this run's own rows): per-engine between-start range median 1.70%, worst 13.97% among cells of 1 us or more (a sub-microsecond row is timer and scheduler jitter, not kernel time); 10 of 84 engine cells exceed 5% and carry `!`; median within-process relative SD 0.57%. A cell whose `±`, `W` or between-start range (the magnitude behind `!` and `p`) is as large as the difference you are reading is not evidence of a regression.
Per-start ratios and every chronological sample are in the run directory named in the provenance section below (`run*.csv`).
How a cell, its `±`/`W` and its `vs` marks are decided, and what they cannot show: [measurement scope](https://github.com/tensor4all/campaign-toolkit/blob/main/docs/measurement-scope.md).
</details>

<details open markdown="1">
<summary><code>ij_jk_ik_f64_n64</code>: f64</summary>

### ij_jk_ik_f64_n64, per-shape

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | tblis 1T | vs `tblis` 1T | notes 1T | plan 4T | tblis 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|
| `ij_jk_ik_f64_n64/n1/b1` | 0.0056895 ± 5.58614e-05 (W 3.04599e-05) | 0.023049 ± 5.65685e-05 (W 0.00108976) | 🔵 tcontract 4.05× faster than `tblis` | dispatch-dominated (row under 20 us) | 0.002665 ± 7.07107e-06 (W 1.84588e-05) | 0.018879 ± 2.82843e-05 (W 0.000310543) | 🔵 tcontract 7.08× faster than `tblis` | dispatch-dominated (row under 20 us) |

Not applicable to this population's shapes and reported as skipped: `ij_jk_ik_f64_n64/1`.

</details>

<details open markdown="1">
<summary><code>ij_jk_kl_il_n64</code>: f64</summary>

### ij_jk_kl_il_n64, per-shape

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | tblis 1T | vs `tblis` 1T | notes 1T | plan 4T | tblis 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|
| `ij_jk_kl_il_n64/n1/b1` | 0.0114645 ± 4.87904e-05 (W 2.81578e-05) | 0.047278 ± 0.0018809 (W 0.000892375) | 🔵 tcontract 4.12× faster than `tblis` | `!` between-start range over 5%; dispatch-dominated (row under 20 us) | 0.005729 ± 2.82843e-05 (W 7.4995e-05) | 0.037739 ± 0.00127279 (W 0.000764827) | 🔵 tcontract 6.59× faster than `tblis` | dispatch-dominated (row under 20 us) |

Not applicable to this population's shapes and reported as skipped: `ij_jk_kl_il_n64/1`.

</details>

<details open markdown="1">
<summary><code>ijk_jkl_il_8x16x8</code>: f64</summary>

### ijk_jkl_il_8x16x8, per-shape

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | tblis 1T | vs `tblis` 1T | notes 1T | plan 4T | tblis 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|
| `ijk_jkl_il_8x16x8/n1/b1` | 0.00043 ± 0 (W 5.47723e-06) | 0.0097445 ± 9.12168e-05 (W 0.000302239) | 🔵 tcontract 22.66× faster than `tblis` | dispatch-dominated (row under 20 us) | 0.000455 ± 7.07107e-06 (W 8.53553e-06) | 0.0153595 ± 0.000340118 (W 0.000298593) | 🔵 tcontract 33.76× faster than `tblis` | dispatch-dominated (row under 20 us) |

Not applicable to this population's shapes and reported as skipped: `ijk_jkl_il_8x16x8/1`.

</details>

<details open markdown="1">
<summary><code>ikb_knb_inb_n16_b16</code>: f64</summary>

### ikb_knb_inb_n16_b16, per-shape

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | tblis 1T | vs `tblis` 1T | notes 1T | plan 4T | tblis 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|
| `ikb_knb_inb_n16_b16/n1/b1` | 0.00369 ± 1.41421e-05 (W 1.10714e-05) | 0.070392 ± 0.0010253 (W 0.000571349) | 🔵 tcontract 19.08× faster than `tblis` | dispatch-dominated (row under 20 us) | 0.00181 ± 2.82843e-05 (W 3.18206e-05) | 0.13706 ± 0.00251094 (W 0.000746001) | 🔵 tcontract 75.72× faster than `tblis` | dispatch-dominated (row under 20 us) |

Not applicable to this population's shapes and reported as skipped: `ikb_knb_inb_n16_b16/1`.

</details>

<details open markdown="1">
<summary><code>ikb_knb_inb_n16_b256</code>: f64</summary>

### ikb_knb_inb_n16_b256, per-shape

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | tblis 1T | vs `tblis` 1T | notes 1T | plan 4T | tblis 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|
| `ikb_knb_inb_n16_b256/n1/b1` | 0.060767 ± 0.000961665 (W 0.000165685) | 1.0936 ± 0.0139859 (W 0.00343083) | 🔵 tcontract 18.00× faster than `tblis` |  | 0.0153995 ± 0.00011243 (W 3.86149e-05) | 0.713051 ± 0.002885 (W 0.0028953) | 🔵 tcontract 46.30× faster than `tblis` | dispatch-dominated (row under 20 us) |

Not applicable to this population's shapes and reported as skipped: `ikb_knb_inb_n16_b256/1`.

</details>

<details open markdown="1">
<summary><code>ikb_knb_inb_n16_b64</code>: f64</summary>

### ikb_knb_inb_n16_b64, per-shape

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | tblis 1T | vs `tblis` 1T | notes 1T | plan 4T | tblis 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|
| `ikb_knb_inb_n16_b64/n1/b1` | 0.0144995 ± 0.000168999 (W 1.88458e-05) | 0.273753 ± 0.0038403 (W 0.0013695) | 🔵 tcontract 18.88× faster than `tblis` | dispatch-dominated (row under 20 us) | 0.004545 ± 2.12132e-05 (W 1.79638e-05) | 0.539133 ± 0.0141054 (W 0.00243188) | 🔵 tcontract 118.62× faster than `tblis` | dispatch-dominated (row under 20 us) |

Not applicable to this population's shapes and reported as skipped: `ikb_knb_inb_n16_b64/1`.

</details>

<details open markdown="1">
<summary><code>ikb_knb_inb_n2_b16</code>: f64</summary>

### ikb_knb_inb_n2_b16, per-shape

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | tblis 1T | vs `tblis` 1T | notes 1T | plan 4T | tblis 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|
| `ikb_knb_inb_n2_b16/n1/b1` | 0.00016 ± 0 (W 4.97468e-06) | 0.053483 ± 0.000997021 (W 5.36974e-05) | 🔵 tcontract 334.27× faster than `tblis` | dispatch-dominated (row under 20 us) | 0.000185 ± 7.07107e-06 (W 7.58288e-06) | 0.022739 ± 0.00181019 (W 0.00202477) | 🔵 tcontract 122.91× faster than `tblis` | `!` between-start range over 5%; `p` position effect over 5%; dispatch-dominated (row under 20 us) |

Not applicable to this population's shapes and reported as skipped: `ikb_knb_inb_n2_b16/1`.

</details>

<details open markdown="1">
<summary><code>ikb_knb_inb_n2_b256</code>: f64</summary>

### ikb_knb_inb_n2_b256, per-shape

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | tblis 1T | vs `tblis` 1T | notes 1T | plan 4T | tblis 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|
| `ikb_knb_inb_n2_b256/n1/b1` | 0.00037 ± 0 (W 5.11704e-06) | 0.819116 ± 0.0132795 (W 0.00101186) | 🔵 tcontract 2213.83× faster than `tblis` | dispatch-dominated (row under 20 us) | 0.000405 ± 7.07107e-06 (W 6.27415e-06) | 0.253215 ± 0.00310349 (W 0.00742812) | 🔵 tcontract 625.22× faster than `tblis` | dispatch-dominated (row under 20 us) |

Not applicable to this population's shapes and reported as skipped: `ikb_knb_inb_n2_b256/1`.

</details>

<details open markdown="1">
<summary><code>ikb_knb_inb_n2_b64</code>: f64</summary>

### ikb_knb_inb_n2_b64, per-shape

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | tblis 1T | vs `tblis` 1T | notes 1T | plan 4T | tblis 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|
| `ikb_knb_inb_n2_b64/n1/b1` | 0.00021 ± 0 (W 4.97468e-06) | 0.206292 ± 0.00243174 (W 0.000641898) | 🔵 tcontract 982.34× faster than `tblis` | dispatch-dominated (row under 20 us) | 0.000225 ± 7.07107e-06 (W 4.97468e-06) | 0.069972 ± 0.00106773 (W 0.0037411) | 🔵 tcontract 310.99× faster than `tblis` | dispatch-dominated (row under 20 us) |

Not applicable to this population's shapes and reported as skipped: `ikb_knb_inb_n2_b64/1`.

</details>

<details open markdown="1">
<summary><code>ikb_knb_inb_n4_b16</code>: f64</summary>

### ikb_knb_inb_n4_b16, per-shape

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | tblis 1T | vs `tblis` 1T | notes 1T | plan 4T | tblis 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|
| `ikb_knb_inb_n4_b16/n1/b1` | 0.000295 ± 2.12132e-05 (W 2.23607e-06) | 0.054538 ± 0.000707107 (W 0.000483785) | 🔵 tcontract 184.87× faster than `tblis` | `!` between-start range over 5%; dispatch-dominated (row under 20 us) | 0.0003 ± 0 (W 4.47214e-06) | 0.045148 ± 0.000282843 (W 0.00156258) | 🔵 tcontract 150.49× faster than `tblis` | dispatch-dominated (row under 20 us) |

Not applicable to this population's shapes and reported as skipped: `ikb_knb_inb_n4_b16/1`.

</details>

<details open markdown="1">
<summary><code>ikb_knb_inb_n4_b256</code>: f64</summary>

### ikb_knb_inb_n4_b256, per-shape

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | tblis 1T | vs `tblis` 1T | notes 1T | plan 4T | tblis 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|
| `ikb_knb_inb_n4_b256/n1/b1` | 0.002505 ± 0.000247487 (W 1.76446e-05) | 0.847395 ± 0.0134767 (W 0.000734032) | 🔵 tcontract 338.28× faster than `tblis` | `!` between-start range over 5%; `p` position effect over 5%; dispatch-dominated (row under 20 us) | 0.00234 ± 9.89949e-05 (W 1.5068e-05) | 0.258544 ± 0.00614476 (W 0.00424801) | 🔵 tcontract 110.49× faster than `tblis` | `!` between-start range over 5%; dispatch-dominated (row under 20 us) |

Not applicable to this population's shapes and reported as skipped: `ikb_knb_inb_n4_b256/1`.

</details>

<details open markdown="1">
<summary><code>ikb_knb_inb_n4_b64</code>: f64</summary>

### ikb_knb_inb_n4_b64, per-shape

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | tblis 1T | vs `tblis` 1T | notes 1T | plan 4T | tblis 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|
| `ikb_knb_inb_n4_b64/n1/b1` | 0.000735 ± 6.36396e-05 (W 7.71883e-06) | 0.213641 ± 0.00274287 (W 0.000727571) | 🔵 tcontract 290.67× faster than `tblis` | `!` between-start range over 5%; `p` position effect over 5%; dispatch-dominated (row under 20 us) | 0.00072 ± 2.82843e-05 (W 4.1833e-06) | 0.0688075 ± 0.00101753 (W 0.00240257) | 🔵 tcontract 95.57× faster than `tblis` | `!` between-start range over 5%; dispatch-dominated (row under 20 us) |

Not applicable to this population's shapes and reported as skipped: `ikb_knb_inb_n4_b64/1`.

</details>

<details open markdown="1">
<summary><code>ikb_knb_inb_n8_b16</code>: f64</summary>

### ikb_knb_inb_n8_b16, per-shape

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | tblis 1T | vs `tblis` 1T | notes 1T | plan 4T | tblis 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|
| `ikb_knb_inb_n8_b16/n1/b1` | 0.000985 ± 7.07107e-06 (W 8.00767e-06) | 0.0585425 ± 0.000911461 (W 6.47757e-05) | 🔵 tcontract 59.43× faster than `tblis` | dispatch-dominated (row under 20 us) | 0.001025 ± 2.12132e-05 (W 5.11704e-06) | 0.12579 ± 0.00294864 (W 0.00145848) | 🔵 tcontract 122.72× faster than `tblis` | dispatch-dominated (row under 20 us) |

Not applicable to this population's shapes and reported as skipped: `ikb_knb_inb_n8_b16/1`.

</details>

<details open markdown="1">
<summary><code>ikb_knb_inb_n8_b256</code>: f64</summary>

### ikb_knb_inb_n8_b256, per-shape

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | tblis 1T | vs `tblis` 1T | notes 1T | plan 4T | tblis 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|
| `ikb_knb_inb_n8_b256/n1/b1` | 0.013349 ± 0.000113137 (W 2.01635e-05) | 0.904473 ± 0.0142404 (W 0.00134533) | 🔵 tcontract 67.76× faster than `tblis` | dispatch-dominated (row under 20 us) | 0.0044845 ± 2.05061e-05 (W 2.76644e-05) | 0.270594 ± 0.000346482 (W 0.00317634) | 🔵 tcontract 60.34× faster than `tblis` | dispatch-dominated (row under 20 us) |

Not applicable to this population's shapes and reported as skipped: `ikb_knb_inb_n8_b256/1`.

</details>

<details open markdown="1">
<summary><code>ikb_knb_inb_n8_b64</code>: f64</summary>

### ikb_knb_inb_n8_b64, per-shape

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | tblis 1T | vs `tblis` 1T | notes 1T | plan 4T | tblis 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|
| `ikb_knb_inb_n8_b64/n1/b1` | 0.0036 ± 1.41421e-05 (W 5.6745e-06) | 0.228475 ± 0.00296207 (W 0.001006) | 🔵 tcontract 63.47× faster than `tblis` | dispatch-dominated (row under 20 us) | 0.0018595 ± 7.07107e-07 (W 3.68906e-05) | 0.166079 ± 0.000614476 (W 0.000824582) | 🔵 tcontract 89.31× faster than `tblis` | dispatch-dominated (row under 20 us) |

Not applicable to this population's shapes and reported as skipped: `ikb_knb_inb_n8_b64/1`.

</details>

<details markdown="1">
<summary><code>ij_jk_ik_c64_n32</code>: c64</summary>

### ij_jk_ik_c64_n32, per-shape

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | tblis 1T | vs `tblis` 1T | notes 1T | plan 4T | tblis 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|
| `ij_jk_ik_c64_n32/n1/b1` | 0.003085 ± 7.07107e-06 (W 7.39795e-06) | 0.0114845 ± 7.84889e-05 (W 6.64918e-05) | 🔵 tcontract 3.72× faster than `tblis` | dispatch-dominated (row under 20 us) | 0.001865 ± 3.53553e-05 (W 2.36814e-05) | 0.0143295 ± 7.14178e-05 (W 0.000409992) | 🔵 tcontract 7.68× faster than `tblis` | dispatch-dominated (row under 20 us) |

Not applicable to this population's shapes and reported as skipped: `ij_jk_ik_c64_n32/1`.

</details>

<details markdown="1">
<summary><code>mps_chain_L32_chi16</code>: c64</summary>

### mps_chain_L32_chi16, per-shape

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | tblis 1T | vs `tblis` 1T | notes 1T | plan 4T | tblis 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|
| `mps_chain_L32_chi16/n1/b1` | 0.064642 ± 0.000148492 (W 0.000636994) | 0.47675 ± 0.00318198 (W 0.00106072) | 🔵 tcontract 7.38× faster than `tblis` |  | 0.097951 ± 0.000120208 (W 0.00064954) | 0.800952 ± 0.00488611 (W 0.00324332) | 🔵 tcontract 8.18× faster than `tblis` |  |

Not applicable to this population's shapes and reported as skipped: `mps_chain_L32_chi16/1`.

</details>

<details markdown="1">
<summary><code>mps_chain_L32_chi32</code>: c64</summary>

### mps_chain_L32_chi32, per-shape

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | tblis 1T | vs `tblis` 1T | notes 1T | plan 4T | tblis 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|
| `mps_chain_L32_chi32/n1/b1` | 0.392884 ± 0.000905097 (W 0.00191106) | 1.07562 ± 0.000494975 (W 0.000827539) | 🔵 tcontract 2.74× faster than `tblis` |  | 0.193797 ± 0.000700036 (W 0.00117644) | 1.0887 ± 0.0215583 (W 0.00596109) | 🔵 tcontract 5.62× faster than `tblis` |  |

Not applicable to this population's shapes and reported as skipped: `mps_chain_L32_chi32/1`.

</details>

<details markdown="1">
<summary><code>mps_chain_L32_chi4</code>: c64</summary>

### mps_chain_L32_chi4, per-shape

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | tblis 1T | vs `tblis` 1T | notes 1T | plan 4T | tblis 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|
| `mps_chain_L32_chi4/n1/b1` | 0.020629 ± 2.82843e-05 (W 0.000105677) | 0.314777 ± 0.00436992 (W 0.000531646) | 🔵 tcontract 15.26× faster than `tblis` |  | 0.0225345 ± 0.000515481 (W 0.000176249) | 0.676717 ± 0.0264239 (W 0.00425958) | 🔵 tcontract 30.03× faster than `tblis` | `!` between-start range over 5% |

Not applicable to this population's shapes and reported as skipped: `mps_chain_L32_chi4/1`.

</details>

<details markdown="1">
<summary><code>mps_chain_L32_chi64</code>: c64</summary>

### mps_chain_L32_chi64, per-shape

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | tblis 1T | vs `tblis` 1T | notes 1T | plan 4T | tblis 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|
| `mps_chain_L32_chi64/n1/b1` | 3.43152 ± 0.00316077 (W 0.00450158) | 4.53421 ± 0.0218553 (W 0.00629685) | 🔵 tcontract 1.32× faster than `tblis` |  | 1.3093 ± 0.00935502 (W 0.0068266) | 2.17389 ± 0.0254686 (W 0.00614948) | 🔵 tcontract 1.66× faster than `tblis` |  |

Not applicable to this population's shapes and reported as skipped: `mps_chain_L32_chi64/1`.

</details>

<details markdown="1">
<summary><code>mps_chain_L32_chi8</code>: c64</summary>

### mps_chain_L32_chi8, per-shape

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | tblis 1T | vs `tblis` 1T | notes 1T | plan 4T | tblis 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|
| `mps_chain_L32_chi8/n1/b1` | 0.0372835 ± 6.36396e-06 (W 0.000292423) | 0.340461 ± 0.00450356 (W 0.000861703) | 🔵 tcontract 9.13× faster than `tblis` |  | 0.0390335 ± 0.000501339 (W 0.000251273) | 0.704141 ± 0.0273226 (W 0.00175724) | 🔵 tcontract 18.04× faster than `tblis` | `!` between-start range over 5% |

Not applicable to this population's shapes and reported as skipped: `mps_chain_L32_chi8/1`.

</details>

Repeated process sets describe observed repeatability under the recorded order schedule; they are not a paired baseline/candidate experiment and do not establish equal performance between engines.

## Measurement conditions and provenance

<details markdown="1">
<summary>What this run measured, how, and on what hardware</summary>

- tprims rows: `tprims` (the provider in the measured revision; see library above)
- external providers: `tblis` 2.0 @ `b16a732939d8454021e0a0f0097cf1cc1dd3ab19` tag `v2.0-beta2` sha256 `a7ddb0fba1fcaf1d5b5661e2e3e9bdfaa6e718db48d692be4e1e98ce6dc09970` (TBLIS 2.0, configuration skx; bundled BLIS 358e689cadd6757f564a2992cf46a2f7d6fa6bb0; built with ./configure --prefix=/home/ningyuan/projects/t4a_bench/workspace/tcontract-benchmark/target/tblis-v2.0-beta2 --with-blis-config-family=skx (cmake, Unix Makefiles, Release); libtblis.so sha256 a7ddb0fba1fcaf1d)
- harness commit: `7a3a6e365380feab1096034f34a0d1acdfe9311f`
- toolkit commit: `fb9b11c9908df363edf9ab5ebd6a5d3a94ff6c01`
- measured binary SHA-256: `2ef1c1c8ee11a508b8b6831c2627f21ee4567294117ce48a97cfbbdaf163c259`
- timing policy: v2, median of 5 reps, priming 1500 ms (time-based, identical on every row)
- guards: idle window 3 s, max busy 5.0% including SMT siblings, 3 attempts
- command: `scripts/v2/record_run.py per-shape epyc-9575f per-shape --external-provider-json target/tblis-providers.json --aa 2 --reps 5 --prime-ms 1500 --label pub-20261223-per-shape-56abe0d7`
- raw data: `data/v2-results/per-shape/epyc-9575f/per-shape/20261223T133852Z-pub-20261223-per-shape-56abe0d7/`

**What was measured**

The `per-shape contraction set` workload, declared in `benchmarks/suites-v2/per-shape.yaml`: its blind spots and the notes for each engine row live there, once, rather than being repeated on every page. The lines below are what this run itself recorded.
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
  - 1T: min 3347645 kHz, mean 3355171.548 kHz, median 3355333.5 kHz; max 41.85 °C; observer `8-63, 72-127`; no frequency floor declared (2 cell(s), 124 sample(s))
  - 4T: min 3300000 kHz, mean 3337309.325 kHz, median 3342458.5 kHz; max 41.875 °C; observer `8-63, 72-127`; no frequency floor declared (2 cell(s), 124 sample(s))
</details>
