# Owner memory readers Task 2 brief

Read the full docs/superpowers/specs/2026-09-20-owner-memory-readers-design.md and
Global Constraints in its companion plan (first50 lines), not unrelated tasks.
Prerequisite: root accepts child-writer gate and captures fresh owner-reader
baseline. Own only new apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_tokens.py
and new tests/unit/api/test_owner_memory_tokens.py. Other task files are read-only.
Write report to .superpowers/sdd/owner-memory-readers-task-2-report.md.

## Task 2: Authenticated memory tokens and references

**Read:** `owner_profile_cursor.py`, `tests/unit/api/test_owner_profile_cursor.py`, `identity_memory_dtos.py`, `storage_time.py`. **Consumes:** existing exact `OwnerRequestContext`, `AdminSessionPrincipal`, `MemoryFilter`; no Task 1 dependency.

**Produces:** `owner_memory_tokens.py` exports `MemoryHandleTarget(memory_id: UUID, subject_id: UUID, version: int)` and `MemoryPageBoundary(created_at: datetime, memory_id: UUID)` as strict frozen/slotted dataclasses, plus:

```python
class OwnerMemoryTokenCipher:
    def __init__(self, source_root: bytes, *, source_key_id: str,
                 household_id: UUID) -> None: ...
    def seal_memory(self, context: OwnerRequestContext,
                    target: MemoryHandleTarget) -> str: ...
    def open_memory(self, context: OwnerRequestContext,
                    handle: str) -> MemoryHandleTarget: ...
    def seal_cursor(self, context: OwnerRequestContext, filters: MemoryFilter,
                    boundary: MemoryPageBoundary) -> str: ...
    def open_cursor(self, context: OwnerRequestContext, filters: MemoryFilter,
                    cursor: str) -> MemoryPageBoundary: ...
    def profile_ref(self, context: OwnerRequestContext, parent: MemoryHandleTarget,
                    profile_id: UUID) -> str: ...
    def participant_ref(self, context: OwnerRequestContext, parent: MemoryHandleTarget,
                        participant_id: UUID) -> str: ...
```

- [ ] Add token tests for round-trip/exact lengths/alphabet/canonical bytes; tampering, truncation, padding, wrong version, noncanonical Base32 tail bits, wrong root/key ID/purpose/household/session/owner/profile version/session version, invalid constructed context/filter/target, bool/overflow version, LAN, and naive dates. Cursor tests change each actual filter field independently and accept reordered set-like tuples/equivalent aware timezone representations.

  Core assertions using test-local `context`, `cipher`, `target`, `filters`, and `boundary` fixtures:

  ```python
  handle = cipher.seal_memory(context, target)
  assert len(handle) == 119
  assert re.fullmatch(r"memh_v1_[A-Z2-7]{111}", handle)
  assert cipher.open_memory(context, handle) == target
  assert cipher.seal_memory(context, target) != handle
  cursor = cipher.seal_cursor(context, filters, boundary)
  assert len(cursor) == 96
  assert cipher.open_cursor(context, filters, cursor) == boundary
  assert len(cipher.profile_ref(context, target, target.subject_id)) == 73
  assert cipher.profile_ref(context, target, target.subject_id) != (
      cipher.participant_ref(context, target, target.subject_id)
  )
  ```

- [ ] Run `.venv/bin/pytest tests/unit/api/test_owner_memory_tokens.py -q`; expect missing token module/API.

- [ ] Implement exact 32-byte root/source-key-ID validation (`^[A-Za-z0-9][A-Za-z0-9_.:-]{7,127}$`). HKDF-SHA256 salt is `b"TunTun/owner-memory/key-split/v1"`; use four separate info values and purposes:

  | Function | Info | Purpose |
  |---|---|---|
  | Handle | `b"TunTun/owner-memory-handle-aead"` | `owner.memory.detail.handle.v1` |
  | Cursor | `b"TunTun/owner-memory-cursor-aead"` | `owner.memory-list.cursor.v1` |
  | Profile ref | `b"TunTun/owner-memory-profile-ref-hmac"` | `owner.memory.content.profile-ref.v1` |
  | Participant ref | `b"TunTun/owner-memory-participant-ref-hmac"` | `owner.memory.content.participant-ref.v1` |

  Handle plaintext is `b"\x01" + target.memory_id.bytes + target.subject_id.bytes + target.version.to_bytes(8, "big")`; version is an exact integer in `1..2**53-1`. AES-256-GCM uses a fresh 12-byte nonce, 16-byte tag, 69-byte raw envelope and canonical unpadded uppercase Base32 with `memh_v1_`. Cursor plaintext is `b"\x01" + utc_storage(boundary.created_at).encode("ascii") + boundary.memory_id.bytes`, exactly 44 bytes; its 72-byte envelope is canonical unpadded 96-character Base64URL. Reject malformed decoded lengths/version and any re-encoding difference.

- [ ] Use canonical AAD with purpose/source key ID/household/actual owner subject/admin session/owner generation/profile version/session version/UTC authenticated and absolute-expiry times/access mode/LAN generation. Do not bind moving idle expiry; the reader validates its fresh session window. Cursor AAD also binds `profile_id`, sorted `kinds`, `states`, `sensitivity_bands`, `consent_health`, normalized/null `created_after`, `created_before`, `review_before`, `expires_before`, and `limit`, plus fixed `order="created_at,memory_id:asc:v1"`. There is no request sort field. Exclude only cursor. Use exact 27-byte canonical UTC round-tripping.

- [ ] Implement non-resolving full HMAC-SHA256 hex profile/participant refs over common scope plus parent memory ID/subject/version and referenced ID. Prefixes `profh_v1_`/`parth_v1_`; deterministic in the same parent/session, different across parent/session/purpose. No labels, raw IDs, route resolver, token table, mutation grant, or approval-locator reuse.

- [ ] Run `.venv/bin/pytest tests/unit/api/test_owner_memory_tokens.py tests/unit/api/test_owner_profile_cursor.py -q`; expect pass. Validate token strings through existing DTOs as well as regex assertions. Review the two exported boundary types before Task 3 starts.
