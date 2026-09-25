# Partial-entry and SQL containment: independent evidence review

Spec: PASS (final task-scoped source/evidence acceptance). Quality: PASS (final task-scoped source/evidence acceptance). The exact 72 distinct positive nodes passed across ten terminal groups on the unchanged frozen source. No actionable finding was identified. Acceptance is limited to the partial1/SQL7 test-containment repair and its 64 controls: contained genuine failed finalization, not successful native cleanup or broader delivery. The immutable source review remains `4a15fe7e37547b6edec9257738d2190fcf1590de0cf1f2b093b4e7a9ee430d9a`; this document does not revise it.

## Reviewed terminal artifacts

Read the complete partial, SQL, and collection raw artifacts, including recorded commands, manifest bindings, launch/session records, all output chunks, terminal exit codes and warnings. Read the complete coverage witness. Independently computed hashes match:

| Artifact | SHA-256 |
| --- | --- |
| `search-route-entry-partial-sql-partial-terminal.json` | `317542f3082e7d18b2695c9a04c2984a40623960f3fdcfc195ccf9be70883fd0` |
| `search-route-entry-partial-sql-sql-terminal.json` | `3e99e76c0c81f1e6e913ee66585b397b2f612ee80379a4e5350917e0b45acad1` |
| `search-route-entry-partial-sql-collection-terminal.json` | `0b11b59c29e87b4702885f1725651080d54856b7cf20bd62e92004ca72074d85` |
| `search-route-entry-partial-sql-coverage-witness.md` | `8e973bae85020cef82b9c1253fdb1948f4c5fbd12f30c5e9b498209d9b645737` |
| Frozen 57-path source manifest | `dd7d6c7fb3e8b0aa3473df76e54dd8a538baaec9ce9ded35f4248aa1297c64e0` |

All 57 live source entries independently hash-check OK both during preparation and at final evidence review. The source-review hash also remains unchanged. The reviewed source verdict therefore still binds to the new execution artifacts, whose recorded manifest is the same `dd7d6c7f` witness.

Partial launched as `25b1be`, session `84897`, and terminated as `9c2beb`, exit 0: **1 passed, 1 warning in 5.42s**. The command selects only the original partial-entry public node. SQL launched as `1e991a`, session `95098`, emitted `90bb0e` progress, and terminated as `26257b`, exit 0: **7 passed, 1 warning in 34.33s**. Its command selects the original SQL public function, whose seven unchanged parametrizations are separately confirmed by collection. Neither result is a timeout, skipped/deselected subset, or incomplete session.

The warning in both runs is the existing `LangChainPendingDeprecationWarning` for the future default of `allowed_objects`, from `langgraph/checkpoint/base/__init__.py:17`. It is recorded, not silently suppressed. No failure or teardown-error output appears in these terminal artifacts.

## Source-to-runtime meaning

The existing source gate fully reviewed the original-body preservation, strict rollback helper, distinct partial/SQL predicates, and unchanged lifetime runner. Passing public nodes require the launched child to exit zero with the exact scenario/PID/process-group JSON and retained scratch database. Inside those children, the reviewed code unconditionally checks the domain before actual native close/custody insertion, after actual manager failure, and after actual database-finalizer refusal. Domain and native checks cannot be replaced by a generic success result.

Accordingly, the eight passing executions on the unchanged bytes support contained genuine failed finalization: actual affirmative lifecycle rollback/full release; partial paused ownership, actual recovery and method restoration; all seven actual SQL faults, original consume/install/drop transactions and listener removal; actual cleanup C before manager M in retained custody; exact native manager/cause and background identities; and real finalizer refusal with the first retained C. This interpretation depends on the source plus the terminal evidence, not pytest's summary alone. It does not claim successful capture-session completion, native database shutdown/disposal/release, or repaired production behavior.

The recorded launch commands retain existing `.venv`, private `mktemp` scratch, disabled Python bytecode and pytest cache provider, a 512 MiB floor, a 180-second group wait, exact child process-group termination on interruption/timeout, and a 10-second reap. The unchanged shared child launcher retains its 40/5-second bounds. ROOT owns execution; this reviewer did not run the commands.

## Collection and control gate

Collection launched as `d454e4`, session `59150`, and terminated as `e232a5`, exit 0: **72 tests collected in 2.31s**, with the same known warning. The command uses `--collect-only` and `-p no:cacheprovider`; it is identity evidence only. Read all listed node IDs and compared their ordered group membership with the coverage witness. The groups are disjoint: Factory1 + Constructor1 + Route14 + Closing12 + Policy8 + Policy13 + Answer9 + Components6 = 64 controls; Partial1 + SQL7 = 8 new nodes; total 72. The SQL IDs retain provider_call_close, reservation_release, marker_delete, index_delete, canonical_delete, current_cas and outbox_insert in original order. No duplicate ID, negative selection filter, removed SQL parameter, or entry UNKNOWN node appears.

