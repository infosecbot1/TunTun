# Action-evidence extraction: independent source review

## Verdict and evidence boundary

No blocking spec, production-wiring, or accepted-test API findings in `action-evidence-composition-delta.md` and `action-evidence-accepted-tests-delta.md`. Read both complete proposals against the original composition and concrete downstream APIs, then inspected the concurrently applied production helpers, suppression composition, accepted branch, and test modules.

The applied unit tests use module lookup plus explicit missing-helper assertions rather than importing the missing symbols directly. This preserves their intended RED boundary and the subsequent real-constructor tests. It does not supply a substitute implementation.

This review ran no Python, imports, tests, runtime/native operations, Git, network, or installed-state access. ROOT reported the expected unit RED and an in-progress five-case GREEN selection; those are ROOT's reports, not an independently verified runtime outcome. All conclusions below are source-level.

## Real composition and exact object sharing

The new authentication constructor uses the same real `LocalAuthenticationService`, receipt-key secret material, action-parameter binding material, and binding/parameter verifier types as the full identity builder. It creates no original, factory, engine, installation authority, or scope. `LocalAuthenticationService.require_uow_factory` is an identity check and the evidence helper invokes it before constructing/registering its common evidence graph.

The original common block is preserved: default action registry, UUID factory, audit-payload and action-parameter commitments, approval evidence and commitments, pseudonyms, receipt commitments, audit chain, validators, provider-response evidence, proposal provenance, local-source audit receipts, encrypted proposal service, signed receipts, and signed claims retain their original constructor arguments and key purposes. The claim authority now receives the supplied authentication object rather than selecting it from identity services; the general builder supplies that exact existing identity authentication object.

The facade order remains `action_proposals`, `action_receipts`, `action_execution_claims`; the real `ProductionActionReceiptFactory` is constructed between the first and second registrations. General action-result registration remains after these three. No early original allocation or late facade registration is introduced.

The frozen return object exposes the concrete common collaborators. The general builder aliases each required collaborator from that object, so its approval histories, source/provenance services, receipt/claim audit mappers, validators, child-memory commitments, provider-response service, providers, and coordinator use the same instances as before. It does not reconstruct authentication or a second commitment/validator graph.

The narrow object intentionally permits authentic proposal staging and is correctly described as action evidence rather than read-only. It has no identity/enrollment service, provider registry, executor, mutation coordinator, memory service, one-time action-result store, or cleanup method.

## General builder guard and suppression behavior

`build_sqlcipher_action_memory_runtime` still obtains `identity_services.enrollment_mutations.mutation_scope`, requires the exact `InstallationOwnedMutationScope` type, and checks its factory before calling the evidence helper or registering any facade. The same scope reaches `ActionMutationCoordinator`. Identity and memory provider registration remains in the general remainder. Neither the family guard nor the scope requirement is made optional or bypassed.

The suppression authority changes only its capability-specific composition and the proposal/authentication objects passed to the existing verifier. Existing path/candidate/secret checks, engine/factory acquisition, exception handling, `_close`, parameter/receipt validation, and verifier behavior remain on their existing paths. This removes unnecessary whole-identity/family/memory construction; it does not authorize running that script's independent native lifecycle under this task or prove its integration behavior.

## Accepted fixture and test review

The `action_evidence` phase is explicit and returns within the existing `lockout_case` try/finally. It reuses issued-install preparation/dispatch, the observed engine, owner seed, accounting factory, keys, clock, custody, and final cleanup. Its branch occurs before `ClosedEnrollmentAuthority`, the full identity builder, `_compose_action_surfaces`, and any factory original. The default and `identity_base` branches remain below it unchanged. No second factory, engine, runner, cleanup owner, facade replacement, qualification, or authority transfer is introduced.

The precomposition assertions verify the exact factory and auth identity, no originals yet, open registration, and absence of owner-lockout and action-result facades. The native branch compares facade membership; the independent unit recorder checks their order. These checks complement rather than duplicate each other.

The proposed five cases are source-valid against the inspected APIs:

- The no-native recorder is only a forbidden-allocation tripwire and facade recorder. The unread clock is also a tripwire. Real constructors and real authentication factory-identity validation are used; the unit test does not claim successful database authorization.
- Wrong-factory authentication raises the actual `owner_lockout_authentication_factory_mismatch` before any registration. The general negative control supplies an ordinary `AtomicMutationScope` and expects the retained `action_memory_installation_mutation_scope_required` before the graph is composed.
- The native seed writes device/session fixture metadata inside an observed original. Real local-source audit evidence is issued and attached before actual encrypted/attested proposal staging. `reachy.gesture_test` has `confirmed` assurance in the current default policy, matching the real CONFIRM challenge/verification flow.
- The consumed grant is obtained through the real auth service, not inserted as a fabricated consumed-auth row. Claim creation and `mark_sent` invoke the actual authority service, which reloads the proposal, checks current pending subject state, rereads consumed authentication, and verifies binding, assurance, and temporal boundaries. `mark_succeeded` uses the actual signed receipt repository and real receipt validator.
- Receipt production and signed persistence are genuine implementations, but the synthetic diagnostic receipt does not establish physical robot/provider execution. The proposal states that boundary explicitly. No provider implementation, network result, family grant, or WebAuthn ceremony is claimed.
- The four corruptions target real SQL columns and match the inspected exact error reasons: proposal provenance, authentication binding HMAC, claim HMAC, and receipt HMAC. Each mutation is rolled back on its original; full relational snapshots cover every non-`sqlite_%` table. Repeated round-trip checks after corruption rollback remain intact.

All native work runs inside `_canonical_await` on its retained tracked worker. Explicit originals use `owner_original`; auth service-owned originals are observed by the same factory hooks. Commit/rollback terminal-release assertions and final observation checks preserve the existing custody gate. The same outer fixture alone owns factory shutdown, native release, engine disposal, and exact file cleanup.

## Scope of coverage

No additional case or matrix is requested by this review. These five cases cover real narrow composition, retained general wrong-scope rejection, accepted signed evidence round-trip, and rollback-preserving HMAC tamper denials. They do not execute a positive full general identity/memory runtime, a wrong-factory *installation* scope, provider-origin issuance, suppression-script integration, or release lifecycle migration. The relevant general scope guard and collaborator identity preservation were checked in source; they must not be presented as broader native execution evidence.

ROOT's final bounded runtime/static results and any formatting adjustment remain to be recorded separately. The source review supports proceeding with the current narrow slice without expanding accepted native ownership or weakening remaining caller obligations.
