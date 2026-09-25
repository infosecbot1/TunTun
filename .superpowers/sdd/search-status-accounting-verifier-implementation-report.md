# Search Status accounting verifier implementation report

DONE: SOURCE FROZEN; final regression passed. Root independent acceptance remains pending.
Scope: authentic caller-UoW accounting/receipt verifier prerequisite;
not full Search Status, private producer ownership, Gate B, or Phase 1 completion.

## Authority and baseline

Followed search-status-accounting-verifier-implementation-brief.md, accepted
blueprint sections 3–4, whole current-source map, TDD and verification skills.
All production/test/artifact writes use apply_patch. No Git writes, installs,
uv run, network, live data or child agents. Runtime uses existing .venv and
private synthetic SQLCipher fixtures. Prepared status persistence tests are not
collected.

Dirty exact before-images were captured before edits under:

- search-status-accounting-verifier-before-receipts.py
- search-status-accounting-verifier-before-evidence.py
- search-status-accounting-verifier-before-guard.py
- search-status-accounting-verifier-before-test-search-receipts.py

All are in this report's .superpowers/sdd directory. Baseline SHA-256:

```
f28f84476691bf6532d0ceb8d93d184770e83e19adab3c9984b8c5303d058a81 receipts.py
cc0883df876d446298c5aaab8494e47b455575be4af236d2a5145324a320dcae evidence.py
0e7e5e9701a73365f1241e33c285c79fc87f5405a75d63474fe4fed2bcdd48b5 guard.py
3ae4766f24a28c10115d76a497c608c4e868c490755a48c6482201ca67a2ddc0 test_search_receipts.py
```

## Runtime and genuine TDD log

Working directory for all commands is the assigned live-cloud-production-composition worktree.
Command A: `.venv/bin/pytest -q tests/integration/search/test_search_accounting_verification.py`

1. A, process 31124, terminal exit 2: import prerequisite absent
   (`VerifiedSearchAccounting`). Not claimed as behavioral RED.
2. Staged minimal callable boundary raising closed accounting_unavailable.
   A, process 88021, terminal exit 1: two authentic reserve/route/consume/
   mark/network/attest/finish/settle chains fail at the verifier's missing proof.
   Genuine behavioral RED, both with and without SearchReceipt.
3. Implemented initial successful source proof and narrow guard read-proof
   extraction. A, process 17278, terminal exit 1: sources prove, but async UoW
   intentionally detaches dataclasses to _SynchronousDataRecord. This was a test
   placement error, not a production contract defect. Moved exact/frozen type
   assertions inside caller run_sync callback; no UoW changes.
4. A, process 79812, terminal exit 0: 2 passed. Source snapshots unchanged.
   Existing warnings: LangChain allowed_objects pending deprecation and pytest
   provider_routes fixture rewrite.
5. Explicitly returned runtime ownership to root at its request; no live handles.
   Continued state/negative test source preparation without Python/SQL execution.

## Contract and limitations

Frozen/slotted accounting value contains verified IDs, closed states, source
times and transient amounts. Receipt value contains only six IDs, the closed
two-value outcome and source settlement time. Errors have one of five validated
content-free reasons. Caller-UoW functions do not create transactions, commit,
rollback, mutate accounting, invoke providers, or recalculate historical limits.

Exact-key reopening does not claim whole-table alias/orphan/prefix inventory;
that belongs to the later repository installer. Receipt content HMAC payloads
are not retained and are not recomputed. Historical authentication uses retained
pricing/usage evidence, not current consent/review/catalog authorization.

## Remaining TDD and static execution log

6. Root explicitly returned runtime after its independent UoW prerequisite.
   Command B: `.venv/bin/pytest -q tests/integration/search/test_search_accounting_verification.py --tb=short`
   Process 44767, terminal exit 1: 28 failed, 61 passed, 2 warnings.
   Genuine RED: 16 real state/outcome chains and 2 real route-less states were
   rejected by the success-only initial implementation; partial response HMAC
   was accepted. Nine direct record-constructor tests also exposed missing
   validation, but these were later replaced as explained below.
7. Implemented all state branches, denied quote seam and exact shape validation.
   B, process 5271, terminal exit 1: 84 passed, 5 facade-result rejections.
   All financial/state checks passed inside the UoW. Adding __post_init__ made
   otherwise frozen dataclasses incompatible with the existing data-only UoW
   result recognizer. Root explicitly approved keeping these records frozen,
   slotted and method-free, enforcing exact primitives at verifier boundaries
   instead, and replacing only the over-specified constructor tests. No UoW or
   facade weakening. Exact output field/frozen checks remain in the caller UoW.
