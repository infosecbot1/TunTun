# Task 1B: actual runner protocol-exit regression matrix

Test-only parallel slice of provider-stream-close Task1 Step3. Own ONLY new
tests/integration/providers/test_stream_protocol_cleanup.py and report
.superpowers/sdd/privacy-stream-close-task-1b-report.md. No production/shared edits.

Use actual AttemptRunner with existing RecordingBudget/RecordingTurnAttempts/
RecordingRouteAuthorizer/FakeClock and _tts_template from test_attempt_runner.
Custom synthetic AsyncIterator with an explicit close counter/event history must
not self-close when anext fails, so missing owner close is observable. No mock
runner/accounting/completion. Preserve production public AsyncIterator contract.

Cases: malformed chunk type; request/sequence mismatch; empty nonfinal; final
with bytes or without preceding payload; missing terminal; extra item after final;
lookahead ordinary/typed/transient/cancellation errors; ordinary exception injected
with athrow at payload yield; __aiter__ failure closes acquired source; distinct
source/iterator keeps existing consumption but closes iterator then source once;
iterator without aclose remains legal and follows accounting. On all close-success
error exits, assert actual close precedes one financial terminal pair and turn
completion, stable expected exception and no retry after payload. For aiter failure
assert source closure then terminalization. For distinct identities assert each
once, no hashing/equality dependency. Use no GC or elapsed sleeps.

Canonical ordering assertion may be recorded directly by provider close:
```python
async def aclose(self):
    assert not budget.terminal_pairs
    assert not attempts.completed
    self.close_count += 1
```
After request termination assert close_count==1, actual budget terminal pairs==1,
attempts.completed==attempts.tracked and all_completions_after_budget_commit.
For success final marker, assert these before exposing final. Factory/close-failure/
repeated-cancel races belong to Task1 worker; do not duplicate them.

New tests should first demonstrate at least one missing-close behavioral RED on
pre-refactor source if it remains available; source is actively being repaired, so
do NOT revert/patch it to manufacture RED. Parent already has required actual
behavioral RED for runner and pipeline. Record whether your cases encounter old,
transitional or finished source honestly. Test creation does not grant source edits.

Use apply_patch. No Git writes, dependencies, live network/listeners/browser/SSH/
VPN/provider/Reachy/installed DB/credentials. Existing offline tools/private fixtures.
Ensure finally cleanup closes test resources and joins created tasks on failure.
Run focused module while iterating; final command includes existing
tests/integration/providers/test_attempt_runner.py. Ruff/format new file. Report
commands/output/changed file/concerns then freeze. If runner is still transitional,
send specific findings to parent and wait for source stability before final gate.
