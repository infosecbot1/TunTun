# Route/start closing capture source handoff

Implemented the four Python paths explicitly released by ROOT after full plan review and five-case behavioral RED. Existing baseline evidence is `.superpowers/sdd/search-route-closing-baseline-terminal.json`: ROOT's initial expanded gate `a77d8a` reached 129 passing cases then the first route close failure; ROOT's remaining four isolated cases (`2bb576`, `b87ac8`, `e53185`, `b88576`) each reached actual manager `SafetyBlockedError` with failure and teardown error. This task ran no Python, imports, runtime/tests, lint, formatter, Git operations, network, installed-state, robot, or VPN commands. No GREEN claim is made.

## Frozen source

| File | SHA-256 |
| --- | --- |
| `tests/integration/search/test_search_status_route_writes.py` | `507680b4c7d4a0d6c458377e1e5062cb5a6a2f48b20d7887265bb32c8acf225a` |
| `tests/integration/search/test_search_status_start_replay.py` | `d7c0ec6509ae32f0ddfbaad16a36feaf262c0485755d981ef05bfbd82babc5d6` |
| `tests/fixtures/search_route_closing_capture_probe.py` | `f11f95496d0341cdf9fea990747d27f897ecfdee31d10b8d30acdd5b6641c4cd` |
| `tests/integration/search/test_search_route_closing_capture_faults.py` | `89208fb6bac618d62731f4f99397ad1799929725b0492b45f6bd436ffd1983e0` |

Unchanged shared guard hashes verified by read-only SHA-256:

- `tests/fixtures/search_subject_capture.py`: `a80e9f94b55926692d0b05f18d44e9b1ea7e3fe47535c4d0853d1489f4d6182b`.
- `tests/fixtures/search_status_owned.py`: `d00c915034c012a607822e625637e698a4047f784a1414ceb6b682c782da3fcd`.

## Scope and retained evidence

Read-only diffs against `.superpowers/sdd/route-closing-before/` show changes confined to the two route caller parameter sets/bodies and removal of the one moved start caller plus its now-unused imports. No common database, owner, capture, route adapter/drain, start `_case`, or production body changed. The six normal route parameter IDs remain with their original foreign-task, plan/answer, superseded-ack, raw source, SQL, snapshot, cursor, and original-drain behavior.

New child scenarios map exactly to the five identified originals:

- `route_committed_read_exit_closing`: real adapter exit then close; keeps exact raw SQL canonical-source comparison, revision 3, original exit/count/identity, and adds no-write/full snapshot checks.
- `route_rolled_back_superseded`: keeps the genuine failed refresh proof and retained rollback before requesting close, as well as the subsequent lookup rejection.
- `route_rolled_back_closing` and `route_committed_closing`: retain actual source outcome, permit/input bytes, unchanged local adapter count, no writes, full snapshot/cursor equality, and real cleanup drain.
- `start_close_between_lookups`: keeps the worker/loop pause at actual verification, both owner lookups, read-only tripwires, exact completed read exit, no delivery, SQL and snapshot/cursor checks; unchanged `_case` performs its local original close and existing cleanup drain before genuine capture finish.

All original collections remain distinct and separately retained: adapter/start-local originals, owner originals, and capture setup originals. Probes check exact object identities, stable list counts, native outcome equality/exit completion, and terminal release after finalizers. The exact cleanup owner task, native `_Result`, real `AssertionError`, and still-pending cleanup settlement remain held in child module roots. The probe explicitly requires source-predicted cleanup `AssertionError` and exact args, not just a non-None error; ROOT runtime must establish that prediction.

Real finish failure is separately observed from the actual captured finish task by identity, exact `SafetyBlockedError` type/args, and repeated task result. Route database error custody is `[cleanup_error, finish_error]`; start unchanged `_case` causes `[finish_error]` first, then the probe registers the observed cleanup error as `[finish_error, cleanup_error]`. Exact real database finalizers must refuse with the corresponding first exception. Custody, active unfinished session, sticky fault, failed record, non-retired status, unchanged data/cursor/native originals, held lease/engine/pool/factory, and zero shutdowns are rechecked. No cleanup settlement is fabricated, no primary notes are invented, no fault is reset, and no real error is discarded.

The parent launches five exact children without creating parent database fixtures; requires normal exit code zero, exact scenario/PID/process-group JSON, retained scratch database, and successful reap. Timeout/kill is failure. No runtime/static verification was performed by this agent; ROOT owns formatting, lint, targeted 11-case GREEN and broad gates. Sources are frozen at handoff; no further edits without explicit ROOT instruction.
