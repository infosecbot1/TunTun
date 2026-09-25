# Owner Search Task 3 initial staged-test report

Status: **DONE_WITH_CONCERNS for source-only staged authoring**. This is not a
Task 3 release, behavioral RED, runtime result, or acceptance claim.

Requirements source:
`.superpowers/sdd/owner-search-task3-staging-brief.md`, SHA-256
`7a020fd80acc846702ee455d5ccb21f8d363108f322e9f92f1041af4858a4f5a`.
Fixture preflight source:
`.superpowers/sdd/owner-search-task3-source-preflight.md`, SHA-256
`a7d77a91f23719ae9414ab0280126433a69b13c4b591f73e9c74ac89f00ba037`.

## Owned artifacts

- `.superpowers/sdd/owner-search-task3-staged-initial-test.py`
- `.superpowers/sdd/owner-search-task3-staged-initial-report.md`

No `apps/`, `tests/`, configuration, package, migration, dependency, or production
source was edited. The staged test is intended for the future path
`tests/integration/storage/test_owner_search_views.py`; it must not be collected or
imported from `.superpowers/sdd`.

## Initial RED coverage

### `test_four_source_projection_preserves_unicode_and_decodes_real_backup_handle`

- Uses the migrated synthetic SQLCipher fixture and seeds the existing real owner,
  admin session, WebAuthn session authority, and production
  `ProductionOwnerPasskeyAuthService` through the accepted passkey helpers.
- Corrects the seed's deliberately invalid literal owner label by sealing
  `AI Shalini 花 é 🌻` with `ProfileCrypto`, the exact household/owner/profile
  version, and the same Task 1 profile key bundle supplied to the reader.
- Builds the immutable canonical route catalog through the future Task 2 public
  builder from a complete strict provider-defaults document with Qwen present but
  disabled, and asserts exact provider membership `("openai", "qwen")`.
- Inserts one complete backup through the existing faithful helper. Its manifest,
  duplicate manifest columns, lifecycle state, size/chunk values, timestamps, and
  valid ASCII confirmation label remain coherent; its synthetic archive path is not
  opened.
- Searches for `AI` and asserts the exact four-result DTO and order: canonical
  `ai-budget` route, exact Unicode owner profile label, canonical OpenAI provider,
  and exact persisted backup label. Every target, kind, ID namespace, null
  description, echoed query, and `truncated=False` value is asserted.
- Extracts only the `owner_record:backup:` suffix, requires the real 81-character
  `backh_v1_` shape, decodes it with the current-context `BackupTokenCipher`, and
  compares the logical UUID. The raw UUID is forbidden from the complete serialized
  view.

### `test_match_after_public_backup_page_one_is_found_in_full_corpus`

- Inserts 101 complete valid household backups through the same existing helper.
- Uses distinct timestamps so indices 0 through 99 are exactly the public first page
  under `created_at DESC,backup_id DESC`; the only `Needle101` label is index 100,
  exactly row 101. No insertion-order assumption or public reader union is used.
- Asserts the exact single backup DTO, echoed query, null description,
  `truncated=False`, opaque namespace and shape, decoded logical UUID, and absence of
  the raw UUID from the serialized result.

Both tests invoke the real future `SqlOwnerSearchReader.search`; neither mocks
authorization, calls a public profile/provider/backup reader, manufactures the
observed projection, or opens an archive.

## Fixture and cleanup assumptions

- `auth._seed_owner_and_passkey`, `auth._principal`, `auth._seed_admin_session`,
  `auth._seed_webauthn_session_authority`, and `auth._owner_service` retain the
  source-inspected contracts in
  `tests/integration/storage/test_production_owner_passkeys.py`.
- `backup_support._insert_complete` retains its source-inspected contract and uses
  only the supplied runtime's `engine` and `household`; the staged runtime provides
  both without mutating the imported helper.
- `build_task1_sqlcipher_uow_factory`, the production authority, and the reader use
  the exact same function-scoped factory, clock, and Task 1 keys. The separately
  constructed `ProfileCrypto` and `BackupTokenCipher` use the same current profile
  root and key ID.
- The context-manager fixture owns factory closure for setup, assertion, reader, and
  cancellation failures. If closure also fails, it annotates and re-raises the
  original `BaseException`; without a primary failure, the cleanup failure remains
  visible.
- The future Task 2 catalog builder and Task 3 reader keep the exact public
  signatures in the accepted design/plan and catalog-placement decision. No private
  future helper or unapproved interface is assumed.

## Promotion and remaining matrix

Promotion remains blocked until the current owner-approval increment (including its
shared Task 6/Task 7 binding) is independently accepted and frozen, a fresh Owner
Search before-copy/hash baseline is recorded, Task 2 is accepted, and the callable
real-auth Task 3 scaffold exists. The first authorized run must collect successfully
and reach the real auth/UoW path; missing modules, symbols, helpers, or fixture setup
are fixture failures and cannot count as RED.

Only the two requested initial tests are drafted. The remaining Task 3 reader matrix
is deliberately not pre-authored: overflow bounds, inactive/revoked/cross-household
filtering, null-label validation, corrupt-row whole-read failure, one-UoW/forbidden-
table observation, token rebinding/tampering, returned-authority mismatch, every
clock fence, cancellation ownership, and primary/secondary cleanup evidence remain
for the separately released Task 3 work.

## Hash and execution ledger

- Initial staged test SHA-256:
  `5639684027bd1cb00fe7f5164fe0504c1c0de72c4fa91c1aded92b2e4ade94f1`
- Python / pytest / import / collection / compilation: **NOT RUN**.
- SQL / migrations / application runtime / formatter / lint / mypy / typecheck:
  **NOT RUN**.
- Node / Git / install / network / browser / listener / live service / provider /
  device / robot / VPN / credentials / Keychain / real database: **NOT RUN**.
- Behavioral RED or GREEN: **NOT OBSERVED**.

Source-only inspection and SHA-256 hashing were performed with shell reads. Because
execution is forbidden, syntax, importability, formatter conformance, static typing,
fixture execution, SQL ordering, authorization calls, cleanup behavior, and assertion
outcomes remain unverified until the authorized promotion gate.

The report's own hash is supplied at handoff rather than embedded here, because
embedding it would change the hashed artifact.
