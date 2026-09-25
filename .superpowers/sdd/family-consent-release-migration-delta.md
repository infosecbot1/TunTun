# Consent release-runtime migration: source obstruction and bounded options

## Decision

Do not apply a test-only `identity_base` replacement to this module yet. No complete assertion-preserving patch exists using the currently exposed accepted fixture API and the stated single-lifetime constraint. The three writer-side builder dependencies can be targeted separately, but the real production reader constructs and owns another native runtime; the tests deliberately verify that ownership. Passing the accepted services through a no-op-close wrapper or replacing production runtime construction would discard that coverage.

This is a bounded design seam in this module, not a claim that the whole project is blocked. No Python changes or execution, imports, native operations, Git, network, or installed-state access were performed. This document is not authorization for a new runtime, custody transfer, production API, or altered expected outcomes.

## Exact source obstruction

The three direct builder calls are in `tests/integration/storage/test_family_consent_release_runtime.py`: `_grant_trial_receipts` (line 131), `_replace_or_revoke_trial_receipt` (169), and `_assert_expiry_boundary_with_real_service` (206). They each create and explicitly close a separate accounting factory around `migrated_database`.

Every test also invokes the real `ReleaseCeremonyComposition.family_consent_receipt_verifier()`. At `scripts/release_ceremony_composition.py:728`, this unconditionally calls `_release_runtime("family_review_approval")`; `_release_runtime` at 1133 constructs and registers `_build_release_runtime`'s result. `_build_release_runtime` at 1140 creates a new SQLCipher engine (1159), new factory (1170), full identity services (1172), and action-memory runtime. It has no existing-identity or borrowed-runtime parameter.

The exact production authority gap is `scripts/release_ceremony_composition.py:1172`:

```python
identity = build_task1_identity_services_container(
    factory,
    clock,
    keys,
)
```

`apps/core/src/tuntun_core/bootstrap/container.py:4584` now requires keyword-only `owner_lockout_authority: ClosedEnrollmentAuthority`; it checks the exact type and binds it to the supplied factory. The above call omits that required argument. A base authority cannot be attached to this independently built factory; a guessed layout, registry lookup, fallback authority, or optional guard is not a correction. Resolving this production composition requires a separate explicit design for its actual ownership/layout authority, beyond the requested test migration.

There are also two independent lifecycle incompatibilities even if that missing argument were repaired:

- `_PersistedFamilyConsentReceiptVerifier.verify` rejects an active event loop, creates its own `asyncio.Runner`, and runs both real `consents.require_current` reads on that runner. `identity_base` has already opened an original on its pytest-owned loop. `AsyncUnitOfWorkFactory._require_loop` (`apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py:656`) rejects use on another loop. Moving verification to a thread does not make that exact factory belong to the verifier's new loop.
- Verifier `close()` calls `runtime.aclose()` and closes its own runner. `_ReleaseRuntime.aclose` closes the factory and disposes the engine. The accepted fixture independently owns tracked worker settlement, factory shutdown, observed engine disposal, and exact path cleanup through `close_owner_custody`. Merely returning its objects from `_build_release_runtime` introduces conflicting ownership; merely suppressing close changes the tested contract.

`ConsentService.require_current` itself uses its bound factory; `require_current_in_uow` provides the already-existing explicit-original seam for an accepted async read. Adapting the verifier to that seam is not currently an available API and does not by itself preserve its synchronous runner/close contract.

## Existing predicates that must not be dropped

The file has six test functions producing thirteen cases: one repeated positive, eight mutation variants, and four lifecycle cases. This count is by source parametrization, not runtime collection.

