### Spec Compliance

- ❌ Issues found: unstarted borrowed coroutine disposal is incomplete at `apps/core/src/tuntun_core/services/poc/session_supervisor.py:1537` and `:1913`; a genuine teardown-observer error can escape the required coverage fault at `:2298`. Both were confirmed with focused offline diagnostics against the frozen code.
- ✅ The optional phase shares its exact attachments with the supervisor guard (`session_supervisor.py:330`); binding occurs inside the initialized run body before its first await, and the interrupt check precedes normal turn work (`:390`). Cleanup requests synchronously preserve the original anchor and stronger signals (`:1837`).
- ✅ Provider disposal has a distinct ticket installed before execution (`session_supervisor.py:813`), successful media transfers into `_playback` before ticket completion (`:842`), and actual late wiping plus pointer release execute inside the completion processor (`:1375`). Final teardown uses the tracked creation helper and has a same-body creation-failure fallback (`:456`).
- ⚠️ Full connected production acceptance, exact attachments in both production guards with native authority `None`, caller close-before-session ordering, and preserved requester self-join checks span other tasks and cannot be accepted from this packet. Registry capacities and passive behavior are not modified here; their complete verification remains with the registry review. Search handoff, router/global privacy coverage, full Phase 1, and home qualification remain open.

### Strengths

- `tests/unit/poc/test_session_supervisor.py:4631` exercises the actual cancellation-suppressing provider Task and actual bytearray, withholding only late callback dispatch. It asserts pending drain before actual disposal and qualification after wiping.
- `tests/unit/poc/test_session_supervisor.py:4841` provides useful default/eager success controls alongside callback rejection, capacity, and startup-hook faults; successful playback bytes must survive transfer and are consumed before final clearing.
- `tests/unit/poc/test_session_supervisor.py:5095` uses the real phase/session/coordinator cleanup path before binding and during final ACK. It checks matching capability identity, no premature reconciliation, and ACK behavior.
- `session_supervisor.py:598` separately observes original Future-returning operations; `test_session_supervisor.py:4987` checks the meaningful early-returning Future case and its later close error.

### Issues

#### Critical (Must Fix)

- None identified in this task-scoped review.

#### Important (Should Fix)

1. **Dispose the underlying send and provider-close coroutine when their wrappers never start.** `apps/core/src/tuntun_core/services/poc/session_supervisor.py:1537` passes `admit()` to `_create_task`, but that helper only closes `admit`; it never closes the `operation` created by `bridge.send` at `:1521`. The equivalent provider-close wrapper at `:1913` has the same omission. The bridge/input/quarantine close paths already have explicit unstarted-candidate cleanup, but these two paths do not. A focused diagnostic rejected `core-ptt-wire-send` creation specifically for a real PCM frame: `run` returned `cleanup_incomplete`, the actual send coroutine remained `CORO_CREATED`, `tracker._fault` was `None`, and `seal_turn(...).require_drained()` succeeded. The coroutine frame still owns the encoded media argument. A separate provider-close creation rejection also left its actual close coroutine `CORO_CREATED`, although that path correctly faulted `source_close_unproven`. Add candidate disposal for creation failure and cancellation before wrapper entry, guarded by coroutine state so a live foreign coroutine is never closed. Verify both send and provider-close paths, including the registry result and absence of unawaited-coroutine warnings.

2. **Do not let another pending owner mask a real teardown-observer failure.** `apps/core/src/tuntun_core/services/poc/session_supervisor.py:2298` faults incomplete teardown only when all runtime/provider/cleanup work has already settled. Consequently, an actual pipeline quarantine-observer error at `:2237` is not sticky if the provider is still live; its tracked callback only consumes the outcome. When that provider later finishes and is wiped, the registry can qualify despite the failed teardown proof. A focused diagnostic used the existing real cancellation-suppressing provider fixture with `observe_quarantine` raising `RuntimeError`: supervisor outcome was `cleanup_incomplete`, coverage fault remained `None`, and `drain.wait` qualified after provider disposal. Fault actual cleanup/observer errors independently of other pending owners, including errors that arrive after teardown returns. Preserve healthy pending behavior for the distinct case where retained work simply has not settled yet.

#### Minor (Nice to Have)

- `.superpowers/sdd/ptt-operation-lifetime-task-4-report.md:84` reports a pre-existing LangChain pending-deprecation warning, and `:96` reports an unused mypy override note. These are not introduced Task 4 regressions, but the reported validation output is not pristine. Track their existing owners separately rather than treating them as new acceptance evidence.

### Concrete Checks and Scope

- Reviewed the immutable incremental packet against the captured baseline at HEAD/base `f779ee813929fdcf142d4adc681d2704c83f3a09`, not the whole dirty branch. The initial combined tool output was truncated; subsequent bounded reads recovered the omitted diff sections.
- Read only the cut-off `_writer` and `_teardown` functions separately to judge candidate disposal and late teardown failure handling. No other changed implementation/test function was independently reread.
- Named cross-component risk: a startup hook might run after execution or lose cleanup on failure. Checked `deadlines.py:433`, `deadlines.py:452`, and `operation_tasks.py:42`: tracked creation gates execution until attachment/hook registration, and unstarted helper cleanup closes the coroutine directly passed to it. This confirms why nested candidate cleanup remains the supervisor's responsibility.
- Named cross-component risk: a processor could discharge before actual disposal. Checked `operation_lifetime.py:503`: ticket completion requires the retained Future to be done and removes its obligation only after synchronous processing succeeds. The registry itself does not consume results or run/cancel task work.
- Named cross-component risk: phase replay might bypass initialized state or change the cleanup anchor. Checked `ptt_execution.py:113` and `:128`: binding replays a saved request through the synchronous supervisor method, and the phase preserves the first requested timestamp.
- Did not rerun the reported 529-test suite, Ruff, format, or mypy checks. Ran only three focused offline diagnostics for the specific untested doubts above: provider-close Task creation rejection; PCM-send Task creation rejection; actual quarantine-observer failure alongside a late provider. Each diagnostic cleaned up its deliberately held coroutine/provider afterward.
- SHA-256 verification before and after diagnostics matched `task-4-v1-hashes.json`: supervisor `a083209f70b149c394bd8e3032b53978ca7fd7ae6fa2c9ef574faec839b6e644`; test file `3a432802202e2b5d0f64cb0ebafa6fdec47dd1200a73dc629cd54ca268ffa9bc`. No implementation fixes or Git writes were made.

### Assessment

**Task quality: Needs fixes.** The retained-provider transfer/disposal design and its behavioral controls are strong, but two confirmed failure paths still allow incomplete cleanup obligations to coexist with successful drain qualification. Resolve these cases before approving Task 4 or claiming connected production acceptance.
