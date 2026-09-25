# Phase1 Source-Connected Search Status Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver the complete Phase1 owner Search Status and usable self-subject profile/session choices from the actual conversation, search, budget, audit and provider producers, including truthful retained legacy results.

**Architecture:** The real foreground turn and search workflow write bounded lifecycle evidence; durable projections reference independently verified route/receipt/budget or actual decision-audit sources. One composed current-boundary assessor and immutable source observations serve both execution and the rollback-only owner read. The owner UI consumes the exact DTO and prepared self-subject mutations; an observer without an installed writer and execution consumer is not delivery.

**Tech Stack:** Existing Python 3.12 virtual environment, Pydantic frozen contracts, SQLAlchemy/SQLCipher single-writer UoWs, linear and LangGraph workflows, FastAPI, React/TypeScript, existing pytest/Vitest dependencies. No new package is proposed.

2026-09-22 root compatibility selection (not a blanket code release): select
approach A in `search-status-canonical-compat-design.md`, preserving old canonical
profile/experimental bytes while explicitly binding new session target/revision.
The independent review requires a genuine pre-edit oracle and real prepared replay;
Task 1 therefore has an owned capture phase before any contract edit. Its exact
execution brief and runtime handoff are separate. The complete feature, major audit
policy and external-operation gates below remain unchanged.

## Global Constraints

- **NO BLANKET EXECUTION RELEASE.** This document defines requirements, not runtime authority. Root releases only the exact paths and commands in a separately recorded task brief. No browser, listener, network, provider, device, VPN, installed database, credential or Git write is authorized by this plan.
- Root owns the idle Python/SQL and Node lanes after accepted Owner Search. Root must hand off each lane explicitly before source/test/migration work, including contract edits that regenerate shared artifacts. Every prior Owner Search runtime handle is terminal.
- Root selected real once-per-admitted-decision audit production, not a standalone status TTL. The three major decisions in `owner-audit-lineage-decision-proposal.md` remain unapproved; this plan does not select one-household storage, legacy adoption or signed version/disclosure/retention policy for the owner.
- Dependent retained source metadata must use the approved audit-source contract. Do not manufacture a retained sidecar to evade that approval, assign legacy rows to the current owner, or substitute a commitment whose source cannot be reopened.
- Full Phase1 includes controlled web, adult profile/session no-web, child/Guest forced no-web and independent full-cloud preflight. None is optional to make the owner card pass. Critical search policy/consent/budget/source/output/citation/cancellation/negative-reachability modules require at least 95% branch coverage; project-wide branch coverage remains at least 85% (controlled-web plan:39).
- Exact legacy display order is validated `(issued_at UTC, canonical route UUID bytes)` until new instrumented admissions exist; that tie-break is never called historical admission order. Missing legacy citation phase is `unavailable`, not hidden history.
- `latest_receipt_id` is a genuine selected-operation `SearchReceipt` ID or null, never an `AuditReceipt` ID. Unknown expected cost is a read failure, not zero. Search costs exclude tool-free reasoning/STT/TTS charges.
- No query, answer, source URL, citation registry, private subject label, secret, raw exception or mutable handoff record enters Search Status, logs, browser storage or audit source metadata.
- The existing route-registration capability flags retain their meaning. Do not add a source-health capability flag or condition `/api/v1/search/status` registration on successful commissioning.
- GET has no write, provider, WAN, cleanup, migration, grant or reservation effect. Current snapshot validity is at most five seconds and never authorizes a later provider send.
- The optional experimental feature remains absent from production artifacts/routes/controls/runtime; no feature flag enables it as a side effect of this work.
- All future evidence below uses temporary synthetic storage and bounded fakes. Existing installed stores/keys/biometric data are never test fixtures. No dependencies are installed or downloaded.
- The writing-plans skill's normal commits/execution handoff are overridden by this task's no-Git/no-release constraints. Every task ends in a review gate, not a commit.

## Controlling design and dependency gates

Read `search-status-design-draft.md` completely before execution. It specifies the lifecycle/cost/citation table, source writers, historical evidence rules and authority limits. Supporting sources are anchor design `docs/superpowers/specs/2026-08-27-tuntun-phase1-anchor-design.md:259–267,304,420–435,478–485,512–517`, controlled-web plan `docs/superpowers/plans/2026-08-27-tuntun-phase1-controlled-web-execution.md:17–38,1334,1653`, accepted handoff design `docs/superpowers/specs/2026-09-21-search-operation-handoff-design.md:45–94`, and `search-status-no-route-retention-source-check.md`.

**Gate A — root design/lane release:** root reads the revised design and this draft, accepts the bounded internal interfaces/route additions, and releases the source lane. This plan is not that release.

**Gate B — authenticated audit-source contract:** the owner resolves the already-raised major audit proposal, and its implementation supplies exact per-event household/operation provenance, reopen/verify, source retention/deletion, backup and restart behavior. Search decision production consumes that reviewed contract. Until then, Task 4 cannot be implemented as retained production evidence, and complete Search Status cannot be declared delivered. This is not permission to ship a permanently unavailable no-route subset.

**Gate C — adult identity and self-service:** implement the already-required actual identified-conversation authority and subject-bound fresh-passkey flow in Tasks 5–6. The current `_GuestOnlyIdentity` at `bootstrap/installed_live_cloud_production.py:419–423,780` is not an adult producer; `adult_self_consent` vocabulary in `api/auth_dtos.py:12`/`services/auth/local.py` is not proof of a complete installed adult ceremony. These are required implementation gaps, not new authority choices.

**Gate D — existing local dependency view:** root read-only check be4c5b confirms `.venv/bin/python`, `node_modules` and `apps/admin/node_modules` already exist in the authoritative worktree. The recorded approval frontend gate used this existing dependency view successfully; all49 recorded inputs still matched in d5f695. Revalidate the exact local CLI/package paths before execution, but do not create replacement links, invoke a dependency-sync tool or install anything. Do not run `.superpowers/sdd/backup-view-local-tools.mjs` wholesale: it includes unrelated Git snapshot behavior. If an exact required local dependency is unavailable, report that specific tooling gate.

**Gate E — live/browser evidence:** real browser, listeners, hardware and provider commissioning tests stay unexecuted until separately authorized. Offline acceptance and live readiness are different results.

## File ownership and dependency order

All core paths below are relative to `apps/core/src/tuntun_core/` when printed in the table; task file lists give exact repository paths. Existing large files receive narrow wiring changes, not unrelated restructuring.

| Unit | Owns | Consumed by |
| --- | --- | --- |
| `services/search/status_lifecycle.py`, `adapters/sqlcipher/search_status_repository.py` | Closed phases, durable sequence/index, legacy coverage, writer CAS, source-linked selection | Actual workflow, decision audit, owner adapter |
| `services/search/decision_audit.py` | Real once-per-operation decision event and exact replay using approved audit-source contract | Workflow and restart reconciliation; owner source verifier |
| `services/identity/conversation_authority.py`, `services/sessions/boundary_lifecycle.py` | Actual identified admission and immutable session/subject observation | Pre-STT and search authority; self-session preparation; owner reader |
| `services/search/preferences.py`, `adapters/sqlcipher/search_preferences.py`, self-service API/action provider | Fresh-passkey self-subject commands and authoritative preference reads | Shared assessment and controls |
| `services/providers/connectivity.py`, `services/providers/cloud_preflight.py`, `adapters/network/provider_connectivity.py` | Real bounded foreground DNS/TLS producer, pure observation, full-cloud gating | Every cloud-turn entry before STT and owner assessment |
| Registry/compliance/runtime identity/source bundle | Immutable revisions or reverified external binding, real mutation hooks | Execution and owner reader share exact instances |
| `bootstrap/owner_search_status_sources.py`, `adapters/sqlcipher/owner_search_status_views.py` | Same-source composition and coherent owner transaction | Existing `/api/v1/search/status` and UI |

