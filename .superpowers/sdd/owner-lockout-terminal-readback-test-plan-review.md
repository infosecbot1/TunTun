# Owner-lockout terminal/readback appendix: independent source review

2026-09-24. Reviewed the complete 472-line appendix
`.superpowers/sdd/owner-lockout-terminal-readback-test-plan.md`, SHA-256
`2d942391a8364245bad059d96164334ebba615b76800041439753301d606dc9b`.
Checked against frozen main plan
`a7e728f05258bc6acd72e1dfbde9088e5c4732a5cf3aca70c87b91980f85c5da`,
accepted shared custody plan `4854c23d`, and actual shared helper
`32856b6a5bceec4db59adc9c01b7f8cea1ebbfc7f67a53882b4e7dc5bf8f55f8`.
Source-only: no Python, imports, tests, native operations, Git, network or source
changes. Only this review artifact is authored.

## Verdict

Accept the bounded four-case source recipe. No actionable P1/P2 found. This is
permission for ROOT-controlled test staging under the already stated coherent
dependencies, not runtime acceptance, full Tasks 1–3 acceptance, or approval of
a public recovery producer. Missing prerequisite modules/schema remain distinct
from meaningful behavioral RED.

## Concrete contract checks

1. **Exhausted native close, not paused success.** The child forwards the real
   async factory allocation, binding, commit and all three `AsyncUnitOfWork.aclose`
   calls. It raises only at the exact native's `_close_sqlcipher_base`, after the
   genuine commit has recorded `committed`. Actual `UnitOfWork.close` and
   `NativeTerminal.close_once` retain the still-open qualified connection/guard;
   the async original consequently cannot release its task or writer lock.
   Main `close_original` 2879–2901 exhausts three attempts, retains/quarantines
   that original, and sets the real lease denied. Main `finish` checks incomplete
   release before `_readback`. The test separately proves one original, zero
   readback calls, exact commit primary identity, actual committed/incomplete
   outcome, same allocating task for three closes, native worker identity,
   factory lock/owner/quarantine, ownership lease/global root and live guard/
   reservation/registry. The `>=3` native-call assertion is appropriate: the
   wrapper close and explicit native retry may both call the close hook during
   the first real async attempt.
2. **Cleanup refusal is exercised.** The real composed async fixture generator
   receives the operation primary through `athrow`, not a fabricated finalizer.
   Shared `_close_fixture`/`close_owner_custody` sees the actual unreleased
   original, preserves that exact primary, and refuses shutdown/disposal/unlink.
   The child checks retained custody, no shutdown task, no factory/engine closed
   claim, exact cleanup error and note, retained lease/original/native and the
   extant database before emitting its report. Its resources remain strongly
   rooted. No terminal flag, registry, guard, quarantine or ownership hold is
   cleared. Parent requires normal child exit and the exact report; timeout
   termination is explicitly a failure. It checks the retained file only after
   child exit and never opens an SQL observer while the original is held.
3. **Two entered readbacks.** Both forward genuine commit and then raise the
   same known primary. They require the committed original fully released before
   inspecting the second actual active readback original. A successful forwarded
   committed-effects check establishes reachability first. The unavailable
   branch executes SQL against a deliberately absent table and checks the real
   SQLAlchemy `OperationalError`. The conflict branch changes only replacement
   credential `origin` within that readback transaction, then invokes the real
   checker: main `_require_replacement_credential` 3775–3812 compares origin as
   immutable public material and raises the exact expected mismatch. It does
   not alter immutable lockout evidence or disable a trigger. Both require exact
   original-primary propagation plus the real secondary diagnostic, explicitly
   exclude setup-failure classification, and prove second-original rollback/
   full exit/release. Whole-database equality to the pre-injection committed
   snapshot proves rollback removed the local conflict; no repair UPDATE is
   substituted. Same-run replay leaves factors/replacement counts unchanged.
4. **Commit-before-effect.** The hook runs at the genuine first sync original's
   commit boundary, after final-writer effects exist but before forwarding real
   commit. It checks active outcome and actual replacement/receipt rows, then
   raises the known primary. Main's already-set `commit_attempted` drives real
   original rollback and exact-pending readback, not a false success. The test
   requires two genuinely rolled-back/released originals, the exact rollback
   note, whole-database restoration, zero durable candidate/receipt and unchanged
   recovery generation. A fresh same-run invocation succeeds once and the finite
   passive counters reflect one additional attempt rather than asserting that
   rolled-back Python call counts vanished.

## Scope and implementation boundaries

The child uses actual fixture `__wrapped__` functions and its absent request
parameter selects the main fixture's existing `pending_action` default. Shared
custody is installed before dispatch/migration/native opens; no synchronous
opener is laundered through a pretend async factory. Parent PID/process-group
checks are consistent with `start_new_session=False`. Normal process exit ends
the isolated retained-resource experiment; the report truthfully says
`cleanup_complete: false`, not successful native cleanup.

These cases do not test a persistent malicious credential writer or a vanished
native transport, and the appendix correctly does not claim either. The held
child is not evidence of in-process recovery; no such recovery is attempted.
Existing commit-lost-response, allocation/bind readback failure and rollback
families remain required retained controls. The separate closed-scope appendix
has no overlapping terminal/finalizer matrix. ROOT must still verify actual
staged source, finite runtime outcomes and retained temporary-artifact handling.
