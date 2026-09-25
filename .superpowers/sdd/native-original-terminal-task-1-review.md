# Native original-terminal Task 1 independent review — v2

Current spec compliance: **Pass for the bounded standalone task and ROOT-adopted correction batch**.

Current quality verdict: **Approved in this source-only review**. Both v1 findings are resolved. No new Critical, Important, or Minor source defect was established in the three-path correction delta. ROOT retains responsibility for the independent fresh runtime gate and final acceptance.

## V2 correction review

Read the complete 194-line correction brief, the complete appended report through line 351, and the complete 301-line v2 diff once as the primary changed-code evidence. No changed source was reread and no runtime, broad audit, or additional Git diff was performed. This review carries forward the bounded six-path v1 review below; the v2 delta changes only the three permitted production/test paths.

**Important finding resolved:** `retain_rejected` preserves the exact wrapper-returned qualified original and its guard in separate fields before the unchanged acquisition rejection. It does not assign valid captured-native, captured-guard, or opening-thread state. The rejected branch observes `wrapper.closed` without invoking that wrapper's close; with no valid captured original, subsequent native retry cannot act on the rejected original either. `_guard_released` requires native guard clearing, reservation release, registry release, and parent closure. `complete` requires those stages for every retained original, together with wrapper completion; therefore wrapper release after a swallowed close failure cannot manufacture native terminal evidence. A rejected guard that is absent remains conservatively incomplete. Valid captured-original worker validation and retry ordering remain unchanged.

The added temporary synthetic regression exercises the concrete v1 failure path. It checks acquisition rejection, no attempted native close by the rejecting UnitOfWork, exact rejected-original/guard retention, the original owner's wrapper close with a swallowed native failure, still-incomplete UnitOfWork/outcome state, retained original rejection identity, and no additional native attempts by UnitOfWork. Its finite cleanup acts on the exact original from the fixture's creator thread and then requires every guard stage before exit completion. No existing assertions are weakened.

**Minor finding resolved:** both `__enter__` handlers now call `_terminate(error)` and use bare `raise`. Since `_terminate` preserves a supplied primary, this retains the original exception object, explicit cause, and context. The test additions independently assert the existing SQLCipher initialization-close cause and an explicit cause on the real-BEGIN failure, while preserving prior wrapper-ordering and opaque-note assertions.

The shared helper is a pure check of original guard state. The correction introduces no acquisition success fallback, unknown-worker close, capture promotion, reopening, release inference from counts/timeouts, reset, new authority, deferred publisher/continuity implementation, or changes outside the authorized source/test delta.

## V2 reported verification and warning finding

The appended report contains raw expected RED evidence (`3 failed, 2 passed`, chunk `f05dfb`), focused GREEN (`5 passed`, chunk `c29c20`), the final four-file gate (`92 passed, 1 warning`, chunk `6db977`), and successful Ruff and strict mypy outputs. The three RED failures correspond exactly to the two cause assertions and the rejected-original false-terminal assertion. These are reported execution records; this source-only reviewer did not independently run them or prove their execution order.

ROOT subsequently reported its fresh independent gate: `92 passed, 1 inherited LangChain warning in 11.17s`, exit 0, chunk `71ffdc`; Ruff `5484b5`, formatting `f90561`, and strict mypy `ce8416` also exited 0. ROOT reports saving the raw results and hashes in `native-original-terminal-task-1-root-v2-terminal.json` and confirms no further source changes since the reviewed v2 diff. This supplemental runtime evidence is attributed to ROOT; this reviewer did not acquire runtime ownership or reread that artifact.

**Nonblocking inherited warning finding:** `.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17` emits `LangChainPendingDeprecationWarning`: “The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.” It appears in both the supplied correction RED and final GREEN records. This resolves v1's missing-warning-text limitation. The bounded delta does not touch that dependency/configuration, so this is an identified existing warning, not an established regression or a reason to expand this task. Strict mypy also reports existing unused configuration sections for `LocalAuthentication`, `Quartz`, and `Security`, with no source errors.

Cross-task publisher/continuity integration, broader Phase 1 completion, runtime handback claims, and unrelated passkey work **cannot be verified** by this review and are outside its verdict. Only this review document was updated; no production/test source, Git state, or runtime ownership was changed.

## Historical v1 summary

V1 required changes for one Important plan-mandated false-terminal branch and one Minor exception-cause regression. ROOT adopted both corrections; the v2 review above resolves them. The original v1 review follows unchanged as historical evidence, including its then-current limitations and verdict. Its saved beforeimage is also retained under `native-original-terminal-task-1-fix-before/.superpowers/sdd/native-original-terminal-task-1-review.md`.

# Native original-terminal Task 1 independent review — historical v1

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
