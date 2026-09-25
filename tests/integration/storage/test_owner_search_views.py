from __future__ import annotations

import asyncio
import threading
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import timedelta, timezone
from typing import Any
from uuid import UUID, uuid4

import pytest
import sqlalchemy as sa
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.adapters.sqlcipher.owner_backup_tokens import BackupTokenCipher
from tuntun_core.adapters.sqlcipher.owner_search_views import SqlOwnerSearchReader
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.api.owner_admin_dtos import (
    OwnerSearchFilter,
    OwnerSearchResultView,
    OwnerSearchView,
)
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.bootstrap.container import build_task1_sqlcipher_uow_factory
from tuntun_core.bootstrap.owner_search_catalog import build_owner_search_catalog
from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1

from tests.identity_support import task1_test_identity_keys
from tests.integration.storage import test_owner_backup_views as backup_support
from tests.integration.storage import test_owner_metadata_views as metadata_support
from tests.integration.storage import test_production_owner_passkeys as auth
from tests.integration.storage.test_owner_approval_views import (
    _exit_after_gate,
    _finish_pending_tasks,
)

pytestmark = pytest.mark.asyncio

_BACKUP_RESULT_PREFIX = "owner_record:backup:"
_UNICODE_OWNER_LABEL = "AI Shalini 花 e\u0301 🌻"
_FOUR_SOURCE_BACKUP_LABEL = "backup-AI_2026.09.20"
_AFTER_PAGE_QUERY = "Needle101"
_AFTER_PAGE_LABEL = "backup-Needle101"
_PUBLIC_BACKUP_PAGE_SIZE = 100


class Clock(auth._MutableClock):
    def monotonic(self) -> float:
        return self.now().timestamp()


@dataclass(frozen=True, slots=True)
class Runtime:
    engine: Any
    factory: Any
    clock: Clock
    keys: Any
    context: OwnerRequestContext
    authority: Any
    reader: SqlOwnerSearchReader
    crypto: ProfileCrypto
    tokens: BackupTokenCipher
    catalog: Any

    @property
    def household(self) -> UUID:
        return self.context.principal.household_id

    @property
    def owner(self) -> UUID:
        return self.context.principal.subject_id


class _InjectedSearchCursor:
    def __init__(
        self,
        underlying: Any,
        mutate: Callable[[list[Any]], list[Any]],
    ) -> None:
        self.underlying = underlying
        self._mutate = mutate
        self.closed = False

    def mappings(self) -> _InjectedSearchCursor:
        return self

    def all(self) -> list[Any]:
        return self._mutate(list(self.underlying.mappings().all()))

    def close(self) -> None:
        try:
            self.underlying.close()
        finally:
            self.closed = True


def _provider_defaults_with_qwen() -> ProviderDefaultsDocumentV1:
    return ProviderDefaultsDocumentV1.model_validate(
        {
            "schema_version": "tuntun.provider-defaults.v1",
            "budget": {
                "timezone": "Asia/Singapore",
                "soft_limit_micros_sgd": 100_000_000,
                "hard_limit_micros_sgd": 150_000_000,
                "reservation_expiry_seconds": 900,
            },
            "providers": {
                "openai": {
                    "sdk_retries": 0,
                    "telemetry_enabled": False,
                    "dedicated_project_required": True,
                    "provider_hard_limit": {
                        "currency": "USD",
                        "interval": "provider_month",
                        "maximum_threshold_micros_usd": 100_000_000,
                        "enforcement_status": "enforcing",
                        "runtime_admin_key_forbidden": True,
                    },
                },
                "qwen": {
                    "enabled": False,
                    "live_shadow": False,
                    "region": "ap-southeast-1",
                    "endpoint_authority_receipt_id": None,
                    "sdk_retries": 0,
                    "runtime_models": ("qwen3.7-plus",),
                    "benchmark_only_models": ("qwen3.7-max",),
                    "maximum_sensitivity": "household",
                },
            },
        },
        strict=True,
    )


