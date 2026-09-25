"""Transferred coherent same-ID receipt financial-baseline regressions.

Eight cases. Authenticated adversarial fixture substitutions are not positive
authorization provenance. Runtime evidence is recorded separately in the
implementation report.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import fields
from datetime import timedelta

import pytest
from tuntun_contracts.base import canonical_bytes
from tuntun_contracts.budget import WebSearchUsageUnits
from tuntun_core.services.budget.pricing import Pricing
from tuntun_core.services.search import receipts
from tuntun_core.services.search.route_authorization import _require_issued_route_source_in_uow
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage

from tests.fixtures.search_status_owned import _cursor
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)
from tests.integration.search.test_search_status_receipt_integrity import _observe_no_reentry
from tests.integration.search.test_search_status_receipt_signing import (
    _DECISIONS,
    _assert_bound,
    _draft,
    _lose_after_native_exit,
    _LostDelivery,
    _observe_boundaries,
    _outcome,
    _prepare,
    _receipt_inserts,
    _record,
    _resume,
    _stores,
    _validated,
)
from tests.integration.search.test_search_status_route_writes import _sql, _writes
from tests.integration.search.test_search_status_validation_transitions import _lifetime

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


@contextmanager
def _retain_genuine_alternative_usage(monkeypatch, evidence):
    """Sign both fixtures during actual setup, before finish/settle/prepare.

    Forward the real producer for the original usage without changing its result.
    The second call uses that SAME producer, key and current setup clock for the
    same route/call, with a smaller genuine billable usage. Only the original is
    persisted by normal setup. No clock rewind, post-prepare attestation, verifier
    replacement, new evidence authority or fabricated commitment is involved.
    """
    attest = evidence.attest_provider_usage
    retained = []

    def forward(**kwargs):
        original = attest(**kwargs)
        assert original.billable_usage == WebSearchUsageUnits(
            category="web_search", input_tokens=1, output_tokens=1, web_search_calls=1
        )
        alternative = attest(
            **{
                **kwargs,
                "billable_usage": WebSearchUsageUnits(
                    category="web_search", input_tokens=1, output_tokens=0, web_search_calls=1
                ),
            }
        )
        assert alternative.observed_at == original.observed_at
        assert alternative.receipt_id != original.receipt_id
        assert alternative.provider_response_commitment != original.provider_response_commitment
        assert alternative.receipt_commitment != original.receipt_commitment
        for name in (
            "provider_call_id",
            "reservation_id",
            "request_id",
            "attempt_id",
            "authorization_id",
            "provider",
            "model",
            "category",
            "accounting_basis",
        ):
            assert getattr(alternative, name) == getattr(original, name)
        assert evidence.require_attested_receipt(original) == evidence.canonical_receipt(original)
        assert evidence.require_attested_receipt(alternative) == evidence.canonical_receipt(
            alternative
        )
        retained.append((original, alternative))
        return original

    with monkeypatch.context() as patch:
        patch.setattr(evidence, "attest_provider_usage", forward)
        yield retained


async def _substitute_coherent_finance(database, owner, permit, prepared, field, usage_pair):
    """Explicit scratch-only adversarial mutation, AFTER the original baseline.

    Prove acceptance through the unchanged actual accounting verifier in this
    transaction AND a fresh read after commit, before testing receipt rejection.
    """
    route = prepared.draft.route
    evidence = owner.evidence
    sources = permit._sources
    original_usage, alternative_usage = usage_pair

    def verify(db):
        assert _require_issued_route_source_in_uow(db, route.route_authorization_id) == route
        proof = receipts.verify_search_accounting_in_uow(
            db,
            reservation_id=route.budget_reservation_id,
            household_id=route.household_id,
            turn_id=route.turn_id,
            route=route,
            budget_evidence=evidence,
            now=prepared.captured_now,
        )
        assert (proof.reservation_id, proof.provider_call_id, proof.cost_ledger_id) == (
            sources.reservation_id,
            sources.provider_call_id,
            sources.cost_ledger_id,
        )
        assert (proof.reservation_state, proof.transport_phase, proof.provider_call_outcome) == (
            "settled",
            "finished",
            "succeeded",
        )
        return proof

    def rows(db):
        return {
            table: dict(
                db.exec_driver_sql(f"SELECT * FROM {table} WHERE id=?", (str(identifier),))
                .mappings()
                .one()
            )
            for table, identifier in (
                ("budget_reservations", sources.reservation_id),
                ("provider_calls", sources.provider_call_id),
                ("cost_ledger", sources.cost_ledger_id),
            )
        }

    def substitute(db):
        # Scratch-only coupled adversarial updates retain FK enforcement through
        # native commit; only their checking time is deferred within this original.
        assert db.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
        db.exec_driver_sql("PRAGMA defer_foreign_keys=ON")
        assert db.exec_driver_sql("PRAGMA defer_foreign_keys").scalar_one() == 1
        before = verify(db)
        expected = prepared.expected_receipt
        assert before.settled_at == expected.occurred_at
        assert before.charged_micros_sgd == expected.actual_cost_micro_sgd
        original = rows(db)
        reservation = original["budget_reservations"]
        call = original["provider_calls"]
        assert (
            evidence.require_provider_usage_receipt(
                call, reservation, before.provider_call_finished_at
            )
            == original_usage
        )
        changed = {table: dict(row) for table, row in original.items()}
        if field == "settled_at":
            value = before.settled_at + timedelta(milliseconds=500)
            assert (
                before.provider_call_finished_at
                <= before.settled_at
                < value
                < prepared.captured_now
            )
            # Guard requires all three timestamps to agree. The authenticated
            # usage remains earlier than both valid settlement times.
            changed["budget_reservations"].update(
                settled_at=utc_storage(value), reconciled_at=utc_storage(value)
            )
            changed["cost_ledger"]["settled_at"] = utc_storage(value)
            updated = db.exec_driver_sql(
                "UPDATE budget_reservations SET settled_at=?,reconciled_at=? WHERE id=?",
                (utc_storage(value), utc_storage(value), str(sources.reservation_id)),
            )
            assert updated.rowcount == 1
            updated = db.exec_driver_sql(
                "UPDATE cost_ledger SET settled_at=? WHERE id=? AND reservation_id=?",
                (utc_storage(value), str(sources.cost_ledger_id), str(sources.reservation_id)),
            )
            assert updated.rowcount == 1
        else:
            assert field == "charged_micros_sgd"
            assert parse_utc_storage(call["started_at"]) <= alternative_usage.observed_at
            assert (
                alternative_usage.observed_at
                <= before.provider_call_finished_at
                <= before.settled_at
            )
            # Verify original signed pricing and compute the replacement amount
            # with the SAME production arithmetic used by the genuine guard.
            quote = evidence.require_pricing_snapshot(reservation)
            value = Pricing.amount_from_snapshot(quote, alternative_usage.billable_usage)
            assert 0 < value < before.charged_micros_sgd <= before.reserved_micros_sgd
            assert (
                reservation["estimate_overrun"] == original["cost_ledger"]["estimate_overrun"] == 0
            )
            assert original["cost_ledger"]["hard_cap_exceeded"] == 0
            assert original["cost_ledger"]["conservative_estimate_used"] == 0
            assert original["cost_ledger"]["accounting_basis"] == alternative_usage.accounting_basis
            receipt_json = evidence.require_attested_receipt(alternative_usage)
            usage_json = evidence.canonical_usage(alternative_usage.billable_usage)
            key = alternative_usage.receipt_commitment.key_id
            hmac = alternative_usage.receipt_commitment.value_b64
            changed["budget_reservations"]["charged_micros_sgd"] = value
            changed["provider_calls"].update(
                provider_usage_json=receipt_json,
                provider_usage_receipt_key_id=key,
                provider_usage_receipt_hmac_b64=hmac,
            )
            changed["cost_ledger"].update(
                charged_micros_sgd=value,
                usage_json=usage_json,
                provider_usage_receipt_json=receipt_json,
                provider_usage_receipt_key_id=key,
                provider_usage_receipt_hmac_b64=hmac,
            )
            updated = db.exec_driver_sql(
                "UPDATE provider_calls SET provider_usage_json=?,provider_usage_receipt_key_id=?,"
                "provider_usage_receipt_hmac_b64=? WHERE id=? AND budget_reservation_id=?",
                (
                    receipt_json,
                    key,
                    hmac,
                    str(sources.provider_call_id),
                    str(sources.reservation_id),
                ),
            )
            assert updated.rowcount == 1
            updated = db.exec_driver_sql(
                "UPDATE budget_reservations SET charged_micros_sgd=? WHERE id=?",
                (value, str(sources.reservation_id)),
            )
            assert updated.rowcount == 1
            updated = db.exec_driver_sql(
                "UPDATE cost_ledger SET charged_micros_sgd=?,usage_json=?,"
                "provider_usage_receipt_json=?,provider_usage_receipt_key_id=?,"
                "provider_usage_receipt_hmac_b64=? WHERE id=? AND reservation_id=?",
                (
                    value,
                    usage_json,
                    receipt_json,
                    key,
                    hmac,
                    str(sources.cost_ledger_id),
                    str(sources.reservation_id),
                ),
            )
            assert updated.rowcount == 1
        # Exact full-row comparison rules out incidental ID, price, chronology,
        # transport, cap or policy changes that could explain later rejection.
        assert rows(db) == changed
        after = verify(db)
        assert getattr(after, field) == value != getattr(before, field)
        for descriptor in fields(before):
            if descriptor.name != field:
                assert getattr(after, descriptor.name) == getattr(before, descriptor.name)
        assert db.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
        assert db.exec_driver_sql("PRAGMA foreign_key_check").fetchall() == []
        return after

    async with database.factory() as original:
        substituted = await original.run_sync(substitute)
        await original.commit()
    assert original.transaction_outcome.state == "committed"
    assert original.transaction_outcome.exit_complete
    async with database.factory() as original:
        # No exception expected: general accounting MUST accept coherent finance.
        assert await original.run_sync(
            lambda db: (
                db.exec_driver_sql("PRAGMA foreign_keys").scalar_one(),
                db.exec_driver_sql("PRAGMA defer_foreign_keys").scalar_one(),
            )
        ) == (1, 0)
        assert await original.run_sync(verify) == substituted
        await original.rollback()
    assert original.transaction_outcome.state == "rolled_back"
    assert original.transaction_outcome.exit_complete
    return substituted


@pytest.mark.parametrize("decision", _DECISIONS)
@pytest.mark.parametrize("field", ("settled_at", "charged_micros_sgd"))
@pytest.mark.parametrize("stage", ("before_first_record", "committed_delivery_lost"))
async def test_same_id_verified_finance_cannot_replace_sealed_receipt_baseline(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    decision,
    field,
    stage,
):
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        with _retain_genuine_alternative_usage(monkeypatch, owner.evidence) as usage_pairs:
            route, sources = await _validated(database, owner)
        assert len(usage_pairs) == 1
        store, _, _, originals = _stores(database, owner)
        draft = _draft(route, owner.clock.now(), decision)
        permit, prepared = await _prepare(owner, store, draft, sources, originals)
        authentic_input = permit._receipt_input
        expected_bytes = canonical_bytes(prepared.expected_receipt)
        captured_now = prepared.captured_now
        committed_original = None
        if stage == "committed_delivery_lost":
            with (
                _lose_after_native_exit(monkeypatch, originals) as lost,
                pytest.raises(_LostDelivery),
            ):
                await _record(store, owner, draft, permit)
            assert lost == [originals[-1]]
            _outcome(owner, originals, permit, "committed")
            committed_original = originals[-1]
            persisted = await store.load_for_turn(route.turn_id)
            await _assert_bound(database, owner, permit, prepared, persisted)
            assert canonical_bytes(persisted) == expected_bytes
        else:
            assert stage == "before_first_record"
            assert _cursor(owner)[1:5] == (permit._expected_revision, "validating", True, False)
        authentic_cursor = _cursor(owner)
        intact = await _snapshot(database)
        substituted = await _substitute_coherent_finance(
            database, owner, permit, prepared, field, usage_pairs[0]
        )
        # Only the selected baseline field differs in the REAL verified proof.
        assert getattr(substituted, field) != (
            prepared.expected_receipt.occurred_at
            if field == "settled_at"
            else prepared.expected_receipt.actual_cost_micro_sgd
        )
        after_substitution = await _snapshot(database)
        assert after_substitution != intact
        changed_tables = {"budget_reservations", "cost_ledger"}
        if field == "charged_micros_sgd":
            changed_tables.add("provider_calls")
        assert tuple(row for row in after_substitution if row[0] not in changed_tables) == tuple(
            row for row in intact if row[0] not in changed_tables
        )
        for table in changed_tables:
            old_rows, new_rows = dict(intact)[table], dict(after_substitution)[table]
            assert len(tuple(row for row in old_rows if row not in new_rows)) == 1
            assert len(tuple(row for row in new_rows if row not in old_rows)) == 1
        assert _cursor(owner) == authentic_cursor
        owner.clock.advance(timedelta(minutes=11))
        count = len(originals)
        # This specific rejection follows genuine financial acceptance;
        # malformed accounting or a stale timestamp is not this oracle.
        with (
            _sql(database) as sql,
            _observe_boundaries(monkeypatch, originals) as calls,
            _observe_no_reentry(monkeypatch, owner) as effects,
            pytest.raises(PermissionError, match="^search_receipt_settlement_binding$"),
        ):
            if stage == "before_first_record":
                await _record(store, owner, draft, permit)
            else:
                await _resume(store, owner)
        assert _writes(sql) == _receipt_inserts(sql) == []
        assert calls["prepare"] == calls["clock"] == []
        assert all(values == [] for values in effects.values())
        assert len(originals) == count + 1
        rejected_original = originals[-1]
        assert rejected_original.transaction_outcome.state == "rolled_back"
        assert rejected_original.transaction_outcome.exit_complete
        if stage == "before_first_record":
            assert len(calls["bind"]) == len(calls["claim"]) == 1
            assert calls["ack"] == ["rolled_back"]
            _outcome(owner, originals, permit, "rolled_back")
        else:
            assert calls["bind"] == calls["claim"] == calls["ack"] == []
            # Resume lookup and the committed-read lookup both see the genuine
            # same permit and fully exited previous original BEFORE opening read.
            assert calls["lookup"][:2] == [((permit, "committed"), count, True)] * 2
            retained, outcome = owner.handoff._status_receipt_attempt(owner.record)
            assert retained is permit and outcome == "committed"
            assert rejected_original is not committed_original
            assert committed_original.transaction_outcome.state == "committed"
            assert committed_original.transaction_outcome.exit_complete
        assert await _snapshot(database) == after_substitution
        assert _cursor(owner) == authentic_cursor
        assert permit._receipt_input == authentic_input
        retained_prepared = receipts._receipt_from_input(authentic_input)
        assert retained_prepared == prepared
        assert retained_prepared.captured_now == captured_now
        assert canonical_bytes(retained_prepared.expected_receipt) == expected_bytes
        owner.handoff.check(owner.record)
        assert owner.record.phase == "ANSWERING" and owner.record.plan is None
        # Preserve the substituted sources for the no-repair assertion. Lifetime
        # drainage makes no cleanup, production identity/probe or Phase1 claim.
