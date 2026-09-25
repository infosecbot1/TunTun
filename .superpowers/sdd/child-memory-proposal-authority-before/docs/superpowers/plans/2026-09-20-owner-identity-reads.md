# Concrete owner identity reads implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Steps use checkbox syntax for tracking.

**Goal:** Connect concrete owner profile/list/enrollment/passkey metadata readers to the existing authenticated owner runtime, preserving remaining delivery scope.
**Architecture:** Separate cursor codec, scoped SQL reader, bootstrap composition. Same exact owner auth; no new listener.
**Tech Stack:** Existing Python3.12 .venv, pytest, SQLCipher, cryptography, FastAPI/httpx in-process.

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

### Task 1: Opaque profile keyset cursor
**Files:** create apps/core/src/tuntun_core/adapters/sqlcipher/owner_profile_cursor.py; tests/unit/api/test_owner_profile_cursor.py.
**Interfaces:**
```python
@dataclass(frozen=True, slots=True)
class ProfilePageBoundary:
    created_at: datetime
    subject_id: UUID

class ProfileCursorCipher:
    def __init__(self, source_root: bytes, *, source_key_id: str, household_id: UUID) -> None: ...
    def seal(self, context: OwnerRequestContext, filters: ProfileFilter, boundary: ProfilePageBoundary) -> str: ...
    def open(self, context: OwnerRequestContext, filters: ProfileFilter, cursor: str) -> ProfilePageBoundary: ...
```
- [x] Write real roundtrip tests first (no crypto mocks); capture expected missing-feature assertion via importlib/find_spec or getattr instead of claiming an unrelated import error as behavioral RED.
```python
assert module_spec is not None, "owner profile cursor implementation is required"
assert codec.open(context, filters, codec.seal(context, filters, boundary)) == boundary
```
- [x] Implement fixed44-byte payload, random12-byte nonce, AESGCM, separate HKDF constants from design, canonical unpadded base64url. Use existing utc_storage/parse_utc_storage. Validate source root exact bytes32, key ID same supported ASCII pattern as PreparedMutationDisplayCipher, exact household UUID. Validate context, principal via model validation, filters via exact type/model validation and boundary exact fields on every call. No model_construct bypass.
```python
plaintext = b"\x01" + utc_storage(boundary.created_at).encode("ascii") + boundary.subject_id.bytes
token = base64.urlsafe_b64encode(nonce + aead.encrypt(nonce, plaintext, aad)).rstrip(b"=").decode("ascii")
```
- [x] AAD is canonical_mapping_bytes of stable context fields named in design plus source key ID, purpose='owner.profile-list.cursor.v1', order='created_at,id:asc:v1', profile_class/active/limit. Never include filters.cursor or mutable idle_expires_at. Validate installed household equality. Open requires exact96-character canonical alphabet/token length, decoded72 bytes and exact re-encoding, then authenticated44-byte payload and version1; malformed opens raise PermissionError('owner_profile_cursor_invalid') without secret detail. Do not silently coerce booleans/strings/UUIDs/times.
- [x] Test nonce variation; exact Unicode-independent metadata confidentiality; reconstruction with same key accepts; modified nonce/tag/ciphertext, malformed size/padding/alphabet/noncanonical form, wrong version/time/payload length through controlled test encryption, changed household/session/subject/owner/profile/session epochs/access/authenticated-at/absolute-expiry/keyidentity/root/filterclass/active/limit reject. Any16-byte UUID is structurally valid: roundtrip exact UUID bytes without inventing version/non-nil restrictions. Changing only a valid idle expiry does not change cursor binding; authority still belongs to reader. Seal invalid inputs reject.
- [x] Run .venv/bin/python -m pytest -q tests/unit/api/test_owner_profile_cursor.py; Ruff check/format/compile and strict mypy new source with configured MYPYPATH. Write .superpowers/sdd/owner-reads-task-1-report.md with RED/GREEN, exact commands, hashes and limitations. Freeze files; no commit.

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
- [x] Create new real-SQLCipher tests before source. Existing migrated_database and task1 keys; reuse production passkey test seed helpers for real admin_session and WebAuthn session authority, real production auth service and factory. Replace dummy seeded owner label with real ProfileCrypto envelope. State honestly that synthetic persisted authority seeds are not real user passkey ceremonies.
- [x] Capture missing feature RED using explicit assertion, then implement metadata UoW ordering:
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
- [x] Implement private immutable minimal profile snapshots with only id,household,class,active,version,encrypted_display_label,created_at,updated_at,revoked_at. Do not SELECT persona/consent bodies. Validate canonical UUID text, UTC timestamps, exact integer flags/version, supported stored class (no stored Guest), bounded label bytes. Detail SQL WHERE household_id=? AND id=?. Missing/unreadable/corrupt state raises PermissionError('owner_metadata_unavailable'); inactive/revoked rows raise PermissionError('owner_metadata_policy_unavailable') before label decryption, without hiding them in SQL. ProfileCrypto opens only current exact version; DTO validates exact Unicode label. consent_health='unavailable'.
- [x] Implement profile list:
```sql
SELECT <minimal profile columns> FROM subjects
WHERE household_id=? <supplied class/active predicates>
  <AND (created_at>? OR (created_at=? AND id>?)) when boundary exists>
ORDER BY created_at ASC,id ASC LIMIT ?
```
Validate/open cursor after current-owner authority and before profile SQL. Bind query limit filters.limit+1. Validate every selected row's scope/shape/order/filter match, including lookahead; inactive/revoked selected or lookahead raises policy unavailable before any label decode. active=False request raises policy unavailable (never successful empty). active=None is not rewritten; return genuinely empty query results only. Decrypt first limit only. Next cursor from last returned row iff extra row exists. Return exact tuple summaries/DTO; no snapshot claim.
- [x] Enrollment implementation uses exact query and mapping in .superpowers/sdd/owner-enrollment-read-design-input.md (read fully). SELECT only specified metadata, validate detached snapshot inside run_sync, preserve binding-integrity flags, exact subject household/status, known enums/canonical times. Approved missing/mismatched template rejects; no MIN aggregate or payload decode. Paired schedules per design; days365 invalid edge stays explicit unavailable without clamping or synthetic null pair. Do not expire/mutate records during read.
- [x] Real SQL tests: current active detail at version1 and after genuine persona replace/clear; every stored class; exact Unicode/timestamps; missing/crosshousehold/corrupt labels and state; inactive/revoked unavailable before decryption. Equal-time keyset traversal with limit1/100, class and active=None/True, changed updated_at/labels no reorder, guest empty, no lookahead decrypt, malformed/tampered/filter/session/key-mismatched cursor before profile queries. Wrong/stale/revoked/expired principal and credential-binding drift rejected before metadata query/crypto, exact current context required. Observe zero writes/audit changes. Fully exercise all6 enrollment states, adult/child, both modalities, later child approval changing current subject reminder without changing earlier schedule, revoked/expired templates, missing/mismatched linkage, invalidtimes/day365 and inactive subjects. Use synthetic test-only spies to assert ordering without mocking method-under-test or crypto behavior for positive proofs.
- [x] Run new module plus tests/integration/storage/test_profile_persona_version_coherence.py tests/integration/storage/test_production_owner_passkeys.py and Task1 cursor tests once available. Ruff/format/compile owned files, strict mypy owned production source. Report exact RED/GREEN/hashes/limitations to .superpowers/sdd/owner-reads-task-2-report.md and freeze. No commit.

