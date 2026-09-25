# Direct passkey reader proposal: independent source review

**Spec and quality verdict: accept; no actionable source defect found.** This is source-only review of two original definitions / five cases and the one optional test-helper custody route. It is not native acceptance.

Read the complete proposal, both original tests, the adjacent excluded no-native test, all three seed helpers and principal/service constructors, actual empty fixture branch, allocation observer/release checks, synchronous connection context and actual passkey projection/authority chain.

Pins: proposal `8d68380584eec113a503ae588f893cbce2b5e416695aca91aad1001084b173a7`; reader baseline `b7203567553da0da0f210452d48c43eaacb2b8a36437bb061466e3b0c8d48094`; passkey helper baseline `be8ceb267c294e5901a4f9ab882cc492a1980d175d7040686e92cfd6ec6e0fa2`; custody helper `8a268925bfef967a7727cdd7ecd91d3a16d27f44b39c19f38adb4e7e41993c24`.

## Accepted pre-original seed route

The synchronous seed route is an existing genuinely observed custody mechanism, not an engine-shaped stand-in or unguarded new connection path. `new_owner_custody` installs `_observe_owner_allocations` before dispatch, migration and raw opens. SQLAlchemy construction is recorded before actual native allocation; `_bind_path_guard` capture roots the actual native and path guard, associates the connection/engine record and forwards any prior native callback. Partial initialization remains represented.

`owner_sync_connection` requires full observation before opening the exact `custody["engine"]`, uses `BEGIN IMMEDIATE` for committed setup, commits, actually closes the connection, and then requires release observation. That final check tests actual guard reservation/registry/closed state, native path-guard detachment, closed initialized wrappers or absence of retained partial DBAPI connections, released originals, no pending registrations and an empty path registry. Failures propagate and remain recorded for existing fixture cleanup; no flag is substituted for real close.

The selected `guest_identity_base` branch is yielded after the same full factory composition but before its first original. It skips the fixture owner/credential seed, exposes the actual engine through custody, and asserts no originals. The proposed setup checks those exact identities and no-original state before and after its three sequential, non-awaiting seeds. Every selected seed explicitly passes `case.custody`. The later service exercise and negative mutations begin only after all synchronous connections have closed and been verified. No new factory, engine, worker owner, registration or native lifetime is introduced; the existing fixture retains sole shutdown/disposal/path ownership.

## Seed values and legacy compatibility

The first two helpers are reused unchanged. They retain fixed household 9401, owner 9402, credential 9403 and session 9410; one newly generated P-256 key per case; original credential bytes/hash/COSE/user handle; zero sign count; internal transport; RP `localhost` / origin `http://localhost:8787`; owner/profile/credential versions 1; recovery epoch 1; original principal version/access mode and timestamps; null last-use/revocation. The empty phase avoids adding another active credential and preserves the positive exact-one-row oracle.

The actual fixture NOW resolves through installation lifecycle to `test_clean_bootstrap_preflight.NOW`, exactly `2026-09-05 12:00 UTC`, equal to passkey support `_NOW`. The proposed equality assertion is valid source-wise. Passing the existing case clock into the original service constructor preserves that time instead of relying on an unrelated default clock. Actual constructor validation is structural (`now` callable); no incompatible exact clock-type check exists.

Only `_seed_webauthn_session_authority` gains keyword-only `custody=None`. Its SQL body and dependencies remain exactly the same: session ID from principal, fixed credential 9403, credential version 1 and `_NOW`. The default branch remains `engine.begin()` with unchanged positional interface, normal commit/exception behavior and None return. The selected custody branch chooses the existing strict context before that same body; this is optional test-resource routing, not optional production authorization. No duplicated SQL, new seed semantics or edits to neighboring helpers are needed.

## Real behavior and original oracles

The positive calls the unchanged actual `ProductionOwnerPasskeyAuthService.passkeys`: real persisted owner/session and credential-link validation precedes `list_active_for_subject_in_uow`, then actual commit and construction of `PasskeyListView`. Its original three assertions remain exact: exact DTO type, one credential and ID 9403. The proposal uses no fake DTO, projection or allow result.

All four negative parameters remain `changed`, `revoked`, `owner_epoch`, `expired`. The three SQL statements/parameters are identical originals and are committed before constructing/calling the service. Canonical mutation callbacks return None; they do not transfer a SQL result. Credential version mismatch and revocation reach the real credential-link validator; owner generation change and expiry reach the real current-principal validator. The broad original `PermissionError` remains broad.

The expired case advances the exact existing accepted clock to the original principal absolute expiry and asserts equality, rather than allocating a replacement mutable clock. The original idle expiry is earlier; neither original nor proposal isolates absolute expiry from idle expiry. No narrower expiry claim is introduced. Other cases retain the original `_NOW` observation. No successful WebAuthn issuance, recovery qualification or fresh grant consumption is claimed by these synthetic persisted inputs.

## Scope, dependencies and execution limits

The removed `AsyncUnitOfWorkFactory` and `owner_auth_repository_facades` imports have uses only in the two replaced definitions. Other imports and the large HTTP/action-memory runtime remain unchanged. Adding only the support plugin and test-local phase markers does not parameterize the preceding no-native control or the larger excluded definition. Local canonical-support imports avoid a new eager import edge. The new helper is narrow and preserves all seed logic in existing helpers.

The proposed test-first failure is accurately labeled a missing optional-helper setup keyword, not an authentication denial or production failure. ROOT must verify accepted cleanup on that failure, then demonstrate the real positive and all four negatives on the implemented source. Five cases remain five despite repeated focused positive runs. No whole legacy module run or broader caller migration is part of this verdict.

No Python/import/test/static/native operation, Git write, source implementation or shared fixture edit was performed for this review. Only this Markdown artifact was written.
