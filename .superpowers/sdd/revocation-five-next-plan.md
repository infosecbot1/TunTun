# Revocation five — source-supported next migration plan

> ROOT alone applies Python and executes any Python/import/runtime/native/static operation. This document is a next-step plan, not application, native acceptance or expansion of the current action-evidence test run.

**Goal:** migrate exactly five existing singleton definitions in `tests/integration/identity/test_subject_revocation_handlers.py` to the existing accepted `lockout_case[identity_base]`, retaining every original behavior/authority/rollback/cleanup oracle. Leave the three malformed-constructor tests and all other module tests unchanged.

**Source verdict:** all five have a compatible existing `identity_base` seam; no new SQL factory, engine, authentication issuer, native owner, reopened store or family qualification is needed. The controlled-search case additionally requires preserving its real live tasks and production heartbeat/drain behavior, not replacing them with a cancellation stub. Runtime success remains unproven for the proposed migration.

**Inspected pins:** target module `fc0a6614b01a5563f51ea3b553f82800e326d0529bbfdfcb90d1e3415318ded7`; accepted support `ce255d68bbab394bfef1325172627efd0d00bdab41c75bc9d2e5705632676c10`.

## Scope and counts

| Exact definition | Current line | Cases | Principal retained obligations |
| --- | ---: | ---: | --- |
| `test_task1_sqlcipher_factory_exposes_required_identity_facades` | 1708 | 1 | All seven facade attributes, exact post-commit handler-name set, four non-null identity services, exact budget guard identity. |
| `test_task1_production_identity_services_fail_closed_without_auth_grant` | 1747 | 1 | Actual malformed-binding `TypeError` followed by missing-grant `PermissionError` in one rolled-back original. |
| `test_transactional_revocation_handlers_mutate_real_authority_rows_and_rollback` | 2173 | 1 | Three actual transactional handlers; first context exits without commit and leaves all rows unchanged; second explicitly commits cancellation/template erasure/route deletion. |
| `test_biometric_consent_revocation_handler_revokes_live_face_authority_rows` | 1272 | 1 | Real signed face consent + parameter commitment, actual consent revoke, cleared speaker/activity time, cancelled face enrollment, erased face template, untouched voice template, exactly one erasure audit. |
| `test_subject_revocation_cancels_matching_live_controlled_search_after_commit` | 964 | 1 | Authentic budget/route/call, no cancellation before or at commit, target-only cancellation on real periodic drain, atomic conservative settlement, one cost row, second drain zero, task cleanup. |

Exactly **five definitions/five cases**. These bodies currently contain five direct `build_task1_identity_container(` expressions. Their future removal would reduce the outstanding expression count by five, not make the module fully migrated. Three malformed-constructor expressions remain and are explicitly outside this plan. The already accepted services-only constructor test at line 1665 is unchanged.

## Shared minimal dependencies

ROOT continuation note after the action-only import failure: prefer `from tests import owner_lockout_support as lockout_support` and function-body `lockout_support._canonical_await` / `_canonical_sql` lookups when applying this next batch. This supersedes the eager-helper import spelling below. It reuses the exact helpers without requiring them during partial module initialization; no circular-import failure has been asserted for this next module. ROOT read the two simple original definitions and the actual identity_base yield after reading this plan; remaining full bodies must still be read before application.

The module already declares `pytest_plugins = ("tests.owner_lockout_support",)`, imports `utc_storage`, asyncio and all production domain/service helpers. Extend its existing custody import to include `owner_original`, and add `_canonical_await`, `_canonical_sql` from `tests.owner_lockout_support`. A `SimpleNamespace` annotation/import is optional, not required for the existing untyped test style. Preserve all imports still used by the numerous legacy tests, including builder symbols, `FakeClock` and `_task1_test_keys`.

