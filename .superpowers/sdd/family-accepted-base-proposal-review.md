# Independent source review: accepted nonfamily identity base

2026-09-25. Reviewed `.superpowers/sdd/family-accepted-base-delta.md` completely
against the current unmodified `tests/owner_lockout_support.py`, the existing
eight-purpose consent test, real services/repositories, and fixture cleanup code.
Markdown is the only edit. No Python/imports/runtime/native execution, Git writes,
network, credentials, or expanded verification permission.

## Result

No blocking source/API defect found in the proposed bounded patch. It is suitable
for ROOT to apply and perform its already-scoped verification. This is a source
review, not evidence that the new branch or migrated native test has executed.

## The early branch keeps the existing accepted lifetime

- `identity_base` is added only to the existing parameter normalization set,
  which maps it to the permitted `pending_action` phase. The early branch uses
  the unchanged raw request parameter, so the new selection remains reachable
  and every old parameter retains the same normalization.
- It executes after `new_owner_custody(path)`, `_prepare`/`_dispatch`, the existing
  observed engine and factory, and the already-adopted required authority/guard
  identity builder. It introduces no second engine/factory or different path.
  `scope_authority` is the existing concrete authority for that factory and
  `issued_install.layout`, with fixed `offline_fixture` provenance.
- The before-entry assertions still require registration to be open and
  `owner_lockout` registered. `custody["originals"] == []` is checked before the
  base's first `owner_original`. No action registration is attempted later.
- The early yield/return remains lexically inside the existing `try` whose
  `finally` calls `_close_fixture(custody, primary)`. The new caller has no
  `factory.aclose`, engine disposal, or file unlink. The fixture still owns all
  terminal cleanup.

## Default branches retain their existing composition

The only unconditional semantic-neutral change is retaining the full builder
return as `identity`, then assigning `services = identity.identity_services`.
For every old phase the new `if` is false, and control reaches the existing
authenticator, audit chain, `_compose_action_surfaces`, display cipher, old
credential/session insertion, reconciliation, recovery replacement, and further
fixture setup in the same order. Action facades still register once before the
first original for those phases.

The later existing `services = replace(services, recovery=...)` does not mutate
the retained container. This is not a defect for this proposal: only the early
base exposes `identity`, before that replacement, and its assertion that
`identity.identity_services is services` is true at its yield. Default branches
do not newly expose or consume the retained `identity` variable.

## Synthetic credential and real ownership closure are correctly distinguished

`_credential` is imported from
`tests/integration/storage/test_webauthn_persistence.py:103`. It constructs a
synthetic `WebAuthnCredentialRecord` with fixture COSE/user-handle bytes, current
owner/profile generations, and `owner_admin` capability. Replacing its ID and
creation time does not turn it into an actual WebAuthn registration ceremony.

The proposal accurately calls this a fixture credential. It inserts it through
the existing real `SqlWebAuthnCredentialRepository.insert_in_uow`, whose
`_insert_webauthn_credential` invokes `close_ownership_in_tx` for owner enrollment.
The existing `InstallationOwnershipReconciler` subsequently reconciles the
actual SQL closure to the `enrolled` fence. The asserted fence operation ID
matches the inserted synthetic record ID. This is real repository/ownership
behavior in the offline fixture, not native authenticator issuance or proof of
an attended installed enrollment.

The base does not run replacement, login, DPoP, or qualification producers. It
checks that `owner_lockout_runs` and `owner_lockout_qualifications` have zero rows;
both names match migration `0026_owner_lockout_transaction`. The migrated test
checks those zero counts again after its consent mutations. Exposing the exact
authority and closed fence does not constitute exposing a qualification token.

## The migrated test retains its original nonfamily predicate

The original test grants FACE, VOICE, PERSONALIZATION, CLOUD_STT, CLOUD_REASONING,
CLOUD_TTS, CHILD_DURABLE_MEMORY, and PRIVATE_BETA_CHILD_TRIAL to an existing K2
child. The proposal preserves that exact list and the two main SQL assertions:
ordered current receipt pointers equal the produced receipt IDs, and eight
distinct persisted purposes exist for that child.

Its `Profile` constructor matches the real model: child guardian ID/generation,
encrypted label, tuple of current pointers, active/authority/version fields,
nullable reminder, and aware creation/update times. `revoked_at` has the existing
`None` default. `ProfileService._profile_crypto.seal_display_label` exists with
the used arguments. `SqlProfileRepository.insert` persists that model, and
`require_current_owner_guardian_generation(household_id, guardian_id, now)` returns
the integer that is compared with the child's generation. The proposal checks
that existing installation owner rather than replacing it with another seeded
household/owner.

The child repository insertion is pre-existing test-data setup. It is deliberately
not a `ProfileService.create` acceptance result. `_runtime_auth` still constructs
the same synthetic direct `AuthContext` used by the original consent-service
test. `ConsentService.grant` validates its exact binding/actor/freshness and signs
and persists real consent receipts; this does not make the input an actual
passkey ceremony or consumed-grant lifecycle. The proposal states that boundary
explicitly and makes no such claim.

`ConsentService` has no family-qualification call in this path. The patched
`OwnerLockoutFamilyQualificationGuard` method always raises and records any
invocation; it cannot confer qualification or turn a denial into permission.
The zero-call assertion establishes the intended nonfamily path, and final SQL
also confirms no recovery run/qualification was created and current owner ID/
generation remain unchanged. This does not weaken the real guard used by family
writers outside that temporary test context.

## Positive release and cleanup remain enforced

- Base credential insertion uses the existing `owner_original` context manager.
  That helper observes allocation, exits on the same owner, performs the existing
  explicit close attempt, and requires original terminal-release proof. The
  added assertions check committed outcome, exit completion, and terminal release
  after context exit.
- Reconciliation uses its real existing positive inspection/publisher lifetime.
  Its originals are still allocated by the observed exact factory.
  `require_owner_observation(custody)` runs before the base is yielded.
- Child seeding runs as an existing tracked `_canonical_await` worker using
  `owner_original`. Each actual consent grant uses the identity builder's shared
  `InstallationOwnedMutationScope`, whose implementation retains the lease and
  exact original through terminal cleanup. `_canonical_await` settles its worker
  and checks the worker's observed originals are released.
- Final SQL uses `_canonical_sql` under `_canonical_await`, followed by
  `require_owner_observation`. No new unobserved raw/native connection is opened
  in the test.
- On normal return, failure, or cancellation, the unchanged fixture finally calls
  `_close_fixture`, which checks retained workers and delegates to
  `close_owner_custody`. That code preserves primary errors and requires actual
  factory/native/engine release before undoing hooks and removing fixture files.
  The proposal does not bypass those gates or add manual cleanup.

## Review limits

No request to expand the test matrix or change policy is needed from this source
review. ROOT's proposed bounded new-branch test and already-accepted default
branch regression remain the verification scope described in the proposal.
Do not report this review as native execution success, complete migration of
`test_child_trial_consent.py`, family writer acceptance, genuine WebAuthn issuance,
or installed-provenance qualification.