@asynccontextmanager
async def _runtime(migrated_database: Any) -> AsyncIterator[Runtime]:
    engine = migrated_database.engine
    household, owner = auth._seed_owner_and_passkey(
        engine,
        ec.generate_private_key(ec.SECP256R1()),
    )
    context = OwnerRequestContext(principal=auth._principal(household, owner))
    auth._seed_admin_session(engine, context.principal)
    auth._seed_webauthn_session_authority(engine, context.principal)

    keys = task1_test_identity_keys()
    clock = Clock()
    crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
    with engine.begin() as tx:
        tx.exec_driver_sql(
            "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
            (
                crypto.seal_display_label(
                    household,
                    owner,
                    context.principal.profile_version,
                    _UNICODE_OWNER_LABEL,
                ),
                str(owner),
            ),
        )

    factory = build_task1_sqlcipher_uow_factory(engine, clock, keys)
    try:
        authority = auth._owner_service(factory, None, clock)
        catalog = build_owner_search_catalog(_provider_defaults_with_qwen())
        reader = SqlOwnerSearchReader(
            household_id=household,
            async_uow_factory=factory,
            clock=clock,
            keys=keys,
            authority=authority,
            catalog=catalog,
        )
        tokens = BackupTokenCipher(
            keys.profile.root_key,
            source_key_id=keys.profile.key_id,
            household_id=household,
        )
        yield Runtime(
            engine=engine,
            factory=factory,
            clock=clock,
            keys=keys,
            context=context,
            authority=authority,
            reader=reader,
            crypto=crypto,
            tokens=tokens,
            catalog=catalog,
        )
    except BaseException as primary:
        try:
            await factory.aclose()
        except BaseException as cleanup:
            primary.add_note(
                f"owner search fixture cleanup raised {type(cleanup).__name__}: {cleanup}"
            )
        raise
    else:
        await factory.aclose()


def _result(
    result_id: str,
    kind: str,
    label: str,
    target_route: str,
) -> OwnerSearchResultView:
    validated = OwnerSearchResultView.model_validate(
        {
            "result_id": result_id,
            "kind": kind,
            "label": label,
            "target_route": target_route,
            "description": None,
        },
        strict=True,
    )
    return validated.model_copy(update={"label": label})


def _backup_handle(result: OwnerSearchResultView) -> str:
    assert result.result_id.startswith(_BACKUP_RESULT_PREFIX)
    handle = result.result_id.removeprefix(_BACKUP_RESULT_PREFIX)
    assert handle.startswith("backh_v1_")
    assert len(handle) == 81
    return handle


async def test_four_source_projection_preserves_unicode_and_decodes_real_backup_handle(
    migrated_database: Any,
) -> None:
    async with _runtime(migrated_database) as rt:
        backup_id = UUID("00000000-0000-4000-8000-000000000501")
        backup_support._insert_complete(
            rt,
            backup_id,
            label=_FOUR_SOURCE_BACKUP_LABEL,
        )

        assert tuple(provider.provider for provider in rt.catalog.providers) == (
            "openai",
            "qwen",
        )
        observed = await rt.reader.search(rt.context, OwnerSearchFilter(query="AI", limit=8))

        assert len(observed.results) == 4
        backup_result = observed.results[3]
        handle = _backup_handle(backup_result)
        assert rt.tokens.open_handle(rt.context, handle) == backup_id
        assert str(backup_id) not in observed.model_dump_json()
        assert observed == OwnerSearchView(
            query="AI",
            results=(
                _result("route:ai-budget", "route", "AI & budget", "ai-budget"),
                _result(
                    f"owner_record:profile:{rt.owner}",
                    "owner_record",
                    _UNICODE_OWNER_LABEL,
                    "people-identity",
                ),
                _result(
                    "owner_record:provider:openai",
                    "owner_record",
                    "OpenAI",
                    "ai-budget",
                ),
                _result(
                    f"{_BACKUP_RESULT_PREFIX}{handle}",
                    "owner_record",
                    _FOUR_SOURCE_BACKUP_LABEL,
                    "backups",
                ),
            ),
            truncated=False,
        )
        assert observed.results[1].label.encode("utf-8") == _UNICODE_OWNER_LABEL.encode("utf-8")


