# Minimal family mutation custody integration

2026-09-24. Source-only independent design. No Python/runtime, Git, network, native,
installed-state or production edits. `C/` means `apps/core/src/tuntun_core/`.

## Decision

Use a **shared ownership-only mutation scope** for the existing identity and
family-capable action coordinators. It acquires installation custody before its
single SQL original, but performs no closed-installation or qualification check
at scope entry. The required family guard performs those checks only in the two
real writers, borrowing the already-held exact original/task lease.

Add one concrete `InstallationOwnedMutationScope` implementing the existing
`open()` / `require_active_uow()` protocol and reuse `MutationScopeAuthority`.
Replace the production identity `SqlIdentityMutationScope` and family-capable
action `AtomicMutationScope` composition with the same instance. Keep the existing
generic scope classes unchanged for unrelated callers/tests; they cannot authorize
a family write because they have no borrowable installation custody. This avoids
optional scope dependencies, retrofitting filesystem custody across all generic
atomic users, and changing the existing task/factory authority semantics.

The existing-installed branch is sufficient: genuine `installed_intact` current
scope plus current recovery qualification is allowed by the adopted non-onboarding
contract. No new onboarding producer is required before this implementation.
Unsupported onboarding remains denied; no provenance or setup-ID relaxation.

## Why conditional entry is larger and riskier here

`IdentityMutationCoordinator.create_profile` knows its command before opening
`self._scope`, so a family-only scope could be selected there. Enrollment direct
request/coordinator likewise knows its command. But generic
`ActionMutationCoordinator.execute(proposal_id, grant_id)` (`actions/executor.py:605`)
knows only two UUIDs before opening its scope; the authoritative proposal/action is
loaded inside `execute_in_uow` (`:911`). A conditional scope would need a new
preflight reader plus an exact action/version recheck in the writer, or an expanded
trusted dispatch contract on every direct/coordinator/prepared entry.

Acquiring ownership after reading the action inside the writer is forbidden lock
inversion. A service guard cannot repair a plain active UoW by acquiring a late
lease or opening a nested writer. Uniform ownership-only entry on the already
family-capable coordinator is the smallest coherent integration.

## Actual entry inventory, including the additional outer prepared scope

| Entry | Current scope | Required change |
| --- | --- | --- |
| Identity coordinator create and direct exact active-UoW create | `SqlIdentityMutationScope` from `bootstrap/container.py:4370` | Compose new custody scope; keep exact same raw factory |
| Direct enrollment request and enrollment coordinator | Same identity scope | Covered by same instance |
| Generic prepared/local action execution through `IdentityLocalActionProvider` | `AtomicMutationScope` constructed in `bootstrap/action_memory.py:693` | Reuse the identity custody scope for `ActionMutationCoordinator` |
| Caller-owned `execute_in_uow` / `request_in_uow` / `create_in_uow` | Any same-factory scope can currently satisfy MutationScopeAuthority | Guard demands registered exact custody; unleased plain callers deny |
| Owner HTTP prepared mutation outer writer | Separate `AtomicMutationScope` in `bootstrap/owner_mutations.py:183`, opened by `api/mutations.py:_execute_locked` | Leave plain in this slice: current exact mapper excludes both family actions |

The last distinction is source-grounded: `OwnerActionMapper._mapper`
(`api/memory_action_mapper.py:276–290`) accepts only `ProfileExportIntent`,
`ProfileDeleteIntent`, and memory decision intents. It cannot currently route family
create/enrollment. Do not broaden that mapper, public routes, or all owner HTTP
operations for this internal slice. If a future family route borrows that outer
writer, its composition must choose the custody scope **before** opening it; the
new guard makes absence fail closed meanwhile.

## Proposed concrete interfaces and location

Add `C/services/auth/owner_lockout_family.py` for the required guard and narrow
custody port; use `C/services/transactions/installation_mutation_scope.py` for the
concrete mutation scope. These are proposed source names, not existing APIs.

```text
ActiveInstallationCustodyPort:
    require_uow_factory(factory: object) -> None
    require_lease_in_uow(uow: OwnerLockoutUnitOfWork) -> ClosedEnrollmentLease

InstallationOwnedMutationScope(factory, authority):
    required exact same raw factory + real ClosedEnrollmentAuthority
    open() -> AbstractAsyncContextManager[IdentityUnitOfWork]
    require_active_uow() -> IdentityUnitOfWork
    require_uow_factory(factory: object) -> None
    require_lease_in_uow(uow: OwnerLockoutUnitOfWork) -> ClosedEnrollmentLease

OwnerLockoutFamilyQualificationGuard(factory, custody, clock):
    required dependencies; no None/default/allow implementation
    require_lockout_recovery_qualified_in_uow(
        uow, *, household_id, owner_subject_id, now
    ) -> OwnerLockoutQualificationV1
```

