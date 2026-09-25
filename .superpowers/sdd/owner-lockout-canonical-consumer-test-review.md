# Independent canonical-consumer appendix review

2026-09-24. Source-only; no Python/imports, tests, native operations, Git or network. ROOT retains implementation/runtime authority.

Reviewed the complete 582-line appendix, SHA-256 `74133a85c4fabfb6b14fba9bdbacd529dd7b06703df29481f38249a52b3ec84c`, against frozen main plan `a7e728f05258bc6acd72e1dfbde9088e5c4732a5cf3aca70c87b91980f85c5da` and the actual passkey service, DPoP verifier, challenge repository, lower grant consumers, local consumed-grant API, genuine-crypto helpers, credential fixture and whole-database snapshot helper.

## Verdict

**Hold for one P1 custody gap inherited through the reused fixture helpers.** The four consumer cases otherwise match current interfaces and the intended connected contract. No additional P1/P2 consumer/setup/oracle defect was found. This is not approval to execute against today's incomplete transaction schema/source, or acceptance of the connected lockout feature.

## P1 — A completed child is mistaken for released original custody

Appendix lines 93–105 invoke the main plan's `_tracked_worker`/`_settle_worker`. The latter (main lines 4377–4393) removes any completed worker after retrieving its exception, regardless of whether that worker's original UoW completed native release. `_close_fixture` (main lines 4402 onward) checks only unfinished workers, then calls factory close, disposes the engine and unlinks storage. Its asserted protection does not cover a completed task whose original remains unresolved.

The new `_canonical_sql` at appendix lines 108–119 allocates via bare `async with factory()` and asserts original outcome/release only after normal context exit. Setup also adds direct UoWs and genuine service calls, each potentially allocating several originals. No added code registers each original before entry or guarantees owning-task recovery if entry/exit/release raises.

This matters on the actual implementation: `AsyncUnitOfWork._release_terminal_ownership` (`async_unit_of_work.py:278–304`) can fail after releasing the writer lock but before setting full release. A child then finishes exceptionally; `_settle_worker` removes it, and factory shutdown can succeed because the lock is free. The fixture may delete its DB despite the original remaining nonterminal. For failures that retain the lock, factory close can instead fail or wait; neither case establishes the required exact-original custody. Task completion and `factory.aclose()` are not substitutes for that proof.

### Bounded closure

Provide complete test-custody amendments, either to the shared main support seam with explicit ownership or as a compatible appendix integration, before this appendix is accepted:

- Retain every actual original allocated by the added setup, real service calls, finish/read and lower-consumer work before entry; preserve the exact factory and worker relationship. Do not replace the real service/factory graph or invent transaction outcomes.
- Complete bounded recovery in the original owning task where possible, preserving the original operation failure as primary and cleanup failures as secondary. If unresolved, retain the exact originals/resources and recovery ownership; do not remove custody merely because the task is done.
- Gate subsequent SQL observers and fixture disposal/deletion on actual full terminal release for all relevant originals plus completed factory shutdown. A lock released before terminal release must remain a refusal state. Preserve unresolved resources under timeout/cancellation.
- Keep this finite four-case consumer suite. No broad new feature matrix, weakened denial oracle, synthetic authority substitution or production cleanup-policy change is requested.

This is the same class of problem identified independently in the retention appendix, but here it is the main shared `_settle_worker`/`_close_fixture` seam rather than the storage conftest's unconditional finalizer. It requires a source correction, not a promise to reconcile after the child process reports failure.

## Consumer and oracle checks that pass source review

- The opt-in fixture changes only the selected localhost old credential's COSE public key/user handle to real compatible values. Its ID bytes match `_assertion`; RP/origin and initial sign count match the existing helpers. All added authority is created before `clock.advance(1)` and before the reservation snapshot. Other fixture phases remain unchanged.
- The old successful login uses real options, real signed WebAuthn assertion verification and real session/proof insertion. The subsequent DPoP traverses `verify_once`, nonce rotation, canonical authority linkage and commit. DER signature encoding in `_canonical_old_dpop` is valid for the current verifier: its `_ecdsa_der_signature` explicitly accepts non-64-byte DER signatures. This is not browser-wire or replacement-login qualification evidence, and the appendix correctly says so.
- The pending subject-null login challenge is genuinely issued by the existing service; its signed response is independently verified before retirement against current sign count 1. The final public negative reaches the real challenge lookup, whose exact error is `webauthn_challenge_not_open`. Consumed historical challenge bytes/time remain separately checked.
- Pending registration uses a genuine pre-retirement session/context, an actual local passkey grant, the real options API, authenticated stored binding, and valid `fmt=none` registration material checked by the real verifier. Existing registration options genuinely consume its grant. The final negative's challenge lookup precedes the later session/credential-write checks, so the expected exact challenge error is source-correct. It checks both reserved ID and credential hash for absence.
- The two grant cases use actual local passkey authentication, accurately distinguished from canonical WebAuthn assertion. Positive controls call both exact lower helpers; the unused consume is rolled back and the consumed control is committed. After retirement, both helpers are called directly and must return `auth_grant_revoked`, so an earlier retired-session check cannot mask a missing grant guard. Preserving consumed time and adding only revoked time matches main Task 2. The test does not claim concurrent CAS-race evidence.
- The exact rate-table delta is justified: two original challenge options, old-login options, its assertion, and pending-registration options total five admissions; DPoP has none. The fixture advances one second, within the unchanged rate window. Each public negative commits exactly one additional admission before challenge lookup. `_snapshot_in_uow` includes all non-internal tables with stable row order, and the rate schema's four columns match the tuple oracle. All other table bytes must remain equal.
- Counts and empty login-evidence/qualification assertions keep these cases limited to one replacement/receipt/epoch advance. Real pre-reservation login does not fabricate replacement qualification. The four expanded nodes are two public negatives plus unused/consumed independent-grant cases.

## Remaining boundary

Once the custody correction and coherent main migration/readers/writer are independently adopted, these four cases are a sound finite acceptance seam. They do not complete the larger retirement/preservation matrix, Task 4 producers, replacement login/first DPoP, family writers, public recovery entrypoint, native presence or installed operation.
