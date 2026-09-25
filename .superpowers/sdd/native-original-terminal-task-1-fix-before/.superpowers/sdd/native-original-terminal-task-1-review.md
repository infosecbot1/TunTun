# Native original-terminal Task 1 independent review

Spec compliance: **Changes required**. The six-path implementation follows the standalone task and ROOT regression supplement closely, but a plan-mandated branch can still acknowledge terminal release without original-native evidence. Two `raise ... from None` additions also depart from the specified exception propagation.

Quality verdict: **Changes required** — one Important and one Minor finding; no Critical finding established in this bounded review.

## Findings

### Important — capture rejection can still acknowledge an unreleased original

Location: `apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py:57` (the no-captured-native branch of `complete`), reached through `apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py:97`.

`__enter__` explicitly detects a returned `QualifiedSQLCipherConnection` that was not captured and raises `original_qualified_capture_required`. However, the wrapper has already been attached and `_terminate(error)` then calls `close_once()`. When capture was absent, `self.native` remains `None`, so wrapper close completion alone makes `complete` true. SQLAlchemy's real NullPool close path logs and swallows ordinary DBAPI close exceptions. Therefore, for the same genuine preopened-wrapper shape present in the authorized contender fixture before its alignment, an original native close failure during this rejection makes the wrapper complete while the original remains guarded. `_terminate` nevertheless sets `_closed` and records `exit_complete`; subsequent UnitOfWork close attempts immediately return. This violates the global prohibition on inferring native release from wrapper release and defeats ownership retention precisely on the explicit capture-rejection path.

This is a defect in the prescribed implementation as well as the submitted code, rather than an implementer deviation. The fixture alignment correctly makes the normal fixture captured, but does not fix this production rejection branch. Preserve rejection of uncaptured qualified handles, retain the exact unresolved original, and prevent terminal acknowledgement when that rejection has left its native lifetime unproven. Do not adopt an uncaptured handle as valid acquisition evidence. Add a temporary synthetic regression combining a preopened real qualified wrapper, capture rejection, and swallowed failure of that exact native's close; the primary rejection must survive and terminal ownership must remain pending.

### Minor — rethrow deletes the original explicit exception cause

Locations: `apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py:101` and `:118`.

The task specifies `raise primary`, but both new handlers use `raise primary from None`. This retains object identity while mutating its explicit `__cause__` and suppressing its exception chain. In particular, `open_sqlcipher` deliberately raises `SQLCipherCleanupError ... from close_error`; initialization failure now loses that original explicit cause at the UnitOfWork boundary. A BEGIN error carrying its own cause is changed similarly. The new lifetime test checks the stored initialization and close error attributes, so it does not expose the lost chain. Reraise without replacing the existing cause, and preserve the selected exception identity and opaque secondary-note behavior.

## Scope and source evidence

- Read the complete 478-line brief, including the ROOT regression supplement, the complete implementer report, and the complete 686-line beforeimage-relative review diff. The supplied diff is the primary changed-code evidence; no changed-file reread, broad repository audit, or additional Git diff was used.
- The diff changes exactly the six authorized paths. The scripted transaction fixture changes only add the concrete driver proxy. The contender change is restricted to its authorized test and prepares, attaches, and closes the same UnitOfWork/wrapper on the factory executor. Existing assertion lines are not removed or weakened.
- The four new lifetime cases preserve the specified exact-native identity checks, wrapper-first retry ordering, real BEGIN preservation, initialization-failure ownership, synthetic key, temporary paths, and finite cleanup. No publisher, continuity, positive-readback, reset, signer, listener, or new authority implementation is introduced.
- The ordinary captured-native path uses the original guard's reservation release, registry release, parent closure, native guard clearing, and wrapper completion together. The wrapper-before-native ordering agrees with the inspected installed SQLAlchemy `Connection.close` and `RootTransaction._close_impl`; its pool close handler confirms ordinary DBAPI exceptions can be swallowed. These were focused checks for wrapper-close ordering and native guard lifetime, not a wider audit.
- The regression supplement's first-primary correction is present: `close_once` assigns `self.primary` only when it is absent, while retaining `preserve(error, failure)` for two failures in one attempt. The outer UnitOfWork's opaque note ownership is preserved in the diff.

## Verification limits

The report supplies test-first RED (`2 failed, 2 passed`), intermediate regression RED (`74 passed, 5 failed`), final GREEN (`91 passed, 1 warning`), Ruff, and strict mypy commands and outcomes. This establishes reported evidence, not independently observed execution or independently proven ordering. ROOT owns the fresh runtime gate; this reviewer ran no tests, Python, Node, linting, native operations, installations, or network commands.

The reported inherited warning is not identified by warning text or source location in the supplied report, so its precise nature and inheritance **cannot be verified** from these artifacts. There is no basis here to label it newly introduced or harmless. Deferred publisher/continuity integration, cross-task lifetime behavior, runtime handback claims, and Phase 1 completion likewise **cannot be verified** by this task-scoped source review.

Only this review document was written. No production/test source, Git state, or runtime ownership was changed.
