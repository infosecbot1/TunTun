# UNKNOWN entry containment — final independent evidence review

Spec verdict: PASS for the released UNKNOWN containment checkpoint and preserved 72 controls.

Quality verdict: PASS for the reviewed source and completed bounded evidence package.

No blocking or nonblocking findings. The recorded result is 73 distinct passing tests across 11 terminal execution groups. Acceptance remains limited to genuine UNKNOWN close/finalizer refusal containment; successful session/database cleanup, production release, home and Phase 1 acceptance are not established.

## Evidence identity and source-to-run binding

Read all final execution commands and raw chunks, the collection artifact, coverage witness and controller chronology. Independently verified these SHA-256 values:

- Final terminal package: `8e60ff2effe2d702eed929a54b4a9e1581607b3781046256a2f377fde00034b6`.
- Collection terminal: `bce8597f6441f5417ce7e17154dc4de71f08ace47ae7899de9a4d0bd7858013f`.
- Coverage witness: `3ebe6d04a30399f7ffeb2faedfe976e9618372791b95f094386c1e70a9264565`.
- Qualification recipe: `341fe9e39e4bd78dd146a79f720fd6fee1a5632b4204c5addb3ac3679c9cd763`.
- Execution chronology: `d13833634b7f3e32898f647a76123895d9291016de65d7108fe6a018a6b89902`.

The final package explicitly binds caller `267829776a8c5ef427d2e62dc307f15ef951f577a8abd793509876b97d3f7a20`, fixture `0a51a97dfb01bbab36c6c6d9e06b4f7f7dfd34cb8618a7f3f4b2a2cc3be297f0`, source manifest `d1a0ba1d7cfd691715831d93acd4dcb0910239acd5535692bc759df7a6d2cece` and prior independent source review `6d3d7a29d7bf2108b2c2a905077f4f9b239c0050e4b1b5f0064b9e5187fdfa63`. The source review and authoritative patch `02ebf8974a9dfc4554ef3d705f13d4a0a6bb69e3592c4dc5bff4843cb72e7692` remain byte-identical. This reviewer rechecked all 58 manifest entries successfully, including the exact caller/fixture bytes; no post-review source change is present.

Using only jq text processing, independently inverted the three unique additions from the actual current caller with the saved edit map. The resulting stream hashes to exact beforeimage `234265dec686be50c6c0e8e6c5cda53caf52a792e42f356ca2f5afed5b1d1b8a`. Saved beforeimage and reconstructed file compare exactly and are each 58,185 bytes. This independently confirms preservation rather than relying on replacement of the original body with an expected copy.

The durable protected-source witness in the chronology records command/raw chunk `dda18f`, exit 0. A fresh read-only checksum verification matched all five entries: native async UoW `6a0fb07c...`, route authorization `18f2e2fb...`, status writes `b20942e1...`, operation handoff `14bc25e7...`, and database-root helper `e99f421b...`. ROOT records these as matching its earlier protected witness `751b08`; the earlier unchanged comparison is controller evidence, while the current match was independently verified here.

Every final execution command and node array exactly equals its corresponding qualification-recipe entry. Each of the 11 separately persisted raw terminal artifacts exactly matches the command and raw chunks embedded in the consolidated final package. The collection command/raw also match their standalone artifact. This is a consistent recorded source/run binding, not a claim that this reviewer independently observed the executions live.

## Complete terminal outcomes

All rows ended with exit code 0 and exactly one recorded warning.

| Group | Launch / session | Terminal chunk | Passed | Pytest duration |
| --- | --- | --- | ---: | ---: |
| UNKNOWN singleton | `5692d4` / `56791` | `83c3aa` | 1 | 4.60s |
| Factory | `245f65` / `87326` | `17c27a` | 1 | 4.70s |
| Route14 | `749079` / `10283` | `750872` | 14 | 48.84s |
| Closing12 | `778dac` / `68392` | `6bb2a1` | 12 | 33.99s |
| Policy8 | `e60246` / `57121` | `7d4eb7` | 8 | 22.28s |
| Policy13 | `a07f61` / `71189` | `a1fb23` | 13 | 9.08s |
| Answer9 | `967e42` / `11510` | `916778` | 9 | 33.65s |
| Components6 | `92c25a` / `61221` | `b05db4` | 6 | 12.14s |
| Constructor | `2bf230` / `94922` | `a50c09` | 1 | 4.79s |
| Partial | `f9b1ac` / `90076` | `a99c0b` | 1 | 4.83s |
| SQL | `d8fbe4` / `49040` | `3e5c47` | 7 | 28.07s |

