<!-- generated from data/v2-results/tcbench/epyc-9575f/tcbench/20261223T134355Z-pub-20261223-tcbench-56abe0d7/report.md by scripts/publish_report.py; the report below is the source of truth -->

# `tcbench` on `epyc-9575f`

## Summary

- hardware: `AMD EPYC 9575F 64-Core Processor`, `128` logical CPUs, L3 `256 MiB (8 instances)`, profile `epyc-9575f`, host `helium`
- timestamp: `2026-12-23T14:30:05.764415Z`
- tcontract-rs commit: `56abe0d754e399e1a91e343ea57bef6048788f25`, features `blas, tblis`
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
Each process retains 5 chronological calls; 3 complete process sets were declared and recorded.
Spread guide (computed from this run's own rows): per-engine between-start range median 0.93%, worst 36.64% among cells of 1 us or more (a sub-microsecond row is timer and scheduler jitter, not kernel time); 38 of 588 engine cells exceed 5% and carry `!`; median within-process relative SD 0.25%. A cell whose `±`, `W` or between-start range (the magnitude behind `!` and `p`) is as large as the difference you are reading is not evidence of a regression.
Per-start ratios and every chronological sample are in the run directory named in the provenance section below (`run*.csv`).
How a cell, its `±`/`W` and its `vs` marks are decided, and what they cannot show: [measurement scope](https://github.com/tensor4all/campaign-toolkit/blob/main/docs/measurement-scope.md).
</details>

<details open markdown="1">
<summary><code>abc-bk-akc</code>: f64</summary>

### abc-bk-akc, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abc-bk-akc/n1/b1` | 0.349086 ± 0.00190768 (W 0.00125129) | 0.927401 ± 0.0057895 (W 0.00619085) | 0.682881 ± 0.00713916 (W 0.0228275) | 🔵 tcontract 2.66× faster than `ttgt` | 🔵 tcontract 1.96× faster than `tblis` |  | 0.091666 ± 0.00114786 (W 0.00163957) | 0.593825 ± 0.0272962 (W 0.008815) | 0.207662 ± 0.00200382 (W 0.00670896) | 🔵 tcontract 6.48× faster than `ttgt` | 🔵 tcontract 2.27× faster than `tblis` | `!` between-start range over 5% |

</details>

<details open markdown="1">
<summary><code>abcijk-eiab-jkec</code>: f64</summary>

### abcijk-eiab-jkec, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-eiab-jkec/n1/b1` | 1.5133 ± 0.0150227 (W 0.00230148) | 4.7635 ± 0.0343661 (W 0.00712767) | 1.82442 ± 0.0103847 (W 0.00791651) | 🔵 tcontract 3.15× faster than `ttgt` | 🔵 tcontract 1.21× faster than `tblis` |  | 0.388614 ± 0.00371164 (W 0.00224177) | 2.82684 ± 0.0223007 (W 0.00607669) | 0.47235 ± 0.0170367 (W 0.00180969) | 🔵 tcontract 7.27× faster than `ttgt` | 🔵 tcontract 1.22× faster than `tblis` | `!` between-start range over 5% |

</details>

<details open markdown="1">
<summary><code>abcijk-eiac-jkeb</code>: f64</summary>

### abcijk-eiac-jkeb, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-eiac-jkeb/n1/b1` | 1.49772 ± 0.0154681 (W 0.00197299) | 5.25053 ± 0.0639004 (W 0.0128558) | 3.20931 ± 0.0172451 (W 0.00709956) | 🔵 tcontract 3.51× faster than `ttgt` | 🔵 tcontract 2.14× faster than `tblis` |  | 0.379524 ± 0.00113144 (W 0.00157) | 3.23841 ± 0.0658632 (W 0.00788731) | 0.848704 ± 0.0103251 (W 0.00217795) | 🔵 tcontract 8.53× faster than `ttgt` | 🔵 tcontract 2.24× faster than `tblis` |  |

</details>

<details open markdown="1">
<summary><code>abcijk-eibc-jkea</code>: f64</summary>

### abcijk-eibc-jkea, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-eibc-jkea/n1/b1` | 1.62388 ± 0.00460724 (W 0.00239375) | 5.50203 ± 0.0405028 (W 0.00919052) | 1.94833 ± 0.00260801 (W 0.00324333) | 🔵 tcontract 3.39× faster than `ttgt` | 🔵 tcontract 1.20× faster than `tblis` |  | 0.411893 ± 0.00443689 (W 0.00130074) | 3.69487 ± 0.0203811 (W 0.00894963) | 0.518729 ± 0.00426929 (W 0.0026953) | 🔵 tcontract 8.97× faster than `ttgt` | 🔵 tcontract 1.26× faster than `tblis` |  |

</details>

<details open markdown="1">
<summary><code>abcijk-ejab-ikec</code>: f64</summary>

### abcijk-ejab-ikec, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-ejab-ikec/n1/b1` | 1.51033 ± 0.0237217 (W 0.0021784) | 4.72482 ± 0.0341353 (W 0.00708436) | 3.72399 ± 0.0460016 (W 0.00741974) | 🔵 tcontract 3.13× faster than `ttgt` | 🔵 tcontract 2.47× faster than `tblis` |  | 0.381314 ± 0.000976542 (W 0.0016384) | 2.71419 ± 0.0235283 (W 0.0126758) | 0.968789 ± 0.00588998 (W 0.00303041) | 🔵 tcontract 7.12× faster than `ttgt` | 🔵 tcontract 2.54× faster than `tblis` |  |

</details>

<details open markdown="1">
<summary><code>abcijk-ejac-ikeb</code>: f64</summary>

### abcijk-ejac-ikeb, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-ejac-ikeb/n1/b1` | 1.49251 ± 0.0037305 (W 0.00156552) | 5.18791 ± 0.0547006 (W 0.00906201) | 3.11204 ± 0.0165292 (W 0.00665936) | 🔵 tcontract 3.48× faster than `ttgt` | 🔵 tcontract 2.09× faster than `tblis` |  | 0.375184 ± 0.00093723 (W 0.00135116) | 3.17773 ± 0.0631032 (W 0.0112389) | 0.802046 ± 0.0118658 (W 0.00234376) | 🔵 tcontract 8.47× faster than `ttgt` | 🔵 tcontract 2.14× faster than `tblis` |  |

</details>

<details open markdown="1">
<summary><code>abcijk-ejbc-ikea</code>: f64</summary>

### abcijk-ejbc-ikea, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-ejbc-ikea/n1/b1` | 1.6315 ± 0.00896168 (W 0.00168318) | 5.63215 ± 0.138961 (W 0.0117645) | 2.06368 ± 0.0176987 (W 0.00351637) | 🔵 tcontract 3.45× faster than `ttgt` | 🔵 tcontract 1.26× faster than `tblis` |  | 0.412303 ± 0.00392393 (W 0.00172546) | 3.74368 ± 0.104517 (W 0.0103816) | 0.549927 ± 0.0035511 (W 0.00158449) | 🔵 tcontract 9.08× faster than `ttgt` | 🔵 tcontract 1.33× faster than `tblis` | `!` between-start range over 5% |

</details>

<details open markdown="1">
<summary><code>abcijk-ekab-ijec</code>: f64</summary>

### abcijk-ekab-ijec, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-ekab-ijec/n1/b1` | 1.51116 ± 0.00747985 (W 0.00124223) | 4.76317 ± 0.00917322 (W 0.0168825) | 1.82366 ± 0.0102268 (W 0.00364035) | 🔵 tcontract 3.15× faster than `ttgt` | 🔵 tcontract 1.21× faster than `tblis` |  | 0.382744 ± 0.0017425 (W 0.00174114) | 2.78125 ± 0.0292867 (W 0.011101) | 0.46894 ± 0.0158869 (W 0.0022564) | 🔵 tcontract 7.27× faster than `ttgt` | 🔵 tcontract 1.23× faster than `tblis` | `!` between-start range over 5% |

</details>

<details open markdown="1">
<summary><code>abcijk-ekac-ijeb</code>: f64</summary>

### abcijk-ekac-ijeb, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-ekac-ijeb/n1/b1` | 1.50127 ± 0.00389412 (W 0.00207056) | 5.86244 ± 0.055568 (W 0.0270246) | 3.18918 ± 0.02259 (W 0.00993434) | 🔵 tcontract 3.90× faster than `ttgt` | 🔵 tcontract 2.12× faster than `tblis` |  | 0.377945 ± 0.000913583 (W 0.0014803) | 3.8423 ± 0.0173473 (W 0.0153993) | 0.845416 ± 0.00799589 (W 0.00296476) | 🔵 tcontract 10.17× faster than `ttgt` | 🔵 tcontract 2.24× faster than `tblis` |  |

</details>

<details open markdown="1">
<summary><code>abcijk-ekbc-ijea</code>: f64</summary>

### abcijk-ekbc-ijea, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-ekbc-ijea/n1/b1` | 1.62801 ± 0.00923464 (W 0.00158925) | 5.44001 ± 0.0524373 (W 0.0261314) | 2.08596 ± 0.0119178 (W 0.00401417) | 🔵 tcontract 3.34× faster than `ttgt` | 🔵 tcontract 1.28× faster than `tblis` |  | 0.413163 ± 0.00719861 (W 0.00307664) | 3.6016 ± 0.0191941 (W 0.00821572) | 0.548997 ± 0.00465263 (W 0.000950353) | 🔵 tcontract 8.72× faster than `ttgt` | 🔵 tcontract 1.33× faster than `tblis` |  |

</details>

<details open markdown="1">
<summary><code>abcijk-ijma-mkbc</code>: f64</summary>

### abcijk-ijma-mkbc, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-ijma-mkbc/n1/b1` | 1.60572 ± 0.0162248 (W 0.00183508) | 21.4954 ± 0.116592 (W 0.0161219) | 2.0736 ± 0.0122895 (W 0.00334895) | 🔵 tcontract 13.39× faster than `ttgt` | 🔵 tcontract 1.29× faster than `tblis` |  | 0.411053 ± 0.00333836 (W 0.00187847) | 19.689 ± 0.213146 (W 0.0261297) | 0.552797 ± 0.0021943 (W 0.00174927) | 🔵 tcontract 47.90× faster than `ttgt` | 🔵 tcontract 1.34× faster than `tblis` |  |

</details>

<details open markdown="1">
<summary><code>abcijk-ijmb-mkac</code>: f64</summary>

### abcijk-ijmb-mkac, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-ijmb-mkac/n1/b1` | 1.49239 ± 0.012169 (W 0.00129605) | 20.2443 ± 0.241351 (W 0.024338) | 3.19076 ± 0.0274739 (W 0.00450766) | 🔵 tcontract 13.57× faster than `ttgt` | 🔵 tcontract 2.14× faster than `tblis` |  | 0.376975 ± 0.000345881 (W 0.00219059) | 18.3916 ± 0.144407 (W 0.0179192) | 0.848455 ± 0.00426662 (W 0.00299542) | 🔵 tcontract 48.79× faster than `ttgt` | 🔵 tcontract 2.25× faster than `tblis` |  |

</details>

<details open markdown="1">
<summary><code>abcijk-ijmc-mkab</code>: f64</summary>

### abcijk-ijmc-mkab, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-ijmc-mkab/n1/b1` | 1.49924 ± 0.0214848 (W 0.00144112) | 20.7642 ± 0.17614 (W 0.0902134) | 1.82359 ± 0.010432 (W 0.00775897) | 🔵 tcontract 13.85× faster than `ttgt` | 🔵 tcontract 1.22× faster than `tblis` |  | 0.382315 ± 0.00200648 (W 0.0016815) | 18.7502 ± 0.0502744 (W 0.0247855) | 0.469141 ± 0.015325 (W 0.00177829) | 🔵 tcontract 49.04× faster than `ttgt` | 🔵 tcontract 1.23× faster than `tblis` | `!` between-start range over 5% |

</details>

<details open markdown="1">
<summary><code>abcijk-ikma-mjbc</code>: f64</summary>

### abcijk-ikma-mjbc, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-ikma-mjbc/n1/b1` | 1.62588 ± 0.00619331 (W 0.00197138) | 23.7314 ± 0.930284 (W 0.0228925) | 2.0905 ± 0.0140954 (W 0.00623825) | 🔵 tcontract 14.60× faster than `ttgt` | 🔵 tcontract 1.29× faster than `tblis` | `!` between-start range over 5% | 0.414453 ± 0.00543645 (W 0.00199922) | 22.8447 ± 0.527539 (W 0.0331489) | 0.553667 ± 0.00309115 (W 0.00175245) | 🔵 tcontract 55.12× faster than `ttgt` | 🔵 tcontract 1.34× faster than `tblis` |  |

</details>

<details open markdown="1">
<summary><code>abcijk-ikmb-mjac</code>: f64</summary>

### abcijk-ikmb-mjac, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-ikmb-mjac/n1/b1` | 1.49431 ± 0.0129977 (W 0.000964544) | 21.5638 ± 0.208291 (W 0.014549) | 3.1168 ± 0.00520695 (W 0.00864628) | 🔵 tcontract 14.43× faster than `ttgt` | 🔵 tcontract 2.09× faster than `tblis` |  | 0.375344 ± 0.000845086 (W 0.00164392) | 19.8193 ± 0.503382 (W 0.0394626) | 0.800117 ± 0.0127822 (W 0.00257808) | 🔵 tcontract 52.80× faster than `ttgt` | 🔵 tcontract 2.13× faster than `tblis` | `!` between-start range over 5% |

</details>

<details open markdown="1">
<summary><code>abcijk-ikmc-mjab</code>: f64</summary>

### abcijk-ikmc-mjab, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-ikmc-mjab/n1/b1` | 1.51125 ± 0.0253651 (W 0.00253224) | 22.2723 ± 0.173967 (W 0.042758) | 3.7147 ± 0.0397704 (W 0.00458781) | 🔵 tcontract 14.74× faster than `ttgt` | 🔵 tcontract 2.46× faster than `tblis` |  | 0.382784 ± 0.00220276 (W 0.0015414) | 20.3316 ± 0.250185 (W 0.0235074) | 0.970069 ± 0.00321187 (W 0.00261887) | 🔵 tcontract 53.12× faster than `ttgt` | 🔵 tcontract 2.53× faster than `tblis` |  |

</details>

<details open markdown="1">
<summary><code>abcijk-jkma-mibc</code>: f64</summary>

### abcijk-jkma-mibc, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-jkma-mibc/n1/b1` | 1.62654 ± 0.00628434 (W 0.00276026) | 74.8577 ± 15.8018 (W 0.0535578) | 1.9511 ± 0.00580393 (W 0.00465991) | 🔵 tcontract 46.02× faster than `ttgt` | 🔵 tcontract 1.20× faster than `tblis` | `!` between-start range over 5%; `p` position effect over 5% | 0.412323 ± 0.00376586 (W 0.00203886) | 44.6321 ± 0.425964 (W 0.0770367) | 0.519508 ± 0.00152542 (W 0.00304497) | 🔵 tcontract 108.25× faster than `ttgt` | 🔵 tcontract 1.26× faster than `tblis` |  |

</details>

<details open markdown="1">
<summary><code>abcijk-jkmb-miac</code>: f64</summary>

### abcijk-jkmb-miac, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-jkmb-miac/n1/b1` | 1.49275 ± 0.0150625 (W 0.00181784) | 58.1258 ± 6.90049 (W 0.0383438) | 3.21267 ± 0.0203908 (W 0.0088089) | 🔵 tcontract 38.94× faster than `ttgt` | 🔵 tcontract 2.15× faster than `tblis` | `!` between-start range over 5%; `p` position effect over 5% | 0.377114 ± 0.00194659 (W 0.00164543) | 43.845 ± 1.12276 (W 0.0512767) | 0.848075 ± 0.0082139 (W 0.00208348) | 🔵 tcontract 116.26× faster than `ttgt` | 🔵 tcontract 2.25× faster than `tblis` |  |

</details>

<details open markdown="1">
<summary><code>abcijk-jkmc-miab</code>: f64</summary>

### abcijk-jkmc-miab, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-jkmc-miab/n1/b1` | 1.52099 ± 0.0172858 (W 0.00241564) | 58.3678 ± 6.60767 (W 0.0516473) | 1.81911 ± 0.00696949 (W 0.00722933) | 🔵 tcontract 38.37× faster than `ttgt` | 🔵 tcontract 1.20× faster than `tblis` | `!` between-start range over 5%; `p` position effect over 5% | 0.385454 ± 0.0057445 (W 0.00189587) | 44.9471 ± 0.493841 (W 0.0713473) | 0.472881 ± 0.0181612 (W 0.00244455) | 🔵 tcontract 116.61× faster than `ttgt` | 🔵 tcontract 1.23× faster than `tblis` | `!` between-start range over 5% |

</details>

<details open markdown="1">
<summary><code>abcs-rc-abrs</code>: f64</summary>

### abcs-rc-abrs, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcs-rc-abrs/n1/b1` | 0.177472 ± 0.00219192 (W 0.000704882) | 0.605294 ± 0.0058071 (W 0.000752629) | 0.607735 ± 0.0127325 (W 0.0217274) | 🔵 tcontract 3.41× faster than `ttgt` | 🔵 tcontract 3.42× faster than `tblis` |  | 0.048478 ± 0.000142945 (W 0.00108474) | 0.358735 ± 0.0283505 (W 0.00186979) | 0.218541 ± 0.00134068 (W 0.00705721) | 🔵 tcontract 7.40× faster than `ttgt` | 🔵 tcontract 4.51× faster than `tblis` | `!` between-start range over 5% |

</details>

<details open markdown="1">
<summary><code>abj-bka-kj</code>: f64</summary>

### abj-bka-kj, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abj-bka-kj/n1/b1` | 1.04879 ± 0.0033954 (W 0.00452887) | 1.25323 ± 0.000682777 (W 0.00217223) | 1.04554 ± 0.0153243 (W 0.0315297) | 🔵 tcontract 1.19× faster than `ttgt` | · |  | 0.181093 ± 0.00148733 (W 0.00125536) | 0.635804 ± 0.00265316 (W 0.00130697) | 0.311567 ± 0.00178942 (W 0.00425859) | 🔵 tcontract 3.51× faster than `ttgt` | 🔵 tcontract 1.72× faster than `tblis` |  |

</details>

<details open markdown="1">
<summary><code>abjc-cbka-kj</code>: f64</summary>

### abjc-cbka-kj, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abjc-cbka-kj/n1/b1` | 0.829055 ± 0.0344767 (W 0.00407518) | 0.625264 ± 0.00165952 (W 0.00127062) | 0.764018 ± 0.0206785 (W 0.0236317) | 🔴 tcontract 1.33× slower than `ttgt` | 🔴 tcontract 1.09× slower than `tblis` (marginal: spread 0.94 of the difference) | `!` between-start range over 5% | 0.121525 ± 0.00188813 (W 0.00146383) | 0.390594 ± 0.00603149 (W 0.0154806) | 0.267899 ± 0.00558445 (W 0.00591239) | 🔵 tcontract 3.21× faster than `ttgt` | 🔵 tcontract 2.20× faster than `tblis` |  |

</details>

<details open markdown="1">
<summary><code>abjc-kbac-jk</code>: f64</summary>

### abjc-kbac-jk, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abjc-kbac-jk/n1/b1` | 0.224831 ± 0.00140685 (W 0.000737637) | 0.619144 ± 0.0094373 (W 0.0018403) | 0.602835 ± 0.0158474 (W 0.0102482) | 🔵 tcontract 2.75× faster than `ttgt` | 🔵 tcontract 2.68× faster than `tblis` | `!` between-start range over 5% | 0.061557 ± 0.000993286 (W 0.00164571) | 0.435032 ± 0.000780406 (W 0.002603) | 0.212941 ± 0.0022906 (W 0.00314092) | 🔵 tcontract 7.07× faster than `ttgt` | 🔵 tcontract 3.46× faster than `tblis` |  |

</details>

<details open markdown="1">
<summary><code>abjcd-dkbac-jk</code>: f64</summary>

### abjcd-dkbac-jk, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abjcd-dkbac-jk/n1/b1` | 1.86705 ± 0.0215023 (W 0.00490428) | 9.68323 ± 0.132766 (W 0.013047) | 4.01009 ± 0.0936356 (W 0.0465632) | 🔵 tcontract 5.19× faster than `ttgt` | 🔵 tcontract 2.15× faster than `tblis` |  | 0.522938 ± 0.0296551 (W 0.0038838) | 8.62127 ± 0.0821253 (W 0.02589) | 1.39172 ± 0.00295612 (W 0.0145786) | 🔵 tcontract 16.49× faster than `ttgt` | 🔵 tcontract 2.66× faster than `tblis` | `!` between-start range over 5% |

</details>

<details open markdown="1">
<summary><code>abrs-qb-aqrs</code>: f64</summary>

### abrs-qb-aqrs, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abrs-qb-aqrs/n1/b1` | 0.171043 ± 0.00195847 (W 0.00083258) | 0.606015 ± 0.00903555 (W 0.00240313) | 0.609595 ± 0.00598585 (W 0.0162735) | 🔵 tcontract 3.54× faster than `ttgt` | 🔵 tcontract 3.56× faster than `tblis` |  | 0.045908 ± 0.000945851 (W 0.00142895) | 0.406563 ± 0.0264485 (W 0.00137753) | 0.214551 ± 0.00194249 (W 0.00452804) | 🔵 tcontract 8.86× faster than `ttgt` | 🔵 tcontract 4.67× faster than `tblis` | `!` between-start range over 5%; `p` position effect over 5% |

</details>

<details open markdown="1">
<summary><code>adbjc-cbdka-kj</code>: f64</summary>

### adbjc-cbdka-kj, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `adbjc-cbdka-kj/n1/b1` | 4.94585 ± 0.117118 (W 0.0151201) | 6.71939 ± 0.0441436 (W 0.0167569) | 6.97879 ± 0.68288 (W 0.0489254) | 🔵 tcontract 1.36× faster than `ttgt` | 🔵 tcontract 1.41× faster than `tblis` (marginal: spread 0.66 of the difference) | `!` between-start range over 5%; `p` position effect over 5% | 1.45525 ± 0.117865 (W 0.0276801) | 5.44277 ± 0.0307272 (W 0.00801141) | 2.17085 ± 0.176557 (W 0.0111805) | 🔵 tcontract 3.74× faster than `ttgt` | 🔵 tcontract 1.49× faster than `tblis` | `!` between-start range over 5%; `p` position effect over 5% |

</details>

<details open markdown="1">
<summary><code>ajb-kba-jk</code>: f64</summary>

### ajb-kba-jk, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ajb-kba-jk/n1/b1` | 0.496269 ± 0.0054546 (W 0.000965442) | 1.18662 ± 0.00142873 (W 0.00198295) | 0.911782 ± 0.0200624 (W 0.0240053) | 🔵 tcontract 2.39× faster than `ttgt` | 🔵 tcontract 1.84× faster than `tblis` |  | 0.131155 ± 0.000942654 (W 0.00149298) | 0.633494 ± 0.00137273 (W 0.000997761) | 0.264289 ± 0.00256146 (W 0.00623997) | 🔵 tcontract 4.83× faster than `ttgt` | 🔵 tcontract 2.02× faster than `tblis` |  |

</details>

<details open markdown="1">
<summary><code>ajbc-ckba-jk</code>: f64</summary>

### ajbc-ckba-jk, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ajbc-ckba-jk/n1/b1` | 0.345346 ± 0.00646125 (W 0.00101721) | 1.92881 ± 0.0303821 (W 0.00459883) | 0.669453 ± 0.00492608 (W 0.0172186) | 🔵 tcontract 5.59× faster than `ttgt` | 🔵 tcontract 1.94× faster than `tblis` |  | 0.097876 ± 0.00297505 (W 0.00197063) | 1.6619 ± 0.0373497 (W 0.00341688) | 0.242399 ± 0.00114846 (W 0.00427673) | 🔵 tcontract 16.98× faster than `ttgt` | 🔵 tcontract 2.48× faster than `tblis` | `!` between-start range over 5% |

</details>

<details open markdown="1">
<summary><code>ajbdc-ckbad-jk</code>: f64</summary>

### ajbdc-ckbad-jk, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ajbdc-ckbad-jk/n1/b1` | 1.83244 ± 0.0138146 (W 0.00263939) | 13.333 ± 0.0717104 (W 0.0202159) | 3.78324 ± 0.0699561 (W 0.0343458) | 🔵 tcontract 7.28× faster than `ttgt` | 🔵 tcontract 2.06× faster than `tblis` |  | 0.520529 ± 0.0299435 (W 0.00353989) | 12.3697 ± 0.18497 (W 0.0315699) | 1.35296 ± 0.0104905 (W 0.0114478) | 🔵 tcontract 23.76× faster than `ttgt` | 🔵 tcontract 2.60× faster than `tblis` | `!` between-start range over 5% |

</details>

<details open markdown="1">
<summary><code>aqrs-pa-pqrs</code>: f64</summary>

### aqrs-pa-pqrs, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `aqrs-pa-pqrs/n1/b1` | 0.099046 ± 0.00142047 (W 0.00125931) | 0.564187 ± 0.0235329 (W 0.00121238) | 0.494219 ± 0.0099514 (W 0.0212751) | 🔵 tcontract 5.70× faster than `ttgt` | 🔵 tcontract 4.99× faster than `tblis` | `!` between-start range over 5% | 0.025419 ± 0.000638462 (W 0.000106864) | 0.336186 ± 0.0191989 (W 0.000893076) | 0.189872 ± 0.00116036 (W 0.00424087) | 🔵 tcontract 13.23× faster than `ttgt` | 🔵 tcontract 7.47× faster than `tblis` | `!` between-start range over 5% |

</details>

<details open markdown="1">
<summary><code>ij-ik-kj</code>: f64</summary>

### ij-ik-kj, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ij-ik-kj/n1/b1` | 1.05998 ± 0.00361872 (W 0.00102494) | 2.40571 ± 0.00746931 (W 0.00193297) | 1.49854 ± 0.019957 (W 0.0144928) | 🔵 tcontract 2.27× faster than `ttgt` | 🔵 tcontract 1.41× faster than `tblis` |  | 0.276028 ± 0.00198823 (W 0.00114562) | 0.888624 ± 0.00771458 (W 0.00170433) | 0.410723 ± 0.00729233 (W 0.00527943) | 🔵 tcontract 3.22× faster than `ttgt` | 🔵 tcontract 1.49× faster than `tblis` |  |

</details>

<details open markdown="1">
<summary><code>ij-ikl-ljk</code>: f64</summary>

### ij-ikl-ljk, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ij-ikl-ljk/n1/b1` | 0.436002 ± 0.00549774 (W 0.00141443) | 0.938262 ± 0.00233555 (W 0.00216524) | 1.05173 ± 0.00428235 (W 0.00934529) | 🔵 tcontract 2.15× faster than `ttgt` | 🔵 tcontract 2.41× faster than `tblis` |  | 0.217421 ± 0.0128601 (W 0.00217891) | 0.465761 ± 0.00764368 (W 0.00721746) | 0.407053 ± 0.00581376 (W 0.00421692) | 🔵 tcontract 2.14× faster than `ttgt` | 🔵 tcontract 1.87× faster than `tblis` | `!` between-start range over 5%; `p` position effect over 5% |

</details>

<details open markdown="1">
<summary><code>ij-kil-lkj</code>: f64</summary>

### ij-kil-lkj, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ij-kil-lkj/n1/b1` | 0.651193 ± 0.00239232 (W 0.00110292) | 1.31688 ± 0.00416935 (W 0.00504111) | 1.45195 ± 0.0118571 (W 0.00829666) | 🔵 tcontract 2.02× faster than `ttgt` | 🔵 tcontract 2.23× faster than `tblis` |  | 0.322587 ± 0.0113854 (W 0.00304874) | 0.665712 ± 0.00381075 (W 0.0213191) | 0.554407 ± 0.00324099 (W 0.00367141) | 🔵 tcontract 2.06× faster than `ttgt` | 🔵 tcontract 1.72× faster than `tblis` | `!` between-start range over 5% |

</details>

<details open markdown="1">
<summary><code>ijk-ikl-lj</code>: f64</summary>

### ijk-ikl-lj, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijk-ikl-lj/n1/b1` | 0.355095 ± 0.00079717 (W 0.000892586) | 0.893492 ± 0.0014184 (W 0.00098877) | 0.759099 ± 0.00684823 (W 0.0155877) | 🔵 tcontract 2.52× faster than `ttgt` | 🔵 tcontract 2.14× faster than `tblis` |  | 0.091976 ± 0.000750822 (W 0.00127287) | 0.449631 ± 0.00126473 (W 0.00420528) | 0.225731 ± 0.00286207 (W 0.00746189) | 🔵 tcontract 4.89× faster than `ttgt` | 🔵 tcontract 2.45× faster than `tblis` |  |

</details>

<details open markdown="1">
<summary><code>ijk-il-jlk</code>: f64</summary>

### ijk-il-jlk, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijk-il-jlk/n1/b1` | 0.375485 ± 0.000802041 (W 0.00133987) | 0.925632 ± 0.00354791 (W 0.00057596) | 0.621455 ± 0.00274038 (W 0.0215561) | 🔵 tcontract 2.47× faster than `ttgt` | 🔵 tcontract 1.66× faster than `tblis` |  | 0.099216 ± 0.000666133 (W 0.000794089) | 0.564487 ± 0.0191061 (W 0.0111299) | 0.193352 ± 0.00738559 (W 0.00484404) | 🔵 tcontract 5.69× faster than `ttgt` | 🔵 tcontract 1.95× faster than `tblis` | `!` between-start range over 5% |

</details>

<details open markdown="1">
<summary><code>ijk-ilk-jl</code>: f64</summary>

### ijk-ilk-jl, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijk-ilk-jl/n1/b1` | 0.348385 ± 0.00137347 (W 0.0010243) | 0.881903 ± 0.00182122 (W 0.000926752) | 0.680831 ± 0.00822083 (W 0.0116641) | 🔵 tcontract 2.53× faster than `ttgt` | 🔵 tcontract 1.95× faster than `tblis` |  | 0.090556 ± 0.000855005 (W 0.00107755) | 0.460981 ± 0.00116923 (W 0.00150962) | 0.204882 ± 0.00486098 (W 0.00573392) | 🔵 tcontract 5.09× faster than `ttgt` | 🔵 tcontract 2.26× faster than `tblis` |  |

</details>

<details open markdown="1">
<summary><code>ijk-ilk-lj</code>: f64</summary>

### ijk-ilk-lj, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijk-ilk-lj/n1/b1` | 0.351816 ± 0.00106452 (W 0.00121481) | 0.902052 ± 0.000826384 (W 0.00301328) | 0.753159 ± 0.0283641 (W 0.0140397) | 🔵 tcontract 2.56× faster than `ttgt` | 🔵 tcontract 2.14× faster than `tblis` | `!` between-start range over 5% | 0.092276 ± 0.00157429 (W 0.000820576) | 0.462551 ± 0.0011277 (W 0.00175268) | 0.221181 ± 0.00668565 (W 0.00865911) | 🔵 tcontract 5.01× faster than `ttgt` | 🔵 tcontract 2.40× faster than `tblis` | `!` between-start range over 5% |

</details>

<details open markdown="1">
<summary><code>ijk-ilmk-mjl</code>: f64</summary>

### ijk-ilmk-mjl, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijk-ilmk-mjl/n1/b1` | 0.140384 ± 0.000378197 (W 0.000798028) | 0.404294 ± 0.00741778 (W 0.00216899) | 0.49647 ± 0.00158434 (W 0.0164912) | 🔵 tcontract 2.88× faster than `ttgt` | 🔵 tcontract 3.54× faster than `tblis` |  | 0.043289 ± 0.000827909 (W 0.000916141) | 0.228551 ± 0.00181602 (W 0.00145804) | 0.152044 ± 0.00334228 (W 0.00664678) | 🔵 tcontract 5.28× faster than `ttgt` | 🔵 tcontract 3.51× faster than `tblis` |  |

</details>

<details open markdown="1">
<summary><code>ijkl-imjn-lnkm</code>: f64</summary>

### ijkl-imjn-lnkm, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijkl-imjn-lnkm/n1/b1` | 1.99222 ± 0.00287962 (W 0.00156044) | 3.99898 ± 0.00537039 (W 0.00406937) | 2.48138 ± 0.0136544 (W 0.0111317) | 🔵 tcontract 2.01× faster than `ttgt` | 🔵 tcontract 1.25× faster than `tblis` |  | 0.519699 ± 0.000939138 (W 0.00179606) | 1.35696 ± 0.00629123 (W 0.00293804) | 0.679611 ± 0.00226201 (W 0.00761206) | 🔵 tcontract 2.61× faster than `ttgt` | 🔵 tcontract 1.31× faster than `tblis` |  |

</details>

<details open markdown="1">
<summary><code>ijkl-imjn-nlmk</code>: f64</summary>

### ijkl-imjn-nlmk, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijkl-imjn-nlmk/n1/b1` | 1.96562 ± 0.000561466 (W 0.002181) | 4.00483 ± 0.0137886 (W 0.00617844) | 2.5364 ± 0.0107939 (W 0.0112979) | 🔵 tcontract 2.04× faster than `ttgt` | 🔵 tcontract 1.29× faster than `tblis` |  | 0.510018 ± 0.000700828 (W 0.00138545) | 1.36259 ± 0.00538372 (W 0.00478373) | 0.693101 ± 0.00404 (W 0.00322583) | 🔵 tcontract 2.67× faster than `ttgt` | 🔵 tcontract 1.36× faster than `tblis` |  |

</details>

<details open markdown="1">
<summary><code>ijkl-imkn-jnlm</code>: f64</summary>

### ijkl-imkn-jnlm, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijkl-imkn-jnlm/n1/b1` | 1.93593 ± 0.00405592 (W 0.0017298) | 3.99745 ± 0.0128097 (W 0.00720399) | 2.52912 ± 0.0143176 (W 0.0220217) | 🔵 tcontract 2.06× faster than `ttgt` | 🔵 tcontract 1.31× faster than `tblis` |  | 0.500829 ± 0.00157662 (W 0.00164273) | 1.35733 ± 0.00574426 (W 0.00917059) | 0.681212 ± 0.00164172 (W 0.00459018) | 🔵 tcontract 2.71× faster than `ttgt` | 🔵 tcontract 1.36× faster than `tblis` |  |

</details>

<details open markdown="1">
<summary><code>ijkl-imkn-njml</code>: f64</summary>

### ijkl-imkn-njml, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijkl-imkn-njml/n1/b1` | 1.96207 ± 0.0059761 (W 0.00113769) | 4.00859 ± 0.0170115 (W 0.00248396) | 2.5588 ± 0.00432694 (W 0.0176666) | 🔵 tcontract 2.04× faster than `ttgt` | 🔵 tcontract 1.30× faster than `tblis` |  | 0.505229 ± 0.00016563 (W 0.00148623) | 1.3674 ± 0.00429884 (W 0.00543272) | 0.695101 ± 0.00314796 (W 0.00439564) | 🔵 tcontract 2.71× faster than `ttgt` | 🔵 tcontract 1.38× faster than `tblis` |  |

</details>

<details open markdown="1">
<summary><code>ijkl-imln-jnkm</code>: f64</summary>

### ijkl-imln-jnkm, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijkl-imln-jnkm/n1/b1` | 1.93514 ± 0.00462256 (W 0.00142252) | 3.98876 ± 0.00624195 (W 0.00496034) | 2.46013 ± 0.00505537 (W 0.0146739) | 🔵 tcontract 2.06× faster than `ttgt` | 🔵 tcontract 1.27× faster than `tblis` |  | 0.49867 ± 0.000497024 (W 0.00154957) | 1.35995 ± 0.0496209 (W 0.00128036) | 0.663833 ± 0.00134376 (W 0.00529313) | 🔵 tcontract 2.73× faster than `ttgt` | 🔵 tcontract 1.33× faster than `tblis` | `!` between-start range over 5% |

</details>

<details open markdown="1">
<summary><code>ijkl-imln-njmk</code>: f64</summary>

### ijkl-imln-njmk, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijkl-imln-njmk/n1/b1` | 1.96309 ± 0.0076647 (W 0.00194653) | 4.01401 ± 0.0273272 (W 0.00409582) | 2.4846 ± 0.0119658 (W 0.0178172) | 🔵 tcontract 2.04× faster than `ttgt` | 🔵 tcontract 1.27× faster than `tblis` |  | 0.504789 ± 0.00116092 (W 0.00180018) | 1.36541 ± 0.00140902 (W 0.00377875) | 0.666472 ± 0.00629941 (W 0.00558362) | 🔵 tcontract 2.70× faster than `ttgt` | 🔵 tcontract 1.32× faster than `tblis` |  |

</details>

<details open markdown="1">
<summary><code>ijkl-imnj-nlkm</code>: f64</summary>

### ijkl-imnj-nlkm, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijkl-imnj-nlkm/n1/b1` | 1.96866 ± 0.00523361 (W 0.00102936) | 3.9904 ± 0.0226555 (W 0.00359956) | 2.55506 ± 0.00725541 (W 0.0228184) | 🔵 tcontract 2.03× faster than `ttgt` | 🔵 tcontract 1.30× faster than `tblis` |  | 0.50786 ± 0.00092474 (W 0.00173233) | 1.36825 ± 0.00547509 (W 0.00357586) | 0.700291 ± 0.00299021 (W 0.010098) | 🔵 tcontract 2.69× faster than `ttgt` | 🔵 tcontract 1.38× faster than `tblis` |  |

</details>

<details open markdown="1">
<summary><code>ijkl-imnk-njml</code>: f64</summary>

### ijkl-imnk-njml, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijkl-imnk-njml/n1/b1` | 1.96147 ± 0.00569528 (W 0.00113437) | 3.99744 ± 0.0205469 (W 0.00580912) | 2.54852 ± 0.00832056 (W 0.0177181) | 🔵 tcontract 2.04× faster than `ttgt` | 🔵 tcontract 1.30× faster than `tblis` |  | 0.5057 ± 0.000898718 (W 0.00115445) | 1.36363 ± 0.00493433 (W 0.00211713) | 0.698012 ± 0.00149893 (W 0.0064664) | 🔵 tcontract 2.70× faster than `ttgt` | 🔵 tcontract 1.38× faster than `tblis` |  |

</details>

<details open markdown="1">
<summary><code>ijkl-minj-nlmk</code>: f64</summary>

### ijkl-minj-nlmk, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijkl-minj-nlmk/n1/b1` | 2.42968 ± 0.00794068 (W 0.00177212) | 4.92162 ± 0.0142969 (W 0.00798482) | 2.99938 ± 0.00872836 (W 0.0161685) | 🔵 tcontract 2.03× faster than `ttgt` | 🔵 tcontract 1.23× faster than `tblis` |  | 0.632614 ± 0.00492139 (W 0.00142506) | 1.67549 ± 0.00386611 (W 0.00334548) | 0.815367 ± 0.00244456 (W 0.00557605) | 🔵 tcontract 2.65× faster than `ttgt` | 🔵 tcontract 1.29× faster than `tblis` |  |

</details>

<details open markdown="1">
<summary><code>ijkl-mink-jnlm</code>: f64</summary>

### ijkl-mink-jnlm, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijkl-mink-jnlm/n1/b1` | 2.33892 ± 0.00828257 (W 0.0014645) | 4.78362 ± 0.0201716 (W 0.00707822) | 3.02083 ± 0.017264 (W 0.0178628) | 🔵 tcontract 2.05× faster than `ttgt` | 🔵 tcontract 1.29× faster than `tblis` |  | 0.600715 ± 0.000992542 (W 0.00254188) | 1.61204 ± 0.00674136 (W 0.00454401) | 0.805757 ± 0.00488041 (W 0.0081463) | 🔵 tcontract 2.68× faster than `ttgt` | 🔵 tcontract 1.34× faster than `tblis` |  |

</details>

<details open markdown="1">
<summary><code>ijkl-minl-njmk</code>: f64</summary>

### ijkl-minl-njmk, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijkl-minl-njmk/n1/b1` | 2.41938 ± 0.00955506 (W 0.0038592) | 4.92549 ± 0.016644 (W 0.00437568) | 2.95211 ± 0.0119965 (W 0.018104) | 🔵 tcontract 2.04× faster than `ttgt` | 🔵 tcontract 1.22× faster than `tblis` |  | 0.623415 ± 0.00161436 (W 0.0016172) | 1.68674 ± 0.00613506 (W 0.00463299) | 0.794938 ± 0.00155029 (W 0.00543197) | 🔵 tcontract 2.71× faster than `ttgt` | 🔵 tcontract 1.28× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>abc-bk-akc</code>: c64</summary>

### abc-bk-akc, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abc-bk-akc/n1/b1` | 1.34431 ± 0.00721552 (W 0.0015313) | 2.63952 ± 0.00668186 (W 0.00224956) | 1.66432 ± 0.017718 (W 0.00535673) | 🔵 tcontract 1.96× faster than `ttgt` | 🔵 tcontract 1.24× faster than `tblis` |  | 0.348095 ± 0.0014495 (W 0.00148793) | 0.994349 ± 0.00310972 (W 0.0113788) | 0.449442 ± 0.00708435 (W 0.00174781) | 🔵 tcontract 2.86× faster than `ttgt` | 🔵 tcontract 1.29× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>abcijk-eiab-jkec</code>: c64</summary>

### abcijk-eiab-jkec, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-eiab-jkec/n1/b1` | 6.15686 ± 0.0250218 (W 0.01228) | 13.7198 ± 0.0353744 (W 0.0210928) | 6.35195 ± 0.0343137 (W 0.00450833) | 🔵 tcontract 2.23× faster than `ttgt` | · |  | 1.56652 ± 0.00286603 (W 0.00261166) | 6.57156 ± 0.0191287 (W 0.0212504) | 1.66503 ± 0.00673096 (W 0.00413601) | 🔵 tcontract 4.19× faster than `ttgt` | 🔵 tcontract 1.06× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>abcijk-eiac-jkeb</code>: c64</summary>

### abcijk-eiac-jkeb, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-eiac-jkeb/n1/b1` | 6.13887 ± 0.0123579 (W 0.00527145) | 13.5217 ± 0.0246732 (W 0.0483293) | 6.43335 ± 0.0242477 (W 0.00671945) | 🔵 tcontract 2.20× faster than `ttgt` | · |  | 1.56027 ± 0.000930878 (W 0.00341357) | 6.56034 ± 0.0250923 (W 0.103766) | 1.76439 ± 0.01474 (W 0.00449279) | 🔵 tcontract 4.20× faster than `ttgt` | 🔵 tcontract 1.13× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>abcijk-eibc-jkea</code>: c64</summary>

### abcijk-eibc-jkea, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-eibc-jkea/n1/b1` | 6.28034 ± 0.0342914 (W 0.0119768) | 15.394 ± 0.0695271 (W 0.0381745) | 6.04861 ± 0.0895744 (W 0.0215641) | 🔵 tcontract 2.45× faster than `ttgt` | · |  | 1.58393 ± 0.0163792 (W 0.00459668) | 8.31155 ± 0.0299727 (W 0.0258607) | 1.6094 ± 0.0409569 (W 0.00314474) | 🔵 tcontract 5.25× faster than `ttgt` | · | `!` between-start range over 5% |

</details>

<details markdown="1">
<summary><code>abcijk-ejab-ikec</code>: c64</summary>

### abcijk-ejab-ikec, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-ejab-ikec/n1/b1` | 6.14653 ± 0.0126019 (W 0.0123139) | 13.5918 ± 0.0445216 (W 0.0417204) | 8.97569 ± 0.0272042 (W 0.0199105) | 🔵 tcontract 2.21× faster than `ttgt` | 🔵 tcontract 1.46× faster than `tblis` |  | 1.54557 ± 0.00335704 (W 0.00401906) | 6.48674 ± 0.0176148 (W 0.046464) | 2.30375 ± 0.0030715 (W 0.00320307) | 🔵 tcontract 4.20× faster than `ttgt` | 🔵 tcontract 1.49× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>abcijk-ejac-ikeb</code>: c64</summary>

### abcijk-ejac-ikeb, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-ejac-ikeb/n1/b1` | 6.12503 ± 0.0120998 (W 0.0108294) | 13.4643 ± 0.0373981 (W 0.0328537) | 8.22503 ± 0.0329389 (W 0.00916009) | 🔵 tcontract 2.20× faster than `ttgt` | 🔵 tcontract 1.34× faster than `tblis` |  | 1.55597 ± 0.000631295 (W 0.00227775) | 6.50387 ± 0.0421368 (W 0.0331583) | 2.0904 ± 0.00863374 (W 0.0063872) | 🔵 tcontract 4.18× faster than `ttgt` | 🔵 tcontract 1.34× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>abcijk-ejbc-ikea</code>: c64</summary>

### abcijk-ejbc-ikea, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-ejbc-ikea/n1/b1` | 6.24806 ± 0.048678 (W 0.0109606) | 15.5791 ± 0.055298 (W 0.0364154) | 6.88668 ± 0.0436718 (W 0.00945047) | 🔵 tcontract 2.49× faster than `ttgt` | 🔵 tcontract 1.10× faster than `tblis` |  | 1.58595 ± 0.0155846 (W 0.0034748) | 8.55264 ± 0.0412033 (W 0.070834) | 1.8343 ± 0.0312446 (W 0.0061321) | 🔵 tcontract 5.39× faster than `ttgt` | 🔵 tcontract 1.16× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>abcijk-ekab-ijec</code>: c64</summary>

### abcijk-ekab-ijec, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-ekab-ijec/n1/b1` | 6.13088 ± 0.0153697 (W 0.0136132) | 13.5021 ± 0.0157177 (W 0.0227433) | 6.35343 ± 0.0294537 (W 0.0132477) | 🔵 tcontract 2.20× faster than `ttgt` | · |  | 1.54773 ± 0.00218001 (W 0.00284519) | 6.35578 ± 0.0168362 (W 0.0276308) | 1.6545 ± 0.000985993 (W 0.00327797) | 🔵 tcontract 4.11× faster than `ttgt` | 🔵 tcontract 1.07× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>abcijk-ekac-ijeb</code>: c64</summary>

### abcijk-ekac-ijeb, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-ekac-ijeb/n1/b1` | 6.13648 ± 0.0186628 (W 0.00358857) | 14.036 ± 0.00580705 (W 0.0240502) | 6.41751 ± 0.0175471 (W 0.00766767) | 🔵 tcontract 2.29× faster than `ttgt` | · |  | 1.5626 ± 0.00195682 (W 0.00352398) | 7.06705 ± 0.0229005 (W 0.0703759) | 1.79272 ± 0.0120973 (W 0.00368927) | 🔵 tcontract 4.52× faster than `ttgt` | 🔵 tcontract 1.15× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>abcijk-ekbc-ijea</code>: c64</summary>

### abcijk-ekbc-ijea, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-ekbc-ijea/n1/b1` | 6.23979 ± 0.0447995 (W 0.00787335) | 16.1481 ± 0.0504313 (W 0.055498) | 6.86105 ± 0.0489997 (W 0.00596089) | 🔵 tcontract 2.59× faster than `ttgt` | 🔵 tcontract 1.10× faster than `tblis` |  | 1.58734 ± 0.0149268 (W 0.00436909) | 9.03159 ± 0.0403785 (W 0.0734045) | 1.79771 ± 0.0210101 (W 0.0105656) | 🔵 tcontract 5.69× faster than `ttgt` | 🔵 tcontract 1.13× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>abcijk-ijma-mkbc</code>: c64</summary>

### abcijk-ijma-mkbc, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-ijma-mkbc/n1/b1` | 6.2313 ± 0.00984896 (W 0.0106676) | 28.831 ± 0.0322666 (W 0.0409502) | 6.80409 ± 0.038765 (W 0.0174633) | 🔵 tcontract 4.63× faster than `ttgt` | 🔵 tcontract 1.09× faster than `tblis` |  | 1.5831 ± 0.0158343 (W 0.00406905) | 21.8244 ± 0.0416602 (W 0.031185) | 1.79723 ± 0.0144015 (W 0.00837886) | 🔵 tcontract 13.79× faster than `ttgt` | 🔵 tcontract 1.14× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>abcijk-ijmb-mkac</code>: c64</summary>

### abcijk-ijmb-mkac, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-ijmb-mkac/n1/b1` | 6.12745 ± 0.0144024 (W 0.00515188) | 29.1998 ± 0.0615486 (W 0.05888) | 6.3991 ± 0.0101059 (W 0.00862076) | 🔵 tcontract 4.77× faster than `ttgt` | · |  | 1.55828 ± 0.00243056 (W 0.00309032) | 22.1852 ± 0.00604653 (W 0.0178241) | 1.789 ± 0.00355933 (W 0.00572922) | 🔵 tcontract 14.24× faster than `ttgt` | 🔵 tcontract 1.15× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>abcijk-ijmc-mkab</code>: c64</summary>

### abcijk-ijmc-mkab, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-ijmc-mkab/n1/b1` | 6.12618 ± 0.0115336 (W 0.0134005) | 31.053 ± 0.0861045 (W 0.137626) | 6.36088 ± 0.0121549 (W 0.0109684) | 🔵 tcontract 5.07× faster than `ttgt` | · |  | 1.54417 ± 0.00193273 (W 0.00296512) | 24.1302 ± 0.0366811 (W 0.0861938) | 1.65958 ± 0.00369908 (W 0.00592053) | 🔵 tcontract 15.63× faster than `ttgt` | 🔵 tcontract 1.07× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>abcijk-ikma-mjbc</code>: c64</summary>

### abcijk-ikma-mjbc, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-ikma-mjbc/n1/b1` | 6.27118 ± 0.0250416 (W 0.00673932) | 31.3665 ± 0.748144 (W 0.089026) | 6.84043 ± 0.0266526 (W 0.015897) | 🔵 tcontract 5.00× faster than `ttgt` | 🔵 tcontract 1.09× faster than `tblis` |  | 1.5856 ± 0.0189879 (W 0.00483318) | 24.1861 ± 0.0988923 (W 0.0492921) | 1.78937 ± 0.0219753 (W 0.00579418) | 🔵 tcontract 15.25× faster than `ttgt` | 🔵 tcontract 1.13× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>abcijk-ikmb-mjac</code>: c64</summary>

### abcijk-ikmb-mjac, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-ikmb-mjac/n1/b1` | 6.12509 ± 0.00893566 (W 0.00757222) | 30.7998 ± 0.572771 (W 0.0521504) | 8.21511 ± 0.0255379 (W 0.0162432) | 🔵 tcontract 5.03× faster than `ttgt` | 🔵 tcontract 1.34× faster than `tblis` |  | 1.55638 ± 0.00138935 (W 0.00244369) | 23.3655 ± 0.0900236 (W 0.0275397) | 2.10162 ± 0.00533517 (W 0.00733331) | 🔵 tcontract 15.01× faster than `ttgt` | 🔵 tcontract 1.35× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>abcijk-ikmc-mjab</code>: c64</summary>

### abcijk-ikmc-mjab, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-ikmc-mjab/n1/b1` | 6.1289 ± 0.0118974 (W 0.00829562) | 32.5415 ± 0.256703 (W 0.0952121) | 8.98641 ± 0.00528485 (W 0.00878247) | 🔵 tcontract 5.31× faster than `ttgt` | 🔵 tcontract 1.47× faster than `tblis` |  | 1.54283 ± 0.00235162 (W 0.00399987) | 25.6594 ± 0.100577 (W 0.0671475) | 2.30658 ± 0.00216951 (W 0.00382467) | 🔵 tcontract 16.63× faster than `ttgt` | 🔵 tcontract 1.50× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>abcijk-jkma-mibc</code>: c64</summary>

### abcijk-jkma-mibc, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-jkma-mibc/n1/b1` | 6.24353 ± 0.026945 (W 0.00661199) | 54.5418 ± 0.664674 (W 0.0508882) | 6.05009 ± 0.0412144 (W 0.015073) | 🔵 tcontract 8.74× faster than `ttgt` | · |  | 1.58852 ± 0.0178017 (W 0.00441189) | 47.6356 ± 0.52521 (W 0.0578763) | 1.61592 ± 0.0216291 (W 0.00811771) | 🔵 tcontract 29.99× faster than `ttgt` | · |  |

</details>

<details markdown="1">
<summary><code>abcijk-jkmb-miac</code>: c64</summary>

### abcijk-jkmb-miac, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-jkmb-miac/n1/b1` | 6.12613 ± 0.0248 (W 0.00877458) | 54.321 ± 1.29035 (W 0.0557849) | 6.42729 ± 0.0152922 (W 0.00400352) | 🔵 tcontract 8.87× faster than `ttgt` | · |  | 1.56138 ± 0.0018519 (W 0.00183396) | 46.1414 ± 1.49353 (W 0.0778112) | 1.78338 ± 0.00432462 (W 0.00445209) | 🔵 tcontract 29.55× faster than `ttgt` | 🔵 tcontract 1.14× faster than `tblis` | `!` between-start range over 5% |

</details>

<details markdown="1">
<summary><code>abcijk-jkmc-miab</code>: c64</summary>

### abcijk-jkmc-miab, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcijk-jkmc-miab/n1/b1` | 6.16829 ± 0.0205803 (W 0.0124616) | 53.6315 ± 0.120625 (W 0.0603347) | 6.32004 ± 0.0172113 (W 0.00760079) | 🔵 tcontract 8.69× faster than `ttgt` | · |  | 1.55662 ± 0.00208144 (W 0.00388172) | 47.1761 ± 0.845615 (W 0.0376111) | 1.64796 ± 0.00718981 (W 0.00305129) | 🔵 tcontract 30.31× faster than `ttgt` | 🔵 tcontract 1.06× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>abcs-rc-abrs</code>: c64</summary>

### abcs-rc-abrs, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abcs-rc-abrs/n1/b1` | 0.597666 ± 0.00167676 (W 0.00116498) | 1.14541 ± 0.00551966 (W 0.00219986) | 1.0197 ± 0.00587957 (W 0.00742717) | 🔵 tcontract 1.92× faster than `ttgt` | 🔵 tcontract 1.71× faster than `tblis` |  | 0.152763 ± 0.000782437 (W 0.00102741) | 0.523349 ± 0.00126626 (W 0.000977065) | 0.317857 ± 0.000514231 (W 0.00270791) | 🔵 tcontract 3.43× faster than `ttgt` | 🔵 tcontract 2.08× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>abj-bka-kj</code>: c64</summary>

### abj-bka-kj, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abj-bka-kj/n1/b1` | 2.4888 ± 0.0151918 (W 0.00204648) | 3.69944 ± 0.00715124 (W 0.00602689) | 2.42233 ± 0.0163509 (W 0.00608827) | 🔵 tcontract 1.49× faster than `ttgt` | · |  | 0.524998 ± 0.00153539 (W 0.00200479) | 1.3213 ± 0.00409125 (W 0.00311342) | 0.658403 ± 0.00133781 (W 0.00261083) | 🔵 tcontract 2.52× faster than `ttgt` | 🔵 tcontract 1.25× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>abjc-cbka-kj</code>: c64</summary>

### abjc-cbka-kj, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abjc-cbka-kj/n1/b1` | 1.44145 ± 0.00605349 (W 0.00112842) | 1.57848 ± 0.0094463 (W 0.00375247) | 1.308 ± 0.00941359 (W 0.00222) | 🔵 tcontract 1.10× faster than `ttgt` | 🔴 tcontract 1.10× slower than `tblis` |  | 0.278258 ± 0.00198863 (W 0.00149482) | 0.829647 ± 0.00790671 (W 0.00442277) | 0.400814 ± 0.00164694 (W 0.00190965) | 🔵 tcontract 2.98× faster than `ttgt` | 🔵 tcontract 1.44× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>abjc-kbac-jk</code>: c64</summary>

### abjc-kbac-jk, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abjc-kbac-jk/n1/b1` | 0.73763 ± 0.0019758 (W 0.000978195) | 1.45256 ± 0.005463 (W 0.00265548) | 1.04927 ± 0.00633802 (W 0.00958236) | 🔵 tcontract 1.97× faster than `ttgt` | 🔵 tcontract 1.42× faster than `tblis` |  | 0.191852 ± 0.000940994 (W 0.00165681) | 0.737929 ± 0.00721336 (W 0.0162026) | 0.326047 ± 0.00163083 (W 0.0029156) | 🔵 tcontract 3.85× faster than `ttgt` | 🔵 tcontract 1.70× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>abjcd-dkbac-jk</code>: c64</summary>

### abjcd-dkbac-jk, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abjcd-dkbac-jk/n1/b1` | 4.98688 ± 0.0912591 (W 0.0110815) | 15.0639 ± 0.126808 (W 0.06332) | 7.81037 ± 0.167647 (W 0.0306909) | 🔵 tcontract 3.02× faster than `ttgt` | 🔵 tcontract 1.57× faster than `tblis` |  | 1.36922 ± 0.0193976 (W 0.00479104) | 11.7101 ± 0.311127 (W 0.0704319) | 2.48185 ± 0.053462 (W 0.0292697) | 🔵 tcontract 8.55× faster than `ttgt` | 🔵 tcontract 1.81× faster than `tblis` | `!` between-start range over 5% |

</details>

<details markdown="1">
<summary><code>abrs-qb-aqrs</code>: c64</summary>

### abrs-qb-aqrs, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `abrs-qb-aqrs/n1/b1` | 0.569977 ± 0.00244869 (W 0.00104336) | 1.1496 ± 0.00142689 (W 0.00427815) | 1.02648 ± 0.00381208 (W 0.00739587) | 🔵 tcontract 2.02× faster than `ttgt` | 🔵 tcontract 1.80× faster than `tblis` |  | 0.147974 ± 0.00109345 (W 0.00127864) | 0.530048 ± 0.00134711 (W 0.00115547) | 0.314797 ± 0.00293378 (W 0.00154114) | 🔵 tcontract 3.58× faster than `ttgt` | 🔵 tcontract 2.13× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>adbjc-cbdka-kj</code>: c64</summary>

### adbjc-cbdka-kj, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `adbjc-cbdka-kj/n1/b1` | 9.08905 ± 0.364288 (W 0.0706533) | 12.7614 ± 0.0610118 (W 0.0171521) | 10.8129 ± 1.00294 (W 0.130828) | 🔵 tcontract 1.40× faster than `ttgt` | · | `!` between-start range over 5%; `p` position effect over 5% | 3.04151 ± 0.148189 (W 0.0239778) | 8.85932 ± 0.0885721 (W 0.0120855) | 3.17118 ± 0.0599685 (W 0.0340686) | 🔵 tcontract 2.91× faster than `ttgt` | · | `!` between-start range over 5% |

</details>

<details markdown="1">
<summary><code>ajb-kba-jk</code>: c64</summary>

### ajb-kba-jk, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ajb-kba-jk/n1/b1` | 1.82597 ± 0.00812846 (W 0.00142739) | 3.74845 ± 0.00981051 (W 0.002345) | 2.26947 ± 0.00586712 (W 0.00859754) | 🔵 tcontract 2.05× faster than `ttgt` | 🔵 tcontract 1.24× faster than `tblis` |  | 0.47314 ± 0.00424383 (W 0.00142735) | 1.50419 ± 0.00387856 (W 0.00681418) | 0.595165 ± 0.00222833 (W 0.00235159) | 🔵 tcontract 3.18× faster than `ttgt` | 🔵 tcontract 1.26× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>ajbc-ckba-jk</code>: c64</summary>

### ajbc-ckba-jk, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ajbc-ckba-jk/n1/b1` | 0.900573 ± 0.0037663 (W 0.00135306) | 2.73011 ± 0.0177422 (W 0.00343907) | 1.10749 ± 0.00183901 (W 0.00354315) | 🔵 tcontract 3.03× faster than `ttgt` | 🔵 tcontract 1.23× faster than `tblis` |  | 0.23275 ± 0.00131975 (W 0.00205727) | 1.9844 ± 0.00806854 (W 0.00402311) | 0.354276 ± 0.00523427 (W 0.00259893) | 🔵 tcontract 8.53× faster than `ttgt` | 🔵 tcontract 1.52× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>ajbdc-ckbad-jk</code>: c64</summary>

### ajbdc-ckbad-jk, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ajbdc-ckbad-jk/n1/b1` | 5.41922 ± 0.0457833 (W 0.0224869) | 18.528 ± 0.194364 (W 0.066897) | 7.54194 ± 0.10258 (W 0.021943) | 🔵 tcontract 3.42× faster than `ttgt` | 🔵 tcontract 1.39× faster than `tblis` |  | 1.50985 ± 0.0175913 (W 0.00513289) | 15.5129 ± 0.530088 (W 0.0764415) | 2.43239 ± 0.0415193 (W 0.020691) | 🔵 tcontract 10.27× faster than `ttgt` | 🔵 tcontract 1.61× faster than `tblis` | `!` between-start range over 5% |

</details>

<details markdown="1">
<summary><code>aqrs-pa-pqrs</code>: c64</summary>

### aqrs-pa-pqrs, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `aqrs-pa-pqrs/n1/b1` | 0.628814 ± 0.000478156 (W 0.000809426) | 1.1158 ± 0.0144219 (W 0.000935067) | 0.72854 ± 0.000790759 (W 0.00121866) | 🔵 tcontract 1.77× faster than `ttgt` | 🔵 tcontract 1.16× faster than `tblis` |  | 0.422043 ± 0.00893846 (W 0.00361223) | 0.477461 ± 0.011691 (W 0.00356958) | 0.238 ± 0.00206984 (W 0.000914986) | 🔵 tcontract 1.13× faster than `ttgt` | 🔴 tcontract 1.77× slower than `tblis` |  |

</details>

<details markdown="1">
<summary><code>ij-ik-kj</code>: c64</summary>

### ij-ik-kj, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ij-ik-kj/n1/b1` | 4.49011 ± 0.0141525 (W 0.00184243) | 8.63282 ± 0.0586383 (W 0.00573991) | 4.69444 ± 0.00514783 (W 0.00420895) | 🔵 tcontract 1.92× faster than `ttgt` | · |  | 1.15399 ± 0.00261824 (W 0.00212348) | 2.42989 ± 0.00501025 (W 0.00192845) | 1.2277 ± 0.00166859 (W 0.00118441) | 🔵 tcontract 2.11× faster than `ttgt` | 🔵 tcontract 1.06× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>ij-ikl-ljk</code>: c64</summary>

### ij-ikl-ljk, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ij-ikl-ljk/n1/b1` | 1.43185 ± 0.0199632 (W 0.0047505) | 2.6245 ± 0.017926 (W 0.00659925) | 1.89863 ± 0.0104178 (W 0.00518469) | 🔵 tcontract 1.83× faster than `ttgt` | 🔵 tcontract 1.33× faster than `tblis` |  | 0.581496 ± 0.00721251 (W 0.00235231) | 0.96383 ± 0.0293849 (W 0.00150053) | 0.689501 ± 0.00264078 (W 0.00250274) | 🔵 tcontract 1.66× faster than `ttgt` | 🔵 tcontract 1.19× faster than `tblis` | `!` between-start range over 5% |

</details>

<details markdown="1">
<summary><code>ij-kil-lkj</code>: c64</summary>

### ij-kil-lkj, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ij-kil-lkj/n1/b1` | 2.08581 ± 0.0238777 (W 0.00149851) | 3.73515 ± 0.0949196 (W 0.0300475) | 2.70167 ± 0.00234269 (W 0.00512102) | 🔵 tcontract 1.79× faster than `ttgt` | 🔵 tcontract 1.30× faster than `tblis` |  | 0.814526 ± 0.00260477 (W 0.00249698) | 1.45828 ± 0.0278681 (W 0.0324621) | 0.935522 ± 0.00529036 (W 0.00263163) | 🔵 tcontract 1.79× faster than `ttgt` | 🔵 tcontract 1.15× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>ijk-ikl-lj</code>: c64</summary>

### ijk-ikl-lj, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijk-ikl-lj/n1/b1` | 1.31369 ± 0.00727197 (W 0.00135382) | 2.62719 ± 0.0143772 (W 0.00303109) | 1.65989 ± 0.0079203 (W 0.00903479) | 🔵 tcontract 2.00× faster than `ttgt` | 🔵 tcontract 1.26× faster than `tblis` |  | 0.340606 ± 0.00164885 (W 0.00126753) | 0.915012 ± 0.00712457 (W 0.0014241) | 0.449862 ± 0.00163126 (W 0.00192489) | 🔵 tcontract 2.69× faster than `ttgt` | 🔵 tcontract 1.32× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>ijk-il-jlk</code>: c64</summary>

### ijk-il-jlk, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijk-il-jlk/n1/b1` | 1.40175 ± 0.00906503 (W 0.00197935) | 2.63277 ± 0.00523344 (W 0.00478039) | 1.43626 ± 0.0103082 (W 0.00264801) | 🔵 tcontract 1.88× faster than `ttgt` | · |  | 0.501819 ± 0.00309749 (W 0.00125938) | 0.992049 ± 0.00738432 (W 0.0181002) | 0.386854 ± 0.000377664 (W 0.00132092) | 🔵 tcontract 1.98× faster than `ttgt` | 🔴 tcontract 1.30× slower than `tblis` |  |

</details>

<details markdown="1">
<summary><code>ijk-ilk-jl</code>: c64</summary>

### ijk-ilk-jl, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijk-ilk-jl/n1/b1` | 1.344 ± 0.00753286 (W 0.00133811) | 2.63364 ± 0.00619182 (W 0.0013155) | 1.68197 ± 0.00550124 (W 0.00728799) | 🔵 tcontract 1.96× faster than `ttgt` | 🔵 tcontract 1.25× faster than `tblis` |  | 0.346106 ± 0.000510033 (W 0.00123918) | 0.98082 ± 0.0191495 (W 0.00303854) | 0.444461 ± 0.00398374 (W 0.00184816) | 🔵 tcontract 2.83× faster than `ttgt` | 🔵 tcontract 1.28× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>ijk-ilk-lj</code>: c64</summary>

### ijk-ilk-lj, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijk-ilk-lj/n1/b1` | 1.3192 ± 0.00671156 (W 0.000989208) | 2.63964 ± 0.0062149 (W 0.00252783) | 1.66458 ± 0.0147416 (W 0.00361489) | 🔵 tcontract 2.00× faster than `ttgt` | 🔵 tcontract 1.26× faster than `tblis` |  | 0.342465 ± 0.00123598 (W 0.00189864) | 0.939622 ± 0.00665656 (W 0.00283255) | 0.447642 ± 0.00423273 (W 0.00215304) | 🔵 tcontract 2.74× faster than `ttgt` | 🔵 tcontract 1.31× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>ijk-ilmk-mjl</code>: c64</summary>

### ijk-ilmk-mjl, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijk-ilmk-mjl/n1/b1` | 0.498659 ± 0.00214035 (W 0.00124354) | 0.997309 ± 0.00446919 (W 0.00208499) | 0.885943 ± 0.00403774 (W 0.00323123) | 🔵 tcontract 2.00× faster than `ttgt` | 🔵 tcontract 1.78× faster than `tblis` |  | 0.147414 ± 0.000607701 (W 0.00197948) | 0.426933 ± 0.00883004 (W 0.00161979) | 0.24728 ± 0.0016581 (W 0.00179987) | 🔵 tcontract 2.90× faster than `ttgt` | 🔵 tcontract 1.68× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>ijkl-imjn-lnkm</code>: c64</summary>

### ijkl-imjn-lnkm, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijkl-imjn-lnkm/n1/b1` | 7.74751 ± 0.0123302 (W 0.00526147) | 14.7616 ± 0.0162652 (W 0.00854119) | 8.58159 ± 0.0272474 (W 0.00438043) | 🔵 tcontract 1.91× faster than `ttgt` | 🔵 tcontract 1.11× faster than `tblis` |  | 2.10389 ± 0.00935397 (W 0.00110375) | 4.10499 ± 0.00858493 (W 0.0062807) | 2.25851 ± 0.00520469 (W 0.00163766) | 🔵 tcontract 1.95× faster than `ttgt` | 🔵 tcontract 1.07× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>ijkl-imjn-nlmk</code>: c64</summary>

### ijkl-imjn-nlmk, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijkl-imjn-nlmk/n1/b1` | 7.65092 ± 0.00617442 (W 0.00347273) | 14.6665 ± 0.0344831 (W 0.00776092) | 8.82562 ± 0.0472886 (W 0.00408368) | 🔵 tcontract 1.92× faster than `ttgt` | 🔵 tcontract 1.15× faster than `tblis` |  | 2.0726 ± 0.00588265 (W 0.00164727) | 4.03731 ± 0.0154466 (W 0.00154361) | 2.35798 ± 0.00968454 (W 0.00186561) | 🔵 tcontract 1.95× faster than `ttgt` | 🔵 tcontract 1.14× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>ijkl-imkn-jnlm</code>: c64</summary>

### ijkl-imkn-jnlm, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijkl-imkn-jnlm/n1/b1` | 7.72519 ± 0.00854836 (W 0.0110401) | 14.7582 ± 0.0228434 (W 0.0105287) | 8.54346 ± 0.0173531 (W 0.00731298) | 🔵 tcontract 1.91× faster than `ttgt` | 🔵 tcontract 1.11× faster than `tblis` |  | 2.08269 ± 0.00347236 (W 0.0012787) | 4.10516 ± 0.00970651 (W 0.00317261) | 2.25289 ± 0.00510114 (W 0.0014668) | 🔵 tcontract 1.97× faster than `ttgt` | 🔵 tcontract 1.08× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>ijkl-imkn-njml</code>: c64</summary>

### ijkl-imkn-njml, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijkl-imkn-njml/n1/b1` | 7.64733 ± 0.0079355 (W 0.00336291) | 14.6885 ± 0.061433 (W 0.00980064) | 8.80543 ± 0.0212014 (W 0.00399508) | 🔵 tcontract 1.92× faster than `ttgt` | 🔵 tcontract 1.15× faster than `tblis` |  | 2.06279 ± 0.00391584 (W 0.00101776) | 4.04039 ± 0.0358757 (W 0.00147454) | 2.35227 ± 0.0109887 (W 0.00119919) | 🔵 tcontract 1.96× faster than `ttgt` | 🔵 tcontract 1.14× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>ijkl-imln-jnkm</code>: c64</summary>

### ijkl-imln-jnkm, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijkl-imln-jnkm/n1/b1` | 7.71181 ± 0.0112403 (W 0.004464) | 14.7717 ± 0.0218001 (W 0.0148634) | 7.98888 ± 0.0357705 (W 0.00752429) | 🔵 tcontract 1.92× faster than `ttgt` | · |  | 2.08036 ± 0.00334623 (W 0.0021254) | 4.10132 ± 0.00445135 (W 0.00591511) | 2.10169 ± 0.0132704 (W 0.00145285) | 🔵 tcontract 1.97× faster than `ttgt` | · |  |

</details>

<details markdown="1">
<summary><code>ijkl-imln-njmk</code>: c64</summary>

### ijkl-imln-njmk, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijkl-imln-njmk/n1/b1` | 7.64599 ± 0.00318075 (W 0.00438929) | 14.6772 ± 0.0248688 (W 0.00820474) | 8.0077 ± 0.0446076 (W 0.00237432) | 🔵 tcontract 1.92× faster than `ttgt` | · |  | 2.06022 ± 0.00388355 (W 0.00152516) | 4.03199 ± 0.00644537 (W 0.00549511) | 2.14478 ± 0.00842782 (W 0.000844649) | 🔵 tcontract 1.96× faster than `ttgt` | · |  |

</details>

<details markdown="1">
<summary><code>ijkl-imnj-nlkm</code>: c64</summary>

### ijkl-imnj-nlkm, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijkl-imnj-nlkm/n1/b1` | 7.64609 ± 0.00269062 (W 0.0023538) | 14.6712 ± 0.0351904 (W 0.00945802) | 8.78924 ± 0.0275546 (W 0.00973777) | 🔵 tcontract 1.92× faster than `ttgt` | 🔵 tcontract 1.15× faster than `tblis` |  | 2.07286 ± 0.00468332 (W 0.00132297) | 4.03084 ± 0.0108038 (W 0.00308947) | 2.35765 ± 0.00922092 (W 0.00145846) | 🔵 tcontract 1.94× faster than `ttgt` | 🔵 tcontract 1.14× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>ijkl-imnk-njml</code>: c64</summary>

### ijkl-imnk-njml, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijkl-imnk-njml/n1/b1` | 7.64862 ± 0.00370328 (W 0.0075868) | 14.651 ± 0.0405671 (W 0.00865109) | 8.81019 ± 0.0071086 (W 0.00294253) | 🔵 tcontract 1.92× faster than `ttgt` | 🔵 tcontract 1.15× faster than `tblis` |  | 2.06284 ± 0.0074124 (W 0.00108648) | 4.02239 ± 0.00708545 (W 0.00314355) | 2.35042 ± 0.00872005 (W 0.00115288) | 🔵 tcontract 1.95× faster than `ttgt` | 🔵 tcontract 1.14× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>ijkl-minj-nlmk</code>: c64</summary>

### ijkl-minj-nlmk, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijkl-minj-nlmk/n1/b1` | 9.44956 ± 0.0279914 (W 0.00489099) | 17.7484 ± 0.0274179 (W 0.00574607) | 10.6452 ± 0.0443425 (W 0.0092207) | 🔵 tcontract 1.88× faster than `ttgt` | 🔵 tcontract 1.13× faster than `tblis` |  | 2.55962 ± 0.00630358 (W 0.00231405) | 4.91385 ± 0.0180917 (W 0.00414662) | 2.84394 ± 0.0212239 (W 0.00221648) | 🔵 tcontract 1.92× faster than `ttgt` | 🔵 tcontract 1.11× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>ijkl-mink-jnlm</code>: c64</summary>

### ijkl-mink-jnlm, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijkl-mink-jnlm/n1/b1` | 9.18337 ± 0.00797046 (W 0.00492645) | 17.7508 ± 0.0261694 (W 0.0290636) | 10.3987 ± 0.0202472 (W 0.00841198) | 🔵 tcontract 1.93× faster than `ttgt` | 🔵 tcontract 1.13× faster than `tblis` |  | 2.47929 ± 0.00551156 (W 0.00189393) | 4.98179 ± 0.00546873 (W 0.0162002) | 2.74796 ± 0.0190669 (W 0.000966943) | 🔵 tcontract 2.01× faster than `ttgt` | 🔵 tcontract 1.11× faster than `tblis` |  |

</details>

<details markdown="1">
<summary><code>ijkl-minl-njmk</code>: c64</summary>

### ijkl-minl-njmk, tcbench

Threads: `1T` (CPU 0), `4T` (CPU 0-3)

| case | plan 1T | ttgt 1T | tblis 1T | vs `ttgt` 1T | vs `tblis` 1T | notes 1T | plan 4T | ttgt 4T | tblis 4T | vs `ttgt` 4T | vs `tblis` 4T | notes 4T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ijkl-minl-njmk/n1/b1` | 9.41403 ± 0.0355372 (W 0.00383015) | 17.745 ± 0.0217379 (W 0.0072215) | 9.64204 ± 0.0790217 (W 0.00371276) | 🔵 tcontract 1.88× faster than `ttgt` | · |  | 2.54057 ± 0.00359995 (W 0.00291076) | 4.90031 ± 0.01329 (W 0.00279277) | 2.58345 ± 0.0123767 (W 0.00275398) | 🔵 tcontract 1.93× faster than `ttgt` | · |  |

</details>

Repeated process sets describe observed repeatability under the recorded order schedule; they are not a paired baseline/candidate experiment and do not establish equal performance between engines.

## Measurement conditions and provenance

<details markdown="1">
<summary>What this run measured, how, and on what hardware</summary>

- tprims rows: `tprims` (the provider in the measured revision; see library above); `openblas` (the provider in the measured revision; see library above)
- external providers: `tblis` 2.0 @ `b16a732939d8454021e0a0f0097cf1cc1dd3ab19` tag `v2.0-beta2` sha256 `a7ddb0fba1fcaf1d5b5661e2e3e9bdfaa6e718db48d692be4e1e98ce6dc09970` (TBLIS 2.0, configuration skx; bundled BLIS 358e689cadd6757f564a2992cf46a2f7d6fa6bb0; built with ./configure --prefix=/home/ningyuan/projects/t4a_bench/workspace/tcontract-benchmark/target/tblis-v2.0-beta2 --with-blis-config-family=skx (cmake, Unix Makefiles, Release); libtblis.so sha256 a7ddb0fba1fcaf1d)
- harness commit: `7a3a6e365380feab1096034f34a0d1acdfe9311f`
- toolkit commit: `fb9b11c9908df363edf9ab5ebd6a5d3a94ff6c01`
- measured binary SHA-256: `2176740f374b67daced6ce75886305008a5c87b8b0a618d627222845b7dd3610`
- timing policy: v2, median of 5 reps, priming 1500 ms (time-based, identical on every row)
- guards: idle window 3 s, max busy 5.0% including SMT siblings, 3 attempts
- command: `scripts/v2/record_run.py tcbench epyc-9575f tcbench --external-provider-json target/tblis-providers.json --aa 3 --reps 5 --prime-ms 1500 --label pub-20261223-tcbench-56abe0d7`
- raw data: `data/v2-results/tcbench/epyc-9575f/tcbench/20261223T134355Z-pub-20261223-tcbench-56abe0d7/`

**What was measured**

The `TCCG tensor-contraction corpus` workload, declared in `benchmarks/suites-v2/tcbench.yaml`: its blind spots and the notes for each engine row live there, once, rather than being repeated on every page. The lines below are what this run itself recorded.
- `plan` as built in this run: `tprims` (the provider in the measured revision; see library above)
- `ttgt` as built in this run: `openblas` (the provider in the measured revision; see library above)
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
  - 1T: min 3338691 kHz, mean 3346165.334 kHz, median 3344006.0 kHz; max 43.375 °C; observer `8-63, 72-127`; no frequency floor declared (3 cell(s), 1341 sample(s))
  - 4T: min 3300000 kHz, mean 3352423.005 kHz, median 3353474.0 kHz; max 47.375 °C; observer `8-63, 72-127`; no frequency floor declared (3 cell(s), 1326 sample(s))
</details>
