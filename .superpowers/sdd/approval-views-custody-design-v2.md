# Owner-approval views custody design v2

Source-only revision of `approval-views-custody-design.md` after the independent review. This is a bounded design, not permission to implement or a claim that the batch passes.

## Decision and pins

Use the existing `lockout_case["guest_identity_services_only_inputs"]` lifetime. **No new migrated-database fixture, factory lifetime, installation authority, custody primitive, or major lifecycle capability is needed.** The phase installs custody before prepare/dispatch/migration/native opens, observes the sole main engine, constructs the sole base factory, and yields `case.factory`, `case.clock`, `case.keys`, `case.scope_authority`, and `case.custody` before accounting/identity/action registration or any original. Its unchanged `_close_fixture` finalizer retains the tracked-worker gate and owns factory/engine/native/path cleanup.

Pinned inputs:

- views module `c0d3c46003e942cb8423efe95e2afd1db2104918c351ad3b60b64a35c54c71d7`
- legacy owner-memory runtime `9e01c23028f2983c57786ed9d627ec76c4f3091cb83f4059e45666eabd891a7b`
- accepted producer helpers `7b3bc4fa730e7f0313a2bb136205eafa464b3cb6a331bef3a8337064a3617b36`
- lockout composition/finalizer `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc`
- custody primitives `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97`
- passkey seed seams `0a6d6f3372dea539c67ca03a3fd283da043c621be6357de152f4edec7db388c3`
- child-consent support `42d3d08a4587badf307e91cec5e593ee7ddb37e790d178c6ee05eb46aff764ed`
- accounting helpers `be6b4a213ec350f1eda145967cbdc8630b51a4718dcba155dd5bbbd655bc1067`
- installation mutation scope `2d52d19803122399efe77c5a2ea6fbcaead59e64eb528b3b9ba5930dab8e50ce`
- consent service `4f70cc7d34031d2df6ee6c0574a2da971961a42e4a4749b3000b31eef28e8786`
- rejected v1 design `cd09384a2fddb84369835851bc8b665fb4f31f1867e7bc0ae9cf08bcf48d5da8`
- independent review `d447f872b366399a92896a35e053980d5258f977930bdedede4baabe53e81270`

The implementation scope remains exactly the two singleton definitions at `test_owner_approval_views.py:487` and `:650`. HTTP, passkey-revocation cases, other views definitions, and wholesale migration of `_owner_memory_runtime` remain excluded.

## Exact owned composition

Each selected definition becomes indirect on `lockout_case="guest_identity_services_only_inputs"`. Its complete setup and unchanged assertion body run inside one coroutine passed once to `lockout_support._canonical_await(case.factory, exercise())`; no setup original or body original escapes that tracked worker. After the await, require custody observation. The fixture then runs its existing `_close_fixture`; the local composition never calls `factory.aclose()`, disposes the engine, unlinks paths, or substitutes a finalizer.

At the start of the tracked exercise, assert the phase and exact identities: custody's factory is `case.factory`, no original exists, registration remains open, commit signals are empty, expected accounting/owner-lockout/action facades are absent, and `case.scope_authority.require_uow_factory(case.factory)` succeeds. Preserve the accepted clock bridge `case.clock.now() == passkeys._NOW`.

Reproduce the legacy graph in this order:

1. Generate the same P-256 private key. Call the existing custody-aware `_seed_owner_and_passkey`, `_seed_admin_session`, and `_seed_webauthn_session_authority` with `case.custody`; derive the same principal and `OwnerRequestContext`. These preserve the actual owner, credential, admin-session and session-authority rows and close each observed sync connection.
2. Use `owner_sync_connection(case.custody, commit=True)` for the unchanged encrypted owner-label update and `_insert_lifecycle_subject` child insert. Use `case.keys` and `case.clock`, not a replacement bundle/clock. Expose only a `MigratedDatabase`-shaped view of the already-owned engine/path to `OwnerMemoryHarness`; it is not a second ownership authority.
3. Build the authentic budget guard on `case.factory`, register `task1_revocation_accounting_repository_facades(case.clock.now, guard)` exactly once, and assert the sole added facade is `provider_calls`. Do not call `build_test_task1_accounting_factory` and do not construct another factory.
4. Build `build_task1_identity_container` on that same factory/clock/keys with `owner_lockout_authority=case.scope_authority`, the guard, and `action_authorities_installed=True`. Require the authentication and installation mutation scope to bind the same factory; assert the expected `owner_lockout` facade and revocation commit signals. Then build the same action-memory runtime and assert its authentication, consent, mutation-scope and four action-facade identities as in the accepted action-memory composition.
5. Preserve the legacy real child consent operation: construct the unchanged `_runtime_grant_command` for `CHILD_DURABLE_MEMORY`, call `identity.identity_services.consents.grant(command, _runtime_auth(command, case.clock.now()))`, and require the returned consent current. Do not insert a consent receipt directly and do not describe the synthetic `AuthContext` as a newly performed WebAuthn ceremony or persisted authentication grant.
6. Build and install the same lifecycle external-action provider, with the same completing backup catalog and profile-export verifier/writer rooted at the owned database parent. Build the same disabled privacy sources and the same owner profile mutation runtime with the existing relying-party and provider-budget sources. Construct the same `OwnerMemoryHarness` fields.
7. Stage the initial child preference through the exact route/turn/HMAC/receipt/public-stager graph described below. Retain the two zero-row setup assertions through a closed owned sync connection, then run the selected body.

