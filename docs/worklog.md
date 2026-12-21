# Work log

Design decisions, what was rejected, and what is still open. Measurements live
in `result/`; this file holds the reasoning.

## 2026-12-21 — prepare the ZQCBench L1 recording at 76963cb9

The recording uses tcontract-rs `76963cb932707376ca7acec4fb64b33767edb2e7` and the toolkit merge
`e5775dd9e7396d66515fabd85a89c5bb7f784397` (campaign-toolkit#184). That revision descends from the
originally requested `89a7abc7…` and adds the recorder-required boundary-protocol b1 support
(tcontract-rs#279). The measurement host is `ps`
(`10.120.17.142`), matching `epyc-9575f`; Slurm job 665 on the exclusive `bench` partition proved
the declared 1T/4T CPU sets available, governor `performance`, and boost zero on every CPU. The
normal boost-on/schedutil state is restored by the allocation epilog.

The release harnesses were built from a clean checkout with the declared features. ZQCBench links
the unchanged TBLIS v2.0-beta2 `skx` prefix at commit `b16a732939d8454021e0a0f0097cf1cc1dd3ab19`
(BLIS `358e689cadd6757f564a2992cf46a2f7d6fa6bb0`, library SHA-256
`a7ddb0fba1fcaf1d5b5661e2e3e9bdfaa6e718db48d692be4e1e98ce6dc09970`); its binary SHA-256 is
`edfaafc070e4d12b79e81f0be6fa3720ac604c5e970ad329f7340e11b72ccf6d`. All four suite censuses were
regenerated at the measured revision. ZQCBench retains 70 families (63 tier 1 and 7 tier 2), 504
cells, and 34 calls / 78 engine arms / 252 census rows per budget, with no disagreements. Every
scientific suite body is byte-identical to `origin/main`; only harness revision/path headers moved.
The three sibling campaigns must also be recorded at the new revision before the shared pin moves.
No timing has been recorded at the time of this preparation entry.


## 2026-12-20 — the second review fixes; the suite re-pins to 1bbf4394

The second review's fixes committed the harness at `1bbf4394e001dc56299add505d7725461283a519`: the standard
verify now covers A-side conjugation (the written-out comparison runs for A-conjugate rows too, so the census
summary reads 34 calls and 78 engine arms), `seed-gen` checks its byte products against `--max-gib` without
overflow, a failed engine keeps its own census note instead of a generic skip, and the stale runtime-manifest
documentation is corrected. The ZQCBench suite above is regenerated mechanically from that revision's untimed
census — the harness-path header lines move and the arms count becomes 78; the corpus (`3ef447c…`), the
scientific declaration and the other suites' pins (`807183f…`) are unchanged.

## 2026-12-19 — the review fixes; the suite re-pins to b6e0029a

The independent-review fixes committed the harness at `b6e0029ac976e5f01f6ae1a7b88444f4c73216f2`: A-side
conjugation is implemented (each operand's declared view is carried per role into the engines, with alias-safe
materialization), acceptance identity and digests are enforced rather than printed, planner and CLI failures
propagate instead of passing silently, and the boundary arithmetic (extents, fixtures, kconserv modular math) is
checked, with generated operand arrays moved rather than cloned. The ZQCBench suite above is regenerated
mechanically from that revision's untimed census — only the harness-path header lines move; the corpus
(`3ef447c…`), the scientific declaration and the other suites' pins (`807183f…`) are unchanged.

## 2026-12-19 — the record-path simplification; the suite re-pins to cd41d6d6

The follow-up pruning committed the harness at `cd41d6d6f7070f8aa206d32d84549990958a566c`: `seed-gen` now truly
avoids full row construction (the tensor-only registry builds no rows and no row numbers), the duplicated
record/mesh/kconserv adapters and the binary-side record shim are gone (one lib adapter, one testkit reader),
the L2 test assertions are compacted without coverage loss, and the oracle tool keeps its explicit `--output`
path because the campaign's g21 bridge invokes it with one. The ZQCBench suite above is regenerated mechanically
from that revision's untimed census — only the harness-path header lines move; the corpus (`3ef447c…`), the
scientific declaration and the other suites' pins (`807183f…`) are unchanged.

## 2026-12-18 — the A–E pruning; the suite re-pins to a71a7803

The subtractive pruning of the A–E scaffolding committed the harness at `a71a78039afde029646d21b9cadecc066d43cba1`:
the development/oracle Python tools are back to their single owners at `benchmarks/scripts/`; the Rule 2A record
reader stays single-owned in `tcontract-testkit::zqcbench` and reaches the bench only through a test-only
`fixture` feature (a self dev-dependency), so no release build links the testkit; `seed/manifest.rs` is one
cohesive module again, with `seed-gen` still lazy (the tensor registry builds no rows or row numbers) and the L2
plan still transformed straight off the reference `SitePlan` (reference-cap and plan-only semantics unchanged);
the A–E-only test and per-module inflation is deleted. The ZQCBench suite above is regenerated mechanically from
that revision's untimed census — only the harness-path header lines move; the corpus (`3ef447c…`), the scientific
declaration and the other suites' pins (`807183f…`) are unchanged.

## 2026-12-18 — the A–E harness structural cleanup; the suite re-pins to 87e9301a

The harness branch's final structural commit (`87e9301af1217e8132f7df6b710fd295b5eec386`, on the clean base the
committed suite was generated at, `9436cb47…`) completed the A–E structural cleanup: development/oracle tools
and the single Rule 2A record reader moved to `tcontract-testkit` (a dev-only dependency of `tcontract-bench`)
with per-system parent-count completeness checking; a lazy tensor registry so `seed-gen` constructs no rows or
row numbers; L2 plans derived from one reference `SitePlan` (reference cap/plan-only semantics unchanged);
`benchmarks/src/seed/manifest.rs` split into six responsibility modules (`types`, `specs`, `construct`,
`plan`, `realize`, `accept`) under `benchmarks/src/seed/manifest/`, with subject-owned tests moved to
per-module `tests/*.rs` files, `include!("tests_realized.rs")` replaced with inlined constants, and all
public re-exports preserved so `static_corpus.rs` and every caller compile without churn.  No runtime census,
no `static_corpus.rs`, no scientific data changed.

The suite was regenerated mechanically from that exact binary — release, `tblis`, built by
`scripts/build_for_tprims_rev.sh` from the clean linked harness checkout (rev `87e9301a…`, dirty=false) —
with the explicit corpus manifest/provenance/corpus/commit arguments.  Two generations from the same binary
are byte-identical, and the file differs from the committed one in three header lines only: the harness
path/revision and the two census command lines.  70 families (63 + 7), 504 cells.  The pin
`pins/tcontract-rs-v2.rev` is unchanged (`807183f…`).  Historical entries below are evidence of their own
revisions and stay as they are.


## 2026-12-18 — the harness CI/docs cleanup changes no runtime identity; the suite re-pins to 9436cb47

The harness branch's final cleanup commit (`9436cb47455e5f6e94af3681119956dc37ea1a19`,
on the clean base the committed suite was generated at, `d5e2c8d…`) touched CI and
documentation only: CI drops the `py_compile` of `zqcbench_oracle_digests.py` (its unit
test importlib-loads and executes the script, so the separate compile step checked
nothing the test does not), adds no TBLIS or benchmark lane, and recomputes no oracle
digests anywhere (the corpus+numpy `--check` stays local and in `g21`); the harness's
seed README and provenance/worklog pages were condensed with superseded-reading notes.
This repository's `docs/v2-layout.md` now points the generator example's
`--seed-manifest` at the corpus manifest
(`../tcontract-qcbench-canonical-call/corpus/seed_generator/zqcbench_seed_manifest.json`)
instead of the manifest the harness stopped vendoring.

The suite was regenerated mechanically from that exact binary — release, `tblis`,
built by `scripts/build_for_tprims_rev.sh` from the clean linked harness checkout
(rev `9436cb47…`, dirty=false) — with the explicit corpus manifest/provenance/corpus/
commit arguments. The standard capped `verify` at 1T and 4T exited 3 as expected with
the same evidence the declaration states: 34 calls, 76 engine arms, 0 disagreements,
29 selected calls not run, 252 census rows, and every budget naming the compiled-in
corpus (`source manifest f8d35386…` from corpus commit `3ef447c…`). Two generations
from the same binary are byte-identical, and the file differs from the committed one
in three header lines only: the harness path/revision and the two census command
lines. 70 families (63 + 7), 504 cells. `pins/tcontract-rs-v2.rev` is unchanged
(`807183f…`); the three library suites are untouched. Historical entries below are
evidence of their own revisions and stay as they are.


## 2026-12-17 — the campaign binds the census to the compiled-in corpus, not a harness file

