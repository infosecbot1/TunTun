# Independent local-grant custody successor review

2026-09-24. **Accept the bounded successor source plan; no P1/P2 found.** This is approval of the five-case fixture/test recipe, not native execution, implementation, behavioral GREEN, inherited compatibility-fixture custody, or connected owner-lockout acceptance.

## Scope and evidence

Read the complete 364-line local-grant appendix, SHA-256 `66d3334954bc8ccee056e4dd1f1a0423abcabbf46ffd86dbef458b3a122b9b88`, and inspected actual local-auth producers/consumers, seed values, selected compatibility tests, partial migration composition, factory builder and the main additive-helper specification. Shared custody checkpoint `4854c23dd7a330d90b5ecdb72e4d11c29053003828aa7306dbf2dd49063f0e45` was independently reviewed in full by this reviewer immediately beforehand, with accepted source disposition `0cc934e4917258a9642a066569859062dcf4b0117b79485f088dba6d53c317e1`.

Actual source checkpoints rehashed:

- `tests/integration/identity/test_local_authentication.py`: `4e8786b87dcf29ca1c4cd27a3206a8243fdedfff73b5bef584b62e06a4720ae9`.
- `tests/identity_support.py`: `25188ec22ee00933bded5948a5e43dcdc91e073c6c75b38281b2325e86b30b97`.

No Python, imports, tests, lint, collection, Git, network, native operations or source/main-plan edits were performed. Only this Markdown review was written.

**Beforeimage limitation:** the author confirms the original appendix `360d841dee60edcf4c33bf05fc2cd0ac3cb15013cf6a72131085d1415b3690b6` was read but not retained in a readable artifact. This reviewer therefore does not claim an independent byte-diff against that unavailable 224-line original. The author reports the change is fixture/context routing and cleanup/outcome assertions only, with producers, five branches, clocks, SQL preservation columns, error strings and four compatibility selectors unchanged. The current complete logic was independently verified against actual source and the assigned original five-branch contract; that verification, not the author's success claim, supports the disposition.

## Partial schema and genuine producer checks

The new fixture exactly follows `tests/identity_support.py:3731–3770`: `FOUNDATION_0001_METADATA.create_all`, then 0002/0003/0004/0014/0015/0016 in that order. Its only lockout schema operation is the main plan's concrete `upgrade_identity_retirement_columns()`, which adds `authentication_grants.revoked_at` and `action_proposals.authority_retired_at` (main plan lines 127–129). It does not call full 0026, apply search 0025, stamp head, construct recovery evidence tables, or fabricate an alternative helper. Absence checks for WebAuthn challenges, lockout runs and search operations make this partial boundary explicit. Migration `op` bindings are scoped by `pytest.MonkeyPatch.context()` and restored even on error; all migration SQL uses the supplied real guarded connection.

`_lockout_local_seed_owner` preserves the actual `_seed_subject` owner branch's SQL and values, including owner generation/profile version 1 and current-owner row. It does not copy an engine or replace a factory. `build_test_task1_accounting_factory` creates the real factory and accounting guard; the container receives that exact factory/guard and returns the actual `LocalAuthenticationService`.

The five cases exercise these existing routes:

| Case | Real producer/control before retirement | Retired consumer |
| --- | --- | --- |
| `unused` | Actual confirmation challenge + `verify("CONFIRM")`; grant remains unconsumed | `consume_in_uow` |
| `consumed` | Same actual producer; actual successful consume and commit | `require_consumed_context_in_uow` |
| `consumed_expired` | Same consume; fixed clock advances 121 seconds and proves expiry | `require_consumed_context_in_uow` |
| `self_delete` | Existing offline/test bootstrap passkey secret, actual local passkey challenge/verification, successful consume and commit | `require_consumed_self_delete_context_after_revocation_in_uow` |
| `self_delete_expired` | Same local passkey/consume path; fixed clock proves expiry | Same narrow self-delete consumer |

