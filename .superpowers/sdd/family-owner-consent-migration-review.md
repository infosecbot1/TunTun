# Owner consent accepted-base migration: independent review

2026-09-25. Source-only review of
`.superpowers/sdd/family-owner-consent-migration-delta.md` against the current
648-line `tests/integration/storage/test_owner_consent_views.py`, the original
metadata/authentication fixture helpers, and actual repository/service/reader
implementations. No Python edit, import, parse, test, runtime, native operation,
Git operation, network request or installed-state access was performed.

## Verdict

**Spec: PASS. Quality: PASS for ROOT application and bounded verification. No
blocking source finding.** The complete replacement preserves all 16 existing
test definitions, their parameter matrices, and the existing assertion bodies.
There are 42 cases by source enumeration, not an executed collection count. The
changes are accepted-lifetime transport and composition changes, not substituted
recovery-denial expectations.

A read-only shell diff of the original test section against the proposed test
section showed only the expected changes: asynchronous profile/receipt setup,
SQL callbacks instead of direct engine transactions, observed original contexts,
and tracked calls to the unchanged real reader. No original assertion or matrix
was removed or changed. ROOT still needs formatting/lint and real bounded native
execution before any runtime-success claim.

## Preserved test inventory

| Existing definition (without `test_`) | Cases | Preserved predicate |
| --- | ---: | --- |
| `real_consent_fixture_authenticates_without_current_pointer` | 1 | Actual current-consent authentication equals the signed receipt while the profile's current-pointer tuple remains empty. |
| `real_sql_fixture_produces_each_authenticated_latest_state` | 7 | Missing, granted, unbounded, revoked, expired, future and changed-guardian states; exact receipt and observed time. |
| `real_sql_fixture_rejects_corrupt_latest_without_older_fallback` | 1 | Corrupt latest HMAC raises the exact consent error rather than accepting the older grant. |
| `all_applicable_missing_consents_are_read_only_and_have_no_invented_dates` | 4 | Owner/adult/K2/N1 ordered purpose sets, missing state, absent dates, exact text, no label decrypt and no captured mutation/sensitive-table SQL. |
| `latest_authenticated_states_and_timestamps` | 7 | All seven original displayed variants, exact state/date/text rules, output privacy, read-only SQL observation, and agreement with the real current-consent check. |
| `complete_child_list_includes_current_trial_and_durable_memory` | 1 | All eight ordered N1 purposes exist and are granted. |
| `latest_decision_never_resurrects_older_grant` | 3 | Future/revoked/corrupt latest decision cannot revive an earlier grant; original timestamp/state assertions retained. |
| `target_scope_and_lifecycle_deny_read` | 4 | Missing/inactive/revoked/wrong-household target denies. |
| `current_owner_authority_is_required` | 4 | Changed owner generation, revoked credential, changed session version and expired owner session deny. |
| `read_rejects_time_transition_before_publication` | 3 | Expiry/future-start/backward-time transition denies after all seven assessments on the same original with the fixed observation time; factory releases its active owner. |
| `read_uses_earliest_next_change_across_all_purposes` | 1 | Earliest boundary wins, all seven purpose assessments retain original ordering and same-original/fixed-time identity, and active owner is released. |
| `reader_revalidates_owner_in_same_uow_after_assessment` | 1 | Second owner revalidation fails in the same original/context/time; exact two-call and release assertions remain. |
| `publication_time_is_sampled_after_terminal_authority_await` | 2 | Consent boundary and owner idle expiry crossed during the terminal await both deny, with exactly two authority calls and released owner. |
| `one_corrupt_purpose_denies_other_valid_purposes` | 1 | A corrupt purpose denies the complete view, releases the owner, and performs no captured mutation. |
| `exact_context_profile_id_and_epoch_are_required_before_sql` | 1 | All five original invalid inputs deny and SQL observer stays empty. |
| `reader_constructor_rejects_incomplete_composition_before_sql` | 1 | All six original constructor substitutions raise `TypeError` without SQL. |
| **Total** | **42** | **No matrix expansion or contraction.** |

## Composition and authority review

The original metadata fixture is explicit about synthetic authority seeds
(`test_owner_metadata_views.py:58` onward). It creates a separate household,
credential/session fixture and engine/factory lifetime. Its old auth helpers use
the fixed `_NOW` and credential `_uuid(9403)` in
`test_production_owner_passkeys.py:336`, `:507`, and `:535`. Reusing those helpers
on the accepted base would misbind time/credential identity.

The replacement correctly does something narrower:

1. `metadata_runtime` consumes `lockout_case(identity_base)` and checks that its
   existing full identity container, services and exact factory agree. It does
   not request `migrated_database` or call the full identity builder again.
2. It reads the base owner's sole active credential with
   `list_active_for_subject_in_uow(household_id, subject_id, now=now)`. The actual
   repository signature/query at `owner_auth_repositories.py:600` supports that
   use, filtering the same household/subject, revocation and creation time.
