import asyncio
import threading
from dataclasses import replace
from datetime import timedelta, timezone
from uuid import uuid4

import pytest
from tuntun_contracts.base import Commitment
from tuntun_core.adapters.sqlcipher import owner_overview_views as overview_module
from tuntun_core.adapters.sqlcipher.action_repositories import action_repository_facades
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.adapters.sqlcipher.owner_overview_views import SqlOwnerOverviewReader
from tuntun_core.adapters.sqlcipher.prepared_display_crypto import PreparedMutationDisplayCipher
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.domain.profile import ConsentPurpose, ProfileClass
from tuntun_core.services.auth.persistence import PreparedMutationRecord
from tuntun_core.services.identity.consent import applicable_consent_purposes
from tuntun_core.services.storage_time import utc_storage

from tests import owner_lockout_support as lockout_support
from tests.fixtures.owner_lockout_custody import owner_original
from tests.integration.actions.test_action_repository import _persisted
from tests.integration.storage import test_owner_consent_views as consent_support
from tests.integration.storage import test_owner_metadata_views as metadata_support
from tests.integration.storage.test_owner_action_sessions import _replace_candidate

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True),
]
metadata_runtime = metadata_support.persona_metadata_runtime


async def _open_preparation(rt, expiry):
    """Use existing repository writers with synthetic encrypted material."""
    session_id = rt.context.principal.admin_session_id
    now = rt.clock.now()
    proposal = _replace_candidate(
        _persisted(rt.household, rt.owner, session_id, created_at=now, expires_at=expiry),
        origin="admin",
        subject_authority_generation=1,
    )
    prepared_id = uuid4()
    display = PreparedMutationDisplayCipher(
        b"d" * 32, source_key_id="overview-test-display", household_id=rt.household
    ).seal(
        "Synthetic prepared operation",
        prepared_mutation_id=prepared_id,
        proposal_id=proposal.proposal_id,
        admin_session_id=session_id,
    )
    prepared = PreparedMutationRecord(
        id=prepared_id,
        admin_session_id=session_id,
        proposal_id=proposal.proposal_id,
        idempotency_key=proposal.idempotency_key,
        owner_generation=1,
        profile_version=1,
        session_version=1,
        access_mode="loopback",
        lan_origin_generation=None,
        intent_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="overview-test-intent",
            value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        ),
        encrypted_display=display,
        state="open",
        grant_id=None,
        claim_id=None,
        provider_name=None,
        receipt_id=None,
        created_at=now,
        expires_at=expiry,
        executed_at=None,
    )
    async with owner_original(rt.factory) as uow:
        # Bind the same real facade to this original without reopening registration.
        proposals = action_repository_facades()["action_proposals"].bind(uow)
        await proposals.insert(proposal, now=proposal.created_at)
        await uow.prepared_mutations.insert_once_in_uow(prepared, now=now)
        await uow.commit()
    assert uow.transaction_outcome.state == "committed"
    assert uow.transaction_outcome.exit_complete and uow.terminal_release_complete


def _set_clock_now(rt, patch, value):
    # Explicit invalid/backward-time test input on the existing shared object.
    # Never replace the accepted clock or relax FakeClock.advance validation.
    patch.setattr(rt.clock, "now", lambda: value)


@pytest.mark.parametrize("stage", ["auth", "rollback", "worker_exit"])
@pytest.mark.parametrize("earliest", ["consent", "preparation"])
async def test_earliest_real_preparation_or_consent_boundary(
    metadata_runtime, monkeypatch, stage, earliest
):
    with monkeypatch.context() as patch:
        rt = metadata_runtime
        reader = _reader(rt)
        now = rt.clock.now()
        boundary = now + timedelta(seconds=1)
        await consent_support._receipt(
            rt,
            rt.owner,
            expires_at=boundary if earliest == "consent" else boundary + timedelta(seconds=1),
        )
        await lockout_support._canonical_await(
            rt.factory,
            _open_preparation(
                rt, boundary if earliest == "preparation" else boundary + timedelta(seconds=1)
            ),
        )
        initial = await lockout_support._canonical_await(rt.factory, reader.overview(rt.context))
        assert initial.pending_operation_count == 1
        if stage == "auth":
            original = rt.service.require_current_in_uow
            count = 0

            async def authorize(uow, context, checked_at):
                nonlocal count
                result = await original(uow, context, checked_at)
                count += 1
                if count == 2:
                    _set_clock_now(rt, patch, boundary)
                return result

            patch.setattr(rt.service, "require_current_in_uow", authorize)
        elif stage == "rollback":
            original = AsyncUnitOfWork.rollback

            async def rollback(self):
                await original(self)
                _set_clock_now(rt, patch, boundary)

            patch.setattr(AsyncUnitOfWork, "rollback", rollback)
        else:
            original = UnitOfWork.__exit__

            def exit_worker(self, *args):
                result = original(self, *args)
                _set_clock_now(rt, patch, boundary)
                return result

            patch.setattr(UnitOfWork, "__exit__", exit_worker)
        with pytest.raises(PermissionError):
            await lockout_support._canonical_await(rt.factory, reader.overview(rt.context))
        assert rt.factory._active_owner is None


