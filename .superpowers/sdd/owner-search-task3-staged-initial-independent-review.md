# Owner Search Task 3 initial staged tests — independent source review

2026-09-22. Independent review is bounded to the two unexecuted staged integration
tests in `.superpowers/sdd/owner-search-task3-staged-initial-test.py` and their
source-only author report. This is not a review of the full Task 3 reader or matrix.

## Verdict

**Spec Compliance: PASS for the bounded source-only staged authoring.**

**Quality: PASS for the bounded source-only staged authoring.**

Open actionable findings: **Critical 0 / Important 0 / Minor 0**.

This verdict accepts the two tests as promotion-ready source only after the brief's
external gates are satisfied. It does not claim Task 3 RED, GREEN, runtime
callability, implementation completeness, or feature acceptance.

## Requirement and fixture evidence

- The fixture uses the migrated database engine, the real owner/passkey seed,
  current admin session and WebAuthn authority rows, and the production authority
  service (`owner-search-task3-staged-initial-test.py:111-150`). The authority and
  reader receive the same factory and clock, consistent with
  `test_production_owner_passkeys.py:159-175` and the exact factory-identity contract.
- The seed's literal invalid owner label is replaced with a real `ProfileCrypto`
  envelope using the same Task 1 profile root, key ID, household, subject, and
  profile version passed to the future reader (`owner-search-task3-staged-initial-test.py:122-155`).
  The mixed-script label is composed NFC text and is asserted unchanged in the exact
  returned DTO (`:228-253`).
- The provider-defaults payload supplies every current strict field and includes a
  configured-but-disabled Qwen row (`:72-108`). The explicit catalog-membership
  assertion at `:217-220` catches the required OpenAI/Qwen observation independently
  of the four returned matches.
- The complete-backup helper call is compatible with its current source contract:
  the staged runtime supplies the only structural attributes it reads, `engine` and
  `household`, while the helper creates coherent complete lifecycle and duplicate
  manifest fields without opening its synthetic archive path
  (`test_owner_backup_views.py:155-198`). Both staged labels satisfy the accepted
  ASCII confirmation-label grammar.
- Query `AI` yields exactly the asserted four candidates. The route and profile are
  tier-1 prefix matches and therefore sort route before profile; OpenAI and the
  backup are tier-2 substring matches and therefore sort provider before backup.
  No Qwen or other canonical route label/term matches. The exact view at
  `owner-search-task3-staged-initial-test.py:221-253` therefore checks result count,
  order, IDs, kinds, labels, targets, null descriptions, echoed query, and
  `truncated=False`, rather than only source presence.
- The backup oracle extracts only the `owner_record:backup:` suffix, requires the
  current `backh_v1_` plus 72-character encoding (81 characters total), and opens it
  with a current-context `BackupTokenCipher` built from the same profile key material
  (`:151-155`, `:198-203`, `:224-227`). This matches the production codec constants
  and `open_handle` API at `owner_backup_tokens.py:24-32,57-73,122-154`; raw backup
  UUID text is forbidden from the serialized view.
- The page-boundary test inserts 101 complete valid backups at distinct descending
  timestamps (`owner-search-task3-staged-initial-test.py:256-272`). Under the actual
  public order `created_at DESC,backup_id DESC`, indices 0-99 are page one and index
  100 is exactly row 101. Only that row contains `Needle101`; the exact one-result
  view and decoded logical UUID are asserted at `:274-295`.
- Factory construction and all fallible reader/catalog/token setup after it are
  inside the fixture's protected region. Body, assertion, reader, and cancellation
  failures attempt `factory.aclose()`, preserve the primary `BaseException`, and add
  a secondary cleanup note; a cleanup-only failure remains directly visible
  (`owner-search-task3-staged-initial-test.py:139-177`).

## Issues

### Critical (must fix)

None.

### Important (should fix)

None.

### Minor (nice to have)

None.

## Packet integrity

- Staged test SHA-256:
  `5639684027bd1cb00fe7f5164fe0504c1c0de72c4fa91c1aded92b2e4ade94f1`.
- Author report SHA-256:
  `032dd8ad3d11c3212f549d09d786f322d5b0016a6355b8f145a3fe202e82eb21`.
- Full new-file review diff SHA-256:
  `be98be773fa922cc4354cf8a2dfcd06932009bc65c7f287fca68f0ac76d7beb6`.
- The diff is a `/dev/null` new-file packet containing all 295 staged-test lines.
  The live staged file was also read in full and agrees with that packet.

## Cross-task gates and limitations

- Current Task 2 acceptance and its completed Qwen catalog/projector behavior are not
  established by this packet. The callable real-auth Task 3 scaffold is likewise an
  explicit future promotion prerequisite; missing symbols or fixture setup cannot be
  classified as behavioral RED.
- The owner-approval Task 6/Task 7 freeze and fresh Owner Search baseline are outside
  this review and remain required before promotion.
- Only the two released initial tests were reviewed. Overflow, filtering, corruption,
  one-UoW SQL observation, token rebinding/tampering, returned-authority mismatch,
  clock fences, cancellation ownership, and reader primary/secondary cleanup remain
  in the later Task 3 matrix.
- Python, imports, collection, compilation, pytest, SQL, migrations, application
  runtime, formatting, Ruff, mypy, typecheck, Node, Git, installation, network,
  browser, listener, live service, provider, device, robot, VPN, credentials,
  Keychain, and real database actions were **NOT RUN**. Behavioral RED and GREEN were
  **NOT OBSERVED**.

## Assessment

**Recommended for bounded source-only staging acceptance: Yes.** The two tests use
faithful existing fixtures and exact future public interfaces, enforce the intended
four-source and after-page behaviors without manufacturing results, and preserve
cleanup failures. Promotion and every runtime or full-Task-3 conclusion remain held
behind the explicitly listed gates.

This report's own SHA-256 is supplied at handoff rather than embedded, because
embedding it would change the reviewed artifact.