Each selected definition replaces its legacy engine/clock parameters with a test-local indirect `lockout_case[identity_base]` selector. At the start of one canonical `exercise`, alias `case.identity`, `case.services`, `case.factory`, `case.budget_guard`, `case.keys`, `case.clock`; assert phase, observed factory identity, `case.identity.identity_services is case.services`, and `container.budget_guard is case.budget_guard` without reconstructing anything. One outer `_canonical_await(case.factory, exercise())` owns test scheduling. No second tracked wrapper is needed around helpers called within it.

`identity_base` already supplies the full production container, provider accounting facade and exact budget guard, transactional/post-commit handlers, search task registry and both worker objects. It is configured with the same default absent-search/action-authorities-not-installed stage as these original callers. It also contains an unrelated accepted owner/canonical fixture credential and enrolled installation fence; leave those records unchanged. The tests' fixed additional household/adult IDs can remain synthetic relational inputs because their affected reads/handlers use the original exact IDs. No selected oracle requires globally empty subjects or credentials. The biometric audit count is filtered by action code, not total audit rows, so the accepted fixture's unrelated history must not be erased.

Use `case.keys` for all new HMAC/parameter/receipt work; `_task1_test_keys` and fixture keys have the same deterministic field/key IDs, but there is no reason to create a second bundle in migrated definitions. All times derive from `case.clock.now()` as before. These five do not call keyword-only `clock.advance`, so the different legacy/accepted fake-clock advance API needs no adapter.

## Per-definition migration map

### 1. Facade exposure

- Remove only this body's base factory and full-container construction. Use the accepted aliases.
- Inside `owner_original(case.factory)`, keep the exact tuple `profiles`, `consent_receipts`, `guest_disclosure_challenges`, `guest_session_consents`, `sessions`, `event_receipts`, `provider_calls`, the original `hasattr` loop, and explicit rollback.
- Preserve exact `set(EXPECTED_HANDLER_TYPES)` comparison, non-null profiles/consents/guest_consents/mutations, and budget guard identity. Extra accepted facades are not a reason to turn the assertion into a broader or smaller set.

### 2. Authentication fail-closed

- Keep the original fixed subject/household/grant IDs, exact `ActionBinding` fields and zero commitment placeholder; derive its key ID from `case.keys`.
- Use one owned original and retain `cast(IdentityUnitOfWork, uow)`.
- Invoke actual `services.authentication.consume_in_uow` first with `object()` and matcher `action binding required`, then with the valid-shaped binding and matcher `auth_grant_required`. Do not seed a grant or enter a profile mutation scope.
- Keep explicit rollback; accepted fixture credentials do not create the fixed nonexistent grant under test.

### 3. Transactional rollback then commit

- Move the original household/adult/consent/enrollment/template/runtime-setting SQL verbatim into one canonical committed seed callback. Preserve all IDs, b"h" receipt input, expiry values, route envelope, template values and `through_generation=1`/reason `test`. These are direct handler inputs, not claimed authenticated consent/enrollment issuance.
- Use actual `container.transactional_subject_revocation_handlers` in the original order: enrollments, biometric_templates, provider_routes.
- The **first** `owner_original` block must still exit without any explicit commit or rollback call. That implicit rollback is the test's original oracle; do not replace it with `_canonical_sql(..., commit=False)` for the mutation itself or an explicit rollback that would stop testing context-exit behavior. The existing ownership helper exits and positively checks terminal release.
- Canonical read callback materializes the enrollment/template `.one()` results to exact tuples before returning, plus route JSON string. Preserve unchanged `("capturing", None)`, `(None, None)` and exact original route JSON assertions.
- The **second** owned original runs the same handlers and explicitly commits. Canonical readback preserves `("cancelled", utc_storage(now))`, both template timestamps equal now, and route-key count zero. Do not collapse the two transactions or substitute an exception-denial test.

### 4. Biometric consent cascade

