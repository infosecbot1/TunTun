# Required identity-builder caller migration

ROOT latestupdate2026-09-25: acceptedidentity_base and firsteight-purposeconsent
caller are now applied/verified. Inventory783e21:62fullcalls across27files includes
1acceptedfixture, so61fullcalls+1services-only remain, plus in-memoryfamilypositive
consumers. family-accepted-base-root-verification.md records final3 (1migrated+
2inheritedcontrols), not fullfile/fullsuite success.44auth-only adaptations below
remain applied. Historical inventory follows.

ROOT application update2026-09-25: the44auth-only substitutions below are now
applied and source-reviewed. A genuine narrow-constructor unit passes; those
legacy native fixtures were not run or newly authorized. Fresh inventory97084c
has63full-builder calls across27files:1accepted fixture+62remaining calls, plus
1directservices-builder caller. In-memory family-positive consumers are separate.
The tables and original counts below preserve the pre-migration source snapshot.
See family-writers-root-verification.md for380distinct scoped checks and limits.

2026-09-25. Read-only source classification; Markdown is the only edit. No Python,
imports, native execution, tests, Git, network, installed state, or credentials.
ROOT's ongoing Python edits are preserved. Line anchors describe the source at
inspection and will move as ROOT applies patches.

## Count correction and decision

There are 107 textual full-builder calls across 29 files, including the now
adapted call in `tests/owner_lockout_support.py`. Therefore the remaining work is
106 full-builder callsites plus the direct services-builder call in
`tests/integration/identity/test_subject_revocation_handlers.py:1672`, not 107
unadapted full-builder calls. A callsite count is not a test count: several are
shared fixtures/helpers and one helper can affect many tests.

The smallest safe migration has two different operations:

1. Remove unnecessary *whole identity builder* calls from tests whose actual
   dependency is the real `LocalAuthenticationService`. This removes 44 current
   missing-authority callsites without composing a family writer or guard.
2. Convert actual identity/action production composition to the already accepted
   issued-install fixture lifecycle, passing its exact factory-bound authority
   before the first original. Genuine family-positive entry tests additionally
   use the real replacement/login/DPoP qualification and fresh bound grants.

Do not add a default authority, optional guard, rejecting/allowing replacement
guard, factory-to-layout registry, environment override, or guessed home path to
the shared production identity builder. Do not attach the issued layout to a
different legacy test engine. The conversion below does not authorize execution
of the old ad hoc native helpers.

## All 29 files, grouped by real dependency

Paths are relative to `tests/`. Counts refer to full-builder calls only.

### Already accepted (1 call)

| File | Calls | Actual seam and disposition |
| --- | ---: | --- |
| `owner_lockout_support.py` | 1 | `lockout_case(issued_install, monkeypatch, request)`; already passes exact early offline authority and registers facade before any original. Reuse this ownership lifetime. |

### Narrow real authentication consumers (45 calls, 44 removable builder dependencies)

| File | Calls | Actual seam and disposition |
| --- | ---: | --- |
| `integration/identity/test_local_authentication.py` | 41 | 40 calls use only `.identity_services.authentication`, including `_start_confirmed_timer_challenge`, the two-instance KDF test, and `_lockout_local_grant_runtime`. Replace those expressions with the narrow real-auth constructor below. Keep the one full container at `test_subject_revocation_closes_local_auth_authorities` (~3810) for accepted-base conversion because it uses subject revocation composition. |
| `security/test_recovery.py` | 2 | `_services` (~191) and `test_owner_passkey_step_up_reader_rejects_recovery_grant_before_binding_parse` (~996) only obtain authentication from the full builder. `_services` already builds real presence/recovery separately. Use narrow real auth; do not register family services. Native `auth_database`/`migrated_sqlcipher_database` execution still needs accepted custody conversion. |
| `integration/actions/test_action_repository.py` | 2 | `_claim_factory_with_authority` (~617) and recovery-assurance rejection (~1025) only obtain real authentication before registering action/receipt/claim facades. Use narrow auth before existing action registrations. These are claim/repository authority tests, not identity enrollment tests. |

The two full-builder calls in the KDF concurrency test (~2935/2943) use distinct
`uow_factory` and `uow_factory_peer` objects over the same engine. Preserve both
factories and both authentication instances when replacing those two expressions;
the test exercises process-wide KDF admission across instances. The earlier
same-factory/duplicate-registration characterization was incorrect.

### Guest-only service consumers (1 call)