The harness (tcontract-rs `63c09995…`) stopped vendoring the runtime manifest entirely: its
runtime contract is `static_corpus.rs`, generated reviewed Rust compiled in, and every standard
`verify` report prints the compiled-in corpus's identity (`seed corpus : source manifest
<digest> from corpus commit <sha>`). The campaign generator followed:

- `--seed-manifest` and `--seed-provenance` now name corpus development/evidence sources
  (`corpus/seed_generator/zqcbench_seed_manifest.json` and `…_provenance.json`), both validated
  byte for byte against `git show <commit>:...` at the explicit `--seed-corpus-commit`; a
  provenance whose `runtime_manifest` binding does not match the pinned manifest bytes' SHA-256
  is refused, as are rows that are not the manifest's. The harness seed README's `at commit`
  check is gone — the harness vendors no manifest whose commit a README could pin.
- The static link is the census itself: `check_report_identity` parses the `seed corpus` line
  from every budget's report, requires exactly one per report, all budgets agreeing, the commit
  exactly the pinned corpus commit, and the fingerprint a prefix of the pinned manifest bytes'
  SHA-256 (the harness prints a 16-digit prefix; a full digest is accepted too). Negatives:
  missing line, wrong commit, wrong fingerprint, disagreeing budgets — none silently dropped.
- Everything else is unchanged and re-proven: five-column runtime registry parsing, rows/sizes/
  GEMM derived from the corpus manifest, coverage and blind spots recomputed from the delta-only
  provenance plus the pinned anchor index, exactly one suite, 70 families, 504 cells, 34 calls /
  76 arms / 0 disagreements / 252 census rows per budget, and a byte-identical regeneration.

`benchmarks/suites-v2/zqcbench.yaml` is regenerated at harness revision `63c09995…` with the
explicit corpus arguments. The pin `pins/tcontract-rs-v2.rev` is unchanged. Historical entries
below are evidence of their own revisions and stay as they are.
## 2026-12-17 — the corpus alone keeps the provenance; the generator reads it at a pinned commit

The corpus's delta-only provenance (`3ef447c1591ba60eec887eed10c4929e03554a04`,
"corpus: keep only delta provenance evidence") removed the coverage block, the anchor
summary and every derived row number from `zqcbench_seed_provenance.json`, and moved the
binding of the executable Rule 2A contract into the runtime manifest
(`momentum.record`). The harness (`tcontract-rs` `c1b22ac00b712b06b1bafe2e35595c9149fbdd27`)
stopped vendoring the artifact entirely and its `verify` registry is runtime-only
(`row | tier | A+B+C | sel | here`). The campaign generator followed:

- `scripts/gen_suite_from_census.py --harness zqcbench` no longer reads a provenance copy
  inside the harness. It takes the corpus repository (`--seed-corpus`), the corpus's
  provenance file (`--seed-provenance`) and an explicit pinned commit
  (`--seed-corpus-commit`, a full 40-digit id; a floating checkout is refused), and
  validates: the file's bytes equal `git show <commit>:corpus/seed_generator/
  zqcbench_seed_provenance.json`; the artifact's schema and its `runtime_manifest`
  SHA-256 binding match the harness manifest read; its rows are the manifest's; and the
  harness's vendored seed README pins the same corpus commit. The corpus commit and path
  are recorded in the generated suite header.
- The registry comparison checks names, tiers and derived sizes only: the size of every
  row is derived from its equation, index domains and system extents in Python
  (`derive_row_numbers`, the corpus `derive.py`'s definition) and must equal what the
  binary printed. Scope provenance, recording status and outer calls are the corpus
  evidence's; they are read from the pinned provenance for the declaration's blind spots
  and are not expected in the harness report.
- The delta-only artifact serializes no coverage and binds the anchor index alone
  (schema and SHA-256). The generator recomputes every count it reports -- rows by scope
  and recording, anchors by size and completeness, canonical-call selections and outer
  momenta, retired sites -- from the manifest, the artifact's per-row evidence and the
  validated `corpus/anchor_bundle/index.json` at the pinned commit. No duplicated
  coverage was restored; every scientific blind spot is preserved (tier 2 with its
  derived GEMM sides, scope basis status, `away_from_reference_extents: unverified`,
  `unknown_fixed_representative` outer momenta, retired/unrecorded semantics, external
  anchors, and the standing statement that no timing gate has been run on this
  contract).

The suite stays 70 families (63 + 7) and 504 cells. `benchmarks/suites-v2/zqcbench.yaml`
is regenerated mechanically at the harness revision
`c1b22ac00b712b06b1bafe2e35595c9149fbdd27` (the generator refuses to emit anything the
standard capped `verify` at 1T/4T does not state identically: 34 calls, 76 engine arms,
0 disagreements, 29 selected calls not run, 252 census rows). The pin
`pins/tcontract-rs-v2.rev` is unchanged (`807183f…`, the three library campaigns); the
zqcbench suite's own revision lives in its header. Historical entries below are evidence
of their own revisions and stay as they are.

## 2026-12-15 — complete replacement of ZQCBench by the seed corpus (author-level; nothing published)

ZQCBench is one suite now, not an old/new migration. The active corpus is the 70 rows of the
ZQCBench seed manifest: 63 tier-1 rows at their manifest reference extents and 7 tier-2 rows
declared with their original footprints but never run. The old 105 fixed families are removed
from active harness code, the generator and the campaign declaration. Old result pages and raw
records remain immutable historical evidence only.

The harness (`tcontract-rs` branch `zqcbench-replacement`) has one normal command pair:
`zqcbench run` and `zqcbench verify`, both reading manifest rows directly. `run` times one
canonical call per selected row through the requested engines; generation and anchor
loading stay outside the timed region. `verify` checks the canonical call of selected rows,
including recorded outputs, conjugate views and the documented rounding allowance, and writes
the standard timing-v2 census CSV. Both accept the recorder contract (`--rows` engine rows,
`--dtype c64,f64`, `--family` manifest rows, `--n 1 --batch 1`). Wrong-dtype cells are
`skipped`; standard `verify` prints `all comparisons within tolerance` when no comparison
failed. There is no `seed-run` or `seed-verify`. `seed-accept`, `seed-gate`, `seed-gen` and
`seed-align` remain experimental tools beside the normal path.

The campaign declares one ZQCBench suite, `benchmarks/suites-v2/zqcbench.yaml`: 70 families
(63 in population `zqcbench`, 7 in the non-running `zqcbench-tier-2` group), four suites total
with the other three harnesses, 504 declared cells. The former `zqcbench-seed.yaml` is
removed. `scripts/gen_suite_from_census.py --harness zqcbench` reads the standard `verify`
registry and timing-v2 census CSV of the requested grid and checks the manifest and census
consistency. The `epyc-7763-hpc2` profile remains declared as development with boost-on
recorded, and `campaign_toolkit.check_generated`, declarations and the pinned suite checks pass
on the repository.

**Verified so far.** The harness passes its unit tests, clippy, rustdoc, release build and the
standard Python checks. The generator, suite declaration, campaign descriptors and generated
result indices validate locally.

**Canonical-call suite refresh (2026-12-15).** The harness was committed as
`6d9cb0d93ef93498add174200d4c6a847015668a` after the canonical-call contract landed:
121 tensors, 37 anchor-bundle files/159,054,256 bytes, one canonical call per row
(40 site-less, 27 sole recorded, 3 lexicographically chosen; response.static q
`unknown_fixed_representative`; three retired sites kept as provenance). The suite was
regenerated from that binary with the new anchor bundle: still 70 families (63 tier 1 + 7
tier 2) and 504 declared cells, but the standard capped verify now reports 34 calls/76
engine arms/252 census rows per budget (was 37/84/252 on the previous 127-tensor/46-file
manifest). The arm count is 76 because only four of the five conjugate-view rows conjugate
B; the written-out-conjugate check adds eight arms. No new gate was run: this is suite
generation and standard-verify evidence only. Earlier smoke/gate results remain tied to
the previous 127-tensor/46-file manifest and binary.

**License sync (2026-12-15).** The corpus was MIT-licensed at `41d5a13f…`
(root `LICENSE`, copyright 2026 Ning-Yuan Chen, covering the seed generator,
seed manifest, golden fixture, `call_realizations.json` and related seed
data). The harness provenance was synced at
`9c222473692f36e84ebcbc6d482b0de601e9b0cf`; the suite was regenerated from
that exact binary, changing only the header's harness path and source
revision. The seed data bytes are unchanged (manifest `b3c2e51e…`, golden
`8493bb7c…`, call realizations `5ae146b6…`); 70 families/504 cells, 34
calls/76 arms/252 census rows per budget. No new gate was run.

**Harness gate fix (2026-12-16).** The harness's complete local gate, run at
`9c222473` with the anchor bundle set, failed twice: the featureless workspace
clippy rejected three `Sized` label fields that are read only under `tblis`,
and the anchor-bundle test still expected the retired `k1` site of
`exchange.matrix`. Both were fixed and the 13-step gate passed on the tree
committed as `2940bca0b86a763541f953213881ce2abe49dbe3`; the suite was
regenerated from that exact binary, changing only the header's harness path
and source revision. The seed data bytes are unchanged (manifest `b3c2e51e…`,
golden `8493bb7c…`, call realizations `5ae146b6…`); 70 families/504 cells, 34
calls/76 arms/252 census rows per budget. This is suite generation and
standard-verify evidence only; no timing was run.

**Corpus pull request head and recorded_kptij (2026-12-16).** The corpus pull
request's head was rebased to `576d0783fa351fb7ea7a4fc6e3b8ac665b23d1fd`
(canonical-call commit `b829954…`, MIT `400a8d1…`, the license covering the
whole repository). Its manifest reads each canonical call's outer momentum
off the recordings: 45 `not_applicable`, 14 `realization_metadata`, 7
`recorded_site_tag`, 2 `recorded_kptij` (the GW `sigma.contract` and
`sigma.green`: the recorder kept `kptij`, the tag is only a call number) and 2
`unknown_fixed_representative` (`response.static` and the GW `screened.left`;
no value is claimed). One anchor file was re-indexed
(`complex_ri_ghf_gks_corpus__energy.trace__call__B.c128`, `d09dd103…`); the
bundle is still 37 files/159,054,256 bytes. The harness was committed as
`fdab8f4a7ea12e727002e64f42b6861f202ad454`: it gained `recorded_kptij` and
derives every row's external momentum from its recording, keeping
`response.static` and the GW `screened.left` required to be unknown. Its full
13-step local gate passed on that exact tree against a fresh anchor bundle
(`extern/zqcbench-canonical-anchor` now names it) and fresh reference vectors
(357 windows of 119 tensors, 68 whole tensors, digests unchanged). The suite
was regenerated from that exact binary and bundle, changing only the header's
harness path and source revision. Seed data: manifest `40004c98…`, golden
`8493bb7c…`, call realizations `5ae146b6…`; 70 families/504 cells, 34
calls/76 arms/252 census rows per budget. This is suite generation and
standard-verify evidence only; no timing was run.

**Harness CI test fix (2026-12-16).** The harness pull request's `test
(ubuntu-latest)` job (`cargo test --profile ci --workspace --no-fail-fast`, no
TBLIS feature) failed at `fdab8f4a`: four zqcbench tests assumed the TBLIS
engine was compiled, two of them hidden because a `die()` on `--rows
plan,tblis` ended the test process (exit status 2) before its summary. The
harness was committed as `041bda27228fd9d78630eb8b0be53b1697715117`, a
test-only change: the synthetic gate fixture reports `plan` and `tblis`
whatever is compiled, the engine-order count is derived from the engine list,
and the two run tests take their rows from the binary's engines. On that tree
the exact CI command passes (1094 passed, 0 failed, summary complete) and the
full 13-step local gate passes (1098/55/69/397). The release binary is
byte-identical to `fdab8f4a`'s (`9553df81…`); the suite was regenerated from
it at the new revision, changing only the header's harness path and source
revision. 70 families/504 cells, 34 calls/76 arms/252 census rows per budget.
This is suite generation and standard-verify evidence only; no timing was
run.

**Semantic cleanup: schema 2, all-seeded (2026-12-16).** The harness's anchor runtime,
its timing gate (`seed-gate`) and its output-placement experiment (`seed-align`) were
removed. The frozen source of the removed gate and alignment code is tcontract-rs
`041bda27228fd9d78630eb8b0be53b1697715117`, written against the anchor/schema-1
contract; it is not copied into this repository. The corpus split the seed runtime
contract from its evidence at `8841da21…`: the vendored manifest is schema 2 (rows,
tensors, systems and the reference mesh, the k-point table derived from the mesh), and
what the evidence says of a row -- scope provenance, recording, canonical call, outer
momentum, the calls the route makes of it -- is the vendored provenance artifact, bound
to the manifest by its SHA-256. Every row now runs on the seed generator; the recorded
operands are external statistical evidence that no command loads. The harness was
committed as `0fe1d4ead23efaa2938ae397ac0af92a4562acbc` (corpus pin in its seed README:
`8841da21…`; manifest `ec3d59b7…`, provenance `0de7c0bb…`).

`scripts/gen_suite_from_census.py` lost `--anchor-bundle` and `ZQCBENCH_ANCHOR_BUNDLE`.
It reads the measured checkout's manifest (`--seed-manifest`) and provenance artifact
(`--seed-provenance`), refuses an artifact that is not the evidence of that manifest
(schema, SHA-256 binding, rows), takes a row's tier and size from the manifest and its
calls, scope and recording from the artifact, and checks the registry against both before
any census is spent. The declaration's blind spots state the all-seeded census, the
external anchor evidence as the artifact counts it (13 rows by size, 12 with every
operand recorded, 37 files outside git), the canonical-call selections (27 sole recorded
site, 3 lexicographically smallest tag, 40 site-less) and outer momenta (45
`not_applicable`, 14 `realization_metadata`, 7 `recorded_site_tag`, 2 `recorded_kptij`,
2 `unknown_fixed_representative`), and that no timing gate has been run on this
contract: the gate and alignment reports belong to `041bda27` and the contract it
targeted. The one-buffer output policy is kept only as a fact of the standard runner
(each arm of a `run` call writes into one buffer of the call's).

The suite was regenerated mechanically from that exact binary (release, `tblis`,
built by `scripts/build_for_tprims_rev.sh` from the clean harness checkout, with the
TBLIS prefix and the FTZ preload of the earlier census runs; census at 1T then 4T,
pinned through the harness's `pinned.sh`): still 70 families (63 of tier 1, 7 of
tier 2) and 504 declared cells, with 34 calls/76 engine arms/252 census rows per budget
(68 ok and 184 skipped cells: the other-dtype cells and the 29 calls above `--max-gib 2`)
and 0 disagreements at both budgets. The suite's body is unchanged; its header, the
workload description and source, and the blind spots changed. Suite SHA-256
`2134a7db4ec5c65f9fa748c25e24504fdd48c9d6c593244a391d2e4ef6722961`. The generator's
unit tests (30), `campaign_toolkit.declarations` for each of the four descriptors,
`check_suite_declarations.py`, `validate_run.py` on every recorded run (11, 10, 2 and 1),
`gen_index --check` for each campaign, `campaign-check-generated` for each campaign and
`campaign-sync-pins --check` pass. This is suite generation and standard-verify evidence
only; no timing was run, and no new timing gate exists. The
earlier gate, placement and alignment reports remain evidence of the anchor/schema-1
contract at the revisions they name, not of this one. `pins/tcontract-rs-v2.rev` stays
`807183f57ce77622f0af197b8c4fa3dced9a84c5`; no result page, index or raw record changed.

**Validated replacement smoke (previous 127-tensor/46-file manifest and binary).**
Harness/library `5841f40a1f753a558163e12b221ffb36c5bc0069`,
campaign `64329f36aa938a24a8e9f12474c81183a3e3a7ff` and toolkit
`c554ac096ace6de17ce52dc7078b39333f5f5e89` ran on HPC2 job `14561219` on `cpu3-7`
(`a128m512ue`, exclusive, Performance `srun`, observer CPUs `8-127`). The offline vendored build
used the boost-on development host with local commits allowed. The measured binary SHA-256 is
`7a26dea97f63b9a6463adaae5c9cc7358de4b780190f2555e56c8eb4ec7851b7`. Standard verify at 1T/4T
with `--max-gib 2` wrote 252 census rows per budget, with no disagreements and all comparisons
within tolerance; exit 3 was expected because capped rows were not run.

The standard recorder covered exactly `pbc_r_ri_gdf_hf_corpus/exchange.matrix` and
`pbc_r_ri_gdf_hf_corpus/coulomb.matrix` through plan/tblis at 1T/4T, with 2 reps, 2 complete
process sets and 500 ms priming. Its 32 timing rows are 16 ok and 16 expected f64 skips; all six
guards were idle before and after. The partial, unpublished record passed `validate_run` on HPC2
and locally. Slurm marked the job `FAILED 1:0` only because the original post-record validation
command passed the record directory instead of `record/run.yaml`; the recorder itself completed,
the preserved record validates, and no timing was rerun for that invocation defect. Evidence is
in `/hpc2hdd/home/ningyuanchen/t4a_bench/scratch/zqcbench-replacement/results/14561219/record`
and locally in `tmp/zqc-replacement-smoke/attempts/14561219/`. The staging lessons are to keep
Cargo on the private offline vendor configuration, export `TBLIS_ROOT` to its children, and
pass `run.yaml` itself to post-record validation.

**Remaining limits.** The timing gate's conditional verdict belongs to the binary and commit it
names (`d3a102b5…`, `6dc9a12f`), not to later builds. It covers 15 anchor calls on one EPYC 7763
node with turbo on; the other 51 tier-1 rows are not timing-gated. The output alignment class
and one-buffer policy are reported gate evidence, not gate conditions. Away-from-reference L2
timing is unverified; tier 2 has no named host; the corpus repository states no license; and
the planned official recording still requires the publication/pin steps. No result page is
published and no commit is pushed.

## 2026-11-22 — the pages say which granularity they measure

The v1 pages carried a `prepare (µs)` column and the paragraph saying that the ratio compared a
prepared plan with a one-shot call (campaign PR #12, tprims-rs #96). The v2 report rendered
neither, so an engine table read "tcontract N× faster than `tblis`" with nothing saying that the
two rows were measured at different granularities — and the excluded work is not negligible:
`prepare_s` is above 5% of the timed call on 137-229 of the 588 tcbench rows, above 10% on 41 of
288 qcbench rows, and 54-65% of the calling time at the median on per-shape.

Every suite now declares the granularity, and `docs/timing-policy.md` states the arithmetic and
the measured sizes. The declaration is general rather than per-suite so it survives the corpus
changes it will outlive.

No cell was re-recorded. The six current pages were re-rendered from their recorded runs
(`report_run.py --run-dir`, then `publish_report.py`): each page differs from its previous
version by the new blind-spot paragraph and nothing else, and the manifests keep the
`suite_sha256` of the declaration they were measured under. The drift note `validate_run.py`
prints for them is the intended record of that, not a failure — the grid (engines, thread
budgets, dtypes, populations) did not change, only the text.

## 2026-11-17 — first zqcbench result: the c64 Coulomb gap

The first zqcbench page (`807183f`, `epyc-9575f`, skx TBLIS, full coverage)
shows the plan arm is not uniformly ahead on the complex c64 suite: it is
slower than TBLIS in 97 of 210 family/thread cells, with geometric-mean
plan/TBLIS 1.13 at 1T and 1.04 at 4T (plan 49.1 vs TBLIS 55.6 GF/s GM at 1T;
180.0 vs 186.7 at 4T). The losses concentrate in the Coulomb-type
contractions — `ov_10/somf.coulomb` 3.55x, `ov_10/jk.response.coulomb.matrix`
3.47x, `ov_20/somf.coulomb` 3.43x, `ov_20/ri-krhf.coulomb.matrix` 3.19x at
1T — while the plan is ahead on the batched `ri-krgw/sigma.contract`
(0.64-0.74) and `cd-x2ceom/quartic.response_oovv` (0.65-0.72). On the real
bench the qcbench plan is ahead on every family (GM 0.39-0.42), so the c64
Coulomb path is the exposed gap.

This is a descriptive first result: two process sets, the `epyc-9575f`
`role: development` host, and 11 of 420 engine cells flagged with a
between-start range over 5%; it is not a regression claim. The follow-up is
the c64 naux kernel, not the harness.

## 2026-11-17 — the fourth v2 campaign: `zqcbench`

`zqcbench` (the 35-case complex-orbital binary-contraction harness in
`tcontract-rs`, merged as tensor4all/tcontract-rs#199 at `807183f`) becomes the
fourth timing-v2 campaign: `benchmarks/campaign-zqcbench.yaml`, the generated
`benchmarks/suites-v2/zqcbench.yaml` (c64 only), the shim/site/CI entries, and
the generated index under `result-v2/zqcbench/`. The measured revision moves to
`807183f` for all four campaigns (stack PR campaign-toolkit#69, held at
`a045446` until the first recording at `807183f`).

This re-recording also carries the two corrections that were waiting on the
campaign side:

- The TBLIS substrate on the AVX-512 recording host is built with
  `TBLIS_BLIS_CONFIG_FAMILY=skx`. The pinned BLIS has no Zen5/AVX-512
  configuration, so a `zen3` build is AVX2-only and understates the external
  baseline against plan's AVX-512 kernels; `skx` is the AVX-512 stand-in. The
  `zen3` and `skx` pages are not mixed (see the benchmark job's
  `docs/why-skx-on-zen5.md`).
- `qcbench`'s suite is regenerated from the census at `807183f`, so it carries
  the #197 unique-selection swap (`df_tdhf/response.exchange.metric` ->
  `response.exchange.b_trial_pair`) and the vocabulary note; the `a045446`
  qcbench page is history.

## 2026-11-15 — the v2 evidence moves to a045446 on epyc-9575f

The shared `pins/tcontract-rs-v2.rev` cannot move ahead of its evidence
(`campaign-check-pin-recorded`, from the 2026-10-30 stack): a pin must name a
revision with a publication, and the newest publication must be at it. qcbench
needs `a045446` (the harness does not exist at `9f793ede`), so the pin can only
move if **all three** v2 campaigns have a publication there. The Zen5 host that
produced the `9f793ede` pages is not available; the calibrated replacement is
`epyc-9575f`, whose `bench` partition (root-owned Prolog/Epilog, `Exclusive=NODE`)
sets `boost=0` and all governors to `performance` for the job and restores the
daily baseline afterwards.

The generator now lists `epyc-9575f` as an optional profile for tcbench and
per-shape as well (qcbench already did), and all three suites were regenerated
from a census at `a045446` with the declared rows (tcbench `plan,ttgt,tblis`;
per-shape and qcbench `plan,tblis`). Recordings: reps 5, prime 1500 ms, 1T/4T,
f64+c64 for tcbench/per-shape and f64 for qcbench, inside the `bench` partition.

- tcbench and per-shape: `data/v2-results/{tcbench,per-shape}/epyc-9575f/`;
  their pages replace the Zen5 pages as current, which move to `HISTORY.md`.
- qcbench: its first page, `data/v2-results/qcbench/epyc-9575f/`.
- Every manifest records `cpufreq_boost 0`, governor `performance`, the 1T/4T
  CPU sets and the idle guard.

The toolkit side: campaign-toolkit#65 named `a045446` in the stack, and #67
dropped the `measured: 9f793ede` hold once the pages existed; this repository
then moved `requirements.txt` to that merge (`7332de7`) and
`campaign-sync-pins` wrote `pins/tcontract-rs-v2.rev = a045446`.
`gen_index --write` regenerated the three indexes; `declarations` (×3),
`gen_index --check` (×3), `campaign-check-pin-recorded` (×3),
`campaign-sync-pins --check` and `campaign-check-generated` all pass locally.

The cells are `role: development` and remain provisional by design: the node is
a shared, scheduler-managed server, so these numbers are the epyc profile's own
and are not comparable with the Zen5 or Zen2 cells. The plain
`boost=1`/`schedutil` baseline is restored between runs by the Epilog, and a
concurrent `research` job is left queued rather than preempted.

## 2026-11-11 — `qcbench` becomes the third v2 campaign

`qcbench` (the 24-case QC binary-contraction harness in `tcontract-rs`, merged as
tensor4all/tcontract-rs#187 at `ebf0e50`) gets a campaign: a fourth harness binary, a
third descriptor (`benchmarks/campaign-qcbench.yaml`), a generated suite, and the
`epyc-9575f` hardware profile. The measured binary publishes only `plan` and `tblis`;
the forced-packed route and TTGT are verification arms, not rows.

The measured revision could not be chosen here. No tcontract release contains #187
(v0.12.0 predates it), and `pins/tcontract-rs-v2.rev` is written by
`campaign-sync-pins` from the stack inside the pinned toolkit. campaign-toolkit#61
therefore names tcontract-rs main at `ebf0e50` with no version and no tag, as #57 did
for tenferro-rs; this PR bumps the toolkit pin to that merge commit and lets
`campaign-sync-pins` write the pin rather than typing it.

The descriptor declares `engines: {plan, ttgt, tblis}` even though this campaign
measures only two. The three v2 suites share `benchmarks/suites-v2`, and the
declaration checker validates every suite in the directory against the active
descriptor, so the engines map is the union of the rows any suite may select; the
per-shape descriptor already carries `ttgt` for the same reason. Which rows a suite
actually measures stays in the suite.

Moving the shared pin has a visible cost: the `tcbench` and `per-shape` pages
measured at `9f793ede` are no longer at the reference revision, so the regenerated
indexes move them to `HISTORY.md` and list their cells as `missing` until the next
`zen5-cpu` recording. That is the index's currency rule doing its job (a pin move
without a re-measure is expected), not a lost page; the history keeps the evidence.

The recording host is `epyc-9575f` (AMD EPYC 9575F: 128 logical CPUs, eight L3
domains, 251 GiB), added as a `development` profile. It is a shared, scheduler-managed
build server, so its cells are its own and not comparable with `zen5-cpu`/`zen2-cpu`;
the role moves to `measurement` only after boost-off is verified and an exclusive
allocation is the norm. No cell is recorded in this change: the host's 64 physical
cores were busy with another user's job and CPU boost was on, which the recorder
refuses. The suite and the empty index are the wiring; the first page is a separate
recording.

## 2026-10-19 — the v2 campaign runs on the shared toolkit

The toolkit pin moves from a feature-branch revision to its main (`95caeef`), which carries the
control decision on the unchanged row's median, the observer's affinity recorded in
`threads.observer`, the ancestor pin check and the shared merge procedure. `scripts/v2/` was already
a set of thin shims selecting one of this repository's two descriptors by campaign id, so the pin was
the only thing left between this campaign and the rest.

Dry run, `--no-publish`, one thread, `f64`, four process sets (four engines need a multiple of four),
`target/tblis-v2.0-beta2` as `TBLIS_ROOT` for the external provider's identity:

```
scripts/v2/record_run.py tcbench zen5-cpu tcbench --threads 1 --dtypes f64 \
    --aa 4 --reps 2 --prime-ms 250 --external-provider-json <tblis.json> --no-publish