Execute Tasks 1–3 first; Task 4 is dependent on Gate B. Tasks 5–8 supply actual producers. Task 9 connects every workflow transition; Tasks 10–12 complete the owner/UI consumer and evidence. Root may schedule isolated work only after explicit ownership division; this draft does not dispatch concurrent writers.

## Task 1: Public shape and honest legacy presentation

**Files:** Modify `packages/contracts/src/tuntun_contracts/search.py`, `packages/contracts/src/tuntun_contracts/actions.py`; inspect inherited `apps/core/src/tuntun_core/api/search_dtos.py` and edit only if required, never for a no-op. Test `tests/contract/search/test_search_contracts.py`, `tests/contract/api/test_search_openapi.py`, `tests/security/test_action_proposal_crypto.py`, `tests/security/test_action_provenance.py`, `tests/integration/actions/test_action_repository.py`. Create `tests/fixtures/search_canonical_compatibility.py`, the bounded manifest/codec/immutable-loader support module `tests/fixtures/search_canonical_compatibility_codec.py`, immutable `tests/fixtures/synthetic/search-action-v1-legacy-evidence.json`, and `tests/integration/actions/test_search_canonical_compatibility.py`. Generated artifacts are produced once in Task 11, not hand-edited now.

**Interfaces:** Preserve `SearchStatusV1` field names/types except `citation_status` gains `unavailable`. Extend existing `SearchActionDraft` with `scope: Literal["profile", "conversation_session"] = "profile"`, `target_context_session_id: UUID | None = None`, `expected_context_revision: Annotated[int, Field(ge=1)] | None = None`; profile scope forbids both target fields, session scope requires both and an exact positive integer revision. Experimental shape rejects all session fields; experimental activation remains unregistered. Existing requests acquire semantic profile scope but canonical profile/experimental output omits exactly the three new keys, preserving old bytes and all old null/default fields. Session output includes all three. Resource remains exact subject. Reuse the existing `Annotated`/`Field` imports; reject zero/negative/bool/string/float revisions and non-UUID targets, independently of presence-shape tests.

- [x] Before any production edit, implement the named test helper and real coordinator/proposal-service integration harness under a separate test-only release. Capture no-web and controlled-with-consent profile evidence, experimental evidence-only and an unaffected action control using unmodified V1 source. Pin the old `actions.py` SHA `192ef0e8cb1a60eda69aab00903c8ba38eee62bf16ad25b706a54f88f39f1e1f` and every used production-source hash before capture. The opt-in capture node emits lossless JSON to stdout only; materialize it with `apply_patch` after verifying the target is absent. Never generate/write the oracle from Python or shell redirection. Normal tests load the frozen oracle and cannot regenerate it. Root must independently reopen the frozen capture under old source and record its hash before releasing contract edits.
- [x] Use actual crypto/provenance, public stage/restage, prepared redisplay and executed replay with durable acceptance. Do not stub proposal reload, intent commitments, provenance verification or durable acceptance. Keep original encrypted rows/evidence unchanged; transient candidate sealing during restage is legitimate and must not be mistaken for a persisted write. Required rejection means no accepted evidence/side effects, with actual exception types reported rather than an assumed normalized `PermissionError`.

- [x] Add a minimal valid status payload helper in `tests/contract/search/test_search_contracts.py`; this module imports `SearchStatusV1` but has no existing status factory. Use the helper below for unavailable validation/serialization, unknown-enum rejection, null-receipt acceptance and offline+controlled rejection. Add exact action-shape tests, stale scope canonicalization fixtures and schema-firewall assertions. A missing helper or invalid baseline payload is a setup error, not behavioral RED.

```python
def status_payload() -> dict[str, Any]:
    observed = datetime(2026, 8, 27, 12, 0, tzinfo=UTC)
    return {
        "schema_version": "1.0",
        "cloud_state": "OFFLINE_ONLY",
        "mode": {
            "schema_version": "1.0",
            "web_mode": "no_web",
            "reason_code": "offline_only",
            "controlled_available": False,
            "experimental_available": False,
            "source_cap": 0,
            "pass_cap": 0,
            "experimental_expires_at": None,
        },
        "health": "disabled",
        "provider_review_version": None,
        "provider_review_age_seconds": None,
        "pricing_version": None,
        "search_tool_version": None,
        "reserved_cost_micro_sgd": 0,
        "actual_cost_micro_sgd": 0,
        "citation_status": "not_started",
        "latest_receipt_id": None,
        "observed_at": observed,
        "valid_until": observed + timedelta(seconds=5),
    }


def test_unavailable_round_trips_without_inventing_a_receipt():
    payload = status_payload()
    assert SearchStatusV1.model_validate(payload).latest_receipt_id is None
    payload["citation_status"] = "unavailable"
    rendered = SearchStatusV1.model_validate(payload).model_dump(mode="json")
    assert rendered["citation_status"] == "unavailable"
    assert rendered["latest_receipt_id"] is None


def test_unavailable_is_explicit_legacy_citation_state():
    field = SearchStatusV1.model_json_schema()["properties"]["citation_status"]
    assert set(field["enum"]) == {
        "not_started", "validated", "rejected", "partial", "unavailable"
    }
```

- [x] Run `.venv/bin/python -m pytest tests/contract/search/test_search_contracts.py -q -m "not live_cloud and not reachy_hardware"`; new assertion must fail because the literal is absent, not because an environment dependency is missing.
- [x] Implement the explicit literal and closed scope fields with one exact shared shape guard called from validation and an always-used model-level wrap serializer. The following presence predicate is necessary but is supplemented by exact action/scope/UUID/integer checks in the compatibility design; it is not the entire guard:

```python
session_scope = self.scope == "conversation_session"
has_session = self.target_context_session_id is not None
has_revision = self.expected_context_revision is not None
if session_scope != has_session or session_scope != has_revision:
    raise ValueError("search preference scope mismatch")
if self.action_name != "search.profile_mode.change" and session_scope:
    raise ValueError("experimental search cannot target a conversation preference")
```

- [x] The serializer checks attributes before calling its handler or deleting keys, omits only the three new keys for valid profile/experimental shapes, and preserves the handler's old-field serialization. Test direct and nested unchecked construction/copy/mutation in Python and JSON modes through canonical bytes, provenance, validator and seal. Inspect both validation and serialization schemas for the model and containing discriminated union now: closed properties, exact scalar constraints, and session target/revision dependency must survive. An unconstrained serializer return dictionary is unacceptable. Do not change generic canonicalization, crypto, provenance, registry or replay verification to make tests pass.
- [x] Re-run contract, security, new compatibility integration and relevant repository suites; require PASS against the unchanged frozen old oracle. Include authenticated-but-noncanonical plaintext rejection and real expiry/revocation denial for unconsumed work. Review that no authority, cost nullability, experimental route or receipt namespace changed. Defer only generated-artifact equality to Task 11, not in-memory schema closure or historical evidence reopening.

