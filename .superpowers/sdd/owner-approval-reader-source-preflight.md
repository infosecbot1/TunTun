# Owner approval reader — Task 6 source preflight

2026-09-22. Bounded read-only preflight for the accepted Task 6 implementation
brief. This note grants no implementation, import, collection, SQL, mypy, or test
execution authority. No production or test source was changed while preparing it.

## Frozen inputs checked

- The accepted implementation brief is
  `owner-approval-reader-implementation-brief.md` SHA-256
  `87f8006bc98d8a4b37abd02e5033c1297d6f8533927ef91bbb1cd009f04772e5`.
- The future source path
  `apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_views.py` is absent,
  as expected before source release.
- The already-authored tests remain frozen at:
  - `tests/integration/storage/test_owner_approval_views.py`
    `4fbbe8fbc386a2475fd418d1d089a3a0b1d6221632743802aee6d668bb450bd7`
  - `tests/integration/test_owner_approval_http.py`
    `f805828dbbe27eaae641c122dff8a8e6571dfdd2d4b81296f7bdba8edace5621`

## Exact live interfaces

The accepted reader contract matches the live source:

- `OwnerReadPorts.approvals(context: OwnerRequestContext, filters:
  ApprovalFilter) -> ApprovalListView` delegates to the existing
  `approval_list_reader` callable.
- `ApprovalFilter` has exactly `state`, `kind`, `risk`, `limit`, and `cursor`;
  `ApprovalListView` has an at-most-100 tuple of `ApprovalSummaryView` plus an
  optional cursor.
- `load_approval_evidence_data(tx, household_id, observed_at)` and
  `load_approval_support_data(tx, selection)` return synchronous primitive data
  suitable for the existing `AsyncUnitOfWork.run_sync` boundary.
- `approval_history_snapshot_from_data`,
  `approval_history_support_selection`, `verify_approval_history`, and
  `project_approval_requests` have the exact signatures named in the brief.
- `ApprovalHistoryVerificationKeys` has the single exact
  `request_decision_material: Task1IdentityKeyMaterial` field. The required
  object-identity check against `keys.action_parameters` is implementable without
  another key adapter.
- `OwnerApprovalTokenCipher` exposes the accepted request/cursor seal/open API and
  revalidates `ApprovalRequestKey`; the live request grammar admits version 1 only.
- `ProductionOwnerPasskeyAuthService` exposes both
  `require_uow_factory(factory)` and
  `require_sole_current_owner_in_uow(uow, context, now)`.
- `ConsentService.assess_latest_in_uow(uow, subject_id, purpose, now)` returns the
  exact `ConsentLatestAssessment(state, latest_receipt, observed_at,
  next_change_at)` shape.
- The final frozen child helpers are callable with the accepted signatures:
  `_proposal_admission_metadata(tx, proposal_id)`,
  `_load_exact_scoped_profile(uow, household_id, subject_id)`,
  `_load_current_active_guardian(uow, child)`, and
  `_child_proposal_authority(tx, proposal_id, proposal_version)`.

The one helper-level integration hazard is already anticipated by the brief:
`_load_exact_scoped_profile` raises the same `PermissionError` for a missing or
inactive profile that it raises for denied lookup, while malformed scalar rows can
also fail beneath that boundary. The new reader therefore cannot classify history
by catching that exception. It must first inspect and strictly normalize the
bounded body-free current subject metadata, treat only well-formed
missing/inactive/revoked facts as an ordinary historical no-hint case, and call the
active helpers only after that classification. This needs no shared-source edit.
`_proposal_admission_metadata` remains body-free and returns proposal identity,
household, subject, version, status, deadline, and kind; operation/audience and
target authority are available from the authenticated request plus the parsed
`_child_proposal_authority`. No private `_proposal_row` read or whole-draft MAC
claim is available or permitted.

## Complete `build_owner_read_ports` caller inventory

There are exactly 15 call expressions outside the builder definition: one
production composition call, ten calls in one unit module, and four direct HTTP
fixture calls.

1. `apps/core/src/tuntun_core/bootstrap/owner_mutations.py:132` is the sole
   production caller. It must construct exactly one
   `ApprovalHistoryVerificationKeys(keys.action_parameters)` and pass it as
   `approval_history_keys`. The public signature of
   `build_owner_profile_mutation_runtime` does not change, so its other callers do
   not need a new argument.
2. `tests/unit/api/test_owner_read_composition.py` calls the builder at lines 449,
   584, 629, 677, 685, 700, 715, 730, 745, and 789. The positive call and every
   negative call intended to enter the builder need a valid history-key argument;
   the line-677 call intentionally omits the whole required dependency set and may
   remain the generic Python-signature rejection. The same module must add the
   mandatory-key signature assertion, copied/foreign-material failures before any
   source construction, exact constructor capture, and the updated three-item
   unavailable inventory.
3. `tests/integration/test_owner_overview_http.py:141`,
   `tests/integration/test_owner_offline_http.py:184`,
   `tests/integration/test_owner_privacy_http.py:128`, and
   `tests/integration/test_owner_reachy_access_http.py:77` each already hold the
   exact installed `keys` bundle used by their auth/runtime fixture. Each requires
   only the approved import plus
   `approval_history_keys=ApprovalHistoryVerificationKeys(keys.action_parameters)`.
   No default or copied equal-byte material is needed.

No additional direct caller exists in the live Python tree. Calls to
`build_owner_profile_mutation_runtime` in profile, memory, provider-budget,
overview, and results tests are insulated by the unchanged public runtime-builder
signature. The unit monkeypatch in `test_owner_read_composition.py` is the only
caller that inspects the runtime builder's forwarded dependency dictionary, so it
must add and identity-check the new forwarded history-key object.

