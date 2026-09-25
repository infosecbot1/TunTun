## Task 1: Canonical authenticated latest-decision assessment

**Files:**
- Modify `apps/core/src/tuntun_core/services/identity/consent.py`.
- Create `tests/unit/identity/test_consent_latest_assessment.py`.
- Existing covering tests: `tests/unit/identity/test_consent_current_assessment.py`, `tests/unit/identity/test_consent.py`.

**Produces:**
```python
type ConsentLatestState = Literal["granted", "revoked", "expired", "missing", "not_yet_valid", "authority_changed"]
@dataclass(frozen=True, slots=True)
class ConsentLatestAssessment:
    state: ConsentLatestState
    latest_receipt: ConsentReceipt | None
    observed_at: datetime
    next_change_at: datetime | None

def applicable_consent_purposes(profile_class: ProfileClass) -> tuple[ConsentPurpose, ...]: ...
# ConsentService method, same repository/UoW/now as current assessment
async def assess_latest_in_uow(self, uow: IdentityUnitOfWork, subject_id: UUID,
                              purpose: ConsentPurpose, now: datetime) -> ConsentLatestAssessment: ...
```

- [ ] Add a missing-assessment RED with actual identity fixtures:
  ```python
  async with identity_env.uow_factory() as uow:
      result = await consent_service.assess_latest_in_uow(uow, child.id, ConsentPurpose.FACE, identity_env.clock.now())
      assert result.state == "missing" and result.latest_receipt is None
      assert result.next_change_at is None
      await uow.rollback()
  ```
  Run `.venv/bin/pytest tests/unit/identity/test_consent_latest_assessment.py -q --tb=short`;
  confirm intended absent method/result failure, not fixture/import setup failure.
- [ ] Implement exact validated result and method according to spec. Reuse
  `_validate_receipt`, `_require_current_subject`, `_require_receipt_authority`;
  do not duplicate signer logic or refactor the existing current APIs. Add the
  exact applicability tuple function and test owner/adult/k2/n1 plus invalid types.
- [ ] Extend RED/GREEN matrix: all six states, exact start/expiry equality,
  unbounded grant, future latest after older current, revoked latest, signed stale
  guardian ID/generation, guardian precedence over revoked/expired/future, invalid
  HMAC/scope/adult actor, bad UUID/enum/subclass/bypass-built receipt/profile,
  unsafe guardian generation/UTC, inactive/revoked subject, invalid granted interval.
  Result constructor must reject incoherent state/receipt/time/next boundary and
  preserve exact observed time. Existing legacy currentness tests must not change.
- [ ] Run the three covering unit files once; Ruff/format and strict mypy on touched
  production source using existing config. Report exact commands/results/hashes,
  original RED reason, retained warning and no live sessions; freeze for review.