## Task 2: Pure status evidence reducer and immutable observation types

**Files:** Create `apps/core/src/tuntun_core/services/search/status_lifecycle.py`; test `tests/unit/search/test_status_lifecycle.py`.

**Interfaces:** Define frozen `SearchOperationKey(household_id: UUID, operation_id: UUID, admission_sequence: int)`, `SearchOperationObservation(process_epoch: UUID, revision: int, key: SearchOperationKey | None, phase: SearchOperationPhase | None)`, and closed `SearchOperationPhase` values `starting`, `deciding`, `reserved`, `first_pass`, `validating`, `answered`, `rejected`, `no_web`, `closing`, `interrupted`, `failed`. Define `citation_from_evidence(*, receipt_outcome: Literal["answered_with_citations", "no_accepted_public_sources"] | None, validation_entered: bool | None) -> Literal["not_started", "partial", "validated", "rejected", "unavailable"]`. `None` validation means legitimate legacy unknown only. Define `legacy_display_key(issued_at: datetime, route_id: UUID) -> tuple[datetime, bytes]`, rejecting naive time. Monetary projection continues to use verified accounting, never this citation helper.

- [x] Add the following complete reducer test and a timestamp/UUID display-order test; include frozen mutation rejection and equal-value publication revision tests.

```python
@pytest.mark.parametrize(("receipt", "entered", "expected"), [
    (None, None, "unavailable"), (None, False, "not_started"),
    (None, True, "partial"), ("answered_with_citations", True, "validated"),
    ("no_accepted_public_sources", True, "rejected"),
])
def test_citation_is_evidence_not_task_status(receipt, entered, expected):
    assert citation_from_evidence(
        receipt_outcome=receipt, validation_entered=entered
    ) == expected
```

- [x] Add only callable frozen-type/publication/reducer scaffolds with the exact interfaces above so collection succeeds; the reducer scaffold returns `not_started` and observation publication initially retains its prior revision. Run `.venv/bin/python -m pytest tests/unit/search/test_status_lifecycle.py -q`; require behavioral failures for legacy unknown, valid/rejected/partial evidence and revision advancement. Missing modules, symbols or fixture/setup failures do not count as RED.
- [x] Implement frozen types, exact checked constructors and this reducer body; callers must first verify receipt identity/outcome and operation consistency:

```python
if receipt_outcome == "answered_with_citations":
    return "validated"
if receipt_outcome == "no_accepted_public_sources":
    return "rejected"
if validation_entered is None:
    return "unavailable"
return "partial" if validation_entered else "not_started"
```

- [x] Make `legacy_display_key` return `(issued_at.astimezone(UTC), route_id.bytes)` after rejecting naive input. Implement `SearchStatusLifecycle.observe() -> SearchOperationObservation` as immutable snapshot only; producer-only publication checks exact epoch/key and increments revision on every accepted publication. It owns no provider call, task, lease, SQL transaction or decision authority.
- [x] Re-run unit tests; require PASS. Review that this independently testable reducer is not claimed as delivered Search Status.

## Task 3: Durable operation/index, authentic historical selection and recovery

**Files:** Create `apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py`, `apps/core/migrations/versions/search_status_lifecycle.py`; modify `apps/core/src/tuntun_core/adapters/sqlcipher/migrations.py`, `apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py`, `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py`, `apps/core/src/tuntun_core/services/transactions/protocols.py`; test `tests/integration/search/test_search_status_persistence.py`.

2026-09-22 root scope correction after complete source preflight
`search-status-task3-persistence-preflight.md` (SHA256 `dfe2fea8adf2b6cf4b27c13c4839cc9c02a6ba97b6a2f64b06f650bd45d64dc7`):
the same-transaction writer obligation also requires narrow ownership of
`apps/core/src/tuntun_core/services/budget/guard.py`,
`apps/core/src/tuntun_core/services/search/route_authorization.py`,
`apps/core/src/tuntun_core/services/search/receipts.py`,
`apps/core/src/tuntun_core/bootstrap/lifecycle.py`, and
`apps/core/src/tuntun_core/bootstrap/container.py`. Existing UoW/protocol files
are inspected and edited only if a concrete required facade is missing; no no-op
edits. This is a delegated minor internal scope correction, not source/runtime
release or a change to retention policy. The later task brief must name exact
interfaces and paths before implementation.

The repository additionally needs exact-key reservation and route binding,
verified route-to-receipt binding, verified unsent/released source removal, and
a bounded pending-recovery query, all inside the source writer's existing UoW.
No source observer supplies an unattested ID or repairs coverage. Reuse the real
receipt accounting verifier rather than duplicating a weaker join. Coverage
installation runs under pre-readiness recovery ownership, not an unverified
Alembic data copy. Alembic creates schema with explicitly incomplete coverage.

Preflight found that the current nominally proven-unsent route cleanup also
deletes settled routes without removing/checking their retained SearchReceipts.
Root's subsequent lifecycle adjudication adopts the final supplement of
`search-status-settled-route-lifecycle-adjudication.md` (SHA256 `8d772c77b835eb50006b5a303eec7fd890a3d6fccaade943ce0b473139a1a89b`):
ordinary close/consent/privacy cleanup preserves consumed settled evidence;
profile deletion applies existing dependent-record destruction to exact
target-linked SearchReceipts, routes, consume markers and status index rows,
while preserving audit and established accounting retention. Managed-backup
absence must cover those artifacts, not only active subject IDs. The later
profile/backup integration therefore also owns narrow changes in
`apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py`,
`apps/core/src/tuntun_core/services/data_lifecycle/deletion.py`, and
`apps/core/src/tuntun_core/bootstrap/action_memory.py`, with real
`tests/integration/data_lifecycle/test_export_delete.py` and
`tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py` evidence.
The 2026-09-23 source check found the existing verified post-delete archive
pipeline sufficient after atomic source cleanup and a mandatory read-only
pending-job integrity gate. Do not edit `services/data_lifecycle/backup.py`
cosmetically; fresh/adopted decrypted archive contents must actually prove the
absence of exact target artifacts, not only inactive-subject membership.
Historical pending jobs cannot bypass receipt/route/consume integrity checks;
an orphan receipt must block completion even if its consume marker is absent.
No new retention period, receipt tombstone or audit lineage policy is selected.
Ordinary-close RED is independently reproduced; the bounded ordinary cleanup
production slice is released under its own brief. Full profile cleanup remains
pending, including real ledger-preserving finalization of in-flight calls.
Gate B/Task 4 still controls actual pre-decision interrupted
audit production and full restart acceptance. A foundation may be implemented
separately, but cannot be counted as complete Task 3 or a delivered fallback.

