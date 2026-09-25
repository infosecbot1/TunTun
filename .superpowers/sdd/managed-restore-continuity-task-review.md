# Managed restore continuity independent task review

## Verdicts

- **Spec compliance: changes required.** The eleven-path delta follows the selected production bodies and test composition closely, but the diagnostic-failure escape below violates the stronger requirements to retain denial before fallible diagnostics, preserve the primary error, and avoid catalog writers behind a retained original. This is a defect in the prescribed bodies as well as their implementation, rather than an unexplained implementation deviation.
- **Code quality: changes required (one P1 finding).** The normal and selected fault paths are well covered; cleanup bookkeeping must also survive failure of diagnostic note attachment before this slice is accepted.

This is a task-scoped source review, not ROOT acceptance, a merge recommendation for the whole dirty tree, or qualification of CLI/fresh-Mac/startup/old-release/Phase 1.

## Scope and method

Reviewed `managed-restore-continuity-task-review.diff` once in consecutive chunks, against the saved pre-dispatch beforeimages and absent new files, not against dirty HEAD. The dispatch identifies unchanged HEAD as `f779ee813929fdcf142d4adc681d2704c83f3a09`; no Git operation was performed. Read the complete task and completion briefs, selected appendix production/test bodies, postproducer checklist, runtime-source audit, implementation report, and final raw output JSON. Applied the requesting-code-review rubric to both requirements and behavior.

Additional source reads were limited to omitted function context and named boundary risks: pending-resource destructive cleanup, the service catalog exception handler, exact native completion/retry behavior, and async terminal ownership release/cancellation. No tests, imports, interpreters, linters, formatters, external/installed/native operations, or source edits were performed. This review file is the only write.

## Strengths

- The real switcher receives the configured path and enters the permanent ownership fence before publication. Publication and projection are connected to one preregistered holder; successful return requires the original projection's committed outcome and terminal acknowledgement.
- Captured, rejected, and prebind resources remain distinct. The new validators retain the exact issued original, task, factory, and creator worker checks; they do not promote an uncaptured native into cleanup authority.
- Publisher/projection quarantine is sticky, and ordinary future factory entry, exclusive work, and shutdown check it before waiting. The service classifier remains in the service layer and gates its actual failure catalog call.
- The tests exercise real verified archives, managed service/switcher publication, SQLCipher factory/UoW behavior, actual `closed_restore` SQL, permanent fencing, frozen legacy heads, malformed namespaces, file identities, first cancellation, and the specified observer/record/marker faults. The file-mechanics projection stub is confined to its original module; the new success SQL assertion detects accidental leakage.

## Finding

### P1 — Diagnostic note failure escapes before terminal denial is installed

**Primary locations:** `apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py:231` and `apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py:119`.

The publisher retry loop calls `preserve(primary, error)` before assigning `invocation.pending` at native-terminal line 238. `preserve` calls `BaseException.add_note` at line 26 without guarding failure. The projection retry loop similarly calls `_preserve`, whose unguarded note attachment is at restore-ownership line 106, before its caller installs `_terminal_quarantine_original` at line 186.

Note attachment is fallible. Besides allocation failure, a deterministic trigger is a primary exception with a non-list `__notes__` attribute followed by a distinct cleanup exception: `BaseException.add_note` raises `TypeError`. Calling the base method avoids an override but does not remove this failure mode.

- **Publisher consequence:** the retry `finally` exits while the original is incomplete and `invocation.pending` is still `None`. The registered holder retains the object, but its negative state is absent. `_replace_database_sync` therefore takes its ordinary destructive cleanup path (`data_lifecycle.py:4148` onward), and the factory's exclusive `finally` can release its admission lock. This can unlink/replace files while the original native resource is still pending.
- **Projection consequence:** `_close_original` exits exceptionally through the outer `finally` before quarantine installation, ownership-context handling, and failure classification. The already registered state's error still identifies the earlier primary, while the propagated error is the diagnostic failure. `BackupService.restore` therefore does not recognize that propagated error as requiring reconciliation and reaches `mark_failed` (`backup.py:883-890`). With the original projection still holding admission and no factory quarantine, this can wait behind that original; in all cases the primary error guarantee is lost.

The existing fault matrix injects observer, quarantine-record, registration, and marker failures, but does not exercise this earlier diagnostic seam. The recorded passing tests therefore do not contradict this control-flow finding.

**Requested correction:** make diagnostic note recording non-throwing in these new restore cleanup paths, preserving the exact primary even when note recording fails, and ensure an incomplete original cannot bypass pending/quarantine classification. Add publisher and projection regressions for failed note attachment with distinct primary and cleanup exceptions. Assert original identity, unchanged target/rollback/sidecars, retained installation admission, fail-fast factory denial, no catalog failure call, and finite creator-owned fixture cleanup. This correction needs a narrow adjustment to the prescribed bodies; copying those bodies more exactly will not resolve it.

## Evidence and limitations

The supplied final raw evidence records 59 focused tests passing; the exact bounded gate records 163 passing and one failing dependency-direction test; Ruff check, eleven-file format check, and eight-source strict mypy pass. The failure is retained in the gate and the supplied ROOT context separately attributes its six violations to disjoint search imports. No managed test failure appears in that evidence, and this review does not relabel the bounded gate as green.

The initial meaningful RED is recorded only as an implementation-report summary, not a raw transcript. I did not independently rerun runtime, recompute hashes, validate installed behavior, or execute the note-failure reproduction under the source-only restriction. The finding above is a source control-flow conclusion; ROOT or its designated runtime owner should reproduce it before applying the correction. The new tests' authorized in-memory catalog is sufficient to detect attempted failure writes but is not an independent end-to-end SQL catalog acceptance test.

No other actionable finding was identified within the reviewed delta and concrete boundaries.
