"""Genuine receipt ownership and native-original producer regressions."""

import asyncio
from dataclasses import replace
from datetime import timedelta
from uuid import uuid4, uuid5

import pytest
from tuntun_contracts.search import NormalizedSearchExcerpt, SearchAnswer, SearchRouteAuthorization
from tuntun_core.services.search import receipts
from tuntun_core.services.search.operation_handoff import _OperationHandoff

from tests.fixtures.search_status_owned import _cursor
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)
from tests.integration.search.test_search_status_receipt_signing import (
    _MARKER,
    _commit,
    _draft,
    _prepare,
    _record,
    _stores,
    _validated,
)
from tests.integration.search.test_search_status_validation_transitions import _lifetime

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


async def test_generic_receipt_issuance_cannot_bypass_sealed_preparation(
    database,
    route_clock,
    catalog,
    budget_evidence,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        route, sources = await _validated(database, owner)
        with pytest.raises(PermissionError):
            owner.handoff.status_mutation(
                owner.record,
                event="bind_receipt",
                sources=replace(
                    sources,
                    receipt_id=uuid5(route.route_authorization_id, "tuntun.search-receipt.v1"),
                ),
            )


async def test_transient_draft_representation_hides_actual_private_text(
    database,
    route_clock,
    catalog,
    budget_evidence,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        route, _ = await _validated(database, owner)
        draft = _draft(route, owner.clock.now(), "answered_with_citations")
        assert _MARKER not in repr(draft)


@pytest.mark.parametrize("disposition", ("SUCCEEDED", "CLEANUP_FAILED"))
async def test_actual_finish_drops_resolved_sealed_receipt_reference(
    database,
    route_clock,
    catalog,
    budget_evidence,
    disposition,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        route, sources = await _validated(database, owner)
        store, _, _, originals = _stores(database, owner)
        draft = _draft(route, owner.clock.now(), "answered_with_citations")
        permit, _ = await _prepare(owner, store, draft, sources, originals)
        await _record(store, owner, draft, permit)
        slot = owner.record.status
        assert slot.acknowledged is permit and slot.attempt is None
        owner.handoff.finish(owner.record, disposition)
        assert slot.acknowledged is None, "finished slot retains private sealed draft"
        assert slot.acknowledgment == "unclaimed"
        assert permit._receipt_input is not None  # External immutable token is not rewritten.
        with pytest.raises(PermissionError):
            owner.handoff._status_receipt_attempt(owner.record)
        if disposition == "SUCCEEDED":
            assert slot.attempt.permit is slot.finish_permit
            assert slot.finish_permit._receipt_input is None
        else:
            assert slot.attempt is None and slot.finish_permit is None


@pytest.mark.parametrize(
    "payload,exception",
    (
        (None, TypeError),
        (bytearray(b"x"), TypeError),
        (memoryview(b"x"), TypeError),
        (b"", ValueError),
        (b"x" * 1_048_577, ValueError),
    ),
)
async def test_receipt_primitive_bounds_precede_owner_and_slot_access(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    payload,
    exception,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:

        def forbidden(*args):
            raise AssertionError("primitive rejection must precede owner/slot access")

        with monkeypatch.context() as patch:
            patch.setattr(_OperationHandoff, "check", forbidden)
            with pytest.raises(exception):
                owner.handoff.status_receipt(owner.record, sources=None, receipt_input=payload)


async def test_receipt_issuance_rejects_wrong_task_copied_owner_and_mismatched_tuple(
    database,
    route_clock,
    catalog,
    budget_evidence,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        route, sources = await _validated(database, owner)
        store, _, _, originals = _stores(database, owner)
        draft = _draft(route, owner.clock.now(), "answered_with_citations")
        payload = await store._prepare_input(draft, validation_sources=sources)
        full = replace(
            sources, receipt_id=uuid5(route.route_authorization_id, "tuntun.search-receipt.v1")
        )
        prior = _cursor(owner)

        async def foreign():
            owner.handoff.status_receipt(owner.record, sources=full, receipt_input=payload)

        with pytest.raises(PermissionError):
            await asyncio.create_task(foreign())
        with pytest.raises(PermissionError):
            owner.handoff.status_receipt(replace(owner.record), sources=full, receipt_input=payload)
        for field in (
            "reservation_id",
            "route_authorization_id",
            "provider_call_id",
            "cost_ledger_id",
            "receipt_id",
        ):
            with pytest.raises(PermissionError):
                owner.handoff.status_receipt(
                    owner.record, sources=replace(full, **{field: uuid4()}), receipt_input=payload
                )
        assert _cursor(owner) == prior and owner.record.status.attempt is None
        permit = owner.handoff.status_receipt(owner.record, sources=full, receipt_input=payload)
        result = await _record(store, owner, draft, permit)
        assert result.receipt_id == full.receipt_id


async def test_every_ordered_draft_component_is_bound_before_original_creation(
    database,
    route_clock,
    catalog,
    budget_evidence,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        route, sources = await _validated(database, owner)
        store, _, _, originals = _stores(database, owner)
        draft = _draft(route, owner.clock.now(), "answered_with_citations")
        permit, prepared = await _prepare(owner, store, draft, sources, originals)
        changes = [
            replace(draft, excerpts=tuple(reversed(draft.excerpts))),
            replace(draft, first_pass_response_commitment=_commit("different-response")),
            replace(
                draft,
                answer=SearchAnswer.model_validate(
                    {
                        **draft.answer.model_dump(),
                        "citation_ids": tuple(reversed(draft.answer.citation_ids)),
                    }
                ),
            ),
            replace(
                draft,
                answer=SearchAnswer.model_validate(
                    {
                        **draft.answer.model_dump(),
                        "answer_text": "A changed but valid answer.",
                    }
                ),
            ),
            replace(
                draft,
                decision_code="no_accepted_public_sources",
                excerpts=(),
                answer=SearchAnswer(
                    schema_version="1.0", answer_text="No accepted public sources.", citation_ids=()
                ),
            ),
        ]
        route_changes = {
            name: uuid4()
            for name in (
                "route_authorization_id",
                "request_id",
                "attempt_id",
                "household_id",
                "subject_id",
                "session_id",
                "turn_id",
                "consent_receipt_id",
                "budget_reservation_id",
                "idempotency_key",
            )
        }
        route_changes.update(
            {
                "provider_review_version": "different-review-v1",
                "policy_version": "different-policy-v1",
                "request_commitment": _commit("different-request"),
            }
        )
        for field, value in route_changes.items():
            changes.append(
                replace(
                    draft,
                    route=SearchRouteAuthorization.model_validate(
                        {
                            **route.model_dump(),
                            field: value,
                        }
                    ),
                )
            )
        excerpt = draft.excerpts[0]
        excerpt_changes = {
            "normalized_text": "Different public excerpt.",
            "source_commitment": _commit("different-source"),
            "domain_commitment": _commit("different-domain"),
            "valid_until": excerpt.valid_until + timedelta(seconds=1),
        }
        for field, value in excerpt_changes.items():
            changed = NormalizedSearchExcerpt.model_validate({**excerpt.model_dump(), field: value})
            changes.append(replace(draft, excerpts=(changed, draft.excerpts[1])))
        before, prior, count = await _snapshot(database), _cursor(owner), len(originals)
        for changed in changes:
            receipts._require_controlled_result_shape(changed, prepared.captured_now)
            with pytest.raises(PermissionError, match="search_receipt_draft_binding"):
                await _record(store, owner, changed, permit)
            assert len(originals) == count and _cursor(owner) == prior
        assert await _snapshot(database) == before
        assert await _record(store, owner, draft, permit) == prepared.expected_receipt


@pytest.mark.parametrize("decision", ("answered_with_citations", "no_accepted_public_sources"))
async def test_equal_preexisting_receipt_is_not_adopted_by_initial_owned_write(
    database,
    route_clock,
    catalog,
    budget_evidence,
    decision,
):
    from tuntun_contracts.base import canonical_bytes

    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        route, sources = await _validated(database, owner)
        store, _, _, originals = _stores(database, owner)
        draft = _draft(route, owner.clock.now(), decision)
        permit, prepared = await _prepare(owner, store, draft, sources, originals)
        expected = prepared.expected_receipt
        # Adversarial occupied key: exact genuine expected bytes are deliberately
        # inserted without the corresponding status mutation. Equality cannot
        # supply missing ownership or authorize index/current repair.
        async with database.factory() as original:
            await original.run_sync(
                lambda db: receipts._insert_receipt_in_uow(db, receipt=expected)
            )
            await original.commit()
        assert original.transaction_outcome.state == "committed"
        assert original.transaction_outcome.exit_complete
        before, prior = await _snapshot(database), _cursor(owner)
        with pytest.raises(receipts.SearchReceiptConflict, match="search_receipt_conflict"):
            await _record(store, owner, draft, permit)
        actual = originals[-1]
        assert actual.transaction_outcome.state == "rolled_back"
        assert actual.transaction_outcome.exit_complete
        assert owner.handoff._status_receipt_attempt(owner.record) == (permit, "rolled_back")
        assert _cursor(owner) == prior and await _snapshot(database) == before
        persisted = await store.load_for_turn(route.turn_id)
        assert canonical_bytes(persisted) == canonical_bytes(expected)
        # The sanctioned rollback continuation is equally unable to adopt it.
        with pytest.raises(receipts.SearchReceiptConflict, match="search_receipt_conflict"):
            await store._resume_receipt(handoff=owner.handoff, record=owner.record)
        assert _cursor(owner) == prior and await _snapshot(database) == before
