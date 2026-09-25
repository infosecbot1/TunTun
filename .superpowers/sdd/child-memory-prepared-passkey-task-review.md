# Task 3 prepared guardian/P256 review

## Spec Compliance

- ✅ Spec compliant within the nine-file incremental package. The real internal issuer generates 32 random bytes, persists purpose-separated keyed token/scope commitments, bounds lifetime, and prunes expired mappings (`apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py:94`, `:112`, `:133`). Issuance and resolution require current owner authority plus the current child/guardian/original consent and captured generations before pending-body access (`:205`, `:271`).
- ✅ The mapper creates distinct action/result identities, keeps the child as the target and guardian as the action actor, issues genuine admin provenance, and invokes the shared complete canonical decision helper (`apps/core/src/tuntun_core/api/memory_action_mapper.py:127`, `:153`, `:177`, `:196`). The actual ceremony test checks these identities and the persisted passkey-bound grant (`tests/integration/storage/test_owner_memory_mutations.py:355`).
- ✅ Full typed content, review metadata, and opaque handle are returned without adding authority metadata to the review schema (`apps/core/src/tuntun_core/api/memory_review.py:12`). Fresh retries reload the frozen action and regenerate the review through current locator authority and exact parameter comparison (`apps/core/src/tuntun_core/api/mutations.py:634`; `apps/core/src/tuntun_core/api/memory_action_mapper.py:210`). The six-kind test verifies untruncated content and actual approved persistence (`tests/integration/storage/test_owner_memory_mutations.py:830`).
- ✅ Exact-type dispatch preserves profile operations and their `None` review (`apps/core/src/tuntun_core/api/memory_action_mapper.py:273`, `:298`; `tests/integration/storage/test_owner_profile_mutations.py:175`). The 512-character preference edit limit and 256-character heading remain bounded (`tests/unit/api/test_memory_action_mapper.py:33`; `apps/core/src/tuntun_core/api/mutations.py:48`).
- ✅ Composition uses the existing shared consent verifier, owner authority, authentication, coordinator, UoW and provider registry; it adds no grant-consumption engine (`apps/core/src/tuntun_core/bootstrap/owner_mutations.py:127`, `:131`, `:143`; `tests/integration/storage/test_owner_memory_mutations.py:79`, `:359`). Real challenge verification, grant persistence, execution, exact replay, weaker-factor rejection and SQL-observed rollback are exercised (`tests/integration/storage/test_owner_memory_mutations.py:313`, `:355`, `:490`, `:564`).
- ⚠️ The migration/package changes, core writer and assurance-floor implementation were delegated to separate reviews and are outside this incremental package. This review does not independently certify those complete implementations. No public route, UI delivery, non-owner guardian login, live provider or physical-device acceptance is established by this internal fixture.

## Strengths

- Locator scope is authenticated separately from token lookup, and a locator never substitutes for current authority; metadata denial is observable before body access (`apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py:133`, `:205`; `tests/integration/storage/test_owner_memory_mutations.py:780`).
- Review generation reuses the same canonical decision commitment as the writer and checks fresh authority against the frozen prepared action, avoiding a separately trusted confirmation payload (`apps/core/src/tuntun_core/api/memory_action_mapper.py:196`, `:210`).
- Integration evidence covers the real P256 ceremony and database grant, then rollback after consumption and after authority insertion; it also distinguishes the previously committed WebAuthn challenge from the rolled-back action grant (`tests/integration/storage/test_owner_memory_mutations.py:313`, `:490`).
- Tests cover all six typed content variants, strict constructed-intent handling, exact receipt/generation changes, replacement deadlines and immutable prior-version evidence (`tests/integration/storage/test_owner_memory_mutations.py:609`, `:830`, `:889`; `tests/unit/api/test_memory_action_mapper.py:14`).

## Issues

### Critical

- None found in the reviewed increment.

### Important

- None found in the reviewed increment.

### Minor

- `.superpowers/sdd/child-memory-approved-path-task-3-report.md:142`: reported validation output retains a LangChain pending-deprecation warning and an unused mypy-override note. These are explicitly inherited, not a Task 3 behavior regression, but the output is not pristine. Track dependency/configuration cleanup separately; do not describe these runs as warning-free.

## Assessment

**Task quality: Approved.** The increment has a coherent locator-to-review boundary, uses existing authority and execution components, and supplies meaningful real-ceremony and transaction-failure coverage. No source fix is requested by this review.

## Checks and limits

- Reviewed the Task 3 brief, accepted-policy/Task 3 spec, implementer report, corrected real-passkey recipe, and the single `child-memory-approved-followon-prepared-passkey-v1-diff.md` package against its captured dirty baseline at unchanged HEAD `f779ee813929fdcf142d4adc681d2704c83f3a09`. The first combined tool response truncated part of the locator hunk; the omitted package segment was retrieved. No separate changed-source reread or Git command was used.
- Named risk: reused metadata helpers might omit active/current guardian or exact receipt checks. Focused inspection of `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:374`, `:429`, `:442`, `:452` confirmed those guards; no broader writer review was performed.
- Named risk: the reused assertion helper might bypass cryptographic signing. Focused inspection of `tests/integration/storage/test_production_owner_passkeys.py:1048` confirmed ECDSA P256/SHA256 signing over authenticator data and the client-data hash.
- Named risk: the rollback test's first post-consumption audit could precede decision effects. Focused inspection of `apps/core/src/tuntun_core/services/auth/local.py:659`, `apps/core/src/tuntun_core/services/actions/executor.py:894`, and decision-writer audit call locations (`apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py:383`, `:388`) found no intervening authentication-consumption audit; the local action's final coordinator audit follows provider completion.
- Named risk: adding required mapper review support or a runtime field could leave another production constructor incompatible. A focused constructor search found the owner builder at `apps/core/src/tuntun_core/bootstrap/owner_mutations.py:143`, `:167` and the updated coordinator test fixture at `tests/unit/api/test_owner_mutation_coordinator.py:206`; no second production owner constructor was found.
- No test suite was rerun. The report records 37 focused integration cases and 326 covering cases, plus lint/format/strict typing/generator checks (`.superpowers/sdd/child-memory-approved-path-task-3-report.md:105`, `:123`). Those execution results remain the implementer's evidence; this review evaluated their assertions and implementation statically. Only this review document was written.