def _reader(rt, **overrides):
    consents = overrides.pop("consents", None)
    values = dict(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        authority=rt.service,
        consents=consent_support._service(rt) if consents is None else consents,
    )
    return SqlOwnerOverviewReader(**{**values, **overrides})


async def test_review_health_does_not_require_optional_grants(metadata_runtime):
    rt = metadata_runtime
    reader = _reader(rt)
    assert (
        await lockout_support._canonical_await(rt.factory, reader.overview(rt.context))
    ).consent_health == "ok"
    await consent_support._receipt(rt, rt.owner, granted=False)
    assert (
        await lockout_support._canonical_await(rt.factory, reader.overview(rt.context))
    ).consent_health == "ok"
    rt.clock.advance(timedelta(seconds=1))
    await consent_support._receipt(
        rt,
        rt.owner,
        created_at=rt.clock.now() - timedelta(microseconds=1),
        expires_at=rt.clock.now(),
    )
    assert (
        await lockout_support._canonical_await(rt.factory, reader.overview(rt.context))
    ).consent_health == "needs_attention"


@pytest.mark.parametrize(
    "state", ["missing", "granted", "revoked", "expired", "not_yet_valid", "authority_changed"]
)
async def test_signed_consent_states(metadata_runtime, state):
    rt = metadata_runtime
    child = await lockout_support._canonical_await(
        rt.factory, metadata_support._accepted_profile(rt, "k2")
    )
    now = rt.clock.now()
    if state != "missing":
        changes = {
            "granted": {},
            "revoked": {"granted": False},
            "expired": {"expires_at": now},
            "not_yet_valid": {"created_at": now + timedelta(seconds=1)},
            "authority_changed": {"guardian_generation": 2},
        }[state]
        await consent_support._receipt(rt, child, child=True, **changes)
    view = await lockout_support._canonical_await(rt.factory, _reader(rt).overview(rt.context))
    assert view.consent_health == (
        "needs_attention" if state in {"expired", "authority_changed"} else "ok"
    )
    assert view.profile_count == view.active_profile_count == 2
    assert view.generated_at == now
    assert view.pending_operation_count == 0