8. B, process 8009, terminal exit 0: 89 passed, 2 warnings.
9. Command C: `.venv/bin/pytest -q tests/integration/search/test_search_accounting_verification.py -k 'another_attempt or normal_pricing_missing or other_state' --tb=short`
   Process 6258, terminal exit 1: 2 failed, 12 passed, 89 deselected.
   Genuine follow-up RED: including request_id in implicated-call selection
   incorrectly rejected another genuine attempt for the same request; the
   pricing extraction allowed a missing reserved field to escape as KeyError.
   Fixed union to authorization OR reservation OR attempt (accepted source-map
   recipe); retained normal snapshot amount equality and quarantine behavior.
10. Refactored success-only receipt writer over the now-shared source proof.
    Command D: `.venv/bin/pytest -q tests/integration/search/test_search_accounting_verification.py tests/integration/search/test_search_receipts.py --tb=short`
    Process 16019, terminal exit 0: 113 passed, 2 warnings.
11. Command E: `.venv/bin/pytest -q tests/integration/search/test_search_accounting_verification.py -k 'denied_quote or recorded_hard_cap' --tb=short`
    Process 67942, terminal exit 0: 6 passed, 103 deselected, 2 warnings.
    Supplemental negative evidence: signed denied quotes with zero/negative/
    excessive/bool/wrong-recomputed amounts fail; recorded hard-cap flag 1 is
    accepted as recorded, without current-limit recalculation.
12. Static command file set F:
    `apps/core/src/tuntun_core/services/search/receipts.py apps/core/src/tuntun_core/services/budget/evidence.py apps/core/src/tuntun_core/services/budget/guard.py tests/integration/search/test_search_accounting_verification.py`
    `.venv/bin/ruff check F` initially exited 1 (37 formatting/import errors).
    `.venv/bin/ruff check --fix --diff F` and `.venv/bin/ruff format --diff F`
    emitted proposed diffs (exit 1); every resulting edit was applied using
    apply_patch, not Ruff writes. After final test output-shape assertions:
    `.venv/bin/ruff check F`: terminal exit 0, all checks passed.
    `.venv/bin/ruff format --check F`: terminal exit 0, 4 already formatted.
13. `MYPYPATH=apps/core/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/services/search/receipts.py apps/core/src/tuntun_core/services/budget/evidence.py apps/core/src/tuntun_core/services/budget/guard.py`
    Process 28359 initially exited 1: one receipt-outcome Literal narrowing.
    Explicit cast after closed outcome check fixed it. Final invocation terminal
    exit 0: no issues in 3 source files. Existing unused platform override note
    for LocalAuthentication, Quartz, Security remains.
14. Final affected suite command G:
    `.venv/bin/pytest -q tests/unit/budget tests/integration/budget tests/integration/search tests/integration/providers/test_usage_receipt_repository.py --ignore=tests/integration/search/test_search_status_persistence.py --tb=short`
    Process 83288 terminal exit 0: 1029 passed, 2 existing warnings in 93.69s.
    It excluded the prepared unavailable-repository persistence suite. No accepted
    UoW regression repeated; no UoW code changed.

No process was restarted on observation timeout. Test execution is serial.

## Frozen source delta and hashes

Exact dirty-before-to-final diff:
`.superpowers/sdd/search-status-accounting-verifier-scoped.patch`.
It includes only the three owned production files and the new verifier test;
the existing test_search_receipts.py remains byte-identical to its before-image.
This is not a HEAD diff and does not absorb the user's earlier dirty edits.

```
68c16335e9f9aa1e4afdf6b3e1915a5370beb278300eca3fdedad2bdce2983a5 apps/core/src/tuntun_core/services/search/receipts.py
8012e9d10d1a68a0752cc6b3adbe63eb1d9e7d0133d7b8dd98cf4a0982b67273 apps/core/src/tuntun_core/services/budget/evidence.py
d08e8cea8b24042764380007d7dfeb7ee72dadd841b73c9a1b719ce9e4bfd558 apps/core/src/tuntun_core/services/budget/guard.py
ee9eb656824fce4967cc7ae01e0d9e11550e8194b4684f90d39826d5a2abd28e tests/integration/search/test_search_accounting_verification.py
3ae4766f24a28c10115d76a497c608c4e868c490755a48c6482201ca67a2ddc0 tests/integration/search/test_search_receipts.py
b88b844b2006d4c3ed602a649daeb5a2c3c164d632fb8c91df849dff68c86038 .superpowers/sdd/search-status-accounting-verifier-scoped.patch
```

## Exact supported interface

Both synchronous functions live in services/search/receipts.py:

```
verify_search_accounting_in_uow(uow, *, reservation_id, household_id, turn_id,
                                route, budget_evidence, now)
    -> VerifiedSearchAccounting
verify_persisted_search_receipt_in_uow(uow, *, route, budget_evidence, now)
    -> VerifiedSearchReceipt | None
```

VerifiedSearchAccounting fields: reservation_id, provider_call_id (optional),
cost_ledger_id (optional), reservation_state, reservation_outcome,
transport_phase, provider_call_outcome (optional), reservation_created_at,
provider_call_finished_at (optional), settled_at (optional),
reserved_micros_sgd, charged_micros_sgd (optional). All returned values are
exact non-nil UUIDs, exact bounded ints, exact canonical UTC datetimes or the
declared Literal vocabulary/None. Reservation states: denied/reserved/sent/
settled/released; outcomes: the existing five BudgetOutcome values; transport:
not_claimed/claim_begun/marked_sent/network_invocation_starting/finished; call:
started/succeeded/failed/cancelled/ambiguous.

