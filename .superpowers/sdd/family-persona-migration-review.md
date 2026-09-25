# Persona migration: independent spec and quality review

## Verdict

No blocking findings. The complete replacement in `family-persona-migration-delta.md` satisfies Task 2 of `family-nonfamily-migration-plan.md` at source-review level: it retains all nine existing cases and their substantive assertions while moving their operations into the existing accepted `lockout_case[identity_base]` lifetime. It neither substitutes recovery denials for the tested outcomes nor manufactures recovery eligibility.

This is a source-only verdict, not an import, type-check, formatting, collection, native-test, or full-suite success claim. ROOT retains all execution responsibility and the existing accepted-custody constraints.

## Reviewed evidence and application status

Read the complete proposal and the original target module before application; compared the proposed helpers and test bodies against those original semantics. Checked the actual `ProfileService`, `InstallationOwnedMutationScope`, consent repository, audit adapter, `FakeClock`, and accepted fixture/helper APIs.

During the final source checks, ROOT's concurrent application became visible in `tests/integration/storage/test_profile_persona_version_coherence.py`. A read-only extraction of the proposal's single Python block piped into `diff -u` against the current target produced no differences. This establishes exact text agreement at that observation, before any subsequent formatter/import adjustments. No Python, import, runtime, native, or Git command was run for this review; only source reads and this Markdown edit were performed.

## Specification preservation

| Cases | Preserved predicate |
| --- | --- |
| Replace then clear, one case | Both real successful writes advance the version exactly once, reseal the label, exclude its plaintext bytes, decrypt to `Asha 花 🌻` under the new version, and reject the old-version associated data. Encrypted traits exclude serialized plaintext, genuinely decrypt to the supplied traits, and are then cleared. Whole persisted profiles equal the returned results. |
| Corrupt and swapped labels, two cases | The same corrupt bytes and ciphertext sealed for the other subject raise `PermissionError` with `encrypted_display_label_invalid`; the entire persisted profile remains unchanged. |
| Stale, authority, household, inactive, replacement-consent rejection, five cases | Original exception classes and exact reasons are retained. The label-open probe must remain untouched (`opens == 0`) and the full persisted profile equals the original row. |
| Audit failure, one case | The seeded traits actually decrypt; time moves past the original update time; the actual audit append route raises the same synthetic error. Label ciphertext, traits ciphertext, version, timestamp, and whole-profile equality prove rollback. |

The positive case retains locally HMAC-signed grant and revocation receipts with the original field ordering and latest-receipt replacement expectation. `FakeClock.advance(timedelta(microseconds=1))` preserves the original revocation ordering. The real consent service still raises `ConsentDenied("current_consent_required")` after revocation, and clearing traits still succeeds. The rollback case separately advances by one second. Neither predicate is replaced by a family-guard error.

The fixed subject IDs and Unicode label remain unchanged. Replacing the old synthetic household ID with the accepted base household is consistently applied to rows, command bindings, receipt signatures, and encryption associated data; the swapped-label case still changes the subject, not the household accidentally.

## Ownership and lifecycle quality

The runtime wrapper borrows existing objects only: `base.services.profiles`, `base.services.consents`, their exact shared `InstallationOwnedMutationScope`, `base.factory`, keys, crypto, clock, household, owner, and custody. Exact factory checks and scope identity assertions make an accidentally rebuilt composition observable.

Repository seeds, reads, receipt appends, and explicit consent reads use `owner_original` inside `_canonical_await`; the SQL invariants use `_canonical_sql` inside the same tracked-worker mechanism. Persona writes instead use the real scope's `open()` inside that tracked coroutine. This distinction is necessary: `update_persona_traits_in_uow` checks that `require_active_uow()` is the supplied original. The production scope acquires the accepted installation authority, binds the exact factory original and current task, activates the mutation scope, and owns its termination. A bare original would not satisfy that contract.

Successful writes commit before leaving their scope. Exception paths leave cleanup and rollback to that same scope; subsequent persisted-row reads occur only after the tracked worker has settled. Read helpers explicitly roll back. `_canonical_await` retains its existing worker settlement/release checks, and the outer `lockout_case` remains responsible for `_close_fixture` and native/factory cleanup. No second engine, factory, scope, facade registration, authority, fixture lifetime, or manual close is introduced.

The temporary class-level guard probe is denial-only: every invocation records the attempt and raises `AssertionError`; no test expects that error. Before/after queries require zero recovery runs, zero recovery qualifications, and the unchanged current owner at generation one. This can detect an unintended family-entry dependency; it is not qualification evidence or a positive authorization mock.

## Authorization meaning and scope limits

Direct `AuthContext` values remain explicit synthetic service-test inputs, and locally signed receipt seeds remain repository fixtures. The accepted base's credential row and ownership reconciliation provide its established fixture fence; they are not a native/WebAuthn issuance ceremony or a qualified fresh grant. This migration makes no contrary claim and never invokes profile creation or enrollment.

The existing production persona mutation, crypto, consent, audit, repository, ownership, and cleanup implementations are exercised unchanged by the proposed tests. No production or accepted-fixture change is requested. The case matrix is unchanged at nine. ROOT's bounded accepted-harness execution and later applied-source/statics review remain necessary before reporting the migration verified.