@pytest.mark.parametrize("signed", [False, True])
async def test_complete_applicability_and_inactive_total_without_decryption(
    metadata_runtime, monkeypatch, signed
):
    with monkeypatch.context() as patch:
        rt = metadata_runtime
        classes = {rt.owner: ProfileClass.OWNER}
        for kind in ("adult", "k2", "n1"):
            subject = await lockout_support._canonical_await(
                rt.factory, metadata_support._accepted_profile(rt, kind)
            )
            classes[subject] = ProfileClass(kind)
        await lockout_support._canonical_await(
            rt.factory, metadata_support._accepted_profile(rt, active=0)
        )
        if signed:
            for subject, kind in classes.items():
                for purpose in applicable_consent_purposes(kind):
                    await consent_support._receipt(
                        rt,
                        subject,
                        purpose=purpose,
                        child=kind in {ProfileClass.K2, ProfileClass.N1},
                    )
        service = consent_support._service(rt)
        original = service.assess_latest_in_uow
        observed = []

        async def assess(uow, subject, purpose, now):
            observed.append((uow, subject, purpose, now))
            return await original(uow, subject, purpose, now)

        def forbidden(*args, **kwargs):
            raise AssertionError("overview must not decrypt or commit")

        patch.setattr(service, "assess_latest_in_uow", assess)
        patch.setattr(ProfileCrypto, "open_display_label", forbidden)
        patch.setattr(ProfileCrypto, "open_traits", forbidden)
        patch.setattr(PreparedMutationDisplayCipher, "open", forbidden)
        patch.setattr(AsyncUnitOfWork, "commit", forbidden)
        rt.statements.clear()
        view = await lockout_support._canonical_await(
            rt.factory, _reader(rt, consents=service).overview(rt.context)
        )
        assert (view.profile_count, view.active_profile_count) == (5, 4)
        assert len(observed) == 30
        for subject, kind in classes.items():
            assert tuple(
                row[2] for row in observed if row[1] == subject
            ) == applicable_consent_purposes(kind)
        assert all(row[0] is observed[0][0] and row[3] == view.generated_at for row in observed)
        assert not any(
            sql.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE", "REPLACE"))
            for sql in rt.statements
        )
        assert not any(
            name in sql.lower()
            for sql in rt.statements
            for name in (
                "memory_records",
                "biometric_templates",
                "encrypted_display",
                "encrypted_persona",
                "encrypted_parameters",
            )
        )


async def test_corruption_after_attention_is_not_hidden(metadata_runtime):
    rt = metadata_runtime
    await consent_support._receipt(rt, rt.owner, expires_at=rt.clock.now())
    receipt = await consent_support._receipt(rt, rt.owner, purpose=ConsentPurpose.CLOUD_TTS)

    def corrupt(tx):
        tx.exec_driver_sql(
            "UPDATE consent_receipts SET receipt_hmac=? WHERE id=?", (b"x" * 32, str(receipt.id))
        )

    await lockout_support._canonical_await(
        rt.factory, lockout_support._canonical_sql(rt.factory, corrupt, commit=True)
    )
    with pytest.raises(PermissionError):
        await lockout_support._canonical_await(rt.factory, _reader(rt).overview(rt.context))
    assert rt.factory._active_owner is None


@pytest.mark.parametrize(
    "mutation", ["owner", "profile", "session", "credential", "revocation", "inactive"]
)
async def test_actual_authority_denies_before_overview(metadata_runtime, mutation):
    rt = metadata_runtime
    statements = {
        "owner": ("UPDATE current_owner_authority SET owner_generation=2", ()),
        "profile": ("UPDATE subjects SET version=2 WHERE id=?", (str(rt.owner),)),
        "session": ("UPDATE admin_sessions SET session_version=2", ()),
        "credential": (
            "UPDATE webauthn_credentials SET revoked_at=?",
            (utc_storage(rt.clock.now()),),
        ),
        "revocation": ("UPDATE admin_sessions SET revoked_at=?", (utc_storage(rt.clock.now()),)),
        "inactive": ("UPDATE subjects SET active=0 WHERE id=?", (str(rt.owner),)),
    }

    def mutate(tx):
        tx.exec_driver_sql(*statements[mutation])

    await lockout_support._canonical_await(
        rt.factory, lockout_support._canonical_sql(rt.factory, mutate, commit=True)
    )
    rt.statements.clear()
    with pytest.raises(PermissionError):
        await lockout_support._canonical_await(rt.factory, _reader(rt).overview(rt.context))
    assert not any("prepared_mutations" in sql for sql in rt.statements)


@pytest.mark.parametrize(
    "dependency", ["household_id", "async_uow_factory", "authority", "consents", "clock"]
)
async def test_exact_constructor_dependencies(metadata_runtime, dependency):
    with pytest.raises(TypeError):
        _reader(metadata_runtime, **{dependency: object()})


async def test_real_factory_identity_is_required(metadata_runtime, monkeypatch):
    with monkeypatch.context() as patch:
        rt = metadata_runtime
        patch.setattr(rt.service, "_uow_factory", object())
        with pytest.raises(TypeError):
            _reader(rt)


