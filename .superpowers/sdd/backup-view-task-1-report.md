# Owner backup list Task 1 — purpose-separated token report

Date: 2026-09-20  
Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`  
Unchanged HEAD: `f779ee813929fdcf142d4adc681d2704c83f3a09`

## Scope and result

Created only the two assigned implementation/test files and this report:

- `apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_tokens.py`
- `tests/unit/api/test_owner_backup_tokens.py`
- `.superpowers/sdd/backup-view-task-1-report.md`

The public interfaces match the brief exactly:

- frozen, slotted `BackupPageBoundary(created_at: datetime, backup_id: UUID)`
- `BackupTokenCipher(source_root, *, source_key_id, household_id)`
- `seal_cursor` / `open_cursor`
- `seal_handle` / `open_handle`

The cursor and handle use independent HKDF-SHA256-derived AES-GCM keys, independent
authenticated purposes, and fresh 12-byte random nonces. The cursor plaintext is
the fixed 44-byte version/time/UUID payload and produces `curh_v1_` plus 116
canonical unpadded Base32 characters. The handle plaintext is the fixed 17-byte
version/UUID payload and produces `backh_v1_` plus 72 canonical unpadded Base32
characters.

## TDD evidence

### RED

I wrote the complete real-cryptography test file before creating the production
module. No cryptographic operation or implementation behavior was mocked.

```text
.venv/bin/pytest -q tests/unit/api/test_owner_backup_tokens.py
```

Result: exit 1; 58 tests failed at runtime for the intended missing behavior:

```text
AssertionError: owner backup token implementation is required
assert None is not None
58 failed, 1 warning in 1.06s
```

This was a missing-feature RED, not a collection, syntax, environment, or fixture
failure.

### GREEN

After adding only the production module, the same command passed:

```text
.venv/bin/pytest -q tests/unit/api/test_owner_backup_tokens.py
..........................................................               [100%]
58 passed, 1 warning in 0.34s
```

The sole warning is the inherited `LangChainPendingDeprecationWarning` from
`.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py`; this
task did not add or suppress it.

Final compatibility run after formatting:

```text
.venv/bin/pytest -q tests/unit/api/test_owner_backup_tokens.py tests/unit/api/test_owner_profile_cursor.py
........................................................................ [ 64%]
........................................                                 [100%]
112 passed, 1 warning in 0.69s
```

## Requirement coverage and self-review

- Constructor validation requires an exact `bytes` root of length 32, the existing
  profile-key ASCII key-ID grammar, and an exact installed-household `UUID`.
- Every seal/open revalidates exact `OwnerRequestContext` and
  `AdminSessionPrincipal` types and strictly reconstructs the principal, preventing
  hostile `model_construct` values from bypassing field validation.
- Cursor boundaries are exact, frozen, slotted dataclasses with exact aware
  `datetime` and exact `UUID` fields; sealing revalidates a boundary after creation.
- AAD binds the installed household, admin session, owner subject,
  owner/profile/session generations, access mode, authentication time, absolute
  expiry, LAN-origin generation, source-key identity, fixed limit 100, and exact
  descending `created_at,backup_id` order.
- Mutable `idle_expires_at` is deliberately excluded, so a legitimate idle-expiry
  refresh does not invalidate an otherwise stable token.
- Cursor and handle encryption keys differ, their AAD purposes differ, and each
  open requires its exact external prefix/size. Tests separately reject cross-key,
  cross-AAD-purpose, and cross-prefix tokens.
- Canonical uppercase RFC 4648 Base32 is checked by exact alphabet/length, strict
  decode, exact raw byte length, and re-encoding. The cursor test also proves that
  altered unused tail bits are rejected even when they decode to the same bytes.
- Tampered nonce, ciphertext, and tag positions are covered for both formats.
  Independently authenticated tests cover wrong versions, malformed canonical
  time, and short/long plaintext payloads.
- All open failures, including invalid exact types and changed authority context,
  collapse to the single non-secret `PermissionError('owner_backup_token_invalid')`.
- Tokens recover traversal/identifier data only. They do not check current database
  authority, expose a mutation method, or grant a restore/verification operation;
  current authorization remains the consuming reader/route's responsibility.
- No DTO, route, SQL reader, mutation, bootstrap, migration, UI, or unrelated file
  was modified. No install, network, live listener, subprocess application, real
  system, staging, commit, reset, clean, push, merge, or destructive action occurred.

## Formatting, lint, and type evidence

The first format check correctly reported one test file would be reformatted; the
existing Ruff formatter was then run only on the two owned files. Fresh checks:

```text
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_tokens.py tests/unit/api/test_owner_backup_tokens.py
2 files already formatted

