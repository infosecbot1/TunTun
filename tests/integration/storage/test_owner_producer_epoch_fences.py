from __future__ import annotations

import asyncio
import hashlib
from contextlib import asynccontextmanager
from uuid import uuid4

import pytest
from tuntun_contracts.policy import AuthenticationResponse
from tuntun_core.api.auth_dtos import PasskeyOptionsRequest
from tuntun_core.services.auth import owner_passkeys
from tuntun_core.services.auth.local_presence import LocalConsoleObservation
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.owner_lockout_custody import (
    owner_custody_for,
    owner_original,
    require_owner_observation,
)
from tests.integration.storage.test_owner_recovery_runtime import PIN
from tests.owner_lockout_support import (
    _canonical_await,
    _canonical_options_challenge,
    _canonical_sql,
    _settle_worker,
    _tracked_worker,
)

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = pytest.mark.asyncio


def _producer(case, producer):
    if producer == "login":
        service = case.old_canonical.service
        return service, lambda: service.create_passkey_options(PasskeyOptionsRequest())
    service = case.services.local_presence
    binding = case.old_local.presence.binding
    if producer == "adult":
        assert case.preserved_rows is not None
        binding = binding.model_copy(
            update={
                "subject_id": case.preserved_rows.adult_id,
                "proposal_id": uuid4(),
                "idempotency_key": uuid4(),
            }
        )
    console = LocalConsoleObservation(True, False, False, True, "synthetic-epoch-fence")
    return service, lambda: service.issue(console, binding)


def _observe_crypto(patch, service, producer, generated):
    target = service._verifier if producer == "login" else service._authority
    method = "authentication_options" if producer == "login" else "sign"
    real = getattr(target, method)

    def observe(*args, **kwargs):
        result = real(*args, **kwargs)
        generated.append(result)
        return result

    patch.setattr(target, method, observe)


async def _assert_product(case, producer, result):
    if producer != "login":
        before = await case.snapshot()
        assert (
            await _canonical_await(
                case.factory, case.services.local_presence.verify(result, result.binding)
            )
            == result
        )

        async def consume():
            async with owner_original(case.factory) as original:
                await case.services.local_presence.consume_verified_in_uow(original, result)
                await original.rollback()
            assert original.transaction_outcome.state == "rolled_back"
            assert original.transaction_outcome.exit_complete
            assert original.terminal_release_complete

        await _canonical_await(case.factory, consume())
        assert await case.snapshot() == before
        return
    digest = hashlib.sha256(_canonical_options_challenge(result)).digest()

    async def inspect():
        async with owner_original(case.factory) as original:
            record = await original.webauthn_challenges.find_open_by_challenge_hash_in_uow(
                "login", digest, now=case.clock.now()
            )
            assert record.subject_id is None and record.admin_session_id is None
            assert record.session_version is None and record.consumed_at is None
            assert record.capability == "owner_admin"
            case.old_canonical.service._require_challenge_integrity(record)
            await original.rollback()
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete

    await _canonical_await(case.factory, inspect())


