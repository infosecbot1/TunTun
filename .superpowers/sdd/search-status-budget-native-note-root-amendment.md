# Native secondary-note correction — bounded root release

2026-09-23. Adopted under the user's delegated small internal-design authority.
No policy, transaction sequencing, financial, ownership or cleanup redesign.
Root read the complete diagnosis report9d2b6c6b in99cf7e and independently read
both actual helpers/call sites in8faa61 plus current brief indd615f.

The current genuine-original budget requirement says only safe secondary notes.
Both native helpers interpolate arbitrary secondary error text, including during
exit paths that return normally after mutating the primary. Opaque budget-shell
notes alone cannot meet the requirement. Prior TransactionOutcome acceptance
was correctly narrower and is not retrospectively relabeled a privacy guarantee.

Adopt the minimal source correction: each existing _record_cleanup_failure emits
ONLY its existing fixed prefix plus the trusted literal action in parentheses.
No secondary message, repr, args, type name or string conversion. Use
BaseException.add_note(primary, fixed_stage_note) rather than a potentially
overridden primary.add_note method. Do not strip existing notes, sanitize primary
errors, change exception precedence, or claim all traceback/log content safe.
All existing caller actions are internal literals; do not expand this API.

## Explicit additional writer scope

The existing sole writer /root/search_status_budget_writer_execution may implement
this correction ONLY AFTER its current runtime handle34516 is terminal. Do not
edit native sources or collect new tests while that gate is live. This is the
only exception to the original-UoW unchanged clause in the budget brief; all
other mechanics remain frozen. Capture the two exact before-images and a SEPARATE
full-context correction delta in addition to the overall writer package:

- adapters/sqlcipher/unit_of_work.py baseline
  1280ff9480dd838fd84d77c179d1556254c12d7f2fdccfebe7d483d3219045cb;
- adapters/sqlcipher/async_unit_of_work.py baseline
  abd65d2e5e3f08169923e4fe3d96ff1193abf6a59490a037e6240d69795d0968.

Only these two helper bodies may change in native production files. No alternate
transaction owner, retry, shielding, cancellation handling, outcome accessor,
quarantine, commit signal, lock or resource-release modification is authorized.
Keep all current budget scope/ownership and the newly released shell file.

Tests may add genuine native-note cases and update old payload expectations in
test_transactions.py, test_async_transactions.py, test_transaction_outcomes.py,
and other exact existing storage tests consuming these two helpers if found by
source inventory. Capture before-images and enumerate every added scope path.
Only the relevant note-format assertions change; preserve all original primary
identity, actual cancellation, outcome, recovery and lock/close assertions.
Do not blanket-edit unrelated diagnostic strings or suppress warnings.

## Required TDD and verification

First establish genuine behavioral RED on current helpers: unique secondary
payload appears in delivered notes and/or a failing/counting secondary __str__
is invoked by actual native cleanup. Tests run the actual adapter path, not only
the helper. Also exercise an overridden primary.add_note if used to prove that
specific hook bypass. Preserve the selected primary and restore faults before
same-task same-original recovery, including assertion-failure teardown.

GREEN must cover BOTH native helpers: sync entry/rollback/close and async actual
worker-failure with owner cancellation or genuine ownership-release failure.
Assert exact opaque stage notes and absence of the unique secondary sentinel in
the ENTIRE delivered note list; do not filter out native prefixes. Extend actual
budget write-primary/native-close and committed-read cancellation/native-close
cases to assert the same. Unknown outcomes stay unknown and incomplete exits
stay fenced until genuine original recovery; note safety is not outcome proof.

Run all three storage transaction suites in full and any additional affected
note-consuming test suites, then the complete expanded budget writes+shell,
bridge/outcome/mutation and existing budget regression gates. No need to repeat
an expensive unrelated persistence paging gate solely for a note-format change
if the unchanged source/fixture and earlier terminal gate are verified and
reported; any other relevant mutation still requires its covering fresh gate.
All runtime remains serial. Include both native sources and every changed test
in Ruff/format and the two additional sources in source-aware mypy.

Freeze report, exact before/final hashes and separate native delta for independent
review. Final budget acceptance must wait for this integrated safe-note proof;
scope exclusion is not a waiver. This does not reopen earlier accepted native
mechanics or claim they are unchanged at the byte level after the correction.
Retain historical accepted hashes as historical, record new hashes explicitly.
Route future test module remains uncollected. All external/Git/device/major-policy
holds and full Phase1 requirements persist.