| File | Calls | Actual seam and disposition |
| --- | ---: | --- |
| `integration/identity/test_profile_consent_migration.py` | 1 | `_build_sql_identity_container` (~239) is reused by guest disclosure/challenge/accept/revoke/cloud-consent and consent-evidence tests. Searches of its service consumers found guest APIs, not family profile creation or enrollment. Prefer an explicit narrow guest-service fixture if its current assertions do not require `Task1IdentityContainer`; otherwise move this one helper to the accepted base. Migration/schema-only tests that never call this helper stay schema tests. |

### Actual legacy family enrollment positives, mixed with reader tests (17 calls)

| File | Calls | Actual seam and disposition |
| --- | ---: | --- |
| `integration/identity/test_enrollment_sql.py` | 11 | Tests begin real enrollment requests and then capture/calibrate/complete or test rejected template/state transitions. `_seed_child_face_consent`, `_enrollment_request`, `_owner_passkey_auth` are the shared inputs. Most later negative tests first rely on a successful request. Convert the initial request to the qualified fixture and real fresh grant; retain each test's distinct later rejection. The reopened-factory test needs accepted reopen ownership, not a new unobserved factory. |
| `integration/storage/test_enrolled_face_templates.py` | 4 | `_enrolled_child` (~70) drives real request/capture/calibrate/complete and feeds many reader tests; migrate this helper first. `test_approved_adult_template_survives_enrollment_ceremony_expiry` (~900) also has a real enrolled start. Builder/registration (~779) and 64/65 reader limit (~849) have different aims and must not be described as qualified family acceptance solely because they obtain a container. |
| `integration/storage/test_owner_metadata_views.py` | 2 | Persona replace/clear (~588) is a nonfamily update. `test_real_child_approvals_keep_independent_schedules_then_real_expiry` (~633) requests and completes two actual enrollments via the real writer and needs qualification/fresh grants twice. Common `runtime` fixture (~60) currently yields an unissued `migrated_database` factory/seeded session; compose identity early there instead of rebuilding it after reader use. |

These positives cannot be preserved by passing a new keyword while retaining a
fabricated `_owner_passkey_auth` as the claimed production ceremony. Use the
accepted `qualified_family`/bound-grant producer in
`owner-lockout-family-grants-tests-delta.md`; adapt command IDs to its actual
household, current owner, child/adult target, and current consent. Never relabel
its offline qualification as installed provenance. A downstream template test
may keep deliberately malformed template data after the genuine request succeeds.

### Nonfamily consent/persona service consumers (8 calls)

| File | Calls | Actual seam and disposition |
| --- | ---: | --- |
| `integration/storage/test_child_trial_consent.py` | 3 | Real `consents.grant`/replace/revoke/current-read tests (~409, 521, 577), including all eight purposes. These mutate consent for already seeded children; they are not new-profile/enrollment entry tests. Use accepted base identity services, keep purpose-specific consent assertions. Raw schema migration tests elsewhere in this file do not need identity composition. |
| `integration/storage/test_family_consent_release_runtime.py` | 3 | `_grant_trial_receipts`, `_replace_or_revoke_trial_receipt`, `_assert_expiry_boundary_with_real_service` each recreate identity around a database. Refactor them to accept one base's existing `services.consents`, keys, clock, and factory. Two-household verifier cases remain two-household consent cases, not two fake installation owners. |
| `integration/storage/test_owner_consent_views.py` | 1 | `_service(rt)` returns just `.identity_services.consents`. Have its runtime build identity once before any original and expose this exact service; calling the new builder later may hit closed registration. |
| `integration/storage/test_profile_persona_version_coherence.py` | 1 | `_runtime` (~146) obtains profiles/consents for existing-profile persona updates and label-version coherence. Use accepted base; no requirement to manufacture a family qualification for a persona-only test. |

The new installation-owned mutation scope is shared by these production services.
Although these APIs are not newly gated family entry, keeping the full production
builder means their write scopes still need a legitimate installation lifetime.

### Builder/revocation composition assertions (10 calls plus the services-only call)

