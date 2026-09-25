## Task 1: Purpose-separated backup tokens

**Files:** create apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_tokens.py and tests/unit/api/test_owner_backup_tokens.py.
**Read:** existing owner_profile_cursor.py, OwnerRequestContext/AdminSessionPrincipal definitions and unit profile cursor fixtures.
**Interfaces:**
```python
@dataclass(frozen=True, slots=True)
class BackupPageBoundary:
    created_at: datetime
    backup_id: UUID

class BackupTokenCipher:
    def __init__(self, source_root: bytes, *, source_key_id: str, household_id: UUID) -> None: ...
    def seal_cursor(self, context: OwnerRequestContext, boundary: BackupPageBoundary) -> str: ...
    def open_cursor(self, context: OwnerRequestContext, cursor: str) -> BackupPageBoundary: ...
    def seal_handle(self, context: OwnerRequestContext, backup_id: UUID) -> str: ...
    def open_handle(self, context: OwnerRequestContext, handle: str) -> UUID: ...
```

- [ ] Write tests first for roundtrip, random nonces, exact prefix/length/alphabet and no plaintext UUID; constructor exact types/root32bytes/keyid grammar; boundary canonical time/UUID; malformed/noncanonical/changed/cross-purpose/session/household/key/generation rejection and idle-expiry refresh stability.
```python
assert cipher.open_cursor(context, cipher.seal_cursor(context, boundary)) == boundary
handle = cipher.seal_handle(context, boundary.backup_id)
assert re.fullmatch(r"backh_v1_[A-Z2-7]{72}", handle)
assert cipher.open_handle(context, handle) == boundary.backup_id
with pytest.raises(PermissionError):
    cipher.open_cursor(context, handle)
```
- [ ] Run .venv/bin/pytest -q tests/unit/api/test_owner_backup_tokens.py; record RED missing behavior.
- [ ] Implement exact-type revalidation, canonical base32 and fixed payloads from spec. Use independent HKDF/AESGCM keys/purposes with current profile key authority; AAD matches profile cursor stable context fields plus purpose/order/fixed100, no mutable idle expiry. Content-free PermissionError on opens; handle/cursor never authorize a mutation.
```python
plaintext = b"\x01" + utc_storage(boundary.created_at).encode("ascii") + boundary.backup_id.bytes
token = "curh_v1_" + base64.b32encode(nonce + ciphertext).rstrip(b"=").decode("ascii")
```
- [ ] Run token and existing profile cursor tests, Ruff/format and strict mypy for module; self-review and write .superpowers/sdd/backup-view-task-1-report.md with RED/GREEN commands/output. No commit. Parent independent review gates completion.

