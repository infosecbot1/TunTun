### Spec Compliance

- ✅ Task 1 spec compliant within the frozen three-file scope. The v1 Important finding is fixed at `apps/core/src/tuntun_core/services/privacy/observations.py:156–161`: the same-token path now retains `_timed`'s immutable update, preserving the latest accepted chronology watermark and sticky clock health.
- ✅ `_timed` changes only revision, clock health and observed_at (`apps/core/src/tuntun_core/services/privacy/observations.py:116–129`). Consequently the correction preserves the first authority timestamp/origin/native tick/failure, component facts, operation registrations and activation family. It introduces no API, lock, storage-capacity or native-authority changes.
- ⚠️ Cross-task consumer integration, production source identity, connected regression/static gates, dirty-baseline preservation and full reader/projection/UI/Phase 1 acceptance remain root obligations; this is task acceptance only. Reported test execution is not represented as independently rerun.

### Strengths

- The correction reuses the existing chronology logic and retains immutable publication, so snapshot identity is invalidated after same-token updates without adding another clock or mutable watermark (`apps/core/src/tuntun_core/services/privacy/observations.py:157–160`, `:370–372`).
- The new deterministic real-native test reproduces 00 → 10 → 05 → 20 on one exhausted token and checks the watermark, sticky failure, revision progression, original authority evidence, component preservation and activation-family scope (`tests/unit/privacy/test_runtime_observations.py:145`). It directly exercises the prior defect and adjacent preservation requirements.
- Existing bounded registrations, exact handle provenance, nonblocking locking, request/ACK pairing and contained authority hooks are unchanged from v1; the packet comparison confirms the repair consists only of the same-token publication correction and its regression test.

### Issues

#### Critical (Must Fix)

- None.

#### Important (Should Fix)

- None remaining. The v1 chronology finding is resolved.

#### Minor (Nice to Have)

- No new findings. The report's inherited LangChain warning and mypy override noise remain disclosed and outside this task's repair scope.

### Review checks and limits

- Read the appended repair report and v2 packet; compared frozen v1/v2 packets with `diff -u` to confirm the exact correction and that the authority diff was unchanged. The initial combined output truncated already-reviewed unchanged context; the packet comparison established that it contains no additional changes.
- Verified actual source/test SHA-256 values match the v2 report: observations `3afb40c067608445a9062475252e2eab78086a33ec00a6941fbbe1ab6b6cba83`; authority `d0ee84b9dec8bd23b6b808eb9d99f9af619733a9b6f83c2622e02cd2f48ec935`; tests `849ac0c055656b38f2600648a6d247bcb1a63bbbdcd56f061736964b64de76d0`.
- V2 packet SHA-256: `d281100afd378bd27ef0276b85b5ae3f6c8fcf753337f342bec5f42860123328`. Same reported base/head `f779ee813929fdcf142d4adc681d2704c83f3a09`, before-relative increment.
- No suites or diagnostic tests rerun: the code and deterministic regression answer the prior doubt directly. Report discloses a mechanical test import ordering correction after its 48-case regression; root's fresh connected gate is responsible for validating final bytes. No new outside-code inspection, source/test/Git edits, installs or live actions.

### Assessment

**Task quality: Approved.** The minimal correction closes the demonstrated clock-health gap while preserving first authority evidence and all boundedness/provenance behavior reviewed in v1.
