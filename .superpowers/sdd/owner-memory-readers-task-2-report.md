# Owner memory readers Task 2 report

## Result

Implemented the bounded Task 2 token/reference adapter and its focused unit tests.
Only the two assigned implementation/test files were changed, plus this report.
No Git writes, installs, downloads, network calls, live systems, schema changes, or
request/wire-field changes were performed.

The downstream boundary is frozen as:

- `MemoryHandleTarget(memory_id: UUID, subject_id: UUID, version: int)`
- `MemoryPageBoundary(created_at: datetime, memory_id: UUID)`

Both are exact-field-validated, frozen, slotted dataclasses. Root was notified of
the boundary freeze before final verification.

## Implemented contract

- Exact 32-byte source root, source-key-ID grammar, and exact configured UUID validation.
- Four HKDF-SHA256 keys with the specified salt, info strings, and purpose separation.
- Random-nonce AES-256-GCM memory handles with exact 69-byte envelope and canonical
  unpadded uppercase Base32 `memh_v1_` encoding (119 characters total).
- Random-nonce AES-256-GCM list cursors with exact 72-byte envelope and canonical
  unpadded Base64URL encoding (96 characters).
- Common AAD binds source key identity, household, actual owner, admin session,
  owner/profile/session versions, normalized authenticated/absolute-expiry times,
  access mode, LAN generation, and purpose. Moving idle expiry is excluded.
- Cursor AAD additionally binds every actual non-cursor `MemoryFilter` field and
  fixed `created_at,memory_id:asc:v1` order. Set-like tuples are sorted and times
  are normalized to canonical UTC.
- Full HMAC-SHA256 hex profile/participant references with separate keys/purposes,
  bound to the exact parent memory target and current owner session scope.
- Strict validation at every public boundary, including constructed-invalid models,
  LAN contexts, naive timestamps, booleans/overflow versions, canonical re-encoding,
  Base32 tail bits, authenticated malformed payloads, and purpose/session/key changes.
- Existing owner-memory DTO aliases accept the produced handles, cursors, and refs.

## TDD evidence

RED command:

```text
.venv/bin/pytest tests/unit/api/test_owner_memory_tokens.py -q
83 failed, 1 warning in 1.27s
```

Every failure was the expected absent-module assertion:
`owner memory token implementation is required`.

First GREEN command:

```text
.venv/bin/pytest tests/unit/api/test_owner_memory_tokens.py -q
83 passed, 1 warning in 1.76s
```

## Final covering verification

Exact required regression command and output:

```text
$ .venv/bin/pytest tests/unit/api/test_owner_memory_tokens.py tests/unit/api/test_owner_profile_cursor.py -q
........................................................................ [ 52%]
.................................................................        [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
137 passed, 1 warning in 1.88s
```

The warning is the already-known third-party LangChain pending-deprecation warning;
there are no product warnings or failures.

Static gates:

```text
$ .venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_tokens.py tests/unit/api/test_owner_memory_tokens.py
All checks passed!

$ .venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_tokens.py tests/unit/api/test_owner_memory_tokens.py
2 files already formatted

$ .venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_tokens.py
pyproject.toml: note: unused section(s): module = ['LocalAuthentication', 'Quartz', 'Security']
Success: no issues found in 1 source file
```

## Frozen source/test hashes

```text
55fcff0a306daa789cafb2a8aa962623a635299241ef9807f4e2986dc608365d  apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_tokens.py
b094dc6d925ddf7b41b8fd20b717468434b3de4f33377b65eaf611c9f476edff  tests/unit/api/test_owner_memory_tokens.py
```

## Self-review

- Re-read the complete Task 2 brief, full normative design including addendum/root
  decisions, and the plan's global constraints and Task 2 section.
- Compared field-by-field AAD construction with the normative scope; no request sort
  field or idle-expiry binding was added, and cursor is the only excluded filter field.
- Independently decrypted generated handle/cursor test vectors to verify the exact
  plaintext layout and canonical AAD bytes.
- Independently recomputed profile/participant HMACs from the specified derived keys.
- Verified canonical Base32 tail-bit rejection, Base64URL canonical re-encoding,
  exact envelope lengths, random nonce behavior, and no clear target metadata.
- Verified every entry point revalidates exact context/filter/target/boundary inputs;
  open operations collapse invalid/tampered details to one permission failure.
- Verified no source outside assigned ownership was edited and no Task 1 dependency
  was introduced.

No unresolved Task 2 concern remains. The public boundary and the two hashed files
are frozen for independent review and Task 3 consumption.