```

Built `tcbench` out of `extern/tcontract-rs-v2` at the pinned revision, verified the grid, timed 784
rows across `plan`/`packed`/`ttgt`/`tblis`, wrote and validated `run.yaml`, and produced a report
without publishing it: `data/v2-results/tcbench/zen5-cpu/tcbench/20261019T091003Z-v2-dry-run/`.

The recorder refused the first attempt with "v2 requires clean, committed toolkit and harness source"
because the pin edit was uncommitted - the same check that guards every other campaign. No timing
was published from either attempt.

## 2026-10-13 — the gate is content only, and the smoke build is gone

**What CI did.** Every PR ran `index` (the declarations, every recorded manifest, the generated
index) and `smoke`, which built the pinned harness the way the recorder does -- `tcbench` and
`lukbench` out of `tprims-rs` -- ten to sixteen minutes, twice per push of a recording branch because
the workflow fires on `push` as well as `pull_request`. It duplicated work that has already happened
by the time a PR exists: `scripts/record_run.py` builds, verifies and times that same revision on the
host that owns the numbers, and publishes nothing unless all three succeed. The harness is also a
workspace member of `tprims-rs`, whose own CI builds it for every PR there.

**What replaces it.** One job, `index`, on `ubuntu-slim`: the suites and profiles against their
schemas, every `data/results/*/*/*/run.yaml` against `validate_run.py`, and `gen_index.py --check`.
It is the only required status check on `main`, and auto-merge is enabled, so a recording or
documentation PR merges by itself once the content is consistent. Superseded runs on the same branch
are cancelled instead of queued.

**What this repository no longer checks.** That the pin builds -- see the argument above: a recording
cannot exist without that build, and a pin moved by hand still shows up as a stale or missing cell in
the index, which is the check that stays.

## Why the campaign is a separate repository

`tprims-rs` had one tracked report per `(profile, suite)` under a results
directory. Each file was self-describing, but the set of them was not: a cell
that had not been re-measured kept its old file, and a reader saw a commit hash
and a table without being able to tell whether it reflected the current library.
Staleness was carried in prose in the README, which no check can fail.

That is the same class of mistake that produced a retracted performance claim
during this work: two sides of a comparison measured at effectively different
revisions, and no way to see it from the numbers.

## Decisions

**The harness is not moved.** `tprims-benchmark` builds `tcbench` out of a
pinned checkout of `tprims-rs` with `--manifest-path`, rather than owning a
crate. Two reasons, in order of weight:

1. A result's recorded commit has to describe *both* the library and the
   harness. Building the harness from the measured checkout makes that true by
   construction; a harness living here could be built against a different
   revision of the library than the one it was written for.
2. A path dependency on a package that belongs to another workspace does not
   resolve: Cargo applies `workspace = true` inheritance against the *consuming*
   workspace root, so `extern/tprims-rs/benchmarks` failed to load with
   `stub: dependency.strided-basic was not found in workspace.dependencies`.
   This was verified, not assumed.

**Revision pinning without published crates.** `extern/tprims-rs` is a symlink
produced by `setup_extern_deps.sh`; `build_for_tprims_rev.sh` re-points it and
builds into `target/tprims-rev/<rev12>[-dirty]` with `RUSTC_WRAPPER=` cleared.
Baseline and candidate can never share compiled library artifacts. This came
from a concrete failure: a measurement was once taken from a binary that did not
contain the change under test, because two source trees shared a target
directory.

**Pages are keyed by revision, not by cell.** `result/<profile>/<suite>/<rev>.md`.
Measuring a new commit adds a page; the previous one is not overwritten, so the
tree keeps the history the index links to. A dirty checkout gets its own page.

**`behind` counts invalidating commits.** Each suite declares `invalidated_by`
source paths and a `stale_after` threshold. A documentation change does not make
a kernel result stale, and a counting rule that could not tell the difference
would be ignored in practice.

**Coverage is a column, not an apology.** The campaign is not run in full on
every profile for every commit. A partial run is recorded, marked `partial`, and
never displaces a full-coverage page.

## Failures found and fixed while building this

**The index was not deterministic.** It stamped the wall clock, so a freshly
generated file never matched the committed one and `--check` could not be exact;
CI failed on it. It now records the newest *recorded run* timestamp.

**Manifests recorded the measuring host's path.** `tprims.path` was
`/home/shinaoka/...`, so a committed manifest could not be verified anywhere
else and CI rightly rejected it. A manifest that only validates on the machine
that produced it is not evidence. `tprims` now requires `url` and `commit`, and
treats the local path as informational `measured_path`; validation resolves the
commit in a checkout that exists *here*, with a negative control that an
unresolvable commit fails.

**A partial run could look as good as a full one.** The first version of the
index showed commit/date/status but not what the run had covered. Found by
recording a smoke run and noticing it was indistinguishable from the full one.

## Open, not done

- **A corpus derived from application shape logs.** `tenferro-benchmark` already
  produces one (`TPRIMS_SHAPE_LOG` plus its `scripts/tprims_shape_corpus.py`,
  keeping shape groups up to a 95% time share plus the most frequent others).
  Re-implementing that consumer here would duplicate a tool owned by the
  repository that produces the logs; the right move is to consume its output as
  another declared suite. Until then, the TCCG corpus is the only workload, and
  it has a known blind spot: all 49 cases have unit batch extent, so
  per-batch-element cost is invisible in it.
- **The campaign is one host again, deliberately.** `epyc-cpu` was declared from the
  first commit as the second profile, an old shared 64-core workstation used for spot
  checks, and it was never measured: the cell would cost a full run on a machine whose
  load the campaign does not control. It is retired (2026-10-09) rather than left as a
  permanent `missing` row. A future machine is a new profile with its own name and its
  own L3 description, not a revival of this one.
- **`tprims.version` is recorded as null.** `tprims-rs` is unpublished; the field
  exists so a versioned project's pages are keyed by version as well as commit.
- **TBLIS is retired from the declaration.** It was the third-party reference arm,
  but it needs an external install (`TBLIS_ROOT`) and an unpublished local
  revision to say what it measured, which tied every cell to one host's
  installation. The `zen5-cpu` cell records `plan`, `packed` and `upstream`; the
  page that did measure TBLIS keeps its column, because evidence is immutable.
  The harness keeps the feature, so a cell can declare it again. tenferro-rs
  retired its own TBLIS extension in the same week (tenferro-rs#2004).
- **ZQCBench now uses the standard run/verify and recorder path.** The 70 rows of the
  ZQCBench seed manifest are the only active corpus (`benchmarks/suites-v2/zqcbench.yaml`:
  63 tier 1, 7 tier 2 not run). The gate's conditional verdict stands at the binary and
  commit it named (`d3a102b5…`, `6dc9a12f`), not at later builds; the 51 tier-1 rows that
  are not anchor rows are not timing-gated; away-from-reference L2 timing is unverified;
  tier 2 has no host; the corpus repository states no license; and an HPC2 node's boost is
  root-owned and on (so `epyc-7763-hpc2` is `development` until a fixed-frequency method
  is agreed).

## A run discarded, and one rule tightened

A measurement was taken while `extern/tprims-rs` sat on the merged-PR head
`1e0bf3c`, not on `main` (the merge was a squash, so the head is not an ancestor
of `main`). Its page would have been `diverged` against the reference and failed
the index check for a required cell. The run and its page were discarded rather
than published, and the pin now points at `main`; the discarded revision is
recorded here because the fact that it happened is worth more than the file.

`invalidated_by` listed `benchmarks/**`, which made a README edit mark every
measurement stale. It now lists only paths whose change can alter a measured
result: the three library crates, the harness directory, the shared harness
library, and the two manifests that decide features and dependencies. A rule
that cannot tell a documentation change from a kernel change is a rule nobody
follows.

## Evidence is immutable, declarations are not

Adding the `tblis` arm to the declaration broke a manifest that had been correct
when it was written: `validate_run.py` recomputed `covers_declared_suite`
against the *current* declaration and disagreed with the recorded value. CI
caught it, and the fix is not to relax the check but to record what the manifest
was measured under.

`run.yaml` now carries `suite_sha256`, the declaration's hash at measurement
time. A manifest whose hash differs from today's declaration is checked for what
can be checked (schema, profile, suite, CPU sets, resolvable commit) and noted as
drifted; its declaration-derived claims are not re-judged, because the
declaration it was written against cannot be reconstructed. Manifests recorded
before the field existed carry the same notice.

`coverage` in the index now relates a page to the *current* declaration:
`full`, `partial`, or `declaration-changed` when the declaration moved after the
measurement. The older page for `0aeb77dd6728` shows the last of these, which is
the truth: it was measured against a three-arm declaration, and today's has four.
The newest page was re-measured after the declaration settled so that it is
`full`, not because the earlier number was wrong. Retiring the TBLIS arm moves
that newest page back to `declaration-changed` again, which is the same
statement about a different pair of declarations: four arms then, three now.

The same change fixed a smaller semantic bug: `harness.commit` had been
recording the *measured* checkout's commit, which merely duplicated
`tprims.commit`. It now records this repository's commit, which is what
distinguishes one reporting pipeline from another.

## The manifest stopped stating what the harness did not do

Two claims in every `run.yaml` were the recorder's own defaults rather than the
run's report: `minimum_untimed_priming_ms` and the guard's window, threshold and
attempt budget. They happened to be right, which is the worst kind of wrong — a
reader had no way to tell a stale record from a live one, and a `--prime-ms` or
`PINNED_*` override during a run would have made the manifest describe a policy
nobody applied. tprims-rs had the other half of the same gap: the campaign
recorded 500 ms of time-based priming while the harness did exactly one warm-up
call (tprims-rs#78), and the guard checked the declared CPUs without their SMT
siblings, so a busy sibling could share the measured physical core invisibly
(tprims-rs#79).

Both sides now meet in the middle:

- the measured checkout's harness prints what it applies (`N ms priming` is on
  `run`'s banner) and its guard echoes the policy it used (`pinned.sh: cpus=...
  idle_window=3s max_busy=0.05 retries=3`) together with the per-CPU report that
  names each SMT sibling it checked;
- the recorder passes `--prime-ms`, keeps each run's stdout as
  `run<N>-<size>m-<T>t.out`, reads the priming and the guard policy out of those
  two lines, requires every run in a cell to agree, and **refuses a measured
  checkout that reports neither** — that is the check that keeps the pin honest,
  because a checkout predating those banners cannot produce a trustworthy
  manifest;
- `guards` gained `outputs` (the retained stdout) and `notes` (the sibling
  coverage), both optional, so every previously recorded manifest still
  validates.

The pin moved to `e42f6af` and the `zen5-cpu`/`tcbench` cell was re-measured
under the three-arm declaration, so the cell is `full` and `current` again and
the first cell in this repository whose manifest's priming and guard are read
back from the run. What that cell does *not* establish: it is a single complete
set (`aa: 1`), so it carries no A/A, and the retired TBLIS column in the older
page stays as measured.

## 2026-10-09 the campaign loses its third arm, its third width and its second size

Four retirements, all of them about paying twice for the same answer.

- **TBLIS is retired** (`tcbench`'s fourth arm; the declaration change is the
  `2026-10-09` commit "declaration: retire the TBLIS arm", and the harness followed).
  It was the third-party reference, but it needed an external install and an
  unpublished local revision to say what it measured. It comes back pinned by release
  tag for the per-shape suite, where an independent reference earns its place, and not
  for `tcbench`.
- **The `upstream` arm (tensorprimitives-rs) is retired everywhere**, code and Cargo
  feature with it. It is the project this library was extracted from, so it is a
  lineage baseline rather than an independent one, and the measured cells say it
  nearly always loses: on the per-shape corpus `tprims [plan]` is ahead in 42 of 42
  rows, and on the TCCG corpus in 283 of 294. The exceptions are small and are recorded
  rather than hidden: `ij-ik-kj` at 1T, where the planner takes 1.26x the upstream time,
  and twelve more rows within 1.15x. Losing the arm loses the only external comparison
  `tcbench` had; the per-shape suite keeps TBLIS for that.
- **`tcbench` is measured at one size, two widths and two arms** (`tprims [plan]`,
  `tprims [packed]`). Its 49 rank-3-to-6 contractions are the only irregular-stride
  work in the campaign, so the corpus stays; the 8-thread width, the 1 MiB size and the
  third arm each cost about a third of a run to answer a question another row already
  answers. The first cell under the old declaration took 30 minutes
  (`20261009T080245Z`: 08:02:45 to 08:32:16), of which 7.4 minutes was priming and
  42 seconds one `verify` at 16 MiB; the reduced cell is a few minutes.
- **`lukas` is renamed `per-shape`.** The suite was named after the person whose figure
  it reconstructs, which is not what an identifier is for: the corpus's own property is
  that its cases *are* the shapes, one size each. The attribution stays where provenance
  belongs, in the suite's `corpus.source` field, `experiments/three-engine-contract/`
  and the harness's own documentation.

Engine columns are now labelled for a reader (`tprims [plan]`, `tprims [packed]`,
`tblis`) while the CSVs keep the machine-readable ids (`plan`, `packed`, `tblis`): a
suite declares the label, `report_run.py` prints it, and nothing about the data
changes. The old `lukas` page and its raw run are removed rather than orphaned — the
suite id no longer exists, so no index would reference them, and the commit that
created them keeps their history.

## 2026-10-09 the arm measured first was the slow one, and it was always `plan`

Every cell here compares engines measured in one process, per case, in the fixed
`ENGINE_ORDER` that puts `plan` first. The priming was 500 ms per arm, which the
timing policy allowed ("at least 0.5 s") and which is not enough for a short call.

Measured on `ij-ik-kj` (f64, 1 MiB, 1T, about 2 ms per call), through the measured
checkout's own guard:

| priming | pair in one process | `plan` alone | `packed` alone |
|---|---|---|---|
| 500 ms | plan 2.885, packed 2.210 | 2.893 | 3.084 |
| 1500 ms | plan 2.060, packed 2.202 | 2.061 | 2.206 |
| 3000 ms | plan 2.058, packed 2.199 | 2.060 | 2.210 |

The first arm measured for a case read 40% low; the arm after it looked 29% faster
than the same work measured on its own. At 1.5 s the position dependence is gone.
The self-check is a pair that resolves to the same driver and grid, which must
agree: with 500 ms such a pair differed by 27% (`abcijk-ijma-mkbc`, c64, 1 MiB, 4T),
with 1.5 s it agrees (2.722 against 2.830 ms).

What this changes about what is already published:

- **The cells recorded before this fix are not comparable across arms.** Their
  absolute times for the first arm are inflated, and the later arms' are not. Both
  suites are re-measured at the new pin and priming; the older pages stay as
  history, marked `declaration-changed`.
- **The claim that `tprims [plan]` wins 283 of 294 rows against the retired
  `upstream` arm was measured with `upstream` last, i.e. advantaged.** That is an
  upper bound on tprims' wins, not a measurement; the arm has since been deleted, so
  it cannot be re-measured. The decision to retire it stands on its nature — the
  project this library was extracted from — rather than on that count.
- **The faer/packed sweep of `tprims-rs#69` has the same shape**: its arms run in a
  fixed order per case with 500 ms of priming, so its later arms were advantaged.
  Its conclusion is conservative in the safe direction (faer's measured advantage is
  a lower bound, and "no packed win at 1T" is robust), but its margins are not the
  margins of a fair comparison and are marked so in the decision log.

## 2026-10-10 TBLIS comes back to the tcbench cell, and the pages show the ratio

The `tcbench` suite had no independent reference: its arms were this library's
planner and this library's packed driver, so a reader could tell that one internal
route beat another and nothing about whether either is competitive. TBLIS is back
as the third arm, and both suites now publish `tprims [plan] / tblis` per case.

Why the retirement was reversed. The arm was retired when the record could not name
which TBLIS it had measured (`docs/worklog.md`, 2026-10-09). That is no longer true
of the *other* suite: `per-shape` builds TBLIS from a release tag with
`benchmarks/scripts/build_tblis.sh` and records the tag, the TBLIS commit, the
bundled BLIS revision and the artifact's sha256 in every run and page. The same
provenance now covers the tcbench cell, so the objection that retired the arm has
no object left.

What it costs: the tcbench cell grew from two arms to three (the third is TBLIS's
own verify pass plus 49 cases x 1.5 s of priming per thread count), so a re-record is
about 50% longer. That is the price of a comparison this project's claim rests on:
without it, "tprims is fast" has no outside referent.

What the pages gained. `report_run.py` adds one column, `tprims [plan] / tblis`, and
appends the largest `spread` among the rows behind it as `±x%`. The scatter is now
recorded per row in the CSV (`spread`, from tprims-rs#92) and shown beside the ratio,
because a ratio of 1.03 means nothing on a host whose own repetitions scatter by
tens of percent: on `ij-ik-kj` 1 MiB 1T the ratio is 0.80 in f64 and 0.92 in c64 with
a scatter of 0.1%, and a row whose ratio is inside its own `±` is not a result.

What the new cell says (zen5-cpu, `0ec98136c4c8`, 16 MiB, 1T and 4T, 49 cases x 2
dtypes = 196 rows). `tprims [plan] / tblis` has a median of 0.833 and a minimum of
0.401, so the planner's choice is ahead of TBLIS on 180 of 196 rows. **On 16 rows it
is behind**, and on 14 of those the margin exceeds the row's own scatter, i.e. they
are not noise:

| case | dtype | T | plan/tblis | plan spread | tblis spread |
|---|---|---|---|---|---|
| `abjc-cbka-kj` | f64 | 4T | 1.524 | 3.8% | 14.3% |
| `adbjc-cbdka-kj` | f64 | 1T | 1.467 | 0.8% | 5.2% |
| `ajbc-ckba-jk` | f64 | 4T | 1.442 | 8.5% | 2.6% |
| `adbjc-cbdka-kj` | c64 | 1T | 1.416 | 1.3% | 1.2% |
| `abjc-cbka-kj` | f64 | 1T | 1.388 | 1.2% | 0.6% |

They are the cases whose output is transposed (`abjc-cbka-kj`, `ajbc-ckba-jk`,
`adbjc-cbdka-kj`, `ajbdc-ckbad-jk` — the rank-5 and rank-6 ones from CCSD(T) and
AO2MO), plus `ijk-il-jlk` in both dtypes at 4T. That is a concrete, reproducible
target for the next optimisation pass, and it was invisible while the suite had no
outside reference: the same rows show `packed` and `plan` within a few percent of
each other, so an internal comparison could only say that two tprims routes agree.
The two rows whose margin is smaller than their scatter, and the 109% scatter seen
on one row elsewhere in the cell, are recorded as such rather than dropped.

On the per-shape corpus the same ratio is 42/42 in tprims's favour, with a median of
0.042 and a minimum of 0.006 - tiny batched GEMMs and MPS chains, where TBLIS's
per-call setup dominates. The two corpora disagree because they ask different
questions, which is why both are published.

Where the 16 losing rows come from (measured after the cell, on the same binary and
the same host, each probe putting tprims and TBLIS in one process so the ratio is
free of session drift):

- **Not the planner's choice.** On every one of the 16, `plan` and `packed` agree to
  1.00 and the route is the packed driver. It has no alternative: the copy-free faer
  route requires each GEMM axis to be a contiguous group of its operands
  (`crates/tprims-contract/src/strategy/faer.rs`, `plan()` returning `None`), and
  these cases interleave contracted axes with output axes inside `A` - in
  `abjc-cbka-kj` the contracted `(a,b,c)` sits at axes 0, 1 and 3 - so the fusion
  fails and the planner records `Reason::NotFusable`. Raising or lowering
  `FaerLimit` cannot change that: faer is not disfavoured here, it is unavailable.
- **Not the gather/scatter path.** The rows report `regular_a`/`regular_b` of 1.00
  (0.67/1.00 for two of the c64 ones), i.e. the packing is regular panels, and the
  measured rows already ran the non-gathering writeback - `TCBENCH_WRITEBACK=fast` is
  the default and `gather` is what has to be asked for.
- **Not the blocking model.** `TCBENCH_BLOCKMODEL=analytical` against the shipping
  `legacy` constants: packed/tblis 1.554 against 1.541 (`abjc-cbka-kj` f64 1T),
  1.612 against 1.611 (`adbjc-cbdka-kj` f64 1T), 1.519 against 1.494, 1.684 against
  1.675 - no effect on any of the four probed.
- **Not the blocking values.** `TCBENCH_{MC,NC,KC}` at half and one and a half times
  the derived values move `packed` by at most 2.5% and leave the ratio between 1.51
  and 1.64.

What is left is the inner loop: tprims's `avx512.f64.real.24x8` and
`avx512.c64.planar.16x6` packed kernels against whatever BLIS drives through TBLIS's
TTGT formulation on exactly the shapes that cannot be fused. Closing that is
micro-kernel work, not a configuration change, and it is not attempted here; what
this record fixes is where the gap is and where it is not. On the per-shape corpus -
fusable, contiguous - the same comparison is 42/42 in tprims's favour with a median
of 0.042, which is why the two corpora are both published.

The per-shape cell is recorded twice end to end (A/A, `aa: 2`), because a ratio
needs a noise floor before it can be read. Same condition measured twice, 126 rows:

| statistic | value |
|---|---|
| time ratio A2/A, median | 0.9987 |
| time ratio A2/A, p90 | 1.0160 |
| rows off by more than 3% | 22 of 126 |
| rows off by more than 10% | 2 of 126 |
| per engine, median \|ratio - 1\| | plan 0.6%, packed 1.0%, tblis 0.7% |
| per engine, worst \|ratio - 1\| | plan 4.9%, packed 8.2%, tblis 25.0% |

So a cell of this shape reproduces to about 1% in the middle with a tail to tens of
percent, which is the number that decides whether a row may be quoted: the two rows
of the tcbench cell whose margin is smaller than their own scatter are exactly the
kind this cannot separate. The tcbench cell is not repeated: it is now a three-arm,
20-minute cell and an A/A would be 40 minutes, so its rows carry the per-repetition
`spread` instead and the per-shape A/A stands as this host's measured noise floor.

The 2026-10-09 cells stay as history. They were recorded without the third arm and
without a per-row scatter, so their rows cannot be quoted against an outside
implementation and their cross-arm margins cannot be separated from noise; the two
cells in this change are the ones to read.

## 2026-10-10 why the reference looks slow in the per-shape cell: setup, not kernels

The per-shape cell reports `tprims [plan] / tblis` down to 0.006, i.e. "tprims is 170
times faster". That is true and it is not a statement about kernels: the reference
pays a fixed cost per contraction that the prepared path does not pay at all.

Measured from the cell's own rows, per contraction:

| corpus family | tprims [plan] | tblis | note |
|---|---|---|---|
| batched `ikb_knb_inb`, 1T | 0.019-0.23 us | **3.2-4.5 us** | the same for n=2 and n=16, and for batch 16 and 256 |
| MPS chain, 64 steps per call, 1T | 0.34-1.6 us | **4.5-6.7 us** | chi 4, 8, 16; at chi=64 the reference is 133 us/step, i.e. compute-bound |

A cost that does not move with the problem size is setup, and the ratio's median by
case size says the same thing: **0.016** below 1 us, 0.021 in 1-10 us, 0.054 in
10-100 us, 0.329 in 100 us-1 ms, **0.747** above 1 ms. Where the contraction is big
enough to be compute-bound the two libraries are close; where it is not, the column
measures how much cheaper it is to keep a plan than to call a library.

Why the boundary is asymmetric, and it is structural rather than a harness bug:
the timing policy excludes plan and descriptor construction, which is exactly what
`Plan` is for and why the harness can hoist it; TBLIS 2.0 exposes no prepared
contraction at all - `tblis.h` has `tblis_tensor_mult` plus C++ view wrappers, nothing
to hoist - so its analysis is necessarily inside the timed call. Both arms build only
descriptors inside the region (tprims a `StridedView` per step, the reference three
`tblis_tensor` headers per call).

The suite now carries this as a `known_blind_spot`, so the page says it beside the
column, and the cell is re-recorded for that declaration alone. The practical reading:
**use the per-shape column for small-contraction setup behaviour, and the tcbench
column - 16 MiB, 5-250 ms calls, where the same reference is at parity or up to 1.5x
ahead - for kernel efficiency.** That is also where the work to match the reference
belongs, and it is not a small-size effect.

## 2026-10-10 the preparation the timing policy excludes is now a recorded column

The policy excludes plan and descriptor construction, which is what lets the harness
build a `Plan` once and time only `execute`. That exclusion is the whole reason this
library looks fast on microsecond cases, and until now the record said nothing about
its size. The harness now times it and writes `prepare_s` per row (tprims-rs #96): the
plan for tprims's arms, the operand descriptors for the reference. Everything below is
measured at the pin of the cells that follow.

| case | arm | timed call | preparation |
|---|---|---|---|
| `abjc-cbka-kj` f64 1T, 1 MiB | plan | 0.57 ms | 137 us |
| `abjc-cbka-kj` f64 1T, 4 MiB | plan | 17.9 ms | 989 us |
| `abjc-cbka-kj` f64 1T, 16 MiB | plan | 38.3 ms | **1431 us** |
| `abjc-cbka-kj` f64 1T, 16 MiB | packed | 38.2 ms | 993 us |
| `mps_chain_L32_chi4` | plan | 0.023 ms | 59 us |
| `mps_chain_L32_chi4` | packed | 0.050 ms | **355 us** |
| `mps_chain_L32_chi4` | tblis | 0.308 ms | 23 us |
| `ikb_knb_inb_n16_b16` | plan | 0.0037 ms | 1.3 us |
| `ikb_knb_inb_n16_b16` | tblis | 0.071 ms | 0.6 us |

Three things follow, and the first two are new.

- **Preparation is microseconds per plan on the fixed-shape corpus**, about 1 us per
  step: 59-62 us for a 64-step MPS chain. That is the order the harness was designed
  around, and it is now visible per case.
- **On the smallest cases the preparation is larger than the whole timed call.** At
  `mps_chain_L32_chi4` the `packed` arm prepares for 355 us and then executes in 50 us,
  while the reference's entire one-shot call is 308 us. So the per-shape ratio on
  microsecond cases compares a prepared path with a one-shot call, and the blind-spot
  note the suite gained says exactly that with this number behind it.
- **On the TCCG corpus preparation scales with the problem** - 137 us at 1 MiB to
  1.43 ms at 16 MiB - so it is allocation or analysis proportional to the extents. It
  is 2.6-3.7% of that case's call, which is why the cells may exclude it, but a reader
  is entitled to the number rather than to the assumption that it is negligible.

What has not changed: what is timed. The exclusion stands; the record stops hiding
its size. The reference still cannot be helped here - TBLIS 2.0 exposes no prepared
contraction, so its analysis is inside the call and `prepare_s` for its rows is only
the descriptors it builds outside, 0.4-0.5 us per step.

## 2026-10-10 where the 1.5x against the reference lives: the packing, not the kernel

Sixteen TCCG rows lose to the reference by more than their own scatter. This is the
investigation that located them, run against the pinned sources and the pinned binary.

What the reference does, read from `/tmp/tblis-build-v2.0-beta2/tblis` (tag v2.0-beta2):
it classifies the labels into batch (A and B and C), contracted (A and B), m (A and C)
and n (B and C), folds each group into one strided multi-index
(`frame/3t/mult.cxx:79-125`), and then runs its own blocked loop with **BLIS's context** -
kernel set and blocking parameters - rather than calling BLIS's gemm: it registers its own
packing and gemm kernels into BLIS (`frame/1m/packm/packm_blk_bsmtc.cxx`,
`frame/3m/gemm/gemm_ker_bsmtc.cxx` carry `PACKM_BSMTC_UKR`, `GEMM_BSMTC_UKR`, plus a `dpd`
family) and calls BLIS's micro-kernel `gemm_ukr` from inside them. It has no superscalar
path: it always packs. BLIS's zen3 configuration selects `bli_dgemm_haswell_asm_6x8`
(6x8) and `bli_zgemm_haswell_asm_3x4` (3x4), far smaller register tiles than this
library's 24x8 and 16x6.

Three measurements, in the order in which they rule things out. All on this host, one
core of one L3 domain, best of 5, 1500 ms of priming per arm.

**1. Not the kernel.** `experiments/openblas-kernel` runs a production kernel inside this
library's driver, packers, blocking and write-back, so the only difference is the kernel.
With its priming fixed (it used one warm-up call per arm, which understated the arm
measured first - ours, because the default family is always first), the default kernel
wins on every shape:

| case | ours (`avx512.f64.real.24x8`) | OpenBLAS (`dgemm_kernel_16x2_skylakex`) | ratio |
|---|---|---|---|
| `gemm-1024-col` | 47.6 GFLOP/s | 29.1 | 1.64x |
| `gemm-92160x40x48-col` | 29.4 | 21.1 | 1.39x |
| `gemm-3456x3456x24-col` | 39.0 | 19.9 | 1.96x |

`gemm-92160x40x48-col` is the effective GEMM of the worst losing tensor case, and the
default kernel is 1.39x *ahead* there: swapping kernels would make that row worse.

**2. Not the configuration.** On `abjc-cbka-kj` f64 16 MiB at 1T:
`TCBENCH_BLOCKMODEL=analytical` gives 1.554 against 1.541 for the shipping constants;
`TCBENCH_{MC,NC,KC}` at half and at one and a half times the derived values move the
packed arm by at most 2.5%; `TCBENCH_ORIENT=ba` 1.653; `TCBENCH_WRITEBACK=gather` 1.581.
At 4T, `TCBENCH_PARTITION=4x1` gives 1.495 against the default's 1.522. Nothing here is
the lever.

**3. The layout is what costs, not the dimensions.** Same dimensions (m=92160, n=40,
k=48), same family, blocking and partition, best of 5:

| how the case was requested | packed | reference | ratio | packed GFLOP/s |
|---|---|---|---|---|
| `--stress none` (TCCG sizing) | 37.95 ms | 24.81 ms | 1.541 | 9.3 |
| `--stress ragged` (m=86151, n=39, k=47) | 21.23 | 31.11 | 0.675 | 14.9 |
| `--stress padded` (m=92160, n=40, k=48) | 20.09 | 20.04 | 1.014 | 17.6 |
| contiguous column-major GEMM of the same dims (`experiments/openblas-kernel`) | 12.02 | - | - | 29.4 |

The corpus's strides are the explanation. In `abjc-cbka-kj` the folded `m` axis is the
label `j`, whose stride in `A = abjc` is `a*b` - not 1 - and the contracted group `(a,b,c)`
has strides `(1, a, a*b*j)`: a strided, interleaved panel, where the experiment's case is
a contiguous matrix. Same dimensions, same kernel, 3.2x apart.

So the 1.5x is the **packing of strided folded axes** - what the reference implements as
its BLIS-registered block-scatter packing - and it is not a micro-kernel project. The
next measurement is to give the kernel A/B experiment the corpus's label sets (a tensor
`Problem` rather than a matrix), so the packing cost is isolated the same way the kernel
just was. Neither the `prepare (us)` column nor the suite's blind-spot note covers this:
it is a packing cost, not a setup cost.

### What the packing reads, axis by axis

The plan for `abjc-cbka-kj` f64 16 MiB 1T records its own axes, and they say why a
contiguous matrix of the same dimensions is not the same problem. The m group is **three
axes** - extents 48 x 40 x 48 - with `A`-strides (92160, 48, 1) and output strides
(1, 48, 76800); the contracted axis is a single 48 at `A`-stride 1920 and `B`-stride 1, so
`B` is a plain contiguous panel and the output is contiguous within 1920-element runs.
Only `A` is interleaved, and the packing has to read it as a blocked, strided pattern
(a is stride-1 in 48-runs, b steps by 48, c jumps by 92160) rather than as a matrix. That
is exactly the shape of read that the reference implements as a BLIS-registered
block-scatter packm kernel (`PACKM_BSMTC_UKR`).

Two more things are ruled out, in addition to the three above:

- **The output's write-back alignment is not it.** Forcing `align_c_lines: true` in the
  packed arm's configuration (a temporary patch, reverted; the rows confirm
  `policy=auto align=true`) leaves the case at 38.17 ms against 38.24 ms with the shipping
  `false` at 1T, and 13.43 against 13.58 at 4T. Rounding strip boundaries to C's 64-byte
  lines buys nothing here.
- **Nor is it the second operand.** `B` is contiguous for this case (`k` at stride 1,
  `n` at stride 48), and the output is contiguous in its runs; the interleaving is in `A`
  only.

### How the instrument itself was caught being wrong

The lead this record ends on - "the packing of strided folded axes" - is still a lead, and
the attempt to confirm it produced two corrections worth keeping, because the same mistake
is easy to repeat.

An isolated experiment (`experiments/openblas-kernel`, tprims-rs#98) rebuilt this case's
operand layouts from the plan's own axis record and measured four layout combinations. It
came out 3.3x faster than the cell (11.6 ms against 38.1 ms) with the *same* family and
blocking, which read as "a plan-level traversal decision is worth 3.3x" - and that is what
was reported. It was wrong: two of the `m` axes have equal extent (48 and 48), the
reconstruction swapped them, and the "corpus" variant was therefore *a different
contraction*. Its tell was a residual of 1.4 against its own compact pair, which the binary
had compared across differently permuted buffers and so could not see.

Built instead from the harness's own `la`/`lb`/`lc` - read from the sized case, not
reconstructed - the plan is **identical to the cell's** on every recorded field: family
`avx512.f64.real.24x8`, mr/nr 24/8, blocking 264/1536/256, `StaticGrid{pm:0,pn:0}`,
`align_c_lines: false`, and the same three `m` axes at `A`-strides (92160, 48, 1) with the
contracted axis at 1920. So there is no plan difference to exploit, the 3.3x is retracted
(tprims-rs#99), and the planner's axis ordering is **not** implicated.

Two things the corrected measurements do say:

- **The layout does not move this case.** With the true layouts, swapping `A` to a compact
  `[m, k]` matrix and the output to a compact `[m, n]` matrix changes the time by 4% at most
  (50.4-52.1 ms across four combinations). So the case is not simply "an interleaved panel
  is expensive"; `A`'s contracted axis sitting at stride 1920 inside the `b`/`c` plane
  (measured from the harness's `la`) is not, by itself, what the 1.5x is made of.
- **The isolated experiment is not yet a valid instrument for this case**: it is 1.37x
  slower than the cell (52 vs 38 ms) with the same plan, dimensions and layouts, because it
  calls `execute_slices` (view construction per call) where the harness calls `execute_raw`.
  Until that is closed, an experiment cannot attribute the cell's cost.

So the phase-share measurement the design review asked for - A pack, kernel, write-back,
setup, measured on the harness's own path - is still the next step, and no change to the
planner is justified by anything measured so far. The stride-alignment sensitivity stands on
its own: `--stress padded`, which only perturbs the leading dimension, is 1.9x faster
(20.1 ms) and `ragged` 1.6x (21.2 ms), against 38.0 ms at the TCCG sizing that rounds
stride-1 extents to multiples of 24.

## 2026-10-10 the packed driver gets a blocked outer traversal, and it pays exactly where the reference does

The lead the previous entry closed on - the packing of strided folded axes - is now a
change rather than a plan: tprims-rs#101 (merged `0df08df4`) gives the packed driver a
blocked outer traversal. A block spans the output's fastest axis whole times a line's
worth (8 elements of `f64`) along the operand's fastest axis, its tiles are permuted into
the output's order, and it is emitted once. When the packed operand and the output disagree
about which axis is fastest, today's slices hold the output's fast axis once per
`product_of_the_other_axes` rows, so no reordering can make the pack read a whole line; a
block that spans whole runs of both axes can.

**It is enabled by measurement, not by geometry.** Over the 98 tcbench rows at 1T, measured
with the path on and off in one session, the class that wins without ever losing is
`n <= 64 && k > n` - a thin output against a deeper contraction, `m*k` operand elements
against `m*n` output ones - on top of a single K slab, a single NC panel, `pm == 1 && pn ==
1` and a non-Direct family. Everything else keeps the old traversal, with `grid_elems`,
`block_rows` and `mc` taking their previous values.

**This cell confirms it independently.** Re-recording the cell at the new pin, `tprims
[packed]` against the previous revision:

| case | dtype | 1T | 4T |
| --- | --- | --- | --- |
| `abjc-cbka-kj` | f64 | 35.9 -> 26.1 ms (**x1.38**) | 12.80 -> 12.77 ms (x1.00) |
| `abjc-cbka-kj` | c64 | 66.4 -> 56.7 ms (**x1.17**) | 20.26 -> 20.12 ms (x1.01) |
| `adbjc-cbdka-kj` | f64 | 42.8 -> 29.6 ms (**x1.45**) | 16.25 -> 15.08 ms (x1.08) |
| `adbjc-cbdka-kj` | c64 | 70.0 -> 55.7 ms (**x1.26**) | 22.30 -> 20.89 ms (x1.07) |

The 4T rows are unchanged by construction: the path is serial. In the phase instrument the
mechanism is the pack: `pack_a` 28.8 -> 6.4 ms, against about 8.6 ms of added permutation and
per-block work. The class is also the one where the reference wins - over this cell's
earlier revision TBLIS wins 12 of its 24 `n <= 64 && k <= 48` rows and 4 of 168 elsewhere -
so this closes the gap where this library was furthest behind, and it does nothing on the
rows where it was already ahead.

An independent review of the finished diff (`gpt-6.1-sol`) found two memory-safety blockers
and both were real, which is why the eligibility is as narrow as it is: a Direct family
could compute into `D`, leave its grid slot unwritten and have the emitter read it (the
guard now tests `collect`, and Direct families are refused outright), and the grid
permutation walks every column of the grid while a column-group worker fills only its own
(hence `pn == 1`). It also caught an unenforced row budget - the panel and the grid are
sized from the block *rounded up to whole `MR` tiles* - and per-execute allocations in the
block enumeration, both now fixed, plus a phase account that was not a partition: those two
phases were removed again and the design document says what the `setup` remainder can and
cannot support.

What is not claimed: the 4T rows (serial only), the blocked path's zero-allocation claim
(resting on reading the code - `tests/packed_workspace_alloc` exercises a matrix multiply,
whose one folded row axis can never select this path), and any generalisation of the
eligibility beyond the class it was fitted to. The design record, including the corrections,
is `docs/design/blocked-outer-traversal.md` sections 9-14 in tprims-rs.