| Existing case(s) | Required retained behavior |
| --- | --- |
| Repeated positive | The same production verifier/runtime accepts receipts from two distinct households, twice each. Its verification clock equals the fixed time and is later than both writers' receipts. |
| Eight mutation cases | A successful verification precedes replacement, revocation, guardian-generation change, guardian reassignment, wrong receipt ID, expiry, policy alteration, or HMAC tampering. The same verifier rereads current SQL and raises the exact `PermissionError("family consent receipt rejected")`. Its runtime then really closes, factory closes, and active owner clears. |
| Expiry subpredicate | Authenticated re-signing preserves a receipt valid at stage start but expired before verification; the real consent service accepts at creation and denies at verification with `current_consent_required`. |
| Denial followed by success | Wrong-ID denial must not poison the still-open runtime; subsequent valid verification succeeds before explicit close. |
| Successful runtime close | Idempotent composition close disposes exactly once after factory closure, clears the owner and registered runtime/verifier collections, closes the verifier's actual owner loop, and denies verification after close. |
| Unused runtime close | Even without any verification, explicit composition close closes the real factory executor/loop and engine-owned runtime. |
| Active-loop guard | Sync verify/close entries reject inside a running loop without unawaited-coroutine warnings or losing registered ownership; later synchronous composition close succeeds. |

The clock fixture cannot simply remain on the old `scripts.evidence.Clock`: an accepted migration would need verification time derived from `base.clock.now()` plus the same one minute. Receipt re-signing would consume `base.keys`, not a newly inferred key bundle. AuthContext and signed fixtures remain synthetic narrow service inputs, never a WebAuthn ceremony or family qualification.

## Two-household seam

`_seed_runtime_identity` currently calls `_seed_identity`, creating a fresh household plus owner, child, and alternate adult each time. Calling the newly accepted `_seed_base_trial_identity(base)` twice would instead create two children within the same base household and would erase the positive test's two-household predicate.

Any eventual migration must preserve a distinct second household's persisted rows and genuine current-owner/guardian-generation relationships, while retaining the single accepted installation owner/custody. The already-existing same-household helper is not such a seam. Repository/SQL seeding can be reviewed separately under the accepted original, but it does not resolve production verifier construction, loop ownership, or close semantics. No second installed authority or fake qualified owner should be inferred from the second household's test rows.

## Bounded options requiring direction

1. **Defer this module and continue independent migration work (no policy change).** Keep these thirteen cases explicitly unverified; do not run their old native fixture or count writer-helper edits as completion. This is the only immediate option fully within the present single-lifetime API without changing the tests' purpose.
2. **Design an explicit production verifier execution/ownership boundary as a separate task.** First decide whether release composition must own its SQLCipher lifecycle or may borrow one. A borrowed async service API could preserve receipt-validation semantics on the existing loop, but it cannot also satisfy the present owner-runner/factory-disposal assertions without a deliberately changed public contract and separately preserved ownership tests. This is not permission to add such an API now.
3. **Request a separately reviewed accepted harness for production-owned release lifecycle tests.** If existing sync ownership semantics must stay unchanged, their native lifetime needs an explicit accepted owner route that can cover construction, runner ownership, close ordering, unused-runtime cleanup, and failure cleanup. This exceeds the current prohibition on a new lifetime. No transfer, second engine, or reopen strategy is proposed as already safe or authorized.

Do not resolve the conflict by monkeypatching `_build_release_runtime`, replacing its factory with a fake, making `aclose` a no-op, changing expected errors to recovery denial, manually reassigning `factory._loop`, or closing the accepted pytest loop.

## Independent source seams still available

- `tests/integration/identity/test_profile_consent_migration.py:239`, `_build_sql_identity_container`, remains a guest-consent full-builder seam. Its guest challenge/presentation/accept/revoke consumers can be scoped separately against accepted-base services; schema/migration-only cases should stay distinct. This is a useful next source analysis, not an already-verified patch or permission to run that file's custom native fixture.
- `tests/integration/storage/test_owner_metadata_views.py:584`, the nonfamily persona replace/clear case, still rebuilds full identity and constructs `persona.Runtime` with its old seven positional fields. The migrated persona support now also requires household, owner, and custody. This is a concrete dependent caller to adapt through the accepted base, not by adding defaults. Its reader fixture's existing synthetic persisted authority and SQL assertions need preservation. The neighboring actual child-enrollment-positive test is a distinct qualified path and must not be folded into a nonfamily migration.
- Existing accepted child-trial consent and persona service seams already show how to borrow the real services, run writes within `_canonical_await` and the exact shared scope, and use `owner_original`/`_canonical_sql` for seeds/reads. They support further same-loop nonfamily consumers; they do not authorize this release verifier's separate sync lifecycle.

No additional matrix, fallback, installed-path guess, or native permission is requested by this document.