2026-09-23 root accepts the corrected foundation design in
`search-status-task3-design-acceptance.md`, blueprint SHA256
`b5f415f9fedf9ba5ef679c3960484ee139447a752b7049b3f287a01d85bece10`,
after same-reviewer I1–I3 closure. Required narrow added paths are private
`services/search/status_writes.py`, actual `services/search/operation_handoff.py`
ownership seams and `tests/unit/search/test_status_writes.py`. The closed event
relation includes legacy index-only ordinary removal and actual startup-owner
closing/terminal-preservation events. No source/runtime/migration release or
Task 3 completion follows from accepting these minor internal design details.

**Interfaces:** `SqlSearchStatusRepository.install_legacy_index_in_uow(uow: UnitOfWorkProtocol) -> None`; `start_in_uow(uow, *, household_id: UUID, operation_id: UUID, turn_id: UUID, context_session_id: UUID, admitted_at: datetime, ownership: SearchStatusStartPermit) -> SearchOperationKey`; `transition_in_uow(uow, *, key: SearchOperationKey, expected_revision: int, phase: SearchOperationPhase, validation_entered: bool, event: SearchStatusTransitionEvent, ownership: SearchStatusMutationPermit) -> int`; `select_in_uow(uow, *, household_id: UUID) -> SearchStatusEvidence | None`. Reservation, route and receipt first binds likewise require captured exact key, expected revision and actual-owner permit, not a freshly read cursor. Define frozen `SearchStatusEvidence` in this repository with exact operation key or legacy route key, current revision/phase, nullable legacy validation evidence, optional route/reservation/SearchReceipt/decision-audit source IDs and verified recorded times. It contains references, not copied costs or content. Raise typed `SearchStatusSourceUnavailable` on integrity/coverage failure, never return `None` for corruption. Use the accepted blueprint's concrete signature/event/commit rules; old key-only signatures are superseded.

- [ ] Before touching migration source, the sole writer reads the then-current actual migration graph and records its head in the implementation evidence. Use exact new filename above and revision ID `search_status_lifecycle_v1`; its `down_revision` must be the actual released head. A second head or active concurrent migration writer stops this task. No guessed numeric migration or fabricated parent is supplied by this draft.
- [ ] Add scratch-storage tests for legacy ties, reversed settlement order, latest no-receipt settled route, orphan receipt, malformed route, missing coverage marker, interrupted installation and two-household isolation. Assert `(issued_at, UUID bytes)` display selection and `admission_sequence is None` for legacy records. Use real persisted source contracts/ledger proof, not hand-populated DTO rows.
- [ ] Run `.venv/bin/python -m pytest tests/integration/search/test_search_status_persistence.py -q -m "not live_cloud and not reachy_hardware"`; require red on missing repository/migration behavior.
- [ ] Implement migration and bounded index installation under quiesced admission/single-writer ownership. Verify exact key-to-ID, route-to-receipt, reservation/call/settlement/household links before setting coverage complete. `None` means exhaustive verified empty only. Sequence allocation and start row are one transaction. CAS transitions require household+operation+sequence+revision equality. A late old writer cannot replace the latest pointer.
- [ ] Link index maintenance to actual route release/deletion and receipt/source lifecycle transactions. Use new admitted sequence only after coverage installation, retaining legacy eligibility. Terminal direct subject/session linkage is minimized; source-coupled deletion never erases audit chain rows. Audit-only source rows are added only after Gate B/Task 4.
- [ ] Add restart tests that preserve durable validation marker and exact booked costs, run owned pending cleanup, never replay provider work, never recreate a citation registry, and never reset an expected-but-missing source to empty. An admitted operation interrupted before its decision is finalized is an actual interrupted operation, not a reconstructed historical no-web decision; recovery must produce its real minimized failure audit under Task 4's approved source contract before terminal publication.
- [ ] Re-run the persistence tests; require PASS. Review all migration/recovery writes are outside GET and admitted pending-work lifetime uses the existing owned recovery mechanism, not an arbitrary terminal summary TTL.

## Task 4: Actual decision-audit writer and no-route lifetime

**Files:** Create `apps/core/src/tuntun_core/services/search/decision_audit.py`; modify Task 3 repository and `apps/core/src/tuntun_core/services/search/workflow.py`; test `tests/integration/search/test_search_decision_audit.py`. Consume, do not redesign, the audited source contract produced under Gate B.

**Interfaces:** Define frozen `SearchDecisionEvidence` containing `key: SearchOperationKey`, admitted event time, closed cloud/web mode, closed reason/outcome, and affirmative no-call proof or exact route/reservation references. `SearchDecisionAudit.record_in_uow(uow: AsyncUnitOfWorkProtocol, *, decision: SearchDecisionEvidence) -> UUID` returns internal audit receipt ID. It invokes the real `AsyncAuditLedger.append`, or exact replay verification; it does not commit. The caller atomically persists the approved authenticated source envelope and projection pointer. No public API uses its return as `latest_receipt_id`.

- [ ] Confirm Gate B's concrete reviewed producer/reader/retention signatures and update this draft's audit adapter details before implementation. This is an explicit approval dependency, not permission to select direct V2 metadata or a sidecar here. If the approved source cannot authenticate the required household/operation facts, return that incompatibility to root before creating storage.
- [ ] Add real-chain scratch tests: actual admitted no-web decision creates one event and null public SearchReceipt; exact retry retains the same event; changed decision replay fails; transaction rollback leaves neither event nor pointer; cross-household/preimage tampering fails; restart reopens; profile-mapping deletion follows reviewed policy without deleting chain; GET repeats append zero events. Include write-failure proof of zero provider sends.
- [ ] Run `.venv/bin/python -m pytest tests/integration/search/test_search_decision_audit.py -q -m "not live_cloud and not reachy_hardware"`; require red on the absent producer, not on bypassed chain verification.
- [ ] Implement exact once-per-operation `search.mode.decided` for actual decisions, using closed reason mappings from the real policy result. For interruption/failure before a decision exists, use the actual failed/interrupted operation event, not a fabricated decided mode. Reopen and compare canonical event+operation binding on replay. Both are actual accepted minimal audit outcomes, and must use the same Gate B source contract. The no-call proof must come from the owned operation before reservation, not from an empty receipt lookup.
- [ ] Commit event/source binding/latest pointer in the caller's existing UoW, publish process terminal observation only after commit, and propagate safe source failure if append fails. `AsyncAuditLedger` itself must not independently commit. Follow the existing atomic marker/reopen pattern at `services/audit/privacy_receipts.py:102–177`, with a search-specific purpose/identity, not copied privacy authority.
- [ ] Test full-cloud preflight denial before workflow entry: a real cloud-boundary audit is present, search event count and selected lookup stay unchanged. Re-run the task suite; require PASS. Review there is no standalone TTL, audit grandfathering, new history endpoint or unapproved metadata retention.

## Task 5: Real active adult identity and session lifecycle

