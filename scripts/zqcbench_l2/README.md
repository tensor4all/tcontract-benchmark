# `zqcbench_l2` — Standalone ZQCBench L2 Diagnostic Runner & Offline Report Tool

Diagnostic-only runner and offline report generator for **ZQCBench L2** control-knob verification (plan 3.2: `work`, `footprint`, `aspect`, `layout`, `dtype`, `threads`, and guard/refusal contracts).

## Non-goals & Isolation

This tool is **not** part of the timing-v2 publication pipeline:

- Does **not** call `scripts/v2/record_run.py`, `publish_report.py`, `publish.sh`, or `gen_index.py`.
- Does **not** read `benchmarks/suites-v2/zqcbench.yaml` as an L2 plan or population source.
- Refuses to write output into `data/v2-results/` or `result-v2/`, and uses `manifest.json` (`schema: zqcbench-l2-run/v1`) instead of `run.yaml`.
- Evaluates whether each L2 control knob validly answers its diagnostic question (`confirmed` / `unresolved` / `uninformative`), **not** candidate-algorithm optimization scores.

## CLI Subcommands

Invoke from the repository root with `python3 -m scripts.zqcbench_l2 <subcommand>` (or `PYTHONPATH=scripts python3 -m zqcbench_l2 <subcommand>`):

1. **`plan`** (dry-run, default safe — never launches any subprocess):
   ```bash
   python3 -m scripts.zqcbench_l2 plan \
     --plan path/to/l2-plan.yaml \
     --seed-manifest path/to/zqcbench_seed_manifest.json \
     --binary /path/to/zqcbench \
     --out /path/to/l2-out \
     --phase both \
     --format json
   ```
2. **`precheck`** (executes `zqcbench verify`, requires `--execute`):
   ```bash
   python3 -m scripts.zqcbench_l2 precheck \
     --plan path/to/l2-plan.yaml \
     --binary /path/to/zqcbench \
     --out /path/to/l2-precheck \
     --execute --mode real --profile <host-profile> \
     --harness-dir /path/to/tcontract-rs
   ```
3. **`timing`** (executes `zqcbench run` across `passes` repeats, requires `--execute`; in `real` mode also requires `--profile` and an external `--wrapper`):
   ```bash
   python3 -m scripts.zqcbench_l2 timing \
     --plan path/to/l2-plan.yaml \
     --binary /path/to/zqcbench \
     --out /path/to/l2-timing \
     --execute --mode real --profile <host-profile> \
     --wrapper '/path/to/pinned.sh --cpus {cpu_set} --guard {guard_log} --' \
     --cpu-set 1=0 --cpu-set 4=0-3 \
     --harness-dir /path/to/tcontract-rs \
     --tblis-root "$TBLIS_ROOT" \
     --tblis-providers-json /path/to/tblis-providers.json
   ```
4. **`report`** (pure local offline analysis -> `report.md`, `summary.json`, `summary.csv`, `pairs.csv`):
   ```bash
   python3 -m scripts.zqcbench_l2 report \
     --run-dir /path/to/l2-timing \
     --out-dir /path/to/l2-report
   ```

## Command Protocol Notes

- Engines are passed via `--engines` (never `--rows`).
- Multi-pass repetition (`passes`, default `2`) is expanded by the runner into distinct `pass0`, `pass1`, ... invocations with separate output stems; **`--aa` is never passed to `zqcbench`**.
- Each point executes in its own process at a single `--threads` budget with inherited thread variables (`OMP_NUM_THREADS`, `RAYON_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `VECLIB_MAXIMUM_THREADS`, `MKL_NUM_THREADS`) stripped.
- `--max-gib` enforces the operand footprint guard (`cap_basis: operand_footprint_ABC` recorded in `manifest.json`).

## Plan Schema (`zqcbench-l2-plan/v1`)

```yaml
schema: zqcbench-l2-plan/v1
name: plan32-control-check
defaults:
  reps: 5
  prime_ms: 1500
  passes: 2
  engines: [plan, tblis]
  threads: 1
  dtypes: [c64, f64]
  statistic: median
  max_gib: 16.0
  footprint_mismatch_tol: 0.01
points:
  - id: ref_coulomb_t1
    knob: reference
    family: pbc_r_ri_gdf_hf_corpus/coulomb.matrix
    tiers: [1]
    threads: 1
    max_gib: 16.0
    expect:
      outcome: run
      intrinsic_dtype: c64
      is_reference: true
    question: Same-session reference baseline at 1 thread.

  - id: work_59606_t1
    knob: work
    family: pbc_r_ri_gdf_hf_corpus/coulomb.matrix
    tiers: [1]
    control: work=59606
    threads: 1
    max_gib: 16.0
    expect: run
    pair_with: ref_coulomb_t1
    question: Does work=59606 separate cleanly from the reference baseline?
```

## Running Tests

All tests use standard-library `unittest` with a temporary fake `zqcbench` script (no real binary or timing required):

```bash
python3 -m unittest discover -s scripts -p 'test_zqcbench_l2_*.py'
```

### `l2_evidence=2` Contract (`tcontract-rs` `815b8b75`) & Compatibility

This runner targets the merged `tcontract-rs` `815b8b75` (`#285`) **`l2_evidence=2`** contract and **requires `l2_evidence=2`** on control diagnostics (legacy `l2_evidence=1` payloads are rejected rather than mixing v1/v2 semantics):

- **`execution_status` priority**: Explicit harness `execution_status` (`ok`, `not_applicable`, `unsolvable`, `above_cap`, `refused_by_policy`, `failed`) takes precedence over free-text inference while native CSV `status` (`ok`/`skipped`) is stored separately in `csv_statuses`. Terminal `reason=` free text (including embedded `; ` or `=`) is preserved verbatim.
- **`layout_relation` consumption**: Parses `layout_relation` (`base`, `distinct`, `same_as_base`, `duplicate_of:<preset>`, `unavailable`). `same_as_base` (against reference/base) and `duplicate_of:<preset>` (equivalent to an earlier preset) are marked `uninformative` with concrete reasons while retaining descriptive timing rows; explicit `layout=` tags are still cross-checked fail-closed.
- **`away_from_reference_extents` & provenance**: Reports v2 values `yes` (differs from reference extents), `no` (equal), or `unavailable` (no comparable plan), alongside `value_source=seeded`, `cap_basis=operand_footprint_ABC`, and `diagnostic_basis` (`whole_tensor`, `route_slice`, `abstract_equation_not_route_slice`, `reference_declaration`).

### Reference-baseline layout/extent identity inputs & `--seed-manifest`

Non-control harness rows emit no `l2_evidence` (notes carry only `call=...; source=...; <engine notes>`). For `work`/`footprint`/`aspect` pairs the report checks `realized_extents` against the target's `reference_extents` when the baseline is a reference row; for `layout` pairs supply the row's optional `equation` field (e.g. `equation: "P,rPuv->ruv"`) on plan points — or pass `--seed-manifest path/to/zqcbench_seed_manifest.json` to auto-fill missing `equation` fields by `corpus/case` and fail closed (`PlanValidationError`) on any mismatch or unknown family. Identity or footprint-equivalence gates that cannot be evaluated are marked `uninformative` with an explicit reason, never silently passed. Both runner output directories and `report --out-dir` refuse paths inside `result-v2/` or `data/v2-results/`.
