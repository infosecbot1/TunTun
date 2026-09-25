# Passkey subject-revocation custody migration design

Source-only design for the single remaining passkey consumer of approval helpers that open their own async SQL ownership. This is not implementation or execution authorization. ROOT alone may edit Python/imports or run static/native verification.

## Exact target and pins

The target is not under `tests/integration/identity`. The exact current path and definition are:

`tests/integration/storage/test_production_owner_passkeys.py::test_subject_revocation_closes_webauthn_credentials_challenges_and_proofs`

It is one unparameterized case.

- Remaining-consumers inventory SHA256: `cb8728a7d518450c879ecaaca8bc05f177a714faa3a8d02c6d329c903c89d463`.
- Target module SHA256: `0a6d6f3372dea539c67ca03a3fd283da043c621be6357de152f4edec7db388c3`.
- Accepted producer/helper source: `7b3bc4fa730e7f0313a2bb136205eafa464b3cb6a331bef3a8337064a3617b36`.
- Lockout fixture/canonical source: `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc`.
- Custody source: `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97`.
- Identity test composition source: `be6b4a213ec350f1eda145967cbdc8630b51a4718dcba155dd5bbbd655bc1067`.
- Production identity container / real action-authority handler sources: `820dd62834bb628d76ebec809a959cc70f97622a7a79c9ab26e0cfcf302d0752` / `348083f217918871454fc8731c9da6921ba021e820e9a6eb26ca413558235868`.
- Legacy `migrated_database` fixture source: `10f52a4a70d8de02758ba6c3518293558fc34621bdfd7eae0564d7d25885694d`.

No views or HTTP definitions are in scope.

## Current graph and exact behavioral contract

The current test owns an independent `migrated_database` engine, seeds the fixed owner/passkey and real WebAuthn credential, seeds the exact admin session/authentication grant, then inserts the open local challenge, registration and login WebAuthn challenges, WebAuthn session authority, loopback proof, device/session, and local passkey credential. It next creates a second lifecycle rooted at `build_test_task1_accounting_factory(migrated_database.engine, ...)`, builds the real Task 1 identity container with action authorities installed, and builds the real action-memory runtime.

Only two imported approval helpers are custody debt:

- `approval_support._attach` opens and commits its own async UoW.
- `approval_support._sealed` opens and rolls back its own async UoW.

The imported `_action`, `_context_for`, and `_open` are pure/non-owning and should remain unchanged.

The test then uses the genuine `ActionAuthoritySubjectRevocationHandler(closures=_action_closure_writer())`. Its production implementation performs local authentication/WebAuthn/session/proof revocation and action closure in one caller transaction. The first transaction deliberately deletes the selected signed request, observes partial in-transaction revocations, receives `ValueError("invalid approval request storage")`, proves the action/source rows did not advance, and rolls everything back. A separate full snapshot must equal the baseline. The second transaction invokes the same real handler and commits. Final reads require exact credential version/revocation, both consumed WebAuthn challenges, revoked admin session and loopback proof, disabled local credential, expired local challenge, consumed grant, still-pending action, and exactly one closure.

These rollback/commit and all table-byte oracles are the reason not to substitute a guest runtime, fake handler, fake authentication service, or alternate authority.

## Existing accepted path is sufficient

Use the existing indirect `lockout_case` value `guest_identity_services_only_inputs`, but only as the fixture's **empty identity-table input mode**. That mode supplies:

- the successfully dispatched `issued_install` database;
- one observed engine and custody record;
- one base `build_task1_sqlcipher_uow_factory` factory before repository registration or any original allocation;
- the real `ClosedEnrollmentAuthority` bound to that exact issued-install layout and factory;
- the existing canonical worker and teardown/close proof.

The word `guest` in the fixture phase must not become the test's authentication or authority graph. Do **not** call `approval_support._accepted_action_memory_production`, do not use a guest identity/runtime, and do not create a replacement factory. The test itself must compose the original real graph on `case.factory`:

1. Build the authentic `BudgetGuard` with `build_test_budget_guard(case.factory, case.clock, case.keys)`.
2. Register `task1_revocation_accounting_repository_facades(case.clock.now, guard)` on that same still-open registration surface.
3. Build `build_task1_identity_container(case.factory, case.clock, case.keys, owner_lockout_authority=case.scope_authority, budget_guard=guard, action_authorities_installed=True)`.
4. Build `build_sqlcipher_action_memory_runtime` on the same factory and inject that exact container's `identity_services`, retaining the original `BudgetEvidenceService(bytes(range(32)), "budget-evidence-v1", case.clock)`.
5. Prove container, authentication, enrollment mutation scope, runtime action service, owner scope, guard, and factory identities are exact before staging.

The fixture clock is the same fixed `2026-09-05T12:00:00Z` used by this module's `_NOW`, so the original credential, challenge, session, proof, closure, and expiry timestamps remain unchanged.

No new lifecycle or authority primitive is needed. Existing `owner_sync_connection`, `owner_original`, `lockout_support._canonical_await`, `require_owner_observation`, and fixture teardown cover the complete graph.

## Exact setup migration

Add only a backward-compatible optional `custody=None` keyword to `_seed_admin_session_and_grant`, matching the already accepted pattern in `_seed_owner_and_passkey`, `_seed_admin_session`, and `_seed_webauthn_session_authority`. Its context selection becomes:

