# Owner memory readers Task 1 brief

Prerequisite: root-accepted child writer gate and a fresh owner-memory-readers
baseline. Read the complete authoritative owner-memory-readers design and the
Global Constraints in its companion plan. No Git writes/install/live systems.
Exact ownership below; do not edit other task files. Full goal remains active.

Own source: apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py and
apps/core/src/tuntun_core/services/identity/consent.py. Own tests:
tests/integration/memory/test_child_memory_projection.py,
tests/unit/identity/test_consent.py, new tests/unit/identity/test_consent_current_assessment.py,
and new tests/integration/memory/test_owner_memory_projection.py.
Write report to .superpowers/sdd/owner-memory-readers-task-1-report.md.

## Task 1: Canonical owner visibility and authoritative consent time

**Read:** both owned source files; `tests/integration/memory/test_child_memory_projection.py`; `tests/integration/memory/test_child_memory_decisions.py`; `tests/integration/memory/test_child_memory_proposal_authority.py`; `tests/identity_support.py`. Keep existing recall/export consumers as regression anchors.

**Produces:** the following exact public interface in the existing modules. Definitions below are the interface contract, with validation added by the steps that follow.

```python
# services/identity/consent.py
@dataclass(frozen=True, slots=True)
class ConsentCurrentAssessment:
    current_receipt: ConsentReceipt | None
    denial_reason: Literal[
        "current_consent_required", "current_primary_guardian_consent_required"
    ] | None
    next_change_at: datetime | None

async def assess_current_in_uow(
    self, uow: IdentityUnitOfWork, subject_id: UUID,
    purpose: ConsentPurpose, now: datetime,
) -> ConsentCurrentAssessment: ...

# adapters/sqlcipher/memory_projection.py
MemoryProjectionPurpose = Literal[
    "recall", "profile_export", "single_export", "owner_browser"
]
MemoryVisibility = Literal["body", "opaque", "none"]

@dataclass(frozen=True, slots=True)
class MemoryConsentAssessment:
    state: Literal["current", "blocked", "unavailable"]
    reason: Literal[
        "verified_child_authority", "missing_child_authority", "stale_child_binding",
        "current_child_consent_required", "invalid_child_audience",
        "no_applicable_summary_source", "not_visible",
    ]
    receipt_id: UUID | None
    receipt_expires_at: datetime | None

@dataclass(frozen=True, slots=True)
class MemoryProjectionAuthorization:
    visibility: MemoryVisibility
    metadata: MemoryReadMetadata
    context: MemoryReadContext
    purpose: MemoryProjectionPurpose
    checked_at: datetime
    consent: MemoryConsentAssessment
    current_subject_authority_generation: int
    current_guardian_generation: int | None
    current_owner_generation: int | None
    next_change_at: datetime | None

    @property
    def may_read_body(self) -> bool:
        return self.visibility == "body"

    @property
    def current_child_consent_receipt_id(self) -> UUID | None:
        return self.consent.receipt_id

async def load_metadata_in_uow(
    self, uow: IdentityUnitOfWork, memory_id: UUID,
) -> MemoryReadMetadata | None: ...

async def authorize_metadata_in_uow(
    self, uow: IdentityUnitOfWork, metadata: MemoryReadMetadata,
    context: MemoryReadContext, *, purpose: MemoryProjectionPurpose, now: datetime,
) -> MemoryProjectionAuthorization: ...

async def read_authorized_body_in_uow(
    self, uow: IdentityUnitOfWork, authorization: MemoryProjectionAuthorization,
    *, now: datetime,
) -> MemoryRecord | None: ...
```

- [ ] Add typed assessment tests in `test_consent_current_assessment.py` using existing identity fixtures: missing, non-granted, expired/equality, current bounded/unbounded, future-created latest granted receipt, fixed guardian mismatch, wrong purpose/class, wrong household, bad HMAC, and constructed invalid receipt/result fields. Verify latest future receipt blocks without falling back to an older current receipt. Use real signed receipt construction/service fixtures for authenticity assertions.

  Assert current: `assessment.current_receipt == receipt`, `assessment.denial_reason is None`, `assessment.next_change_at == receipt.expires_at`. Assert eligible future: no current receipt, `current_consent_required`, exact future creation boundary. Assert missing/revoked/expired/fixed mismatch: documented denial, null boundary. Corrupt future receipt must raise `ConsentDenied("consent_receipt_hmac_invalid")`; legacy `require_current_in_uow` must still raise `current_consent_required` first for that same temporal case.

- [ ] Run `.venv/bin/pytest tests/unit/identity/test_consent_current_assessment.py -q`; expect failure because the typed API is absent, not because imports/fixtures are broken.