@pytest.mark.parametrize("stage", ["first_auth", "terminal_auth", "exit"])
async def test_original_context_is_not_replaced_by_mutated_request(
    metadata_runtime, monkeypatch, stage
):
    with monkeypatch.context() as patch:
        rt = metadata_runtime
        reader = _reader(rt)
        calls = 0
        if stage == "exit":
            original = AsyncUnitOfWork.__aexit__

            async def exit_hook(self, *args):
                result = await original(self, *args)
                rt.context.principal.__dict__["session_version"] = 2
                return result

            patch.setattr(AsyncUnitOfWork, "__aexit__", exit_hook)
        else:
            original = rt.service.require_current_in_uow

            async def auth(uow, context, now):
                nonlocal calls
                result = await original(uow, context, now)
                calls += 1
                if calls == (1 if stage == "first_auth" else 2):
                    context.principal.__dict__["session_version"] = 2
                return result

            patch.setattr(rt.service, "require_current_in_uow", auth)
        with pytest.raises(PermissionError):
            await lockout_support._canonical_await(rt.factory, reader.overview(rt.context))
        assert rt.factory._active_owner is None


@pytest.mark.parametrize("case", ["type", "changed", "factory"])
async def test_terminal_authorization_exact_result_and_factory(metadata_runtime, monkeypatch, case):
    with monkeypatch.context() as patch:
        rt = metadata_runtime
        reader = _reader(rt)
        original = rt.service.require_current_in_uow
        calls = 0

        async def auth(uow, context, now):
            nonlocal calls
            result = await original(uow, context, now)
            calls += 1
            if calls == 2:
                if case == "type":
                    return object()
                if case == "changed":
                    return OwnerRequestContext(
                        principal=context.principal.model_copy(update={"session_version": 2})
                    )
                patch.setattr(rt.service, "_uow_factory", object())
            return result

        patch.setattr(rt.service, "require_current_in_uow", auth)
        with pytest.raises(PermissionError):
            await lockout_support._canonical_await(rt.factory, reader.overview(rt.context))
        assert calls == 2 and rt.factory._active_owner is None


@pytest.mark.parametrize("case", ["owner", "credential", "subject"])
async def test_real_terminal_authority_checks_current_sql(metadata_runtime, monkeypatch, case):
    with monkeypatch.context() as patch:
        rt = metadata_runtime
        reader = _reader(rt)
        original = rt.service.require_current_in_uow
        calls = 0
        statements = {
            "owner": ("UPDATE current_owner_authority SET owner_generation=2", ()),
            "credential": (
                "UPDATE webauthn_credentials SET revoked_at=?",
                (utc_storage(rt.clock.now()),),
            ),
            "subject": ("UPDATE subjects SET active=0 WHERE id=?", (str(rt.owner),)),
        }

        async def auth(uow, context, now):
            nonlocal calls
            calls += 1
            if calls == 2:
                statement, parameters = statements[case]

                def inject(tx):
                    tx.exec_driver_sql(statement, parameters)

                await uow.run_sync(inject)
            return await original(uow, context, now)

        patch.setattr(rt.service, "require_current_in_uow", auth)
        with pytest.raises(PermissionError):
            await lockout_support._canonical_await(rt.factory, reader.overview(rt.context))
        assert calls == 2 and rt.factory._active_owner is None


@pytest.mark.parametrize("case", ["empty", "owner_absent", "inactive_owner", "malformed"])
async def test_source_inconsistency_fails_without_success(metadata_runtime, monkeypatch, case):
    with monkeypatch.context() as patch:
        rt = metadata_runtime
        reader = _reader(rt)
        source = {
            "empty": ((), 0, None),
            "owner_absent": (((uuid4(), "adult", True),), 0, None),
            "inactive_owner": (((rt.owner, "owner", False),), 0, None),
            "malformed": (((rt.owner, "owner", True),), True, None),
        }[case]
        patch.setattr(overview_module, "select_owner_overview", lambda *args: source)
        with pytest.raises(PermissionError):
            await lockout_support._canonical_await(rt.factory, reader.overview(rt.context))
        assert rt.factory._active_owner is None


