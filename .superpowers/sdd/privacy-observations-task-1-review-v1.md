### Spec Compliance

- ❌ Issues found: same-token authority events discard valid later clock samples, allowing a subsequent UTC rollback to leave the token healthy (`apps/core/src/tuntun_core/services/privacy/observations.py:156`). This misses the explicit sticky rollback-health requirement.
- ✅ The requested interfaces, immutable records, optional prospective construction, exact authority ownership, three registration slots, nine component positions, lookup-only activation handle retrieval, and operation retirement are present (`observations.py:22`, `observations.py:73`, `observations.py:176`, `observations.py:245`, `observations.py:347`, relative to `apps/core/src/tuntun_core/services/privacy/`). Native close/reopen hooks contain observation failures and preserve native return paths (`authority_store.py:208`, `authority_store.py:235`, same directory).
- ⚠️ Consumer integration, shared production composition, connected regression, accepted dirty-baseline preservation, full reader/projection/UI and Phase 1 acceptance are outside this three-file packet. Root must verify those separately. Reported RED/GREEN/static runs were not independently rerun or treated as fresh evidence.

### Strengths

- Operation identity membership and request-handle self-identity prevent copied capabilities from publishing; retained activation binding prevents a different exhausted-token turn from replacing its family (`apps/core/src/tuntun_core/services/privacy/observations.py:210`, `:234`, `:313`).
- Sampling and strict receipt matching happen before nonblocking lock acquisition, UTC tzinfo is normalized outside publication, and snapshot identity invalidates prepared reads after component publication (`apps/core/src/tuntun_core/services/privacy/observations.py:85`, `:321`, `:360`).
- ACK publication preserves the winning invocation's own request timestamp and receipt, with bounded canonical component storage (`apps/core/src/tuntun_core/services/privacy/observations.py:333`). Tests exercise real native authority lifecycle, post-CAS faults, copied handles, gated stale publication and lock contention (`tests/unit/privacy/test_runtime_observations.py:21`, `:142`, `:152`, `:244`, `:278`).

### Issues

#### Critical (Must Fix)

- None found.

#### Important (Should Fix)

- `apps/core/src/tuntun_core/services/privacy/observations.py:156–160`: repeated authority observations of the same exhausted token call `_timed`, then discard its healthy result. Therefore the source forgets that it sampled a later time. Focused diagnostic using the real authority at `GENERATION_MAX - 1`: initial close at 00:00:00, repeated exhausted close at 00:00:10, then repeated exhausted close at 00:00:05 leaves `clock_healthy=True` and `observed_at=00:00:00`. The clock demonstrably rolled back within this token, so reporting it healthy violates the selected design. Preserve the first authority timestamp/tick/origin but retain the latest accepted chronology watermark (for example publish the healthy `_timed` result); add a deterministic regression for this sequence and sticky health after the fault.

#### Minor (Nice to Have)

- The report records an inherited LangChain pending-deprecation warning and inherited unused mypy overrides (`.superpowers/sdd/privacy-observations-task-1-report.md`, “Final statics” / “Inherited warnings preserved”). These are pre-existing validation noise explicitly required to be preserved; they do not block this task or justify unrelated edits.

### Review checks and limits

- Verified frozen packet SHA-256: `1fce87ee217a4856fc6cd3758d5ba0bbf67e1af1fafbd5a424da4e748fea20dd`. Base/head are the same reported commit; review is against the supplied before-relative increment, not a clean-HEAD diff.
- Read the brief, selected design, report and frozen diff. Initial combined output truncated the source portion; fetched only the missing packet sections, not separate changed-source files.
- Named focused external check: request-field equality and component lookup run inside publication, so checked request validation and the strict receipt matcher at `apps/core/src/tuntun_core/services/privacy/component_reconciliation.py:93–106` and `:144–162`. Exact primitive validation supports bounded comparisons on the normal validated request path; matcher validates receipt type, scope and downstream UUID before publication.
- Ran only the focused three-clock-sample real-authority diagnostic described above with `.venv/bin/python`; exit 0, output confirmed the unhealthy-clock detection gap. No reported suite was rerun. No source/test/Git edits, installs, network or live actions were performed.

### Assessment

**Task quality: Needs fixes.** The implementation is bounded and preserves the native policy boundary, but the reproduced same-token clock rollback gap must be corrected before consumers rely on `clock_healthy`.