### Task 3: Connect real read ports to existing owner runtime
**Files:** create apps/core/src/tuntun_core/bootstrap/owner_read_views.py; modify apps/core/src/tuntun_core/bootstrap/owner_mutations.py and apps/core/src/tuntun_core/services/auth/owner_passkeys.py only at passkeys guard; create tests/unit/api/test_owner_read_composition.py and tests/integration/storage/test_owner_read_runtime.py. No existing test or API DTO/route changes.
**Interface:**
```python
def build_owner_read_ports(
    *, household_id: UUID, async_uow_factory: AsyncUnitOfWorkFactory,
    clock: ClockPort, keys: Task1IdentityKeyBundle, auth: OwnerAuthPorts,
) -> OwnerReadPorts: ...
```
- [x] Write failing composition/read tests first. Existing runtime must gain reads:OwnerReadPorts required dataclass field; builder calls build_owner_read_ports once with its existing ports/factory/clock/keys/household and returns that exact read bundle. No second auth builder. Tests can observe constructor identity but final integration must use real metadata sources.
- [x] Validate exact installed household/factory/keys/auth/service and identity equality across all5 auth slots (login,loopback_proofs,sessions,step_up,credentials). Reject split/incomplete services before any read. Instantiate Task2 SqlOwnerMetadataReader with exact sources and service.
```python
service = auth.sessions
if type(service) is not ProductionOwnerPasskeyAuthService or any(
    slot is not service for slot in (auth.login, auth.loopback_proofs, auth.step_up, auth.credentials)
):
    raise TypeError("owner read composition authority is incomplete")
```
- [x] Passkey wrapper rejects exact-context/installed-household mismatch before delegation to service.passkeys. Change only the latter's existing guard in its own UoW from admin_sessions.require_principal_in_uow to self.require_current_in_uow(uow,context,now), retaining current projection/transaction semantics. RED regression must first show stale WebAuthn credential binding can currently pass this direct reader; after fix require rejection before list_active_for_subject_in_uow. Test healthy credential listing and changed/revoked/expired authority. Do not modify other auth policies/methods.
- [x] Construct all19 exact OwnerReadPorts slots explicitly: passkey wrapper and metadata profile/list/enrollment; other15 use bounded async unavailable callables, e.g. async def _unavailable(*args:object)->Never: raise PermissionError('owner_read_source_unavailable'). No successful empty placeholders or new API fields. Call same builder in existing owner mutation runtime and add reads field; installed ProductionContainer/listener unchanged.
- [x] New real runtime integration test uses migrated SQLCipher and existing synthetic production passkey/identity/action/lifecycle fixture construction from test_owner_profile_mutations.py, then obtains reads only from returned runtime.reads. Verify all4 supported sources, all15 unsupported operations raise, same source identities/auth instance, exact returned types. Build existing owner app in-process with reads=runtime.reads and prove authenticated profile/passkey/enrollment/list success through accepted route contracts and unsupported overview sanitized503/no-store/rotated nonce. Verify stale authority before source and authority change before route publication rejects. No fake authoritative read DTO in this integration proof.
- [x] Run new unit/integration modules plus tests/unit/api/test_owner_profile_composition.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_production_owner_passkeys.py tests/integration/api/test_owner_app_composition.py. Ruff/format/compile owned files, strict mypy production modules; compare existing baseline errors without suppression. Report exact RED/GREEN/hashes/limitations to .superpowers/sdd/owner-reads-task-3-report.md; freeze, no commit.

