# Owner read Group 1 wiring check

2026-09-20. Read-only design input; no product/test files changed, tests run,
database opened, listener started, or external systems accessed.

## Finding

Group 1 can form an exact internal `OwnerReadPorts` now: four concrete readers
(passkeys, profile detail/list, enrollment) plus fifteen explicit unavailable
callables. The aggregate requires nineteen **callable slots**, not nineteen
successful projections. `OwnerReadPorts.__post_init__` checks callability only
(`api/owner_reads.py:99`); every relevant route wrapper converts source exceptions
to the established sanitized, no-store 503. `OwnerAppDependencies` requires an
exact `OwnerReadPorts`, not an availability assertion (`api/owner_app.py:23`).
Do not change either public contract or substitute successful empty DTOs.

The source map's phrase “all nineteen callables are present only when their real
source is installed” is stronger than the actual aggregate contract. For a partial
bundle, every slot is present; only the four supported operations can succeed.
Fifteen explicit raising adapters truthfully preserve unavailability. This does
not establish full owner-console readiness.

## Current construction and the smallest connected seam

There is currently **no installed owner auth/read runtime** in
`ProductionContainer`: its slots/constructor retain identity, action-memory and
operational views, but no owner ports (`bootstrap/container.py:2010`).
`production_installed_phase1_application` still constructs only readiness
(`:3291`). A source-wide search finds no production call to
`build_owner_profile_mutation_runtime`, and all current `OwnerReadPorts(...)`
constructions are test fixtures.

`bootstrap/owner_mutations.py:60` is the existing concrete internal owner builder.
It receives the already-composed household, SQLCipher factory, clock, exact key
bundle, action-memory runtime, authentication service and relying party. It calls
`build_production_owner_auth_ports` once, then returns
`OwnerProfileMutationRuntime(auth=ports, ...)`. The auth builder deliberately uses
one `ProductionOwnerPasskeyAuthService` for login/proofs/sessions/step-up/credentials
(`services/auth/owner_passkeys.py:1282`). This is the narrowest connected seam.

Recommended private API in `bootstrap/owner_read_views.py`:

```python
def build_owner_read_ports(
    *,
    household_id: UUID,
    async_uow_factory: AsyncUnitOfWorkFactory,
    clock: ClockPort,
    keys: Task1IdentityKeyBundle,
    auth: OwnerAuthPorts,
) -> OwnerReadPorts: ...
```

Call it inside `build_owner_profile_mutation_runtime`, using its exact local
`ports`, factory, clock and `keys`; add `reads: OwnerReadPorts` to the returned
`OwnerProfileMutationRuntime`. This gives the new builder a real production-code
caller and a concrete consumer seam. It is preferable to a new standalone helper
whose only callers are new tests. Keep the identity read adapter independent of
mutation/action-memory logic; those dependencies belong to the existing outer
builder, not to the reads themselves.

Require exact `OwnerAuthPorts`, exact service type, and identity equality among
`auth.login`, `auth.loopback_proofs`, `auth.sessions`, `auth.step_up`, and
`auth.credentials`. Bind `passkey_list_reader` directly to that service's
`passkeys` method. Pass the same service explicitly as the identity reader's
`require_current_in_uow` authority. Do not call the auth builder a second time or
extract factory/clock/keys through private service attributes. Note that
`OwnerCredentialPort` does not declare `passkeys`; narrow the exact checked
concrete service rather than pretending the protocol already exposes it.

The private identity reader should retain the exact factory/clock/key-bundle
references supplied at construction, derive its profile crypto and cursor codec
from that same installed material, and expose these existing callable signatures:

```python
async def profile(context: OwnerRequestContext, profile_id: UUID) -> ProfileView: ...
async def profiles(context: OwnerRequestContext, filters: ProfileFilter) -> ProfileListView: ...
async def enrollment(context: OwnerRequestContext, enrollment_id: UUID) -> EnrollmentView: ...
```

