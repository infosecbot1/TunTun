# Final-boundaries consumed-context migration — exact proposal

Source-only proposal for exactly one existing definition / two `scope_kind`
cases. It does not authorize source application or execution. The frozen target
is `ce339df4b941dc7610790cf1f96da4e9e67d9f65a5d21f2bb858fcc28527d1e9`.

## Exact module/import additions

Apply only these additions; retain every existing import, including
`migrated_database`, `_owner_memory_runtime` and `_face_consent`, because untouched
neighbor definitions still use them.

```diff
+import asyncio
 from dataclasses import replace
+from types import SimpleNamespace
 from uuid import uuid4

 import pytest
 from tuntun_core.domain.profile import CancelEnrollment, Modality, RequestEnrollment

+from tests import owner_lockout_support as lockout_support
+from tests.fixtures.owner_lockout_custody import require_owner_observation
 from tests.integration.actions.test_owner_approval_identity_history import (
     _coordinator,
     _decision,
     _events,
     _face_consent,
     _prepare,
     _rollback_state,
 )
 from tests.integration.identity.test_enrollment_sql import (
     _enrollment_request,
     _owner_passkey_auth,
 )
 from tests.integration.storage.conftest import migrated_database as migrated_database
 from tests.integration.storage.test_owner_approval_evidence_producers import _signer
+from tests.integration.storage.test_owner_approval_views import (
+    _accepted_owner_memory_harness,
+)
+from tests.integration.storage.test_owner_consent_views import _receipt
 from tests.integration.storage.test_owner_memory_mutations import _owner_memory_runtime

+pytest_plugins = ("tests.owner_lockout_support",)
```

Formatter-controlled ordering between the two new `test_owner_*` imports is
acceptable; their imported names and all other import bytes are fixed.

## Exact whole-definition replacement

Replace only
`test_public_enrollment_request_rejects_real_consumed_context_for_staged_action`
and its decorators with this block:

```python
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
@pytest.mark.parametrize("scope_kind", ("active", "owned"))
async def test_public_enrollment_request_rejects_real_consumed_context_for_staged_action(
    lockout_case, monkeypatch, scope_kind
):
    case = lockout_case

    # Phase 1: compose the already accepted real owner-memory graph in its own
    # canonical worker. No original crosses this phase boundary.
    h = await lockout_support._canonical_await(
        case.factory,
        _accepted_owner_memory_harness(case),
    )
    require_owner_observation(case.custody)
    assert case.factory._active_owner is None

    # Phase 2: retain the genuine signed FACE receipt helper. This selected
    # composition keeps `_receipt`'s internally canonical committed SQL phase
    # separate instead of wrapping it in another `_canonical_await`.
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
    require_owner_observation(case.custody)
    assert case.factory._active_owner is None

    # Phase 3: preserve real preparation, grant consumption, public request and
    # branch-specific transaction semantics in one canonical owner task.
    async def exercise() -> None:
        owner_task = asyncio.current_task()
        assert owner_task is not None
        coordinator = _coordinator(h, consent=consent)
        _, _, prepared, grant = await _prepare(h, coordinator)
        command = _request_command(prepared)
        proposal_id = prepared.binding.proposal_id
        scope = h.identity.identity_services.enrollment_mutations.mutation_scope
        service = h.identity.identity_services.enrollments
        ownership = service._action_ownership
        family = service._lockout_family
        actual_ownership = ownership.require_unstaged_in_uow
        calls = []

        async def observed_ownership(uow, binding):
            assert asyncio.current_task() is owner_task
            matching_originals = [
                (original, recorded_owner)
                for original, recorded_owner in case.custody["originals"]
                if original is uow
            ]
            assert matching_originals == [(uow, owner_task)]
            calls.append(("ownership", uow, binding.proposal_id))
            return await actual_ownership(uow, binding)

        async def forbidden_family(*args, **kwargs):
            calls.append(("family", args, kwargs))
            raise AssertionError("family qualification must be unreachable")

        async def reject_public_request(auth, consumed_uow):
            with monkeypatch.context() as local_patch:
                local_patch.setattr(
                    ownership,
                    "require_unstaged_in_uow",
                    observed_ownership,
                )
                local_patch.setattr(
                    family,
                    "require_lockout_recovery_qualified_in_uow",
                    forbidden_family,
                )
                with pytest.raises(PermissionError) as rejected:
                    await service.request(command, auth)
            assert rejected.value.args == (
                "staged_action_requires_action_coordinator",
            )
            assert len(calls) == 1
            assert calls[0][0] == "ownership"
            assert calls[0][2] == proposal_id
            if scope_kind == "active":
                assert calls[0][1] is consumed_uow
            else:
                assert calls[0][1] is not consumed_uow

        if scope_kind == "active":
            before = await lockout_support._canonical_sql(
                h.factory,
                lambda tx: _rollback_state(tx, proposal_id, grant, h.child_id),
            )
            async with scope.open() as consumed_uow:
                try:
                    auth = await h.identity.identity_services.authentication.consume_in_uow(
                        consumed_uow,
                        grant,
                        prepared.binding,
                    )
                    await reject_public_request(auth, consumed_uow)
                finally:
                    await consumed_uow.rollback()
            consumed_outcome = consumed_uow.transaction_outcome
            assert consumed_outcome is not None
            assert consumed_outcome.state == "rolled_back"
            assert consumed_outcome.exit_complete
            assert consumed_uow.terminal_release_complete
        else:
            async with scope.open() as consumed_uow:
                auth = await h.identity.identity_services.authentication.consume_in_uow(
                    consumed_uow,
                    grant,
                    prepared.binding,
                )
                await consumed_uow.commit()
            consumed_outcome = consumed_uow.transaction_outcome
            assert consumed_outcome is not None
            assert consumed_outcome.state == "committed"
            assert consumed_outcome.exit_complete
            assert consumed_uow.terminal_release_complete
            before = await lockout_support._canonical_sql(
                h.factory,
                lambda tx: _rollback_state(tx, proposal_id, grant, h.child_id),
            )
            await reject_public_request(auth, consumed_uow)
            request_uow = calls[0][1]
            request_outcome = request_uow.transaction_outcome
            assert request_outcome is not None
            assert request_outcome.state == "rolled_back"
            assert request_outcome.exit_complete
            assert request_uow.terminal_release_complete

        after = await lockout_support._canonical_sql(
            h.factory,
            lambda tx: _rollback_state(tx, proposal_id, grant, h.child_id),
        )
        assert after == before

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
    assert case.factory._active_owner is None
```

