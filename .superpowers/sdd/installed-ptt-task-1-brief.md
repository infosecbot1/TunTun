# Global Constraints
- Preserve real installed container, SQLCipher/head, runtime identity/activation, consent, OpenAI SDK/adapters, gateway/budget, core/edge PTT framing and safety.
- Substitute only private paths/time, in-memory Keychain backend, human input, HTTP transport and physical byte/media boundaries.
- Never fabricate readiness, consent, session finish, provider success, safety receipts or whole-turn outcomes in the full installed test.
- Real SshPttBridge and ReachyPttSession must exchange the normal safety receipt/ACK.
- No network/listeners/subprocesses, hardware, real installed DB/secrets/Keychain/provider calls, installations, staging, commits or git mutations.
- Existing .venv only; temporary synthetic SQLCipher, receipt keys and commissioning evidence only.
- Preserve all154 prior dirty files byte-identically; initially create test files only. Report any demonstrated production defect before widening ownership.
- All event-gated tasks, transports, sessions, factories, engines and leases must drain/close on success and failure.
- A passing rehearsal is not live home readiness or full Phase1 completion.

### Task 1: Real core/edge protocol over in-memory physical boundary

**Files:** Create tests/fixtures/offline_reachy_ptt.py and tests/integration/test_offline_reachy_ptt_boundary.py.
**Report:** .superpowers/sdd/installed-ptt-task-1-report.md.
**Interfaces produced:**
```python
def install_offline_ptt_boundary(monkeypatch: pytest.MonkeyPatch) -> OfflinePttBoundary: ...
# returned instance has these observation lists:
# bridges: actual SshPttBridge; inputs: scripted input with .closed;
# processes: in-memory process with .closed, .close_calls, .core_frames, .edge_frames;
# media: boundary media with .playback: list[bytes];
# edge_tasks: asyncio.Task[PttSessionOutcome]; edge_outcomes: PttSessionOutcome.
```
Keep helper single-purpose, no SQL/provider monkeypatching.
- [ ] Write an async qualification test before helper implementation:
```python
boundary = install_offline_ptt_boundary(monkeypatch)
repository = private_repository(tmp_path)
publish_state_with_status(repository, ReachyA05StateStatus.ACTIVE)
outcome = await ReachyA05TalkRuntime(repository).run_fake_turn()
assert outcome is PttSessionOutcome.COMPLETED
assert boundary.edge_outcomes == [PttSessionOutcome.COMPLETED]
assert len(boundary.bridges) == 1
assert boundary.bridges[0].final_safety_receipt.is_complete()
assert boundary.bridges[0].final_outcome is PttSessionOutcome.COMPLETED
assert all(task.done() for task in boundary.edge_tasks)
assert all(item.closed for item in boundary.inputs)
assert all(item.closed and item.close_calls == 1 for item in boundary.processes)
assert b"".join(boundary.media[0].playback)
```
Use real private_repository/publish_state_with_status helpers; ensure terminal-toggle
input fixture. Record the absent-helper failure, not as a production regression.
- [ ] Implement only physical boundary: patch production_ptt.SshPttBridge.connect
to return actual SshPttBridge over a queue-backed in-memory process owning a real
ReachyPttSession task. Patch TerminalPttInput to scripted START then SUBMIT only
after capture PCM was committed to the queue. Do not create a synthetic safety
receipt; the real edge session assembles it from successful synthetic media
cleanup. Buffer/media/clock/spawner shapes are in test_poc_ptt_loop.py. Use20ms
PCM16 capture and real monotonic loop time, no arbitrary sleeps.
- [ ] Record decoded core/edge frames without secrets. Process close sends EOF
where needed and joins the edge task, never leaks tasks or relies on loop shutdown.
Keep byte framing/size/read/write semantics of SshPttBridge's production process
port. Read apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py completely for it.
- [ ] Assert exactly one SAFETY_ACK and real frame directions. Add one bounded
qualification case for failure cleanup (event-gated caller cancellation or malformed
physical response) that verifies all owned edge tasks/input/processes close; do
not add a whole transport fault matrix already covered elsewhere.
- [ ] Run the new qualification file, test_reachy_a05_talk_runtime.py, and only
test_poc_ptt_loop.py::test_direct_core_edge_loop_completes_for_terminal_and_reachy_local_modes
and ::test_faults_fail_closed_and_cleanup_owned_tasks once, plus scoped Ruff/format.
The existing standalone simulator subprocess case is outside this no-process
rehearsal scope. Self-review exact
boundary fidelity/ownership and save RED/GREEN results. No production edits.
