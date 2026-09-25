# Persisted receipt integrity — HELD source handback

2026-09-23. Exactly 12 parameter cases are prepared and UNEXECUTED. This is a
source-only handback, not RED, GREEN, C acceptance, or a runtime release. Root
must read the new source and this report and explicitly transfer the module to
`/root/answer_path_implementation` before any import, collection or execution.
That agent remains the sole Python/SQL/test/static/runtime owner.

## Exclusive artifacts and identities

Only these two previously absent files were authored, using apply_patch:

- `tests/integration/search/test_search_status_receipt_integrity.py`
- `.superpowers/sdd/search-status-receipt-integrity-preparation-report.md`

The final test source SHA-256 is
`0a355bc86e35c9102632730b17df08a8a7f42e553fe97c9f6a0bc6711ad5d3d0`.
The report's own SHA-256 will accompany the final handback (not recursively
embedded in this file). No production, existing test/helper, prior report,
ledger or configuration was edited. No children were spawned. No Python, SQL,
import, collect, pytest, formatter, static checker, install/download/sync,
network/browser/listener, SSH/VPN, capture, robot, installed DB, credential,
Keychain, Git write, worktree, process or cleanup operation was performed.
Read-only shell source inspection and SHA-256 hashing were the only commands.

## Adopted contract and genuine setup

The preparation brief, complete original receipt report, complete signing
amendment and complete root adjudication were read. The complete frozen signing
test module was read and its observed hash remains exactly
`ab421f28a09176ea74dc05255a3139f87ac2ed202c55e8e7ea15df160176c584`.
The TDD skill and its complete testing-anti-patterns reference informed the use
of actual producers and forwarding observations. The authorized source-only
hold defers all runtime classification; missing APIs/imports are never RED.

Each case reuses `_lifetime`, `_validated`, `_stores`, `_draft`, `_prepare`,
`_record`, `_lose_after_native_exit`, `_outcome` and `_assert_bound`. These retain
the actual resumed ANSWERING/no-plan body, original admission, signed pricing,
real route consumption, started/finished successful provider call, genuine signed
usage and BudgetGuard settlement, real first-pass/validation writes and ack,
real prepared immutable envelope and native SQLCipher receipt commit. Lost
delivery is injected only after the original native exit returns with genuine
committed/complete facts. The actual owner lookup must then identify that exact
permit and committed outcome. A real read and repository selection establish
canonical persisted receipt and exact current/index/source proof before damage.

No permit, owner phase/cursor, transaction outcome, pricing, provider usage,
ledger, receipt, successful cleanup or replacement service is fabricated.
Expected receipt bytes come from genuine store preparation, not a test-created
receipt. All deliberate SQL mutation happens AFTER genuine commit and is solely
persisted-state fault injection, never a claim of source authority.

## Exact matrix: 6 faults times 2 decisions

Both `answered_with_citations` and `no_accepted_public_sources` cover:

1. Delete the exact `search.receipt.<turn>` runtime_settings row.
2. Change only one bit of source_set_commitment.value_b64.
3. Change only one bit of result_commitment.value_b64.
4. Delete the exact route-index row, constrained by household, operation,
   admission sequence, route, original resulting revision and receipt.
5. Increment only the exact current row's revision, retaining all other columns
   and the intact route index. The resulting revision remains a nonnegative SQL
   integer, as required by migration0023's actual CHECK constraint.
6. Delete the exact canonical route runtime_settings row.

The source schema permits fault 6 precisely: foundation0001 runtime_settings
contains its own primary key/JSON/version/time checks; migration0023's current
FK references search_status_household, and its route index has no source FK.
Neither status projection references a runtime_settings source by FK, so no
constraint disabling or alternative route rewrite is needed. Each injected
statement requires rowcount 1. All-table snapshots assert only the chosen table
changed, with exactly one removed row and zero/one replacement row as appropriate.

