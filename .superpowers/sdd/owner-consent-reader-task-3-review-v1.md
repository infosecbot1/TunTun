# Task 3 review v1

## Spec Compliance

- ✅ Spec compliant. The frozen Task 3 diff implements the required real reader, same-UoW current-owner checks, canonical scoped profile/receipt assessment, fixed observation time, post-await publication time, earliest-boundary rejection, explicit rollback, guarded nested route reconstruction, and same-instance runtime composition (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_consent_views.py:85`, `:205`, `:244`; `apps/core/src/tuntun_core/api/owner_reads.py:326`; `apps/core/src/tuntun_core/bootstrap/owner_mutations.py:109`).
- ✅ Scope preserved: only the consent reader replaces an unavailable port; the eleven unrelated unavailable ports remain unavailable (`apps/core/src/tuntun_core/bootstrap/owner_read_views.py:95`; `tests/unit/api/test_owner_read_composition.py:346`). No new authority, transport, capability, signing runtime, or mutation path appears in the frozen diff.
- ⚠️ This is an offline task-scoped gate. Installed acceptance, browser/VoiceOver evidence, full Phase 1 acceptance, and whole-candidate regression are outside this diff; the implementation report explicitly keeps those limits (`.superpowers/sdd/owner-consent-reader-task-3-report.md:187`). Root supplied verification of all nine frozen source hashes; no Git commands or suites were repeated.

## Strengths

- The real service receives the same UoW and observation instant for all purposes. It authenticates latest receipts without current-pointer authority or older-grant fallback, and one corrupt purpose aborts the whole result (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_consent_views.py:211`; `tests/integration/storage/test_owner_consent_views.py:339`, `:459`, `:564`).
- Both authority checks occur under the existing transaction; publication time is sampled after the terminal authority await, with explicit backward-time, session-window, and earliest consent-boundary rejection (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_consent_views.py:244`; `tests/integration/storage/test_owner_consent_views.py:499`, `:529`).
- The projection has only closed purpose/state copy and truthful receipt dates. It never opens profile labels or calls private body repositories; the signed-fixture tests cover all six states, grant/revocation forms of changed guardian authority, and every child purpose (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_consent_views.py:30`, `:161`; `tests/integration/storage/test_owner_consent_views.py:250`, `:325`).
- The route validates exact outer/nested types, tuple shape, complete field sets, requested UUID, strict reconstructed DTOs, and equality within one guarded conversion, then independently revalidates owner authority. The malformed-instance matrix verifies a closed no-store 503, and expired route authority retains 401 (`apps/core/src/tuntun_core/api/owner_reads.py:326`; `tests/integration/api/test_owner_app_composition.py:1512`, `:1654`).
- Runtime assertions prove canonical service object identity and real authenticated HTTP seven/eight-row missing results, rollback events, and rejection of the invalid legacy receipt (`tests/integration/storage/test_owner_read_runtime.py:602`, `:651`). Composition rejects an invalid concrete consent dependency before composing sources (`apps/core/src/tuntun_core/bootstrap/owner_mutations.py:83`; `tests/unit/api/test_owner_read_composition.py:183`).

## Issues

### Critical (Must Fix)

- None.

### Important (Should Fix)

- None.

### Minor (Nice to Have)

- `tests/integration/storage/test_owner_consent_views.py:308`: the SQL-text assertion excluding `encrypted_display_label` does not establish that label ciphertext was not fetched: the required canonical profile repository uses `SELECT * FROM subjects` (`apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py:639`). The separate decryption trap correctly proves that labels are not opened. Keep evidence phrased as no label decryption/no memory or biometric body access; remove this column-name assertion or explicitly document its limited meaning. This does not violate the spec, which requires the canonical profile repository and prohibits label decryption.
- `.superpowers/sdd/owner-consent-reader-task-3-report.md:143`: reported covering tests retain one inherited LangGraph pending-deprecation warning, and strict typing reports an unused LocalAuthentication configuration section at `:157`. These are acknowledged baseline noise, not newly introduced defects, but the output is not pristine. Track dependency/config cleanup separately without suppressing the warnings in this task.

## Focused checks outside the frozen diff

- Named risk — assessment receipt substitution or lost household scope: inspected `apps/core/src/tuntun_core/services/identity/consent.py:590` and `:669`; the canonical assessment validates the exact subject, applicable purpose, active status, receipt subject/household/purpose, HMAC, and current guardian/adult self authority. This supports the reader's reliance on the approved Task 1 interface.
- Named risk — nested reconstruction accepting invalid state/date/duplicate combinations: inspected `apps/core/src/tuntun_core/api/profile_consent_dtos.py:230` and `:278`; the approved Task 2 validators enforce closed date relations, unique purposes, and max eight entries when the route rebuilds the dumped payload.
- Named risk — lock release or transaction substitution during awaited assessment: inspected `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py:302`, `:405`, `:433`, and `apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py:57`; the existing UoW holds its transaction lock and BEGIN IMMEDIATE transaction across repository work, then explicitly rolls back and closes.
- Named risk — canonical scoped lookup accessing private content: inspected `apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py:639` and `:651`; scoped lookup verifies the household after reading the canonical profile, and neither getter decrypts labels. The SELECT-star evidence limitation is recorded above.
- Named risk — owner check refreshing session or bypassing WebAuthn provenance: inspected `apps/core/src/tuntun_core/services/auth/owner_passkeys.py:360` and `apps/core/src/tuntun_core/api/owner_auth.py:376`; same-UoW authority delegates to the current session and WebAuthn authority checks, while route revalidation retains the existing authentication failure behavior.
- Named risk — HTTP evidence relying on fake auth/readers: the runtime hunk omits authentication setup, so inspected only its unchanged setup at `tests/integration/storage/test_owner_read_runtime.py:521`; it creates an actual P256 proof key, performs passkey options/verification against the ASGI app, and signs each GET with the resulting token and rotating nonce. No changed function was reread in full.
- Read the frozen diff once in consecutive ranges. No tests were rerun: the reported 317-test covering run, focused runtime/route/reader results, Ruff/format, and strict source typing already address the reviewed behavior (`.superpowers/sdd/owner-consent-reader-task-3-report.md:115`). No source, Git, installed state, or external system was mutated; only this review report was written.

## Assessment

**Task quality: Approved.**

The reader and route preserve fail-closed authority and receipt provenance while enabling only the requested consent projection. The signed SQL fixtures and real P256/ASGI coverage support approval; the two minor evidence/output observations do not block this task.
