# Family builder proposal review

2026-09-25. Independent source-only review of the complete 423-line
`owner-lockout-family-builder-delta.md` against current builders, fixture,
scope/guard, facade/provider APIs, and proposed four tests. No Python/imports,
runtime/native execution, Git, network, or production/test edits.

No production wiring blocker found. One concrete test prerequisite must join
the coordinated application: the builder test reads `case.actions`, while the
current `reservation_inputs` namespace does not expose it and this patch does
not itself add it. The proposal explicitly assigns `actions=actions` to the
fresh-grants companion. Include that exact already-composed object in the
namespace before running the fixture-backed builder test; do not compose a
second action runtime. Without that companion line, the fourth case fails with
`AttributeError` after successful fixture setup.

Subject to that declared prerequisite and the required writer delta, the
bounded spec/quality assessment supports application:

- Production constructs `ReleaseLayout` using the existing account-home resolver
  and checks root, data, and database against selected `ApplicationPaths`. The
  actual installed caller already creates its raw factory from its validated
  installed database path. No database path is guessed from the `sqlite://`
  engine URL. Production fixes `installed_intact` in source; the isolated fixture
  fixes `offline_fixture` from its issued layout. No caller-selected trust flag
  or installed-state/Keychain read is added to scope construction.
- The concrete authority is required through all three builder signatures.
  Public services composition checks its exact type and raw factory identity.
  Both protocol casts preserve the same objects. One ownership scope and one
  real guard are supplied to both changed writer constructors and the existing
  identity/enrollment/consent coordinators. Action-memory uses the exposed
  enrollment scope, checks its exact concrete type and factory before registering
  action facades, and gives that same object to its coordinator.
- Full lockout facade construction follows creation of the actual authentication
  service. Authenticator/challenge/factor/presence/audit dependencies match their
  real constructor contracts and existing fixture key purposes. Registration
  selects only `owner_lockout`, avoiding duplicate ordinary auth names. No scope,
  guard, factor, or remaining identity-builder constructor calls the raw factory
  before this point. Existing capability schema inspection uses the engine,
  not an async original, and does not close facade registration.
- The isolated authority may be constructed before reconciliation because its
  constructor performs no closure read. Reusing it later preserves real lifecycle
  authentication. Removing the old fixture facade block prevents duplicate
  registration; retaining its equivalent-key authenticator preserves its actual
  row producer/assertion helpers. Added before/after registration assertions check
  the concrete first-allocation constraint in the accepted fixture.
- `register_local(IdentityLocalActionProvider(...))` matches the actual provider
  API. Provider name `identity` and its enrollment/cancel actions do not collide
  with the fixture's existing `synthetic_lockout` external provider or actions.
  Its async method and local action partition are valid. The separate plain
  owner mapper retains its needed `AtomicMutationScope` import.
- The three signature parameter cases use valid public/private functions. The
  fixture-backed case's service/scope/guard fields and repository integrity
  attributes exist with the asserted types. Once `case.actions` is exposed, its
  exact shared coordinator assertion is valid. `owner_original` is appropriate
  for this read-only wiring inspection and is not being presented as family
  authorization or a qualification-producing operation.

The 107 legacy builder caller migrations and old family-positive expectations
remain explicitly incomplete. This review neither conceals those breaks nor
claims runtime, genuine writer acceptance, or full-suite activation evidence.
