## Global Constraints

- Existing .venv only; no installs/network/new venv.
- No production data/secrets/Keychain/providers/hardware/listener/activation/release.
- No staging/commits/reset/clean/reclone/push/merge. Preserve all prior dirty work.
- Keep existing public OwnerReadPorts, DTO field schemas, routes, nonce/no-store behavior and post-await authority revalidation unchanged. Task4 narrowly preserves exact stored display-label Unicode through profile read DTO validation, matching existing exact-label mutation semantics; do not disable normalization globally.
- Use one exact existing ProductionOwnerPasskeyAuthService across owner auth, mutation and read composition. Never accept synthetic AuthContext as owner-read authority.
- Require current owner/session/credential authority before scoped metadata SQL or label decryption in the same UoW; roll back metadata-only reads.
- No persona, memory, consent-body or biometric payload decoding. Never try historical ciphertext versions or alter encryption formats.
- Inactive/revoked profile metadata policy is unanswered. Those encountered records remain explicitly unavailable, not silently omitted or reported as a successful empty result. This is temporary incompleteness, not the final visibility policy.
- Preserve all unfinished Phase1 scope. This slice does not complete Group1 policy coverage, installed owner transport, all19 sources, or project delivery.
- Work only in the existing linked worktree at unchanged HEAD f779ee813929fdcf142d4adc681d2704c83f3a09.
### Task 2: Authorized SQL metadata reader
**Files:** create apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_views.py; optional focused private query sibling owner_metadata_snapshots.py if needed to keep responsibilities bounded (declare it in report); tests/integration/storage/test_owner_metadata_views.py. Do not edit shared test helpers or existing repositories.
**Interfaces consumed:** Task1 ProfileCursorCipher/ProfilePageBoundary exact interfaces. Existing AsyncUnitOfWorkFactory, ClockPort, Task1IdentityKeyBundle, ProfileCrypto, OwnerRequestContext, DTOs, production authority.
**Interface produced:**
```python
class OwnerMetadataAuthority(Protocol):
    async def require_current_in_uow(self, uow: object, context: OwnerRequestContext, now: datetime) -> OwnerRequestContext: ...
class SqlOwnerMetadataReader:
    def __init__(self, *, household_id: UUID, async_uow_factory: AsyncUnitOfWorkFactory, clock: ClockPort, keys: Task1IdentityKeyBundle, authority: OwnerMetadataAuthority) -> None: ...
    async def profile(self, context: OwnerRequestContext, profile_id: UUID) -> ProfileView: ...
    async def profiles(self, context: OwnerRequestContext, filters: ProfileFilter) -> ProfileListView: ...
    async def enrollment(self, context: OwnerRequestContext, enrollment_id: UUID) -> EnrollmentView: ...
```
- [ ] Create new real-SQLCipher tests before source. Existing migrated_database and task1 keys; reuse production passkey test seed helpers for real admin_session and WebAuthn session authority, real production auth service and factory. Replace dummy seeded owner label with real ProfileCrypto envelope. State honestly that synthetic persisted authority seeds are not real user passkey ceremonies.
- [ ] Capture missing feature RED using explicit assertion, then implement metadata UoW ordering:
```python
async with self._factory() as uow:
    now = require_aware_utc(self._clock.now())
    current = await self._authority.require_current_in_uow(uow, context, now)
    if type(current) is not OwnerRequestContext or current != context:
        raise PermissionError("owner_read_authority_mismatch")
    # Exact current principal time/scope, then scoped SQL and projection.
    await uow.rollback()
    return result
```
Validate input exact types, context/principal/filter model values and installed household before source access; sample time only after UoW entry. Retain supplied factory/clock/keys/authority references, derive crypto/cursor from supplied keys, no private attribute mining. Wrong installed household rejects before source operation. Metadata reads do not commit/touch authority/audit state.
- [ ] Implement private immutable minimal profile snapshots with only id,household,class,active,version,encrypted_display_label,created_at,updated_at,revoked_at. Do not SELECT persona/consent bodies. Validate canonical UUID text, UTC timestamps, exact integer flags/version, supported stored class (no stored Guest), bounded label bytes. Detail SQL WHERE household_id=? AND id=?. Missing/unreadable/corrupt state raises PermissionError('owner_metadata_unavailable'); inactive/revoked rows raise PermissionError('owner_metadata_policy_unavailable') before label decryption, without hiding them in SQL. ProfileCrypto opens only current exact version; DTO validates exact Unicode label. consent_health='unavailable'.
- [ ] Implement profile list:
```sql
SELECT <minimal profile columns> FROM subjects
WHERE household_id=? <supplied class/active predicates>
  <AND (created_at>? OR (created_at=? AND id>?)) when boundary exists>
ORDER BY created_at ASC,id ASC LIMIT ?
```
Validate/open cursor after current-owner authority and before profile SQL. Bind query limit filters.limit+1. Validate every selected row's scope/shape/order/filter match, including lookahead; inactive/revoked selected or lookahead raises policy unavailable before any label decode. active=False request raises policy unavailable (never successful empty). active=None is not rewritten; return genuinely empty query results only. Decrypt first limit only. Next cursor from last returned row iff extra row exists. Return exact tuple summaries/DTO; no snapshot claim.
- [ ] Enrollment implementation uses exact query and mapping in .superpowers/sdd/owner-enrollment-read-design-input.md (read fully). SELECT only specified metadata, validate detached snapshot inside run_sync, preserve binding-integrity flags, exact subject household/status, known enums/canonical times. Approved missing/mismatched template rejects; no MIN aggregate or payload decode. Paired schedules per design; days365 invalid edge stays explicit unavailable without clamping or synthetic null pair. Do not expire/mutate records during read.
- [ ] Real SQL tests: current active detail at version1 and after genuine persona replace/clear; every stored class; exact Unicode/timestamps; missing/crosshousehold/corrupt labels and state; inactive/revoked unavailable before decryption. Equal-time keyset traversal with limit1/100, class and active=None/True, changed updated_at/labels no reorder, guest empty, no lookahead decrypt, malformed/tampered/filter/session/key-mismatched cursor before profile queries. Wrong/stale/revoked/expired principal and credential-binding drift rejected before metadata query/crypto, exact current context required. Observe zero writes/audit changes. Fully exercise all6 enrollment states, adult/child, both modalities, later child approval changing current subject reminder without changing earlier schedule, revoked/expired templates, missing/mismatched linkage, invalidtimes/day365 and inactive subjects. Use synthetic test-only spies to assert ordering without mocking method-under-test or crypto behavior for positive proofs.
- [ ] Run new module plus tests/integration/storage/test_profile_persona_version_coherence.py tests/integration/storage/test_production_owner_passkeys.py and Task1 cursor tests once available. Ruff/format/compile owned files, strict mypy owned production source. Report exact RED/GREEN/hashes/limitations to .superpowers/sdd/owner-reads-task-2-report.md and freeze. No commit.
