# Privacy Worker Audit Replay Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development. User preapproves small internal changes and prohibits Git writes.

**Goal:** Make the real privacy worker audit effect replay safely after its durable
audit commit and before the worker's independently fenced effect marker.

**Architecture:** The genuine adapter consumes the worker's job-row/key interface.
New events commit immutable activation facts; bounded full-body verification
preserves existing v1 records. The repository remains the only lease/marker owner.

**Tech Stack:** Existing Python/SQLCipher/AsyncAuditLedger/pytest/Ruff/mypy only.

## Global Constraints

- Follow `../specs/2026-09-21-privacy-worker-audit-replay-design.md` exactly.
- Preserve exact receipt/body validation, atomic audit+marker writes and old history.
- No forged claims, new lease owner, success cache or cleanup-success assertion.
- No production enablement, budget/quiescence/global or response-path changes.
- Real worker integration uses synthetic other effects and proves audit only.
- No Git writes, installs/downloads/new dependencies or live-system operations.
- Apply_patch only; preserve366prior dirty paths using privacy-worker-effects baseline.

### Task 1: Genuine row API, immutable events and legacy replay

**Owner:** fresh implementer. Root owns Task2; do not edit its file.

**Files:**
- Modify `apps/core/src/tuntun_core/services/audit/privacy_receipts.py`.
- Modify `apps/core/src/tuntun_core/services/audit/retention_view.py`.
- Modify `tests/unit/audit/test_privacy_receipts.py`.
- Modify `tests/integration/test_usage_view.py` only for new action retention coverage.

**Interfaces:** Produce
`PrivacyAuditReceiptAdapter.append_privacy_once(job: PrivacyPostResponseJobRow,
*, idempotency_key: str) -> PrivacyPostResponseEffectReceipt`.
Compatibility `append_privacy_audit(exact_claim)` delegates to it with the derived
key. New payload/domain/action and strict legacy acceptance follow the spec.
No worker module changes are necessary for its existing job callback.

- [x] Add changed-row RED regression before production edits:

```python
first = await adapter.append_privacy_audit(initial_claim)
replayed = await adapter.append_privacy_audit(advanced_claim)
assert replayed == first
```

  Use dataclasses.replace for one job's transport/budget flags+IDs, not changed
  immutable facts; assert one ledger row. Run the focused test and record the
  expected existing `privacy_audit_receipt_binding` failure.
- [x] Add exact job/key boundary tests, immutable-field denial tests, high-generation
  v2 tests and independently seeded v1 snapshot matrix. Invalid key/type must
  reject before UoW. Include absent/corrupt marker row/body and flag/ID regression.
- [x] Implement row entry and new immutable draft; reuse existing UoW marker path:

```python
if type(job) is not PrivacyPostResponseJobRow:
    raise TypeError("privacy post-response job row must be exact")
expected_key = privacy_effect_idempotency_key(job.job_id, "audit")
if type(idempotency_key) is not str or idempotency_key != expected_key:
    raise ValueError("privacy_audit_idempotency_key")
```

  New private payload generation uses string generation and excludes mutable
  effect/lease fields. On replay verify exact v2 body first, then at most4 exact
  legacy bodies from current-or-not-yet-complete flag/ID pairs. Do not mutate the
  job or construct a claim. Use existing constant-time body comparison and retain
  original receipt timestamp. Keep old payload purpose/schema/action only in a
  narrowly named legacy builder; skip legacy if generation was unrepresentable.
- [x] Add new action to retention allowlist and a regression that it remains
  available/unmodified while private payload content stays excluded.
- [x] Run `.venv/bin/pytest tests/unit/audit/test_privacy_receipts.py tests/integration/test_usage_view.py -q --tb=short`;
  run Ruff check/format on4 files and strict mypy on2source files. Report inherited
  warnings rather than suppressing them.
- [x] Write `.superpowers/sdd/privacy-worker-effects-task-1-report.md` with exact
  RED/GREEN commands/output, hashes, self-review and limits; freeze edits for review.

### Task 2: Real worker/repository replay integration and acceptance

**Owner:** root, test preparation parallel with Task1. No Task1 file edits.

**Files:** Create `tests/integration/privacy/test_post_response_audit_replay.py`.
Consume existing real PrivacyPostResponseJobRepository, AsyncAuditLedger,
PrivacyPostResponseWorker and Task1 adapter. Use private migrated SQLCipher.

- [x] Write actual worker integration before Task1 implementation; capture failure
  of the missing row API separately from the known replay RED. Persist/claim real
  job; synthetic other effect ports return exact job-scoped receipts. Repository
  subclass delegates all actual operations and injects one audit marker failure:

```python
if receipt.effect_name == "audit" and self.fail_audit_marker:
    self.fail_audit_marker = False
    raise RuntimeError("injected_audit_marker_failure")
return await super().mark_effect_once(claim, receipt, now)
```

  First worker processing must leave the real job pending with transport/budget
  marked and audit unmarked, but1ledger row. Real claim_next then advances fence;
  second processing completes; audit marker points to original ledger receipt.
- [x] Add real stale-lease recovery: commit downstream audit for an actual claim,
  advance the test clock past deadline, recover/claim through repository, reject
  old marking, process new claim and prove one stable audit row. Use event-gated
  clock sleeps for worker heartbeat; no arbitrary wait to induce the race.
- [x] Verify immutable mismatch keeps audit incomplete and no duplicate ledger
  append. Verify no adapter-owned lease operation is needed for direct row replay.
- [x] Run new integration plus unit audit, job repository, worker supervisor,
  SQL audit/view and security privacy suites; Ruff/format newfile and allTask1files,
  strict mypy source. Independent component/final reviews, unique diff packets.
- [x] Preserve baseline/HEAD/index and freeze hashes; record source/offline
  acceptance without claiming global budget/quiescence, privacy GET or home ready.