- [ ] Implement the dataclass validation and `ConsentService.assess_current_in_uow`; share private subject/purpose and receipt-authenticity/guardian helpers with `require_current_in_uow`. Preserve require-current's existing order (absent/non-granted/future/expired before authenticity) and exact return/error behavior. The assessment authenticates every receipt whose facts it reports, including negative temporal cases. Enforce exclusive current receipt versus documented denial, exact immutable fields/UTC, matching subject/purpose/household, no writes; unexpected authority/service errors propagate. Current boundary is future expiry; otherwise-current future receipt boundary is creation; time-stable denials have null boundary. Revalidate returned objects after awaits.

- [ ] Add `assess_current_in_uow` with the exact signature above to `ChildMemoryConsentVerifierPort` in `memory_projection.py`. Add owner-browser decision tests and exact dataclass validation tests. Reject bool generations/versions, non-UTC decision dates, invalid literals, receipt fields on blocked/unavailable, current without complete exact binding, zero subject generation outside pre-active NONE, invalid purpose/visibility combinations, and constructed invalid context/authority/result objects. Keep all strict source fields checked at public method boundaries, not only construction.

- [ ] Run `.venv/bin/pytest tests/integration/memory/test_owner_memory_projection.py -q`; expect missing owner-browser decision support. Then implement tri-state evaluation and derived compatibility properties. Require current actual owner generation for owner-browser before visible output; require active same-household target; child working is NONE. Adult private-self/shared/policy is BODY, other-private/invalid ordinary audience OPAQUE; adult summary is unavailable. Child missing legacy proof/stale binding/known consent denial/unsigned invalid audience is OPAQUE blocked; complete child binding outside guardian-child audience is OPAQUE current; permitted guardian-child/explicit child-safe household-all/child policy with actual owner is BODY current. All child checks precede policy override; historical child binding never becomes an adult bypass. Contradictory signed metadata or missing required child-safe evidence is an error.

- [ ] Combine authoritative consent `next_change_at` with future metadata/binding creation/update boundaries even for currently NONE/nonmatching candidates. Do not call consent merely to speculate about time when fixed missing/stale authority independently blocks the record. For owner-browser require the typed assessment method with no denial fallback. For other purposes preserve require-current behavior and BODY/NONE outcomes.

- [ ] Make expiry purpose-specific in both metadata and exact-body SQL. Owner-browser permits retained expired rows; recall/profile/single export retain their existing `valid_until IS NULL OR valid_until > now` guards and candidate restrictions. Body reload/re-authorize/check exact row/parse full content/verify final claim remain mandatory. Revalidate supplied authorizations before consuming them; no fabricated BODY result is a bearer capability.

  Pattern for the existing real writer fixture (`_approve`, `_make_current_owner`, `_statements`):

  ```python
  _make_current_owner(child_runtime)
  memory_id = await _approve(child_runtime)
  queries = child_runtime.runtime.memory_queries
  async with child_runtime.factory() as uow:
      metadata = await queries.load_metadata_in_uow(uow, memory_id)
      assert metadata is not None
      decision = await queries.authorize_metadata_in_uow(
          uow, metadata,
          MemoryReadContext(household_id=child_runtime.household_id,
                            actor_subject_id=child_runtime.guardian_id),
          purpose="owner_browser", now=child_runtime.clock.now(),
      )
      assert decision.visibility == "body"
      assert decision.consent.state == "current"
      assert decision.current_owner_generation is not None
      await uow.rollback()
  ```

- [ ] Update existing `replace(auth, may_read_body=True)` coverage in `test_child_memory_projection.py` for the now-derived property: fabricate `visibility="body"` only where the snapshot remains structurally valid, otherwise construct invalid objects explicitly and assert rejection. Preserve the intent: both fabricated and stale snapshots cannot trigger unauthorized body SQL. Add actual SQL observation for NONE/OPAQUE/known denial/HMAC failure; assert no selected `content_json`, not merely that a mock body function was untouched.

- [ ] Run `.venv/bin/pytest tests/unit/identity/test_consent.py tests/unit/identity/test_consent_current_assessment.py tests/integration/memory/test_child_memory_projection.py tests/integration/memory/test_owner_memory_projection.py tests/integration/memory/test_child_memory_consent_revocation.py tests/integration/data_lifecycle/test_memory_export_projection.py tests/integration/data_lifecycle/test_profile_export_authority_gate.py -q`. Expect all pass, including receipt replacement, expiry equality, final claim corruption, owner/guardian/subject generation changes, actual six-kind writer-produced records, and unchanged non-browser expiry exclusions. Review Task 1 before Task 4 consumes its decisions.
