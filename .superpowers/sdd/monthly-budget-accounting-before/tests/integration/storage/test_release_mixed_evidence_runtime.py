"""Real persisted receipt lifetimes at the async aggregate-gate boundary.

Unrelated signature/measurement semantics use the aggregate gate's existing test
fixture. The selected receipt check, proposal/authentication chain, SQLCipher
transaction, worker and shutdown are real, not substituted authorizations.
"""

from __future__ import annotations

import asyncio
from dataclasses import replace
from pathlib import Path
from threading import get_ident
from types import SimpleNamespace
from typing import Any

import pytest
import sqlalchemy as sa

from scripts import release_evidence_gate
from scripts.evidence import SignerRegistry
from scripts.record_family_stage import TrialDecision
from scripts.release_ceremony_composition import load_release_ceremony_composition
from tests.acceptance.test_latency_deviation_approval import (
    _APPROVED_AT as LATENCY_APPROVED_AT,
)
from tests.acceptance.test_latency_deviation_approval import (
    _EXPIRES_AT as LATENCY_EXPIRES_AT,
)
from tests.acceptance.test_latency_deviation_approval import _executed_latency_authority
from tests.acceptance.test_release_action_approval import (
    APPROVED_AT,
    _executed_release_authority,
    _family_review_draft,
)
from tests.acceptance.test_release_evidence_gate import COMMIT, NOW, VERSION, _fixture
from tests.acceptance.test_soak_evidence import _soak_payload
from tests.integration.storage.conftest import MigratedDatabase
from tests.integration.storage.test_family_consent_release_runtime import (
    _production_consent_config,
)


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ("latency", "adult_review"))
async def test_async_gate_reopens_real_receipts_and_closes_on_each_owner_loop(
    kind: str,
    migrated_database: MigratedDatabase,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from scripts.release_evidence_async import (
        AsyncEvidenceVerification,
        verify_evidence_set_async,
    )

    paths, schemas, dependencies, _ = _fixture(tmp_path, monkeypatch)
    states: list[SimpleNamespace] = []
    reads: list[tuple[asyncio.AbstractEventLoop, int]] = []
    closes: list[tuple[asyncio.AbstractEventLoop, int]] = []
    builder_threads: list[int] = []

    def build() -> release_evidence_gate.VerificationDependencies:
        builder_threads.append(get_ident())
        if kind == "latency":
            state = asyncio.run(
                _executed_latency_authority(
                    migrated_database.engine,
                    run={**_soak_payload("mixed_500_turns"), "first_audio_p95_ms": 4_001},
                    release_notes_sha256="c" * 64,
                    expires_at=LATENCY_EXPIRES_AT,
                )
            )
        else:
            state = asyncio.run(
                _executed_release_authority(migrated_database.engine, _family_review_draft())
            )
        states.append(state)
        actual_reload = state.verifier._proposals.reload_validated_in_uow
        actual_close = state.environment.factory.aclose

        async def traced_reload(uow: Any, proposal_id: Any) -> Any:
            reads.append((asyncio.get_running_loop(), get_ident()))
            return await actual_reload(uow, proposal_id)

        async def traced_close() -> None:
            closes.append((asyncio.get_running_loop(), get_ident()))
            await actual_close()

        state.verifier._proposals.reload_validated_in_uow = traced_reload
        state.environment.factory.aclose = traced_close
        role = "latency_receipt_verifier" if kind == "latency" else "family_review_receipt_verifier"
        return replace(dependencies, **{role: state.verifier})

    def verify_receipt(*args: Any) -> TrialDecision:
        state = states[0]
        verifier = args[-1] if kind == "latency" else args[-2]
        assert verifier is state.verifier
        auth = verifier.verify_owner(
            state.receipt.receipt_id,
            state.proposal.validated.binding,
            LATENCY_APPROVED_AT if kind == "latency" else APPROVED_AT,
        )
        assert auth.binding == state.proposal.validated.binding
        return TrialDecision(True, ())

    monkeypatch.setattr(
        release_evidence_gate,
        "verify_soak_bundle" if kind == "latency" else "verify_trial",
        verify_receipt,
    )

    def close() -> None:
        for state in states:
            state.verifier.close()

    group = AsyncEvidenceVerification(build, close)
    caller_loop = asyncio.get_running_loop()
    try:
        for _ in range(2):
            result = await verify_evidence_set_async(
                paths, schemas, SignerRegistry({}), VERSION, COMMIT, NOW, group
            )
            assert result.version == VERSION
            assert result.commit == COMMIT
        assert len(builder_threads) == 1
        assert builder_threads[0] != get_ident()
        assert len(reads) == 2
        assert reads[0] == reads[1]
        assert reads[0][0] is not caller_loop
        if kind == "latency":
            assert reads[0][1] == builder_threads[0]
        with migrated_database.engine.begin() as connection:
            connection.exec_driver_sql("DELETE FROM current_owner_authority")
        with pytest.raises(release_evidence_gate.ReleaseEvidenceError, match="semantic gate"):
            await verify_evidence_set_async(
                paths, schemas, SignerRegistry({}), VERSION, COMMIT, NOW, group
            )
        assert len(reads) == 3
    finally:
        await group.aclose()
    assert closes == [reads[0]]
    assert reads[0][0].is_closed()
    assert states[0].environment.factory._closed
    assert states[0].environment.factory._active_owner is None
    assert states[0].verifier._runner is None


def test_real_runtime_wrong_loop_close_preserves_factory_until_owner_cleanup(
    migrated_database: MigratedDatabase,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    composition = load_release_ceremony_composition(
        _production_consent_config(tmp_path, migrated_database)
    )
    runtime = composition._release_runtime("family_review_approval")
    disposed: list[asyncio.AbstractEventLoop] = []
    actual_dispose = runtime.engine.dispose

    def tracked_dispose() -> None:
        assert runtime.factory._closed
        disposed.append(asyncio.get_running_loop())
        actual_dispose()

    monkeypatch.setattr(runtime.engine, "dispose", tracked_dispose)

    async def actual_read() -> None:
        async with runtime.factory() as uow:
            count = await uow.run_sync(
                lambda tx: tx.execute(sa.text("SELECT COUNT(*) FROM alembic_version")).scalar_one()
            )
            assert count == 1

    with asyncio.Runner() as owner:
        try:
            owner.run(actual_read())
            assert runtime.factory._loop is owner.get_loop()
            with (
                asyncio.Runner() as wrong_owner,
                pytest.raises(RuntimeError, match="belongs to another event loop"),
            ):
                wrong_owner.run(runtime.aclose())
            assert not runtime.closed
            assert not runtime.factory._closed
            assert runtime.factory._active_owner is None
            assert disposed == []
        finally:
            owner.run(runtime.aclose())
        assert runtime.closed
        assert runtime.factory._closed
        assert disposed == [owner.get_loop()]
    composition.close()
    assert len(disposed) == 1
