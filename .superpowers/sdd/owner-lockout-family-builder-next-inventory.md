# Next family builder activation inventory

2026-09-25. Bounded source-only inventory. No Python/imports, native/runtime
execution, Git, network, or source edits. This is a next-change inventory, not an
implemented or runtime-verified composition. `C/` denotes
`apps/core/src/tuntun_core/`.

## Current concrete path

`bootstrap/installed_live_cloud_production.py:651` calls
`ProductionContainer.build_guest_ptt`, which forwards to
`ProductionContainer._build_shared` in `bootstrap/container.py`. That method
creates/revalidates `ApplicationPaths`, installs ordinary identity/auth facades,
calls `build_task1_identity_container` at line 2856, and then calls
`build_sqlcipher_action_memory_runtime` at line 2866 with the returned identity
services. It is the only source call to the full identity builder found under
`apps/core/src`. `ProductionContainer.build` also forwards to this shared path.

The full identity builder at line 4628 calls the services-only builder at 4529,
which calls `_build_task1_identity_services` at 4361. The private builder creates
one plain `SqlIdentityMutationScope` and supplies it to profiles, enrollments,
consents, and both identity/enrollment coordinators. Both public builders
currently lack any release-layout or lockout-authority argument.

`bootstrap/action_memory.py:693` independently constructs a plain
`AtomicMutationScope` for its action coordinator. The existing public
`identity_services.enrollment_mutations.mutation_scope` property already exposes
the identity scope; no new runtime field or private `_scope` access is needed to
share it. Its factory must be checked against the action builder's exact raw
factory when adopted.

## Smallest coherent authority and scope change

Add a required keyword-only closed-enrollment authority dependency through both
public identity builders to the private builder; validate it against the exact
raw `AsyncUnitOfWorkFactory`. In the private builder create exactly one
`InstallationOwnedMutationScope(raw_factory, authority)` and one
`OwnerLockoutFamilyQualificationGuard(raw_factory, that_scope, runtime_clock)`.
Supply that required real guard to both changed writer constructors, and use
the same scope for the existing identity/enrollment/consent coordinators.
The existing `identity_uow_factory` is a `cast` of the raw object, not a wrapper.

The action-memory coordinator should receive that already-created scope through
the exposed enrollment-coordinator property instead of constructing another
scope. Existing external action completion stays outside its writer. Keep
`bootstrap/owner_mutations.py`'s separate plain scope unchanged: its current
owner HTTP mapper does not route family create/enrollment.

No `ReleaseLayout` is currently available as a variable in the shared production
builder or `_InstalledAccess`. The installed access object has validated
`paths.root`, `paths.data`, and `paths.database`, not a release-layout instance.
The existing trusted layout constructor is
`deploy/lifecycle.py:291::ReleaseLayout.for_home(owner_home())`; `owner_home`
derives the account home from `pwd.getpwuid(os.getuid())`, not a request payload.
It fixes the database at `Library/Application Support/Tuntun/data/tuntun.db`.

At the installed composition boundary, construct that layout, check its root/data
against the already-selected production application paths, and create the real
`ClosedEnrollmentAuthority(layout, raw_factory,
execution_provenance="installed_intact")`. Forward that authority through the
required builder dependency. Do not add a user/configurable provenance switch.
Construction itself requires no installed-state or Keychain read; those remain
in the guard's held-lease authentication path. No route/onboarding activation is
needed for this internal composition.

Do not infer the database path from `factory._engine.url`: the real SQLCipher
engine uses the URL `sqlite://` and a creator closure, so that URL does not expose
the opened database path. Use the trusted composition's actual paths/layout.

## Missing production facade and dependency order

Current production does **not** install `owner_lockout`. Both
`build_task1_sqlcipher_uow_factory` and
`install_task1_sqlcipher_repository_facades` call
`owner_auth_repository_facades()` without its integrity dependencies. That call
registers only sessions/prepared mutations/WebAuthn repositories.

`adapters/sqlcipher/owner_auth_repositories.py:56` requires all three lockout
dependencies together before including the `owner_lockout` facade:

- `OwnerLockoutRecordAuthenticator(PrivateCommitmentService(keys.action_parameters))`;
- `OwnerLockoutChallengeVerifier` using the same action-parameter root/key ID;
- `OwnerLockoutFactorVerifier` using the exact constructed
  `LocalAuthenticationService`, a real `LocalPresenceKeychainAuthority` with
  receipt root/key ID, `AuditLedger` with audit-chain root/key ID and runtime
  clock, plus audit-payload root/key ID. Call its existing
  `require_uow_factory(raw_factory)` check.

The factor verifier depends on authentication, so the earliest simple
registration point is inside the private identity builder after it constructs
authentication and before it returns any services. Scope/guard construction can
precede registration because neither allocates an original. Register **only**
the returned mapping's `owner_lockout` entry: the ordinary auth entries already
exist, and `register_repository_facades` rejects duplicate names. It also rejects
registration after the first factory call, so delaying this until writer use
is invalid. A reader-only fake or partially configured repository is unnecessary.

`Task1CapabilityStage.from_uow_factory` inspects the engine synchronously but
does not call the async factory; this existing inspection is not a new original
allocation and does not close factory facade registration. This inventory does
not propose changing that pre-existing startup behavior.

## Genuine isolated fixture adjustment

`tests/owner_lockout_support.py:1951` currently builds identity services first,
then creates the authenticator/factor verifier and registers `owner_lockout`
before its first `owner_original`. It creates the real offline authority only
later at line 2015, after ownership reconciliation.

Move construction of that same `ClosedEnrollmentAuthority` to immediately after
the fixture obtains its exact factory and before it calls the identity builder,
using its already-issued `issued_install.layout` and fixed
`execution_provenance="offline_fixture"`. Its constructor only validates/stores
layout, factory, and provenance; it does not require enrollment to be closed yet.
Pass it into the required builder dependency and reuse it for the existing
recovery/login/qualification producers. Keep reconciliation and actual signed
scope authentication at their current genuine lifecycle boundaries.

Once the production builder owns facade registration, remove the fixture's
duplicate registration block. The fixture can retain its separate authenticator
object constructed from the same action-parameter keys for producing/asserting
authenticated fixture rows; no object-identity requirement for that authenticator
was found. Do not reseal or relabel existing qualification/provenance to satisfy
the family guard.

The fixture's `_compose_action_surfaces` at line 481 builds its own action
coordinator with a plain scope and only an external synthetic provider. It is
not presently a local enrollment acceptance path. Reuse the shared identity
scope when that fixture exercises family-capable actions, and ensure the later
genuine enrollment acceptance uses the real local identity provider; merely
changing production action-memory wiring cannot prove this fixture route.

## Remaining activation obligations

At inspection time there are 107 calls to the full identity builder in 29 test
files, plus one direct services-only builder call in
`tests/integration/identity/test_subject_revocation_handlers.py:1672`. A required
argument cannot be added only to the production call and lockout fixture while
leaving these callers broken. Their explicit isolated composition/harness
adaptation must be included in the implementation plan; this inventory does not
invent installed layouts for arbitrary legacy test engines or silently preserve
old family positives with an allow guard. The in-memory writer harness is being
handled by the separate writer-composition inventory.

Apply required constructor changes, this authority/facade/shared-scope wiring,
both actual writer calls and their existing-policy freshness rechecks, and
explicit affected caller adaptations as one coherent activation. Standalone
guard/custody success alone does not establish that activation. No actual family
writer acceptance, production source adoption, or runtime result is claimed here.