async def test_match_after_public_backup_page_one_is_found_in_full_corpus(
    migrated_database: Any,
) -> None:
    async with _runtime(migrated_database) as rt:
        match_id = UUID(int=50_000 + _PUBLIC_BACKUP_PAGE_SIZE)
        for index in range(_PUBLIC_BACKUP_PAGE_SIZE + 1):
            backup_id = UUID(int=50_000 + index)
            backup_support._insert_complete(
                rt,
                backup_id,
                created_at=auth._NOW - timedelta(days=1, seconds=index),
                label=(
                    _AFTER_PAGE_LABEL
                    if index == _PUBLIC_BACKUP_PAGE_SIZE
                    else f"backup-page-{index:03d}"
                ),
            )

        observed = await rt.reader.search(
            rt.context,
            OwnerSearchFilter(query=_AFTER_PAGE_QUERY, limit=8),
        )

        assert len(observed.results) == 1
        only_result = observed.results[0]
        handle = _backup_handle(only_result)
        assert rt.tokens.open_handle(rt.context, handle) == match_id
        assert str(match_id) not in observed.model_dump_json()
        assert observed == OwnerSearchView(
            query=_AFTER_PAGE_QUERY,
            results=(
                _result(
                    f"{_BACKUP_RESULT_PREFIX}{handle}",
                    "owner_record",
                    _AFTER_PAGE_LABEL,
                    "backups",
                ),
            ),
            truncated=False,
        )


@pytest.mark.parametrize("source", ("profiles", "backups"))
async def test_active_profile_and_backup_overflow_fail_whole_read(
    migrated_database: Any, source: str
) -> None:
    async with _runtime(migrated_database) as rt:
        if source == "profiles":
            for index in range(15):
                metadata_support._profile(rt, label=f"AI person {index}")
        else:
            for index in range(256):
                backup_support._insert_complete(
                    rt, UUID(int=100_000 + index), label=f"backup-AI-{index}"
                )
        healthy = await rt.reader.search(rt.context, OwnerSearchFilter(query="AI", limit=8))
        assert healthy.truncated is True
        if source == "profiles":
            metadata_support._profile(rt, label="AI sentinel")
        else:
            backup_support._insert_complete(rt, UUID(int=100_256), label="backup-AI-sentinel")
        for query in ("AI", "   ", "unmatched"):
            with pytest.raises(PermissionError, match="^owner_search_unavailable$"):
                await rt.reader.search(rt.context, OwnerSearchFilter(query=query))


