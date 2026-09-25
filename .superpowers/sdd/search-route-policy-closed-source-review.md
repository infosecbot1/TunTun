# Route-policy closed-owner: independent source review

## Verdicts

**Spec: PASS for the pre-runtime source gate.**

**Quality: PASS.** No actionable source defect found in the frozen two-path delta. ROOT may proceed to the released strict single-case qualification; this review does not establish a post-change GREEN or authorize the four other policy migrations.

Read the released task brief, both source handoffs, the complete two-path patch, the new probe in full, the existing-file diff against the saved beforeimage, and the relevant unchanged lifecycle/source helpers. No runtime, imports, lint, formatting, Git operations or source edits were performed by this reviewer.

## Findings and verified contracts

1. **Original body preserved.** `test_search_status_route_policy.py:535–610` adds only the launcher parent, private-helper split, optional evidence and one launcher import. The exact P assertion, real callback/rollback, complete exit, acknowledgment, closed-owner rejection, no release, and final authenticated accounting read are retained. Evidence is passive, and `body_complete` is assigned after all original assertions. Every other existing function and parameterization is untouched in the complete diff; `_case` and its original finalization remain unchanged.

2. **No parent database or import-cycle activation.** Probe `:16–45` uses only standard-library dependencies and a single literal scenario. Native fixture/body imports occur inside `_probe:48–69`. The public target requires only `tmp_path`. The parent requires zero exit, exact PID/PGID/JSON, normal reaping and retained scratch database; timeout is a failed child, not an accepted native result.

3. **The pre-drain predictions are source-consistent.** Probe `:158` requires `DECIDING`. Native `_Record` starts in that phase (`operation_handoff.py:178–186`); `_request` sets closing but does not change phase. `_clean:778–807` waits for the real producer-quiescent signal before assigning `CLEANING`, while the unchanged drain sends that signal. Probe `:206–208` checks the corresponding still-pending signal/owner. Probe `:207` checks original terminal release before drain; the original body has already completed its real rolled-back route exit and final accounting read. Normal `AsyncUnitOfWork` release sets exit-complete and terminal-release-complete together (`async_unit_of_work.py:278–303`); no synthetic terminal marker is introduced. These remain strict runtime assertions, not reported measurements.

4. **Genuine inventories and exact roots.** Probe `:102–128` and `:167–214` correlate the existing capture, database/process roots, same admission and native graph. Three separate nonempty inventories are retained with their actual members/outcomes, checked for cross-list aliasing and duplicate membership, then checked again after drain, finish and database refusal. Neither shared original appender nor production factory is replaced. Existing lexical accounting transactions remain unchanged.

5. **Saved drain runs once in the real owner task.** Probe `:146–228` patches the policy module's live imported binding, matches all call arguments by identity, preserves the existing cleanup owner/settlement, and invokes the saved drain exactly once without an extra task or changed arguments. Native returned `_Result.error` C is checked before being retained. No acknowledgment, settlement, cleanup-success proof or error reset is added. The direct-owner drain does not call native `_wait`; therefore the explicit pending cleanup settlement at `:144` is correct.

6. **Task observation is compatible and narrow.** Probe `:55–61`, `:176`, and `:232–235` reuse only the four approved frozen utilities. The initially empty native-evidence dictionary excludes setup; its selected object is the actual `CapturedSearchSubject`. Utilities retain native manager/coordinator returns before completion, correlate exact task references at creation/retention, and require the ordinary task factory. Probe `:290–319` checks exact M identity/cause across outer finish, manager and barrier, all three native background results, no reconciliation, the retained binding/drain and sticky tracker fault. No task or result is synthesized.

7. **P/C/M remain distinct, with strict custody and refusal.** Probe `:130–144`, `:215–228`, and `:279–319` check returned C versus raised M, unchanged P notes, pending settlement, failed record state, no finish permit/retirement, and exact ordered DB errors `[C, M]`/tasks `[cleanup.owner, capture.finish_task]`. The broad catch at `:245` only captures evidence: missing body/drain completion immediately fails, and exact native identity is subsequently mandatory. It does not accept arbitrary assertions or alternate outcomes. Real DB `__aexit__` at `:326` is outside that handler and must raise the exact first C. The repeated retained-root check includes no shutdown task, unchanged engine pool, existing scratch path and still-held real process lease. No retry or second capture close follows.

## Qualification boundary

Baseline `8c51a2` was ROOT's genuine 1 FAIL + 1 teardown ERROR with baseline DB errors `[M]`. This implementation deliberately retains actual C before finish, producing the source-predicted `[C, M]`. ROOT reports Ruff `52915b` PASS for two files; this is not independent runtime evidence. No post-change runtime result existed at this source gate. Any mismatch in phase, terminal state, task shape, settlement, identities or error order must stop qualification without broadening the accepted contract.

The four distinct UNKNOWN/incomplete-original policy cases remain outside this slice. Nothing here claims whole-policy success, positive resource cleanup, terminal-source authority or Gate B/D acceptance.

## Frozen SHA-256

- Policy: `98caef299155edb12fd61bf95f9ed7b7ccf45ca2e6aef6d35bd0f8e2159d86a7`
- New probe: `be39849832e24ec3a043885091996460db2721867efb0d98fb47356d5434da93`
- Complete patch: `f6fa7ad6f2f549c44871a2cc1f6e71efd20f7aadd1ecbb11d7ca3a0ee63ea111`
- Released brief: `3204394413ce1b038a69db85909e0f98ffca7c1a08d43e2baef9a610bc225f87`
- Body handoff: `f103a54d9db47f8c34153faf7ccd3cc87bf51189878be23c09b2017d33ac620d`
- Probe handoff: `5f2c9e592dc38bad1fd17410ed08191b49ef06b54fd624a4225d4e44ad2497da`
- Unchanged utility dependency: `2aaa86d5e3a08863e4c74950093eab89c511d9708c4b94af6935186a01e65934`
- Unchanged shared owner: `74b69ddbc6b3b80ee4f47f31934aed37d1852e9ef56283c91d671eee640d17d0`
- Unchanged accepted capture: `ec8a488ebf0e058d3433c3bee4d7d2595cadd67b68063a42c203f3173fa33759`
