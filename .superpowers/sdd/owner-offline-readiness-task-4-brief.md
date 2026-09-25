### Task 4: Container/source ownership, authenticated reader and HTTP integration

**Files:** create `apps/core/src/tuntun_core/bootstrap/owner_offline_sources.py`,
`apps/core/src/tuntun_core/adapters/sqlcipher/owner_offline_views.py`; modify
`bootstrap/container.py`, `bootstrap/owner_read_views.py`, `bootstrap/owner_mutations.py`
under that same package. Create `tests/unit/api/test_owner_offline_sources.py`,
`tests/integration/storage/test_owner_offline_views.py`, `tests/integration/test_owner_offline_http.py`.
Update concrete builder fixtures found with `rg -l 'build_owner_read_ports|build_owner_profile_mutation_runtime' tests`, only required source arguments/unavailable count.
Extend `tests/integration/identity/test_production_container_wiring.py` and existing
container lifecycle order tests. One assigned worker owns all container edits.

**Consumes:** accepted Tasks 1–3. **Produces:**
```python
@dataclass(frozen=True, slots=True, repr=False)
class OwnerOfflineReadSources:
    boundary: OwnerApiBoundaryConfig
    lifecycle: OfflineAsrStatusLifecycle
    privacy_authority: PrivacyAuthorityStore | None
class OwnerOfflineReader:
    def __init__(self, *, household_id: UUID,
                 async_uow_factory: AsyncUnitOfWorkFactory, clock: ClockPort,
                 authority: OwnerMetadataAuthority, sources: OwnerOfflineReadSources): ...
    async def offline(self, context: OwnerRequestContext) -> OwnerOfflineReadResult: ...
```

- [ ] RED: exact/no-I/O source tests; same recognizer in linear/LangGraph/workflow binds only after successful install; pre-start/late install/stopped binding; stop drains before lower resources. Real synthetic SQLCipher/passkey authority and private native privacy tests cover invalid/revoked/wrong household context, rollback-only/no-DML, every projection row, stable ASR time, finalizer single use, source rebind/refresh/expiry/stop and privacy raw-word/epoch changes during final auth await, backward/session-expiry time. GET tripwires reject activation/import/extract/worker/recognize/playback/download/listener.
- [ ] Add container-owned lifecycle slot/constructor/start/failure cleanup/stop. Bind immediately before installed-app assignment with no await; validate stopped/loop state before publication. Start last/stop first, no mandatory readiness dependency. `owner_offline_read_sources(boundary)` only assembles exact owned references. Both builders require source bundle and same boundary/privacy identity as Reachy/access before composition.
- [ ] Reader follows existing exact-context/UTC/session/shared-passkey and rollback-only UoW pattern. Observe source/privacy after initial auth, authorize again, validate tokens, return single-use synchronous closure. Finalizer validates exact source token/current privacy epoch/raw word, checks current time/session, and constructs DTO. Unknown privacy stays null only when both observations unknown; malformed values deny. No per-request model work or retained token map.
- [ ] Run focused source/reader/HTTP/container tests and every changed builder suite; report RED/GREEN, warnings, cancellation behavior and statics. Freeze independent review. Source count becomes 13/19 only after whole-increment acceptance; six unrelated ports stay unavailable.

