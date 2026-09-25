# Task2C staging port clarification

Recommendation: one new service-owned Protocol module, plus explicit injection of the existing pure commitment service. No service import (including TYPE_CHECKING) of the SQL repository. No transaction owner or class refactor.

## Exact shared interface

New `apps/core/src/tuntun_core/services/actions/approval_evidence_port.py`:

```python
from typing import Protocol
from uuid import UUID
from tuntun_core.services.actions.approval_evidence import (
    ApprovalRequestEvidence, ApprovalRequestKey,
)
from tuntun_core.services.transactions.protocols import (
    AsyncUnitOfWorkProtocol, UnitOfWorkProtocol,
)

class ApprovalRequestEvidencePort(Protocol):
    def put_request_in_tx(
        self, tx: UnitOfWorkProtocol, value: ApprovalRequestEvidence,
    ) -> None: ...

    async def put_request_in_uow(
        self, uow: AsyncUnitOfWorkProtocol, value: ApprovalRequestEvidence,
    ) -> None: ...

    def require_existing_request_in_tx(
        self, tx: UnitOfWorkProtocol, *, key: ApprovalRequestKey,
        household_id: UUID,
    ) -> ApprovalRequestEvidence | None: ...

    async def require_existing_request_in_uow(
        self, uow: AsyncUnitOfWorkProtocol, *, key: ApprovalRequestKey,
        household_id: UUID,
    ) -> ApprovalRequestEvidence | None: ...
```

Both constructors receive mandatory keyword `approval_evidence: ApprovalRequestEvidencePort` and `approval_commitments: ApprovalEvidenceCommitments`. The second is a permitted service-layer concrete pure dependency, not an adapter. Bootstrap constructs one real pure service from `keys.action_parameters`, supplies it to both staging services and the concrete repository. Call its public `commit_memory_draft(draft)` directly; do not expose/extract the repository's signer or private key. No extra HMAC Protocol is necessary.

The added `require_existing_*` methods are read-only and never sign, insert, mark or repair. Their contract:

- Require an exact existing parent for namespace/ID/version/household. Missing parent, unknown marker, malformed parent metadata or inconsistent evidence fails closed.
- Marker0 and no request evidence: return None (explicit legacy); marker0 plus evidence: fail.
- Marker1: require exactly one sealed request, authenticate with the real current-key pure opener, and match its key/household and every corresponding retained immutable parent scalar. Return the verified original request, never evidence rebuilt from today's rule.
- Marker1 with missing/bad evidence fails. Do not silently downgrade it to legacy.
- The async method's single run_sync returns only a primitive parent/evidence snapshot; authenticate/reconstruct/check outside that worker callback before returning the typed request. Do not implement it by returning the synchronous method's dataclass through run_sync.
- The synchronous method can authenticate inside the existing memory callback; its dataclass remains callback-local. Share a private primitive loader and pure checker between the methods, not a nested UoW.

## Exact called staging changes

`services/actions/proposals.py:310–359`: replace the one `validate` call with `facts = validate_with_approval_facts(draft, context); validated = facts.validated`. Keep the existing provenance check, exact source check, current-subject lookup, captured `generation`, captured `now`, expiry rejection and candidate construction unchanged. Facts must hold the same single registry lookup/rule used for validation; do not call registry again for evidence.

New-row branch immediately after `await uow.action_proposals.insert(candidate)`, before staged audit/return: build the closed request from candidate plus exact validated draft/facts, using **candidate.subject_authority_generation**, candidate.created_at/expires_at, separate actor/target and exact optional resource. For memory.propose use public full-draft commitment helper on its exact nested draft after scope checks. Await `put_request_in_uow(uow, request)` in that same caller-owned UoW. Repository signs/inserts and updates source marker atomically; no commit in the port.

Existing branch at `proposals.py:349–355`: retain `_open_persisted` and `_same_retry` as-is (the latter at455–486 verifies existing validated content and provenance/generation). After that succeeds, call `require_existing_request_in_uow` with the **existing** row's key/household. If returned, compare its closed draft-derived metadata to `loaded.validated` plus existing provenance/generation/created/deadline; use the original signed policy digest/risk, not facts.rule from this invocation. In particular verify separate target, exact memory reference/intention and full-draft HMAC if applicable. Do not call `put_request*` or seal on retry. Current validation may still reject a retry after a policy change under existing behavior; this proposal does not relax it or retrofit historical policy.

`adapters/sqlcipher/local_memory.py:139–277`: keep existing exact draft/context/current-profile/child-authority checks and captured now. Use the same mandatory shared Protocol here although this class happens to be an adapter. Compute needed pure draft commitment from the exact validated draft/context without signer extraction (once per invocation is sufficient).

Within existing `stage_in_tx`, after `_proposal_row_by_idempotency` and all existing draft/context/child-authority retry checks (`206–229`), call synchronous `require_existing_request_in_tx`. If returned, compare its exact memory metadata, **stored** created_at, draft deadline and full-draft commitment to the already opened existing draft/context. Never substitute current now for historical creation. None means supported unmodified legacy, not an instruction to backfill. Return the original MemoryProposal as today.

Keep expired-without-insert branch (`233–234`) evidence-free. New-row branch: after actual INSERT and optional `_insert_child_proposal_authority` (`243–275`), build exact underlying-memory request using captured now/draft/context; call `put_request_in_tx` before returning pending. It is inside the same callback/transaction, not another run_sync. Failure propagates so caller rolls back parent, child authority, evidence and marker together.

## Why this is the minimal seam

`ActionProposalUnitOfWork` already structurally extends `AsyncUnitOfWorkProtocol` (`proposals.py:96–103`), so no concrete UoW import or extension is needed. Existing transaction protocols (`services/transactions/protocols.py:13–40`) provide execute/run_sync and caller-owned commit/rollback. Existing pure service exposes the exact memory helper publicly; no adapter dependency is needed to access it.

The two added retry methods centralize source-marker/evidence integrity without adding a legacy proof adapter. Caller-specific body/draft-derived equality remains in the already-authorized staging path, not GET. Legacy retries preserve existing authority and return behavior but acquire no new evidence, read availability or historical assurance. Reference lookup/retained decision/history verification remains outside this staging port.

Read-only clarification only: no source/test changes or test runs. Narrow inspection covered actual action staging/retry, actual LocalMemoryProposalService staging, transaction protocols and the frozen pure API; no new authority, execution path or private-body read route proposed.
