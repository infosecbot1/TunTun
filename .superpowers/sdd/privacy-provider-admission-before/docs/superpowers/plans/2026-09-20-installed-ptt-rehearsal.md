# Installed guest PTT offline rehearsal implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Steps use checkboxes.

**Goal:** Prove one actual installed guest PTT conversation offline with real authorities.
**Architecture:** Qualified in-memory physical boundary feeds one full installed integration test. Only external boundaries are substituted.
**Tech Stack:** Existing Python3.12/.venv, SQLCipher/head, asyncio, pytest, httpx.MockTransport.

## Global Constraints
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
- [x] Write an async qualification test before helper implementation:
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
- [x] Implement only physical boundary: patch production_ptt.SshPttBridge.connect
to return actual SshPttBridge over a queue-backed in-memory process owning a real
ReachyPttSession task. Patch TerminalPttInput to scripted START then SUBMIT only
after capture PCM was committed to the queue. Do not create a synthetic safety
receipt; the real edge session assembles it from successful synthetic media
cleanup. Buffer/media/clock/spawner shapes are in test_poc_ptt_loop.py. Use20ms
PCM16 capture and real monotonic loop time, no arbitrary sleeps.
- [x] Record decoded core/edge frames without secrets. Process close sends EOF
where needed and joins the edge task, never leaks tasks or relies on loop shutdown.
Keep byte framing/size/read/write semantics of SshPttBridge's production process
port. Read apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py completely for it.
- [x] Assert exactly one SAFETY_ACK and real frame directions. Add one bounded
qualification case for failure cleanup (event-gated caller cancellation or malformed
physical response) that verifies all owned edge tasks/input/processes close; do
not add a whole transport fault matrix already covered elsewhere.
- [x] Run the new qualification file, test_reachy_a05_talk_runtime.py, and only
test_poc_ptt_loop.py::test_direct_core_edge_loop_completes_for_terminal_and_reachy_local_modes
and ::test_faults_fail_closed_and_cleanup_owned_tasks once, plus scoped Ruff/format.
The existing standalone simulator subprocess case is outside this no-process
rehearsal scope. Self-review exact
boundary fidelity/ownership and save RED/GREEN results. No production edits.

### Task 2: Installed single-turn conversation rehearsal

**File:** Create tests/integration/test_installed_guest_ptt_offline.py.
**Report:** .superpowers/sdd/installed-ptt-task-2-report.md.
**Consumes:** install_offline_ptt_boundary(monkeypatch) and observation lists
defined in Task1 interface. Helper path tests.fixtures.offline_reachy_ptt.
Independent work: installed storage/authority fixtures, HTTP fixture and main test
may be authored while Task1 builds physical boundary; do not edit its files.
- [x] Read .superpowers/sdd/ptt-rehearsal-next-task-plan.md fully for exact seeds,
payloads and seams. Verify named existing helper/schema signatures before writing.
Write a synchronous test whose core call is:
```python
assert live_cloud_talk_gate_available() is True
dependencies = production_live_cloud_dependencies()
outcomes = asyncio.run(run_live_cloud_reachy_managed(
    dependencies, runtime=ReachyA05TalkRuntime(repository), turns=1,
))
assert outcomes == [PttSessionOutcome.COMPLETED]
```
Use actual function import paths/signatures verified in source; no fabricated
admission or managed-run delegate. Integration coverage may pass existing code;
do not invent a production defect merely to produce RED. Record actual first-run
failure, fixture corrections and any genuine production defect distinctly.
- [x] Build fully migrated private SQLCipher/head installed root and fixture-only
Keychain using installed_test_production_openai_runtime_identity. Seed distinct
SHA-derived Task1 roots, active owner/device and actual ProviderReviewV1. Obtain
real policy and sign/persist STT+TTS activation through actual production evidence
store. Use aware2026-09-20T04:00UTC and advance during disclosure, retaining exact
_SystemClock class and current resource checks. Never use the ordinary SQLite
identity fixture. Retain real container start/readiness/background cleanup/lease.
- [x] Replace only PosixLocalGuestDisclosurePrompt with yes input preserving real
collector/writer/consent. Capture3 ordered consent/presentation rows before any
OpenAI credential get, transport/client construction and HTTP send. Inspection
wrappers must call/return original constructors/delegates, not replace behavior.
- [x] Replace only OpenAI httpx.AsyncHTTPTransport with recording MockTransport
and schema-complete STT JSON/Responses SSE/PCM responses from the design input.
Reject any unexpected request locally, record method/path/model/store but never
credentials. Keep SDK, runtime identity client, adapters, gateway/routes/budget real.
- [x] Install Task1 physical boundary, seed private ACTIVE commissioning with
CORE_TERMINAL_TOGGLE and use actual ReachyA05TalkRuntime. Assert actual outcomes,
capture/playback, SAFETY_ACK and complete receipt; do not substitute supervisor.
- [x] Assert real durable session/provider_calls/reservations/cost ledger/reasoning
receipt identities and terminal statuses. Capture original production objects for
cleanup checks; all transports/tasks/factories close, process lease releases and
SQLCipher registry absent before final SQL reopen and again after dispose.
- [x] Ensure patches deny external operations before any production construction.
Use only private fixture paths and in-memory backend; no subprocess/network. Failure
finally must drain owned test tasks and dispose engines, without hiding a failed
assertion or suppressing production failure.
- [x] Run the new module and adjacent installed admission/production tests once
working; scoped Ruff/format. Report any production defect to root before changing
source. Do not weaken evidence/assertions or add compatibility fallback.
- [x] Self-review exact success/closure evidence; report limitations and all
commands/results/hashes. Root obtains independent task/final reviews and broad
covering verification. No commits or full readiness claim.


