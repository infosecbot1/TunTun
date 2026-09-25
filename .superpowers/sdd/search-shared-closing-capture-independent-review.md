# Independent shared-closing containment review

Spec verdict: PASS for the bounded three-file source repair.

Quality verdict: PASS. No actionable correctness or maintainability findings in the reviewed change. Runtime regression completion remains ROOT's gate; this source review does not claim the pending broader gate passed.

Reviewed the repair plan, frozen review patch, current three source files, authoritative budget-test beforeimage, and relevant unchanged owner, capture, database, source/accounting, and child-process helper context. Base and head were supplied as the same dirty HEAD `f779ee813929fdcf142d4adc681d2704c83f3a09`; the review boundary is the explicit patch and beforeimage, not a commit-range diff. I ran only read-only source inspection, `diff`, and SHA-256 checks, then wrote this report. No Python, tests, lint, formatter, Git, network, install, robot, VPN, or installed-state commands were run.

## Evidence and scope

- `tests/integration/search/test_search_status_budget_writes.py:1281` preserves all five nonclosing outcome/rejection rows under their existing IDs. Preparation, retained permit/outcome, superseding mutation, foreign-task drain, permission rejection, insert absence, original count, snapshot, and cursor oracles remain. At line 1380, the single-value `fence` parametrization preserves `[superseded]`, its genuine post-exit mutation, single observed exit, no inserts, and full revision-3 `_assert_bound` check. The beforeimage diff removes exactly the three closing selections and their unreachable cleanup branches; common database and helper bodies are unchanged.
- `tests/fixtures/search_shared_closing_capture_probe.py:35` preserves both pre-resume closing paths, including the existing genuine `_rolled_back` helper, native transaction outcome/release, retained permit, `_SearchOperationClosed`, no writes, exact count, rows, and cursor. The original cleanup drain occurs after those assertions in `finally`.
- `tests/fixtures/search_shared_closing_capture_probe.py:76` preserves the read-exit closing path. Its wrapper awaits the saved actual exit before requesting real closure, returns the actual result, and is removed before full revision-2 source/binding/accounting verification. It additionally verifies exactly one new owner original, its identity, native release, and unchanged rows/cursor. Exception scopes contain the operation calls, not the subsequent proof assertions.
- `tests/fixtures/search_shared_closing_capture_probe.py:132` explicitly enters the existing database and owner in the probe task, selects the actual capture by database/record/original-list identity, and retains the native root graph. At lines 191–225 it checks the real completed cleanup task/result, exact native AssertionError and settlement identity, failure notes, sticky tracker failure, and unreleased status. Existing `_NoResources`, shared owner/capture lifecycle, and production implementations are reused.
- `tests/fixtures/search_shared_closing_capture_probe.py:230` observes the genuine normal owner-finalizer failure independently of the synthetic cleanup-drain primary. It verifies the actual finish task, exact SafetyBlockedError type/args/object identity, distinct cleanup and finish tasks, and both retained errors. At line 249 the real database finalizer must raise the first retained actual cleanup error by identity. Repeated root checks verify held lease, same engine/pool/factory, no shutdown, unchanged registration flag, persistent database, sticky capture/session, original identities/native outcomes, rows, and cursor. There is no resource substitution, reset, error suppression, retry, or cleanup claim.
- `tests/integration/search/test_search_shared_closing_capture_faults.py:19` uses only parent process facilities and `tmp_path`. It bounds communication, fails after timeout/kill, requires return code zero and exact JSON child PID/parent process-group identity, then verifies the retained database file and preserves stderr. The probe keeps roots globally and uses normal `asyncio.run`/interpreter exit, with no `os._exit` escape.
- ROOT's SIM117 combined context managers preserve entry/exit ordering and keep assertion scopes narrow; no semantic regression found.

## Frozen SHA-256 verification

Current source hashes match `search-shared-closing-capture-source.sha256` exactly:

| File | SHA-256 |
| --- | --- |
| `tests/integration/search/test_search_status_budget_writes.py` | `6872017a4d23d1e764a14190c30defda57a5f351f2297d2806376fdc46db8dc2` |
| `tests/fixtures/search_shared_closing_capture_probe.py` | `c275caa66ee995699ec607fd6b7e36c37ef9baebfe85be14979a1a2ddae1c724` |
| `tests/integration/search/test_search_shared_closing_capture_faults.py` | `af128d37feae33cf4b757d005d232f489b9615f8425c93c2d5df1c5018a4b1cf` |

Unchanged guard hashes also match the plan:

| File | SHA-256 |
| --- | --- |
| `tests/fixtures/search_status_owned.py` | `d00c915034c012a607822e625637e698a4047f784a1414ceb6b682c782da3fcd` |
| `tests/fixtures/search_subject_capture.py` | `1967d519e3debb8a412ae5c59e55142ca0bfcb80ecccad491eb5eb7e6db9ec45` |
| `tests/fixtures/search_workflow_shell_capture_probe.py` | `09fb39b8e88d7af82598b6cf5091aba69621880d047993f4da00e13786cf90ff` |
| `tests/integration/search/test_search_workflow_shell_capture_faults.py` | `f26a2471ea1d9dcc3226d4345b1840046454e2f2b273a21450da487557896015` |
| `.superpowers/sdd/shared-closing-before/test_search_status_budget_writes.py` | `844056c410c358a475b7e1b54825fdc99d8a3a97db6160fda85216aa4761dc49` |

## Runtime evidence boundary

ROOT reports authoritative RED `dab8db`: three failures plus three teardown errors; post-format/no-cache lint `a7a40e`: PASS; targeted nine-case GREEN `eea1b1`: exit 0, 11.54 seconds, one warning. These are supplied ROOT results, not independently executed or reclassified by this reviewer. Broader regression evidence was pending at assignment. No source changes are requested by this review.
