# Transactional owner-mutation authority

Implement the missing C12 `_AuthorityPort` on
`services/auth/owner_passkeys.py::ProductionOwnerPasskeyAuthService` as
`async require_current_in_uow(self, uow: object, context: OwnerRequestContext,
now: datetime) -> OwnerRequestContext`.

Use the SAME provided transaction to require the exact current admin principal and
the existing `_require_webauthn_session_authority` join (credential, RP/origin,
owner/profile/session generations). Validate exact context/current return and UTC
time, returning the unchanged context only after both checks. Never open, commit,
or roll back a UoW internally. Refactor `require_current_loopback_principal` to
reuse this path if appropriate, preserving its current public behavior.

TDD first in `tests/integration/storage/test_production_owner_passkeys.py` or a
focused new neighboring module reusing established fixtures. Use real SQLCipher
and synthetic WebAuthn fixtures. Test successful current session; rollback in the
caller remains possible; exact context rejection; stale owner/profile/session
epoch, revoked credential, wrong RP/origin, and context substitution fail closed.
Confirm tests fail for missing method first, then pass. Reuse existing checks,
do not weaken/duplicate their SQL logic. Preserve cancellation.

Only edit this service and its focused tests; no commits/staging, real credentials,
hardware/Keychain/provider/network calls. Use apply_patch and preserve other work.
Run focused/regression passkey tests, Ruff check/format, strict mypy on service.
Report exact red/green evidence at `.superpowers/sdd/owner-mutation-authority-report.md`.