### Evidence-driven addition: Activation policy worker boundary

The real installed rehearsal revealed a production defect before provider access:
the guard returns a method-bearing policy snapshot through strict run_sync data
inspection. A separate disjoint repair owns only
services/providers/openai_speech_activation_commissioning.py and new
tests/integration/storage/test_openai_speech_policy_worker_boundary.py.
Use a real-UOW RED regression, preserve all policy/runtime identity validation,
and reconstruct the public snapshot after a data-only handoff. Do not weaken
repository result validation or the full rehearsal. This is a small compatibility
repair under the user's standing authority; no major design change.

## Root integration gate
Second observed production seam: installed disclosure writer selected action
parameter commitments, while identity event verification uses audit payload keys.
Root owns one import plus the writer argument in installed_live_cloud_production.py;
beforecopy preserved with baseline hash. This is the sole authorized overlap with
154 prior dirty files; all153 others must remain byte-identical. Full rehearsal
retains distinct key roots and real consent as the RED/GREEN regression. No stored
evidence rewrite, migration, verifier weakening or compatibility fallback.

- [x] Verify152 unaffected baseline hashes, exact2 authorized incremental overlaps, and original HEAD/index.
- [x] Independent task reviews and fresh integrated review Approved, no findings.
- [x] Run both new tests plus existing direct core/edge, installed, provider and
SQL lifecycle coverage; Ruff/format; inspect no owned tasks/connections remaining.
- [x] Finalize checkpoint/progress/handoff after integration review. Keep full goal active.

## Further evidence-driven bounded repairs

- Canonical PersonaBuilder inserted2LF rejected by unchanged Redactor. Replace
  only builder-owned separators with spaces; canonical assets/bounds/fingerprint
  inputs and all input control rejection preserved. Real RED->GREEN regression.
- Successful owned session cancel already terminalizes durable/context/safety;
  managed close then incorrectly reported incomplete. One private cancel-only
  acknowledgment publishes only after full owned success and consumes once, with
  failed/foreign/unfinished/internal-control cases stillFalse. No managed gate
  relaxation. Beforecopy preserves prior live_voice changes;13 real regressions.
- All6 component task gates Approved. Root final34-node selection839passed,
  1 conditional synthetic-corpus skip,2 inherited warnings.10Python static checks
  and4production strict scoped typing pass. Final integrated review Approved.

## Self-review
Tasks have disjoint ownership and exact handoff observations. User's parallel
work instruction permits simultaneous independent implementation. Test-only
boundary extraction is a small design choice already authorized. No commits,
installs or real-system authority are implied by workflow defaults.
