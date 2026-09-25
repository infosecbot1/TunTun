# Independent initial SearchCaptureSeries review

Spec verdict: PASS for the explicitly bounded initial helper and first normal test. The full series activation contract remains UNQUALIFIED pending its named fault and receipt gates.

Quality verdict: PASS for this source increment. No concrete source defect requiring a change was identified. This is not approval to activate receipt callers or a claim that unexercised fault paths pass.

## Review boundary and frozen source

Reviewed `search-capture-series-initial-review.patch`, its source manifest, section 1 and global constraints of `search-capture-series-implementation-proposal.md`, the first-red/green and remaining-qualification section of `search-capture-series-source-review.md`, current source, and relevant native owner/session/context/operation-lifetime and database-finalizer context. Also inspected the custody correction's allocation scope to avoid treating the outstanding receipt integration as already implemented. No Python, tests, lint, formatting, Git, network, installed-state, robot, or VPN commands were run. Only this report was written.

| Frozen file | Verified SHA-256 |
| --- | --- |
| `tests/fixtures/search_subject_capture.py` | `a80e9f94b55926692d0b05f18d44e9b1ea7e3fe47535c4d0853d1489f4d6182b` |
| `tests/integration/search/test_search_capture_series_fixture.py` | `937d45bfb9d1aaf839495f5e7dc22547dae6c5768cbf56bebc5e1e8e8773c800` |
| `.superpowers/sdd/capture-series-before/search_subject_capture.py` | `1967d519e3debb8a412ae5c59e55142ca0bfcb80ecccad491eb5eb7e6db9ec45` |

The first 552 lines of the current capture fixture independently hash to `1967d519e3debb8a412ae5c59e55142ca0bfcb80ecccad491eb5eb7e6db9ec45`, matching the complete beforeimage. Existing standalone helper bytes are unchanged. The reviewed patch consists solely of the separate appended series API and new first-test module.

## Spec findings

No implementation deviation requiring correction was found in the initial scope.

- `search_subject_capture.py:619` constructs one persistent source/provider/manager/tracker arrangement synchronously and registers series custody before asynchronous entry. It preserves the actual database factory and configures the actual production subject source. Selection adapters consult the current native admission; they do not copy an old context or reset source/tracker state.
- `search_subject_capture.py:710` rejects closed/held/over-capacity or unfinished-predecessor admission before creating another turn/profile transaction. Fresh setup originals are retained before entry, and actual profile SQL and `SessionManager.open` establish the turn. Setup exceptions retain the exact error as a database hold.
- `search_subject_capture.py:809` rejects foreign/finished turns, duplicate context preparation and an unretired/pending predecessor before context capture. Genuine provider preparation and SQL-backed profile capture produce the subject. Its assertions bind subject, household, context session, class and generation to the actual turn.
- `search_subject_capture.py:846` releases an operation body in the calling task before creating the manager-finish task. The actual task is retained immediately, its result is required, and the turn is marked finished only after success. It neither manually retires the tracker nor treats manager finish as durable status/receipt completion.
- `test_search_capture_series_fixture.py:30` covers the requested first five real open/prepare/finish cycles and sixth refusal. Saved root identities prevent a replacement source/provider/manager from satisfying only mutually consistent references. Native finish task results and actual tracker retirement are checked; generations are compared with actual `subjects` SQL at line 159. Passive allocation/admission wrappers at lines 175–193 verify refusal before either operation without replacing native behavior.
- `test_search_capture_series_fixture.py:218` requires successful series close/custody removal and retains exactly the five successful manager tasks. This test deliberately has no handoff/status record, so it establishes capture/manager lifetime behavior only.

## Quality and cancellation assessment

No actionable source correctness finding in the reviewed increment.

The helper remains separate from the already qualified standalone API, as required. The explicit turn identity checks and separate setup/operation inventories make the intended ownership boundary inspectable. `SearchCaptureTurn` uses identity equality, avoiding accidental equality-based acceptance of another turn.

At `search_subject_capture.py:867–889`, task-construction failure closes the unsubmitted coroutine and records the original exception. The actual finish task, once created, is retained in both turn custody and database task custody. `asyncio.wait` bounds the caller's wait without replacing or cancelling that task on timeout; exceptions and caller cancellation are caught as `BaseException` and stored as sticky cleanup holds. `close` at line 891 refuses custody release when shared cleanup errors exist, even if a retained finish task later succeeds. With a supplied primary, error notes preserve that primary while the actual cleanup exception remains retained. This is a source assessment of intended behavior, not runtime qualification of cancellation races.

Wrong/finished-turn rejection occurs before the cleanup-error recorder. Expected predecessor refusal likewise occurs before the setup-error recorder. These distinctions match the proposed nonmutating misuse/ordering refusal contract; the dedicated tests must verify them.

## Explicit remaining qualification, not newly discovered defects

Before series/receipt activation, complete the already required gates:

1. Wrong, foreign and finished-turn misuse without mutation; predecessor prepare refusal preserving SQL, slot, permit and source.
2. Retained original and setup-failure holds, including factory state and exact retained error/root identities.
3. Finish-task construction failure, actual timeout and caller cancellation; preservation of the actual finish task and sticky database refusal, including after late completion.
4. A dead actual child caller becoming collectible while a pending weak finish permit remains unusable. The normal test never creates a record/lease and cannot establish this.
5. Receipt prerequisite retained-before-entry plumbing and its source-linked fault case, then the six real receipt callsites/eight parameterized cases, five-turn receipt turnover and immutable historical SQL/source oracles. Any real sticky manager failure requires actual child containment, not suppression.

No result from the single new normal test or existing standalone suite substitutes for these gates. The existing production source's own profile read still uses the unchanged database factory; this review does not claim the series setup list is an exhaustive inventory of all production-source reads or that the pending receipt plumbing already exists.

ROOT reports missing-API RED `0bcd42`, first five-turn/sixth-refusal GREEN `10ff29` (exit 0, 0.80 seconds), lint `7bfcb4` PASS, and formatting check `a9b3e5` PASS. These are ROOT-supplied results, not runs performed by this reviewer. The compatibility batch was live and ROOT-owned at assignment; no completion result is inferred here.
