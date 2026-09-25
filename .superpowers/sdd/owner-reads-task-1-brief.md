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
- [ ] Write real roundtrip tests first (no crypto mocks); capture expected missing-feature assertion via importlib/find_spec or getattr instead of claiming an unrelated import error as behavioral RED.
```python
assert module_spec is not None, "owner profile cursor implementation is required"
assert codec.open(context, filters, codec.seal(context, filters, boundary)) == boundary
```
- [ ] Implement fixed44-byte payload, random12-byte nonce, AESGCM, separate HKDF constants from design, canonical unpadded base64url. Use existing utc_storage/parse_utc_storage. Validate source root exact bytes32, key ID same supported ASCII pattern as PreparedMutationDisplayCipher, exact household UUID. Validate context, principal via model validation, filters via exact type/model validation and boundary exact fields on every call. No model_construct bypass.
```python
plaintext = b"\x01" + utc_storage(boundary.created_at).encode("ascii") + boundary.subject_id.bytes
token = base64.urlsafe_b64encode(nonce + aead.encrypt(nonce, plaintext, aad)).rstrip(b"=").decode("ascii")
```
- [ ] AAD is canonical_mapping_bytes of stable context fields named in design plus source key ID, purpose='owner.profile-list.cursor.v1', order='created_at,id:asc:v1', profile_class/active/limit. Never include filters.cursor or mutable idle_expires_at. Validate installed household equality. Open requires exact96-character canonical alphabet/token length, decoded72 bytes and exact re-encoding, then authenticated44-byte payload and version1; malformed opens raise PermissionError('owner_profile_cursor_invalid') without secret detail. Do not silently coerce booleans/strings/UUIDs/times.
- [ ] Test nonce variation; exact Unicode-independent metadata confidentiality; reconstruction with same key accepts; modified nonce/tag/ciphertext, malformed size/padding/alphabet/noncanonical form, wrong version/time/payload length through controlled test encryption, changed household/session/subject/owner/profile/session epochs/access/authenticated-at/absolute-expiry/keyidentity/root/filterclass/active/limit reject. Any16-byte UUID is structurally valid: roundtrip exact UUID bytes without inventing version/non-nil restrictions. Changing only a valid idle expiry does not change cursor binding; authority still belongs to reader. Seal invalid inputs reject.
- [ ] Run .venv/bin/python -m pytest -q tests/unit/api/test_owner_profile_cursor.py; Ruff check/format/compile and strict mypy new source with configured MYPYPATH. Write .superpowers/sdd/owner-reads-task-1-report.md with RED/GREEN, exact commands, hashes and limitations. Freeze files; no commit.
