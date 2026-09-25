# Task4 closure adapter — authoring/static checkpoint

Owned only NEW `tests/integration/storage/test_action_approval_revocation_history.py`
and this note. No production/existing fixture edits, imports, collection, pytest,
SQL, Git/network/live operations. Task2 retains its mutable graph and SQL lane.
No behavioral RED/GREEN, real handler atomicity or component acceptance claimed.

## Exact API / fixtures

Root adopted the explicit minor constructor choice:
`SqlActionApprovalClosureWriter(*, evidence, commitments)`, using exact
ApprovalEvidenceRepository and ApprovalEvidenceCommitments. Its synchronous
`close_pending_actor_requests_in_tx(tx, *, household_id, actor_subject_id,
through_generation, closed_at)` matches the existing service-owned port.
The new adapter module is intentionally not implemented/imported during authoring.

Reuse the actual `test_owner_approval_evidence_producers.production` private
SQLCipher fixture and its real action staging/local provenance/signing helpers.
Its factory cleanup remains in the existing finally. `_seed_owner_authority`
creates the other household/session; `_insert_lifecycle_subject` creates a real
same-household adult actor. All request UUIDs/envelopes come from actual staging.
Generations are set on the actual profile BEFORE staging, so signed request and
retained source agree; no invented unsigned selection facts.

## Authored matrix (10 parameter-expanded cases)

- One mixed selection graph: older6/equal7 selected at7; newer8, actorless,
  same-household other actor, other household, format0, expired and executed
  excluded. The executed fixture uses actual receipt factory/repository plus
  mark_executed, not a fake provider outcome or nonexistent receipt reference.
  Canonical format0 is legal request deletion then marker update. Capture source
  scalars and all request bytes before closing; assert unchanged and exact signed
  closure set/cause/actor/time/commitment. Real current-generation admission still
  rejects the earlier generation despite retained status remaining pending.
- Threshold2**63 and2**80 each select a genuinely staged generation2**63-1 request.
  The adapter must not bind an overflowing integer or silently impose JS-safe
  limits. No stored schema/type widening is implied.
- Five selected format1 integrity cases: missing request, schema-valid bad MAC,
  real other request's signed envelope cross-linked under legal source FK,
  policy scalar drift, and selected generation drift6 vs signed7. No immutable
  trigger or FK is disabled: delete/reinsert is inside actual rollback-only UoW.
  Denial preserves source/request damaged bytes; finally rollback restores the
  exact original source/request/event snapshot regardless of SQL iteration order.
- Still-pending request with supplied closure time beyond request expiry is
  selected, not silently omitted by an unauthorized expires_at predicate.
- Earlier real stored decision followed by first closure and later closure retry:
  decision and first closure bytes unchanged, signed decision equality retained,
  source status pending and original request bytes intact. The decision's synthetic
  grant/claim IDs are explicitly storage fixtures, NOT real semantic acceptance.

Correction during source inspection: a committed UoW is terminal, so committed
setup uses normal async-context cleanup, not a second rollback after commit.
All corruption/closure observation scopes instead unconditionally rollback in
finally, with post-exit snapshot comparisons. No logical-BEGIN-only fixture.

## Exact later production / fixture edits (not authorized here)

1. NEW `adapters/sqlcipher/approval_action_history.py`: adapter above. Select only
   household+actor, pending, format1, generation<=threshold; authenticate each full
   request via existing synchronous repository API, bind selected fields, derive
   owning commitment and call put_closure_in_tx with subject_revoked/actorNone.
   No arbitrary row cap, new scan, authority read, transaction or retention change.
2. `services/auth/local.py:195–216`: required closure-port constructor; exact
   UUID/UTC/positive-int validation (bool rejected, no upper cap), reason unused.
   One run_sync callback invokes existing `_revoke_local_auth_authorities` then
   closure writer on SAME tx. No adapter import into the service.
3. `bootstrap/container.py:3938`: replace zero-argument mapping construction with
   real separately composed stateless writer/repository/commitments using exact
   `keys.action_parameters`. Identity composition precedes action runtime; no
   later-runtime extraction or new factory.
4. `tests/unit/identity/test_subject_revocation.py:321`: strict explicit closure
   recorder, exact arguments/same tx, update-before-close order and single callback;
   invalid UUID/UTC/int gates and >2**63 threshold, failure propagation. Retain
   existing SQL assertions; no permissive/default authority dependency.
5. `tests/integration/storage/test_production_owner_passkeys.py:791`: real writer
   injection for existing revocation fixture and the connected rollback extension
   below. These are the two direct existing handler fixtures found by symbol search.

## Concrete real authority rollback witness for later Task4

Extend `test_subject_revocation_closes_webauthn_credentials_challenges_and_proofs`
(:674+) in its owned module. Existing helpers seed actual P256 credential, current
owner, signed grant/unconsumed state, admin session, WebAuthn step-up/login
challenges, session authority and loopback proof. `_seed_admin_session_and_grant`
(:339+) creates a verified authentication challenge; add a separate legal OPEN
authentication challenge (and an active local auth credential if absent) so those
two UPDATE branches are genuinely exercised rather than asserted on empty sets.

Compose real action staging on the same factory/keys, create a format1 pending
request for that owner/generation, and inject the actual closure adapter into
the real handler. Within the caller-owned UoW, make its selected request malformed
(legal delete/reinsert of bad MAC or missing request). Snapshot all credential,
challenge, grant, session/proof, source/request/event rows before damage. Call the
handler and require actual evidence rejection. Inspect same transaction before
rollback to prove local auth and WebAuthn revocation writes ran BEFORE closure
failure; then finally rollback and compare all exact original snapshots. Keep
the existing successful committed handler test to prove success still revokes.
Do not substitute an always-failing fake closure for this actual storage-failure
witness, invent unreachable retained-event-without-request FK state, or claim
post-rollback counts alone prove execution order. Any SQL listener must be removed
in finally; factory close remains failure-safe. Current admission regressions
remain required separately after successful authority revocation.

## Static evidence / freeze

Exact commands, only the new test:

```sh
.venv/bin/ruff format tests/integration/storage/test_action_approval_revocation_history.py
.venv/bin/ruff check tests/integration/storage/test_action_approval_revocation_history.py
.venv/bin/ruff format --check tests/integration/storage/test_action_approval_revocation_history.py
shasum -a 256 tests/integration/storage/test_action_approval_revocation_history.py
```

Initial fd5133 exit0: `1 file reformatted`; `All checks passed!`.
Final783e0b exit0: `1 file left unchanged`; `All checks passed!`;
`1 file already formatted`.
Test SHA256 `f60d536a4229776b35c1521f57f1a8e01f5ddf0bbeb4b2974d710518fcc2efc1`.
All inspection/static calls terminal; no nested or session handles. Test frozen.
No concrete API/schema conflict found by source inspection. First execution still
must distinguish fixture errors from actual callable RED after source release.