.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_tokens.py tests/unit/api/test_owner_backup_tokens.py
All checks passed!

MYPYPATH=apps/core/src:packages/contracts/src:packages/testing/src .venv/bin/mypy --strict apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_tokens.py
Success: no issues found in 1 source file
```

Mypy also emitted the repository's existing note that the `LocalAuthentication`,
`Quartz`, and `Security` override section was unused.

`git diff --check` over the two owned source/test paths produced no output and
exited successfully.

## Frozen file hashes

Computed after formatting and the final focused verification:

```text
6a8634ef8ad63320f95a4dfd928703853c2785840827088f31cc1e39488ab76a  apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_tokens.py
4c9e0f55a5d08bc3f92eed8db3a24e450e5a05ef6654b7795cdc170cd9c82cb4  tests/unit/api/test_owner_backup_tokens.py
```

## Limitations / concerns

- This task is intentionally only the authenticated local-data token codec. It does
  not add current database authorization, SQL projection, route transport, or any
  mutation capability; those remain owned by later tasks.
- Keyset cursors authenticate a fixed traversal boundary and scope but do not claim
  a cross-request database snapshot.
- The inherited third-party LangGraph warning and mypy unused-override note remain
  disclosed and unsuppressed.
- No known Task 1 correctness concern remains after self-review and the focused
  verification gates. Parent independent review remains the completion gate.

## Focused review repair — missing exact-context slots

The independent review found that an exact `OwnerRequestContext` allocated with
`object.__new__` could omit either the `principal` or `lan_origin_generation` slot.
The exact-class guard still accepted that uninitialized object, after which direct
slot access leaked `AttributeError` from both open methods instead of the required
content-free `PermissionError`.

### Repair RED

I first added four real regression cases: missing `principal` and missing
`lan_origin_generation`, independently through `open_cursor` and `open_handle`.

```text
.venv/bin/pytest -q tests/unit/api/test_owner_backup_tokens.py -k missing_exact_context_slots
FFFF                                                                     [100%]
4 failed, 58 deselected, 1 warning in 0.37s
```

All four failures were the intended symptom at `_validated_scope`: either
`OwnerRequestContext` had no `principal`, or it had no `lan_origin_generation`,
and the escaped exception was `AttributeError`.

### Minimal repair and GREEN

The sole production change reads both required context slots inside a narrow
`try` boundary and converts an absent slot into the validator's existing
`TypeError` category. The open methods already collapse validation `TypeError`
to `PermissionError('owner_backup_token_invalid')`; seals retain explicit input
validation behavior. Token encoding, keys, AAD, payloads, and public interfaces
were unchanged.

Focused regression:

```text
.venv/bin/pytest -q tests/unit/api/test_owner_backup_tokens.py -k missing_exact_context_slots
....                                                                     [100%]
4 passed, 58 deselected, 1 warning in 0.22s
```

Full token and profile-cursor compatibility suite:

```text
.venv/bin/pytest -q tests/unit/api/test_owner_backup_tokens.py tests/unit/api/test_owner_profile_cursor.py
........................................................................ [ 62%]
............................................                             [100%]
116 passed, 1 warning in 0.62s
```

Owned-file static gates:

```text
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_tokens.py tests/unit/api/test_owner_backup_tokens.py
2 files already formatted

.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_tokens.py tests/unit/api/test_owner_backup_tokens.py
All checks passed!

MYPYPATH=apps/core/src:packages/contracts/src:packages/testing/src .venv/bin/mypy --strict apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_tokens.py
Success: no issues found in 1 source file
```

The inherited LangGraph warning and mypy unused-override note remain unchanged and
unsuppressed. `git diff --check` across the two owned files and this report exited
successfully with no output.

Post-repair hashes (supersede the pre-review hashes above):

```text
ba7d24595230525351feb3d65aca45e5f4a46385fd6296c118d3849e22ed3d69  apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_tokens.py
6ff9876b66ba226f7691fd42116048e67ea3cc758a5f5f9f7a1b27ab2811b2d7  tests/unit/api/test_owner_backup_tokens.py
```

No known focused-repair concern remains. Parent independent re-review remains the
completion gate.
