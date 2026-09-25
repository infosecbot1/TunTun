# Owner prepared-display adapter

This implements the missing encrypted-display adapter from accepted control-console
C12 preparation; it is not a new workflow or a claim that C12/Task 25 is complete.

## Requirements

Create `apps/core/src/tuntun_core/adapters/sqlcipher/prepared_display_crypto.py`
with `PreparedMutationDisplayCipher(source_root: bytes, *, source_key_id: str)`.
Implement the exact synchronous `seal`/`open` signatures consumed by
`api/mutations.py::_DisplayCipherPort`. Return existing
`services/auth/persistence.py::EncryptedPreparedMutationDisplay`.

Use the existing `RecordCipher` pattern, a purpose-separated HKDF root/key ID,
and explicitly bound associated data for all three exact UUIDs:
`prepared_mutation_id`, `proposal_id`, `admin_session_id`.
Add a dedicated `prepared_mutations`/`prepared-mutation-display` RecordContext
table/purpose, with optional proposal/session UUID fields permitted and required
only for that combination; preserve byte-for-byte AAD for existing contexts.
Household scope is fixed at cipher construction via a required `household_id: UUID`
keyword; the API port has no household argument. Do not reuse another table or
put one UUID into another identity field. Every open must validate envelope scalar
types/lengths/key ID and size before decrypting. Use the stored two-nonce envelope
shape (24-byte concatenated nonce, 48-byte wrapped DEK). Enforce bounded nonempty
display strings (256 Unicode characters, at most 1024 UTF-8 bytes), reject control
characters and invalid Unicode. Random DEKs/nonces must remain randomized.
Malformed/tampered decryptions fail with a content-free PermissionError. Preserve
control flow and avoid echoing display text in exception messages.

## TDD and verification

Create `tests/unit/api/test_prepared_display_crypto.py` first; demonstrate missing
adapter failure before implementing. Cover round trip, independent instance same
key/context, wrong root/source ID/household and each swapped context UUID, changed
envelope fields, malformed envelope lengths/types, display caps/Unicode/control
characters, ciphertext randomization, and unchanged existing RecordContext AAD.
Run focused tests plus existing record/action crypto tests, Ruff check/format,
strict mypy on production edits, and diff check.

## Constraints and report

Only edit the new adapter/test and `adapters/sqlcipher/crypto.py`. Do not commit,
stage, touch hardware/Keychain/network, or change other dirty files. Use apply_patch.
Report red/green commands/results and concerns to
`.superpowers/sdd/owner-prepared-display-report.md`; return a concise status.