```python
with (
    engine.begin() if custody is None else owner_sync_connection(custody, commit=True)
) as connection:
```

Its SQL, values, order, default behavior, and return remain unchanged. This is use of an existing primitive, not a new cleanup policy.

Inside the canonical exercise:

- Call `_seed_owner_and_passkey(case.custody["engine"], private_key, custody=case.custody)`. The custody branch uses the observed synchronous connection and does not open through the engine argument.
- Call `_seed_admin_session_and_grant(case.custody["engine"], principal, binding, grant_id=grant_id, custody=case.custody)`.
- Run the test's existing large device/session/local-credential/challenge/session-authority/proof SQL block byte-for-byte inside `owner_sync_connection(case.custody, commit=True)`.
- Preserve the same fixed owner/subject/credential IDs, private key, HMACs, canonical binding bytes, challenge IDs, grant ID, proof bytes, and `_NOW` timestamps.

All synchronous setup commits before production composition/staging exactly as today. No engine context, second engine, factory, UoW, or manual close is introduced.

## Exact async ownership route

After completing all repository/facade registration and building the real identity/action runtime, create the same lightweight harness without an `engine` attribute. Preserve pure `_action`, `_context_for`, and `_open`, but replace the two opening helpers only:

- `approval_support._attach(...)` becomes `approval_support._accepted_action_attach(...)`.
- `approval_support._sealed(...)` becomes `approval_support._accepted_action_sealed(...)`.

Both accepted helpers use `owner_original` on the same factory and preserve the original real issue/commit and sealed-read/rollback behavior. The public `runtime.action_proposals.stage` call and exact `request.actor_authority_generation == 1` assertion remain.

Add a local accepted snapshot helper that executes the unchanged `_revocation_state` callback inside `owner_original`, unconditionally rolls back, proves rolled-back outcome/exit/release, and returns the already detached dictionary of row tuples. Use it for both the baseline and post-failure full equality read.

Run the entire async body under exactly one `lockout_support._canonical_await(case.factory, exercise())`:

1. Allocate the failure transaction with `owner_original(case.factory)`.
2. Preserve `remove_selected_request` and its exact deletion, capture `damaged`, retain the `pytest.raises(ValueError, match="invalid approval request storage")` around the real handler call only, then capture `revoked_before_rollback`.
3. Preserve the seven changed-table assertions, unchanged WebAuthn-session-authority assertion, and unchanged action proposal/request/event assertions exactly. The `finally: await uow.rollback()` remains unconditional.
4. Read the full detached state through the accepted snapshot helper and require exact equality with `baseline`.
5. Allocate a new `owner_original` for the same real handler, preserve all arguments and `_NOW`, and perform the real commit. Do not add a fallback rollback or a replacement handler.
6. Read all ten final values through one owned native callback, materializing only detached tuples/scalars before returning. Unconditionally roll back that read original, then preserve every final assertion exactly.
7. After canonical completion, call `require_owner_observation(case.custody)`.

The final read must retain the current query set and assertions:

- WebAuthn credential `(credential_version, revoked_at) == (2, utc_storage(_NOW))`;
- registration and login challenge `consumed_at == utc_storage(_NOW)`;
- admin session `(session_version, revoked_at) == (2, utc_storage(_NOW))`;
- loopback proof `revoked_at == utc_storage(_NOW)`;
- local credential `(active, revoked_at) == (0, utc_storage(_NOW))`;
- local authentication challenge `("expired", utc_storage(_NOW))`;
- grant consumption at `utc_storage(_NOW)`;
- action remains `pending`;
- exactly one stored closure.

## Lifetime and registration constraints

- Remove the test's `build_test_task1_accounting_factory(...)` call and its `finally: await factory.aclose()`. The lockout fixture owns and closes the sole factory and engine.
- Never call `case.factory.aclose()` or `close_owner_custody` from the test.
- Complete accounting, identity, and action repository registration before the first async original. Do not reopen registration.
- Every async original must be allocated, used, rolled back/committed, exited, and release-proved on the canonical exercise task.
- Keep synchronous seed connections in the existing custody and close them through `owner_sync_connection`.
- Preserve the actual `ActionAuthoritySubjectRevocationHandler` and `_action_closure_writer`; do not swap in the identity container's post-commit action handler, a guest handler, or a fake authority.
- Preserve `case.scope_authority` as the real issued-install owner scope passed to the identity container. Do not construct a second scope authority.

## Proposed source boundary and unresolved choices

Implementation needs additive imports for `lockout_support`, `owner_original`, `build_test_budget_guard`, and `task1_revocation_accounting_repository_facades`, plus the module-level lockout plugin registration. Existing custody imports and all helpers used by other passkey tests remain.

There is no unresolved lifecycle or authority choice. The only local source-shape choice is whether final detached reads use one named callback or a nested callback; prefer one named callback to keep all current query ordering visible and prevent any SQLAlchemy row/result from escaping. The optional-custody extension to `_seed_admin_session_and_grant` is preferred over duplicating its SQL.

## Limits

Do not change views, HTTP tests, production authentication/authority code, shared fixture teardown, challenge/credential/proof SQL, handler class, action staging, rollback/commit order, failure scope, or state oracles. No source, Python/import execution, collection, static analysis, native tests, runtime, Git, network, installed-state, or cleanup action is authorized by this document.