**Files:** Create `apps/core/src/tuntun_core/services/identity/conversation_authority.py`, `apps/core/src/tuntun_core/services/sessions/boundary_lifecycle.py`; modify `apps/core/src/tuntun_core/services/personalized_turn_context.py`, `apps/core/src/tuntun_core/services/sessions/manager.py`, `apps/core/src/tuntun_core/services/identity/subject_revocation_handlers.py`, `apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py`; consume the existing bounded `apps/core/src/tuntun_core/adapters/identity/face_yunet_sface.py`, `apps/core/src/tuntun_core/adapters/identity/worker.py`, `apps/core/src/tuntun_core/services/identity/face_liveness.py` and `apps/core/src/tuntun_core/bootstrap/enrolled_face_templates.py` behind the accepted identity coordinator; test `tests/integration/search/test_search_status_identity.py`.

**Interfaces:** `IdentifiedConversationAuthority` implements existing `IdentityContextPort.require_current_for_turn(turn_id: UUID) -> object`, returning the existing exact identity decision contract after active-session, enrolled-evidence, consent, liveness and revocation checks. Define frozen `ConversationBoundaryObservation(process_epoch, revision, household_id, turn_id, context_session_id, subject_id, subject_authority_generation, context_revision)` with UUID/int fields nullable only in explicit idle/unidentified states. `ConversationBoundaryLifecycle.observe() -> ConversationBoundaryObservation` is read-only; its writer receives only verified admission/identity facts. No face/audio/body values are retained in this observation.

- [ ] Trace the actual accepted identity producer from installed enrollment/liveness/identity services to `IdentityContextPort` before implementation. The current Guest stub cannot pass this gate. Record exact accepted identity-policy evidence and existing producer signatures; if an upstream biometric matcher/identity decision dependency is absent, implement that required Phase1 identity unit under its own root-reviewed plan before claiming this task passes. This draft authorizes no new identification method, no owner-login substitution and no lowering of identity thresholds.
- [ ] Add admission tests through the real identity coordinator with synthetic enrolled evidence: owner identified, adult identified, unknown/ambiguous identity, expired/revoked evidence, subject change during a turn, deferred promotion and session release. Assert the boundary observation changes for every real SessionManager assignment path (`:222,465,538`) and revocation. Unknown active identity never falls back to owner.
- [ ] Run `.venv/bin/python -m pytest tests/integration/search/test_search_status_identity.py -q -m "not live_cloud and not reachy_hardware"`; require red on incomplete installed identity integration.
- [ ] Compose the actual identity authority into installed live-cloud admission and personalized context. Publish immutable exact current binding before full-cloud preflight and search preparation, invalidate it on identity/session/privacy closure, and pass the same instance to owner status. Generation increments are produced by real subject/session mutations, not a read-side synthetic counter.
- [ ] Re-run tests; require PASS including installed-composition dependency identity assertions. A fake authority may replace only the external evidence boundary in tests, not replace the production admission coordinator. Review and report any still-absent upstream identity implementation as an incomplete required dependency, not a healthy Guest-only delivery.

## Task 6: Own-profile and actual-conversation preference commands

**Files:** Create `apps/core/src/tuntun_core/services/search/preferences.py`, `apps/core/src/tuntun_core/adapters/sqlcipher/search_preferences.py`, `apps/core/src/tuntun_core/services/actions/providers/search.py`, `apps/core/src/tuntun_core/api/search_action_mapper.py`, `apps/core/src/tuntun_core/api/search_mutations.py`, `apps/core/src/tuntun_core/api/subject_search_auth.py`, `apps/core/src/tuntun_core/api/routes/search_preferences.py`; modify `apps/core/src/tuntun_core/services/actions/parameter_binding.py`, `apps/core/src/tuntun_core/services/actions/provider_registry.py`, `apps/core/src/tuntun_core/services/actions/proposals.py`, `apps/core/src/tuntun_core/services/auth/local.py`, `apps/core/src/tuntun_core/api/owner_app.py`, `apps/core/src/tuntun_core/api/route_contract.py`, `apps/core/src/tuntun_core/api/owner_dto_registry.py`, `apps/core/src/tuntun_core/api/search_dtos.py`, Task 1 contracts and Task 3 migration before its release; test `tests/integration/search/test_search_preferences.py`, `tests/contract/api/test_search_preferences_api.py`.

**Interfaces:** `SearchPreferenceService.effective_no_web_in_uow(uow, *, household_id: UUID, subject_id: UUID, context_session_id: UUID | None, context_revision: int | None) -> bool`; `SearchPreferenceService.change_in_uow(uow, *, draft: SearchActionDraft, auth: AuthContext) -> None`; `SearchLocalActionProvider.execute_in_uow(uow: IdentityUnitOfWork, proposal: ValidatedActionProposal, auth: AuthContext) -> LocalActionExecution` follows the existing identity provider transaction/receipt pattern. Subject-auth context is separate from `OwnerRequestContext`; it binds the current adult's own subject and exact fresh passkey, never grants owner reads.

- [ ] Define prepared mutation API under exact proposed path `/api/v1/search/preferences` using the existing required-nullable grant firewall: prepare when grant is null, execute when the exact prepared action-bound grant is supplied. Add `/api/v1/search/preferences/current` as a minimal **self-subject** form source: own preference/version, own search-consent applicability, and opaque selected active-session preparation data; no other adult list, transcript or owner history. Wire these in the route manifest/OpenAPI coherently. Reuse the accepted adult self-service passkey verification ceremony through the subject guard; if that ceremony is not yet implemented, complete it here under the existing auth contract rather than routing adults through owner-only authentication.
- [ ] Write tests that exercise prepare→subject passkey→consume→preference writer→actual mode policy: own owner succeeds, own adult succeeds without owner read access, owner targeting another adult fails, child/Guest fail, stale profile/consent/session/reidentified subject fails, absent active session rejects session scope, admin session ID is rejected. Verify profile no-web dominates a session controlled request.

```python
@pytest.mark.parametrize(("profile_no_web", "session_no_web", "expected"), [
    (False, False, False), (True, False, True),
    (False, True, True), (True, True, True),
])
def test_session_choice_never_overrides_profile_veto(
    profile_no_web, session_no_web, expected
):
    assert (profile_no_web or session_no_web) is expected
```

The truth-table test supplements, never substitutes for, the real prepared-action integration tests.

- [ ] Run `.venv/bin/python -m pytest tests/integration/search/test_search_preferences.py tests/contract/api/test_search_preferences_api.py -q -m "not live_cloud and not reachy_hardware"`; require red on missing command path.
- [ ] Implement closed self-subject guard, exact action mapper and provider. Under the existing mutation transaction revalidate fresh actor/grant, subject==target, household, profile version and controlled-search consent; for session scope revalidate the actual `SessionAdmission.context_session_id` and identity/context revision. Consume grant, write preference and append minimized mutation result atomically. Server-side selection supplies the target; caller target is only a claim. No-web requires no search consent; controlled preference never creates consent.
- [ ] Delete session preferences on actual session end/revocation and startup invalidation of un-restored sessions. Profile preference follows profile lifecycle; integrate managed profile deletion. Existing session end and mutation transactions own these writes. Status GET does not remove stale settings.
- [ ] Re-run tests; require PASS, including replay and interleaved revocation. Review API route/privacy footprint with root; this is a minimal completion of accepted adult self-service, not authorization for new owner cross-adult powers.

