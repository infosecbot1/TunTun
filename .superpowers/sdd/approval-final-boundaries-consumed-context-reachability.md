# Consumed-context enrollment rejection — reachability addendum

Source-only call-path proof for the two `scope_kind` cases in
`test_public_enrollment_request_rejects_real_consumed_context_for_staged_action`.
No proposal/application, Python/import/static/native/Git/network or installed-state
action was performed.

## Verdict

**Boundary reachability is proved for both branches after one required local
FACE-consent seed repair.** Both then reject at the real
`SqlEnrollmentActionOwnershipBoundary` with
`staged_action_requires_action_coordinator`, before
`EnrollmentService._request_in_active_uow` and therefore before owner-lockout
family qualification. The accepted views harness does not need qualification for
this two-case negative boundary.

The current legacy setup itself does not reach that boundary. `_receipt` is now
async and writes through the canonical factory path, while the synchronous
identity-history `_face_consent` returns its coroutine and supplies an obsolete
`engine` field rather than the required `factory`. `_coordinator(h)` therefore
captures a coroutine instead of a `ConsentReceipt`; this is an actual async
dependency break, not a raw-engine consent seed. A migration must await the
unchanged `_receipt` and pass its result explicitly to
`_coordinator(h, consent=consent)` before `_prepare`.

The branches retain distinct transaction semantics:

- `active`: the consumed grant exists only in the currently active original and
  is rolled back after the rejection;
- `owned`: grant consumption is committed first, that scope exits/clears, and the
  rejected public request owns a new original; its post-commit baseline remains.

This proves feasibility of a later exact two-case proposal only. It does not
authorize other final-boundaries cases or successful enrollment.

## Exact common prefix

After the local consent prerequisite below, `_prepare(h, coordinator)` calls the
real mutation coordinator's prepare, which
stages an `identity.enroll` action and returns its exact binding/proposal ID, then
uses real `_verify` to issue the passkey grant. Thus the queried
`action_proposals` row exists before either public request.

`EnrollmentService.request` always performs privacy and exact request/auth
validation first. Both original branches supply the real consumed passkey
`AuthContext` with the unchanged exact binding, so those pure guards pass. Neither
guard performs family qualification.

The next source order is decisive (`enrollment.py:125–142`): resolve the active
UoW or open one, call `require_direct_entry_in_uow`, and only if that returns call
`_request_in_active_uow`. `require_direct_entry_in_uow` checks the exact active
scope and immediately invokes `action_ownership.require_unstaged_in_uow`.

The production ownership boundary (`action_repositories.py:57–81`) first proves
the `action_proposals` table exists, then selects the exact binding proposal ID.
The staged row makes it raise
`PermissionError("staged_action_requires_action_coordinator")`. The family guard
is only later inside `_request_in_active_uow` (`enrollment.py:415+`) and is
unreachable.

## Branch trace

### `scope_kind == "active"`

1. `scope.open()` activates its UoW in `_CURRENT_MUTATION` for the same task and
   exact factory (`mutation_scope.py:93–101`).
2. Real `authentication.consume_in_uow` writes consumption in that open
   transaction and returns real `auth`; nothing commits.
3. Public `enrollments.request` calls `_active_uow_or_none`; the same-task/factory
   context makes `require_active_uow` return this UoW. It does **not** try to open a
   nested scope.
4. `require_direct_entry_in_uow` sees the identical UoW, queries the staged action
   and raises `staged_action_requires_action_coordinator`.
5. The original `finally: await uow.rollback()` undoes grant consumption. The
   post-scope rollback-state read must equal the pre-consumption baseline.

The earlier inventory's “nested public request” wording was imprecise: the public
method deliberately reuses the active original; the denial is action ownership,
not nested-scope rejection.

### `scope_kind == "owned"`

1. The first `scope.open()` consumes the same real grant and commits.
2. Exiting the scope clears `_CURRENT_MUTATION` in `finally`, while preserving the
   committed consumed `AuthContext` and row.
3. The original baseline read occurs after that commit.
4. Public `enrollments.request` finds no active UoW, opens a new scope/original,
   activates it, then calls the same `require_direct_entry_in_uow`.
5. The exact staged row produces the same
   `staged_action_requires_action_coordinator` before qualification. Exception
   unwind rolls back/closes this new original. The committed-consumption baseline
   remains unchanged.

There is no stale-auth shortcut or family dependency in either trace. The owned
branch intentionally proves that a previously committed consumed context still
cannot bypass staged-action ownership.

