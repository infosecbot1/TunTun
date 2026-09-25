# Bounded route test preparation correction

2026-09-23. SOURCE ONLY; all cases remain UNEXECUTED. No imports, collection,
Python/pytest, statics, SQL, Node, production/shared edits, Git writes or children.
Only the previously owned new route test module and NEW amendment artifacts
were changed/created. Ownership is released to root at this handoff.

## Exact corrections

1. Expiry is an atomicity requirement, not a zero-attempted-SQL requirement.
   The final `expired` case permits tentative source INSERT followed by failure
   in repository bind. Both final variants retain genuine PermissionError,
   byte-identical sealed input, full database/cursor before/after equality and
   now explicitly assert a distinct second original UoW, completed rollback/exit
   and the authentic rolled-back route attempt. The `abandoned` case retains
   zero attempted writes because real released-budget validation must reject
   before source INSERT. No new clock API or kernel parameter was introduced.
   This supersedes the original report's implication that expiry requires a
   source-insertion clock check; the adopted exact source kernel stays clock-free.

2. Actual close and post-read-close finalizers no longer await `handoff.failed`,
   whose `_join_terminal` can absorb cancellation. The new local teardown mirrors
   accepted budget shell lines 460-508: after patch restoration it closes the
   same real originals in their actual owning test task, acknowledges the real
   route permit when cleanup exists, and uses nested finally blocks to perform
   actual lease/status suspension and signal actual producer quiescence even if
   close/ack/assertions fail. It then uses `asyncio.wait` with existing
   `WAIT_SECONDS` on the EXISTING `cleanup.owner`, requires terminal completion
   without pending tasks and requires its genuine error. `_NoResources` stays
   failing; no cleanup-success proof, replacement task, owner or outcome is made.
   Non-close variants also close their actual originals in finally.

3. Both foreign-task negative paths now use bounded `asyncio.wait` before
   inspecting the real task result. Their finally helper cancels a still-pending
   existing task, waits with the same bound, requires termination, and retrieves
   any genuine exception. No unbounded `await task`/`gather` teardown remains.
   Timeout is an assertion failure, not interpreted as the expected rejection.

4. Root extended this amendment after source review confirmed
   `_SearchStatusBridge._before_suspend` rejects an acknowledged rollback.
   Removed the impossible rolled_back x post_plan/answering setup combinations.
   Added one explicit genuine rollback publication-rejection test: `publish_plan`
   rejects, record stays DECIDING with no plan, the identical authentic rollback
   attempt remains recoverable, and SQL/cursor/original count stay unchanged.
   It never fabricates plan suspension/answer-body entry or resumes from those
   unreachable states. Committed post_plan and answering lookup negatives stay.

## Source count and collection hold

Original freeze: 13 functions / 53 source-counted parameter cases, UNEXECUTED.
Amended freeze: **14 functions / 52 cases, all UNEXECUTED**.
The lookup matrix is 8 cases (previously 10); publication rejection adds 1 case.
Every other case count is unchanged: 1 success, 1 rollback/resume, 3 rowcount,
19 canonical substitutions, 6 bad owner/token, 1 inner-source seal check,
1 committed replay, 4 source/index damage, 2 preexisting-source rejection,
2 post-read fences, 1 generic issuance, 2 expiry/abandonment; plus 8 lookup and
1 rollback publication rejection = 52. These are source counts, not collection.

`__test__ = False` remains the temporary future-only guard. The future writer
must remove it, explicitly establish intended collection, and run the released
genuine TDD/full gates; silently omitted cases are never evidence of passing.
All unmodified production prerequisites and remaining shell/policy/composition/
migration/lifecycle gates from the original report remain mandatory. No route
runtime release or wider Task3/Phase1 acceptance follows from this correction.

## Preserved baseline and exact delta

Original preparation report, original new-file patch and original SHA manifest
were preserved byte-for-byte. The new
`search-status-route-tests-preparation-amendment-before.py` is the exact original
790-line module, SHA-256:
`65d5841a925b6fa1434b2b651269091c9d86a24156c3fee034edab296c583924`.
The original patch independently preserves the same source snapshot.

Amended module SHA-256:
`2544a379d2dcd25e92e0dfd606cab606d168154bdba2aab4769b300878080a55`.
`search-status-route-tests-preparation-amendment-full-delta.patch` contains the
complete-context before-to-after delta; no unrelated source changes are included.
`search-status-route-tests-preparation-amendment-sha256.txt` records final hashes
for before/module/report/delta plus the unchanged preparation artifacts.

Source inspection included the accepted budget shell cleanup and helper,
actual handoff `failed/_request/_clean` and bridge `_before_suspend/_suspend`.
Only source inspection, read-only diff/hash reads and apply_patch were used.
