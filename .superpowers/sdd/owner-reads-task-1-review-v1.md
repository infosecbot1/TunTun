# Task 1 cursor review v1

Spec: **PASS**. Quality: **Approved**.

This verdict is limited to Task 1, not the integrated owner-read delivery or a merge approval. Reviewed the supplied cumulative `/dev/null` diff once against `owner-reads-task-1-brief.md` (including its binding Global Constraints) and the cursor paragraph of `docs/superpowers/specs/2026-09-20-owner-identity-reads-design.md`. Base/head supplied by the review package: `f779ee813929fdcf142d4adc681d2704c83f3a09`, unchanged. No unrelated unfinished SQL/composition implementation was reviewed.

## Findings

- Critical: none.
- Important: none.
- Minor: none requiring a change.

## Strengths and requirement assessment

- `apps/core/src/tuntun_core/adapters/sqlcipher/owner_profile_cursor.py:24`: fixed versioned payload, nonce, token bounds, purpose/order strings, and distinct HKDF salt/info match the design exactly. AES-GCM encrypts the entire time/UUID payload; no metadata is appended in clear text.
- `apps/core/src/tuntun_core/adapters/sqlcipher/owner_profile_cursor.py:49`: constructor enforces exact 32-byte `bytes`, supported exact-string key identity, and exact installed household UUID. Public constructor/method signatures and the frozen/slotted boundary match the required interfaces.
- `apps/core/src/tuntun_core/adapters/sqlcipher/owner_profile_cursor.py:71`: sealing revalidates scope and boundary on every call, uses the existing canonical storage-time formatter, checks the 44-byte payload, and obtains a fresh random 12-byte nonce.
- `apps/core/src/tuntun_core/adapters/sqlcipher/owner_profile_cursor.py:93`: opening validates scope, canonical exact token representation, AEAD authenticity, payload version/length, canonical timestamp, and UUID bytes. The specified malformed-input failures become `PermissionError('owner_profile_cursor_invalid')`.
- `apps/core/src/tuntun_core/adapters/sqlcipher/owner_profile_cursor.py:117`: exact context/principal/filter types plus fresh strict model validation prevent constructed models from bypassing field validation. The installed household must match. No synthetic `AuthContext` is accepted.
- `apps/core/src/tuntun_core/adapters/sqlcipher/owner_profile_cursor.py:142`: canonical AAD covers all required stable principal/context fields, key identity, purpose/order, and class/active/limit. It correctly excludes input cursor and mutable idle expiry. Arbitrary UUID bytes remain supported.
- `tests/unit/api/test_owner_profile_cursor.py:153`: tests exercise actual AEAD roundtrips, randomized nonces and opaque metadata, independent reconstruction, nonce/ciphertext/tag tampering, representation failures, scope/filter/key changes, hostile constructed fields, idle-expiry compatibility, and arbitrary UUID bytes. Controlled encryption derives the key independently and builds its own AAD to test malformed authenticated payloads. The missing-module helper provides the specified explicit missing-feature assertion.

## Focused checks outside the diff

These reads resolved named compatibility/validation risks rather than extending this review into a general audit:

- **Risk: codec rejects an otherwise supported context.** Checked `OwnerRequestContext` in `apps/core/src/tuntun_core/api/owner_auth.py:165`: the existing contract requires exact `AdminSessionPrincipal`, loopback access, and no LAN generation. The codec mirrors those restrictions.
- **Risk: strict revalidation is ineffective or misses expiry ordering.** Checked `AdminSessionPrincipal` in `packages/contracts/src/tuntun_contracts/policy.py:172`, its `ContractModel` base, and `ProfileFilter` in `apps/core/src/tuntun_core/api/profile_consent_dtos.py:78`. The model constraints support the codec's strict mapping revalidation and require ordered aware session timestamps. The 96-character cursor fits the existing 16–512-character base64url DTO constraint.
- **Risk: timestamp parser accepts a noncanonical authenticated boundary.** Read `apps/core/src/tuntun_core/services/storage_time.py`: parsing reformats and compares the exact input; formatting requires an exact aware datetime.
- **Risk: key-ID compatibility or accidental key-purpose reuse.** Checked the existing pattern and HKDF constants in `apps/core/src/tuntun_core/adapters/sqlcipher/prepared_display_crypto.py:18`: key-ID pattern matches; cursor HKDF constants are distinct. A first guessed filename did not exist; the focused symbol lookup resolved the actual module.

## Test evidence and limits

The implementation report records the intended runtime missing-feature RED (53 failing tests), final GREEN (54 passing tests), Ruff check/format, compileall, and strict mypy with the configured MYPYPATH. Its disclosed inherited LangGraph warning and mypy configuration note are not Task 1 defects. The source and test directly substantiate the reported coverage; I did not rerun the reported suite because no unresolved diagnostic doubt justified doing so. Historical RED/run ordering remains report evidence, not independently reconstructed execution history.

Read-only SHA-256 verification matches both frozen tested files:

```text
ab0aada3b6111005e610c5ceafd3dc7da4154083bde03579cc2186b6d46edffb  apps/core/src/tuntun_core/adapters/sqlcipher/owner_profile_cursor.py
bba9a3b247e777e6c4ded5fd7c4f4fb3eada5508de727d7812369b5e7a357c09  tests/unit/api/test_owner_profile_cursor.py
```

Current authority/credential/session checks, expiry at use, SQL/decryption ordering, metadata rollback, inactive-profile policy handling, exact production-auth composition, route no-store/nonce behavior, and post-await authority revalidation lie outside this two-file codec diff. This review does not attest to those integration requirements. Cursor authentication is not itself live authorization or a cross-request database snapshot. The broader unfinished Phase 1 and delivery constraints remain in force.

Review actions were read-only except creation of this requested review document; no suite rerun, dependency install, network, real-system access, or git write was performed.