The concrete custody scope validates authority/factory identity in its constructor,
holds one existing `MutationScopeAuthority(raw_factory, kind="identity")`, and owns
a private ContextVar of a frozen custody record containing raw factory, exact
original, owning `asyncio.Task`, and exact lease. The ContextVar may have empty
lifecycle state, but there is no optional family dependency or successful missing
custody branch. `require_lease_in_uow` requires ALL of:

- this scope's `MutationScopeAuthority.require_active_uow()` is supplied `uow`;
- custody record's task is `asyncio.current_task()` by identity;
- record factory is the same raw factory, original is that exact `uow`, and lease
  is the live bound lease retained by this scope;
- neither lease nor factory is terminally denied/quarantined.

Add read-only `quarantined: bool` to the existing `ClosedEnrollmentLease` protocol
if needed; the concrete lease already implements that property. Keep private
`_denied` mutation and quarantine assignment inside the existing concrete custody
implementation, not in the family guard.

Identity equality is essential; custom `__eq__`, copied context, merely same
database, or a second same-factory original do not qualify. A guard cannot install
or mutate custody records. Expose only borrow, not arbitrary lease-registration API.

## Entry and exit algorithm

1. `MutationScopeAuthority.reject_active()` executes before factory or filesystem
   acquisition. This preserves early nested/copied-context denial.
2. `with authority.acquire() as lease`: existing `_ClosedEnrollmentLease.__enter__`
   acquires `_PositiveLease` / process-shared ownership lock only. It does not call
   `installed_ownership_context`, inspect enrollment state, or authenticate family.
3. Create the raw factory's one exact original and call `lease.bind_original`
   **before** awaiting `original.__aenter__`. The registered positive lease must
   strongly own it before any native work, including entry failures.
4. After successful entry, publish exact task-owned custody and activate existing
   mutation authority. Treat failure of either activation as an original-owned
   failure; clean up while keeping the lease. Never leave a token published if its
   paired activation failed.
5. Yield the original. Existing services/coordinators own mutation and commit.
   Scope and guard issue no commit and create no qualification. Family guard
   borrows the lease, uses current-scope discovery on that exact original, then
   calls the new current qualification reader in the same original.
6. Capture body/commit/entry/activation `BaseException` as primary. Clear published
   active/custody tokens on every path so subsequent callers cannot borrow a
   terminating original; token-reset errors join primary rather than skipping
   native close. Run `lease.close_original(original, primary)` before leaving the
   outer lease, following the existing recovery custody implementation.
7. Require positive `terminal_release_complete`, a non-null transaction outcome
   with `exit_complete`, and a terminal known state. Normal no-commit scopes roll
   back through original close; normal committed scopes retain committed outcome.
   Never turn `unknown` into success or classify a thrown commit as rollback.
   This generic scope propagates unresolved outcomes; it does not invent family
   idempotency/readback policy or allocate a second original.
8. Raise the preserved primary before leaving the lease. The existing lease exit
   retains ownership on quarantine and preserves primary across filesystem cleanup
   failures. Only positive original close permits filesystem lock release.

Use the existing `_ClosedEnrollmentLease.close_original` retry/quarantine protocol,
not a new task closing a task-owned UoW, a second cleanup handle, or a generic
`finally: lease.__exit__` that unlocks despite failed native release. Constructor
failure before an original exists can release normally; allocation/bind/entry
failure needs explicit exact-resource ownership accounting.

## Composition and unrelated behavior

In `_build_task1_identity_services`, construct the required real scope and guard
from the same factory/authority/runtime clock; inject guard into BOTH family
service constructors. Identity coordinators and consent services receive the shared
scope as before. `EnrollmentMutationCoordinator.mutation_scope` already exposes it.
In `build_sqlcipher_action_memory_runtime`, use that exposed scope for the action
coordinator instead of constructing a plain `AtomicMutationScope`. This requires
no new `ActionMemoryRuntime` field and no private `_scope` reach-in.

Preserve raw factory identity: do not replace the factory with a lambda/wrapper
and accidentally make `MutationScopeAuthority` or authority-factory checks compare
the wrapper instead. New scope uses the same raw factory passed to authentication,
repository facades, identity services and action runtime. Register all required
facades before the first factory call as already inventoried.

At entry, do not call scope discovery, `require_scope_in_uow`, the qualification
reader, installed Keychain/account resolution, or any owner/profile query.
Ordinary consent grant/revoke, profile revoke/persona edits, enrollment cancellation,
memory and non-family actions therefore gain consistent ownership serialization
but no closed-enrollment/recovery prerequisite. Closed/eligible/unavailable SQL
ownership status alone cannot reject those unrelated operations. Filesystem lock
unavailability may delay/deny entry under its existing bounded lock semantics;
that is custody availability, not a new family authorization requirement.

`GuestSessionConsentService` (`identity/consent.py:879`) uses its raw factory,
as does ordinary recovery; leave these paths unchanged. No fresh account/Keychain
prompt or qualification check is added to guest/consent/recovery. The action
coordinator releases its writer/lease before invoking an external provider, as it
currently does; external restore/provider work must not run under the new lock.

## Finite verification obligations for ROOT