- Keep all original SQL fixture rows, including the original distinct adult household rather than changing the actor to the accepted owner. Keep the signed current face receipt with exact fields and pointer blob, face enrollment, face/voice templates and initial session speaker. Seed in one canonical committed callback. Construct the actual `HmacReceiptSigner` using `case.keys.receipt` and retain the original `commit_private(..., rfc8785.dumps(consent_parameters(command)))` parameter binding.
- Preserve the existing explicit `AuthContext` as the original nonfamily test input, including consumed time, grant ID and bound command. It is not a newly issued/authenticated grant and must not be described as current family qualification.
- Call the real `case.services.consents.revoke(bound_command, auth)` directly within the tracked exercise. Do not route through the coordinator to consume a grant that the original did not provide, manually call only the biometric handler, or wrap it in another owned original.
- Actual `ConsentService.revoke` validates binding/passkey input then opens its already-composed installation mutation scope; this is the existing service-managed lease/original inside accepted custody, not a new fixture/native ownership scheme. It does not invoke the family qualification guard. Preserve that real scope and its teardown instead of patching authority or using a fake mutation scope.
- Use returned `revoked.created_at` for assertions; service monotonic receipt ordering can make it later than the seed time. Materialize every selected row inside the canonical reader; the original face/voice assertions compare tuples. Retain the complete erasure-audit scan/count and all six original final assertions.

### 5. Controlled-search task cancellation and settlement

Retain the full original flow; it cannot be replaced by manually inserted budget/settlement rows or a call to a task canceller alone:

1. Canonically seed the original fixed household and assert actual `PRAGMA foreign_keys == 1`. Keep fixed target/other subject and all route/session/turn/consent/request/attempt IDs.
2. Call the exact `case.budget_guard.reserve` with original `BudgetReservationRequest` and `WebSearchUsageUnits(2000,1000,1)`, month from `singapore_month_key(now)`. Reuse returned amount/pricing/reservation ID. Accepted guard uses the same helper catalogue and review boundary as the original; do not create a replacement guard.
3. Keep `_search_route_authorization(..., pricing_version=reservation.pricing_version)` and real `SqlSearchRouteAuthorizations`. Persist issued route in one owned committed original; consume it and retain `consumed_route == route` in a second owned committed original; call actual `budget_guard.mark_sent`. Keep these transaction boundaries separate.
4. Instantiate the original `SearchFirstPassTaskCanceller` (an in-memory task registry, not a SQL/native owner) and register it under `controlled-openai-search` in `case.identity.search_active_tasks`. Do not change the container registry or cancellation handler object.
5. Preserve both real `_tracked_controlled_first_pass` tasks, their exact subject/purpose registration, startup events and one-second waits. Move the cleanup `try/finally` to cover **task creation and both startup waits**, using nullable task variables or a list of created tasks. This is a narrow cleanup strengthening: the old source starts its `try` only after the waits and could otherwise leave the first task pending if creation/startup of the second fails. Keep all existing successful-path assertions unchanged.
6. Preserve original `current` and `revoked` Profile objects and `cast(AuthContext, object())` cascade input. This handler test intentionally does not issue authentication or call the family profile writer. Insert revoked profile and invoke actual `subject_revocation_cascade.apply_in_uow` in one owned original. Assert both tasks still live before commit and immediately after context exit, exactly as before.
7. Call actual `container.revocation_worker.run_one_periodic_drain()` and require exactly 1. Commit signaling only sets the worker event; do not start its periodic background loop, manually clear signals, or move the drain before the no-cancellation assertions. Preserve target task raising `CancelledError` under the original one-second bound, other still live, target cancel count 0 and other cancel count 1.
8. Replace `_provider_revocation_rows(engine,...)` **at this call site only** with canonical SQL reading the same columns for the exact call/reservation IDs. Materialize both `.one()` rows into tuples inside the callback. Keep the exact nested tuple comparison: call `("ambiguous","finished",utc_storage(clock.now()))`, reservation `("settled","finished",reservation.amount_micros_sgd,utc_storage(clock.now()))`. Keep cost-ledger count 1 for that reservation, second actual drain 0, target cancellation count 0.
9. In the enclosing `finally`, cancel every created task that is not done and `await asyncio.gather(..., return_exceptions=True)` for all of them, before the canonical exercise exits. Remove only the legacy `uow_factory.aclose()`; accepted fixture remains sole native closer. `_tracked_controlled_first_pass` must keep its own `finally: tracked.close()` so registry entries actually clear.