- [ ] Implement closed frozen `SearchPreferenceParameterValues` with exact subject UUID, positive profile version, mode/consent, explicit scope and correlated target/revision. It contains no commitment. `search_preference_parameters(values) -> Mapping[str, object]` is the sole value-to-JSON-compatible mapping implementation; `search_preference_parameters_from_draft(draft) -> Mapping[str, object]` accepts an exact mode-change draft and delegates through those values. The mapper validates server-selected values, computes the parameter commitment, constructs the draft, then attaches provenance. The provider uses the thin adapter and existing verifier. No placeholder commitment, post-provenance mutation or second mapping algorithm. Both parameter and prepared-intent commitments bind scope, exact target and revision. Vary profile/session, S/T and R/R+1 through the real mapper/provider/replay path; different meanings cannot reuse an idempotency key. Historical replay continues using captured original preimages, not an invented new algorithm.

## Task 7: Shared full-cloud preflight and actual foreground WAN producer

**Files:** Create `apps/core/src/tuntun_core/services/providers/connectivity.py`, `apps/core/src/tuntun_core/services/providers/cloud_preflight.py`, `apps/core/src/tuntun_core/adapters/network/provider_connectivity.py`; modify `apps/core/src/tuntun_core/workflows/conversation.py`, `apps/core/src/tuntun_core/workflows/nodes.py`, `apps/core/src/tuntun_core/adapters/openai/poc_voice.py`, `apps/core/src/tuntun_core/services/providers/gateway.py`, `apps/core/src/tuntun_core/bootstrap/container.py`, `apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py`; test `tests/integration/search/test_full_cloud_search_preflight.py`, `tests/unit/providers/test_provider_connectivity.py`.

**Interfaces:** Define frozen `ConnectivityObservation(process_epoch: UUID, revision: int, state: Literal["unknown", "reachable", "unreachable"], observed_monotonic: float, valid_until_monotonic: float, reason_code: str)` with closed reason validation. `ProviderConnectivityPreflight.observe() -> ConnectivityObservation` is pure. `check_for_admitted_turn(turn_id: UUID) -> ConnectivityObservation` has no audio/text/query/URL parameter and obtains exact authority from composed dependencies. `FullCloudPreflight.require_for_turn(turn_id: UUID) -> None` either proves current full-turn prerequisites and connectivity or raises a typed safe no-payload denial. `assess_current(...)` uses the same immutable facts purely; it neither reserves nor probes.

- [ ] Add tests with separate counters for connection-stage DNS/TLS and STT/search/reasoning/TTS application dispatch. For privacy, consent, review, pricing or hard-budget denial assert both counts zero. For TLS failure assert connection count one and every payload count zero. Test unknown→foreground-success recovery, expiry, privacy change after connectivity success, bounded cancellation, mid-turn transport failure and GET zero network.
- [ ] Run `.venv/bin/python -m pytest tests/unit/providers/test_provider_connectivity.py tests/integration/search/test_full_cloud_search_preflight.py -q -m "not live_cloud and not reachy_hardware"`; require red on missing pre-STT guard, not an accidentally opened socket.
- [ ] Implement one three-second foreground fixed-origin DNS/TCP/TLS check after all non-WAN authorization gates, inside the existing privacy/stop lease, revalidating before each outbound stage. TLS checks governed certificate/SNI; no HTTP, auth header, application body, redirects, proxies, ambient environment, SDK retry or background poll. Positive display evidence expires in five seconds; negative/transport-failure evidence immediately invalidates it. Use synthetic transport in all current tests. DNS/TLS is traffic, not zero-network magic.
- [ ] Wire the same `require_for_turn` before `conversation.py` transcription (`:429` at inspection), LangGraph `nodes.py` transcription (`:137`), and independent installed-live-cloud voice dispatch, then retain final current-privacy/admission checks at each gateway invocation. Keep provider send accounting separate: do not mark TLS preflight as an application send or convert a previously sent call to never-sent.
- [ ] Replace `container.py:1947–1963` hard-coded online/false-no-web with exact Task 5/6/7 sources. Emit real cloud-state audit for failed pre-search preflight without creating a search operation. Re-run tests; require PASS and both engines represented. Review source instance identity, zero payload on failure and conservative settlement of started calls.

## Task 8: Complete immutable shared-source writer coverage

**Files:** Modify `apps/core/src/tuntun_core/services/providers/search_capability_probe.py`, `apps/core/src/tuntun_core/services/search/citation_compliance.py`, `apps/core/src/tuntun_core/services/providers/review.py`, `apps/core/src/tuntun_core/adapters/openai/runtime_identity.py`, `apps/core/src/tuntun_core/bootstrap/owner_provider_budget_sources.py`, `apps/core/src/tuntun_core/bootstrap/container.py`; test `tests/integration/search/test_search_status_source_coherence.py`.

**Interfaces:** Registry/compliance each expose immutable `observe()` results with `process_epoch` and `revision` plus their existing frozen registration/review record; a pure `assess_current` returns current validity without mutating. Catalog/defaults use one immutable bundle plus bundle revision. Runtime identity exposes only authenticated safe binding/validity and is reverified, not assigned a fake process generation. Reuse native privacy `state_snapshot` without adding a parallel authority word.

- [ ] Test every actual writer: register, invalidating get, close/replacement; compliance replace, accepted provider-review commit, startup hydration, review invalidation; source-bundle replacement; runtime receipt/binding drift; session/identity paths from Task 5. Require revision/binding change even on equal-value replacement. Prove GET does not call mutating registry `get`.
- [ ] Run `.venv/bin/python -m pytest tests/integration/search/test_search_status_source_coherence.py -q -m "not live_cloud and not reachy_hardware"`; expect red on missing immutable writer/consumer paths.
- [ ] Publish after successful authoritative commits only. Hydrate compliance from exact accepted review evidence and wire real commissioning/review updates into the **same** store consumed by search policy/registry and owner assessment. Empty compliance truthfully blocks readiness but cannot be the permanently empty final composition. Revalidate time expiry even without a revision change.
- [ ] Re-run suite; require PASS. Verify immutable nested values, no live dict or keychain object escapes, and source replacement cannot affect a prior route's bound historical catalog/authority. This task does not run commissioning or read credentials.

## Task 9: Drive lifecycle from actual search and cleanup owners

**Files:** Modify `apps/core/src/tuntun_core/services/search/workflow.py`, `apps/core/src/tuntun_core/services/search/operation_handoff.py`, `apps/core/src/tuntun_core/services/search/mode_policy.py`, `apps/core/src/tuntun_core/services/search/consent_budget.py`, `apps/core/src/tuntun_core/services/search/route_authorization.py`, `apps/core/src/tuntun_core/services/search/two_pass.py`, `apps/core/src/tuntun_core/services/search/receipts.py`; test `tests/integration/search/test_search_status_workflow.py` plus existing handoff/budget/receipt suites.

**Interfaces:** Existing admitted handoff remains the operation owner. After synchronous begin it publishes `starting`, persists Task 3 start, then performs actual authority preparation/decision. Reservation/route writers attach exact operation key in their authoritative transaction; receipt writer atomically updates the terminal projection with real `SearchReceipt`. Two-pass validation durably sets `validation_entered=True` before the validation loop. Cleanup fences publication and reconciles exact ledger state before terminal publication.

