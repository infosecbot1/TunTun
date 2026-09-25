# Repository/coordinator/audit source review

2026-09-24. Reviewed the current `owner-lockout-dpop-coordinator-delta.md`,
`owner-lockout-dpop-repository-delta.md`, `owner-lockout-dpop-audit-delta.md`, the
three-case test proposal, and existing ordinary login/proof, lease, audit and
historical replacement readers. This is source review, not runtime verification.
No Python, imports, tests, lint, Git, network, installed/native operation or cleanup
was performed. Only this Markdown review was written.

## Verdict

No concrete implementation blocker found in the combined proposals. Apply the
coordinated audit reader with the writer; a receipt event UUID alone does not
establish durable audit production. The repository's 13-column projection correction
is already incorporated in its proposal and does not require a migration change.

The second genuine login is compatible with historical qualification. Its login
recorder authenticates the original terminal receipt and appends no pending evidence.
Its later proof reverse-maps the actual credential to that same run, permits absent
evidence only because its actual authentication time is at/after qualification, and
checks its own session, credential version/live state, token, canonical key, post-CAS
nonce and replay row. The immutable receipt getter reads the original winner's login
evidence and authenticates the original audit. It never looks up the original winner's
current live session or old replay row. Existing pending-session evidence also remains
usable after another session wins; its authentication time can predate qualification.

The session credential counter may advance through a later genuine login. Historical
replacement validation allows that advancement, while the actual request validator
still demands exact immutable replacement material, version 1, no revocation and a
valid latest-use timestamp. The historical challenge reconstruction authenticates the
original login snapshot and compares every consumed SQL column. It evaluates challenge
expiry at original authentication time, not at the new proof time.

Current proof checks remain separate from history. The ordinary verifier succeeds
before the real nonce/replay writes; the repository compares those exact stored effects
against its actual verifier result, actual proof key, next nonce hash and original
observation time. Terminal receipt observation does not bypass that path. Reusing an
already consumed proof still fails the ordinary nonce/replay checks before terminal
receipt handling.

The original proof time stays fixed through audit, receipt and run timestamping.
The transaction owner retains `verified_at`, `observed`, `final` and `terminal`;
transitive comparisons reject regression, and final/terminal checks preserve proof
freshness and session deadlines across coordinator, audit and repository awaits.
The coordinator has no hidden clock samples. The protected original is bound before
entry and stays under the positive lease until actual terminal close/outcome checking.
Precommit failure/cancellation therefore rolls back the nonce, replay, audit, receipt
and CAS together. A real commit followed by a lost reply retains the same primary
exception and committed terminal outcome, without a retry or automatic new observer.

## Two bounded genuine regressions

These extend the real producer fixture; neither requires fabricated positive
qualification rows or schema/trigger changes.

1. **Actual audit substitution rolls the proof writer back.** After genuine
   replacement and ordinary login, snapshot the complete SQL image. Wrap
   `AsyncAuditLedger.append` only when `action_code` is the qualification action.
   Build a valid strict `AuditDraft` with the same event UUID/time/payload commitment
   but a different valid `actor_pseudonym`, and call the real append with that draft.
   Retain the actual original and prove the altered actual SQL event exists in that
   original before returning. The real repository must reject with
   `owner_lockout_audit_link_mismatch`; it reconstructs the expected owner actor and
   reads the genuine altered event. Require exactly one rolled-back/released proof
   original and an identical complete post-failure SQL image, including audit,
   qualification, run, replay and nonce. This exercises an authenticated actual-row
   mismatch without dropping append-only triggers or mocking an audit read/result.

2. **Lost actual proof commit reply preserves first receipt.** Capture the real
   qualifier's result after its genuine authenticated readback. Wrap the existing
   `UnitOfWork.commit` exactly as the verified ordinary-login boundary test does:
   call the real commit and then raise one retained primary object only for this
   captured proof original's `_sync`. Assert the caller raises that identical
   object, exactly one proof original was allocated, it is committed/released, and
   no observer was allocated before those assertions. Explicitly read back through
   `load_in_uow`/`require_qualification_in_uow` in an accepted observation and prove
   receipt, audit, replay and nonce are durable. Then perform a second genuine login
   with a fresh key and increasing counter, sign a new ordinary proof and prove it
   returns the identical first receipt/event without another qualification audit.
   Replay of the first request must still deny; its consumed nonce is not an
   idempotency shortcut. Reuse existing custody helpers and normal close only.

The second test can advance beyond the original session's expiry before the new
login. That adds a direct oracle for historical independence: the winner's expired
session must not block its authenticated receipt from being observed by a new live
session. It must not extend any session or manually release/prune resources.

Relevant existing examples are
`tests/integration/storage/test_owner_lockout_login_boundaries.py`'s lost actual
commit-reply test and the initial DPoP proposal's `_prepared_login`, `_login`,
`_qualification_in_uow`, `_committed_qualification` and `_prove` helpers. The audit
substitution is a negative producer case; describe it as substitution rather than
claiming an on-disk tamper bypasses the append-only database trigger.