## Preservation and proof matrix

| Obligation | Exact preservation/proof |
| --- | --- |
| Two original cases | `scope_kind` remains exactly `active`, `owned`. |
| Genuine consent | Unchanged async `_receipt` signs the same FACE fields with the same receipt key and clock, then commits through its existing canonical factory write. No trusted/mock consent. |
| Genuine staged action/grant | Existing `_coordinator(h, consent=consent)` and unchanged `_prepare` retain the real mapper, proposal, WebAuthn verification and grant. |
| Intended rejection | The instance-level ownership observer delegates the actual implementation; exact error args and exact proposal ID are asserted. The family spy raises if reached and cannot grant qualification. |
| Active branch | Baseline precedes consumption; the public request sees the identical active UoW; explicit rollback remains in `finally`; rollback outcome/release are observed. |
| Owned branch | Consumption commits and its UoW fully exits before the baseline; public request uses a different UoW whose exceptional exit rolls back/releases; committed baseline remains. |
| Original state oracle | `_rollback_state` is unchanged and still covers enrollment, approval evidence, action status/receipt, grant consumption, action receipts and audit receipts. Each read is a separately closed rollback-only canonical SQL original; exact equality remains. |
| Custody/lifecycle | Three finite phases, no nested canonical worker, no original crossing a phase, final custody observation and no new timeout/factory/engine/authority/helper. |
| Neighbor scope | All other definitions/helpers/import aliases remain byte-equivalent except formatter-only import placement and the plugin declaration. |

## Acceptance gates

Before application: independent SPEC and QUALITY review of this exact block.
After application: whole-body equality to the accepted proposal, exact two-value
matrix, exact allowed import/plugin delta, all neighbor top-level definitions and
helpers unchanged, Ruff check/format, and custody/static checks proving the three
phase boundaries and original outcomes.

ROOT alone may run native tests: focused two cases, then exactly nine cases
(these two, action-history acceptance one, approval-views real child decision two,
and four existing custody controls). Use the existing supervisor/resource policy.
No full legacy final-boundaries module, positive enrollment, HTTP, installed,
home or physical-readiness claim follows.

## Source pins

```text
ce339df4b941dc7610790cf1f96da4e9e67d9f65a5d21f2bb858fcc28527d1e9  tests/integration/actions/test_owner_approval_final_boundaries.py
5656b5d0eaa1f5671aa4e3cbd99be77e514859485df15405dfb858e5c99f8924  tests/integration/actions/test_owner_approval_identity_history.py
b286d4431a8d1639c5ca0c1cb8ba8d2bf6fa381e14d9805d76e49fd80c286d1a  tests/integration/storage/test_owner_approval_views.py
fba3da7c94aabbf59c5cb8b2fdf468e67f9513585333c270af20b9206519b4d2  tests/integration/storage/test_owner_consent_views.py
```
