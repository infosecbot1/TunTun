"""Transferred persisted receipt corruption and no-repair regressions.

Twelve cases retain genuine committed-source provenance and exact no-repair
snapshots. Runtime evidence is recorded separately in the implementation report.
"""

from __future__ import annotations

import base64
import json
from contextlib import contextmanager
from datetime import timedelta

import pytest
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_core.adapters.openai.search import OpenAISearch, OpenAISearchReasoner
from tuntun_core.services.search import receipts
from tuntun_core.services.search.operation_handoff import _OperationHandoff
from tuntun_core.services.search.route_authorization import SqlSearchRouteAuthorizations

from tests.fixtures.search_status_owned import _cursor
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)
from tests.integration.search.test_search_status_receipt_signing import (
    _DECISIONS,
    _ROOT_A,
    _assert_bound,
    _assert_rebuilt,
    _draft,
    _lose_after_native_exit,
    _LostDelivery,
    _observe_boundaries,
    _outcome,
    _prepare,
    _record,
    _stores,
    _validated,
)
from tests.integration.search.test_search_status_route_writes import _sql, _writes
from tests.integration.search.test_search_status_validation_transitions import _lifetime

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]

_FAULTS = (
    "missing_receipt",
    "source_set_hmac",
    "result_hmac",
    "missing_route_index",
    "changed_current_revision",
    "missing_route_source",
)
_HMAC_FIELDS = {
    "source_set_hmac": "source_set_commitment",
    "result_hmac": "result_commitment",
}


