### Spec Compliance

- ❌ Issues found: exact authority-instance ownership is not enforced by the worker's observation integration; see Important I1. The remaining Task3 changes conform to the requested capture, retry, and retirement behavior.
- ✅ Retry provenance is lookup-only and captured before the unchanged repository await (`apps/core/src/tuntun_core/workers/privacy_post_response_worker.py:549`); global registration occurs only in the new-attempt branch using the actual receipt identity (`:938`), is retained on the attempt (`:980`), and is retired only after final validation (`:1058`).
- ⚠️ Store boundedness, lock/clock behavior and native construction are accepted Task1 responsibilities; central invocation/ACK publication is Task2 and identical-source production wiring is Task4. This diff cannot establish those implementations or reader/UI/full Phase1 acceptance. Correct production wiring does not eliminate I1's missing worker ownership check.

### Strengths

- Small additive worker change preserves the existing operation construction, adoption, receipt matching, cancellation, scope validation and accounting control flow. The retained handle is passed only to fresh component factories; adoption does not republish observations (`apps/core/src/tuntun_core/workers/privacy_post_response_worker.py:549`, `:980`, `:1058`).
- Real reconciler tests distinguish publication from durable marker success, prevent persisted/adopted markers from creating evidence, and gate the database-await capture race (`tests/unit/privacy/test_worker_observations.py:279`, `:301`, `:321`, `:343`).
- Global coverage checks all nine ports plus three effects on immediate success/capacity denial, retains the actual attempt on partial retry, separates source slots, and checks cancellation/late/stale completion (`tests/unit/privacy/test_worker_observations.py:354`, `:376`, `:415`, `:483`, `:516`). Gated tests release gates and drain explicit owned references in finally blocks (`:248`).

### Issues

#### Critical (Must Fix)

- None found.

#### Important (Should Fix)

- I1 — `apps/core/src/tuntun_core/workers/privacy_post_response_worker.py:207`, `:549`, `:938`: the worker accepts and uses an observation store without checking that the store belongs to its exact authority object. A distinct authority with the same epoch/raw word/generation passes the value-based observation checks; pairing that worker with the original store and its central reconciler allows retry/global work for the replacement instance to publish into the original instance's timeline. The store's explicit `require_authority` checks identity (`apps/core/src/tuntun_core/services/privacy/observations.py:81`), whereas registration compares observation values (`:207`) and activation lookup validates only against the store's own authority (`:255`). Add a failure-contained exact-owner guard before using the configured store, dropping telemetry for a mismatch while preserving worker outcomes. Add regression coverage for mismatched authority ownership in both retry and global paths. This violates the brief's first Global Constraint and the design's replacement-instance protection; Task4's happy-path composition does not enforce this API boundary.

#### Minor (Nice to Have)

- M1 — `.superpowers/sdd/privacy-observations-task-3-report.md:84`: reported validation includes inherited LangChain deprecation and unused mypy-override diagnostics. They are not introduced by this task and are not blocking, but output is not pristine. Track cleanup in the owning dependency/configuration work; do not hide new diagnostics with blanket suppression.

### Assessment

- **Task quality: Needs fixes.** Capture and lifecycle handling are focused and well covered, but missing exact-owner validation permits incorrect provenance under a replacement-instance configuration.
- **Checks:** Read the brief, selected design, implementer report and frozen diff; verified diff SHA256 `9e21e2ea415cb272dc113d83f3905c7352751a6f042101f4592f760f0ce5abe8`. Base/head supplied as `f779ee813929fdcf142d4adc681d2704c83f3a09`; no Git actions. Read full diff in sequential chunks, then extracted line-reference metadata only; no separate changed-file reads.
- **Focused outside-diff check:** Named risk was replacement-authority identity confusion. Inspected only store `require_authority`, registration/lookup and their immediate validation context, plus supervisor's ownership guard (`apps/core/src/tuntun_core/services/privacy/supervisor.py:153`). Static evidence resolves the risk; no diagnostic reproduction or suite rerun was needed.
- **Validation limits:** Implementer reports 95 passing cases and scoped Ruff/format/production strict mypy; root separately reports its fresh 95-case gate passed in 39.70 seconds. These reports were not independently rerun here. No source/test changes, installs, network/live actions, credential access or process discovery were performed.
