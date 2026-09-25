# Owner approval action-event Task4 — authored fixture review

## Review boundary

Reviewed the complete Task4 release brief, controlling Task4/constraint sections,
root-adjudication-v2 section 4, the author note, and the complete new-file review
packet. The frozen artifacts match the supplied hashes:

```text
f60d536a4229776b35c1521f57f1a8e01f5ddf0bbeb4b2974d710518fcc2efc1  tests/integration/storage/test_action_approval_revocation_history.py
949c5b0a5e4b6c6ae1c9a1e88591fdf87cf6adb1a4df99f70bf037194e47dd44  .superpowers/sdd/owner-approval-action-event-task4-authored-review.diff
```

Named-risk source tracing was limited to the actual action staging/proposal rows,
approval evidence repository, event-slot behavior, subject fixture, current
revocation handler, constructor inventory, and SQL schema constraints. I did not
import or collect the new test, run pytest/SQL, or edit source/tests. Task3's mutable
scope/import graph and sole SQL lane were not touched.

## Verdicts

- **Spec compliance: Approved for authored-fixture readiness, conditional on the
  required later callable RED/GREEN and handler/composition gates.** The ten
  parameter-expanded cases cover the complete requested selector matrix and use
  the adopted unrestricted positive-integer threshold domain.
- **Task quality: Approved.** The fixtures use actual staged/signed request rows,
  preserve constraints, own rollback cleanup, and distinguish a storage-slot
  fixture from semantic action acceptance. I found no Critical, Important, or
  Minor issue in the frozen authored test.

This is not Task4 runtime acceptance and does not approve the not-yet-written
adapter, handler injection, production composition, or connected rollback witness.

## Evidence for the verdict

### Exact ten-case matrix and real selection identities

The authored matrix expands to ten cases: one mixed selection graph, two huge
thresholds, five selected-row integrity corruptions, one elapsed-but-pending row,
and one decision/first-closure preservation case.

- `_stage` changes a real subject generation before calling the actual provenance
  source and production proposal staging, then opens the actually stored signed
  request and checks its proposal ID/generation
  (`test_action_approval_revocation_history.py:46-65`). UUIDs used for selector
  identity are therefore actual inserted proposal/request IDs, not guessed IDs.
- The mixed graph genuinely stages generation 6 and 7 inclusions and generation 8,
  actorless, other-actor, other-household, format-0, expired, and executed
  exclusions (`:111-181`). The other actor is a real same-household active subject;
  the other household/actor/session are inserted by the real owner-authority
  helper. The executed exclusion uses the production receipt factory/repository and
  proposal transition rather than an orphan receipt ID (`:147-151`).
- Source/status scalars and all request bytes are captured immediately before the
  closure call and required unchanged afterward (`:152-178`). Only generation 6
  and 7 receive closures. Every opened closure has the fixed cause, null actor,
  exact supplied time, and commitment derived from its own signed request. The
  source remains pending, while actual current-generation admission still rejects
  the now-stale generation (`:166-180`).

The underlying production proposal admission reads the exact active profile's
authority generation and persists it with the proposal. Actorless staging returns
`None` for both subject and generation. There is no fixture-only unsigned selector
fact replacing this path.

### Unrestricted positive threshold

- The two threshold cases stage a genuinely signed generation `2**63 - 1` request,
  then call the future adapter with `2**63` and `2**80`
  (`:184-202`). Both are exact positive Python integers outside or at the SQLite
  bind boundary; the expected closure must still reference the actual request.
- This correctly forces the implementation to omit/clamp only the SQL predicate in
  a semantically equivalent way. It does not narrow the service domain to JSON-safe
  integers or widen stored SQLite generations.

### Authenticated corruption and rollback oracle

- The five corruptions are schema-realizable: missing selected request, bad MAC,
  another real request's envelope cross-linked under the selected request's legal
  FK, retained policy scalar drift, and retained generation drift
  (`:205-259`). No FK or immutable trigger is disabled.
- Both candidate requests are real staged format-1 rows. The damaged snapshot is
  captured before invoking the writer. Denial must preserve the damaged source and
  request bytes inside the transaction; no assumption is made about SQL iteration
  order or whether a preceding valid row temporarily received a closure
  (`:246-256`). The unconditional rollback then restores the entire original
  source/request/event snapshot exactly (`:257-259`). This is the correct oracle
  for an all-or-nothing caller-owned transaction.
- The accepted repository's synchronous request reader already authenticates the
  sealed request and matches it to source scalars. Its closure writer preserves the
  first immutable slot and verifies prior event/request binding, so the proposed
  adapter can implement the fixture without a new read or transaction boundary.

### Retention, expiry, and first-slot behavior

- A still-pending format-1 request is closed even when the supplied closure time is
  after request expiry (`:262-278`). This prevents an unauthorized `expires_at`
  selector predicate while proving status remains pending.
- The preservation case stores a real HMAC-authenticated decision event tied to the
  actual staged request/proposal, then calls closure twice in the same owned UoW
  (`:281-324`). It requires exact decision equality/bytes, exact request bytes,
  pending source status, and byte-identical state after the second closure. The
  random grant/claim UUIDs are explicitly only fields of this storage-slot fixture;
  they are not used to claim current authority, real acceptance, selection, or a
  provider result. No FK is bypassed. Actual semantic accepted-action evidence is a
  separate already-covered Task2 boundary.

### Cleanup and future implementation feasibility

- Every observational/corruption scope rolls back in `finally`, and every test
  compares the committed store to its exact pre-scope snapshot. The shared
  production fixture closes its factory in its own `finally`. Committed staging
  setup is not followed by an invalid second rollback.
- Current `ActionAuthoritySubjectRevocationHandler` uses one `run_sync` around
  `_revoke_local_auth_authorities`; the helper updates WebAuthn authorities,
  credentials, open challenges, unconsumed grants, and admin sessions in the
  supplied transaction. It can be extended to invoke the closure port immediately
  afterward in that same callback without changing transaction ownership.
- The current constructor inventory is exactly one production mapping and two
  direct fixtures, matching the release brief. The future port annotation must use
  a `TYPE_CHECKING`-only import in `auth.local`; the documented runtime import cycle
  is real, while postponed annotations allow this narrow solution without moving
  authority or commitment implementations.

## Findings

No Critical, Important, or Minor authored-fixture findings.

## Cannot verify in this authored-only review

- The adapter module does not yet exist and the test intentionally has not been
  imported, collected, or executed. Its first authorized run must distinguish a
  genuine callable RED from import, fixture, constructor, or schema errors.
- The future adapter still must validate exact UUID/UTC/exact-positive-int inputs
  before SQL; implement overflow-safe threshold selection; authenticate every
  selected request; and avoid row caps, private bodies, status mutation, or commits.
- The future handler/unit/composition work must prove one worker callback,
  revoke-before-close order, mandatory dependency, failure propagation, and input
  denial before mutation. Source inspection alone does not prove those changes.
- The connected production-passkey test must still demonstrate, using a real
  malformed selected request, that closure failure rolls back credentials,
  challenges, grants, sessions, WebAuthn/session proof state, and evidence together.
  This standalone selector module is not a substitute for that witness.
- Task3 currently owns mutable scope-related source. This review does not evaluate
  or accept that work, the full four-task increment, any public GET/UI behavior, or
  real-system operation.
