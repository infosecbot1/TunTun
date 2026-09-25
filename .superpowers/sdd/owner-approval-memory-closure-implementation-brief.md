# Memory lifecycle and supporting-action closure Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans after root release, with superpowers:test-driven-development and superpowers:verification-before-completion. Steps use checkbox syntax.

**Goal:** Atomically retain truthful first closure evidence for the exact requests invalidated by memory subject revocation, child-consent revocation, and profile deletion.

**Architecture:** A small service-owned scalar port and signer-backed semantic implementation authenticate each existing request and preserve its first closure through the accepted repository. Existing mutation owners keep their selectors and transaction ownership: capture exact pending keys before mutation, run the existing updates unchanged, then sign those captured keys in the same callback. Consent/profile owners cover both their supporting actions and their independent underlying-memory sets.

**Tech Stack:** Existing Python/typing, approval evidence/signing/repository, identity services, SQLCipher and synthetic integration fixtures. No dependency/schema addition.

## Global Constraints / release

- ROOT DESIGN ACCEPTANCE 2026-09-22: full brief9ff1d3 and independent review88bc33
  read; source checks768908/e5ffbb/e93bef confirm scope and both P2 amendments
  below. Only the separate pure-stage release note grants three new paths;
  the nine shared paths remain unreleased pending post-child/direct baselines.
- DESIGN ONLY. No source/test/import/SQL authorization. Root must preserve fresh baselines after current child writer and any direct writer changes; action_memory.py is currently child-owned. Task4 container/auth/action-closure bytes are accepted; preserve its behavior and do not reimplement actor-generation action closure.
- Current `owner-approval-history-next-boundaries.md` and source-map semantics supersede the obsolete direct-decision-open note. This slice implements closures only; child/direct decisions and remaining full history/reader work stay separate.
- Root explicitly confirms inclusion of **supporting action closures** for consent/profile owners, not just underlying memory. This is existing required coverage, not a new authority.
- No public DTO/route/policy/schema/retention change, body read/decryption, new transaction/factory/commit, withdrawal API, arbitrary row cap, or history repair/backfill.
- Mandatory writer dependencies everywhere; no optional/no-op default. Use actual same action_parameters key material, never extract keys from another object or depend on later action runtime.
- Preserve the exact existing pending-row predicates and every nonclosure side effect/order. No new generation or expiry filter. Format0 is authenticated canonical legacy and receives no closure; malformed selected format1 aborts caller transaction.
- Fixed mappings: subject_revoked actor=None; consent_revoked actor=actual revoked receipt.actor_id; profile_deleted actor=actual supplied deletion actor. Never use source decided_by_subject_id as inferred actor.
- Earlier decisions and first closures remain immutable. Later closure time must satisfy existing repository chronology; do not overwrite, suppress integrity failures, or synthesize human reviewed_at. Closure before deadline is closed; equal/after deadline remains expired absent a human decision. Projection rules are not changed here.
- Apply_patch only after release; no source/test mutation during consuming gates. No Git/install/network/live systems/credentials/robot operations. Root owns independent review/fresh acceptance and coordinates the SQL lane.

## Critical source correction (root-adopted)

`ChildMemoryConsentRevocationHandler`'s memory UPDATE (revocation_handlers.py:103–122) is **independent of action_rows**, claims, receipts, and prepared mutations. It expires every pending household/child request with the exact captured child authority receipt+guardian, including a request with no deciding action. Its action UPDATE has separate exclusions. Reusing the guarded action set as the memory selector would omit real closures. The historical source-map wording is corrected by this explicit boundary.

## Exact 12-path ownership

Create:

1. `apps/core/src/tuntun_core/services/actions/approval_closure_port.py` — cycle-free mandatory scalar protocol only.
2. `apps/core/src/tuntun_core/services/actions/approval_closures.py` — actual authenticated semantic closure writer.
3. `tests/unit/actions/test_approval_closures.py` — exact grammar, real signer, failure and first-slot interaction tests.

Modify production:

4. `apps/core/src/tuntun_core/services/identity/subject_revocation.py`
5. `apps/core/src/tuntun_core/services/identity/revocation_handlers.py`
6. `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py`
7. `apps/core/src/tuntun_core/bootstrap/container.py`
8. `apps/core/src/tuntun_core/bootstrap/action_memory.py`

Modify existing tests/fixtures only:

