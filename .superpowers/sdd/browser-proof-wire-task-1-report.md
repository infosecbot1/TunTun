# Browser proof wire task 1 report

Status: ROOT corrected the new test harness JSON-validation call; 12 focused tests pass. Independent review pending. The original 11/1 result below is retained as intermediate evidence, not an inherited production defect.

## Scope and integrity

- Production path changed: `apps/admin/src/api/owner-console-client.ts`.
- Added exact native harness: `tests/support/owner_browser_wire_harness.mjs`.
- Added exact cross-language regressions: `tests/security/test_owner_browser_wire.py`.
- Preserved the authoritative beforeimage. SHA256: `6f019de79445be4ca8013bb01d9705bac17c4f3a49664053813349cc3e14737c`.
- No commits, installs, downloads, listeners, network calls, browser/native authentication, credentials, or Git writes were performed.
- The worktree contained extensive inherited dirty source before this task; those changes were not edited or reverted.

## TDD evidence

RED command:

```text
.venv/bin/python -m pytest tests/security/test_owner_browser_wire.py -q -s
```

Result: `4 failed, 1 warning`. The failures were the intended old-client protocol failures: non-canonical assertion base64, outer JWK base64/key shape, and the old DPoP proof prefix (the fourth test then failed while decoding the old JWK). Node emitted the required unsuppressed experimental TypeScript warning; pytest emitted the inherited LangChain warning.

GREEN command:

```text
.venv/bin/python -m pytest tests/security/test_owner_browser_wire.py tests/security/test_loopback_dpop.py -q -s
```

Result: `11 passed, 1 failed, 1 warning`: three of the four new tests and all eight existing loopback DPoP tests passed. The new fixture incorrectly called strict Python-object validation for a captured JSON request. This was a test-plan error, not a server defect or unavailable authority.

Relevant failure:

```text
pydantic_core._pydantic_core.ValidationError: 2 validation errors for BoundPasskeyAssertionRequest
prepared_mutation_id: Input should be an instance of UUID
idempotency_key: Input should be an instance of UUID
```

Focused Ruff checks after formatting:

```text
.venv/bin/ruff format tests/security/test_owner_browser_wire.py
.venv/bin/ruff check tests/security/test_owner_browser_wire.py
.venv/bin/ruff format --check tests/security/test_owner_browser_wire.py
```

Result: file reformatted once; then `All checks passed!` and `1 file already formatted`.

## Implementation summary

- Proof JWK now serializes only `crv`, `kty`, `x`, and `y` using padded standard base64.
- Default proof now emits the server's `tuntun-dpop-v1` canonical raw-payload format with `body_sha256` and `v: 1`.
- WebAuthn assertion binary fields now use padded standard base64 while preserving DataView offsets.
- Existing base64url decoding/options behavior remains unchanged.

## Handoff

All runtime terminal ownership is handed back to ROOT. No runtime process or listener remains active. The strict-UUID mismatch requires ROOT's decision; this agent did not alter the server model or the exact regression fixture.

## ROOT correction and fresh gate

api/routes/owner_auth.py:347 calls model_validate_json on actual request bytes with
strict=True. ROOT changed only the new test to feed its captured exact POST bytes
to that same JSON validator; no wire normalization or server model change.
Minor formatting aligned the two changed TypeScript functions with nearby source.
This supersedes the plan's Python-object validation call, under delegated minor
implementation decisions. Earlier baseline RED still establishes all three actual
producer mismatches before production changes.

ROOT reran the exact combined command above, 9ebba2: exit0,12passed in0.59s.
Node native-transform ExperimentalWarning and inherited LangChain warning remain
visible/unsuppressed. Ruff check and format --check bc541e both exit0.
Full native harness and source/test diff were root-read0260f5/8706df.
No installed or actualWebAuthn/native/network ceremony was exercised.
