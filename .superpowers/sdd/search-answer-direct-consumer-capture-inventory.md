# Direct answer-fixture consumers: current-source inventory

Source-only inventory; no callers activated, sources changed, imports/runtime executed, or passing outcome predicted. Existing source freezes remain unchanged.

## Reviewed snapshot

Both target modules were read completely, together with the accepted fixture's admission/release branches, the current answer-shell observer, and native workflow/start/cleanup paths.

| Path | SHA-256 |
| --- | --- |
| `tests/integration/search/test_search_status_answer_path.py` | `88f6f089faaf922d44730a71a291782e5229b9702d2bf389e8b0fd57433d93ab` |
| `tests/integration/search/test_search_status_answer_components.py` | `50acf7e950059475ecb3932feedcd95c836baab118614ca9fc92494b59965e07` |
| `tests/fixtures/search_answer_path.py` | `28668eec4c7585288097fa3fdb8a1a90edc0f868bac956f04d9848c715b6b754` |
| `tests/integration/search/test_search_status_answer_shells.py` | `79164d73008a9effb946caa39e60608e6bbc9e6eac2f6f78dd5452cbfc8e94b2` |

## Start-reaching consumers: seven functions, nine cases

Every fixture call below omits `subject_mode`, therefore selects `"unprepared"`. Common pytest arguments are `database, route_clock, catalog, budget_evidence`; additional arguments are shown below. Exact selectors are `<module>::<function>[parameter]` using the module headings.

### `tests/integration/search/test_search_status_answer_path.py`

| Function / additional pytest arguments | Fixture and actual call chain | Original contract to preserve |
| --- | --- | --- |
| `test_actual_dispatch_requires_acknowledged_first_pass` (line 191); none | `answer_fixture` line 209, `invoke=invoke`, `orchestrators=_Dispatch`; `decide(..., _provider_context())` line 212 → `answer` line 215 → first-pass write → real adapter → bounded transport exception | Exact first-pass committed acknowledgment before dispatch, `_ObservedDispatch`, actual `CLEANUP_FAILED`, no lease, original cleanup note. |
| `test_all_actual_two_pass_branches_forward_owned_receipt` (224); `monkeypatch, branch`; IDs `answer`, `no_sources`, `bad_citation` | Fixture 253, `invoke=invoke`, `orchestrators=lambda f: _ReceiptFactory(f, branch)`; `decide` 261 → `answer` 263 → actual two-pass branch/receipt writer | Exact receipt handoff/record/permit/sources/revision, one real receipt and reload, returned outcome, answered/rejected cursor, validation entered, cleanup incomplete, actual pending finish permit. Three positive body scenarios, not three cleanup-success claims. |
| `test_actual_source_validation_requires_settled_committed_ack` (277); `monkeypatch` | Fixture 287, `invoke=invoke`, `orchestrators=_ValidationFactory`; `decide` 295 → `answer` 338 → patched actual `SourceGate.validate` after native validation/accounting reads | Settled/finished/succeeded signed accounting and IDs; committed validation acknowledgment before gate; exact bounded validation exception, cleanup-failed phase/note. |
| `test_close_after_validation_commit_prevents_first_resolution` (343); `monkeypatch` | Fixture 394, `invoke=invoke`, `orchestrators=ObservedFactory`; `decide` 402 → `answer` 405 → real `_enter_validation` → exact-original committed/full exit → actual `_request("stop")` | Fence/cursor equality, full accounting snapshot unchanged, zero resolutions, original closed error and cleanup-failed note. Keep its local `originals` counter distinct from capture custody. |
| `test_close_during_rejected_source_prevents_next_resolution` (419); none | Fixture 459, `invoke=invoke`, `orchestrators=ClosingFactory`; `decide` 462 → `answer` 465 → actual first resolver → `_request("stop")` | Exactly `public.example.test` resolved; closed-owner denial before second resolver; real `CLEANUP_FAILED`. |

### `tests/integration/search/test_search_status_answer_components.py`

Both use `invoke=_forbidden_provider`, `orchestrators=_components`, no additional pytest arguments or parametrization.

| Function | Hidden start chain | Original contract to preserve |
| --- | --- | --- |
| `test_actual_factory_preserves_shared_status_receipt_and_attempt_graph` (213; fixture 219) | `_planned_and_citations(f)` line 227 → helper line 185 → **`workflow.decide(..., _provider_context())` line 186**, then registry lookup and `factory.build_for` | Exact shared adapter/factory/status/evidence/receipt/runner/coordinator/gateway/redaction-repository identities; no redaction rows. Although named a factory test, it is not constructor-only. |
| `test_unregistered_real_registry_stops_actual_factory_before_reasoning` (251; fixture 257) | Same helper at line 265 starts the workflow before replacing only the component factory's registry and calling `build_for` | Exact real `SearchRegistrationDenied("search_adapter_not_registered")`, no reasoning/provider I/O, no redaction rows. It is not a start-denial test. |

## Leave six non-start functions unchanged

