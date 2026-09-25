# Services-only accepted migration — independent source review

2026-09-25. Reviewed complete `revocation-services-only-migration-next.md` against the original target, real services/base builders, installation authority/scope constructors, accepted fixture branches, and custody observers/finalizer. **No blocking source/spec/quality finding.** This reviewer performed read-only shell/source inspection and Markdown edits only; no Python/import/runtime/native/Git execution or Python edits.

## Oracle preservation

The target remains `test_task1_identity_services_container_composes_without_provider_workers`. The test itself still invokes actual `build_task1_identity_services_container`, now with its required exact authority. All eight original predicates remain verbatim: non-None authentication, policy, consents, enrollments, and subject-revocation cascade; nonempty transactional handler mapping; absent `provider_calls` facade; and absent `revocation_worker` on the returned services container. The adjacent tests are neither changed nor substituted. One explicit indirect input value yields one existing case, not an expanded matrix.

The additional assertions are supported by actual API: the returned container exposes `uow_factory`; real authentication and installation scope expose factory identity checks; the scope stores `_installation_authority`; the factory initializes empty `_commit_signals` and open registration. The services-only path registers exactly the owner-lockout facade after constructing authentication and the actual integrity triple. Worker commit-signal registration belongs to full container composition, not this services-only path. No projected result or fake collaborator is used to make the original assertions pass.

## Exactly one existing observed factory

The new explicitly selected fixture branch runs after existing issued-install dispatch, engine observation and owner seeding, but before accounting factory construction. Its call to real `build_task1_sqlcipher_uow_factory` is the same inner base-construction call already used by `build_test_task1_accounting_factory`; early yield/return prevents the later accounting call. This chooses the sole factory's composition, not a second factory or alternate lifecycle.

Actual custody observation wraps `AsyncUnitOfWorkFactory.__init__`, not a particular builder name. It roots the receiver before executor/lock allocation for the exact observed engine, marks successful initialization, and rejects another factory. Existing `__call__`, SQLAlchemy connection, native capture, and disposal observers remain active. Every other fixture phase still reaches its original accounting/full-identity path; the default phase and teardown are unchanged.

The fixture constructs exact `ClosedEnrollmentAuthority(issued_install.layout, factory, execution_provenance="offline_fixture")`, asserts its factory identity, and yields original-free inputs. The real constructor stores and checks exact layout/factory/provenance; it does not acquire a lease or validate/issue qualified family authority. The target builder passes this same object into `InstallationOwnedMutationScope` and proves identity afterward. No mutation scope is entered, no enrolled fence/qualification is manufactured, and no successful family mutation is claimed.

## Native and cleanup boundary

The test remains synchronous and original-free, but is **not native-free**: `Task1CapabilityStage.from_uow_factory` calls the existing schema/revision readers on the same engine. Those context-managed SQL connections are covered by the already-installed custody observers. The proposed post-builder `require_owner_observation` checks actual terminal release instead of using a fabricated close flag. No new engine, database reopen, loop, factory, lifetime owner or manual cleanup appears.

The branch stays inside the existing fixture try/finally. `close_owner_custody` permits an empty original list, checks native observation, closes the exact rooted factory with real closed/quarantine/owner/lock postconditions, disposes the observed engine(s), and preserves unresolved custody on failure. No test-local close or recovery workaround is introduced. Whether the synchronous test and asynchronous accepted fixture complete correctly is a ROOT runtime-verification obligation, not established by this source review.

## Verification/accounting limits

Only the exact migrated node should be selected for native verification, using the existing accepted execution envelope. Whole legacy revocation-module execution, mutation/handler behavior, family qualification, and installed/home acceptance are outside this patch. The textual services-only builder call intentionally remains visible in the test: classify it as migrated accepted after successful verification, not as an eliminated call. No runtime success is asserted here.