### Task 4: Preserve exact Unicode profile-read labels
**Files:** modify apps/core/src/tuntun_core/api/profile_consent_dtos.py only; create tests/contract/test_owner_profile_read_label_fidelity.py.
**Reason:** Real-reader testing and root reproduction showed ProfileSummaryView normalizes a valid decomposed stored label before publication, breaking exact-label mutation confirmation. Narrow small correction authorized by the user; no field/schema change.
- [x] Capture positive exact-label RED for Summary/View/List constructors, Python mapping validation, JSON validation and roundtrips; include raw nested mappings and model instances. Preserve other strict validation and normalization.
- [x] Apply existing ExactLabelMutationRequest's narrowly scoped strip/normalize/restore approach to summary labels, inherited by detail. Prevent parent list normalization from pre-normalizing nested labels; validate restored JSON data using the existing field annotation/TypeAdapter, not unchecked construction. Enforce existing bounds/control/type rules and valid UTF-8. No global ContractModel change or other DTO refactor.
- [x] Add negative tests (invalid type, controls, empty/overlong labels, invalid UTF-8, extra fields, malformed nested items), schema invariance against exact pre-task backup, and reuse exact returned labels in export/delete requests.
- [x] Run focused contract tests plus existing profile consent DTO tests; Ruff/format/compile and strict mypy for owned production file. Write .superpowers/sdd/owner-reads-task-4-report.md with meaningful RED/GREEN, hashes and limitations; freeze, no commit.

## Final integration
- [x] Independent task spec/quality review for each exact pre-task diff; fix Important/Critical findings and re-review.
- [x] Root frozen-source test matrix across new reads and existing authority/profile/route contracts; static checks and full127-path dirty preservation audit.
- [x] Independent final cumulative integration review, close findings.
- [x] Update handoff/ledger: connected internal reads are progress, not installed console/Group1 policy/full project completion; keep inactive policy/day365 contract gap and15 unsupported readers explicit.