| Module / function | Actual boundary; why no capture opt-in |
| --- | --- |
| answer_path: `test_genuine_policy_review_crosses_native_read_boundary` (126) | Direct policy-review repository read only; provider forbidden. |
| answer_path: `test_genuine_subject_projection_crosses_native_read_boundary` (144) | Direct private `_subject_authority` read on separate real manager/coordinator objects. Explicitly claims neither admission nor current identity. |
| answer_components: `test_canonical_no_tool_body_produces_real_bound_redaction_row` (279) | Wire-body construction and genuine redaction repository write/read/binding checks. Not read-only, but never starts controlled search. |
| answer_components: `test_redaction_commitment_mismatch_writes_no_receipt` (357) | Component redaction denial and empty-row assertion; no `decide`. |
| answer_components: `test_native_privacy_id_does_not_supply_redaction_authority` (386) | Direct existing synthetic `_authority_provider.prepare` → reasoning-context construction → repository binding rejection; no handoff start. Keep its `_provider_context()` use. |
| answer_components: `test_real_attempt_rejects_missing_privacy_receipt_and_releases_unsent_reservation` (431) | Asserts the default handoff is empty, genuinely seals/retires its empty tracker binding, opens **separate** `components.sessions`, executes actual reasoner/attempt privacy denial, and requires native independent-session finish `True`. This is not controlled-search admission. Capture opt-in would invalidate its deliberate ownership premise. Preserve all signed finance, zero-call/ledger, redaction and finish assertions. |

Total: 13 functions / 15 parameterized cases. Nine cases reach controlled-search start; six do not. None of the non-start cases should be blanket-migrated because it shares the fixture.

## Source-grounded likely admission cause

`answer_fixture` defaults to unprepared at `search_answer_path.py:449–480`: it admits a tracker binding, installs `_Authority(f)` and a lambda resolver, and explicitly asserts bridge subject source/preparation are absent. `_Authority.prepare` (129 onward) supplies bounded planned authority, not the native subject capture consumed by status start.

For all nine start-reaching cases, public `ControlledSearchWorkflow.decide` (`services/search/workflow.py:938–991`) calls `handoff.begin`, `_start_status`, and the actual `SqlSearchStatusRepository.start_in_uow`. The bridge's begin path (`services/search/status_writes.py:1233–1262`) mints a permit with `subject=None` when no source is installed. `start_in_uow` (`adapters/sqlcipher/search_status_repository.py:410–413`) explicitly rejects that with `PermissionError("search_subject_binding_required")`. This is a source-derived likely failure boundary, not a fresh runtime baseline for these modules.

The accepted captured branch (`search_answer_path.py:482–513`) already owns the real existing-adult capture, correlated admission/manager/tracker, source and exact provider context. Native bridge admission requires the **same context object**, not a newly constructed equal `_provider_context()` (`status_writes.py:1235–1244`). Captured activation must therefore change both the selected fixture calls and their `decide` context. Do not alter the fixture default or synthetic authority uses in the six non-start tests.

## Minimal future scope and dependency gates

1. ROOT establishes fresh exact-selector baselines and approves a separate implementation plan/release. Candidate existing-file scope is only these two modules and the seven listed functions plus `_planned_and_citations`. Reuse accepted `answer_fixture(subject_mode="captured")`; do not implement another capture API or modify production/helper ownership.
2. Preserve persistent pre-entry original custody through setup, body and native finalization, following the already qualified answer-shell observer at `test_search_status_answer_shells.py:61–187`. Its wrapper accepts the receipt-specific orchestrator factory, so it cannot simply replace these arbitrary `_Dispatch`, `_ValidationFactory`, `_ReceiptFactory` and `_components` calls. A future release must explicitly select a narrow local adapter or separately approved reuse seam; copying receipt `_case` would change these bodies. Keep all local counters separate, observe raw factory reads as well as adapter writes, and retain actual cleanup objects/tasks/errors before waiting. Do not broaden this inventory into helper edits.
3. Preserve every body assertion and no-provider boundary. The component `_planned_and_citations` must consume `f.provider_context`; the four non-start component consumers must retain their original authority/context semantics and independent session ownership. Do not replace the bounded registry, planned identity limits, resolver leaves or provider leaves with claims of authentic provider/probe provenance.
4. Separate successful admission/body reachability from finalization. The workflow fixture still installs real `_NoResources` (`search_answer_path.py:408`; `search_status_owned.py:109–124`), which deliberately raises rather than supplies durable resource cleanup. Planning-only component cases leave `PENDING_PLAN`; fixture exit actually calls close and preserves `CLEANUP_FAILED` (`search_answer_path.py:415–429`). Error/close path tests deliberately assert failed cleanup. Positive three-branch tests explicitly assert a pending finish permit, not D completion. Accepted capture then runs the real manager finish and retains its actual failure/pending state (`search_subject_capture.py:304–376`). A real receipt, released body or completed task is not terminal-source proof.
5. Consequently, a bare captured-mode switch is not a complete migration plan. ROOT must distinguish exact native downstream outcomes with bounded qualification. Genuine failed-cleanup cases may need a separately released exact-child containment probe/parent preserving all current body/native/error/custody oracles. Successful cleanup or session release cannot be asserted until the distinct approved authenticated terminal-source/Gate B/D decision and implementation exists. No conversion of positive receipt/body assertions into expected failures, fabricated completion, fault reset, lease retirement workaround or weakening of finalizer refusal is authorized.

Finite future gates: exact nine-case admission baselines; one representative captured start with full original audit; separately recorded body and manager-finalization outcomes for planning-only, bounded failure, explicit close, and positive receipt groups; independent source review; ROOT exact-target qualification plus unchanged six-case regression. Any additional needed files, containment semantics or terminal-source capability require their own release. This inventory establishes neither runtime success nor activation authority.
