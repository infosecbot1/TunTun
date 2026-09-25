### Spec Compliance

- ✅ Spec compliant for Task 2. `apps/core/src/tuntun_core/adapters/sqlcipher/owner_privacy_views.py:109` uses the exact production service/factory, samples time after lock acquisition, awaits rollback and complete UoW exit, then rechecks context/clock/binding. Both preparation (:123) and final validation (:141) use that combined authorization path.
- ✅ `services/auth/owner_passkeys.py:363` adds factory identity checking and :367 calls existing current-principal/WebAuthn authority validation plus existing `_single_current_owner` in the same UoW, comparing all four identity/version fields. The patch does not alter the SQL helper, ordinary login/route authority or introduce another credential validator.
- ✅ One-shot state claims and in-flight poisoning at `adapters/sqlcipher/owner_privacy_views.py:143` and :152 prevent early/duplicate/cancelled validation from later authorizing. Finalization consumes before checks (:163), revalidates the captured source and current clock, reconstructs exact DTOs, and rechecks after projection (:171).
- ✅ `api/owner_reads.py:323` validates the envelope, preserves ordinary route auth outside reader error mapping, then awaits last reader authorization immediately before synchronous finalization/reconstruction. `api/routes/owner_reads.py:198` switches only Privacy to this helper. Existing offline/generic implementations are unchanged in this packet.
- ⚠️ Cannot verify from this task's diff: Task 3's mandatory builder/source accessor wiring, actual HTTP app composition and migration of all shared route fixtures. Full installed create_owner_app assembly remains separate. The currently accepted Task 1 source/projector and Task 4 UI have their own gates; this review is not whole-increment acceptance.

### Strengths

- `adapters/sqlcipher/owner_privacy_views.py:134` explicitly rejects future producer observed_at, including clock rollback before GET; retained producer timestamps are not replaced with request time. Context validation at :62 rejects malformed exact principal values and foreign household/access mode.
- `api/owner_reads.py:301` centralizes exact outer/nested model reconstruction, field-set checks, tuple requirements and strict scalar validation, and closes accidental coroutine output. The reader imports this function only for terminal publication, avoiding duplicated reconstruction logic.
- `tests/integration/storage/test_owner_privacy_views.py:55` uses actual ProductionContainer, real native observation source, private SQLCipher, seeded owner/session/credential authority and actual production service. The fixture corrections described in the report preserve constructor rules instead of weakening guards.
- `tests/integration/storage/test_owner_privacy_views.py:187` audits reader statements and forbids commit/profile decryption; :250 covers real authority changes; :290 covers source drift at authorization/rollback/exit; :315 covers in-flight misuse; :468 proves exit_done -> finalized -> contender_acquired; :627 mutates native state during actual worker-thread exit. These test the important boundaries rather than substituting successful auth callbacks.
- `tests/unit/api/test_owner_privacy_read.py:24` checks callback order and reconstructs new nested objects; :51 distinguishes ordinary errors from reader errors and preserves cancellation; :94 exercises poisoned models and async results; :171 rejects invalid envelopes before ordinary auth.

### Issues

#### Critical (Must Fix)

- None found.

#### Important (Should Fix)

- None found in Task 2's production logic or required semantics.

#### Minor (Nice to Have)

- **M1 — Include lock-stage setup in race-test cleanup protection.** `tests/integration/storage/test_owner_privacy_views.py:373`: the holder is created and two event waits occur before the `try/finally` beginning at :399. If either wait times out during a regression, `release.set()` and task joining are skipped while the holder can retain the factory lock, obscuring the intended failure during fixture shutdown. Move the encompassing try before holder creation, initialize task/holder to None, and release/cancel/join every created task in its finally. This is test-failure robustness, not an observed passing-path or production defect.
- **M2 — Retain warning qualifications.** `.superpowers/sdd/owner-privacy-read-task-2-report.md`, GREEN/static evidence: the reported covering suite has one existing LangChain pending-deprecation warning and mypy notes an unused LocalAuthentication override. Keep these visible in root evidence; do not label the output pristine or change unrelated dependency configuration in this task.

### Checks and bounded external inspection

- Verified packet SHA-256 `846b129a276edb42ad1dba7e866866046c091ad9bed204299180b08e60b779a9`; seven frozen before-relative paths, base/HEAD `f779ee813929fdcf142d4adc681d2704c83f3a09`. Read full brief/report and all 1,413 packet lines once in nonoverlapping ranges. Read authoritative final-auth design; the formal design and its one-shot/time refinements were already read during the preceding reviews.
- Named risk: a return after explicit rollback could still precede asynchronous exit cleanup or leave factory ownership active. Checked unchanged `adapters/sqlcipher/async_unit_of_work.py:258`, :276 and :433: actual exit awaits worker cleanup before releasing ownership/lock. Reader :118 is outside async-with, and the packet's ordering/worker-exit tests exercise this distinction. No additional await appears between completed last authorization and route finalization/reconstruction.
- Named risk: moving ordinary revalidation could incorrectly turn unauthorized into read-unavailable. Checked unchanged `api/owner_auth.py:376`: real service PermissionError becomes the existing unauthorized response and exact returned principal is checked. Task 2 keeps that await outside its read-error mapping; cancellation remains uncaught by Exception handlers.
- No changed file was reread outside packet context. No broader source crawl, Git operation, test rerun, build or live action occurred. Implementer reports 121 covering passes plus one later added passing misuse test; root's fresh 122-test gate/statics are independent evidence and are not claimed completed by this review.

### Assessment

**Task quality: Approved.**

The final authorization/publication ordering and one-shot failure semantics match the selected bounded observation guarantee, including actual cleanup and current-source checks. The only code finding is nonblocking cleanup robustness in one test; connected builder/HTTP integration still requires Task 3 and whole-increment review.
