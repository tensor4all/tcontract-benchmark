# Design: Standalone ZQCBench L2 Diagnostics Runner & Offline Report Tool

## Purpose and Scope Boundary

Before launching automated algorithmic research (`sci-brain` auto-research) against `tcontract`, ZQCBench's L2 control knobs (`work`, `footprint`, `aspect`, `layout`, `dtype`, `threads`) and guard refusals must be validated to confirm that each knob cleanly answers its intended diagnostic question and produces auditable artifacts.

This tool (`scripts/zqcbench_l2/`) is strictly **diagnostic-only**:

- **Zero overlap with timing-v2 publication**: It does not invoke `scripts/v2/record_run.py`, `publish_report.py`, `publish.sh`, or `gen_index.py`; does not read or modify `benchmarks/suites-v2/zqcbench.yaml`, `benchmarks/campaign-*.yaml`, `benchmarks/profiles.yaml`, `pins/`, `data/v2-results/`, or `result-v2/`.
- **Distinct from candidate scoring**: Verdicts (`confirmed`, `unresolved`, `uninformative`) judge whether a control mechanism validly discriminates its declared dimension, not whether an algorithm candidate achieved a speedup.

## Contract Alignment With Merged `tcontract-rs` `815b8b75` (`l2_evidence=2`)

The upstream L2 cleanup PR (`tensor4all/tcontract-rs#285`, merged at `815b8b75b3990090d2570221c7cd4bbc87b15c99`) finalized the **`l2_evidence=2`** contract (documented in `tcontract-rs` `docs/design/zqcbench-l2-controls.md`). Per that specification, this runner **requires `l2_evidence=2`** on control points and refuses legacy `l2_evidence=1` rows instead of guessing mixed semantics.

1. **Loose `key=value` notes parser** (`scripts/zqcbench_l2/evidence.py`): splits `notes` on `"; "` (preserving bare `;` inside values such as `layout=a=uiPr;b=rPiv;c=vu`) and partitions each token on the first `"="`. Continuation fragments of `reference_blocker_detail` and `refusal_reason` are rejoined, and once the terminal `reason=` key begins on a skipped note, every remaining `"; "` segment is retained verbatim inside `reason` (even if it contains `=`). Unrecognized keys stay in `extra_fields`, non-`k=v` kernel summaries in `free_tokens`, and `raw_notes` is preserved verbatim.
2. **Centralized adapter map** (`ADAPTER_KEY_MAP` in `evidence.py`): maps `l2_evidence=2` fields (`execution_status`, `diagnostic_basis`, `cap_basis=operand_footprint_ABC`, `cap_policy`, `value_source=seeded`, `layout`, `layout_relation`, `away_from_reference_extents=yes|no|unavailable`, `reference_extents`, `realized_extents`, `footprint`, `mac`, `planner_route_*`, terminal `reason`) into one normalized `L2Evidence` dataclass. `duplicate_target` is derived directly from `layout_relation=duplicate_of:<preset>`.
3. **Standard-library `csv` parsing**: consumes the canonical 33-column timing CSV header and 12-column census CSV header without reordering them, while emitting explicit `CsvDiagnostics` for missing, extra, or reordered columns.
4. **Optional `--seed-manifest` equation helper** (`plan.py`): loads `{corpus/case: equation}` from a pinned `zqcbench_seed_manifest.json` using stdlib `json`, auto-fills missing point `equation` fields, and raises `PlanValidationError` if a hand-typed `equation` disagrees with the manifest or if a `family` is absent. Mock plans remain runnable without `--seed-manifest`.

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

### Runner session status vs. harness `execution_status` (`l2_evidence=2`)

The runner always stores raw CSV `status` values (`ok`/`skipped`) in `csv_statuses` and the explicit harness `l2_evidence=2` `execution_status` in `harness_execution_status`, prioritizing the explicit harness value over free-text fallback:

A timeout is classified first and a CSV parse error (timing or census) second, whatever the exit code; the other rows apply only when neither occurred.

