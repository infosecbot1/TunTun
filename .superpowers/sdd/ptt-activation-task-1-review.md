# Task 1 independent review: stable activation identity with advancing time

## Review basis

- Requirements: `.superpowers/sdd/task-1-brief.md`
- Implementer evidence: `.superpowers/sdd/ptt-activation-recheck-task-1-report.md`
- Review package: `.superpowers/sdd/ptt-activation-review-package.md`
- Live unstaged task diff: the same production comparator change and test additions shown in the review package
- Base/head stated by the package: `f779ee813929fdcf142d4adc681d2704c83f3a09`

The recorded test results were not rerun. Inspection found no concrete doubt that required a focused repeat.

## Findings

### Critical

None.

### Important

None.

### Minor

None.

## Spec Compliance: Approved

- The production change is limited to `_same_activation` and preserves its existing private interface. It compares the exact required authority fields: constant-time `authority_id`, `generation`, `policy`, complete `stt`, and complete `tts`, then permits only a nondecreasing observation time (`apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py:460-472`).
- The activation dataclass has no additional authority-bearing fields omitted from that comparison: its fields are `policy`, `stt`, `tts`, `authority_id`, `generation`, and `observed_at` (`apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py:114-124`).
- Fresh issuance and expiry enforcement remains in `_current_openai_speech_activation`: it normalizes trusted times, requires matching STT/TTS issuance and expiry, rejects an expired provider review, and enforces `measured_at <= issued_at <= observed < expires_at` before an activation reaches the comparator (`apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py:373-437`).
- The reader still rereads policy around the atomic pair, constructs a fresh current activation with `access.clock.now()`, rejects policy drift, and only then applies `_same_activation` (`apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py:296-325`).
- Regression coverage accepts a one-second advance while preserving authority/evidence and two pair reads (`tests/unit/poc/test_installed_live_cloud_production.py:304-328`), accepts equal time (`tests/unit/poc/test_installed_live_cloud_production.py:331-347`), rejects a one-second rollback that remains after issuance (`tests/unit/poc/test_installed_live_cloud_production.py:350-377`), and rejects the exact receipt-expiry boundary (`tests/unit/poc/test_installed_live_cloud_production.py:380-401`).
- Real-reader replacement cases cover a changed evidence pair and changed policy (`tests/unit/poc/test_installed_live_cloud_production.py:404-442`). Direct comparator cases independently change every specified authority field (`tests/unit/poc/test_installed_live_cloud_production.py:445-457`).
- The live task diff contains no public-interface, provider-policy, schema, dependency, or unrelated production change. The implementer report's description of the code change and its listed RED/GREEN, scoped pytest, Ruff, format, and diff-check outcomes is consistent with the supplied diff and requirements.

## Task Quality: Approved

- The implementation is minimal and fail-closed: later/equal observations are accepted only when all stable authority fields remain equal, while rollback remains rejected.
- Tests exercise the real private reader and activation construction rather than stubbing the comparator or bypassing freshness construction.
- The test intent is explicit, fixtures are reused as required, replacement cases are parametrized with readable IDs, and the implementation introduces no unnecessary abstraction or public surface.
- No correctness, maintainability, or scope issue was found in the task diff.