The real worker's heartbeat runner internally owns operation/tick tasks with cancellation/gather in its existing `finally`/error path. Keep that implementation and real periodic drain, not a monkeypatch or untracked alternate worker. The two intentionally parked search tasks themselves do no SQL. No provider network transport or real web search runs: this is actual budget/route/store processing over the original synthetic controlled-task inputs. No test clock advance is required; the runtime clock's existing sleep fallback is retained, and normal drain completion cancels heartbeat waits. Selected runtime must still establish timely completion within existing accepted worker bounds; this source plan does not promise it.

## Exact helper/import preservation and implementation order

- New imports: `owner_original` alongside existing `require_owner_observation`; `_canonical_await`, `_canonical_sql`. Keep existing plugin declaration unchanged.
- Reuse unchanged `_route_envelope`, `_search_route_authorization`, `_subject_revocation_profile`, `_tracked_controlled_first_pass`, `EXPECTED_HANDLER_TYPES`, `_subject_consent_receipt_fields`, `consent_parameters` and all existing types.
- Do not alter `_provider_revocation_rows(engine,...)`; other legacy tests use it. Its migrated equivalent can be a test-local callback, avoiding another shared public helper or any engine-bearing accepted view.
- No need to reuse `_authentic_started_search_call`: it merges issue/consume inside one original, whereas the selected test deliberately uses two originals. Keep the selected test's sequence directly to avoid changing transaction boundaries.
- First prepare full exact replacements for the two simplest tests (facades/authentication), then transactional rollback and biometric revoke, then controlled-search cleanup. ROOT may apply the coherent five-definition batch only after review; these steps do not authorize running a mixed legacy module.
- Preserve `test_task1_container_requires_sqlcipher_identity_facades`, `test_task1_container_rejects_ambiguous_action_authority_install_state`, `test_task1_container_fails_stale_action_placeholder_readiness` byte-for-byte. They require deliberately uncomposed/malformed constructor states and cannot be represented by an already-composed accepted container. They need a separate future design, not weaker replacement assertions here.

## ROOT acceptance tasks (future, not executed)

ROOT preparatory reading after this plan: full facade/authentication originals 379360; full biometric original 064465/df0020; full transactional original b55bb5/dfdd32; actual identity_base setup/yield 9a7b98; actual ConsentService.revoke and its service-owned scope/cascade c98d8b. Controlled-search body/helpers and full relevant scope implementation still require ROOT read before application. No next-batch Python change or runtime occurred during this reading.

- [ ] Author/review complete five replacements, including full seed/read SQL and all original assertions; preserve original source snapshot.
- [ ] Verify no builder/engine/closer remains inside selected bodies and no global fixture switch affects neighbors. Confirm five singleton selectors only.
- [ ] Run only the five exact original nodes through the existing bounded accepted native-alone mechanism, retaining actual terminal exit and fixture/child-task cleanup evidence. Do not execute malformed constructor tests or legacy runtime to obtain a RED.
- [ ] Preserve implicit rollback vs explicit commit, nonfamily auth-input disclaimers, real worker drain/cancellation/settlement oracles and exact task finalization. If any fails, diagnose the real source path; do not substitute recovery-denial tests, fabricate receipt success, disable accounting or change authority guards.
- [ ] Final statics/source reconstruction/pins and updated named-call inventory belong to ROOT. No broader full-suite, home/installed, live-device, production provider, recovery/UI or full Phase 1 completion follows from this planned five-case conversion.
