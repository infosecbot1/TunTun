# Privacy worker audit replay

2026-09-21. Internal prerequisite to complete Phase 1 privacy runtime integration,
under the owner's preapproved small-change authority. This does not replace the
remaining real budget/transport quiescence and global reconciliation work.

## Evidence and outcome

The worker calls `append_privacy_once(job, idempotency_key=...)`, but the genuine
adapter only exposes `append_privacy_audit(claim)`. Its audit payload also commits
mutable transport/budget flags and receipt IDs. Root diagnostic79664 reproduced
`PermissionError: privacy_audit_receipt_binding` after a real SQLCipher audit commit
followed by advancing those flags. Baseline40807 passed63 existing tests: the
existing replay test uses the same claim twice and misses the changed-row case.

Provide the actual worker row API and make new audit records describe immutable
accepted activation facts. Retrying after downstream commit but before the
worker marker must recover the same audit receipt, even after other effects and
lease metadata advance. Only the worker/repository owns claims and job marking.

## Alternatives

1. Remove body checks: rejected; accepts collisions or altered immutable facts.
2. Run audit last: insufficient; a worker marker can still fail after audit commit,
   and ordering alone does not establish a stable input or truthful event meaning.
3. Immutable versioned request event plus exact legacy snapshot verification:
   selected. No schema migration, stored history rewrite or new dependency.

## Canonical new behavior

- Add `append_privacy_once(job: PrivacyPostResponseJobRow, *, idempotency_key: str)
  -> PrivacyPostResponseEffectReceipt`. Require exact row type and exact derived
  `privacy_effect_idempotency_key(job.job_id, "audit")` before opening a UoW.
- Preserve `append_privacy_audit(exact_claim)` as a compatibility delegate to the
  row API. It must not construct/claim/renew a lease or mark/complete a job.
- New payload purpose is `privacy.audit.payload.v2`; schema is
  `tuntun.privacy-audit-payload.v2`; action is
  `privacy.post_response.request_recorded`. Retain deterministic event ID,
  privacy-shield actor, job correlation, response receipt outcome and recovery
  reason. Payload includes job/activation receipt IDs, canonical decimal string
  authority generation, source/turn, response state/local-close/edge facts,
  original missing acknowledgements, original recovery state and job.created_at.
  It excludes transport/budget/audit progress, effect IDs, lease/fence/attempt,
  state/completed_at/last_error. A request record is not a cleanup-success claim.
- Continue using the stored receipt's original occurred_at for replay. Marker
  and ledger append remain one transaction; exact marker parsing and full stored
  receipt/body equality remain. No success cache or arbitrary-body acceptance.
- Retention view recognizes the new action alongside the old one, without
  projecting either to a broader claim or exposing private payload content.

## Existing v1 records

Do not rewrite/delete the v1 marker or ledger entry, or create a second event.
Verify the old canonical body against its original exact v1 contract/purpose and
the current immutable activation facts. Each old transport/budget effect snapshot
can only have been `(False, None)` or the current `(True, exact_current_UUID)`.
Enumerate the Cartesian product of those choices: at most four full expected
canonical bodies. Accept only byte-exact equality with one candidate, using the
stored receipt's occurred_at. A current false effect cannot admit a historical
true effect; a current true receipt cannot admit any other UUID. Validate exact
boolean and UUID/None flag pairs before deriving legacy candidates. V1 cannot
encode generations outside RFC8785's safe integer domain; skip impossible v1
candidates, not the new full-range path. Unknown formats, changed immutable facts,
foreign job/body/marker, regressed flags, changed receipt IDs or corrupted ledger
bindings still reject. This is bounded reconstruction of monotonic snapshots,
not ignoring the old mutable commitment.

V1 validation binds only fields present in the original v1 payload. It never
committed job.created_at, so replay cannot retroactively authenticate that field;
v2 adds that binding for new records. This limitation does not relax any prior
committed field or grant authority to the audit record.

## Verification

Unit tests use real private SQLCipher and AsyncAuditLedger. Reproduce changed-row
retry before repair; test the row API and exact-key rejection before I/O; new
immutable replay across clock/lease/effect changes; all four independently seeded
v1 combinations with forward progress; rejection of reverse progress, different
true-effect UUIDs, immutable mutation, malformed pairs and corrupt/missing rows.
Seed legacy records with a test-only frozen v1 payload builder, not the new
production generator. Exercise high native generation values in v2.

An integration test connects the genuine adapter to the real worker and SQLCipher
job repository. Inject a one-shot audit worker-marker failure after the audit
commits; actual transport/budget markers advance; reclaim with a new fence; retry
must complete with one ledger row and stable audit receipt. A separate stale-lease
case proves old claims cannot mark and recovered claims replay successfully.
Transport/budget/component ports in this fixture are explicitly synthetic: no
quiescence, physical stop or production budget completion claim follows.

## Scope and constraints

No production runtime enablement/default changes, budget adapter modification,
global recovery API, response-path persistence, owner-read acceptance or installed
commissioning in this prerequisite. Follow-up must implement actual scoped
operation drains and all-open budget reconciliation; unsupported production scope
is not deemed finished. See privacy-quiescence-owner-trace.md for the concrete gaps.

No Git writes, installs/downloads/new dependencies, network/listeners/browser/SSH/
VPN/Reachy/providers/recording/installed DB/Keychain/credentials. Existing tools,
private synthetic fixtures and apply_patch only. Preserve366prior dirty paths via
privacy-worker-effects baseline. No changes outside assigned files without root
coordination. All work uncommitted; full Phase1 remains active.

## Acceptance

- [x] Actual row API and immutable/legacy replay independently reviewed.
- [x] Real worker/repository commit-before-marker and lease-recovery tests pass.
- [x] Combined covering/static gates and preservation accepted; remaining scope recorded.
