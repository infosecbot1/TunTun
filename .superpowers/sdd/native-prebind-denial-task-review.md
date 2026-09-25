# Native prebind denial independent task review

## Spec compliance

**Verdict: compliant for the scoped source change.** The supplied three-path delta implements the prescribed negative prerequisite without adding recovery, factory quarantine, or restore qualification.

- `apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py:102` retains the exact `SQLCipherCleanupError` in the terminal before `_terminate` is invoked at line 111. Its connection-identity comparison excludes the already captured original. There is no adoption, validation callback, cleanup attempt, or aggregation between selecting this branch and storing the error.
- `apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py:46` provides a strong typed reference; its `complete` property at line 75 unconditionally denies completion while that reference exists. The delta adds no reset or alternative completion receipt.
- `apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py:89` retains the existing close algorithm. An empty capture has neither wrapper nor native to close, reaches the existing incomplete error at line 115, and never consumes the pending exception as cleanup authority. Captured/rejected cleanup, wrapper-first ordering, worker checks, and guard stages are unchanged by the supplied delta.
- `apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py:189` retains the primary exception and only records closed outcome when terminal completion is true at line 208. The original acquisition exception is re-raised at line 112; BEGIN handling is unchanged at line 126.
- `tests/integration/storage/test_prebind_native_terminal.py:59` exercises the real sync opener and verifies retention before termination (line 87), exact exception/cause and separate guard identity, no outer native close retry (lines 93 and 99), and sticky denial after physical cleanup (line 110). The parameterized controls at line 115 cover an unused UoW and failure before native creation.
- `tests/integration/storage/test_prebind_native_terminal.py:145` exercises the real async factory, retained original and owner, locked admission, repeated finite close failures, inactive commit rejection, and same-owner shutdown rejection. Its admission waiter is cancelled and drained at lines 203 and 216. Physical native/guard cleanup and disposal run on the recorded creator executor at lines 218–219, followed by idle executor shutdown at line 223. Post-cleanup assertions still deny completion and retain admission through line 230. No production flag, lock, or ownership slot is reset.

**Cannot verify from source:** historical RED/GREEN results and runtime teardown completion. ROOT owns runtime verification and reported its fresh combined gate terminal with 234 passed, one inherited warning, and passing Ruff, format, and strict mypy checks. That is controller-supplied evidence, not a test rerun by this reviewer. The implementer report is not independent runtime evidence; its warning transcriptions must not be treated as raw logs.

## Strengths and concrete cross-file checks

- **Opener provenance and separate-guard retention:** checked `engine.py:20` and `connection.py:482` in the same SQLCipher adapter directory. The engine uses the actual opener with NullPool. Binding at `connection.py:502` precedes clearing the local guard, and the cleanup exception at line 544 preserves the connection plus either its bound guard or the still-local guard, with the close error as cause at line 552. The unchanged exception object at line 364 strongly owns those resources. The tests therefore target the real provenance boundary rather than synthesizing a terminal receipt.
- **Async admission/cleanup risk:** checked `async_unit_of_work.py:271`, `:298`, `:323`, `:431`, and `:665`. The existing release gate returns while the retained sync original is not closed (line 275), before dropping `_sync`, task ownership, or admission. Failed entry and subsequent close both pass through that gate. Same-owner factory shutdown rejects at line 678; other-task shutdown still waits for admission at line 666. This confirms the brief's boundary: the slice prevents a false release acknowledgement but does not deliver operational recovery or fail-fast factory shutdown.
- The supplied production diff truncates the enclosing functions, so I read the complete affected `NativeTerminal` methods and `UnitOfWork.__enter__` once, plus `_terminate`/`close` for their directly affected completion contract. Outside the supplied delta, inspection was limited to the two named risks above. No broader review or runtime execution was performed.

## Issues

**Critical:** none found in the scoped source.

**Important:** none found in the scoped source.

**Minor:** none outstanding. The initially misleading transcription labels were corrected during review: `.superpowers/sdd/native-prebind-denial-task-report.md:5` now explicitly qualifies the excerpts and checkpoint labels, lines 41 and 93 identify non-raw excerpts, and line 152 withdraws the inaccurate-output claim in favor of ROOT's raw verification record. I checked that focused report correction. The known inherited LangChain warning and existing mypy unused-section note remain separately classified; neither is shown to originate in this delta.

## Assessment

**Task quality: approved for the scoped source change.** The implementation is minimal, preserves existing cleanup authority, and adds behavioral regressions for the failure boundary and unaffected no-resource cases. Approval does not qualify factory recovery, managed restore, installed readiness, or the full phase; ROOT's separate runtime/static evidence governs final task acceptance.

**Review execution:** source reads and line searches only; no tests, imports, interpreters, linters, network, Git writes, installed resources, or additional agents. Only this review report was created.
