from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import pytest
import sqlalchemy as sa
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.bootstrap import action_memory

from scripts import release_ceremony_composition as composition_module
from scripts.release_ceremony_composition import ReleaseCeremonyComposition
from tests.identity_support import task1_test_identity_keys


def _failing_runtime(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    failure_stage: str,
) -> tuple[ReleaseCeremonyComposition, list[AsyncUnitOfWorkFactory], list[bool], RuntimeError]:
    database_path = tmp_path / "synthetic.sqlite"
    database_path.touch()
    engine = sa.create_engine(f"sqlite+pysqlite:///{database_path}")
    factories: list[AsyncUnitOfWorkFactory] = []
    disposals: list[bool] = []
    original_dispose = engine.dispose

    def dispose() -> None:
        disposals.append(not factories or factories[0]._closed)
        original_dispose()

    monkeypatch.setattr(engine, "dispose", dispose)
    monkeypatch.setattr(composition_module.sa, "create_engine", lambda *_a, **_k: engine)
    monkeypatch.setattr(composition_module, "_load_secret_provider", lambda *_a: object())
    monkeypatch.setattr(
        composition_module.SecretProviderTask1IdentityKeyProvider,
        "current_keys",
        lambda _self: task1_test_identity_keys(),
    )
    build_factory = composition_module.build_task1_sqlcipher_uow_factory

    def acquire_factory(*args: Any, **kwargs: Any) -> AsyncUnitOfWorkFactory:
        factory = build_factory(*args, **kwargs)
        factories.append(factory)
        return factory

    monkeypatch.setattr(composition_module, "build_task1_sqlcipher_uow_factory", acquire_factory)
    primary = RuntimeError(f"synthetic {failure_stage} construction failure")

    def fail(*_args: Any, **_kwargs: Any) -> Any:
        raise primary

    if failure_stage == "authentication":
        monkeypatch.setattr(action_memory, "build_sqlcipher_action_evidence_authentication", fail)
    elif failure_stage == "action_evidence":
        monkeypatch.setattr(action_memory, "build_sqlcipher_action_evidence_runtime", fail)
    else:
        monkeypatch.setattr(
            composition_module.SecretProviderTask1IdentityKeyProvider, "current_keys", fail
        )
    composition = ReleaseCeremonyComposition(
        tmp_path / "config.json",
        {
            "secret_provider": {},
            "signer_registry_schema": "unused-schema.json",
            "signer_registry": "unused-registry.json",
            "family_review_approval": {
                "kind": "local_passkey_sqlite",
                "database": {"kind": "sqlite", "path": str(database_path)},
            },
        },
    )
    return composition, factories, disposals, primary


@pytest.mark.parametrize("failure_stage", ["keys", "authentication", "action_evidence"])
@pytest.mark.parametrize("async_caller", [False, True])
def test_partial_runtime_stays_owned_until_factory_then_engine_shutdown(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    failure_stage: str,
    async_caller: bool,
) -> None:
    composition, factories, disposals, primary = _failing_runtime(
        tmp_path, monkeypatch, failure_stage
    )

    def construct() -> None:
        with pytest.raises(RuntimeError) as caught:
            composition._release_runtime("family_review_approval")
        assert caught.value is primary
        assert len(composition._runtimes) == 1
        assert disposals == []
        if factories:
            assert factories[0]._loop is None
            assert not factories[0]._closed

    async def exercise() -> None:
        try:
            construct()
            await composition.aclose()
            if factories:
                assert factories[0]._loop is asyncio.get_running_loop()
        finally:
            # Even a failing RED run must not leak the real factory executor.
            if factories and not factories[0]._closed:
                await factories[0].aclose()

    if async_caller:
        asyncio.run(exercise())
    else:
        try:
            construct()
            composition.close()
        finally:
            if factories and not factories[0]._closed:
                asyncio.run(factories[0].aclose())
    assert disposals == [True]
    assert composition._runtimes == []
    if factories:
        assert factories[0]._closed
        assert factories[0]._executor._shutdown


@pytest.mark.parametrize("cleanup_stage", ["factory", "engine"])
def test_partial_runtime_cleanup_failure_preserves_primary_and_owned_resources(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    cleanup_stage: str,
) -> None:
    composition, factories, disposals, primary = _failing_runtime(
        tmp_path, monkeypatch, "authentication"
    )
    cleanup_error = RuntimeError(f"synthetic {cleanup_stage} cleanup failure")

    async def exercise() -> None:
        with pytest.raises(RuntimeError) as construction:
            composition._release_runtime("family_review_approval")
        assert construction.value is primary
        factory = factories[0]
        original_close = factory.aclose
        original_dispose = factory._engine.dispose

        async def fail_close() -> None:
            raise cleanup_error

        def fail_dispose() -> None:
            assert factory._closed
            raise cleanup_error

        if cleanup_stage == "factory":
            monkeypatch.setattr(factory, "aclose", fail_close)
        else:
            monkeypatch.setattr(factory._engine, "dispose", fail_dispose)
        try:
            with pytest.raises(RuntimeError) as cleanup:
                await composition.aclose()
            assert cleanup.value is cleanup_error
            assert disposals == []
            assert len(composition._runtimes) == 1
            assert not composition._runtimes[0].closed
            assert factory._closed is (cleanup_stage == "engine")
            assert any(str(cleanup_error) in note for note in primary.__notes__)
            with pytest.raises(RuntimeError) as repeated:
                await composition.aclose()
            assert repeated.value is cleanup_error
        finally:
            await original_close()
            original_dispose()

    asyncio.run(exercise())