9. `tests/integration/memory/test_sql_memory.py`
10. `tests/integration/memory/test_child_memory_consent_revocation.py`
11. `tests/integration/data_lifecycle/test_export_delete.py`
12. `tests/integration/storage/test_owner_overview_snapshots.py`

Report: `owner-approval-memory-closure-report.md`. No change to accepted generic evidence/model/port/repository, Task4 action adapter/local auth, child/direct semantic writers, or migration.

Exact constructor/helper inventory at planning read:

| API | Production | Direct fixture fallout |
|---|---|---|
| MemorySubjectAuthorityRevocationHandler | container.py:3953 | test_sql_memory.py:2269,2287 |
| ChildMemoryConsentRevocationHandler | container.py:3769 | test_child_memory_consent_revocation.py:840 |
| SqlProfileDataDestroyer | action_memory.py:541 | test_export_delete.py:1840,6452 |
| _close_profile_deletion_inventories | data_lifecycle.py:2817,2857,2929,2948 | test_owner_overview_snapshots.py:798 |

No hidden extra constructor was found by the four-symbol search. Twelve paths are the bounded cost of three actual owners and required fixtures; split review into semantic boundary then hook/composition coverage, not an umbrella redesign. Root must approve exact expansions if new callers appear.

## Task 1: Authenticated semantic closure boundary

**Produces** the following port; it deliberately accepts scalars so identity owners do not runtime-import ApprovalRequestKey → approval_evidence → identity.runtime and create a cycle:

```python
class ApprovalClosureHistoryPort(Protocol):
    def preserve_first_closure_in_tx(
        self, tx: UnitOfWorkProtocol, *, namespace: Literal["action", "memory"],
        request_id: UUID, request_version: int, household_id: UUID,
        cause: Literal["subject_revoked", "consent_revoked", "profile_deleted"],
        actor_subject_id: UUID | None, closed_at: datetime,
    ) -> None: ...
```

Port module imports only datetime/typing/UUID and transaction protocol. Owners may import this runtime-safe port or TYPE_CHECKING it. Concrete `ApprovalClosureHistory(*, evidence: ApprovalEventEvidencePort, commitments: ApprovalEvidenceCommitments)` rejects non-exact signer and owns no SQL/factory/clock. No caller supplies a commitment or first-event policy.

- [ ] Pure unit test first with actual signer and request fixtures from `tests.unit.actions.test_approval_evidence`. Minimal real callable may raise NotImplementedError for behavioral RED; missing imports are not RED.
- [ ] Implement exact scalar validation before evidence access: namespace/cause exact str enum, UUIDs exact (zero valid), request version exact1 (construct ApprovalRequestKey), exact UTC aware-zero-offset datetime. Subject cause requires null actor; consent/profile causes require exact UUID. Revalidate returned exact request key/household; no actor equality to request actor because consent guardian and deletion actor may differ.
- [ ] Complete the same pre-read timestamp grammar with `len(utc_storage(closed_at)) == 27`, using the public storage-time helper after exact/aware/zero-offset checks. Preserve the exact timestamp object; do not add a different year policy or import the evidence module's private validator. Test the year-1 UTC input against the actual canonical storage domain and assert no evidence access whenever that domain rejects it; retain a valid year-9999 boundary case.
- [ ] Implement the full operation after scalar validation:

```python
key = ApprovalRequestKey(namespace, request_id, request_version)
request = self._evidence.require_existing_request_in_tx(
    tx, key=key, household_id=household_id
)
if request is None:
    return
if type(request) is not ApprovalRequestEvidence:
    raise TypeError("exact approval request required")
request.__post_init__()
if request.key != key or request.household_id != household_id:
    raise PermissionError("approval closure request mismatch")
self._evidence.put_closure_in_tx(tx, ApprovalClosureEvidence(
    key=key, household_id=household_id,
    request_commitment=self._commitments.seal_request(request).commitment,
    cause=cause, actor_subject_id=actor_subject_id, closed_at=closed_at,
))
```

Accepted `put_closure_in_tx` authenticates both slots, validates request-created/decision time bounds, returns without rewriting an existing closure only if the new time is not earlier, and preserves a decision alongside closure. Do not catch its errors. No new deadline exclusion: at/after deadline closure is a valid observed fact.