| File | Calls | Actual seam and disposition |
| --- | ---: | --- |
| `identity_support.py` | 2 | `task1_identity_container` (~4880) and `absent_search_identity_container` (~4897). Both currently create plain SQLite `container.sqlite3`/`absent-search.sqlite3` and partial schema. Replace those two fixtures' composition inputs using accepted base phases; do not globally change the independent in-memory `identity_env` or unrelated `_runtime_from_engine` revocation harness. |
| `integration/identity/test_subject_revocation_handlers.py` | 8 | Mixed true composition/absence assertions, transactional revocation, real biometric consent revocation, and controlled-search cancellation. Includes missing facades (~1600), nonboolean action state (~1620), stale action placeholder (~1653), required facades (~1695), fail-closed grant (~1752). Keep each original predicate under test. Add an accepted *pre-composition* boundary for construction-negative tests; passing a sentinel authority merely to reach earlier validation is not a general migration. Direct `build_task1_identity_services_container` (~1672) needs a genuine authority and a factory without provider accounting; preserve that no-provider-worker assertion. |

Do not replace every expected error with `owner_lockout_current_qualification_required`.
That would lose the original readiness/absence/transactional rollback coverage.
Construction-negative tests need preparation before the one builder invocation;
an already-built `lockout_case` cannot simply be built a second time.

### Production action/owner/lifecycle integrations (25 calls)

| File | Calls | Actual seam and disposition |
| --- | ---: | --- |
| `integration/actions/test_external_execution.py` | 1 | `_build_environment` (~535); uses `head_sqlcipher_engine` (~424) and real action-memory composition. Convert environment to accepted production-action base; retain external effect release/replay assertions. |
| `integration/storage/test_owner_approval_evidence_producers.py` | 1 | `production(head_sqlcipher_engine)` (~76) imports the preceding engine fixture and composes full action memory. Convert this shared fixture alongside `_build_environment`; later claim/history evidence cases benefit together. |
| `integration/memory/test_child_memory_proposal_authority.py` | 1 | Parametrized `child_runtime` (~99), custom native DB and real full action-memory services; child consent is seeded/updated, not created by the family writer. Accepted base must compose action memory before first original and preserve the child audience/guardian assertions. |
| `integration/storage/test_owner_memory_mutations.py` | 1 | `_owner_memory_runtime` (~164) composes action memory, grants child-memory consent, installs lifecycle provider and owner runtime. Same accepted production-action base; no family qualification claim for memory-only mutations. |
| `integration/storage/test_owner_profile_mutations.py` | 1 | Real owner profile lifecycle HTTP test (~168), action memory/lifecycle provider/owner sessions. Name does not imply profile-create: current path exercises lifecycle owner mutations. Keep its actual HTTP and session assertions on accepted base. |
| `integration/storage/test_owner_profile_results.py` | 1 | `exported(migrated_database)` (~157), export result fixture. Shares lifecycle/owner mutation composition; move the fixture, not each export-result assertion. |
| `integration/storage/test_owner_read_runtime.py` | 1 | Real owner read/runtime HTTP route test (~344), action memory and lifecycle exports/deletion setup. Use accepted base and retain mutation-vs-read no-write observations. |
| `integration/test_owner_provider_budget_http.py` | 1 | Authenticated budget reads (~177) build action memory and owner runtime. Move existing production composition to accepted base; keep budget evidence and revocation visibility assertions. |
| `integration/storage/test_production_owner_passkeys.py` | 1 | Subject revocation closing WebAuthn credentials/challenges/proofs (~963) composes action runtime. The remaining passkey tests need not acquire a family builder dependency merely because this one does. |
| `integration/storage/test_owner_recovery_runtime.py` | 2 | `recovery_runtime` (~201) and explicit no-native-side-effect composition test (~229). The former can consume accepted base services; preserve the latter's before-entry assertions by composing at accepted pre-composition boundary. No recovered-family qualification is established by these old recovery tests alone. |
| `integration/data_lifecycle/test_profile_search_transaction.py` | 1 | `_profile_case` (~191), imports storage `migrated_database`, couples profile deletion/revocation and search accounting. Convert its shared context manager. |
| `integration/data_lifecycle/test_export_delete.py` | 10 | `_sql_profile_deletion_service` (~1824), `_profile_closure_scenario` (~2222), export restart (~3091/3170), pending-deadline (~5765), self-delete (~6275), crash/restart (~6457/6591), expired replay (~6690/6805). Shared `_LifecycleDatabase`/`lifecycle_database` (~312). Native restart scenarios need the accepted sequential close/reopen extension described below; not arbitrary second factories. |
| `integration/faults/state_boundary_support.py` | 1 | `_BoundarySqlcipherRuntime.stage_action_proposal_once` (~799) creates new identity/action composition around the boundary engine. This stages a timer proposal, not enrollment. Preserve actual subprocess/crash ownership separately; current custom engine/subprocess helpers are not accepted native execution under this task. |
| `fixtures/search_answer_path.py` | 1 | `_answer_dependencies(database, clock, catalog, evidence, invoke=...)` (~198) receives an already-owned database factory, installs identity facades, builds identity, and then seeds an adult/search consent. Must compose identity before first original on its own accepted database lifecycle or remove irrelevant whole-builder dependency by extracting exact needed real services. Do not attach another fixture's layout to this factory or mix independent cleanup owners. |
| `security/test_persisted_suppression_receipts.py` | 1 | `_executed_production_suppression_database` (~134) makes a custom native database, identity, action memory, and real suppression action. Convert this helper to accepted production-action base; keep suppression receipt provenance/effect semantics distinct from family qualification. |

