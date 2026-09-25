# Guest-empty fixture view — independent source review

2026-09-25. **PASS: no blocking source/spec/quality finding** in the complete three-hunk `guest-empty-base-delta.md` proposal. This is a source-only review, not runtime acceptance. No Python/import/runtime/native/Git operation was performed.

Reviewed proposal SHA-256: `98dbb5b8334f8e9cd87b0f0ee7e5e01b3fe58bcf54b29122cd82d6f386ca0cb2`. Pre-application `tests/owner_lockout_support.py` SHA-256: `1b90bcfc227a84e6397a454ef30073fa840bf3848c3d4ad6e1d670ad7659f81e`.

## Same resource and authority lifetime

The new exact parameter uses the existing `issued_install`, `_prepare`, actual `_dispatch`, observed engine, clock/keys, and single `build_test_task1_accounting_factory` call. It creates no second engine, factory, custody record, native owner, schema owner, reopen or closer. Factory observation remains installed before resource acquisition; the existing observer rejects a second factory for that engine.

The real exact `ClosedEnrollmentAuthority(issued_install.layout, factory, execution_provenance="offline_fixture")` and complete full identity builder remain in the same location and order. No optional authority, fabricated production provenance or allow collaborator appears. Required identity chains exist and perform actual identity checks:

- `ClosedEnrollmentAuthority.require_uow_factory` — `deploy/owner_lockout_scope.py:220` checks the exact constructor-bound factory.
- `LocalAuthenticationService.require_uow_factory` — `services/auth/local.py:294` checks its actual factory; the identity builder passes the same raw factory through its identity protocol cast.
- `EnrollmentMutationCoordinator.mutation_scope` — `services/identity/enrollment.py:471` returns the actual composed scope; `InstallationOwnedMutationScope.require_uow_factory` checks its bound raw factory.
- `Task1IdentityContainer.uow_factory` and `identity_services` are actual returned fields, so the new assertions are valid, not duck-typed fixture substitutes.

The existing base/accounting facades, real owner-lockout integrity facade, and commit signals finish registration before yield. The existing `not factory._registration_closed` checks remain; the branch additionally asserts `custody["originals"] == []`. Schema/capability metadata reads in composition are the existing observed engine reads, not a first original or a new owner. The snapshot is an uncalled lambda at yield. No extra baseline read is needed or proposed.

## Empty identity baseline without authority weakening

Only `guest_identity_base` skips `_seed_lockout_owner`, the explicit fixture household/subject/current-owner writer. The branch returns before `identity_base` inserts a canonical credential and reconciles an enrolled fence, and before all recovery/action/grant setup below it.

Independently read `_prepare`/`_dispatch`, `initialize_installed_ownership`, and `seed_genesis_in_tx`: the existing fresh initialization prepares/verifies signed installation records and changes the ownership singleton to `eligible`; it does not create a guest household, subject or current owner. Constructor composition binds services but does not provision an owner. Original guest household/device/session helpers therefore remain the correct test producers, and the literal `subject_count == 0` oracle is preserved. Runtime emptiness remains checked by the selected existing tests; source inspection is not reported as a database execution result.

The exact authority constructor performs binding/type checks only. The enrolled-fence check remains in lease validation; no check is weakened or bypassed. Constructing the existing mutation scope and family guard does not acquire a lease or create an authenticated scope/qualification. Guest services use their actual session/presentation/signer path. This view is initialized pre-enrollment state, **not** closed enrollment, current-owner authority, family eligibility, a WebAuthn grant, or attended recovery.

The nine yielded fields are exactly `phase`, `identity`, `services`, `keys`, `clock`, `factory`, `custody`, `layout`, and `snapshot`. There is no seeded owner/household identifier, credential, fence or qualification in the view.

## Existing phases and cleanup

All existing/default parameters still satisfy the new `!= "guest_identity_base"` condition and run the identical owner seed. Their subsequent services-only, action-evidence, identity-base, and recovery branches are unchanged by the three hunks. The new parameter is explicitly normalized through the existing allowed-phase gate and is selected only after the common full composition.

The early return remains inside the same outer `try/except/finally`, so `finally: await _close_fixture(custody, primary)` still runs. `_close_fixture`, tracked-worker settlement, `owner_original`, and `close_owner_custody` are untouched. These verify actual original/native/connection/factory release, not the presence of an SQL owner row. Errors before factory construction also reach the same finally with `factory` absent from custody; no success flag or noop close is introduced.

Before this patch, selecting the new parameter reaches the existing unsupported-phase assertion before any factory or owner seed. That is the expected test-first fixture-boundary failure, not evidence of a guest-service failure. ROOT owns recording RED/GREEN and positive cleanup evidence.

**Conclusion:** the proposed minimal view is compatible with the five signed/expiry replacements and their original empty-subject predicates. Apply/verify only through ROOT's existing bounded workflow. No wider fixture migration, production lifecycle change, native permission, or passing-test claim follows from this review.