- [ ] Unit matrix: both namespaces/all causes/actor mappings; canonical None/no write; wrong namespace/version/UUID/time/cause before read; exact returned request and identity check; real sealed commitment; read/write errors preserve identity; supplied actor different from request actor accepted for consent/profile; exact timestamp forwarded. Strict storage spy proves same tx and read-before-write. Existing storage tests plus real owner tests below prove immutable first slots—do not claim a permissive spy proves SQL retention.
- [ ] Explicit constructor negatives pass an unrelated object and a non-exact signer subclass/proxy and assert rejection before evidence access. Evidence port remains structural; exact type applies to ApprovalEvidenceCommitments only.

Command: `.venv/bin/python -m pytest --noconftest tests/unit/actions/test_approval_closures.py -q --tb=short`.

## Task 2: Three existing mutation owners, exact selection before update

All constructors gain required keyword `closures: ApprovalClosureHistoryPort`; store `_closures`. Helper `_close_profile_deletion_inventories` gains required keyword `closures`. Do not alter external service APIs or existing reason/threshold semantics.

Each selected SQL key must round-trip canonically before calling the port:

```python
if type(raw_id) is not str or type(raw_version) is not int or raw_version != 1:
    raise ValueError("invalid closure source identity")
request_id = UUID(raw_id)
if str(request_id) != raw_id:
    raise ValueError("invalid closure source identity")
closures.preserve_first_closure_in_tx(
    tx, namespace=namespace, request_id=request_id, request_version=raw_version,
    household_id=household_id, cause=cause, actor_subject_id=actor,
    closed_at=closed_at,
)
```

No filter by evidence format: canonical legacy still receives the existing source transition; malformed format1 is never skipped. Existing schema-absence feature checks remain around source selection as before; do not invent an absent-evidence-table success fallback when memory/action schema is installed.

### 2A. Subject memory revocation

- [ ] Inside existing `expire_pending` after `_table_exists("memory_proposals")`, capture:

```sql
SELECT proposal_id,proposal_version FROM memory_proposals
WHERE household_id=? AND subject_id=? AND status='pending'
```

- [ ] Execute original UPDATE unchanged; loop captured keys with namespace memory, subject_revoked, actorNone, original now. Exactly one existing run_sync callback; no new subject generation or expiry constraint. `through_generation` remains unused by this owner exactly as today. Task4 remains sole actor-generation action-closure owner.

### 2B. Child-consent revocation

- [ ] Retain all receipt/auth input guards and existing prepared mutation logic. At start of callback capture memory rows with this independent predicate (parameters are receipt household/subject twice, replaced receipt, receipt guardian):

```sql
SELECT memory.proposal_id,memory.proposal_version FROM memory_proposals AS memory
WHERE memory.status='pending' AND memory.household_id=? AND memory.subject_id=?
AND EXISTS(SELECT 1 FROM memory_proposal_child_authorities AS authority
 WHERE authority.proposal_id=memory.proposal_id
 AND authority.proposal_version=memory.proposal_version
 AND authority.household_id=? AND authority.subject_id=?
 AND authority.child_consent_receipt_id=? AND authority.guardian_id=?)
```

- [ ] Keep original `action_rows` join and prepared UPDATE unchanged. For each action row, immediately before its action UPDATE, capture eligibility using the **same UPDATE WHERE**: exact id/household/guardian/pending/resource memory/allowed three actions, null execution_receipt_id, and NOT EXISTS any execution claim or receipt. Select `id,1` only. Do not apply prepared state/metadata predicates as additional action filters; prepared expiry and action expiry have different guards.
- [ ] Execute original action UPDATE and sign only that captured eligible action with consent_revoked/receipt.actor_id/now. Preserve claims and receipt exclusions regardless of claim state. After original memory UPDATE sign every separately captured memory key, including no-action and claim-excluded-action cases. No source clause is broadened or narrowed.

### 2C. Profile deletion inventories

- [ ] At helper start, under original source-table existence checks, capture both exact sets before any inventory UPDATE:

```sql
SELECT id,1 FROM action_proposals
WHERE household_id=? AND subject_id=? AND status='pending' AND id<>?
SELECT proposal_id,proposal_version FROM memory_proposals
WHERE household_id=? AND subject_id=? AND status='pending'
```

The excluded ID is the actual deletion proposal. Do not add consent-style claim/receipt exclusions: profile's current action UPDATE has none. This can reach accepted external actions still pending; preserve their decision while adding first closure.
- [ ] Preserve every original inventory action and order: session detachment, owner/consent/enrollment/biometric/settings/search budget handling, auth/session revocation, action expiry/result terminalization, memory record soft deletion, memory pending expiry, timers. After each original action/memory UPDATE, sign its captured keys with profile_deleted/supplied actor and `parse_utc_storage(now_text)` (no new clock sample). No physical row deletion or retention change.
- [ ] Store `_closures` in SqlProfileDataDestroyer and pass to **all four helper calls**, including both retry/tombstone paths and both cascade/noncascade paths. Cascade subject revocation may already expire the memory row and write subject_revoked first; the later profile selector then correctly sees no pending row. Preserve this fact, not overwrite it as profile_deleted.