## Exact narrow-auth seam (44 callsites)

The following complete helper uses only the constructor already used by the
production builder. Suggested location: `tests/identity_support.py`, next to
`build_test_task1_accounting_factory`. It allocates no engine, factory, original,
mutation scope, writer, guard, installed authority, or facade. This is direct
composition of the actual service under test, not an alternate identity builder.
Imports shown are the needed types; deduplicate existing imports on application.

```python
from typing import cast

from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionParameterBindingVerifier,
)
from tuntun_core.services.auth.local import ClockPort, LocalAuthenticationService
from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWorkFactory


def build_test_local_authentication(
    factory: AsyncUnitOfWorkFactory,
    clock: ClockPort,
    keys: Task1IdentityKeyBundle,
) -> LocalAuthenticationService:
    authentication = LocalAuthenticationService(
        cast(IdentityUnitOfWorkFactory, factory),
        clock,
        ActionBindingVerifier(),
        ActionParameterBindingVerifier(
            keys.action_parameters.root_key,
            key_id=keys.action_parameters.key_id,
        ),
        secret_root=keys.receipt.root_key,
        secret_key_id=keys.receipt.key_id,
        binding_root=keys.action_parameters.root_key,
        binding_key_id=keys.action_parameters.key_id,
    )
    authentication.require_uow_factory(factory)
    return authentication
```

Each of the 44 selected expressions becomes
`build_test_local_authentication(the_existing_factory, clock, keys)`. Keep the
existing raw factory/repository setup and the existing two-factory/auth-instance test;
do not mechanically replace the one revocation-container variable. Do not infer
permission to execute `_lockout_local_grant_runtime`: it creates a custom native
`identity.db` and only partial schema, even though it already uses custody hooks.
It is not `issued_install` and remains outside the accepted native route.

## Minimal shared accepted fixture adaptation

The useful seam is **inside the existing `lockout_case` owner lifetime**, before
its current first `owner_original`, not a helper that accepts any engine and
guesses an authority. Extend or extract the existing fixture without changing its
`new_owner_custody` → `_prepare`/`_dispatch` → observed engine/factory →
`close_owner_custody` boundaries. Keep one owner and one exact factory per active
fixture lifetime.

Concrete initial extension:

1. Retain the full `identity` result instead of immediately discarding it for
   `.identity_services`. Expose `identity`, `services`, `keys`, `clock`,
   `budget_guard`, `scope_authority`, `issued_install`, and existing custody via
   an explicit base-fixture view. These are existing objects, not new producers.
2. Add an explicit `identity_base` phase that runs the existing owner seed,
   canonical credential insertion, and `InstallationOwnershipReconciler` to the
   genuine `enrolled` fence, then yields before legacy PIN/recovery grants,
   old-action setup, reservation/candidate construction, or lockout replacement.
   This is enough for nonfamily identity consumers and full-builder wiring; do
   not call it recovery-qualified.
3. Select the composition **before first original**. Identity-only base omits
   `_compose_action_surfaces`. A distinct explicit `identity_action_memory_base`
   invokes `build_sqlcipher_action_memory_runtime` once with the just-built
   identity services, same factory/clock/keys, and real test budget evidence.
   It must replace, not run after, `_compose_action_surfaces`, because the two
   compositions register overlapping action/receipt/claim facade names.
4. Parameterized construction-negative tests need a pre-composition extraction
   of that same accepted lifetime: expose uncalled factory, exact authority,
   issued layout, keys, and clock after observed factory creation, before
   installing/composing the chosen facades. The test makes its one intended
   builder call, then teardown remains owned by the extracted fixture. A
   services-only phase must use `build_task1_sqlcipher_uow_factory` rather than
   accounting-facade installation and assert that `provider_calls` stays absent.