async def test_inactive_revoked_and_cross_household_profiles_are_not_decrypted(
    migrated_database: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with _runtime(migrated_database) as rt:
        other_household = uuid4()
        with rt.engine.begin() as tx:
            tx.exec_driver_sql(
                "INSERT INTO households (id,display_label_ciphertext,timezone,created_at) "
                "VALUES (?,?,?,?)",
                (str(other_household), b"synthetic", "Asia/Singapore", auth.utc_storage(auth._NOW)),
            )
        hidden = (
            metadata_support._profile(rt, active=0),
            metadata_support._profile(rt, active=0, revoked=auth._NOW),
            metadata_support._profile(rt, household=other_household),
        )
        with rt.engine.begin() as tx:
            for subject in hidden:
                tx.exec_driver_sql(
                    "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
                    (b"corrupt", str(subject)),
                )
        decrypted: list[UUID] = []
        original = ProfileCrypto.open_display_label

        def observed(self: Any, household: UUID, subject: UUID, *args: Any) -> str:
            decrypted.append(subject)
            return original(self, household, subject, *args)

        monkeypatch.setattr(ProfileCrypto, "open_display_label", observed)
        value = await rt.reader.search(rt.context, OwnerSearchFilter(query="Shalini"))
        assert [item.label for item in value.results] == [_UNICODE_OWNER_LABEL]
        assert decrypted == [rt.owner]


async def test_null_label_backups_are_validated_but_not_returned(migrated_database: Any) -> None:
    async with _runtime(migrated_database) as rt:
        for index, state in enumerate(("creating", "failed")):
            backup_id = UUID(int=200_000 + index)
            backup_support._insert_complete(rt, backup_id)
            with rt.engine.begin() as tx:
                tx.exec_driver_sql(
                    "UPDATE managed_backups SET confirmation_label=NULL,manifest_json=NULL,"
                    "manifest_sha256=NULL,archive_id=NULL,state=?,integrity_state=?,"
                    "completed_at=? WHERE backup_id=?",
                    (
                        state,
                        "unavailable" if state == "creating" else "failed",
                        None if state == "creating" else auth.utc_storage(auth._NOW),
                        str(backup_id),
                    ),
                )
        value = await rt.reader.search(rt.context, OwnerSearchFilter(query="backup"))
        assert [item.result_id for item in value.results] == ["route:backups"]
        with rt.engine.begin() as tx:
            tx.exec_driver_sql(
                "UPDATE managed_backups SET integrity_state='verified' WHERE backup_id=?",
                (str(UUID(int=200_000)),),
            )
        with pytest.raises(PermissionError, match="^owner_search_unavailable$"):
            await rt.reader.search(rt.context, OwnerSearchFilter(query="   "))


@pytest.mark.parametrize("corruption", ("label", "aad", "revoked", "manifest", "backup_label"))
@pytest.mark.parametrize("query", ("AI", "   ", "unmatched"))
async def test_corrupt_profile_or_any_backup_row_fails_without_partial_results(
    migrated_database: Any, corruption: str, query: str
) -> None:
    async with _runtime(migrated_database) as rt:
        subject = metadata_support._profile(rt, label="nonmatching person")
        backup_id = uuid4()
        backup_support._insert_complete(rt, backup_id, label="backup-nonmatching")
        with rt.engine.begin() as tx:
            if corruption == "label":
                tx.exec_driver_sql(
                    "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
                    (b"x" * 128, str(subject)),
                )
            elif corruption == "aad":
                tx.exec_driver_sql("UPDATE subjects SET version=2 WHERE id=?", (str(subject),))
            elif corruption == "revoked":
                tx.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
                tx.exec_driver_sql(
                    "UPDATE subjects SET revoked_at=? WHERE id=?",
                    (auth.utc_storage(auth._NOW), str(subject)),
                )
                tx.exec_driver_sql("PRAGMA ignore_check_constraints=OFF")
            elif corruption == "manifest":
                tx.exec_driver_sql(
                    "UPDATE managed_backups SET manifest_sha256=? WHERE backup_id=?",
                    ("f" * 64, str(backup_id)),
                )
            else:
                tx.exec_driver_sql(
                    "UPDATE managed_backups SET confirmation_label='invalid' WHERE backup_id=?",
                    (str(backup_id),),
                )
        with pytest.raises(PermissionError, match="^owner_search_unavailable$"):
            await rt.reader.search(rt.context, OwnerSearchFilter(query=query))


@pytest.mark.parametrize("query", ("unknown-no-match", "   "), ids=("no-match", "empty"))
@pytest.mark.parametrize("fault", ("scope", "duplicate", "reversed"))
@pytest.mark.parametrize("source", ("profiles", "backups"))
async def test_returned_search_rows_reject_scope_and_order_before_filtering(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
    source: str,
    fault: str,
    query: str,
) -> None:
    async with _runtime(migrated_database) as rt:
        profile_id = UUID(int=1 if rt.owner.int != 1 else 2)
        metadata_support._profile(rt, subject=profile_id, label="nonmatching profile")
        backup_support._insert_complete(
            rt,
            UUID(int=1),
            label="backup-nonmatching-one",
        )
        backup_support._insert_complete(
            rt,
            UUID(int=2),
            label="backup-nonmatching-two",
        )
        wrong_household = UUID("ffffffff-ffff-4fff-bfff-ffffffffffff")
        assert wrong_household != rt.household
        row_id = "id" if source == "profiles" else "backup_id"
        sql_marker = (
            "FROM subjects WHERE household_id=? AND active=1 "
            if source == "profiles"
            else "FROM managed_backups WHERE household_id=? "
        )
        sql_limit = "LIMIT 17" if source == "profiles" else "LIMIT 257"
        expected = {
            ("profiles", "scope"): "invalid profile metadata scope or time",
            ("profiles", "duplicate"): "search profile order mismatch",
            ("profiles", "reversed"): "search profile order mismatch",
            ("backups", "scope"): "search backup household mismatch",
            ("backups", "duplicate"): "search backup order mismatch",
            ("backups", "reversed"): "search backup order mismatch",
        }[(source, fault)]
        cursors: list[_InjectedSearchCursor] = []
        injections = 0
        rollback_events: list[bool] = []
        real_exec = UnitOfWork.exec_driver_sql

        def mutate(rows: list[Any]) -> list[Any]:
            assert len(rows) >= 2
            first, second = rows[:2]
            assert first[row_id] != second[row_id]
            if fault == "scope":
                changed = dict(first)
                changed["household_id"] = str(wrong_household)
                assert {key: value for key, value in changed.items() if key != "household_id"} == {
                    key: value for key, value in first.items() if key != "household_id"
                }
                return [changed, *rows[1:]]
            if fault == "duplicate":
                return [first, second, second, *rows[2:]]
            return [second, first, *rows[2:]]

        def execute(
            self: UnitOfWork,
            statement: str,
            parameters: tuple[object, ...] | dict[str, object] = (),
        ) -> Any:
            nonlocal injections
            cursor = real_exec(self, statement, parameters)
            if sql_marker not in statement or sql_limit not in statement:
                return cursor
            assert parameters == (str(rt.household),)
            injections += 1
            wrapped = _InjectedSearchCursor(cursor, mutate)
            cursors.append(wrapped)
            return wrapped

        def observed_rollback(connection: Any) -> None:
            del connection
            rollback_events.append(True)

        result: OwnerSearchView | None = None
        before_rollbacks = len(rollback_events)
        sa.event.listen(rt.engine, "rollback", observed_rollback)
        try:
            with monkeypatch.context() as scoped:
                scoped.setattr(UnitOfWork, "exec_driver_sql", execute)
                with pytest.raises(PermissionError, match="^owner_search_unavailable$") as caught:
                    result = await rt.reader.search(
                        rt.context,
                        OwnerSearchFilter(query=query),
                    )
            assert result is None
            assert injections == 1
            assert len(cursors) == 1
            assert cursors[0].closed is True
            assert cursors[0].underlying.closed is True
            assert type(caught.value.__cause__) is ValueError
            assert str(caught.value.__cause__) == expected
            assert len(rollback_events) == before_rollbacks + 1
            assert rt.factory._active_owner is None

            recovered = await rt.reader.search(
                rt.context,
                OwnerSearchFilter(query="AI"),
            )
            assert recovered.results
            assert rt.factory._active_owner is None
        finally:
            sa.event.remove(rt.engine, "rollback", observed_rollback)


async def test_source_enumeration_uses_one_uow_and_never_queries_forbidden_tables(
    migrated_database: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with _runtime(migrated_database) as rt:
        backup_support._insert_complete(rt, uuid4(), label="backup-AI")
        events: list[str] = []
        batches: list[list[str]] = []
        owners: list[Any] = []
        active: list[str] | None = None
        real_run = AsyncUnitOfWork.run_sync

        async def run(self: Any, operation: Any) -> Any:
            nonlocal active
            owners.append(self)
            active = []
            try:
                return await real_run(self, operation)
            finally:
                batches.append(active)
                active = None

        def sql(*args: Any) -> None:
            if active is not None:
                active.append(args[2])

        real_auth = type(rt.authority).require_sole_current_owner_in_uow

        async def authorize(self: Any, *args: Any) -> Any:
            events.append("auth")
            owners.append(args[0])
            return await real_auth(self, *args)

        real_rollback = AsyncUnitOfWork.rollback

        async def rollback(self: Any) -> Any:
            events.append("rollback")
            return await real_rollback(self)

        real_exit = AsyncUnitOfWork.__aexit__

        async def exit_uow(self: Any, *args: Any) -> Any:
            result = await real_exit(self, *args)
            events.append("exit")
            return result

        real_seal = BackupTokenCipher.seal_handle

        def seal(self: Any, *args: Any) -> str:
            events.append("seal")
            return real_seal(self, *args)

        monkeypatch.setattr(AsyncUnitOfWork, "run_sync", run)
        monkeypatch.setattr(type(rt.authority), "require_sole_current_owner_in_uow", authorize)
        monkeypatch.setattr(AsyncUnitOfWork, "rollback", rollback)
        monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", exit_uow)
        monkeypatch.setattr(BackupTokenCipher, "seal_handle", seal)
        sa.event.listen(rt.engine, "before_cursor_execute", sql)
        try:
            result = await rt.reader.search(rt.context, OwnerSearchFilter(query="AI"))
        finally:
            sa.event.remove(rt.engine, "before_cursor_execute", sql)
        assert len(result.results) == 4
        assert len({id(owner) for owner in owners}) == 1
        source_batches = [
            batch for batch in batches if any("LIMIT 257" in statement for statement in batch)
        ]
        assert len(source_batches) == 1
        sources = source_batches[0]
        assert len(sources) == 2
        assert "FROM subjects" in sources[0] and "LIMIT 17" in sources[0]
        assert "FROM managed_backups" in sources[1] and "LIMIT 257" in sources[1]
        assert "ORDER BY id ASC" in sources[0]
        assert "ORDER BY created_at DESC,backup_id DESC" in sources[1]
        for forbidden in (
            "memory",
            "approval",
            "consent",
            "audit",
            "passkey",
            "enrollment",
            "biometric",
            "camera",
            "document",
            "secret",
            "provenance",
        ):
            assert forbidden not in " ".join(sources).lower()
        assert events == ["auth", "auth", "rollback", "exit", "seal"]


async def test_token_is_randomized_current_context_bound_and_uuid_opaque(
    migrated_database: Any,
) -> None:
    async with _runtime(migrated_database) as rt:
        backup_id = uuid4()
        backup_support._insert_complete(rt, backup_id, label="backup-unique")
        values = [
            await rt.reader.search(rt.context, OwnerSearchFilter(query="unique")) for _ in range(2)
        ]
        handles = [_backup_handle(value.results[0]) for value in values]
        assert handles[0] != handles[1]
        for value, handle in zip(values, handles, strict=True):
            assert rt.tokens.open_handle(rt.context, handle) == backup_id
            assert str(backup_id) not in value.model_dump_json()
        for field, replacement in (
            ("admin_session_id", uuid4()),
            ("subject_id", uuid4()),
            ("household_id", uuid4()),
            ("session_version", 2),
            ("owner_generation", 2),
            ("profile_version", 2),
        ):
            context = OwnerRequestContext(
                principal=rt.context.principal.model_copy(update={field: replacement})
            )
            with pytest.raises(PermissionError):
                rt.tokens.open_handle(context, handles[0])
        tampered = handles[0][:-1] + ("A" if handles[0][-1] != "A" else "B")
        with pytest.raises(PermissionError):
            rt.tokens.open_handle(rt.context, tampered)


async def test_wrong_returned_authority_identity_fails_after_snapshot(
    migrated_database: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with _runtime(migrated_database) as rt:
        calls = 0
        real_auth = type(rt.authority).require_sole_current_owner_in_uow

        async def authorize(self: Any, *args: Any) -> Any:
            nonlocal calls
            result = await real_auth(self, *args)
            calls += 1
            if calls == 2:
                return OwnerRequestContext(
                    principal=result.principal.model_copy(update={"subject_id": uuid4()})
                )
            return result

        monkeypatch.setattr(type(rt.authority), "require_sole_current_owner_in_uow", authorize)
        with pytest.raises(PermissionError, match="^owner_search_unavailable$"):
            await rt.reader.search(rt.context, OwnerSearchFilter(query="AI"))
        assert calls == 2


@pytest.mark.parametrize("fence", range(4))
@pytest.mark.parametrize("movement", ("backward", "expired", "naive"))
async def test_backward_or_expired_clock_at_each_fence_never_publishes(
    migrated_database: Any, monkeypatch: pytest.MonkeyPatch, fence: int, movement: str
) -> None:
    async with _runtime(migrated_database) as rt:
        calls = 0

        def now() -> Any:
            nonlocal calls
            index = calls
            calls += 1
            if index == fence:
                if movement == "backward":
                    return auth._NOW - timedelta(microseconds=1)
                if movement == "expired":
                    return rt.context.principal.idle_expires_at
                return auth._NOW.replace(tzinfo=None)
            return auth._NOW

        monkeypatch.setattr(rt.clock, "now", now)
        with pytest.raises(PermissionError, match="^owner_search_unavailable$"):
            await rt.reader.search(rt.context, OwnerSearchFilter(query="AI"))


@pytest.mark.parametrize("phase", ("sql", "terminal_auth", "rollback", "exit", "pre_exit"))
async def test_cancellation_during_sql_terminal_auth_rollback_and_exit_is_owned(
    migrated_database: Any, monkeypatch: pytest.MonkeyPatch, phase: str
) -> None:
    async with _runtime(migrated_database) as rt:
        entered = asyncio.Event()
        released = threading.Event()
        completed = threading.Event()
        exited = asyncio.Event()
        loop = asyncio.get_running_loop()
        calls = 0
        terminal_auth = False
        task: asyncio.Task[Any] | None = None

        def block() -> None:
            loop.call_soon_threadsafe(entered.set)
            if not released.wait(10):
                raise AssertionError("test worker gate timed out")
            completed.set()

        real_auth = type(rt.authority).require_sole_current_owner_in_uow

        async def authorize(self: Any, *args: Any) -> Any:
            nonlocal calls, terminal_auth
            calls += 1
            terminal_auth = calls == 2
            return await real_auth(self, *args)

        def sql(*args: Any) -> None:
            if (phase == "sql" and "LIMIT 17" in args[2]) or (
                phase == "terminal_auth" and terminal_auth and not completed.is_set()
            ):
                block()

        real_rollback = UnitOfWork.rollback

        def rollback(self: Any) -> Any:
            if phase == "rollback" and not completed.is_set():
                block()
            return real_rollback(self)

        real_sync_exit = UnitOfWork.__exit__

        def sync_exit(self: Any, *args: Any) -> Any:
            if phase == "exit":
                block()
            return real_sync_exit(self, *args)

        real_exit = AsyncUnitOfWork.__aexit__

        async def exit_uow(self: Any, *args: Any) -> Any:
            if phase == "pre_exit":
                return await _exit_after_gate(
                    real_exit, self, args, asyncio.Event(), entered=entered, exit_done=exited
                )
            try:
                return await real_exit(self, *args)
            finally:
                exited.set()

        monkeypatch.setattr(type(rt.authority), "require_sole_current_owner_in_uow", authorize)
        monkeypatch.setattr(UnitOfWork, "rollback", rollback)
        monkeypatch.setattr(UnitOfWork, "__exit__", sync_exit)
        monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", exit_uow)
        sa.event.listen(rt.engine, "before_cursor_execute", sql)
        try:
            task = asyncio.create_task(rt.reader.search(rt.context, OwnerSearchFilter(query="AI")))
            await asyncio.wait_for(entered.wait(), 3)
            task.cancel("search cancellation")
            if phase != "pre_exit":
                await asyncio.sleep(0)
                assert not task.done()
            released.set()
            with pytest.raises(asyncio.CancelledError, match="search cancellation"):
                await task
            assert exited.is_set()
            if phase != "pre_exit":
                assert completed.is_set()
            assert rt.factory._active_owner is None
        finally:
            released.set()
            sa.event.remove(rt.engine, "before_cursor_execute", sql)
            await _finish_pending_tasks(task)


@pytest.mark.parametrize("phase", ("auth", "exit", "projection"))
@pytest.mark.parametrize("field", ("query", "limit_type", "session_type"))
async def test_caller_fingerprints_reject_value_and_type_mutation(
    migrated_database: Any, monkeypatch: pytest.MonkeyPatch, phase: str, field: str
) -> None:
    from tuntun_core.adapters.sqlcipher import owner_search_views as views

    async with _runtime(migrated_database) as rt:
        filters = OwnerSearchFilter(query="AI", limit=1)

        def mutate() -> None:
            if field == "query":
                object.__setattr__(filters, "query", "changed")
            elif field == "limit_type":
                object.__setattr__(filters, "limit", True)
            else:
                object.__setattr__(rt.context.principal, "session_version", True)

        if phase == "auth":
            real_auth = type(rt.authority).require_sole_current_owner_in_uow

            async def authorize(self: Any, *args: Any) -> Any:
                result = await real_auth(self, *args)
                mutate()
                return result

            monkeypatch.setattr(type(rt.authority), "require_sole_current_owner_in_uow", authorize)
        elif phase == "exit":
            real_exit = AsyncUnitOfWork.__aexit__

            async def exit_uow(self: Any, *args: Any) -> Any:
                result = await real_exit(self, *args)
                mutate()
                return result

            monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", exit_uow)
        else:
            real_project = views.project_owner_search

            def project(*args: Any) -> Any:
                result = real_project(*args)
                mutate()
                return result

            monkeypatch.setattr(views, "project_owner_search", project)
        with pytest.raises(PermissionError, match="^owner_search_unavailable$"):
            await rt.reader.search(rt.context, filters)


@pytest.mark.parametrize("field", ("authenticated_at", "idle_expires_at", "absolute_expires_at"))
async def test_post_exit_caller_timestamp_must_retain_exact_utc(
    migrated_database: Any, monkeypatch: pytest.MonkeyPatch, field: str
) -> None:
    async with _runtime(migrated_database) as rt:
        real_exit = AsyncUnitOfWork.__aexit__

        async def exit_uow(self: Any, *args: Any) -> Any:
            result = await real_exit(self, *args)
            original = getattr(rt.context.principal, field)
            moved = original.astimezone(timezone(timedelta(hours=1)))
            assert moved == original and moved.utcoffset() != timedelta(0)
            object.__setattr__(rt.context.principal, field, moved)
            return result

        monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", exit_uow)
        with pytest.raises(PermissionError, match="^owner_search_unavailable$"):
            await rt.reader.search(rt.context, OwnerSearchFilter(query="AI"))


async def test_cleanup_failure_preserves_primary_and_secondary_errors(
    migrated_database: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with _runtime(migrated_database) as rt:
        entered = asyncio.Event()
        release = threading.Event()
        loop = asyncio.get_running_loop()
        task: asyncio.Task[Any] | None = None
        secondary = RuntimeError("synthetic close secondary")
        real_exit = UnitOfWork.__exit__

        def exit_with_secondary(self: Any, *args: Any) -> None:
            real_exit(self, *args)
            raise secondary

        def sql(*args: Any) -> None:
            if "LIMIT 17" in args[2]:
                loop.call_soon_threadsafe(entered.set)
                if not release.wait(10):
                    raise AssertionError("test SQL gate timed out")

        monkeypatch.setattr(UnitOfWork, "__exit__", exit_with_secondary)
        sa.event.listen(rt.engine, "before_cursor_execute", sql)
        try:
            task = asyncio.create_task(rt.reader.search(rt.context, OwnerSearchFilter(query="AI")))
            await asyncio.wait_for(entered.wait(), 3)
            task.cancel("primary cancellation")
            release.set()
            with pytest.raises(asyncio.CancelledError, match="primary cancellation") as caught:
                await task
            assert any("synthetic close secondary" in note for note in caught.value.__notes__)
            assert rt.factory._active_owner is None
        finally:
            release.set()
            sa.event.remove(rt.engine, "before_cursor_execute", sql)
            await _finish_pending_tasks(task)
