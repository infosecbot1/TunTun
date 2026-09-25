from __future__ import annotations

from datetime import timedelta
from typing import Any, cast

import pytest
from tuntun_core.domain.profile import ConsentPurpose
from tuntun_core.services.identity.consent import ConsentDenied, ConsentReadService
from tuntun_core.services.identity.runtime import HmacReceiptSigner
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWorkFactory

from tests.fixtures.owner_lockout_custody import owner_original, require_owner_observation
from tests.integration.storage import test_owner_consent_views as consent_support
from tests.owner_lockout_support import _canonical_await

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True),
]
consent_metadata_runtime = consent_support.metadata_runtime


def _direct_reader(rt: Any) -> ConsentReadService:
    assert rt.base.phase == "identity_base"
    assert rt.factory is rt.base.factory is rt.base.custody["factory"]
    assert rt.keys is rt.base.keys and rt.clock is rt.base.clock
    reader = ConsentReadService(
        cast(IdentityUnitOfWorkFactory, rt.factory),
        HmacReceiptSigner(rt.keys.receipt.root_key, key_id=rt.keys.receipt.key_id),
    )
    assert type(reader) is ConsentReadService and reader is not rt.consents
    assert reader._uow_factory is rt.factory
    assert not hasattr(reader, "grant") and not hasattr(reader, "_scope")
    return reader


def _assert_no_read_writes(statements: tuple[str, ...]) -> None:
    assert statements
    assert not any(
        sql.lstrip()
        .upper()
        .startswith(("INSERT", "UPDATE", "DELETE", "REPLACE", "CREATE", "DROP", "ALTER", "COMMIT"))
        for sql in statements
    )


async def _assert_base_owner_in_uow(rt: Any, original: Any) -> None:
    def read(tx: Any) -> Any:
        counts = tuple(
            tx.exec_driver_sql(
                "SELECT (SELECT count(*) FROM owner_lockout_runs),"
                "(SELECT count(*) FROM owner_lockout_qualifications)"
            ).one()
        )
        owner = tuple(
            tx.exec_driver_sql(
                "SELECT subject_id,owner_generation FROM current_owner_authority "
                "WHERE household_id=?",
                (str(rt.household),),
            ).one()
        )
        return counts, owner

    counts, owner = await original.run_sync(read)
    assert counts == (0, 0)
    assert owner == (str(rt.owner), 1)


async def test_direct_consent_reader_authenticates_current_receipt_without_writes(
    consent_metadata_runtime: Any,
) -> None:
    rt = consent_metadata_runtime
    reader = _direct_reader(rt)
    subject = await consent_support._profile(rt, "k2")
    receipt = await consent_support._receipt(rt, subject, child=True)
    now = rt.clock.now()
    before = await _canonical_await(rt.factory, rt.base.snapshot())
    rt.statements.clear()

    async def read_in_original() -> None:
        async with owner_original(rt.factory) as original:
            assert (
                await reader.require_current_in_uow(original, subject, ConsentPurpose.FACE, now)
                == receipt
            )
            current = await reader.assess_current_in_uow(
                original, subject, ConsentPurpose.FACE, now
            )
            assert current.current_receipt == receipt
            assert current.denial_reason is None and current.next_change_at == receipt.expires_at
            latest = await reader.assess_latest_in_uow(original, subject, ConsentPurpose.FACE, now)
            assert latest.state == "granted" and latest.latest_receipt == receipt
            assert latest.observed_at == now and latest.next_change_at == receipt.expires_at
            assert (await original.profiles.get(subject)).current_consent_receipt_ids == ()
            await _assert_base_owner_in_uow(rt, original)
            await original.rollback()
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete

    await _canonical_await(rt.factory, read_in_original())
    assert (
        await _canonical_await(
            rt.factory,
            reader.require_current_hmac_valid(rt.household, subject, ConsentPurpose.FACE, now),
        )
        == receipt
    )
    read_statements = tuple(rt.statements)
    _assert_no_read_writes(read_statements)
    assert await _canonical_await(rt.factory, rt.base.snapshot()) == before
    require_owner_observation(rt.base.custody)


async def test_direct_consent_reader_rejects_corrupt_latest_without_older_fallback(
    consent_metadata_runtime: Any,
) -> None:
    rt = consent_metadata_runtime
    reader = _direct_reader(rt)
    subject = await consent_support._profile(rt, "k2")
    now = rt.clock.now()
    older = await consent_support._receipt(
        rt, subject, child=True, created_at=now - timedelta(hours=1)
    )
    # Demonstrate that the older row is genuinely eligible before a later row exists.
    assert (
        await _canonical_await(
            rt.factory, reader.require_current(subject, ConsentPurpose.FACE, now)
        )
        == older
    )
    latest = await consent_support._receipt(rt, subject, child=True)
    assert latest.id != older.id and latest.created_at > older.created_at
    assert (
        await _canonical_await(
            rt.factory, reader.require_current(subject, ConsentPurpose.FACE, now)
        )
        == latest
    )
    assert len(latest.receipt_hmac) == 32
    corrupted = bytes((latest.receipt_hmac[0] ^ 1,)) + latest.receipt_hmac[1:]

    def corrupt_latest(tx: Any) -> int:
        return tx.exec_driver_sql(
            "UPDATE consent_receipts SET receipt_hmac=? WHERE id=?",
            (corrupted, str(latest.id)),
        ).rowcount

    assert await consent_support._write(rt, corrupt_latest) == 1
    before = await _canonical_await(rt.factory, rt.base.snapshot())
    rt.statements.clear()

    async def denied_reads() -> None:
        async with owner_original(rt.factory) as original:
            for method in (
                reader.require_current_in_uow,
                reader.assess_current_in_uow,
                reader.assess_latest_in_uow,
            ):
                with pytest.raises(ConsentDenied, match="^consent_receipt_hmac_invalid$"):
                    await method(original, subject, ConsentPurpose.FACE, now)
            assert (await original.profiles.get(subject)).current_consent_receipt_ids == ()
            await _assert_base_owner_in_uow(rt, original)
            await original.rollback()
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete

    await _canonical_await(rt.factory, denied_reads())
    read_statements = tuple(rt.statements)
    _assert_no_read_writes(read_statements)
    assert await _canonical_await(rt.factory, rt.base.snapshot()) == before
    require_owner_observation(rt.base.custody)