@pytest.mark.parametrize("outcome", ["cancel", "error"])
async def test_rollback_cleanup_fault_never_returns_model(metadata_runtime, monkeypatch, outcome):
    with monkeypatch.context() as patch:
        rt = metadata_runtime
        reader = _reader(rt)
        entered, release = asyncio.Event(), asyncio.Event()
        original = AsyncUnitOfWork.rollback

        async def rollback(self):
            await original(self)
            entered.set()
            await release.wait()
            if outcome == "error":
                raise RuntimeError("synthetic rollback cleanup failure")

        patch.setattr(AsyncUnitOfWork, "rollback", rollback)
        task = None
        try:
            task = lockout_support._tracked_worker(rt.factory, reader.overview(rt.context))
            await asyncio.wait_for(entered.wait(), 3)
            assert not task.done()
            if outcome == "cancel":
                task.cancel()
            release.set()
            with pytest.raises(asyncio.CancelledError if outcome == "cancel" else PermissionError):
                await task
            assert rt.factory._active_owner is None
        finally:
            release.set()
            if task is not None:
                if not task.done():
                    task.cancel()
                await asyncio.gather(task, return_exceptions=True)
                await lockout_support._settle_worker(rt.factory, task, release, None)


@pytest.mark.parametrize("case", ["foreign", "subclass", "boolean_version", "extra", "object"])
async def test_invalid_context_precedes_sql(metadata_runtime, case):
    rt = metadata_runtime

    class Subcontext(OwnerRequestContext):
        pass

    principal = rt.context.principal.model_copy(deep=True)
    if case == "foreign":
        principal.__dict__["household_id"] = uuid4()
    elif case == "boolean_version":
        principal.__dict__["owner_generation"] = True
    elif case == "extra":
        principal.__dict__["unexpected"] = 1
    context = (
        Subcontext(principal=principal)
        if case == "subclass"
        else OwnerRequestContext(principal=principal)
    )
    if case == "object":
        context = object()
    reader = _reader(rt)
    rt.statements.clear()
    with pytest.raises(PermissionError):
        await lockout_support._canonical_await(rt.factory, reader.overview(context))
    assert rt.statements == []


@pytest.mark.parametrize("case", ["subject", "household", "purpose", "observed", "shape"])
async def test_assessment_scope_and_shape(metadata_runtime, monkeypatch, case):
    with monkeypatch.context() as patch:
        rt = metadata_runtime
        service = consent_support._service(rt)
        await consent_support._receipt(rt, rt.owner)
        original = service.assess_latest_in_uow

        async def malformed(uow, subject, purpose, now):
            assessment = await original(uow, subject, purpose, now)
            if purpose is ConsentPurpose.FACE:
                if case == "shape":
                    return object()
                if case == "observed":
                    return replace(assessment, observed_at=now + timedelta(microseconds=1))
                key, value = {
                    "subject": ("subject_id", uuid4()),
                    "household": ("household_id", uuid4()),
                    "purpose": ("purpose", ConsentPurpose.VOICE),
                }[case]
                return replace(
                    assessment,
                    latest_receipt=assessment.latest_receipt.model_copy(update={key: value}),
                )
            return assessment

        patch.setattr(service, "assess_latest_in_uow", malformed)
        with pytest.raises(PermissionError):
            await lockout_support._canonical_await(
                rt.factory, _reader(rt, consents=service).overview(rt.context)
            )


@pytest.mark.parametrize("stage", ["auth", "rollback", "exit"])
@pytest.mark.parametrize(
    "fault", ["consent_expiry", "session_expiry", "backward", "non_utc", "context"]
)
async def test_checks_after_awaited_boundaries(metadata_runtime, monkeypatch, stage, fault):
    with monkeypatch.context() as patch:
        rt = metadata_runtime
        start = rt.clock.now()
        boundary = start + timedelta(seconds=1)
        await consent_support._receipt(rt, rt.owner, expires_at=boundary)
        reader = _reader(rt)

        def cross():
            if fault == "context":
                rt.context.principal.__dict__["session_version"] += 1
            else:
                _set_clock_now(
                    rt,
                    patch,
                    {
                        "consent_expiry": boundary,
                        "session_expiry": rt.context.principal.idle_expires_at,
                        "backward": start - timedelta(microseconds=1),
                        "non_utc": start.astimezone(timezone(timedelta(hours=1))),
                    }[fault],
                )

        if stage == "auth":
            original = rt.service.require_current_in_uow
            calls = []

            async def authorize(uow, context, now):
                result = await original(uow, context, now)
                calls.append(uow)
                if len(calls) == 2:
                    cross()
                return result

            patch.setattr(rt.service, "require_current_in_uow", authorize)
        else:
            method = "rollback" if stage == "rollback" else "__aexit__"
            original = getattr(AsyncUnitOfWork, method)

            async def cleanup(self, *args):
                result = await original(self, *args)
                if self._transaction_lock is rt.factory._transaction_lock:
                    cross()
                return result

            patch.setattr(AsyncUnitOfWork, method, cleanup)
        with pytest.raises(PermissionError):
            await lockout_support._canonical_await(rt.factory, reader.overview(rt.context))
        if stage == "auth":
            assert len(calls) == 2 and calls[0] is calls[1]
        assert rt.factory._active_owner is None