5. Actual family entry keeps the existing `reservation_inputs` phase and real
   `qualified_family` helper. It already exposes services, action surface,
   prepared display cipher, owner authority, real replacement key/login, and
   proof producers. Reuse its local identity provider and exact coordinator
   scope; do not rebuild action memory on the already-used factory.

A future extraction may return those explicit views from one common context
manager, but a global autouse override of every `migrated_database` fixture is
not a safe shortcut. Old fixtures seed new household/owner IDs and SQL schemas;
tests must consume the base's existing closed owner identity instead of replacing
the fixture's installation owner under a current signed scope.

### Reopen/crash cases require a second deliberate seam

For `test_enrollment_sql`'s reopen test and the three paired restart paths in
`test_export_delete`, first migrate the single-lifetime path. Then extract a
sequential reopen operation in the accepted custody fixture which proves all
originals and native handles for the old factory are released, retains the same
issued layout/database and signed installation records, observes the replacement
engine/factory, creates a new `ClosedEnrollmentAuthority` for that exact new
factory, and registers all facades before its first original. The authority from
the old factory cannot be reused. Do not replace restart with same-object reuse;
that loses the behavior being tested. No such helper is implemented or executed
by this document.

## Migration order and completion evidence

1. **Source-only narrow-auth changes first:** 44 builder dependencies disappear.
   Verify the remaining full-container auth revocation test still has its real
   subject cascade. This is the largest independent reduction and requires no
   family authorization workaround.
2. **Establish accepted base/pre-composition phases:** migrate the two
   `identity_support` container fixtures, the services-only composition test,
   and explicit builder/registration tests. Preserve no-provider-workers,
   missing-facade, stale-capability, duplicate/late-registration behavior.
3. **Convert the actual family entry seam:** `test_enrollment_sql` initial
   requests, `_enrolled_child`, the adult enrollment, and the two metadata
   enrollments. Use the already accepted genuine qualification/fresh grant
   helper; then restore capture/template/expiry assertions case by case.
4. **Convert shared consent/persona consumers:** one service per accepted base,
   especially `_service(rt)` and the three family-consent helper functions.
   Avoid late reconstruction after a reader already allocated an original.
5. **Convert production action base consumers:** `_build_environment` and
   `production` first, then child/owner memory, owner HTTP/read/results/budget,
   passkey revocation, suppression, and profile/search lifecycle contexts. Full
   action-memory facade registration must precede first original.
6. **Reopen/crash/search cleanup lifetimes last:** preserve the exact ownership
   and durable-result semantics of each specialized fixture. The existing
   `answer_fixture` has its own body-release/worker cleanup owner; it must be
   integrated deliberately rather than borrowing `lockout_case`'s layout while
   retaining its unrelated factory.

Completion requires every remaining production identity-builder caller either
receive its exact accepted authority or be replaced by an explicit smaller real
service composition whose test does not exercise family writers. Every legacy
positive family request needs actual current qualification; existing synthetic
auth contexts cannot stand in for that evidence. Run only tests converted to the
accepted genuine issued-install/custody native path; a file merely having zero
missing keyword arguments does not make its ad hoc native fixture acceptable.

## Source facts that prevent a mechanical migration

- `tests/identity_support.py:3844::_sqlite_engine` uses `sqlite+pysqlite`; its
  `migrated_sqlcipher_engine` name does not mean a genuine SQLCipher installation.
  `_apply_identity_migration` applies selected migrations and only
  `0026.upgrade_identity_retirement_columns`, not the installed lifecycle.
- `tests/integration/storage/conftest.py::migrated_database` creates
  `private/foundation.db`, runs Alembic, then manually disposes/unlinks. It has no
  issued installation records or accepted owner custody.
- `test_external_execution.py::head_sqlcipher_engine`,
  `test_child_memory_proposal_authority.py::child_runtime`,
  `test_export_delete.py::lifecycle_database`, and suppression/security helpers
  have separate engine/path/teardown ownership. None can acquire trusted layout
  provenance merely by receiving the new required keyword.
- The production `build_sqlcipher_action_memory_runtime` now explicitly requires
  the exposed exact `InstallationOwnedMutationScope`. A fake identity bundle or
  old plain scope will fail even if identity-builder calls are superficially
  fixed.
- No file above is identified as a new-profile-create positive just by its name.
  The observed positive direct family entries in these callsites are the
  enrollment paths identified above; new profile acceptance is covered by the
  genuine companion profile test proposal and separately inventoried direct
  writer/in-memory callers.