For each, reject the wrong installed household, open the provided factory's UoW,
call the same auth service's `require_current_in_uow(uow, context, now)`, require
the exact unchanged context, and load household-scoped data in that UoW. Validate
row shape/scope before label decryption. Preserve the route's existing additional
post-await revalidation. `ProfileLifecycleActionMapper.map_in_uow`
(`api/profile_action_mapper.py:157`) provides the existing ordering model.
Profile consent health stays `unavailable`; terminal-profile visibility and
pagination policy remain explicit Group 1 design choices.

For unsupported slots, use private async callables that always raise a bounded
internal unavailable exception; no source lookup, dummy timestamps, DTOs or
successful empty lists. The accepted route wrapper owns the public 503 mapping.

## Installed/container boundary

The above is internal composition, not installed listener integration. The
existing owner runtime builder itself has no installed caller. Do not describe
adding `.reads` as completing production activation.

If the root design requires `ProductionContainer` to retain this runtime now,
that requires a concrete new owner composition input/call at its build boundary:
trusted household and relying-party configuration plus the existing `task1_keys`,
`sqlcipher_uow_factory`, `clock`, `action_memory`, and
`task1_identity.identity_services.authentication`. At that point construct the
owner runtime exactly once and retain the entire runtime; its `auth` and `reads`
then cannot drift independently. `Task1IdentityContainer` currently retains its
UoW but neither keys nor original clock (`bootstrap/container.py:3716`), so a late
helper cannot reconstruct the missing source identity from it. Re-reading keys
or building a new auth service later is not equivalent to retaining the original
sources. Adding only an uncalled container method does not resolve this gap.

For the bounded Group 1 slice, leave the installed ASGI factory/listener unchanged.
An in-process test may compose `OwnerAppDependencies(boundary=..., auth=runtime.auth,
reads=runtime.reads, profile_mutations=runtime.profile_mutations,
downloads=runtime.downloads)` without binding any socket. The shared installed
owner/Edge exposure and transport lifecycle remain separate prerequisites.

## Exact verification seams for implementation

- `tests/integration/storage/test_owner_profile_mutations.py:135` and
  `test_owner_profile_results.py:124` already build the concrete owner runtime
  from migrated synthetic storage, test keys and clock. Extend/reuse that fixture
  path so the reads are actually obtained from the existing runtime builder.
- A focused `tests/integration/test_owner_read_runtime_composition.py` should
  observe the new builder call and assert factory/clock/key-bundle/auth identity,
  that auth construction happens once, that `passkey_list_reader.__self__ is
  runtime.auth.sessions is runtime.auth.credentials`, and that all nineteen slots
  remain callable. Reject split auth objects before any source operation.
- Exercise the four supported readers with synthetic persisted records, including
  a real empty query where appropriate. Separately invoke all fifteen unsupported
  slots and require exceptions. Never count a placeholder empty response as a
  successfully installed reader.
- `tests/integration/storage/test_owner_read_views.py` should cover household
  mismatch, revoked/expired or credential-drifted owner authority before decrypt,
  exact profiles/list/enrollment DTOs, invalid rows, cursor binding and stable
  pagination. Assert the same UoW is passed to authority and row loading, plus
  rollback/no mutation signals for pure identity reads.
- Compose the returned bundle in-process with the accepted owner app and verify
  supported calls succeed, unsupported calls return generic no-store 503 with
  the rotated DPoP nonce, and authority changes before publication are rejected.
  `test_owner_app_composition.py:943`, `:1234`, and `:1404` already establish those
  revalidation contracts. Preserve their exact-type, argument/filter binding and
  schema inventory tests.
- Retain the installed readiness-only assertion from
  `test_operational_runtime_composition.py:46`; add an explicit assertion that no
  `/api/v1/` owner routes are mounted if any container composition is introduced.

No all-nineteen-source prerequisite prevents this internal integration. The
remaining gate is honest scope: one connected Group 1 runtime is implementable;
an installed listener or full owner-console claim is not implied by it.