## Final 64-control and aggregate review

After preparation, read the complete 364-line, 49,707-byte final aggregate in consecutive ranges 1–180, 181–330 and 331–364. This includes every execution command, per-group node mapping, launch/session/progress/terminal output, source hashes, and complete collection output. Its independently computed SHA-256 is `bd2c5c6c84ca0efaebba0cda1416624ef0a5e892ec7f817dcc4d544da7c937aa`. Its four changed-source hashes match the immutable source review, and a fresh independent final 57-entry hash check passed. The individual control artifact hashes below also match ROOT's supplied witnesses.

| Control | Launch / session / terminal | Terminal result | Raw artifact SHA-256 |
| --- | --- | --- | --- |
| Factory1 | `90b532 / 68603 / 3f80b8` | exit 0; 1 passed; 6.50s | `58e55f6d910622889c5e5c91c8209844c47682fb4fe2d6e99c4914bf03289475` |
| Constructor1 | `95d284 / 11913 / 043080` | exit 0; 1 passed; 6.57s | `e03770bb95122a91b2282abbcd2ac67d41bd14c381b5469e5280bf3b836daee9` |
| Route14 | `14471f / 50495 / 35acdb` | exit 0; 14 passed; 67.14s | `54e20b2782d6d41b28254d6ae56fa1dd9b066f336b1042087036d8edb68c236a` |
| Closing12 | `60f06a / 48805 / 8404ee` | exit 0; 12 passed; 45.73s | `09796505c132b09abcbd08bdc0d9043bc6dcd55bb11df301a2188a9eef8131e1` |
| Policy8 | `8c2eed / 25991 / d36241` | exit 0; 8 passed; 35.72s | `d5483bd157370500fced3583bcb5de6e428401ebb3821eee9b1b71a1d4189217` |
| Policy13 | `18ee02 / 80652 / 59dd25` | exit 0; 13 passed; 12.75s | `b76b61db1172ef8cb6c4dd9ae97dcd50795aaa943a45270eb4acf185a8bf8e75` |
| Answer9 | `d0643f / 4396 / f95802` | exit 0; 9 passed; 57.32s | `8aa99b58f33869cec8a72f99bdd5088d6659e2b9c8e14033870955e0b3693606` |
| Components6 | `407289 / 20659 / 197c85` | exit 0; 6 passed; 16.41s | `f9a6767f55bae7679ba50fe52d73580ef0e433c66bffaa8b7611233c3eca3658` |

Each control raw artifact is named `search-route-entry-partial-sql-<lowercase group>-terminal.json`. All eight controls report exactly one occurrence of the same known deprecation warning. None reports failures, teardown errors, skips, deselections, or a timeout. The aggregate retains exactly the previously reviewed Partial1 and SQL7 terminal results, yielding 64 + 8 = 72 passes. Its `distinct_passed` field is consistent with the actual disjoint group node lists, terminal counts, and independently reviewed collection; it is not used as a substitute for those records.

The actual commands cover the collected positive selectors: whole empty/released and persistence files for Route14; closing file plus four explicit guard families for Closing12; disjoint explicit Policy8/Policy13 families; whole Answer9/Components6 files; and singleton factory, constructor and partial plus seven-stage SQL. There is no omitted or duplicated collected node, negative selection filter, UNKNOWN entry node, or altered SQL parameter. All ten execution groups and collection have explicit terminal exit 0 records. ROOT reports all sessions terminal and at most two groups in flight; this review does not claim a separate process-table or timestamp audit.

The final Spec verdict accepts the repaired original partial and seven SQL cases with the prescribed strict source predicates and the complete 64-control union. The final Quality verdict accepts the evidence binding, preserved original behaviors, unchanged helper/lifetime/factory/constructor source, explicit real failure/custody/finalizer assertions, terminal result completeness, and retained warning/bounds. The original REDs remain negative before-change evidence; the new successful tests demonstrate containment of genuine failed finalization. Entry UNKNOWN remains outside this acceptance. ROOT's reported final disk witness (17,099,808 KiB) is consistent with remaining scratch capacity but is not an independent cleanup or resource-release claim.

Only this evidence report was written with apply_patch. Reads and hashes only; no source edits, imports, runtime, tests, collection, lint, formatting, Git, installs, network, native/installed-database, robot, VPN or deletion actions. No broader home/physical, Phase1, Gate B/D, or release acceptance is implied.
