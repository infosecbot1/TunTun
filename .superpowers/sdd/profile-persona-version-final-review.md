# Final integrated review: persona profile-version coherence

Date: 2026-09-20

## Verdict

**Approved for acceptance of this bounded prerequisite.** No Critical or Important
finding remains. The v2 test-only refinement resolves task-review Minor 1. The
inherited warning remains a nonblocking maintenance recommendation. This verdict
does not accept all Phase1 work, owner-read Group1, installed transport, physical
acceptance, merge, activation, or release.

## Review basis and evidence

Reviewed the complete 1,360-line cumulative exact-baseline package
`.superpowers/sdd/profile-persona-version-review-v2.diff`, the design and plan in
`docs/superpowers`, and the four supplied task, downstream, task-review and root
verification reports. The package compares seven Python files with the exact
pre-task copies in `/private/tmp/tuntun-persona-version-before.ssFiF6`, with new
files compared against `/dev/null`; it excludes earlier dirty work.

Independently checked HEAD as `f779ee813929fdcf142d4adc681d2704c83f3a09` and all seven
current SHA-256 values against the final report. All matched. Comparing the v1
and v2 review packages confirms that only the audit-rollback test changed after
task approval, apart from package descriptions/timestamps. Production hashes are
unchanged. The final SQLCipher test hash is
`2f6df00efcecf6858053385ca87981d91b792d650223d207d164a8233022cc31`.

The root's final frozen-v2 matrix reports **618 passed, 1 skipped, 1 warning in
62.28s**, exit 0, at
`.superpowers/sdd/profile-persona-version-root-verification.md:10`. Its seven-file
Ruff/format/compile checks passed; strict mypy passed for the three production
modules whose hashes remained unchanged. The conditional skip at
`tests/acceptance/test_bilingual_personas.py:81` is the absent-corpus negative test:
it skips because the default synthetic corpus is already provisioned. It does
not omit a new coherence regression.

## Requirements, architecture and strengths

- `apps/core/src/tuntun_core/services/identity/profiles.py:348` rejects inactive,
  revoked or stale targets before label opening. The existing action parameter
  binding, exact fresh-passkey binding, actor, household and profile-class checks
  are retained; subject/guardian authorization and replacement consent/traits
  validation still precede label processing. Clear remains independent of
  personalization consent for an otherwise authorized caller.
- `apps/core/src/tuntun_core/services/identity/profiles.py:372` opens only the
  exact current-version envelope and reseals the same Unicode label at the next
  version. Replacement traits use that same next version; clear supplies NULL.
  Both envelopes are prepared before any repository write. No historical-version
  guessing, normalization, plaintext persistence or logging is introduced.
- `apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py:749`
  updates the label, traits, version and timestamp in one SQL statement, retaining
  the expected-version/active CAS guard. The service precheck does not replace
  write-time CAS. The required keyword at
  `apps/core/src/tuntun_core/services/transactions/identity_uow.py:61` prevents
  accidental omission; `tests/identity_support.py:914` updates both fields in one
  in-memory model replacement. The two existing direct SQL callers are adapted
  without changing their CAS expectations.
- `tests/integration/storage/test_profile_persona_version_coherence.py:332`
  crosses real service, crypto, migrated SQLCipher and audit wiring for successive
  replacement and clear. It proves current-version decryption, wrong-version
  rejection, exact Unicode preservation, encrypted payload absence, signed
  personalization revocation before authorized clear, and fresh persisted
  rereads. Corrupt/swapped envelopes and rejection-before-open cases additionally
  verify fail-closed behavior.
- `tests/integration/storage/test_profile_persona_version_coherence.py:490` now
  seeds valid non-NULL traits; line 517 advances the clock. The audit exception is
  reached after the SQL update, and lines 531–536 independently assert restoration
  of both ciphertexts, version and timestamp plus whole-profile equality. Thus
  all four values would actually differ if the write escaped rollback. This
  fully addresses the earlier Minor 1 within its intended test-only scope.
- `tests/unit/identity/test_persona_profile_lifecycle_compatibility.py:108` crosses
  the real lifecycle mapper after real service/crypto persona mutations. Both
  replace/export and clear/delete preparations accept the exact decomposed
  Unicode label, bind the new version and reject a changed confirmation label.
  These in-memory tests complement the SQLCipher proof; they do not purport to
  prove production owner authentication or execute export/deletion.

## Focused integration checks

The only source checks outside the cumulative diff addressed concrete interface,
encryption or transaction risks:

- Searched ordinary definitions/callers of `update_persona_expected_version` in
  apps/packages/tests. The protocol, SQL implementation, fake, service and two
  direct tests are covered. The existing failure injector accepts `**kwargs`.
- Inspected the retained authority helper at
  `apps/core/src/tuntun_core/services/identity/profiles.py:460`; adult self-authority
  and child stored guardian ID/generation checks are unchanged. This confirms
  preservation, not a fresh audit of the surrounding current-guardian policy.
- Checked `apps/core/src/tuntun_core/adapters/sqlcipher/profile_crypto.py:80` and
  line 180: the existing UTF-8 label operation retains household, subject row,
  purpose and profile-version AEAD context, with no wire-format modification.
- Checked exception delegation at
  `apps/core/src/tuntun_core/services/identity/runtime.py:263`, the async transaction
  boundary at `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py:345`
  and line 433, and unfinished-transaction rollback at
  `apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py:138`. Audit failure
  escapes the service before commit and reaches cleanup of the same transaction.

## Findings

### Critical

None.

### Important

None.

### Minor

1. `.superpowers/sdd/profile-persona-version-root-verification.md:14`: the inherited
   LangGraph `allowed_objects` pending-deprecation warning remains. Retain the
   existing tracked cleanup outside this prerequisite; do not suppress it to
   improve this report. It is unrelated to label/version coherence and does not
   block acceptance. No additional Minor implementation recommendation emerged.

## Verification limits and acceptance boundary

No duplicate test suite was run for this review; no concrete unresolved behavior
required another diagnostic after source inspection and the controller's frozen-v2
matrix. Test execution, chronological RED evidence, complete dirty-file/index
preservation and absence of external actions are supported by the supplied reports,
not independently reconstructed here. HEAD and the seven current file hashes were
independently checked as described above. The only review write is this report.

The tests use synthetic local fixtures. They establish the bounded transaction and
downstream compatibility contracts, not physical or deployed-system acceptance.
Historical inconsistent rows remain fail-closed. Revocation/deletion visibility,
tombstone retention and recovery remain unchanged and outside this repair. Owner
reads and remaining project gates must continue separately; none is satisfied by
this prerequisite's approval alone.
