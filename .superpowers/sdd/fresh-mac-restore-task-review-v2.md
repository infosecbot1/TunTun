### Spec Compliance

- ✅ Spec compliant for the combined original task delta and incremental I1 correction. I1 is resolved: `StagedRestore.abort()` now captures an existing body primary and always invokes independent inventory/recovery cleanup before reraising that exact primary or the first cleanup failure (`apps/core/src/tuntun_core/services/data_lifecycle/recovery.py:1523`, `:1540`). This completes the original plan's final-release requirement without adding retry, admission, pending-import, or quarantine policy.
- ✅ Activation's previous cleanup behavior is preserved by extracting its existing loop into `_finish_cleanup`: inventory deletion remains first, a new cleanup primary after a completed import triggers best-effort pending recording before subsequent release, and later failures remain secondary (`apps/core/src/tuntun_core/services/data_lifecycle/recovery.py:1506`, `:1543`, `:1550`). Its existing classification/body handling and no-success-on-cleanup-error behavior remain intact.
- ✅ Existing closed/single-release behavior remains intact. A closed abort skips rollback but still attempts inventory cleanup; `_release_recovery_lock` retains its unchanged `_closed` guard and sets `_closed` before calling the lease release (`apps/core/src/tuntun_core/services/data_lifecycle/recovery.py:1526`, `:1559`). The fix does not release retained installation ownership or dispose a quarantined factory.
- ✅ The incremental packet changes only the two authorized files, with a narrow shared cleanup helper and the requested focused regression (`.superpowers/sdd/fresh-mac-restore-review-fix-review.diff:4`, `:114`). The original integration review's other source conclusions remain applicable; this verdict supersedes its Needs fixes assessment.
- ⚠️ Cannot independently verify historical RED ordering, reported runtime/statics results, final hash provenance, or runtime custody from this source-only review. ROOT owns those checks. The appended implementation claims were not treated as proof of behavior (`.superpowers/sdd/fresh-mac-restore-task-report.md:69`). No tests, linters, Python, native/runtime operations, network operations, or Git commands were run for this review.

### Strengths

- `_finish_cleanup` removes duplicated cleanup policy while preserving the activation-specific completed-import flag. Abort explicitly passes `False`, so its cleanup failures do not introduce pending-import behavior (`apps/core/src/tuntun_core/services/data_lifecycle/recovery.py:1536`, `:1540`). The helper catches each cleanup separately and uses the already reviewed guarded diagnostic function for secondary errors (`:1547`).
- The three-case regression injects inventory failure before deletion, exercises both-cleanup failure and earlier-body-primary precedence, and uses hostile exception notes. It verifies exact primary identity, release order, actual lock reacquisition while the staged object remains referenced, intact unpublished state, actual staged-secret rollback, and the existing rolled-back status (`tests/integration/data_lifecycle/test_fresh_mac_restore_continuity.py:674`).
- The regression checks a subsequent closed abort does not release twice and physically cleans the fixture in `finally`, including on the defective baseline. Its release-error injection delegates the physical release before raising the secondary error, avoiding an intentional fixture lease leak (`tests/integration/data_lifecycle/test_fresh_mac_restore_continuity.py:697`, `:724`, `:730`).

### Issues

#### Critical (Must Fix)

- None found in the combined reviewed source delta.

#### Important (Should Fix)

- None remaining. Original **I1 is resolved** by independent cleanup attempts in the shared helper, with a meaningful regression covering the failing path and primary precedence (`apps/core/src/tuntun_core/services/data_lifecycle/recovery.py:1540`; `tests/integration/data_lifecycle/test_fresh_mac_restore_continuity.py:674`).

#### Minor (Nice to Have)

- **M1 retained — Reported test output is not pristine.** `.superpowers/sdd/fresh-mac-restore-task-report.md:50` reports inherited `LangChainPendingDeprecationWarning` noise; the appended fix report continues to track it. This is not a restore regression and is not a blocker for this task. Retain its provenance and address the owning dependency/test configuration separately, without broad suppression of unexpected warnings.

### Source Checks

- Read the I1 fix brief, appended implementation report, and complete exact two-path incremental packet once (`.superpowers/sdd/fresh-mac-restore-review-fix-brief.md:1`; `.superpowers/sdd/fresh-mac-restore-task-report.md:69`; `.superpowers/sdd/fresh-mac-restore-review-fix-review.diff:1`).
- The packet includes complete changed cleanup functions and unchanged `_release_recovery_lock` context, so no separate changed-file read or broader unchanged-source inspection was necessary. Compared extraction order, exception identity flow, completed-import behavior, and closed/single-release semantics directly against the packet (`apps/core/src/tuntun_core/services/data_lifecycle/recovery.py:1506`, `:1523`, `:1540`, `:1559`).
- Reused the original review's scoped integration findings. No production/test files were edited; only this requested review artifact was authored.

### Assessment

**Task quality:** Approved.

**Reasoning:** The narrow shared helper resolves the sole Important finding and preserves activation cleanup ordering, exact-primary behavior, and existing single-release semantics. The original integration plus this correction has no remaining Critical or Important source-review issue; ROOT's independent runtime acceptance remains separate, and Minor M1 remains recorded.