## Task 3: Same-key composition and bounded fixture compatibility

- [ ] container.py `build_task1_identity_container`: alongside the accepted Task4 signer/repository setup create a separate stateless ApprovalClosureHistory using actual `keys.action_parameters`; inject into MemorySubjectAuthorityRevocationHandler. Do not access `_evidence` or keys on Task4's adapter. Its accepted ActionAuthoritySubjectRevocationHandler mapping remains unchanged.
- [ ] container.py `_build_task1_identity_services`: independently construct same-key repository/signer/semantic writer before ChildMemoryConsentRevocationHandler. Identity construction precedes action runtime, so no later-instance dependency.
- [ ] action_memory.py: the destroyer is in **separate** `build_sqlcipher_lifecycle_external_action_provider(..., keys, ...)`, not textually earlier execution inside the action-runtime builder. Construct same-key stateless writer locally there and inject. Do not move child writer/runtime declarations or add a new builder argument unnecessarily.

Common explicit construction (local names may avoid collisions):

```python
closure_commitments = ApprovalEvidenceCommitments(PrivateCommitmentService(keys.action_parameters))
closures = ApprovalClosureHistory(
    evidence=ApprovalEvidenceRepository(commitments=closure_commitments),
    commitments=closure_commitments,
)
```

- [ ] Update the six direct fixture callsites in the inventory with **real** writer over their actual staging keys: test_sql_memory uses task1_test_identity_keys; child consent uses its same keys; export/delete uses `_task1_test_keys`; overview uses its runtime fixture's actual identity key provider. No no-op writer even when selected set is empty/legacy. For subject fixture consolidate each newly owned factory and close in finally rather than creating untracked inline factories.
- [ ] Preserve canonical legacy raw fixtures: `_seed_action_prepared` in consent test manually inserts action rows without format marker override and thus remains format0; do not fabricate signatures for its opaque dummy bodies. Its existing scalar exclusion cases remain valuable. Add separate real-staged format1 positive actions using `_prepare` from test_child_memory_decisions, not retroactive row signing.
- [ ] `_clone_memory_proposal` in consent tests copies format1 but no envelope; current clones are **excluded** by household/subject/guardian/receipt/status/absent authority and must remain untouched, proving no global scan. Do not silently downgrade malformed selected rows to make tests pass. New selected positive rows must be real staged requests.
- [ ] Profile legacy inventory rows and overview caller retain existing assertions. Injecting real closures must not alter claim disposal, accepted receipts, overview external-pending count, or profile restoration/backup behavior.

## Task 4: Authentic RED/GREEN and atomicity evidence