The raw chunks contain no failed, errored, skipped, deselected, xfailed, xpassed or timed-out result. Each group's only recorded warning is the existing `LangChainPendingDeprecationWarning` at `langgraph/checkpoint/base/__init__.py:17` concerning the future `allowed_objects` default. It is visible, not suppressed, and does not invalidate these assertions. This is not a warning-free result.

All commands use a new explicit scratch directory, `PYTHONDONTWRITEBYTECODE=1`, Python `-B`, and disabled pytest cache. The common controller checks at least 512 MiB scratch availability, gives each pytest group 180 seconds, starts its process group separately, and contains an exceptional kill/reap path bounded by another 10 seconds. Recorded success does not exercise or independently qualify that exceptional path. The unchanged child launcher additionally bounds its child communication to 40 seconds with a 5-second reap bound; the UNKNOWN child must finish all assertions, exit zero, emit the exact scenario/PID/process-group receipt and leave the scratch database file present. No timeout or interruption occurred in the supplied outcomes. ROOT's reported final available disk value is 15,437,224 KiB; this review did not independently sample disk space or treat that report as a test pass.

The chronology is explicitly ROOT's witnessed tool-call ledger, not independently timestamped execution telemetry. Its launch/terminal/session references all agree with the raw artifacts. Its ordering places source-review read/runtime release before UNKNOWN, UNKNOWN terminal `83c3aa` before controls, and every completed control before collection. Tracking its launch/terminal edges yields at most two live execution groups and none remaining. The aggregate JSON groups UNKNOWN last for presentation; that array order is not used to infer chronology.

## Exact coverage and preserved controls

Independently compared parsed IDs, not only reported totals:

- The 11 execution node arrays contain 73 entries and 73 unique IDs.
- Collection `2a5617` / session `75737` / terminal `5eeb20` exits 0 and reports 73 tests collected in 1.29s, with the same known warning. Its raw ID set exactly equals the execution union, with no missing or extra IDs. Collection is not counted as passing execution.
- The final package's embedded collection and collected-node array exactly match the standalone collection evidence.
- Prior accepted 72-control package `.superpowers/sdd/search-route-entry-partial-sql-final-terminal.json`, SHA `bd2c5c6c84ca0efaebba0cda1416624ef0a5e892ec7f817dcc4d544da7c937aa`, contains exactly 72 nodes. All 72 are present once in the final union; the sole addition is `test_owned_route_unknown_commit_retains_original_without_finish_or_replay`.
- The SQL command runs the whole `test_owned_route_sql_fault_rolls_back_every_destructive_stage` parametrization. All seven IDs occur exactly once in collection and execution coverage: `provider_call_close`, `reservation_release`, `marker_delete`, `index_delete`, `canonical_delete`, `current_cas`, `outbox_insert`. Terminal `3e5c47` reports seven passes.

Thus the final result is UNKNOWN 1 plus preserved controls 72, executed once per listed ID in this checkpoint. No positive collection result or prior checkpoint pass was added to the 73 execution count.

## Acceptance boundary

The unchanged source reviewed in `search-route-entry-unknown-source-review.md` distinguishes native route error C, producer cancellation and capture error E; preserves the original commit injection and SQL/body assertions; retains UNKNOWN transaction/candidate/lease/graph/inventory custody; and invokes the genuine normal database finalizer once outside the close-error catch. The now-passing singleton qualifies those assertions in the recorded environment. In particular, fixture lines 373-395 require exact E (`RuntimeError("search_capture_fixture_status_original_pending")`) to be the sole genuine capture/database error, distinct from C and cancellation, and to be rethrown identically by finalization with all roots retained. Fixture lines 258-300 continue to require no body/session release, no finish task and no shutdown/added cleanup tasks. The pass therefore proves containment of the genuine refusal, not repair, replay, acknowledgment or successful cleanup of UNKNOWN.

The original RED `4054e56f65b9db37766f04728c1a966ebd17deaddb34237154b1d848b0dcfa54` remains historical negative evidence (one failure and one teardown error); it is not counted as GREEN. The authorized runtime requirements that were pending at the source gate are now satisfied by the singleton and 72-control evidence. No additional test execution is required for this scoped checkpoint. Wider production/home/Phase 1 outcomes remain outside this acceptance.

This reviewer performed only artifact/source reads, text comparisons and checksums, and wrote only this report. No imports, tests, collection, lint/format, source changes, Git, installation, network, external/native database operation, robot/VPN or deletion was performed.
