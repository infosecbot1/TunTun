# Global privacy reconciliation — final root verification v1

2026-09-21. ACCEPTED as the selected source/offline global privacy reconciliation
increment, uncommitted. Whole-increment final review MAINREAD SpecApproved /
QualityApproved with tracked nonblocking Minors. This is not fullPhase1 or home.

## Fresh connected gate

```
.venv/bin/pytest -q tests/unit/privacy/test_reconciliation_boundary.py tests/integration/privacy/test_transport_reconciliation.py tests/integration/budget/test_privacy_all_open_reconciliation.py tests/unit/privacy/test_post_response_worker_supervisor.py tests/integration/privacy/test_global_reconciliation_runtime.py tests/integration/privacy/test_global_reconciliation_sql_lifetime.py tests/integration/search/test_search_timeout_ownership.py tests/integration/privacy/test_post_response_audit_replay.py tests/integration/identity/test_production_container_wiring.py tests/integration/providers/test_gateway_runtime_wiring.py tests/e2e/test_privacy_interrupt.py tests/integration/faults/test_scenario_gate.py --junitxml=.superpowers/sdd/global-privacy-connected-gate-v1.xml
```

Root session77242 TERMINAL exit0, chunkc742de: **261 passed,1 warning,114.29s**.
Independent XML parsing (9e72ed):261tests,0failures,0errors,0skipped,12modules.
It includes all9 runtime,6SQL and2timeout nodes. Earlier coordination message
called the command13modules; the XML and explicit command prove12, not13.
XML SHA256 `72f270aa8aab8f702acc133e6f2fb12d4ff40221b5825d96718d458ff80ed8df`.
The sole warning is the inherited LangGraph allowed_objects pending-deprecation;
no timeout/pending-task/unraisable/teardown failure appeared in the full output.

The separate required10-module producer regression gate already ran fresh during
this increment:226passed/1warning16.06s, exact21021terminal. Command, XML hash,
diagnostic limits and component results are in root-preconnected-evidence.md.
Do not sum overlapping counts or use a natural pass to explain the original miss.

## Statics and exact freeze

- Root1d3ec6 terminal exit0: Ruff check + format-check all25 changed Python paths,
  then full `git diff --check`: all checks pass,25already formatted.
- Root8417 terminal42374d: `.venv/bin/mypy --strict` all9changed production paths,
  no issues; existing unused LocalAuthentication configuration note remains.
- Exact25Python plus current spec/plan27hashes are in
  `global-privacy-final-source-v1.sha256`, manifestSHA
  `51df5e0231b6cf274ccd7483734421e145346be2bb990e3ee01f57d35f723cb1`.
  Post-connected `shasum -a 256 -c` matched all27 in rootb38c2e.
  All22Task1–5 source/test hashes remain exactly the accepted frozen snapshots;
  no production changed during Task6 fixes.

## Independent partition reviews and cross-task items

Root fully read runtime/SQL/timeout review-v2 reports: all SpecCompliant and
QualityApproved; all Important findings resolved. Runtime adds outer cleanup,
release-before-dependent-join and exact cached-attempt identity. SQL distinguishes
actual drain from writer-lock waiting, asserts exact late budget cancellation and
preserves cleanup failures. Timeout distinguishes both successful closes from
mere terminal exits and has a second-close failure-sensitivity variant.

Task1–5 root-verification reports prove exact provenance, concrete transport/
accounting, worker plumbing and production/disabled composition. The fresh
connected run exercises those together with all three final partitions, actual
job marker/audit replay, native graph and temporary migrated SQLCipher. Global
audit remains a disclosed synthetic scope-free isolation port; durable job audit
is real. No durable-global-audit implementation claim is made.

## Preservation

HEAD unchanged f779ee813929fdcf142d4adc681d2704c83f3a09; indexempty.
Original432-path manifest remainsSHA867a4c17. Fresh check425match; exactly7
authorized differences: container, manager, coordinator, identity/provider wiring,
audit replay and formal plan. All other preexisting dirty paths are preserved.
Current expanded inventory451 =432prior +19assigned additional paths; no missing
baseline path or out-of-scope addition. The19 are10newPython and9previously-clean
assigned files. All15preserved before-copies checked:6match baseline hashes,
9previously-clean match HEADblob. No Git mutation or external/live action occurred.

## Historical timing qualification proposed for final review

The new success witness intentionally crosses the unchanged1s join with real SQL
held, proves admission/results/accounting remain blocked and independent cleanup/
SQL ownership survives, then proves two successful real closes, citation revocation,
terminal exact owners and factory shutdown after finite release. The sensitivity
variant separately proves a failing second close is surfaced, not success.
Root regards this as sufficient evidence to BOUND the selected delayed-SQL safety
failure mode under the plan's explain-or-bound criterion, subject to final review.

The original natural failure is not explained or rewritten. Cause/frequency,
worst-case latency, reliable1s completion, permanent-stall cleanup and successful
recovery/renewed service availability remain HOLD. This scoped safety qualification
does not lift broader Phase1/home/release requirements. Defaults remain job120s,
global15s, coordinator1s and budget2s; no deadline or safety policy was relaxed.

## Remaining acceptance action

Final whole-increment reviewer consumed this evidence, runtime-v2 packet and all
partition rereviews and independently checked XML/hashes/preservation. Root fully
read final-review-v1, SHA bc864b8599fc562183537d5f1f5da5b95e0a8ed1cc65424ea396aa8ff1ab47c3:
both verdicts Approved, no Critical/Important findings. Carried Task3 acquisition
cleanup and Task5 SQL-recorder precision remain documented nonblocking Minors;
TDD and warning qualifications are preserved. Root accepts the bounded safety
qualification above, not historical availability. All formal proven plan items
are now checked, followed by doc-only verification against reviewed plan content.
The full unfinished Phase1 goal stays active. All root and partition execution
handles named above are terminal. Existing branch/worktree remain intact, with no
Git writes, installs or live-system actions. Next work is owner privacy view
design/context mapping; no new reader implementation has started.