This is the legacy owner/passkey/child/lifecycle/owner-read composition on accepted custody inputs. It is not `_accepted_action_memory_production` and does not reuse that helper's unrelated seeded guest household/session.

## Consent mutation and installation state

The fixture's `_prepare` plus successful `_dispatch` creates the issued installation intent/ready records and migrated database in the actual `eligible` state before the main engine/factory and before any family data is seeded. The selected services-only phase does not run `InstallationOwnershipReconciler` and therefore does not establish or verify an enrolled fence. `case.scope_authority` is the exact `ClosedEnrollmentAuthority(issued_install.layout, case.factory, execution_provenance="offline_fixture")` made after dispatch and before registration.

The real `ConsentService.grant` first validates the unchanged action binding and synthetic passkey-assurance input. With no active scope, it enters the identity container's `InstallationOwnedMutationScope.open()`: that scope acquires the authority's positive installation lease/ownership-store lock, registers and binds an exact original from `case.factory`, activates the task-local mutation scope, performs the real consent append and audit, commits, clears both tokens, closes the original through the lease, and releases the lease. `require_current` then reads the committed receipt. This actual consent path does not invoke the enrolled-fence/current-owner checks in `require_current_scope_in_uow` or `require_scope_in_uow`. The design preserves that existing contract and exact bound authority; it does not fabricate a fence, add reconciliation or family qualification, bypass the scope, or add an authority row.

All of this occurs on the one tracked canonical worker. Consequently the mutation scope's task owner, the original's allocating/closing task, and later owner-reader operations are the same tracked task, while `_canonical_await` and `_close_fixture` retain the existing failure/settlement policy.

## Exact initial preference and receipt boundary

Add a views-local accepted counterpart of `_stage_preference` whose route, assistant turn, commitments, receipt construction, `ValidatedAssistantOutput`, `VerifiedProviderResponseReceipt`, `OutputContext`, public `proposal_stager.stage` call, and returned proposal id remain field-for-field the legacy sequence.

Only replace the unsafe raw block with the already accepted custody-generic behavior embodied by `evidence._accepted_child_store_receipt(case.custody, receipt)` (reuse it directly; a generic rename is optional organization, not a new capability). That helper:

- proves observation before opening `owner_sync_connection`;
- checks foreign keys are initially on, commits before `PRAGMA foreign_keys=OFF`, and commits again before the explicit `BEGIN IMMEDIATE`;
- executes the same sixteen-column `provider_response_receipts` insert with the same receipt scalars and commits it;
- in an already-active `finally`, attempts rollback, restores and verifies `PRAGMA foreign_keys=ON`, closes the connection, makes cleanup/diagnostic failures sticky without replacing the primary, and requires terminal custody observation.

The public proposal-stage call occurs only after that helper returns, so the signed receipt is committed and its connection/native guard is released before public staging begins. This preserves the intentional historical orphan/provider-call omission and the original commit-before-stage meaning without pre-seeding a memory proposal or moving the insert into an ordinary UoW transaction.

## Selected-body routing

Keep a views-local accepted `_producer` with the same lazy one-time device/session ids, SQL, values, timestamps and namespace context. Its only change is to commit the two inserts through `owner_sync_connection(h.custody, commit=True)` and to return the already-owned factory/runtime identities; it must not expose an unowned engine as an allocation authority.

Keep `_stage_action_in_uow` byte-for-byte. Its accepted wrapper uses `owner_original(h.factory)`, retaining source issuance, provenance attachment, `stage_in_uow`, and commit in one original. Preserve explicit rollback/re-raise and assert committed/rolled-back terminal outcome/release. Do not split this transaction through `_accepted_action_attach` plus public stage.

For the five-kind definition, preserve the initial real child-memory proposal and the four real action stages, then replace only `_sealed` with `_accepted_action_sealed`. For the identity definition, replace only `_attach` with `_accepted_action_attach`, retain its separate public `action_proposals.stage`, then stage the real cancellation through the accepted single-original wrapper. All reader construction, token opening, public filters and the complete original assertion bodies remain unchanged.

The required oracles remain: exact five-kind set, pending states, timestamp/key/version ordering, unique handles, count impacts, signed risk/sensitivity/storage comparisons, assurance-derived step-up, cursor traversal/boundaries, changed-session rejection, every state/kind/risk and cross-filter rejection; and exact identity-create fields/current consent/365 days, two identity rows, and `approval.identity.enroll` versus `approval.identity.cancel`.

## Capability and batch classification

- **No major prerequisite:** pre-migration custody, issued installation records in their actual eligible state, bound authority, sole factory, canonical worker, original/sync ownership, receipt cleanup, and full finalization already exist; this route neither needs nor adds enrolled-fence reconciliation.
- **Small test-only composition batch:** one views-local accepted owner-memory harness/staging route plus narrow producer/original routing for two complete definitions. It registers only the authentic existing repository facades required by the reproduced graph and adds no application capability, schema, import-layer authority, retry, timeout, or cleanup policy.
- **If exact review finds a gap:** stop before implementation and isolate that specific primitive. Do not fall back to a parallel database fixture or broaden into HTTP/shared-runtime migration. Current source inspection identifies no such missing primitive.

Review method: shell source reads/searches/hashes followed by this Markdown-only patch. No Python, imports, static checks, native/test execution, Git operation, or source edit was performed.