@pytest.mark.parametrize(
    ("producer", "lockout_case"),
    [("login", "pending_action"), ("presence", "pending_action"), ("adult", "preservation")],
    indirect=["lockout_case"],
)
async def test_producer_cannot_recreate_old_owner_authority_after_retirement(
    lockout_case, monkeypatch, producer
):
    case = lockout_case
    service, produce = _producer(case, producer)
    generated, originals, reserve_calls = [], [], []
    entered, release = asyncio.Event(), asyncio.Event()
    real_make = type(case.factory).__call__
    real_reserve = owner_passkeys._reserve_webauthn_challenge_slot
    worker = None

    @asynccontextmanager
    async def delayed_writer():
        entered.set()
        await asyncio.wait_for(release.wait(), 10)
        async with real_make(case.factory) as original:
            originals.append(original)
            yield original

    def make_after_crypto(factory):
        if factory is case.factory and asyncio.current_task() is worker and generated:
            return delayed_writer()
        return real_make(factory)

    def reserve(*args, **kwargs):
        reserve_calls.append(kwargs)
        return real_reserve(*args, **kwargs)

    with monkeypatch.context() as patch:
        _observe_crypto(patch, service, producer, generated)
        patch.setattr(type(case.factory), "__call__", make_after_crypto)
        patch.setattr(owner_passkeys, "_reserve_webauthn_challenge_slot", reserve)
        worker = _tracked_worker(case.factory, produce())
        primary = None
        try:
            await asyncio.wait_for(entered.wait(), 10)
            assert len(generated) == 1 and originals == []
            replacement = await _canonical_await(
                case.factory, case.committer.finish(case.run_id, case.proof)
            )
            assert replacement.state == "replacement_committed"
            assert await case.canonical_counts() == (1, 1, 2)
            before = await case.snapshot()
            release.set()
            if producer == "adult":
                result = await asyncio.wait_for(asyncio.shield(worker), 10)
                assert result.subject_id == case.preserved_rows.adult_id
            else:
                with pytest.raises(
                    PermissionError, match="^owner_lockout_recovery_generation_changed$"
                ):
                    await asyncio.wait_for(asyncio.shield(worker), 10)
                assert await case.snapshot() == before
                assert reserve_calls == []
            assert len(originals) == 1 and originals[0].terminal_release_complete
            assert originals[0].transaction_outcome.exit_complete
            assert originals[0].transaction_outcome.state == (
                "committed" if producer == "adult" else "rolled_back"
            )
        except BaseException as error:
            primary = error
            raise
        finally:
            await _settle_worker(case.factory, worker, release, primary)

    # Genuine new work after recovery must remain usable; no old authority is restored.
    current = result if producer == "adult" else await _canonical_await(case.factory, produce())
    await _assert_product(case, producer, current)
    assert await case.canonical_counts() == (1, 1, 2)


@pytest.mark.parametrize("producer", ["login", "presence"])
async def test_owner_producer_requires_existing_epoch_before_crypto(
    lockout_case, monkeypatch, producer
):
    case = lockout_case
    service, produce = _producer(case, producer)
    binding = case.old_local.presence.binding
    assert (
        await _canonical_await(
            case.factory,
            _canonical_sql(
                case.factory,
                lambda tx: (
                    tx.exec_driver_sql(
                        "DELETE FROM owner_admin_recovery_epochs "
                        "WHERE household_id=? AND owner_subject_id=?",
                        (str(binding.household_id), str(binding.subject_id)),
                    ).rowcount
                ),
                commit=True,
            ),
        )
        == 1
    )
    before = dict(await case.snapshot())
    generated = []
    with monkeypatch.context() as patch:
        _observe_crypto(patch, service, producer, generated)
        with pytest.raises(PermissionError, match="^owner_lockout_epoch_invalid$"):
            await _canonical_await(case.factory, produce())
    assert generated == []
    after = dict(await case.snapshot())
    # Login's pre-existing, separately committed admission remains legitimate.
    if producer == "login":
        rows = before["webauthn_rate_limits"]
        assert len(rows) == 1
        source, window, _last_request, count = rows[0]
        before["webauthn_rate_limits"] = (
            (source, window, utc_storage(case.clock.now()), count + 1),
        )
    assert after == before


