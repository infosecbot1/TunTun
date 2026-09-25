# Task2: actual worker audit replay integration

DONE for the owned integration test; increment-wide gates remain root work.
One new file: tests/integration/privacy/test_post_response_audit_replay.py.
No production change. No commits/Git writes/live operations/new dependencies.

## Behavior verified

Private migrated SQLCipher, real AsyncUnitOfWorkFactory/AsyncAuditLedger,
PrivacyPostResponseJobRepository and PrivacyPostResponseWorker, genuine audit
adapter. Transport/budget are named synthetic other-effect ports and there are no
pending component acknowledgements. No physical stop/quiescence/budget claim.

1. One-shot failure injected only at audit worker marking, after actual audit
   commits. Actual transport/budget markers persist. Worker returns job pending;
   actual next claim gets different owner/higher fence; retry completes with the
   same single audit receipt/row and no remaining job.
2. Actual lease expiry/recover_stale/claim_next rejects old claimant marking;
   recovered worker replays the previously committed audit after other flags
   advance, completing with one stable row.
3. Persisted immutable turn mutation is rejected by direct genuine adapter and
   worker batch; job remains pending/audit unmarked and existing ledger untouched.
4. Actual pending row can be appended/replayed without adapter claiming/marking
   or changing any durable job/lease field.

Clock heartbeat sleeps on an event without changing wall time; lease expiry is
an explicit test clock advance. No timing sleep races. Repository subclass only
adds injected failure; all lease/storage operations delegate unchanged.

## Test evidence

Root97290 .venv/bin/pytest tests/integration/privacy/test_post_response_audit_replay.py
-q --tb=short:3failed1passed1inheritedwarning1.54s before Task1 production changes.
Expected missing append_privacy_once prevented creation/recovered worker replay;
direct row API raised AttributeError. This is interface RED. Original mutable
payload replay RED was root79664 and Task1's separate regression. Preliminary
immutable-mismatch pass was not accepted as worker proof before the API existed.

Before GREEN, corrected new test's latent has_outstanding_jobs(now) call and
added direct immutable-binding denial. Ruff reformatted its one long line.
No production validator/test expectation weakened.

Root63544 same pytest command after Task1 implementation:4passed1inherited
LangGraph pending-deprecation warning1.86s. Ruff check and format --check pass.
The four tests now reach the actual row adapter and demonstrate real durable
state/receipt outcomes. Warning unchanged, not suppressed.

Self-review: no copied source builder, no fabricated claim, no private production
test-only hook, no globally enabled privacy. Existing SQLCipher fixture reused.
New file frozen; exact hash is in task-2-v1-hashes.json. Root handles all terminal.
