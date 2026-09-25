# Start UNKNOWN capture source handoff

Implemented only the three Python paths explicitly released by ROOT after fully reading `.superpowers/sdd/search-start-unknown-capture-repair-plan.md`. Read-only checks confirmed both new files absent and current start source exactly matched ROOT's authoritative beforeimage SHA-256 `b93b2ddaf9813ab17f01372f2fd05f00e0aedf67f34e1308a54ba255c1c056d2` before editing. The older pre-correction hash in the planning document was not used to overwrite ROOT's work.

No Python execution/import, runtime/tests, lint, formatting, Git, network, installed-state, robot, VPN, or subagent commands ran. ROOT owns all runtime and static verification. Existing ROOT baseline `95a14a` supplies behavioral RED; this handoff makes no GREEN claim.

## Frozen source

| File | Lines | SHA-256 |
| --- | --- | --- |
| `tests/integration/search/test_search_status_start_replay.py` | 703 | `37093991c686a204f6eec3fdab01c0a0bfc54a254475c5a0461ad9fcb5a2e301` |
| `tests/fixtures/search_start_unknown_capture_probe.py` | 215 | `7bcbad6a7798a60ddd3c94877cb723ae9b66958089f234da6c91f44e53a634eb` |
| `tests/integration/search/test_search_start_unknown_capture_faults.py` | 51 | `03b49995172e5bd9a6bdb7ce10f956eadf7b4ab55eb30d115b5d049bc6a5990a` |

Unchanged guards verified read-only:

- Capture: `a80e9f94b55926692d0b05f18d44e9b1ea7e3fe47535c4d0853d1489f4d6182b`.
- Owner: `d00c915034c012a607822e625637e698a4047f784a1414ceb6b682c782da3fcd`.
- Existing workflow probe: `09fb39b8e88d7af82598b6cf5091aba69621880d047993f4da00e13786cf90ff`.

## Source changes and retained contracts

The existing caller now retains only `[incomplete]` under its original test name and ID. Its actual commit, injected native close failure, committed/incomplete outcome, unresolved acknowledgment/lookup rejection, same-original reclose, committed acknowledgment, and successful read remain. Read-only beforeimage diff confirms no changes outside that caller. ROOT's independent corruption correction, all shared helpers and production, prior route/start and series probes, and separately inventoried UNKNOWN/validation cases are untouched.

The new `start_unknown` child enters the genuine database and unchanged start `_case` in one actual task. It preserves real installation, exact start token/original binding, actual repository callback, and native driver fault ordering: saved physical `Connection.commit` executes, then the retained `_DeliveryLost("native ambiguous commit")` is raised. Exception identity/type/args, actual native unknown/exit-complete/terminal release, both original unresolved acknowledgments/lookup refusals, and same-original reclose are required.

Native settlement detail: source `_ack` completes the attempt settlement when the native outcome is no longer active, even when logical acknowledgment remains unresolved. The probe observes and preserves that actual done/None-result settlement, exact attempt/original/token, and unchanged acknowledgment fields. It never fabricates a pending future or settles one itself. This respects the plan's conditional instruction to preserve whatever actual settlement is observed.

Separate local, owner, and capture-setup original lists retain exact identity/count/native-outcome witnesses. New full SQL observations use a separate retained original list allocated from the unchanged actual database factory; they never replace logical acknowledgment or contaminate source counts. Post-physical-COMMIT rows, cursor, phase/closing state, tracker fault, original lease/quiescent signal, source/provider/session/admission/context/subject, and custody roots are frozen and rechecked.

Only the real `_case.__aexit__` is scoped as the expected pending failure. It must raise exact `RuntimeError("search_capture_fixture_status_original_pending")`, recorded once in capture/database error lists. The probe requires no body release, no capture finish task, zero native manager operations, no database cleanup tasks, no cleanup request, unchanged non-retired status and healthy preexisting tracker state. The actual database finalizer must raise that same retained error by identity and perform no shutdown/dispose/unlink/release. No successful cleanup retry or fabricated manager failure is accepted.

The parent runs only this one scenario, without parent database fixtures, and requires exact normal child exit/reap, scenario/PID/parent-PGID JSON, preserved stderr, and retained scratch database. Timeout/kill fails. No `os._exit` or parent deletion. Source is frozen at handoff; no further edits without explicit ROOT instruction.
