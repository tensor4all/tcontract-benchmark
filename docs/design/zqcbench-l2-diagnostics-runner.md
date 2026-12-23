# Design: Standalone ZQCBench L2 Diagnostics Runner & Offline Report Tool

## Purpose and Scope Boundary

Before launching automated algorithmic research (`sci-brain` auto-research) against `tcontract`, ZQCBench's L2 control knobs (`work`, `footprint`, `aspect`, `layout`, `dtype`, `threads`) and guard refusals must be validated to confirm that each knob cleanly answers its intended diagnostic question and produces auditable artifacts.

This tool (`scripts/zqcbench_l2/`) is strictly **diagnostic-only**:

- **Zero overlap with timing-v2 publication**: It does not invoke `scripts/v2/record_run.py`, `publish_report.py`, `publish.sh`, or `gen_index.py`; does not read or modify `benchmarks/suites-v2/zqcbench.yaml`, `benchmarks/campaign-*.yaml`, `benchmarks/profiles.yaml`, `pins/`, `data/v2-results/`, or `result-v2/`.
- **Distinct from candidate scoring**: Verdicts (`confirmed`, `unresolved`, `uninformative`) judge whether a control mechanism validly discriminates its declared dimension, not whether an algorithm candidate achieved a speedup.

## Decoupling From the Parallel `tcontract-rs` L2 Cleanup PR

The `tcontract-rs` harness is concurrently refining L2 `--control` semantics (plan-only abstract work, Tier-2 reference layout, layout deduplication, operand footprint guard, `value_source`/`away` consistency, non-zero exit on empty diagnostics, and separation of `execution_status` vs verdict).

To avoid coupling this runner to unsettled enum names:

1. **Loose `key=value` notes parser** (`scripts/zqcbench_l2/evidence.py`): splits `notes` on `"; "` (preserving bare `;` inside values such as `layout=a=uiPr;b=rPiv;c=vu`) and partitions each token on the first `"="`. Unrecognized keys are retained in `extra_fields`, non-`k=v` kernel summaries in `free_tokens`, and the verbatim `raw_notes` string is always preserved.
2. **Centralized adapter map** (`ADAPTER_KEY_MAP` in `evidence.py`): maps both current `tcontract-rs` keys (`cap_policy`, `away_from_reference_extents`, `planner_route_*`, `target_difference`, ...) and planned keys (`cap_basis`, `diagnostic_basis`, `execution_status`, `duplicate_of`, `resolved_layout`, `footprint_mismatch_rel`) into a single normalized `L2Evidence` dataclass. Reconciling final upstream key names requires editing only `ADAPTER_KEY_MAP`.
3. **Standard-library `csv` parsing**: consumes the canonical 33-column timing CSV header and 12-column census CSV header without reordering them, while emitting explicit `CsvDiagnostics` for missing, extra, or reordered columns.

## Execution & Safety Model

- **Declarative plans** (`zqcbench-l2-plan/v1` in `plan.py`): validated fail-closed with exact YAML positions for unknown keys, bad types, invalid `pair_with` links, or L1 suite files mistakenly passed as L2 plans.
- **Explicit CLI contract**: uses `--engines` (never `--rows`), single `--threads` per process, explicit `--tiers` (`1` or `2`), `--max-gib` (`cap_basis: operand_footprint_ABC`), single `--family`, and runner-expanded multi-pass repetition (`passes`, default 2) with separate per-pass output paths. `--aa` is never passed to `zqcbench`.
- **Execution safety gates** (`runner.py`):
  - Refuses to launch any subprocess without `--execute`.
  - In `real` mode, requires `--profile` and (for `timing`) an external `--wrapper` template (`pinned.sh`, `taskset`, `srun`, etc.) with no hardcoded host paths.
  - Refuses to write inside `data/v2-results/` or `result-v2/`.
  - Strips inherited thread variables (`OMP_NUM_THREADS`, `RAYON_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `VECLIB_MAXIMUM_THREADS`, `MKL_NUM_THREADS`) before each child process.
  - Writes `manifest.json` (`schema: zqcbench-l2-run/v1`, `mode: mock|real`) with harness git commit/dirty state, binary SHA-256, optional `TBLIS_ROOT`/`libtblis.so` SHA-256 and archived provider JSON copy, host info, CPU binding, and per-invocation logs/exit codes/CSV diagnostics.

## Separation of `execution_status` and `verdict`

- **`execution_status`** (classified per invocation in `runner.py`): `ok`, `refused_expected`, `refusal_mismatch`, `above_cap`, `not_applicable`, `unsolvable`, `timeout`, `failed`.
  - For `expect: run`, exit code `0` with `0` `ok` rows or missing requested engines/L2 diagnostic tags (`@l2=` / `zqcbench-l2`) is classified as `failed` and excluded from timing aggregation.
  - For `expect: refuse`, expected exit code set and reason substrings are checked against stdout, stderr, and census notes; mismatches raise `refusal_mismatch` alerts.
- **`verdict`** (computed offline in `report.py` from `ok` timing passes only):
  - `uninformative`: endpoint did not succeed, duplicate or identical resolved layout, footprint/target mismatch exceeding `footprint_mismatch_tol` (default 1%), insufficient distinct levels, or `layout` planner route change when `allow_route_change_for_layout_packing` is false (while still reporting descriptive `layout+route` total-effect numbers).
  - `unresolved`: relative difference falls within combined measurement spread (never described as "no difference").
  - `confirmed`: all quality gates pass and the observable cleanly separates beyond measurement spread (or a `refuse` guard triggered as expected).

## Provenance & Mock Guards in Offline Reports

- `report.py` refuses to mix `mode: mock` and `mode: real` runs.
- Mock reports carry a top-level `MOCK / NOT MEASUREMENT EVIDENCE` banner in Markdown and `is_mock: true` in JSON.
- Pairing across distinct `tcontract-rs` commits or binary SHA-256 hashes (including optional `--external-l1-baseline` manifests) is refused by default unless `--allow-cross-revision-override` and `--override-reason` are supplied, which stamps a visible override warning in the report.

## Reference-baseline identity gates and output guards (2026-12-23 update)

- `report` output (`write_report_outputs`) applies the same `result-v2/` and `data/v2-results/` path ban as execution (`ExecutionSafetyError`, CLI exit 2).
- Reference rows without `--control` carry no `l2_evidence` fields. Extent-identity gates for `work`/`footprint`/`aspect` therefore compare target `realized_extents` with baseline `realized_extents` (control baseline) or target `reference_extents` (reference baseline). Layout identity compares explicit tags; for a reference baseline the tag comes from `base_ev.layout` or is derived from the point's optional `equation` via `A=<rev a>;B=<rev b>;C=<rev c>`. Non-evaluable identity or layout footprint-equivalence gates yield `uninformative`, not a pass.
- `plan` validation aligns `--base` with the harness (`layout`/`dtype` controls only, extent kinds `scale`/`work`/`footprint`/`aspect` with positive values), restricts `call` keys to `[A-Za-z_][A-Za-z0-9_]*`, and parses `reference_blocker_detail` values that contain `"; "`.