1. Ownership-acquire -> original allocate/bind -> native writer entry -> guard
   scope/read -> mutation -> commit -> positive close -> ownership release event
   order, for direct profile, direct enrollment and actual local action enrollment.
2. One original/factory call and same object passed through grant consumption,
   guard, SQL insert and commit. Guard never calls a factory or commits. Genuine
   phase-4 denies both writes; actual committed phase-5 permits fresh authorized
   writes. Existing scope/epoch/receipt negatives continue to deny.
3. Plain `AtomicMutationScope` borrowing the same factory, wrong original/factory,
   copied child task, nested scope, forged/equal-looking custody and post-exit reuse
   all deny. Nested/copied rejection precedes filesystem/native acquisition.
4. Failures at original allocation/entry, custody/active activation, family guard,
   insert, audit, commit, token clear, native close and filesystem release preserve
   primary and exact ownership. Unknown commit never returns successful family
   result; incomplete close quarantines original+factory while lease remains held.
5. Non-family consent revoke, enrollment cancel and memory action work with absent
   qualification and without closed-enrollment status; no guard/installed context
   reader runs. Guest consent and ordinary recovery retain their raw-factory flow.
   Existing owner HTTP export/delete mapper remains unchanged and cannot route a
   family intent under its plain scope.
6. Source wiring asserts the identity coordinator and family-capable action
   coordinator share the new scope/guard/factory dependencies. Both service
   constructors require a real guard; missing dependency fails construction.

Reuse `tests/unit/transactions/test_mutation_scope.py` for task/factory/nesting
behavior; add the new scope to equivalent fixtures without changing generic scope
contracts. Reuse original-custody terminal probes and the real lockout phase-5
fixture for finite native tests. No runtime verification was performed here.

## Clarification: genuine offline positives use the same required real guard

The statement above that the existing-installed branch uses `installed_intact`
describes **production composition**, not an extra hardcoded provenance gate in
the reusable internal family guard. The frozen plan expressly assigns
`installed_intact` in installed composition and `offline_fixture` in isolated
fixture composition using its separate target/trust root. Provenance is a trusted
constructor dependency, never selected from a run/browser/CLI payload; complete
reconstructed scope equality includes provenance
(`docs/superpowers/plans/2026-09-24-owner-lockout-transaction.md:2011–2018`). The same
plan reiterates that `offline_fixture` is a trusted test-composition choice at
`:2928–2930`. This is an adopted seam, not a new exception to qualification.

Use the **same concrete guard, custody scope, ClosedEnrollmentAuthority, current
scope discovery and authenticated repository reader** in both compositions:

- Installed builder creates its required authority from the actual release layout
  and exact factory with fixed `execution_provenance="installed_intact"`. No
  request/config/receipt field can select the offline alternative for that builder.
- Genuine isolated fixture builder creates that same authority class from its
  issued isolated installation and exact factory with fixed
  `execution_provenance="offline_fixture"`. This already occurs at
  `tests/owner_lockout_support.py:2015–2016`; it is not an allow-guard substitute.
- The required guard borrows the exact active original/task lease and uses
  `require_current_scope_in_uow` plus the current qualification reader. It does not receive
  an independent `allow_offline` flag, provenance override, allow test double, or
  positive fallback. The authority itself supplies the provenance as part of its
  authenticated scope reconstruction. Its exact-factory check and required custody
  bind this choice to the genuine producer/consumer authority.

Current concrete source already embodies that dependency:
`C/deploy/owner_lockout_scope.py:206–227` stores required validated provenance with
the exact layout/factory and passes it to the lease; current discovery uses that
lease provenance at `:119–142`, and existing exact-scope verification reconstructs
and compares the complete object at `:153–176`. Preserve this shape rather than
adding a guard-local `installed_intact` literal check that would make the adopted
real offline acceptance impossible. Preserve the existing strict setup field and
closed-state checks; this does not authorize onboarding or invent setup evidence.

Finite positive/negative verification additions for ROOT:

1. Run the genuine reserve/attestation/factor/replacement/old-authority-denial/
   login/DPoP fixture through each actual family writer using the same real guard
   and installed-custody implementation. Explicitly assert the current scope and
   qualification remain `offline_fixture`; never rewrite an authenticated receipt,
   relabel the run, monkeypatch the scope checker, or directly insert qualification.
2. Verify both mismatches deny before the family insert: an `offline_fixture`
   qualification against a reconstructed `installed_intact` scope, and the reverse.
   Exercise the real authority/reader equality, not a payload-selected trust switch.
   Existing exact-original, task, factory and scope-denial tests remain required.
3. Verify source/composition wiring fixes the production authority to
   `installed_intact` and does not expose the test composition as a production
   option. Missing guard/custody still fails construction/authorization.

This follows the explicit acceptance requirement for actual offline cryptography
through **real family writers**, while forbidding any claim of attended installed
success (`.superpowers/sdd/owner-lockout-persistence-design.md:532–561`;
`docs/superpowers/specs/2026-09-23-owner-lockout-implementation-design.md:86–97`).
No runtime verification or production Python modification was performed here.
