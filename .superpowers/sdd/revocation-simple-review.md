# Revocation simple-two independent source review

Scope: Task 1 of `revocation-five-plan.md`, both complete proposed definitions, against their existing definitions in `tests/integration/identity/test_subject_revocation_handlers.py`, the accepted `identity_base` branch, the actual local-authentication implementation and `owner_original`. This is source review only: no Python changes, imports, execution or native verification by this reviewer. The controlled-search proposal is expressly outside this review.

## Verdicts

Spec: **PASS**. Quality: **PASS**. No blocking finding in the two proposed replacements or their listed import dependencies. ROOT still owns application and verification; this verdict is not a test result.

## Preserved obligations

- The facade test retains exactly the original seven `hasattr` checks: `profiles`, `consent_receipts`, `guest_disclosure_challenges`, `guest_session_consents`, `sessions`, `event_receipts`, and `provider_calls`. It retains explicit rollback, exact handler-name-set comparison, the four service-presence checks (`profiles`, `consents`, `guest_consents`, `mutations`), and identity of the supplied budget guard. The expected handler names remain `provider_routes`, `search_capabilities`, `action_authorities`, and `memory_authorities`. As in the original, this test compares the names, not each handler's concrete type; the migration makes no stronger claim.
- The authentication test retains the original fixed subject, household and grant UUIDs, random proposal/turn/idempotency/session fields, action/resource/policy values, commitment algorithm and bytes, and the key ID obtained from the actual runtime keys. It preserves the original `IdentityUnitOfWork` cast, malformed-binding call before absent-grant call, exact exception classes/messages, and explicit rollback.
- These are actual service denials. In `services/auth/local.py`, `consume_in_uow` samples the service clock and `_consume_in_uow_at` validates the binding before loading the grant. `_require_action_binding` rejects `object()` with `TypeError("action binding required")`; the subsequent well-formed binding reaches the real grant lookup, whose missing result raises `PermissionError("auth_grant_required")` before subject, consumed-state or expiry checks. The proposal neither installs a grant nor substitutes an authentication result. The fixture's canonical credential does not constitute the fixed grant under test.

## Composition and custody

Both replacements select the existing `identity_base` branch locally and alias its already composed `identity`, `services`, `factory`, `keys` and budget guard. Added identity assertions check the observed custody factory, container/service identity and (directly or through the retained local alias) the exact budget guard. No new composition, authority, authentication service, scope, engine or factory is introduced.

Each case has one module-qualified `_canonical_await` exercise and obtains its sole explicit original through `owner_original(case.factory)`. The real context manager enters the actual factory original, exits/releases it and checks that worker's originals are released. Explicit rollback remains before exit. The exercise returns only `None`; no SQLAlchemy row or deferred object crosses the worker boundary. Accepted fixture teardown retains factory ownership; neither test closes it.

The fixture's existing canonical credential and installation reconciliation are not promoted into family qualification or a newly authenticated grant. Neither replacement enters a family mutation or adds an owner. The already composed fixture supplies the real default revocation handlers and accounting wiring needed by these ordinary behavior tests.

## Scope and dependency checks

The plan's `lockout_support` module alias and `owner_original` import provide the only new dependencies needed by these definitions; all binding, UUID, commitment, cast and UoW symbols are already present. The existing support-plugin declaration is retained. Module-qualified canonical lookup follows the current shared plan without an eager helper import.

The three malformed-constructor tests, the accepted services-only constructor test, legacy helpers and other test definitions remain outside this two-definition change. No production or fixture edit is needed. The plan's global constraints correctly retain ROOT-only execution, genuine existing custody, native-alone supervision, no ownership transfer or fabricated authorization, and no full-suite/installed/home-readiness claim.

## Applied-source follow-up

Re-read both applied definitions and shared imports against the complete original-source snapshot (`revocation-five-original-source.md`) and Task 1's reviewed blocks. The applied definitions match the reviewed replacements: all seven facade names, handler-name comparison, four service checks, budget identity, original binding fields and UUIDs, both exact exception expectations/order and explicit rollbacks remain. The shared module-alias/`owner_original` imports are present and the existing plugin declaration remains. No new source finding. This is a scoped two-definition/import review, not a whole-file preservation assertion while the other three migrations are in progress.

ROOT reports preliminary terminal `266ad9`, exit 0, two cases in 1.92 seconds. This review did not execute or independently audit that runtime artifact; final batch evidence remains ROOT's responsibility.