VerifiedSearchReceipt has exactly receipt_id, route_authorization_id, turn_id,
reservation_id, provider_call_id, cost_ledger_id, outcome, occurred_at. Its IDs
are mandatory exact non-nil UUIDs, outcome is answered_with_citations or
no_accepted_public_sources, time is the verified settlement timestamp. No cost,
content, counts, commitments, row, callback or ownership object is returned.

SearchSourceVerificationError(PermissionError).reason is validated against
source_missing/source_corrupt/source_binding/accounting_unavailable/
unsupported_source_contract. Text is exactly that reason. SQL/evidence failures
are mapped to accounting_unavailable; malformed primitives/contracts to
source_corrupt; explicit equality failures to source_binding. Required source
absence is source_missing. Unsupported controlled/multipass forms are explicit
unsupported_source_contract. Missing SearchReceipt returns None only after
genuine successful settled accounting is proven. Future repository translation
is required; this module does not import the future repository.

## Self-review and coverage

- Read proof uses only the provided UoW. Guard's prior terminal reader was
  extracted into require_recorded_budget_settlement with explicit evidence;
  require_settlement_in_transaction delegates without changing its signature.
  No guard mutating method or released call-owner reader changed.
- Union of prior receipt and guard proof checks retained pricing/usage HMACs,
  canonical copies, recomputed charge, all identity/policy/FX/month/reserved
  fields, exact flags, settlement/reconciliation times, call times and now.
  Calls are collected before identity comparison across the complete implicated
  authorization/reservation/attempt union. Ledgers are all reservation-bound
  candidates. Tests cover wrong attempt/authorization/reservation and extras.
- Authentic source_case uses real reserve, route persist/consume, mark sent,
  network-starting, usage attestation, finish, settle/release and freeze writers.
  No fabricated positive settlement inserts. TEMP copies of genuine rows in the
  same private synthetic SQLCipher connection permit negative corruption that
  current CHECK/UNIQUE/FK constraints would otherwise prevent. Main sources are
  not modified by those negative fixtures; no installed/user database is used.
- All open/finished-but-unsettled phases remain outstanding. Conservative
  failed/cancelled/ambiguous settlement charges the full original reservation,
  authentic snapshot and null usage receipt; release supports actual no-call
  and cancelled-call writer shapes. Denied unknown/frozen rows require the
  complete intentionally absent pricing group; hard-limit denial authenticates
  and recomputes its retained positive quote without weakening normal proof.
- Success-only receipt creation preserves old fixed error vocabulary. Reopen
  checks deterministic ID, full tuples, commitment/provider/recorded-review,
  counts/outcome/charge/time. Authentic success without receipt returns None.
- Tests check read-only snapshots on positive and negative reads, no-accepted
  sources, unsupported multipass receipt, historical reopen after 120 days and
  current settings removal, and no historical hard-cap recalculation.
- Record constructors are plain data constructors by explicit root agreement.
  The verifiers are the validating source boundary, not arbitrary construction.
  Async UoW may detach the record class; exact type tests therefore run inside
  the caller callback. No weakening of repository facade or protocol.

Remaining integration limits are intentional: no status repository/index
installation, producer permits, audit lineage/Gate B, bootstrap recovery,
session-summary binding, content-HMAC recomputation or full-table alias/orphan
inventory. Pending independent root review/gate, not implementation/runtime work
in this assigned prerequisite slice. No newly discovered unresolved functional
failure. Existing test warnings and unused mypy platform-override note were
reported, not suppressed.

## Exact final static commands and handback

```
.venv/bin/ruff check apps/core/src/tuntun_core/services/search/receipts.py apps/core/src/tuntun_core/services/budget/evidence.py apps/core/src/tuntun_core/services/budget/guard.py tests/integration/search/test_search_accounting_verification.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/search/receipts.py apps/core/src/tuntun_core/services/budget/evidence.py apps/core/src/tuntun_core/services/budget/guard.py tests/integration/search/test_search_accounting_verification.py
MYPYPATH=apps/core/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/services/search/receipts.py apps/core/src/tuntun_core/services/budget/evidence.py apps/core/src/tuntun_core/services/budget/guard.py
```

All three final commands exited 0 synchronously, with no live session handle;
Ruff: all checks passed; format: 4 already formatted; mypy: no issues in 3 source
files (existing unused override note only). Formatter output was applied solely
via apply_patch; no formatter wrote source files directly.

The last runtime handle was 83288, confirmed terminal exit 0. There are no live
Python/SQL processes owned by this agent. Python/SQL runtime ownership is
explicitly returned to root with this final handback. No Git commit was made.