These are actual local-service grant producers, not WebAuthn authentication or recovery-factor production. The explicit SQL retirement marker is correctly classified as a consumer test, not evidence that the replacement writer issued it. Self-delete binds the exact owner profile and expected version 1, then performs the existing deliberate test-only active→revoked/generation 1→2 transition. Actual `_require_revoked_self_delete_subject_generation` accepts that exact transition; it does not require the grant to remain unexpired. Thus both special cases reach the intended retirement-reader check rather than failing unrelated subject-authority preconditions.

The negative oracle remains exactly `^auth_grant_revoked$`; unused versus consumed/expired history cannot silently collapse to already-consumed/expired errors. Actual current `_load_grant` verifies binding integrity before returning but does not yet read the marker; the proposed guard belongs there. The signed binding JSON/key/MAC, original consumption time, issuance/expiry and subject-authority generation are compared before/after, and the marker must equal the deliberate retirement time. No context is manually minted and no consumption timestamp is rewritten. Existing ordinary unretired-history controls remain separate.

## Custody and failure semantics

- `new_owner_custody(path)` precedes engine creation and every native open. The accepted shared capture implementation therefore sees migration initialization failures, raw seed/read connections and later service originals before they can escape. The exact engine is registered before factory construction; constructor completion and factory identity are asserted.
- Every explicit async original uses `owner_original(factory)`. Positive consume commits genuinely; normal denial rolls back genuinely and asserts rolled-back outcome, complete exit and full release. If a body assertion or service call raises, shared same-task real exit/aclose preserves that primary; it does not use a bare rollback-finally that can replace it.
- All synchronous schema, owner seed, retirement and observation scopes use `owner_sync_connection`. Observers are gated on prior original/native/guard/wrapper/registry release. Raw SQLAlchemy disposal or factory close is not substituted for actual release evidence.
- High-level bootstrap/start/verify calls retain their real same-factory allocation paths and passive original registration. No proxy factory, fabricated transaction result, cross-task native recovery or second engine is introduced. The outer 180-second bound remains distinct from cooperative async cleanup; unresolved resources remain rooted instead of being unlinked.
- The in-body async context manager receives the exact setup/test-body exception and passes it to shared finalization. Cleanup-only failures still fail; incomplete original/factory shutdown prevents deletion and preserves primary/secondary diagnostics. The global shared root retains failed setup resources even before the factory exists.

## Compatibility and release boundary

Actual `migrated_sqlcipher_engine` is **plain `sqlite+pysqlite`**, despite its name: `_sqlite_engine` creates it and the fixture returns `AsyncEngineAdapter` without a finalizer (`identity_support.py:3800–3808`). It is not storage's qualified SQLCipher `migrated_database` fixture or an unconditional native-deleting finalizer. The four listed compatibility selectors use this inherited partial fixture and bare factory teardown. The successor changes neither their bodies nor that fixture and correctly makes no claim that shared native custody now covers them. Their rerun remains separately subject to ROOT's existing qualification/reconciliation authority.

The new private five-case fixture deliberately uses qualified SQLCipher so accepted shared custody applies, while retaining the same partial schema. This is not a silent full-head migration. Missing additive helper/columns or native/environment failure is a prerequisite/setup problem, not the expected consumer RED.

One conservative metadata sentence in the appendix still calls shared custody acceptance pending. ROOT has since accepted checkpoint `4854c23d` with review `0cc934e`; that stale sentence does not change executable behavior or justify runtime release. Actual shared-module staging/source verification remains ROOT-owned.

Finite scope remains **five new consumer cases plus four unchanged compatibility selectors**, with no expanded matrix. This source acceptance releases no other plan, production guard, native runtime, complete recovery writer or public recovery producer. ROOT must verify actual applied source matches this recipe and preserve the explicit partial-schema and legacy-custody distinctions in later evidence.