| Plan `expect` | Harness exit / `l2_evidence=2` `execution_status` | Runner `execution_status` | Enters timing stats? |
|---|---|---|---|
| `run` | Exit `0`, all requested engines `ok`, `l2_evidence=2`, `execution_status=ok` | `ok` | Yes |
| `run` | Exit non-zero (`3` incomplete / `1` failed) with explicit `refused_by_policy` | `refused_by_policy` | No |
| `run` | Exit non-zero with explicit `above_cap` / `not_applicable` / `unsolvable` / `failed` | Same explicit status | No |
| `run` | Exit `0` with `0` `ok` rows, missing engine, or v1 `l2_evidence` | `failed` | No |
| `run` | CSV parse error, any exit code | `failed` | No |
| `refuse` | CSV parse error, even if the exit code and reason match | `refusal_mismatch` (alert) | No |
| `run` / `refuse` | Subprocess timeout | `timeout` | No |
| `refuse` | Non-zero exit in allowed set (default `1, 2, 3`), `0` `ok` rows, all `reason_contains` matched | `refused_expected` | No |
| `refuse` | Exit `0`, unexpected exit code, any `ok` row, or missing `reason_contains` substring | `refusal_mismatch` (alert) | No |

### `layout_relation` and Offline Verdicts

- **`verdict`** (computed offline in `report.py` from `ok` timing passes only):
  - `uninformative`: endpoint did not succeed; control evidence is not `l2_evidence=2`; `layout_relation=duplicate_of:<preset>` (equivalent to an earlier preset — not counted as independent layout evidence while retaining descriptive timing data); `layout_relation=same_as_base` relative to a reference/base baseline (or explicit `layout=` tag equal to baseline / `equation`-derived `base_order`); `layout_relation=unavailable`; non-evaluable identity/footprint-equivalence gates; footprint/target mismatch exceeding `footprint_mismatch_tol` (default 1%); insufficient distinct levels; or `layout` planner route change on `plan` when `allow_route_change_for_layout_packing` is false (while still reporting descriptive `layout+route` total-effect numbers; `planner_route_*=not_applicable` on non-planner engines such as `tblis` is never treated as a route change).
  - `unresolved`: relative difference falls within combined measurement spread (never described as "no difference").
  - `confirmed`: all quality gates pass and the observable cleanly separates beyond measurement spread (or a `refuse` guard triggered as expected).

### Runtime `away_from_reference_extents` and `diagnostic_basis`

- `away_from_reference_extents` reports literal `yes` (realized extents differ from reference), `no` (equal), or `unavailable` (no comparable plan) — never `unverified`.
- `value_source` is always `seeded`; `cap_basis` is `operand_footprint_ABC`; `diagnostic_basis` is one of `whole_tensor`, `route_slice`, `abstract_equation_not_route_slice`, or `reference_declaration`.

## Provenance & Mock Guards in Offline Reports

- `report.py` refuses to mix `mode: mock` and `mode: real` runs.
- Mock reports carry a top-level `MOCK / NOT MEASUREMENT EVIDENCE` banner in Markdown and `is_mock: true` in JSON.
- Pairing across distinct `tcontract-rs` commits or binary SHA-256 hashes (including optional `--external-l1-baseline` manifests) is refused by default unless `--allow-cross-revision-override` and `--override-reason` are supplied, which stamps a visible override warning in the report.

## Reference-baseline identity gates and output guards (2026-12-23 update)

- `report` output (`write_report_outputs`) applies the same `result-v2/` and `data/v2-results/` path ban as execution (`ExecutionSafetyError`, CLI exit 2).
- Reference rows without `--control` carry no `l2_evidence` fields. Extent-identity gates for `work`/`footprint`/`aspect` therefore compare target `realized_extents` with baseline `realized_extents` (control baseline) or target `reference_extents` (reference baseline). Layout identity compares explicit tags; for a reference baseline the tag comes from `base_ev.layout` or is derived from the point's optional `equation` via `A=<rev a>;B=<rev b>;C=<rev c>`. Non-evaluable identity or layout footprint-equivalence gates yield `uninformative`, not a pass.
- `plan` validation aligns `--base` with the harness (`layout`/`dtype` controls only, extent kinds `scale`/`work`/`footprint`/`aspect` with positive values), restricts `call` keys to `[A-Za-z_][A-Za-z0-9_]*`, and parses `reference_blocker_detail` values that contain `"; "`.
