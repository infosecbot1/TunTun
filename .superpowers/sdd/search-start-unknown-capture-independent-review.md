# Independent start UNKNOWN containment review

Spec verdict: PASS. Quality verdict: PASS. No actionable source defects found in the exact three-file repair.

Reviewed the repair plan, final patch/manifest, source handoff, current probe/parent/start caller, corrected authoritative beforeimage, and actual status `_ack`/capture/database semantics. Read-only source/diff/hash inspection only; this report is the sole write. No Python execution/import, runtime/test, lint, formatter, Git, network, installed-state or subagent actions.

## Findings and preserved contracts

- The actual start-file diff against `start-unknown-before/` changes only `test_native_unknown_or_incomplete_start_never_grants_lookup`: `[unknown]` moves out, `[incomplete]` retains its original name/ID, actual commit/injected native close error, committed but incomplete exit, unresolved acknowledgment/lookup rejection, same-original reclose and subsequent genuine committed acknowledgment/read success. ROOT's preceding two-case corruption-oracle correction remains intact. Shared helpers and production are outside this delta.
- `search_start_unknown_capture_probe.py:89` preserves genuine installation, exact issued start token and retained original, actual binding/repository callback, and the physical driver COMMIT followed by delivery loss. The fault is installed only after the real write callback; it is not an above-async-commit loss that would incorrectly yield a known committed result. Exact exception identity/type/args, native unknown/exit-complete/terminal release, both unresolved acknowledgment/lookup refusals and reclose of the same original remain explicit.
- `search_start_unknown_capture_probe.py:118` correctly distinguishes completed settlement from unresolved logical ownership. Native `status_writes.py::_ack` clears the attempt/original only for a resolved result, but independently completes settlement with `None` whenever the native outcome is non-active. For UNKNOWN, therefore, the real future is done/None while the exact attempt/original/token remain held. The probe observes and preserves this; it neither fabricates pending settlement nor manually settles it. This appropriately resolves the plan's conditional settlement wording against authoritative native code.
- `search_start_unknown_capture_probe.py:129` freezes post-physical-commit SQL and cursor, not pre-commit rows. Local start, owner and setup lists remain distinct with exact count/object/native-outcome witnesses. The separate observation-original list at line 25 retains each real original before entry and does not alter those inventories or confer acknowledgment authority. Native observation exits/releases are checked after repeated reads.
- `search_start_unknown_capture_probe.py:147` preserves actual source/provider/session/admission/context/subject/process roots, exact unresolved status original/token/settlement, body lease/quiescent signal, healthy tracker state, nonclosing/nonretired record, original outcomes/counts and unchanged SQL/cursor. Rejected lookups cannot allocate replacement originals or deliver authority.
- `search_start_unknown_capture_probe.py:187` scopes the expected pending error to the actual unchanged `_case.__aexit__` call. It requires exact `RuntimeError("search_capture_fixture_status_original_pending")`, recorded once by identity in capture/database errors, no capture finish task, no body release, no cleanup request, zero manager operations and no database cleanup tasks. A fabricated manager failure or cleanup success could not satisfy these assertions.
- `search_start_unknown_capture_probe.py:198` invokes the real database finalizer outside an active exception handler and requires that same retained pending error by identity. Subsequent checks preserve held lease, original factory/engine/pool, zero shutdowns, registration flag, exact capture/status roots and data. No successful retry, fault clear, status repair, tracker retirement, dispose or unlink is introduced.
- `test_search_start_unknown_capture_faults.py:16` uses only the parent scratch fixture and process facilities. It requires the exact normally reaped zero-exit child plus exact scenario/PID/parent-PGID JSON, retained database file and preserved stderr. Timeout/kill fails. Child roots remain global through normal interpreter exit; no `os._exit` or parent deletion is used.

ROOT's combined-context formatting preserves ordering and keeps proof assertions outside expected-exception scopes. No correction is requested.

## Verified final freeze

| File | SHA-256 |
| --- | --- |
| `tests/integration/search/test_search_status_start_replay.py` | `37093991c686a204f6eec3fdab01c0a0bfc54a254475c5a0461ad9fcb5a2e301` |
| `tests/fixtures/search_start_unknown_capture_probe.py` | `28d6b4e0d3116a988445e61df5c501817c9b1116611a75e3c8256d323150bd5c` |
| `tests/integration/search/test_search_start_unknown_capture_faults.py` | `03b49995172e5bd9a6bdb7ce10f956eadf7b4ab55eb30d115b5d049bc6a5990a` |
| Corrected start beforeimage | `b93b2ddaf9813ab17f01372f2fd05f00e0aedf67f34e1308a54ba255c1c056d2` |

All three current hashes match the final manifest; its probe hash supersedes the preformat handoff. Unchanged guards also match: shared owner `d00c915034c012a607822e625637e698a4047f784a1414ceb6b682c782da3fcd`, capture `a80e9f94b55926692d0b05f18d44e9b1ea7e3fe47535c4d0853d1489f4d6182b`, workflow probe `09fb39b8e88d7af82598b6cf5091aba69621880d047993f4da00e13786cf90ff`.

ROOT reports lint `f9ab93` and formatting `f94240` passed. Targeted two-case gate `74302` and separate inventory `90384` were live at assignment; no outcome is inferred. ROOT's accepted series fifteen-case result is separate evidence, not a substitute for this repair's runtime gate.
