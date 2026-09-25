# Owner identity reads Task 1 — opaque profile cursor report

Date: 2026-09-20  
Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`  
Unchanged HEAD: `f779ee813929fdcf142d4adc681d2704c83f3a09`

## Scope and result

Created only the assigned production source and focused unit test, plus this report:

- `apps/core/src/tuntun_core/adapters/sqlcipher/owner_profile_cursor.py`
- `tests/unit/api/test_owner_profile_cursor.py`
- `.superpowers/sdd/owner-reads-task-1-report.md`

The public implementation interfaces exactly match the task brief:

- frozen, slotted `ProfilePageBoundary(created_at: datetime, subject_id: UUID)`
- `ProfileCursorCipher(source_root, *, source_key_id, household_id)`
- `seal(context, filters, boundary) -> str`
- `open(context, filters, cursor) -> ProfilePageBoundary`

The codec uses AES-GCM with a random 12-byte nonce and a separately derived HKDF-SHA256 key. Its authenticated plaintext is the exact 44-byte version/time/UUID layout, and its external representation is a canonical unpadded 96-character base64url token over exactly 72 decoded bytes.

## TDD evidence

### RED

I wrote the complete real-AEAD test file before the production module. No cryptography was mocked.

An initial run was deliberately **not counted as RED** because a parameter expression called the missing module helper during collection. I changed that parameter to inert construction dictionaries, then reran:

```text
.venv/bin/python -m pytest -q tests/unit/api/test_owner_profile_cursor.py
```

Result: exit 1; 53 tests failed at runtime with the intended explicit missing-feature assertion:

```text
AssertionError: owner profile cursor implementation is required
assert None is not None
```

This was a behavioral missing-feature RED, not an unrelated import error or collection failure.

### GREEN

After adding the production module, the same focused command passed first as 53 tests. During self-review I split access-mode and LAN-origin-generation changes into independent cases and removed Pydantic serializer warnings from hostile `model_construct` validation paths. Fresh final focused result:

```text
.venv/bin/python -m pytest -q tests/unit/api/test_owner_profile_cursor.py
......................................................                   [100%]
54 passed, 1 warning in 1.53s
```

The sole warning is the inherited `LangChainPendingDeprecationWarning` from `.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py`; no warning was added or suppressed by this task.

## Requirement coverage and self-review

- Exact constructor validation: root is exact `bytes` length 32, key ID uses the same ASCII pattern as `PreparedMutationDisplayCipher`, and installed household is an exact `UUID`.
- Exact per-call validation: context and principal exact types, full strict `AdminSessionPrincipal.model_validate`, exact `ProfileFilter` type plus strict model validation, and exact/aware boundary datetime plus exact UUID. Hostile `model_construct` values cannot bypass validation.
- Payload/encoding: version byte 1, 27-byte `utc_storage` value, 16 UUID bytes, 12 random nonce, 16-byte GCM tag, canonical unpadded base64url, exact 96/72 character/byte bounds, and exact re-encoding.
- Purpose separation: the design's exact HKDF salt/info constants, plus authenticated purpose `owner.profile-list.cursor.v1`, order `created_at,id:asc:v1`, and source key identity.
- AAD scope: installed household, admin session, owner subject, owner/profile/session generations, access mode, authenticated time, absolute expiry, LAN origin generation, and exact class/active/limit. Mutable `idle_expires_at` and `filters.cursor` are intentionally excluded.
- Failure behavior: malformed, noncanonical, tampered, cross-key, cross-root, cross-household, cross-authority, and cross-filter opens collapse to exactly `PermissionError('owner_profile_cursor_invalid')` with no secret detail.
- Tests use an independent HKDF/AES-GCM implementation to authenticate deliberately malformed version, time, and payload lengths. They separately modify nonce, ciphertext, and tag, and exercise token alphabet, padding, size, and exact-string constraints.
- Any exact 16 bytes are a structurally valid Python UUID. The suite therefore preserves arbitrary exact UUID bytes and does not invent a nil/version restriction absent from the design.
- Cursor opening intentionally does not make wall-clock/session-currentness decisions; the authorized SQL reader retains that authority responsibility, as required by the design.
- No public DTO, route, auth, SQL, encryption-format, or unrelated file was modified. No install, network, real system, production data, staging, commit, reset, clean, push, or merge action occurred.

## Static and compile evidence

All commands used the existing `.venv`:

```text
.venv/bin/python -m ruff check apps/core/src/tuntun_core/adapters/sqlcipher/owner_profile_cursor.py tests/unit/api/test_owner_profile_cursor.py
All checks passed!

.venv/bin/python -m ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/owner_profile_cursor.py tests/unit/api/test_owner_profile_cursor.py
2 files already formatted

.venv/bin/python -m compileall -q apps/core/src/tuntun_core/adapters/sqlcipher/owner_profile_cursor.py tests/unit/api/test_owner_profile_cursor.py
exit 0

env MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/testing/src:packages/privacy_atomic/src .venv/bin/python -m mypy --strict --follow-imports=silent apps/core/src/tuntun_core/adapters/sqlcipher/owner_profile_cursor.py
Success: no issues found in 1 source file
```

Mypy also emitted the repository's existing configuration note that the `LocalAuthentication`, `Quartz`, and `Security` override section was unused.

## Frozen file hashes

Computed after final formatting and tests; source and test were frozen at these hashes:

```text
ab0aada3b6111005e610c5ceafd3dc7da4154083bde03579cc2186b6d46edffb  apps/core/src/tuntun_core/adapters/sqlcipher/owner_profile_cursor.py
bba9a3b247e777e6c4ded5fd7c4f4fb3eada5508de727d7812369b5e7a357c09  tests/unit/api/test_owner_profile_cursor.py
```

## Limitations / concerns

- This task is intentionally a pure cursor codec and unit-test slice. It does not provide SQL reading, live authority revalidation, inactive-profile policy, composition, or route coverage; those remain owned by the reader/composition tasks.
- Keyset cursors authenticate traversal position and scope but do not provide a cross-request database snapshot.
- The existing third-party LangGraph warning and mypy unused-override note remain disclosed and unsuppressed.
- No known Task 1 correctness concern remains after self-review and the focused verification gates.
