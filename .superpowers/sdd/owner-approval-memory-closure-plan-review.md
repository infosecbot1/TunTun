# Owner approval memory-closure implementation-plan review

## Verdict

**Conditionally ready for implementation.** No P0/P1 design blocker was found. Apply the two P2 pure-boundary amendments below before releasing the new protocol/writer/unit-test paths. The remaining nine hook/composition/test paths are coherent with the current source, but should remain held for the planned post-child/direct fresh baseline because `action_memory.py` and the child memory files are currently mutable.

This was a read-only plan review. No source/test/import/SQL execution, collection, test run, Git operation, dependency installation, network access, or live-system action was performed. This report is the only write.

## Findings

### P2 — Complete pre-read time validation with the evidence model's canonical storage domain

**Locations:**

- `.superpowers/sdd/owner-approval-memory-closure-implementation-brief.md:80`
- `apps/core/src/tuntun_core/services/actions/approval_evidence.py:59`
- `apps/core/src/tuntun_core/services/actions/approval_evidence.py:63`

The plan requires all scalar validation before evidence access, but its stated `closed_at` guard only requires an exact `datetime`, awareness, and zero UTC offset. `ApprovalClosureEvidence` subsequently calls `_time`, which also requires `len(utc_storage(value)) == 27`. A zero-offset value outside the canonical four-digit storage domain (for example `datetime(1, 1, 1, tzinfo=UTC)` on platforms whose `%Y` is not zero-padded) can therefore pass the planned pre-read guard, cause `require_existing_request_in_tx` to run, and fail only when the closure model is constructed. That contradicts the explicit before-read validation contract and makes behavior platform-sensitive.

**Concrete fix:** In `ApprovalClosureHistory.preserve_first_closure_in_tx`, before calling the evidence port, validate the same canonical time domain as the evidence model—preferably by requiring `len(utc_storage(closed_at)) == 27` after the exact/aware/zero-offset checks. Add the UTC year-1 case (and, if useful, a valid year-9999 case) to the strict no-read unit matrix. Keep the exact timestamp object forwarded unchanged after validation.

### P2 — Add an explicit constructor test for the exact signer invariant

**Locations:**

- `.superpowers/sdd/owner-approval-memory-closure-implementation-brief.md:77`
- `.superpowers/sdd/owner-approval-memory-closure-implementation-brief.md:104`
- `apps/core/src/tuntun_core/services/actions/approval_evidence.py:496`

The plan says `ApprovalClosureHistory` rejects a non-exact `ApprovalEvidenceCommitments`, but the enumerated unit matrix does not explicitly test that constructor boundary. A real-signer happy path does not prove exact-type rejection, and this is the boundary that prevents an unintended signer implementation from producing closure bytes under different semantics.

**Concrete fix:** Add a unit test that passes both an unrelated object and a subclass/fake signer and asserts constructor rejection before any evidence-port interaction. Retain structural typing for `ApprovalEventEvidencePort`; the exact-type requirement applies to the signer only.

## Confirmed design checks

### Twelve-path scope and constructor fallout

The four-symbol search matches the inventory exactly:

- `MemorySubjectAuthorityRevocationHandler`: production construction at `apps/core/src/tuntun_core/bootstrap/container.py:3953`; direct fixtures at `tests/integration/memory/test_sql_memory.py:2269` and `tests/integration/memory/test_sql_memory.py:2287`.
- `ChildMemoryConsentRevocationHandler`: production construction at `apps/core/src/tuntun_core/bootstrap/container.py:3769`; direct fixture at `tests/integration/memory/test_child_memory_consent_revocation.py:840`.
- `SqlProfileDataDestroyer`: production construction at `apps/core/src/tuntun_core/bootstrap/action_memory.py:542`; direct fixtures at `tests/integration/data_lifecycle/test_export_delete.py:1840` and `tests/integration/data_lifecycle/test_export_delete.py:6452`.
- `_close_profile_deletion_inventories`: definition at `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py:1894`; four production calls at `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py:2817`, `:2857`, `:2929`, and `:2948`; direct fixture call at `tests/integration/storage/test_owner_overview_snapshots.py:798`.

No additional direct constructor/helper caller requires a thirteenth path. Builders that call `build_sqlcipher_lifecycle_external_action_provider` retain the same public builder signature because closure construction is correctly local to that builder.

### Selector fidelity

