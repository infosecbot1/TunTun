### Spec Compliance

- ❌ Issues found: the new normalization at `apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py:181` bypasses the existing `finish_scope` cleanup when it rejects a syntactically unsafe `Path`. The task requires preserving that cleanup contract. I1 below is a plan-following implementation defect: the prescribed placement did not account for the old normalizer running inside the protected block.
- ✅ The two-file delta implements the intended mandatory target check on the exact projection original. It checks exact UoW/native type, captured wrapper/native/guard identities, qualified storage revalidation, and both guarded and SQL-reported main paths before invoking unchanged ownership projection (`apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py:40`, `:64`, `:217`). There is no optional validation hook, cached target evidence, second opener, adoption, or new close path.
- ✅ The factory-quarantine guard remains before normalization (`apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py:179`). Public signatures and low-level `project_restore_closure_in_tx` remain unchanged; the exact beforeimage diff contains no edits to existing commit, original cleanup, quarantine, classifier, direct adapter, or diagnostic bodies. I1 is an ordering interaction despite those unchanged bodies.
- ✅ The regression exercises real migrated A/B databases in separate parents and a real routed SQLCipher opener. It verifies wrong target, a creator changing after an honest first inspection, and successful matching-target closure (`tests/integration/data_lifecycle/test_restore_target_binding.py:40`, `:61`, `:97`).
- ⚠️ Cannot independently establish execution chronology, hash provenance, or all-terminal custody from source/artifact reading. The recorded RED describes the meaningful baseline defect—successful receipt, A unavailable, B incorrectly closed—but the artifact's claim of complete raw results has the provenance limitation in M2. ROOT owns independent runtime acceptance. I ran no tests, interpreters, linters, native operations, or Git commands.

### Strengths

- The helper is small, private, worker-local, and read-only. It returns no native resource, observes the existing captured original, and directly propagates native/path-validation exceptions (`apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py:40`). The mandatory wrapper preserves strict SQL and known-legacy semantics in the existing low-level projector (`:64`).
- Target validation executes after publication completion and before the existing commit. The tests verify exact mismatch exception identity across `run_sync` and the caller, required reconciliation classification, terminal original cleanup, retired publisher lease, A's permanent fence, and unchanged A/B SQL in mismatch cases (`tests/integration/data_lifecycle/test_restore_target_binding.py:89`, `:123`, `:143`).
- The switching-creator case uses an actually terminal first UoW against A, then routes the projection original to B. It cannot be satisfied by a stale constructor/first-inspection check (`tests/integration/data_lifecycle/test_restore_target_binding.py:97`). The matching case requires committed closure and a normal receipt (`:138`).
- Fixture keys and ownership intent are synthetic, databases are temporary, seed/read scopes are closed, and the real async factory/engine receive final cleanup. No test resets quarantine or fabricates terminal evidence (`tests/integration/data_lifecycle/test_restore_target_binding.py:25`, `:28`, `:47`, `:154`; `tests/integration/storage/test_installation_ownership.py:17`).

### Issues

#### Critical (Must Fix)

- None found.

#### Important (Should Fix)

- **I1 — New normalization can skip local-scope cleanup (plan-mandated ordering defect).** `apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py:181`: `absolute_lexical_path(database)` now runs before the existing `try` at `:195`. Previously, the same normalization happened in `OwnershipStore(database)` inside that protected block, so a valid `Path` object containing an unsafe lexical component still reached the `finish_scope` callback in `finally` (`:266`). For example, a temporary `Path` containing `..` is rejected by the accepted normalizer (`apps/core/src/tuntun_core/config/secure_paths.py:94`) and now exits without invoking caller-owned cleanup. The direct adapter has already allocated its engine and factory before this call and relies on `finish_scope` to close/dispose them (`apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py:306`, `:333`, `:346`). This violates the task's explicit unchanged cleanup requirement even though the plan requested normalization before store/publication work. **Smallest fix:** move normalization to the first statement of the existing `try`, immediately before `OwnershipStore(database)`. This keeps the quarantine guard first, normalizes before store/publication, and restores accepted failure cleanup/classification handling. Add a focused regression using an actually rejected temporary `Path`, a real owned factory, a forbidden publisher, and a cleanup observer; assert cleanup runs exactly once, no publication/SQL begins, and the normalization primary survives a distinct cleanup failure. Preserve existing quarantine refusal behavior.

#### Minor (Nice to Have)

- **M1 — Inherited output noise remains.** `.superpowers/sdd/restore-target-binding-task-report.md:56` and `:59` report the mypy unused-section note and LangChain pending-deprecation warning. These are not target-binding regressions. Retain their provenance and track them separately without widening this task or suppressing unexpected diagnostics.
- **M2 — Reviewed evidence artifact is not clearly raw despite being labeled complete raw output.** `.superpowers/sdd/restore-target-binding-task-terminal.json:23`: GREEN/compatibility `output` strings omit warning sections while their result metadata retains `original_token_count: 205`. At `:78`, `:89`, and `:100`, three separate static commands reuse the same chunk identifier and duration; both Ruff entries contain combined check/format output. The report nonetheless calls these complete raw command/result objects (`.superpowers/sdd/restore-target-binding-task-report.md:60`). This limits independent verification of the recorded executions, including distinguishing raw RED provenance from a transcription. Restore the original returned objects if available; otherwise explicitly label summaries and identify the provenance/limits of the RED separately. ROOT's independent raw final gates can establish final runtime results, but cannot retrospectively make summarized historical artifacts raw. This finding describes the artifact version read during review; ROOT has already requested correction.

### Source and Evidence Checks

- Read the complete task plan/report/terminal JSON, the exact production diff against the task-specific saved beforeimage, and the full new 156-line test. No dirty-HEAD comparison was used.
- The diff cuts off the orchestration function, so I inspected its protected block, `finish_scope` handling, and direct adapter tail to evaluate the concrete cleanup-order risk in I1 (`apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py:163`).
- Checked the accepted lexical normalizer, concrete UnitOfWork native capture, and qualified revalidation entry point to assess exact-target binding without adoption (`apps/core/src/tuntun_core/config/secure_paths.py:94`; `apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py:86`; `apps/core/src/tuntun_core/adapters/sqlcipher/connection.py:392`). Relevant async-original cleanup and quarantine interfaces were already read during this review session and were not rerun or modified.
- Checked imported `_migrate` and `fixture_intent` helpers for the new fixture's concrete temporary/synthetic boundary (`tests/integration/data_lifecycle/test_restore_ownership_projection.py:37`; `tests/integration/storage/test_installation_ownership.py:17`). Existing managed/direct/fresh compatibility test bodies were not reopened as a broad suite review.

### Assessment

**Spec compliance:** Needs fixes.

**Task quality:** Needs fixes.

**Reasoning:** The target-binding check and real wrong/switch/matching tests are strong, but the new pre-`try` normalization introduces a cleanup regression on invalid lexical paths. Fix I1 within the same two-file scope; correct M2's evidence labeling/provenance before treating the task artifacts as an exact audit record. No installed, startup, setup, or full-phase readiness conclusion follows from this bounded review.
