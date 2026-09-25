### Task 2: Actual runtime sources, authenticated readers and production wiring

**Files:**
- Create `apps/core/src/tuntun_core/bootstrap/owner_reachy_access_sources.py`.
- Create `apps/core/src/tuntun_core/adapters/sqlcipher/owner_reachy_access_views.py`.
- Modify `apps/core/src/tuntun_core/bootstrap/container.py`, `bootstrap/owner_read_views.py`, `bootstrap/owner_mutations.py`.
- Create `tests/unit/api/test_owner_reachy_access_sources.py`, `tests/integration/storage/test_owner_reachy_access_views.py`, `tests/integration/test_owner_reachy_access_http.py`.
- Migrate required source-bundle fixture arguments only in `tests/unit/api/test_owner_read_composition.py`, `test_owner_profile_composition.py`, `tests/integration/storage/test_owner_read_runtime.py`, `test_owner_profile_results.py`, `test_owner_profile_mutations.py`, `test_owner_memory_mutations.py`, and `tests/integration/test_owner_provider_budget_http.py`.
- Extend `tests/integration/reachy/test_production_composition.py` with no-I/O source-identity composition test if that is the existing real container seam.

**Interfaces:**
```python
@dataclass(frozen=True, slots=True, repr=False)
class OwnerReachyAccessReadSources:
    boundary: OwnerApiBoundaryConfig
    supervisor: ReachyTransportSupervisorState | None
    current_session: CurrentReachySessionChannel | None
    privacy_authority: PrivacyAuthorityStore | None

class OwnerReachyAccessReader:
    def __init__(self, *, household_id: UUID,
                 async_uow_factory: AsyncUnitOfWorkFactory, clock: ClockPort,
                 authority: OwnerMetadataAuthority,
                 sources: OwnerReachyAccessReadSources) -> None: ...
    async def reachy(self, context: OwnerRequestContext) -> OwnerReachyStatusView: ...
    async def access(self, context: OwnerRequestContext) -> OwnerAccessStatusView: ...

# On ProductionContainer, source references from self only:
def owner_reachy_access_read_sources(self, boundary: OwnerApiBoundaryConfig
                                   ) -> OwnerReachyAccessReadSources: ...
```
Both builders gain required keyword `reachy_access_read_sources`. Production
read bundle sets `bound_boundary=sources.boundary`, `reachy_reader=reader.reachy`
and `access_config_reader=reader.access`; exactly seven other ports remain
unavailable. No placeholder defaults or injectable replacement source set on
`ProductionContainer.build`.

- [ ] First write source-bundle/read integration RED tests using real channel,
  native synthetic privacy authority, synthetic DB/passkey authority and existing
  UoW fixtures. Stage tests before production implementation. Initial cases:
  ```python
  result = await reader.reachy(context)
  assert result.state == "degraded"
  assert result.transport_ready is False
  assert result.privacy_closed is True
  assert result.observed_at == clock.now()
  ```
  Cover ready, absent transport/session/privacy, partial/wrong types, exact
  boundary, unknown source errors, channel replacement/drain, privacy reopen
  raw-word change, first retry recovery and repeated-change denial. No direct
  writes to channel internals as evidence of a real transition.
- [ ] RED command: `.venv/bin/pytest tests/unit/api/test_owner_reachy_access_sources.py tests/integration/storage/test_owner_reachy_access_views.py -q --tb=short`.
  A runtime interface-presence assertion can establish missing capability RED.
- [ ] Implement source bundle independently. Wait for Task 1 review before
  reader/production integration. Reuse the concrete provider-reader context,
  UTC/backwards-time and rollback/auth patterns without changing that reader.
  Sequence initial owner auth; source bracket plus snapshot; terminal owner
  auth/rollback; positive-token revalidate or resnapshot absence; final matching
  privacy/raw-word/supervisor bracket and clock/expiry checks. Retry whole source
  observation once on change. Generic read failures preserve route handling;
  cancellation is never swallowed and there are no worker tasks or I/O probes.
- [ ] Add auth-before-source spy tests and real SQL revoked/expired/wrong-household,
  expiry-during-rollback, non-UTC/backwards clock, cancellation, no-DML and no
  decrypt/identity-body cases. Keep source observation errors distinct from
  denied owner authority; no errors may return successful ready.
- [ ] Wire exact source references through container and required builder args.
  Migrate the named fixtures only. Add actual authenticated P256/WebAuthn/DPoP
  ASGI coverage, reusing existing provider HTTP/login helpers, showing degraded
  plus privacy-closed and actual loopback configuration; revoke then require401.
  Wrong app boundary must fail at construction, and sensitive owner routes
  remain unmounted on Edge/production listeners in this increment.
- [ ] GREEN: source/read/HTTP tests plus migrated composition/storage fixture
  suites and the existing synthetic installed Guest PTT regression. Run scoped
  Ruff/format/strict mypy and `git diff --check`. Freeze/report and request
  independent component review. Do not start any real services.

