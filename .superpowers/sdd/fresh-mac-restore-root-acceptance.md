# Fresh-Mac restore producer — ROOT acceptance
Accepted offline/source on 2026-09-24, after independent I1 correction review.
This accepts the bounded producer task, not full Phase 1, installed setup, or home
play readiness. HEAD remains f779ee813929fdcf142d4adc681d2704c83f3a09; no Git writes.

## Final independent evidence
- ROOT31 selected new-continuity/crash/production cases: session36583 terminal
  52f636, exit0, 10.19s.
- ROOT22 selected caller/replay/composition/dependency/managed/direct compatibility:
  session63723 terminal89e202, exit0, 5.12s.
- Total53 distinct selected cases (19 new +12 existing production/crash +8 caller
  +5 authenticated replay +4 composition/contracts +5 compatibility).
- ROOT Ruff8 29d387 and format-check8 837446 exit0.
- ROOT strict mypy4 session57744 terminal84fffb exit0, no issues.
- Exact final eight hashes273742 match worker v1 six unchanged hashes plus
  review-fix two hashes a8fa02; final manifest check2f71ff all eight OK.
- All worker and ROOT runtime handles terminal; ROOT owns runtime at acceptance.

Raw command/result objects: fresh-mac-restore-root-terminal.json.
Final exact hashes: fresh-mac-restore-final.sha256.
Source audit: fresh-mac-restore-root-source-audit.md.
Exact task delta: fresh-mac-restore-task-review.diff plus incremental
fresh-mac-restore-review-fix-review.diff; both generated against saved dispatch/v1
beforeimages, not this heavily dirty branch's HEAD diff.

## Review resolution and behavior
Independent Astra review-v2 is spec compliant and quality Approved, with no remaining
Critical/Important issue. ROOT read the original and v2 reports in full, the worker
report and actual RED/GREEN/final runtime evidence, final fixture bodies, adapter,
callers and composition seams. Reviewer source-only cannot-verify items are resolved
by ROOT runtime/hash/custody checks and prior accepted managed/direct/native records;
no accepted lifetime/helper implementation was changed by this producer task.

I1 identified abort inventory deletion skipping final recovery release. Actual RED3
0b310f proved skipped release and primary replacement. Final shared helper GREEN3
4dcf7a plus ROOT53 verifies independent cleanup attempts, exact-primary precedence,
activation pending-record-before-release ordering, and existing single-release
behavior. Fixture injects deletion failure before success and physically cleans up.

Producer initial real-publication RED2 316622/cbbc9d found missing permanent fence.
Unavailable/eligible source success, post-finalization error and actual task.cancel,
hostile diagnostics, local-scope constructor/close/dispose errors, exact-original
native quarantine, authenticated forged/foreign replay and all nine crash phases
now have concrete temporary evidence. Source/context/signer sentinels remain in place.
Public replay fences before authenticated cleanup; internal replay avoids recursive
locking. Complete imports are not destructively rolled back after closure failure.
Required neutral boundary is injected into both real compositions, with no unfenced
default, no adapter imports in service, and no new positive/setup authority.

## Retained limitations and next work
Minor M1: inherited LangChainPendingDeprecationWarning emitted by langgraph checkpoint
import in every pytest process. Not suppressed; track with dependency/whole-branch
review, not as a new restore regression. Whole-project gates have not been claimed.

The shared-factory/requested-database path-binding prerequisite remains a separately
confirmed source gap; its two-file task plan is prepared, not part of this acceptance.
Full startup decision table and positive preservation follow that prerequisite.
All standing Git/native/installed/network/robot/VPN/credential/setup holds and pending
major policy choices remain. Full Phase 1 goal stays active and unfinished.