- Subject revocation: the proposed capture predicate is byte-for-byte equivalent to the current update predicate at `apps/core/src/tuntun_core/services/identity/subject_revocation.py:454-458`, excluding only the update assignments. Keeping `through_generation` unused preserves current semantics.
- Child memory: the independent memory capture reproduces the current memory update predicate at `apps/core/src/tuntun_core/services/identity/revocation_handlers.py:103-120`. It correctly does not inherit action claim/receipt exclusions.
- Child supporting action: the initial joined candidate set remains the current set at `apps/core/src/tuntun_core/services/identity/revocation_handlers.py:45-70`; the per-row eligibility capture mirrors the actual action update guards at `:85-100`. The prepared-mutation guards at `:73-84` remain independent, as required.
- Profile deletion: the proposed action and memory captures reproduce the update predicates at `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py:1971-1976` and `:1997-2003`. Capturing at helper entry and signing immediately after the corresponding update preserves the intervening inventory order and makes any authentication failure roll the callback transaction back.

### Closure repository API and chronology

The existing repository provides the required operation without schema or repository changes:

- `require_existing_request_in_tx` authenticates the source/evidence pair and returns canonical legacy as `None` at `apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py:248-269`.
- `put_closure_in_tx` preserves an existing decision, rejects a closure earlier than the decision, preserves the first closure, and rejects a later attempt with an earlier time at `apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py:323-332`.
- Event insertion validates the request commitment and requires `closed_at >= request.created_at`, without adding an expiry-deadline exclusion, at `apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py:344-358`.
- Authenticated reload validates at most one decision and one closure and rechecks their chronology at `apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py:396-431`.

Thus the semantic writer's `None` return for format 0, propagated errors for malformed format 1, different consent/profile actor acceptance, and first-slot preservation are compatible with the accepted repository.

### Dependency direction and same-key composition

The scalar port can import only `datetime`, `Literal`/`Protocol`, `UUID`, and `UnitOfWorkProtocol`. Identity owners can depend on that port without importing `ApprovalRequestKey`; this avoids the chain through `approval_evidence.py:24` into `identity.runtime`. The concrete writer remains under services/actions and may depend on the evidence model/port. The contract test at `tests/contract/test_dependency_direction.py:71-80` only forbids adapter imports from domain/services/workflows; the proposed services modules do not need an adapter import.

Both composition sites already have the required primitives:

- `container.py` imports the SQL evidence repository at `apps/core/src/tuntun_core/bootstrap/container.py:80`, the commitments type at `:163`, and `PrivateCommitmentService` at `:225-229`.
- `action_memory.py` imports the repository at `apps/core/src/tuntun_core/bootstrap/action_memory.py:25`, commitments at `:50`, and `PrivateCommitmentService`/keys at `:114-117`.

Constructing independent stateless writers from `keys.action_parameters` at each site is cycle-safe and does not require reaching into Task4's accepted adapter.

### Fixture and transactional feasibility

- The subject test's staged proposal already uses `task1_test_identity_keys().action_parameters` for request evidence at `tests/integration/memory/test_sql_memory.py:101-110`; consolidating the factory and closing it in `finally` is sufficient.
- The child runtime and `_prepare` staging helper use the same task1 action-parameter key material; `_prepare` creates a real action request at `tests/integration/memory/test_child_memory_decisions.py:190-315`. The consent test's raw `_seed_action_prepared` rows can remain format 0.
- The lifecycle suite already has `_task1_test_keys` at `tests/integration/data_lifecycle/test_export_delete.py:896-912` and real action-runtime staging helpers at `:1880-1993`; authentic profile inventory requests can be added without another production path.
- The overview fixture exposes its actual key bundle as `rt.keys` at `tests/integration/storage/test_owner_metadata_views.py:35-45` and constructs it at `:66-80`; its direct helper call can receive a real same-key writer while legacy rows remain unsigned.
- `AsyncUnitOfWork.run_sync` defers cancellation until the worker callback finishes at `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py:345-363`, and context exit performs terminal cleanup at `:433-445`. The proposed gate/cancel/join pattern can therefore observe completion of the persistence callback while still preventing the following commit. The profile service's separately committed session and backup/reconciliation phases are correctly excluded from the owned-transaction rollback claim (`apps/core/src/tuntun_core/services/data_lifecycle/deletion.py:222-246` and `:266-299`).

## Release recommendation

After incorporating the two P2 amendments, the three new pure paths—`approval_closure_port.py`, `approval_closures.py`, and `test_approval_closures.py`—are ready to release independently. Keep the nine shared hook/composition/integration paths frozen until the child/direct writer lane hands back fresh baselines, then implement them from the exact selectors above. No broader repository or schema redesign is needed.