The HMAC changes retain IDs, ordering, counts, costs, time, schema, algorithms,
key identifiers and the other commitment. Replacing just that changed digest
in the decoded altered object with its original value must restore the entire
original JSON object. The changed bytes MUST pass the actual canonical receipt
parser. They must also pass the actual general persisted-source verifier with
genuine accounting and original captured_now; that verifier has no private
draft with which to recompute HMACs. The later actual committed store resume
must reject, and forwarding sign observations require both authentic source-set
and result HMAC purposes under A's real root/key. No fake signer or malformed
contract stands in for full canonical verification.

## No-repair and lifecycle assertions

After fault injection, advance the trusted clock eleven minutes. Call actual
`store._resume_receipt(handoff=owner.handoff, record=owner.record)` and require
PermissionError. During that call the real SQL observer requires zero INSERT,
UPDATE or DELETE; forwarding observations require zero prepare/trusted receipt
time capture/claim/transaction bind/ack/retry/repository receipt bind calls.
Forwarding observers on the real OpenAISearch.search and OpenAISearchReasoner.answer
entry points require zero producer invocations. They call their originals if
ever invoked and do not create client, execution, gateway or service doubles.

Require one fresh actual original read UoW, distinct from the committed original,
with rolled_back and exit_complete truth. The first authentic lookup must report
the exact committed permit before this read. Afterwards the entire post-fault
snapshot, authentic cursor and sealed input remain unchanged, and actual owner
lookup still returns the identical committed permit. Original commit/complete
facts stay true and cleanup_complete stays false. This module does not repair
the damaged source or index at teardown. The existing `_lifetime` drains actual
originals and releases body lifetime while retaining its deliberately failing
`_NoResources` behavior; it does not fabricate cleanup completion.

Receipt time recapture is observed at the real `_trusted_now` boundary, following
the frozen signing tests. The genuine finance/repository verifier may still use
its own existing clock internally; no fake clock return replaces that proof.

## Source review, dependencies and limitations

The full authored module was read back after its final edit. Used helper
signatures, VerifiedSearchReceipt fields, actual parser/general verifier,
committed read shell, provider/reasoner entry methods, runtime_settings schema
and migration0023 constraints were checked by source inspection only.

Observed dependency hashes (not a freeze of another writer's files):

```text
test_search_status_receipt_signing.py ab421f28a09176ea74dc05255a3139f87ac2ed202c55e8e7ea15df160176c584
test_search_status_validation_transitions.py 7409c1acd796cb01fe9ab64826348ef275d8f5b6f954f8075ff7067962dcd503
tests/fixtures/search_status_owned.py e9c821aad07b269c885d60a8d8149b66bf1ea4076f861a62cad1d50c9df8a5c8
0023_search_status_lifecycle.py 63a1e7bd9719699382c15034adea47f1ce557be1eb6c3a9e51a737d65327be92
foundation_0001.py b4c347bd640321d014b9b16d916a9010e872aaed4cde44fc3782fad1a55fecb1
```

Source inspection of actively edited C code is not an accepted final snapshot.
Root/runtime owner must reconcile final interfaces and classify any failure as
setup/import failure, genuine behavioral failure, or regression before changing
production. No skip/xfail or optional API fallback weakens this matrix.

This bounded module does not duplicate C transaction shell/races, coherent
finance substitution, changed drafts, caller/branch integration or production
composition. Provider counters here establish only bounded store non-reentry;
these synthetic private-owner cases do not prove the current production identity,
gateway probe, external execution, cleanup success or end-to-end workflow. Those
and all full Task3/Phase1 obligations remain with root and the primary writer.

Intended exact command, only after root review and explicit runtime transfer,
from the existing worktree using the already-installed environment:

```sh
.venv/bin/pytest -q tests/integration/search/test_search_status_receipt_integrity.py --tb=short
```

**Explicit source freeze and handback:** the two new files are returned to root.
This agent stops editing on report handback. The module remains HELD until root
explicitly transfers it; this report itself grants no collection/runtime release.