3. The synthetic principal uses the actual base household/owner/current clock,
   generation/version 1 and the original 15-minute/8-hour expiry intervals. The
   base seed is generation/version 1; the proposed credential assertions check
   the same values before session insertion.
4. The real `ProductionOwnerPasskeyAuthService` is constructed over that exact
   factory, the base local-authentication service and keys, and the returned
   credential's actual RP ID/origin. Its constructor has no facade-registration
   requirement, transaction opening or native allocation; constructing it inside
   the seed original creates no second writer/factory.
5. The real admin-session repository supports `insert_in_uow(principal, None)`
   (`owner_auth_repositories.py:1647`). The session-authority row links that exact
   session to the exact returned credential UUID and credential version, at the
   current fixture time, in the same observed original.
6. The proposed same-original `require_current_in_uow` check is real, not an
   injected allow. `owner_passkeys.py:595` delegates to the session repository
   and then `_require_webauthn_session_authority` (`:1961`). The former checks
   stored principal equality, current owner/profile state and session window;
   the latter checks credential identity/version, active capability, household,
   subject, owner/profile versions, RP/origin and authority timestamp. The exact
   returned context identity assertion is valid: this method returns its input
   context after those checks.

This remains **synthetic persisted session evidence for real reader authority
validation**, not WebAuthn issuance, DPoP validation, recovery login, family
qualification or attended installation. The proposal states that boundary
explicitly and never invokes those producers.

## Read-only, HMAC and custody review

- `_service` now returns the already-built real `ConsentService`, retaining its
  actual signer and repository behavior. `assess_latest_in_uow` and
  `require_current_in_uow` do not demand a mutation-scope binding, so the observed
  read originals are valid callers.
- The profile setup preserves all fields the former metadata `_profile` supplied
  for these calls: household, owner guardian for children, generation 1, class,
  valid encrypted Unicode label, empty pointers, active status, authority/version
  1 and unset revocation/reminder. It uses the shared fixture's actual clock
  instead of importing an unrelated auth fixture's fixed date. None of these
  consent-view tests asserted that old absolute profile timestamp or owner label.
- The receipt helper retains the exact signing function, fields, changed-field
  variants, raw SQL columns and values. It intentionally does **not** populate
  current pointers; the existing no-pointer test would catch that regression.
- Setup/tampering callbacks run through `_canonical_sql(..., commit=True)` and
  `_canonical_await`; no `engine.begin()` or manual native connection remains.
- The four direct service-read contexts use `owner_original` on their actual
  pytest owner task. They are not presented as tracked-worker calls; the helper
  itself records/closes the actual original and proves release. Their original
  assertions and explicit rollback remain inside that same context.
- The thirteen reader call sites use `_read`, which merely schedules the real
  `reader.consents` coroutine through the accepted tracked worker. Production
  reader allocation/SQL/rollback are untouched. Factory observation records its
  actual original on that worker, and settlement checks its terminal release.
- `SqlOwnerConsentReader.consents` still fixes the observation time for all
  purposes, retains the exact original through terminal reauthorization and
  publication-time checks, then rolls back (`owner_consent_views.py:215` onward).
  Tests still assert same-original identity where they did before; no second
  service/reader transaction is introduced inside an assessment.
- SQL observation uses the one existing custody engine, is cleared at the same
  measurement boundaries, and is snapshotted before later service checks in the
  existing state/privacy test. Listener teardown removes only the local listener.
  It neither closes nor disposes the accepted factory/engine/files.
- Mutation-time tests still deliberately replace the fixture clock's `now`
  method and delegate to the actual service before changing time. `FakeClock`
  supports ordinary instance attributes, and all participating services receive
  that exact clock object. The existing boundary/backward-time predicates are
  therefore retained without changing the matrix.

## Reporting limits (not blockers or requested scope expansion)

The existing SQL-text privacy assertion must not be overstated. It prohibits
captured queries that explicitly name `encrypted_display_label`, but
`SqlProfileRepository.get` currently uses `SELECT * FROM subjects`
(`identity_repositories.py:700`), and `get_scoped` delegates to it (`:712`). Thus
these tests genuinely establish the existing no-label-decryption callback,
sanitized output, no named memory/biometric-table SQL and read-only observations;
they do **not** establish that encrypted profile fields never enter process
memory. The migration preserves this pre-existing assertion exactly. Changing
production projection columns or expanding that test is outside this review.

Similarly, the name `owner_epoch` denotes the existing current-owner generation
mutation, not a newly tested recovery epoch. The synthetic linked session proves
real persisted owner/session/credential validation, not proof-of-possession.

## ROOT verification handoff

Apply/format the one replacement module; first run a genuine positive reader
case through the already accepted `identity_base` harness, then its existing
42-case matrix as authorized. Verify no native/custody cleanup error accompanies
the result. Keep the original error/state/assertion expectations; a family
qualification denial is not success for any migrated case. No broader metadata
fixture or native execution permission is implied by this source approval.