async def test_clock_is_sampled_after_actual_lock_wait(metadata_runtime, monkeypatch):
    with monkeypatch.context() as patch:
        rt = metadata_runtime
        reader = _reader(rt)
        entered, release = asyncio.Event(), asyncio.Event()

        async def hold():
            async with owner_original(rt.factory) as uow:
                entered.set()
                await release.wait()
                await uow.rollback()

        holder = None
        reader_task = None
        queued = asyncio.Event()
        original_acquire = asyncio.Lock.acquire

        async def acquire(lock):
            if lock is rt.factory._transaction_lock and asyncio.current_task() is reader_task:
                assert lock.locked()
                queued.set()
            return await original_acquire(lock)

        patch.setattr(asyncio.Lock, "acquire", acquire)
        try:
            holder = lockout_support._tracked_worker(rt.factory, hold())
            await asyncio.wait_for(entered.wait(), 3)
            reader_task = lockout_support._tracked_worker(rt.factory, reader.overview(rt.context))
            await asyncio.wait_for(queued.wait(), 3)
            assert not reader_task.done()
            rt.clock.advance(rt.context.principal.idle_expires_at - rt.clock.now())
            release.set()
            await holder
            with pytest.raises(PermissionError):
                await reader_task
        finally:
            release.set()
            tasks = [task for task in (holder, reader_task) if task is not None]
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            for task in tasks:
                await lockout_support._settle_worker(rt.factory, task, release, None)


@pytest.mark.parametrize(
    "outcome", ["expiry", "session_expiry", "backward", "non_utc", "cancel", "error"]
)
async def test_actual_worker_exit_finishes_before_publication(
    metadata_runtime, monkeypatch, outcome
):
    with monkeypatch.context() as patch:
        rt = metadata_runtime
        start = rt.clock.now()
        boundary = start + timedelta(seconds=1)
        await consent_support._receipt(rt, rt.owner, expires_at=boundary)
        entered, release = asyncio.Event(), threading.Event()
        loop = asyncio.get_running_loop()
        original = UnitOfWork.__exit__

        def exit_worker(self, *args):
            try:
                if self.engine is rt.base.custody["engine"]:
                    loop.call_soon_threadsafe(entered.set)
                    if not release.wait(5):
                        raise AssertionError("worker exit gate not released")
            except BaseException as gate_error:
                try:
                    original(self, *args)
                except BaseException as cleanup_error:
                    gate_error.add_note(
                        f"real worker exit also failed: {type(cleanup_error).__name__}"
                    )
                raise
            result = original(self, *args)
            if outcome == "error":
                raise RuntimeError("synthetic exit failure")
            return result

        patch.setattr(UnitOfWork, "__exit__", exit_worker)
        task = None
        try:
            task = lockout_support._tracked_worker(rt.factory, _reader(rt).overview(rt.context))
            await asyncio.wait_for(entered.wait(), 3)
            assert not task.done()
            if outcome == "cancel":
                task.cancel()
            else:
                _set_clock_now(
                    rt,
                    patch,
                    {
                        "expiry": boundary,
                        "session_expiry": rt.context.principal.idle_expires_at,
                        "backward": start - timedelta(microseconds=1),
                        "non_utc": start.astimezone(timezone(timedelta(hours=1))),
                        "error": start,
                    }[outcome],
                )
            release.set()
            with pytest.raises(asyncio.CancelledError if outcome == "cancel" else PermissionError):
                await task
            assert rt.factory._active_owner is None
        finally:
            release.set()
            if task is not None:
                if not task.done():
                    task.cancel()
                await asyncio.gather(task, return_exceptions=True)
                await lockout_support._settle_worker(rt.factory, task, release, None)