@contextmanager
def _observe_no_reentry(monkeypatch, owner):
    """Forward actual producers; never replace services or their outcomes."""
    calls = {name: [] for name in ("provider", "reasoner", "retry", "receipt_bind")}
    search = OpenAISearch.search
    answer = OpenAISearchReasoner.answer
    retry = _OperationHandoff.status_retry
    repository_type = type(owner.repository)
    receipt_bind = repository_type.bind_receipt_in_uow

    async def searching(self, *args, **kwargs):
        calls["provider"].append(True)
        return await search(self, *args, **kwargs)

    async def answering(self, *args, **kwargs):
        calls["reasoner"].append(True)
        return await answer(self, *args, **kwargs)

    def retrying(self, *args, **kwargs):
        calls["retry"].append(True)
        return retry(self, *args, **kwargs)

    def binding(self, *args, **kwargs):
        calls["receipt_bind"].append(True)
        return receipt_bind(self, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(OpenAISearch, "search", searching)
        patch.setattr(OpenAISearchReasoner, "answer", answering)
        patch.setattr(_OperationHandoff, "status_retry", retrying)
        patch.setattr(repository_type, "bind_receipt_in_uow", binding)
        yield calls


async def _inject_one_persisted_fault(database, owner, permit, prepared, fault):
    """Fault injection AFTER genuine commit; these writes never mint authority."""
    route = prepared.draft.route
    expected = prepared.expected_receipt
    receipt_key = receipts.search_receipt_key_for_turn(route.turn_id)
    route_key = SqlSearchRouteAuthorizations._key(route.route_authorization_id)
    evidence = owner.evidence
    captured_now = prepared.captured_now

    def corrupt(db):
        if fault in _HMAC_FIELDS:
            field = _HMAC_FIELDS[fault]
            raw = db.exec_driver_sql(
                "SELECT value_json FROM runtime_settings WHERE key=?", (receipt_key,)
            ).scalar_one()
            assert raw.encode() == canonical_bytes(expected)
            original = json.loads(raw)
            changed = json.loads(raw)
            digest = base64.b64decode(changed[field]["value_b64"], validate=True)
            assert len(digest) == 32
            changed[field]["value_b64"] = base64.b64encode(
                bytes([digest[0] ^ 1]) + digest[1:]
            ).decode("ascii")
            encoded = canonical_mapping_bytes(changed)
            parsed = receipts.parse_persisted_search_receipt(encoded.decode())
            assert canonical_bytes(parsed) == encoded != canonical_bytes(expected)
            # Exactly one HMAC value differs: all IDs, counts, timestamps,
            # key identifiers, algorithms and the other commitment are retained.
            restored = json.loads(encoded)
            restored[field]["value_b64"] = original[field]["value_b64"]
            assert restored == original
            result = db.exec_driver_sql(
                "UPDATE runtime_settings SET value_json=? WHERE key=?",
                (encoded.decode(), receipt_key),
            )
            assert result.rowcount == 1
            # The general source verifier lacks the private draft and accepts
            # this intact financial/ID/count shape. The actual committed store
            # must reject it through its full canonical/HMAC verification.
            proof = receipts.verify_persisted_search_receipt_in_uow(
                db,
                route=route,
                budget_evidence=evidence,
                now=captured_now,
            )
            assert proof is not None and proof.receipt_id == expected.receipt_id
            assert proof.provider_call_id == permit._sources.provider_call_id
            assert proof.cost_ledger_id == permit._sources.cost_ledger_id
        elif fault in {"missing_receipt", "missing_route_source"}:
            target = receipt_key if fault == "missing_receipt" else route_key
            # runtime_settings has no referenced FK from status projections;
            # deleting exactly this source does not cascade into other sources.
            result = db.exec_driver_sql("DELETE FROM runtime_settings WHERE key=?", (target,))
            assert result.rowcount == 1
        elif fault == "missing_route_index":
            result = db.exec_driver_sql(
                "DELETE FROM search_status_route_index WHERE household_id=? "
                "AND operation_id=? AND admission_sequence=? AND route_authorization_id=? "
                "AND revision=? AND receipt_id=?",
                (
                    permit._key.household_id.bytes,
                    permit._key.operation_id.bytes,
                    permit._key.admission_sequence,
                    route.route_authorization_id.bytes,
                    permit._expected_revision + 1,
                    expected.receipt_id.bytes,
                ),
            )
            assert result.rowcount == 1
        else:
            assert fault == "changed_current_revision"
            # Revision is constrained to a nonnegative SQL integer. Increment
            # this exact terminal row; keep the route index and every other
            # current column intact so this is an isolated revision mismatch.
            result = db.exec_driver_sql(
                "UPDATE search_status_current SET revision=revision+1 "
                "WHERE household_id=? AND operation_id=? AND admission_sequence=? "
                "AND route_authorization_id=? AND revision=? AND receipt_id=?",
                (
                    permit._key.household_id.bytes,
                    permit._key.operation_id.bytes,
                    permit._key.admission_sequence,
                    route.route_authorization_id.bytes,
                    permit._expected_revision + 1,
                    expected.receipt_id.bytes,
                ),
            )
            assert result.rowcount == 1

    async with database.factory() as original:
        await original.run_sync(corrupt)
        await original.commit()
    assert original.transaction_outcome.state == "committed"
    assert original.transaction_outcome.exit_complete


@pytest.mark.parametrize("decision", _DECISIONS)
@pytest.mark.parametrize("fault", _FAULTS)
async def test_committed_receipt_fault_rejects_without_repair(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    decision,
    fault,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        route, sources = await _validated(database, owner)
        store, _, _, originals = _stores(database, owner)
        draft = _draft(route, owner.clock.now(), decision)
        permit, prepared = await _prepare(owner, store, draft, sources, originals)
        with _lose_after_native_exit(monkeypatch, originals) as lost, pytest.raises(_LostDelivery):
            await _record(store, owner, draft, permit)
        assert lost == [originals[-1]]
        _outcome(owner, originals, permit, "committed")
        committed_original = originals[-1]
        persisted = await store.load_for_turn(route.turn_id)
        await _assert_bound(database, owner, permit, prepared, persisted)
        authentic_cursor = _cursor(owner)
        authentic_input = permit._receipt_input
        intact = await _snapshot(database)

        await _inject_one_persisted_fault(database, owner, permit, prepared, fault)
        after_fault = await _snapshot(database)
        assert after_fault != intact
        changed_table = (
            "search_status_route_index"
            if fault == "missing_route_index"
            else "search_status_current"
            if fault == "changed_current_revision"
            else "runtime_settings"
        )
        assert tuple(row for row in after_fault if row[0] != changed_table) == tuple(
            row for row in intact if row[0] != changed_table
        )
        old_rows, new_rows = dict(intact)[changed_table], dict(after_fault)[changed_table]
        removed = tuple(row for row in old_rows if row not in new_rows)
        added = tuple(row for row in new_rows if row not in old_rows)
        assert len(removed) == 1
        assert len(added) == (0 if fault.startswith("missing_") else 1)
        assert _cursor(owner) == authentic_cursor
        owner.clock.advance(timedelta(minutes=11))
        count = len(originals)
        with (
            _sql(database) as sql,
            _observe_boundaries(monkeypatch, originals) as calls,
            _observe_no_reentry(monkeypatch, owner) as effects,
            pytest.raises(PermissionError),
        ):
            await store._resume_receipt(handoff=owner.handoff, record=owner.record)
        assert _writes(sql) == []
        assert calls["prepare"] == calls["clock"] == []
        assert calls["claim"] == calls["bind"] == calls["ack"] == []
        assert all(values == [] for values in effects.values())
        if fault in _HMAC_FIELDS:
            _assert_rebuilt(calls, _ROOT_A, read_only=True)
        assert len(originals) == count + 1
        read_original = originals[-1]
        assert read_original is not committed_original
        assert read_original.transaction_outcome.state == "rolled_back"
        assert read_original.transaction_outcome.exit_complete
        assert calls["lookup"][0] == ((permit, "committed"), count, True)
        assert await _snapshot(database) == after_fault
        assert _cursor(owner) == authentic_cursor
        retained, outcome = owner.handoff._status_receipt_attempt(owner.record)
        assert retained is permit and outcome == "committed"
        assert permit._receipt_input == authentic_input
        assert receipts._receipt_from_input(authentic_input) == prepared
        assert committed_original.transaction_outcome.state == "committed"
        assert committed_original.transaction_outcome.exit_complete
        assert _cursor(owner)[4] is False
        # Leave corruption in place. _lifetime only drains actual originals and
        # releases body ownership; it does not assert or fabricate cleanup success.