def _consumer_race(case, consumer):
    if consumer == "pin":
        service = case.services.authentication
        response = AuthenticationResponse(
            challenge_id=case.old_local.open_pin.challenge_id,
            response=PIN,
            occurred_at=case.clock.now(),
        )

        def require_verified(args, kwargs, result):
            credential, secret = args
            assert kwargs == {}
            assert credential.credential_id == case.pin_id
            assert credential.factor == "pin"
            assert credential.verifier_scheme.startswith("argon2id-v1$")
            assert secret == PIN
            assert result.verified is True
            assert result.replacement is None

        return (
            service,
            "_verify_credential_response",
            lambda: service.verify(response),
            require_verified,
            "authentication_challenge_not_open",
            "committed",
        )

    old = case.canonical_consumers
    assert old is not None
    service = case.old_canonical.service
    if consumer == "login_assertion":

        def require_verified(args, kwargs, result):
            assertion, challenge, credential = args
            assert kwargs == {}
            assert assertion == old.login_request.assertion
            assert challenge == case.old_canonical.open_login.challenge_bytes
            assert credential == old.credential
            assert credential.sign_count == 1
            assert result.user_verified is True
            assert result.new_sign_count == 2
            assert result.credential_id == credential.credential_id_bytes

        return (
            service,
            "_verify_assertion",
            lambda: service.verify_passkey_assertion(old.login_request),
            require_verified,
            "webauthn_challenge_consumed",
            "rolled_back",
        )

    assert consumer == "registration"

    def require_verified(args, kwargs, result):
        assert args == ()
        assert kwargs == {
            "attestation": old.registration_request.attestation,
            "expected_challenge": old.registration_challenge.challenge_bytes,
            "expected_user_handle": old.credential.user_handle,
        }
        assert result.user_verified is True
        assert result.credential_id == b"old pending owner registration"
        assert result.sign_count == 0

    return (
        service._verifier,
        "verify_registration",
        lambda: service.verify_passkey_registration(old.registration_request, old.context),
        require_verified,
        "current_owner_authority_required",
        "rolled_back",
    )


@pytest.mark.parametrize(
    ("consumer", "lockout_case"),
    [
        ("login_assertion", "canonical_consumers"),
        ("registration", "canonical_consumers"),
        ("pin", "pending_action"),
    ],
    indirect=["lockout_case"],
)
async def test_retirement_wins_after_real_crypto_before_consumer_final_writer(
    lockout_case, monkeypatch, consumer
):
    case = lockout_case
    target, method, consume, require_verified, denial, outcome = _consumer_race(case, consumer)
    verified, originals = [], []
    entered, release = asyncio.Event(), asyncio.Event()
    real_crypto = getattr(target, method)
    # Capture the fixture's currently installed allocation observer, not an
    # unobserved factory implementation or a new factory.
    real_make = type(case.factory).__call__
    worker = None

    def observe_crypto(*args, **kwargs):
        result = real_crypto(*args, **kwargs)
        require_verified(args, kwargs, result)
        verified.append(result)
        return result

    @asynccontextmanager
    async def delayed_writer():
        entered.set()
        await asyncio.wait_for(release.wait(), 10)
        # Allocate only after release, on the original consumer task, through
        # the captured custody observer. This is the genuine final SQL original.
        async with real_make(case.factory) as original:
            originals.append(original)
            yield original

    def make_after_crypto(factory):
        if factory is case.factory and asyncio.current_task() is worker and verified:
            return delayed_writer()
        return real_make(factory)

    with monkeypatch.context() as patch:
        patch.setattr(target, method, observe_crypto)
        patch.setattr(type(case.factory), "__call__", make_after_crypto)
        worker = _tracked_worker(case.factory, consume())
        primary = None
        try:
            await asyncio.wait_for(entered.wait(), 10)
            assert len(verified) == 1
            assert originals == []
            # Snapshot reads and KDF admission have completed; the final writer
            # has not even allocated an original/native owner.
            require_owner_observation(owner_custody_for(case.factory))

            replacement = await _canonical_await(
                case.factory, case.committer.finish(case.run_id, case.proof)
            )
            assert replacement.state == "replacement_committed"
            assert replacement.revision == 4
            assert await case.canonical_counts() == (1, 1, 2)
            before = await case.snapshot()

            release.set()
            with pytest.raises(PermissionError, match=f"^{denial}$"):
                await asyncio.wait_for(asyncio.shield(worker), 10)

            assert len(originals) == 1
            original = originals[0]
            assert original.terminal_release_complete
            assert original.transaction_outcome is not None
            assert original.transaction_outcome.exit_complete
            assert original.transaction_outcome.state == outcome
            require_owner_observation(owner_custody_for(case.factory))
            assert await case.snapshot() == before
            assert await case.canonical_counts() == (1, 1, 2)
            assert case.factor_validation_calls == 2
            assert case.replacement_insert_calls == 1
        except BaseException as error:
            primary = error
            raise
        finally:
            await _settle_worker(case.factory, worker, release, primary)