## Nine existing-path migration preflight

1. `apps/core/src/tuntun_core/bootstrap/owner_read_views.py`: import the concrete
   reader and history-key type; add the mandatory keyword; enforce exact type and
   installed-material identity in the pre-construction guard; construct one
   `SqlOwnerApprovalReader`; bind only approvals to it. Preserve all current
   authority/factory and Privacy/Reachy/offline identity checks, and retain search,
   search status, and audit on `unavailable`.
2. `apps/core/src/tuntun_core/bootstrap/owner_mutations.py`: create the exact
   history-key wrapper after validating the installed key bundle and pass it to the
   read builder. Keep the memory locator's separately constructed
   `OwnerApprovalTokenCipher`; do not change the runtime builder signature.
3. `tests/unit/api/test_owner_read_composition.py`: migrate the ten current call
   sites as classified above; capture the concrete approval-reader constructor;
   assert exact dependency identity and early rejection of wrong/copied material;
   change only the approval availability expectations.
4. `tests/integration/storage/test_owner_read_runtime.py`: the sole runtime-builder
   call at line 346 needs no new caller keyword. Replace approval in the four-port
   unavailable tuple with a real approval read/binding assertion, retain the other
   three unavailable ports, and prove the read cipher derives from the installed
   action-parameter slot while remaining a different object from the locator
   cipher.
5. `tests/integration/api/test_owner_app_composition.py`: the current file has no
   `build_owner_read_ports` or production runtime-builder call and no existing
   corrupt/legacy approval fixture that returns 503. Its approval coverage is a
   fake `_Reads.approvals` route-contract fixture. Therefore the brief's instruction
   to preserve an existing legacy approval 503 fixture and assert the concrete
   reader is bound cannot be applied mechanically to the live file. Adding a new
   production fixture here would duplicate the new signed HTTP module and is not
   source-required. This is a concrete test-scope discrepancy for root review; it
   is not an API or product-policy gap.
6. `tests/integration/test_owner_overview_http.py`: add only the approved exact
   history-key import/keyword at its one direct call.
7. `tests/integration/test_owner_offline_http.py`: same mechanical migration at its
   one direct call.
8. `tests/integration/test_owner_privacy_http.py`: same mechanical migration at its
   one direct call.
9. `tests/integration/test_owner_reachy_access_http.py`: same mechanical migration
   at its one direct call.

No genuine extra production path is required. The only possible manifest decision
is whether path 5 remains byte-preserved because its assumed legacy fixture is
absent, or receives a narrowly specified new assertion from root. That decision
does not justify weakening the mandatory history-key constructor or expanding the
reader contract.

## Proposed released implementation sequence

1. Preserve the two test hashes above and freeze/record the current nine existing
   before-images.
2. Run only the already-authored connected node
   `test_signed_empty_production_source_is_available` to record the genuine 503
   behavior RED from the current real unavailable port.
3. Add constructor/composition RED coverage in the existing unit composition file:
   mandatory exact history keys, identity rejection before construction, exact
   concrete-reader dependencies, and three remaining unavailable ports.
4. Create the minimal reader module with exact constructor guards, one rollback-only
   UoW, both real owner admissions, the two-stage authenticated snapshot flow,
   actual-exit publication fence, and empty-source reconstruction. Wire it through
   the two production bootstrap modules and migrate the four direct callers.
5. Green the connected empty-source node, then expand against the frozen storage and
   signed HTTP matrices. Implement body-free child presentation facts without
   `_proposal_row`, and keep full resolver authority outside GET.
6. Apply the storage-runtime assertions and any root-approved narrow disposition
   for the app-composition mismatch. Preserve all unrelated neighboring assertions.
7. Run named failure nodes before broad gates: key-identity rejection, stage-1
   authentication, support/candidate overflow, inactive-versus-corrupt metadata,
   full-set deadline equality, consent equality, worker/rollback/exit failure,
   contender ordering, final auth, and signed HTTP 401/503 paths.
8. Only after named greens, run the exact nine-module gate and the released scoped
   static/type gates from the brief.

## First connected 503 RED fixture risk

The authored HTTP fixture is genuinely connected and does not import or directly
construct the future reader. It builds the real migrated SQLCipher container,
passes through `build_owner_profile_mutation_runtime`, performs a real P-256
passkey login, and sends a nonce-bound DPoP GET. Today that request reaches
`approval_list_reader=unavailable`, so the test's expected 200 empty page is a
behavioral 503 RED rather than an import failure.

The fixture also patches the container's `StaticTask1IdentityKeyProvider` to return
the exact same `key_provider` whose `current_keys()` is the local `keys` object.
That preserves the future identity requirement; constructing a second equal-byte
bundle would fail correctly. All three read-source bundles use the same `_BOUNDARY`
object, and the runtime supplies the actual `ActionMemoryRuntime` consent service.

The practical risks are limited and visible:

- run this node only after closure freezes release the production source/import
  lane; before the reader file exists, the storage module's deferred import is
  expected to fail if selected, while this connected HTTP node remains callable;
- keep the key-provider patch around container construction exactly as authored so
  container/runtime key identity cannot drift;
- preserve the fixture's primary/secondary cleanup handling for both process-lease
  release and factory close;
- do not seed synthetic approval evidence for the empty RED. A healthy empty real
  source must become 200 only through the concrete reader wiring.

No test, import, collection, SQL, mypy, or runtime command was executed in this
preflight.