## Minimal non-mutating instrumentation witness

A later exact proposal may add only a test-local `monkeypatch` parameter and wrap
the already-composed service collaborators during each public request:

```python
service = h.identity.identity_services.enrollments
ownership = service._action_ownership
family = service._lockout_family
ownership_call = ownership.require_unstaged_in_uow
calls = []

async def observed_ownership(uow, binding):
    calls.append(("ownership", uow, binding.proposal_id))
    return await ownership_call(uow, binding)

async def forbidden_family(*args, **kwargs):
    calls.append(("family", None, None))
    raise AssertionError("family qualification must be unreachable")

monkeypatch.setattr(ownership, "require_unstaged_in_uow", observed_ownership)
monkeypatch.setattr(
    family, "require_lockout_recovery_qualified_in_uow", forbidden_family
)
with pytest.raises(PermissionError) as rejected:
    await service.request(command, auth)
assert rejected.value.args == ("staged_action_requires_action_coordinator",)
assert len(calls) == 1
assert calls[0][0] == "ownership"
assert calls[0][2] == proposal_id
```

This changes no database row, factory, authority or production source. Patch the
two concrete collaborator instances, not their shared classes, and keep the
window limited to the single public call. The exact error identity plus absent
family call proves the intended boundary rather than merely observing some broad
`PermissionError`. The UoW object can additionally be identity-compared with the
already open UoW in `active`; in `owned`, prove it is a different newly owned UoW.

The instrumentation supplements rather than replaces the original state oracles:
keep consume/rollback for `active`, consume/commit for `owned`, and exact
`_rollback_state` equality before/after each rejected call.

## Required local FACE-consent adapter

Reuse the unchanged async `_receipt` directly; do not call the stale synchronous
`_face_consent`, add a shared helper or construct a trusted consent object. The
smallest test-local setup is:

```python
consent = await _receipt(
    SimpleNamespace(
        factory=h.factory,
        household=h.context.principal.household_id,
        owner=h.context.principal.subject_id,
        keys=h.keys,
        clock=h.clock,
    ),
    h.child_id,
    child=True,
)
coordinator = _coordinator(h, consent=consent)
```

This preserves `_receipt`'s exact FACE fields, guardian relationship, signed
receipt/key material and harness clock. Its `_write` performs the insert as a
committed canonical SQL operation on the harness's exact factory. Invoke it before
opening either test-owned mutation scope; no connection, UoW, row or allocation
authority escapes. The existing accepted harness supplies that exact factory,
household, owner, keys and clock. Other legacy `_face_consent` consumers remain
out of this two-case slice.

## Minimal migration implication

An exact two-case proposal is now source-feasible using the accepted
`_accepted_owner_memory_harness`, the awaited local FACE seed above, existing
`_coordinator(h, consent=consent)`, unchanged `_prepare` and `_request_command`,
canonical rollback-state reads, the original real mutation scope operations, the
instrumentation above and final `require_owner_observation`. No qualified-family
fixture, shared helper or broad composition is needed.

Do not generalize this result. Every other final-boundaries definition that first
executes a real identity enrollment remains dependent on genuine family
qualification. The missing-table singleton has its own DDL restoration boundary.

## Source pins

```text
ce339df4b941dc7610790cf1f96da4e9e67d9f65a5d21f2bb858fcc28527d1e9  tests/integration/actions/test_owner_approval_final_boundaries.py
5656b5d0eaa1f5671aa4e3cbd99be77e514859485df15405dfb858e5c99f8924  tests/integration/actions/test_owner_approval_identity_history.py
b286d4431a8d1639c5ca0c1cb8ba8d2bf6fa381e14d9805d76e49fd80c286d1a  tests/integration/storage/test_owner_approval_views.py
fba3da7c94aabbf59c5cb8b2fdf468e67f9513585333c270af20b9206519b4d2  tests/integration/storage/test_owner_consent_views.py
1b61e847fb5224ea465281bdf7842b6f79ed14cae5e9051d8b38d2aa38926104  apps/core/src/tuntun_core/services/identity/enrollment.py
48384cb2ceda21f626edd479bb97353b1a66eef024c5eecd37f82acc04a3b838  apps/core/src/tuntun_core/services/transactions/mutation_scope.py
e4bdf2231736d36be9f5a4372d19add93cf14d97caad121624ec651a8ee373a5  apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py
820dd62834bb628d76ebec809a959cc70f97622a7a79c9ab26e0cfcf302d0752  apps/core/src/tuntun_core/bootstrap/container.py
```