- [ ] Add parameterized linear/LangGraph tests using the real `build_workflow` and existing fixtures in `test_search_operation_engine_handoff.py`/`test_controlled_search_workflow_composition.py`: admitted decision, no-web, pending reserve/route, sent response, validation, answered/rejected receipt, failure/cancel/restart. Read status after every gated real stage; tests may pause producers but may not set the status observer directly.
- [ ] Run `.venv/bin/python -m pytest tests/integration/search/test_search_status_workflow.py tests/integration/search/test_search_operation_engine_handoff.py -q -m "not live_cloud and not reachy_hardware"`; require the new chain tests red before wiring.
- [ ] Wire the real producers described above. Zero reserved means no outstanding search reservation or verified release/settlement, not “operation stopped.” Actual charge is exact booked search ledger charge including conservative settlements. No route before start commit; no no-web terminal publication before actual audit commit; no validated terminal publication before receipt commit. An uncommitted starting overlay cannot let GET claim a prior operation is current.
- [ ] Add cancellation at each await before/after reservation, route, send, validation and receipt commit; assert no duplicate settlement, no late sequence overwrite, no extra lease, no whole engine-task join, final receipt facts preserved after later privacy/session cancellation, and new failed lookup does not borrow an older success receipt.
- [ ] Re-run new suite and existing `test_search_operation_handoff.py`, `test_search_operation_budget_drain.py`, `test_search_receipts.py`, `test_search_timeout_ownership.py`, `test_search_route_persistence.py`; require PASS. Review operation ownership remains the accepted handoff design, not the lifecycle observer.

## Task 10: Exact owner reader and production source composition

**Files:** Create `apps/core/src/tuntun_core/bootstrap/owner_search_status_sources.py`, `apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_status_views.py`; modify `apps/core/src/tuntun_core/bootstrap/owner_read_views.py`, `apps/core/src/tuntun_core/bootstrap/container.py`; test `tests/integration/search/test_owner_search_status_view.py`, `tests/privacy/search/test_search_console_minimization.py`.

**Interfaces:** Frozen `OwnerSearchStatusSources` contains the actual Task 2/5/7/8 source instances, pure current assessor, exact runtime identity verifier and source repositories, not replacement defaults. `SqlOwnerSearchStatusViews.read(context: OwnerRequestContext) -> SearchStatusV1` implements the existing exact DTO route port. Internal evidence comes from Task 3 and Task 4 approved verifier; public receipt field is derived only from verified selected `SearchReceipt`.

- [ ] Add authenticated read tests for coherent latest selection, all design state-table rows, idle-owner versus active-speaker scope, cross-household/revoked owner denial, missing/corrupt evidence, current blockers independent of historical outcome, fresh source expiry, drift retry once then reject. Inject context/source changes during terminal authorization, rollback and actual async exit; final-time advancement beyond snapshot/source/session expiry; backwards time; and cancellation/cleanup failures. Assert none publishes, cleanup really exits, and a later fresh read can acquire the UoW. Read-only rollback occurs on success and error; repeated GET changes no storage/source revisions.
- [ ] Run `.venv/bin/python -m pytest tests/integration/search/test_owner_search_status_view.py tests/privacy/search/test_search_console_minimization.py -q -m "not live_cloud and not reachy_hardware"`; require red on absent concrete binding.
- [ ] Implement ordered context copy/fingerprint→capture→owner-authorized bounded UoW→exact durable evidence→pure current assessment→recapture→terminal owner/time validation→explicit rollback→actual async exit. After the last await recheck original context and process revisions plus safe runtime binding, then final aware-UTC time against its immediate predecessor, owner-session window and `valid_until`; strict-reconstruct the API-layer `tuntun_core.api.search_dtos.SearchStatusV1` and return without another await. If safe runtime-identity verification must await, finish it before this final synchronous fence. On genuine source drift retry once in a fresh attempt, then safe unavailable; never retry away stale authority, corruption or backwards time. Clamp validity to observed+5s and every relevant future deadline; reject a DTO already expired at publication. Use exact verified accounting joins, not mutable cached totals. Preserve cancellation/cleanup ownership and the route's later ordinary authentication, without claiming atomicity through the whole response interval.
- [ ] Bind the concrete `search_status_reader` port in `owner_read_views.py` after source construction, replacing only that existing unsupported callback. Preserve the separate `owner_search_reader`, audit callback, exact owner authorization, no-store behavior and route registration. Ensure every shared dependency uses object identity from the same runtime composition; no reader-local compliance/catalog/identity/WAN clones.
- [ ] Re-run suites; require PASS. Add guard assertions that `owner_search_available` still means `/api/v1/search` route membership and `feature_manifest_available` still means its route registration, not live/source health. Review no field can be sourced from a hard-coded successful default.

## Task 11: Generated contracts, owner read UI and self-service controls

**Files:** Regenerate `schemas/search/v1/search-status-v1.schema.json`, `packages/contracts/schema/v1/contracts.schema.json`, `packages/contracts/openapi/admin-v1.yaml`, `apps/admin/src/api/generated/admin-v1.ts` and action schemas emitted by the existing generator; modify `apps/admin/src/app.tsx`, `apps/admin/src/api/owner-console-client.ts`, `apps/admin/src/i18n.ts`; create `apps/admin/src/search-preferences.tsx`; test `apps/admin/src/app.test.tsx`, `apps/admin/src/api/owner-console-client.test.ts`, `apps/admin/src/i18n.test.ts`, `tests/contract/api/test_search_openapi.py`, `tests/unit/admin/owner-console-client-types.ts`.

**Interfaces:** Generated `SearchStatusV1` is the sole read type. `SearchBoundaryCard` shows separate current boundary and “Latest retained lookup,” citation unavailable, outstanding reserved versus booked charged amounts, and stale/error state. `SearchPreferences` calls Task 6 self-subject form/prepare/consume routes with exact generated types, selected real-session summary and fresh passkey confirmation; it never reads owner status as an adult entitlement.

