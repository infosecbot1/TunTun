## Task 3: Same-transaction real owner reader, route and runtime composition

**Files (root-owned initially):**
- Create `apps/core/src/tuntun_core/adapters/sqlcipher/owner_consent_views.py`.
- Modify `apps/core/src/tuntun_core/bootstrap/owner_read_views.py`, `apps/core/src/tuntun_core/bootstrap/owner_mutations.py`.
- Modify `apps/core/src/tuntun_core/api/owner_reads.py`, `apps/core/src/tuntun_core/api/routes/owner_reads.py`.
- Create `tests/integration/storage/test_owner_consent_views.py`.
- Modify `tests/unit/api/test_owner_read_composition.py`, `tests/integration/storage/test_owner_read_runtime.py`, `tests/integration/api/test_owner_app_composition.py`.

**Consumes:** Task1 exact assessment/purpose function and Task2 DTO. Existing
`action_memory.child_memory_consents` is the canonical ConsentService; pass the
same object, no new runtime. Use real signed receipt fixtures, not the historical
enrollment seed's synthetic invalid HMAC. The frontend task owns all App/i18n files.

**Produces:**
```python
class SqlOwnerConsentReader:
    def __init__(self, *, household_id: UUID, async_uow_factory: AsyncUnitOfWorkFactory,
                 clock: ClockPort, authority: OwnerMetadataAuthority,
                 consents: ConsentService) -> None: ...
    async def consents(self, context: OwnerRequestContext, profile_id: UUID) -> ConsentListView: ...
# build_owner_read_ports gains required consents: ConsentService
async def require_exact_owner_consent_read(request: Request, reader: ConsentListReader,
    context: OwnerRequestContext, profile_id: UUID) -> ConsentListView: ...
```

- [ ] Prepare genuine runtime RED for no-receipt adult/child: real P256 authenticated
  GET currently returns503, expected200 with exact7/8 missing rows and null times.
  Add actual SQL reader test fixture/signing helpers and route malformed-instance
  tests; run while Tasks1/2 execute, but no dependent production implementation
  before reviewed interfaces. Record any dependency-only setup failure separately.
- [ ] Implement reader from spec, canonical scoped profile lookup and assessment,
  exact context reconstruction/current owner in same transaction, fixed observed
  time/fresh terminal time, min next-change rejection and explicit rollback. Safe
  copy is static closed purpose/state mapping. No profile-label decryption or writes.
- [ ] Implement required dependency wiring and consent-specific guarded nested
  reconstruction. Bind same exact service; preserve all other unavailable routes,
  mutation capabilities and authority semantics. Update composition test fakes only
  where new dependency is genuinely required; no permissive fallback.
- [ ] Cover real signed grants/revokes/expired/future/guardian changes, all8child
  purposes/trial, old-grant nonresurrection, corrupted latest among valid others,
  cross-household/missing/inactive targets, changed/expired/revoked owner, backward
  time and exact boundary during read. Observe SQL to prove no mutations/body reads;
  no partial success on any error. Verify closed error shape and owner revalidation
  after await, including bypass-constructed DTO/equality-raising values.
- [ ] Run exact new reader, existing runtime/composition/API and child-trial/current
  assessment compatibility selections; Ruff/format/strict source typing. Freeze
  report with real-runtime positive/negative evidence and no source stub substitution.

