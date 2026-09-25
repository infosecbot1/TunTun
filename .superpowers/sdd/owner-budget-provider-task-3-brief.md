### Task 3: Shared activation and authenticated real readers

**Files:**
- Create: `apps/core/src/tuntun_core/adapters/sqlcipher/owner_provider_budget_views.py`.
- Create: `apps/core/src/tuntun_core/services/budget/freeze_assessment.py`.
- Modify: `apps/core/src/tuntun_core/adapters/sqlcipher/cloud_activation_evidence.py`.
- Modify: `apps/core/src/tuntun_core/services/providers/openai_speech_activation_commissioning.py`.
- Modify: `apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py` (delegate existing binding only).
- Create: `tests/integration/storage/test_owner_provider_budget_views.py`, `tests/unit/budget/test_freeze_assessment.py`.
- Modify: `tests/integration/providers/test_sql_cloud_activation_evidence_store.py`, `tests/unit/poc/test_installed_live_cloud_production.py` as required by shared helper regression.

**Interfaces:**
```python
class SqlOwnerProviderBudgetReader:
    def __init__(self, *, household_id: UUID,
                 async_uow_factory: AsyncUnitOfWorkFactory, clock: ClockPort,
                 authority: OwnerMetadataAuthority,
                 sources: OwnerProviderBudgetReadSources) -> None: ...
    async def providers(self, context: OwnerRequestContext) -> OwnerProviderListView: ...
    async def budget(self, context: OwnerRequestContext) -> OwnerBudgetView: ...

# On SqlCloudActivationEvidenceStore; no transaction ownership changes:
def read_current_openai_speech_pair_in_uow(self, transaction: UnitOfWorkProtocol,
       *, observed_at: datetime) -> tuple[bytes, bytes]: ...

def require_current_openai_speech_policy_in_transaction(
    transaction: UnitOfWorkProtocol, *, runtime_identity: RuntimeProviderIdentity,
    observed_at: datetime) -> OpenAISpeechActivationPolicySnapshot: ...
```
Move the installed current-pair class/function into the commissioning service as
`CurrentOpenAISpeechActivation` and `require_current_openai_speech_activation`;
preserve installed private aliases if tests/imports need compatibility. The new
policy helper can use a frozen no-I/O identity reader with existing ReviewStore;
do not edit Task 1's review.py or change its enforcement read/I/O ordering.
Freeze parser returns only the public primitive state/reason/time plus an internal
unknown-accounting bool; its SQL caller verifies reservation/binding association.

- [ ] Prepare tests against private real SQLCipher and actual owner authority;
  create missing-interface RED, then real happy projections and failure cases.
  ```python
  before = snapshot_database(tx)
  result = await reader.budget(owner_context)
  assert result.projected_micros_sgd == settled + reserved
  assert snapshot_database(tx) == before
  ```
  Use the fixture's real transaction sequencing, not two concurrent transactions
  on one serialized connection. Test multi-household, wrong owner, missing/
  orphan/mismatched bindings, all freeze reasons and malformed marker, below-cap
  freeze, overflow/null totals, exact cap equality, month boundary, revoked/expired
  owner across identity and terminal await, backwards time, all expiry boundaries,
  unknown liability with nonzero recorded floor, no SQL writes/commit, no nested
  UoW or Keychain under lock, cancellation and exception privacy.
- [ ] Run focused RED; implement only after Tasks 1/2 interfaces are accepted.
- [ ] Implement actual assessment/activation/accounting consumption as designed.
  Reuse existing owner authorization pattern with pre-identity and same-UoW final
  checks. Keep primitive transfer and source exceptions separated from auth denial.
  Actual source unavailability must not hide independently valid budget totals.
- [ ] Run focused GREEN, existing activation unit/integration suites and installed
  guest PTT rehearsal; scoped Ruff/mypy. Report, freeze and independently review.