- [ ] First real subject RED: extend existing `test_memory_subject_revocation_expires_pending_proposals_transactionally` to authenticate one closure for its already-real staged format1 request inside callback UoW, then assert absence after implicit rollback and exact signed row after committed repeat. Before hook implementation, source expires but closure is absent—genuine behavioral RED, not missing constructor/import.
- [ ] First real consent RED: extend existing `test_real_child_consent_revoke_expires_proposal_captured_by_exact_old_receipt` (no deciding action) to require memory closure, fixed guardian actor, replaced receipt selection and original request commitment. Add real `_prepare` action-backed case proving both namespace closures. Existing `_revoke_child_memory_consent` calls actual consent service; retain its explicit synthetic credential-boundary qualification rather than claiming a WebAuthn ceremony.
- [ ] Consent matrix: unrelated household/child/guardian/receipt, terminal memory, absent child authority excluded; no-action selected; claim/receipt-protected action excluded while its underlying pending memory still selected; prepared metadata guards preserved independently. Open actual signed events with same key material. For legacy raw action fixture assert zero action backfill. For real pending action selected closure prove distinct memory/action commitments and same receipt.actor/time.
- [ ] Profile first real positive: add authentic format1 pending memory and action requests to the actual lifecycle database using real staging services with `_task1_test_keys`, alongside retained accepted decision rows. Use actual `SqlProfileDataDestroyer` with and without its real subject cascade, plus existing `_sql_profile_deletion_service` full soft-closure fixture. Do not claim raw `_seed_deletion_inventory` format0 rows prove signing. Verify source/request/decision retention, expected first cause, source terminal status and unchanged deletion proposal exclusion. Exercise original four helper routes including retry/tombstone; stable first bytes on repeat.
- [ ] Required first-slot tests: pending source with earlier valid accepted-action event keeps its event bytes; first closure survives later valid different cause/time; a time earlier than stored closure/decision fails according to existing repository. Memory already approved/rejected is excluded and retains decision. Exact deadline before/equal/after all permit truthful closure insertion; no human reviewed_at is generated.
- [ ] For each owner inject a selected malformed format1 request using legal missing/bad MAC/crosslinked real envelope or source mismatch, then call the actual owner. Snapshot source/request/events and actual related side effects before; witness source UPDATE before closure rejection through SQL listener/inside-UoW read; rollback restores exact baseline. No FK/trigger disabling. A single valid row may be processed before another bad row; compare after rollback rather than assume row order.
- [ ] Consent failure proof must retain actual receipt/current-consent update, supporting action/prepared rows, memory status, both evidence tables, and audit rollback; extend existing audit-failure test with evidence assertions. Profile failure proof must preserve profile generation/version, deletion-job/tombstone state, inventory actions, pending requests/events, memory soft-delete fields, and real rollback of managed in-transaction search/budget effects. Distinguish earlier separately committed service phases: session shutdown or backup phases outside the destroyer transaction are not falsely claimed rolled back. Do not run real backups/providers.
- [ ] Actual task cancellation after the persistence callback but before commit uses finally-owned task+waiter, timeout/early-completion handling and the actual async UoW. Cancel outside worker, release gates/join in finally, remove listeners in finally. Assert no committed closure/source subset. Keep factories closed on assertion failure.
- [ ] Pure unit and all real-positive paths must run RED→GREEN under root lane release. Exact callable scaffolds may raise NotImplementedError; preserve task4/child source freezes. Read-only authored tests alone are not acceptance.

## Final gates and handoff

After all 12 paths frozen, run sequentially in the sole released SQL lane:

```sh
.venv/bin/python -m pytest --noconftest tests/unit/actions/test_approval_closures.py -q --tb=short
.venv/bin/python -m pytest tests/integration/memory/test_sql_memory.py tests/integration/memory/test_child_memory_consent_revocation.py -q --tb=short
.venv/bin/python -m pytest tests/integration/data_lifecycle/test_export_delete.py tests/integration/storage/test_owner_overview_snapshots.py -q --tb=short
.venv/bin/python -m pytest tests/integration/identity/test_subject_revocation_handlers.py tests/integration/identity/test_profile_revocation.py tests/integration/memory/test_child_memory_decisions.py tests/integration/storage/test_action_approval_revocation_history.py tests/contract/test_dependency_direction.py -q --tb=short
.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-memory-closure-mypy apps/core/src/tuntun_core/services/actions/approval_closure_port.py apps/core/src/tuntun_core/services/actions/approval_closures.py apps/core/src/tuntun_core/services/identity/subject_revocation.py apps/core/src/tuntun_core/services/identity/revocation_handlers.py apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/action_memory.py
```

Ruff check and Ruff format --check on **exact 12-path manifest above**, explicit paths not broad repository formatter. Record every full command/output/count/warning, same-handle terminal status, RED type versus fixture error, twelve hashes/beforecopy comparison and remaining concerns. Independent spec/quality review + root fresh combined gate required before acceptance; no branch/commit action. Broad profile regression cost is real and belongs to this component; do not replace it with a parent-delete FK schema test.

## Self-review / concrete scope limits

No unresolved product choice found. Both supporting-action and independent-memory sets are explicit; no accidental claim/receipt restriction on memory or profile action expiry. Port separation prevents an identity/evidence import cycle without moving accepted auth code. Same-key construction works before later runtimes and preserves the live child builder after its fresh-baseline handoff. Existing closure model/repository can represent every required fact and first-event policy; no missing evidence API.

Source-backed fixture risks are recorded: legacy dummy action bodies must remain legacy; excluded cloned malformed memory rows must not trigger global authentication; actual selected format1 rows must be staged/signed; profile outer service has more than one transaction and only the failing owned transaction is rollback-atomic. Source shape/canonical key errors abort rather than silently skip. No source/test edit, import, collection, SQL, tests, or live operation occurred while writing this brief.