- [ ] Add Vitest cases for unavailable text, null receipt, stale invalidation, safe current reason labels, no content/localStorage/prefetch, owner own controls, adult self-service without owner access, no active-session control, closed scope confirmation and stale grant/session errors. Extend the existing translations in all supported locales; no raw reason fallback.
- [ ] Run from `apps/admin`, after Gate D: `node ../../node_modules/vitest/vitest.mjs run src/app.test.tsx src/api/owner-console-client.test.ts src/i18n.test.ts`; expect failing new rendering/command cases.
- [ ] Generate offline with `.venv/bin/python scripts/generate_schemas.py --write`, `.venv/bin/python scripts/generate_contract_fixtures.py --write`, and `.venv/bin/python scripts/generate_openapi.py --write`; then from `apps/admin` run `node node_modules/openapi-typescript/bin/cli.js ../../packages/contracts/openapi/admin-v1.yaml -o src/api/generated/admin-v1.ts` after Gate D. Task 11 also owns the generated `packages/contracts/fixtures/v1/actions.json` update and any exact renderer-proven affected fixture file; inventory before/after and inspect every generated delta, no hand edits. The fixture command's checked renderer emits all thirteen existing fixture groups, so unchanged groups must remain byte-identical. Run `.venv/bin/python scripts/generate_contract_fixtures.py --check` plus `.venv/bin/python -m pytest tests/contract/test_v1_fixtures.py -q` after generation. Update its named semantic SearchActionDraft fixture builder only if the closed correlated-field extension demonstrably requires it, with a focused test and source review; no unrelated fixture logic. The retained admin dependency's `package.json` identifies version 7.9.1 and that exact CLI path. Do not use the existing shell wrapper that performs unrelated Git checks or any package-manager auto-install fallback.
- [ ] Implement labels and safe enum mapping. Exact English distinction: `unavailable` → “Validation state unavailable for this retained lookup”; `partial` → “Validation started; no final result recorded”; `validated` → “Citations validated”; null receipt → “No result receipt for this lookup.” Do not claim the answer was delivered, never searched, or zero charge because receipt is absent. Keep required own-consent and provider-compliance surfaces; preference controls do not grant consent/review themselves.
- [ ] Run Vitest command again, `node ../../node_modules/typescript/bin/tsc --noEmit` from `apps/admin`, and `.venv/bin/python -m pytest tests/contract/search/test_search_contracts.py tests/contract/api/test_search_openapi.py tests/contract/api/test_search_preferences_api.py -q` from repository root; require PASS. Review generated diff for exact known additions and experimental absence. This is DOM/unit evidence, not a real-browser claim.

- [ ] Preserve the captured old profile/experimental action fixture bytes: their canonical output omits only the three new keys. Add explicit session-example coverage without replacing the immutable pre-extension oracle. Task 1 already proves in-memory validation/serialization schema closure; compare generated schemas and containing unions with those proven constraints, including exact target/revision dependencies. A fixture-generation pass is still required even where the old profile fixture is byte-identical.

## Task 12: Complete-chain offline acceptance and handoff

**Files:** Create `tests/integration/search/test_search_status_end_to_end.py`; modify `docs/operations/observability.md` and `docs/privacy/data-lifecycle.md` only to document approved actual producer/source meanings, legacy unknowns and source-coupled lifecycle; record evidence in `.superpowers/sdd/search-status-implementation-evidence.md` after root releases execution.

**Interfaces:** Uses production composition with synthetic peripheral adapters and actual SQLCipher repositories/auth/mutation/audit/workflow/owner reader. No new production API or authority.

- [ ] Build one end-to-end fixture by extending existing controlled-search composition fixtures: real admitted identity → own preference preparation/passkey/consume → full-cloud preflight fake transport → real search/budget/receipt or decision audit → real authenticated owner GET. Parameterize both engines; install legacy fixtures before migration; restart using the same scratch storage, not a new empty database. External fake provider, clock, biometric evidence and connection adapter are allowed; fake status source, fake owner reader or direct observation setter are forbidden.
- [ ] Exercise successful controlled, own-profile no-web, own-session no-web, child/Guest, offline failure, missing search consent, privacy close, conservative settlement, validation rejection, cancellation after receipt, audit write rollback, restart and source deletion. Prove no route-less audit ID escapes as `latest_receipt_id`; denial before search leaves selected lookup unchanged; lineage tampering fails; current readiness can recover without erasing historical outcome.
- [ ] Run the bounded new suite with `.venv/bin/python -m pytest tests/integration/search/test_search_status_end_to_end.py -q -m "not live_cloud and not reachy_hardware"`; require PASS with actual composed producer→source→consumer assertions.
- [ ] Run regression: `.venv/bin/python -m pytest tests/contract/search tests/integration/search tests/privacy/search tests/contract/api/test_search_openapi.py -q -m "not live_cloud and not reachy_hardware"`. Require zero failures and inspect skips; no required complete-chain case may be skipped due to missing production wiring.
- [ ] Run `.venv/bin/python -m ruff check apps/core/src/tuntun_core/services/search apps/core/src/tuntun_core/services/providers apps/core/src/tuntun_core/services/identity/conversation_authority.py apps/core/src/tuntun_core/services/sessions/boundary_lifecycle.py apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py apps/core/src/tuntun_core/adapters/sqlcipher/search_preferences.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_status_views.py apps/core/src/tuntun_core/bootstrap/owner_search_status_sources.py` and `.venv/bin/python -m mypy apps/core/src packages/contracts/src`. Run `.venv/bin/python -m ruff format --check apps/core/src packages/contracts/src tests/contract/search tests/integration/search tests/unit/search tests/privacy/search`. Expected: no change-caused errors; report unrelated pre-existing errors separately, never claim them fixed.
- [ ] Run `.venv/bin/python -m pytest tests/contract/search tests/unit/search tests/security/search tests/privacy/search tests/integration/search tests/fault/search tests/acceptance/search -q -m "not live_cloud and not reachy_hardware" --cov=tuntun_core.services.search --cov-branch --cov-report=term-missing --cov-fail-under=95`. Also run the separately released project-wide offline coverage suite with existing branch configuration and 85% floor before Phase1 completion. Do not lower thresholds or omit new denial/cancellation branches; component aggregate cannot excuse a critical module below its required floor.
- [ ] Re-run admin Vitest and TypeScript gates after generation; run `.venv/bin/python scripts/generate_schemas.py --check` and `.venv/bin/python scripts/generate_openapi.py --check` for deterministic artifact verification, not Git operations. Report all exact commands, exit statuses, test counts and skipped live boundaries in evidence.
- [ ] Root reviews design coverage, tests, source ownership and all approval gates before any wider release. No source-only helper, unconsumed observation, permanently empty provider store, Guest-only adult implementation or read-only preference card passes this task. Real browser, listener, device, VPN/provider commissioning remain separately authorized unexecuted gates; no claim of live readiness follows from offline PASS.

## Self-review of this draft

- Coverage: design Sections 1–2 map to Tasks 1–4/10–11; lifecycle table to Tasks 2–4/9/12; own profile/session authority to Tasks 5–6/11; pre-STT WAN/full-cloud to Task 7; every process writer to Tasks 5/7–8; coherent reader/composition to Task 10; evidence to Task 12. Existing route-registration capability semantics are preserved explicitly.
- Source chain: every proposed observation has an actual named writer and execution consumer. The decision-audit source uses actual append and verified lineage; there is no independent forever summary, arbitrary TTL, fake SearchReceipt or GET repair.
- Major approval: Gate B remains genuinely unresolved. Its one-household assumption, legacy ceremony and exact signed version retention/disclosure are not adopted by the narrow search decision-audit selection. Adult identity/self-service and WAN are required incomplete implementation dependencies, not optional product choices.
- Execution readiness: this is a complete integration/task-boundary **draft**, not a paste-ready code release. Exact approved audit adapter types and actual migration parent must be recorded after their explicit gates; inventing them here would violate source authority. Existing local Node dependency directories are root-verified; exact CLI inputs are revalidated under Gate D without replacing them. Task 5 requires the actual accepted identity-producer dependency to be complete, not merely a new protocol implementation around Guest. Those gates prevent false completion; they do not delete work from scope.
- Tool claims: only shell read inspection and Markdown `apply_patch` were performed for this draft. No command shown in an execution checkbox was run. No implementation, schema, test result, runtime readiness or owner approval is claimed.
