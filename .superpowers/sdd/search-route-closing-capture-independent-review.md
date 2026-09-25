# Independent route/start closing containment review

Spec verdict: PASS for the four-file source repair.

Quality verdict: PASS. No actionable source correctness or maintainability findings. Runtime qualification remains ROOT-owned; the targeted eleven-case batch was live at assignment and no result is inferred.

Read the complete repair plan, exact review patch, final source manifest, source handoff, both authoritative beforeimages, current four source files, and relevant unchanged route rollback/drain, start case/read, shared owner/capture/database and native cleanup context. Used only read-only text/diff/SHA-256 inspection and wrote this report. No Python, runtime/import, pytest, lint, formatter, Git, network, installed-state, or subagent action was performed.

## Scope and retained original cases

Actual diffs against `route-closing-before/` agree with the frozen patch. Route changes are confined to removing four intentional cleanup cases from the two parametrized callers and their unreachable branches. Start changes remove its one intentional close-between-lookups caller plus its two unused imports. The adjacent corruption caller's SQL/snapshot assertions remain present despite the diff's shared-context alignment. Common route adapter/rollback/drain and start `_case`/read helpers are unchanged. No production path occurs in the bounded patch; unchanged shared owner/capture hashes are independently verified below.

The exact six normal route IDs remain: read-exit `[superseded]`, and lookup `[rolled_back-foreign_task]`, `[committed-superseded]`, `[committed-post_plan]`, `[committed-answering]`, `[committed-foreign_task]`. Their refresh, foreign-task completion/drain, plan/answer ownership, no-write, count, raw source, snapshot/cursor and original close assertions are preserved. `rolled_back-superseded` correctly moves because its failed-refresh branch deliberately requests cleanup; `committed-superseded` remains normal.

## Native oracle and containment findings

- `tests/fixtures/search_route_closing_capture_probe.py:58`: committed read-exit closure uses the actual adapter and real exit, filters by adapter-local original identity, restores the hook before drain, and preserves the revision-3 and exact canonical raw-source SQL oracle. It additionally requires one exact completed read original, zero observed writes, unchanged rows/cursor and actual committed route outcome.
- `tests/fixtures/search_route_closing_capture_probe.py:117`: both rollback paths reuse the genuine `_rolled_back` after-source/CAS failure, canonical raw source, native rollback/exit and retained-attempt checks. The superseded rollback scenario preserves its separate PermissionError/no-write/unchanged-row-and-cursor/retained-rollback proof before requesting closure. All three lookup scenarios retain original adapter counts and original resume rejection, then invoke the unchanged drain once in `finally`.
- `tests/fixtures/search_route_closing_capture_probe.py:167`: start retains the original actual worker verification and loop-side `stop` request. The second owner lookup checks prior verification and full native read exit; the complete read-only tripwires, two lookup count, no delivery, SQL shape and snapshot/cursor oracles remain. The extra retained lookup occurs before instrumentation and does not replace the original two instrumented lookups. The actual start outcome and one added read original are checked explicitly.
- `tests/fixtures/search_route_closing_capture_probe.py:238`: route enters the existing owner; start enters the unchanged `_case`, preserving its combined local-original drain and owner/capture finish. All entry/body/finalization operations run inline in the actual probe task. Capture selection is by exact database/record/owner-original identities. The later identity-based custody membership check is appropriate.
- `tests/fixtures/search_route_closing_capture_probe.py:283`: adapter/start-local, owner and capture-setup lists must be three distinct collections with disjoint exact originals. Frozen witnesses preserve list lengths, original identities, complete native transaction outcomes and terminal release through both genuine finalizers. No collections are merged to obtain matching counts.
- `tests/fixtures/search_route_closing_capture_probe.py:38`: cleanup is the actual `_request` result and its exact owner task/settlement are retained. `_cleanup_failure` requires the actual completed native `_Result.error`, exact AssertionError type/args and still-pending settlement. This correctly reflects the unchanged drains, which await the cleanup owner directly and never call the settling `_wait`. There are no fabricated primary notes or settlement results.
- `tests/fixtures/search_route_closing_capture_probe.py:302`: route records its real cleanup error before exiting the owner, yielding `[cleanup_error, finish_error]`. At line 334 the genuine owner finalizer must produce the actual captured finish task's SafetyBlockedError by exact object identity/type/args, also checked through repeated task result.
- `tests/fixtures/search_route_closing_capture_probe.py:345`: start lets unchanged `_case.__aexit__` perform native cleanup drain and real capture finish first. The probe requires `[finish_error]` before observing/registering the actual cleanup error, yielding `[finish_error, cleanup_error]`. It does not intercept or reorder that lifecycle. Both paths retain exact task order `[cleanup_owner, finish]` and capture errors `[finish_error]`.
- `tests/fixtures/search_route_closing_capture_probe.py:306`: repeated retained-state checks require sticky cleanup fault, closing/CLEANUP_FAILED/nonretired record, released body but active unfinished captured session, unchanged provider/context/subject/source roots, original witnesses, SQL/cursor and pending settlement. The real database finalizer at line 360 must raise the correct first native error by identity: cleanup AssertionError for route, finish SafetyBlockedError for start. Existing `_database_roots` proves held lease, same engine/pool/factory, persistent database and no shutdown; registration state is separately preserved. No fake cleanup, reset, error discard, retry, dispose or unlink is introduced.
- `tests/integration/search/test_search_route_closing_capture_faults.py:26`: parent has only `tmp_path`/scenario fixtures and standard process facilities. Communication/reap is bounded, timeout/kill fails, exact scenario/child PID/parent PGID JSON is required, and both in-context and post-context checks require normal return code zero before acceptance. Retained database material and stderr are preserved. Child global roots survive through normal `asyncio.run`/interpreter termination, with no `os._exit` escape.

ROOT's combined-context edits preserve evaluation and unwinding order; expected-exception scopes contain only native operations, with proof assertions outside them. No source correction is requested.

## Final frozen hashes

All four current source hashes match `search-route-closing-capture-source.sha256`:

| File | SHA-256 |
| --- | --- |
| `tests/integration/search/test_search_status_route_writes.py` | `507680b4c7d4a0d6c458377e1e5062cb5a6a2f48b20d7887265bb32c8acf225a` |
| `tests/integration/search/test_search_status_start_replay.py` | `d7c0ec6509ae32f0ddfbaad16a36feaf262c0485755d981ef05bfbd82babc5d6` |
| `tests/fixtures/search_route_closing_capture_probe.py` | `e232233bfb6fe44733382cf2c5ed91c78d4a10557c7aeb04ab07dad279295b62` |
| `tests/integration/search/test_search_route_closing_capture_faults.py` | `89208fb6bac618d62731f4f99397ad1799929725b0492b45f6bd436ffd1983e0` |

The final manifest supersedes the implementation handoff's earlier probe hash. The handoff's fresh shared guards match current source: capture `a80e9f94b55926692d0b05f18d44e9b1ea7e3fe47535c4d0853d1489f4d6182b`, owner `d00c915034c012a607822e625637e698a4047f784a1414ceb6b682c782da3fcd`. The proposal's older capture hash is not the release guard. Beforeimages match the proposal: route `5ed9c3a8bb3ae75847076caae80b353c551aee58d68ec81abf8a6123c6166fdc`, start `e9a416ff86514545d7e424ef312cb487fb86b15dc6cce9de27cdde2384ec9882`.

The handoff reports ROOT's behavioral RED evidence; this reviewer did not run or independently reclassify it. No GREEN or broader activation claim is made. The separately inventoried UNKNOWN/pending-start case remains outside this five-case repair.
