from __future__ import annotations

import asyncio
import threading
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, cast

import pytest
from tuntun_core.services.identity.consent import ConsentReadService

from scripts import release_ceremony_composition, release_evidence_async
from scripts.evidence import SignerRegistry
from scripts.release_ceremony_composition import load_release_ceremony_composition
from scripts.release_evidence_async import (
    AsyncEvidenceVerification,
    verify_evidence_set_async,
)
from scripts.release_evidence_gate import VerificationDependencies
from scripts.run_acceptance import PRODUCTION_EVIDENCE_KEYS, AcceptanceArtifactRoots
from tests.acceptance.test_release_evidence_gate import (
    ACCEPTANCE_HASHES,
    BINDINGS,
    COMMIT,
    QUALIFICATION_SHA,
    VERSION,
    _AcceptanceVerifier,
    _Receipts,
)
from tests.integration.storage.conftest import MigratedDatabase
from tests.integration.storage.test_family_consent_release_runtime import (
    _FixedVerificationClock,
    _grant_trial_receipts,
    _production_consent_config,
    _replace_or_revoke_trial_receipt,
    _verify,
)


def _owned_real_family_group(
    *,
    config_path: Path,
    tmp_path: Path,
    receipts: tuple[object, ...],
) -> tuple[AsyncEvidenceVerification, dict[str, object]]:
    owned: dict[str, object] = {}

    def build_dependencies() -> VerificationDependencies:
        child = load_release_ceremony_composition(config_path)
        owned["composition"] = child
        family = child.family_consent_receipt_verifier()
        owned["verifier"] = family
        owned["runtime"] = child._runtimes[-1]
        return VerificationDependencies(
            acceptance_verifier=_AcceptanceVerifier(),
            expected_candidate_binding=BINDINGS,
            expected_acceptance_evidence_hashes=ACCEPTANCE_HASHES,
            acceptance_production_evidence_paths={
                role: tmp_path / f"unused-{role}.json" for role in PRODUCTION_EVIDENCE_KEYS
            },
            acceptance_artifact_roots=AcceptanceArtifactRoots(
                evidence_roots=(tmp_path,),
                output_roots=(tmp_path,),
            ),
            expected_acceptance_measurements_sha256="6" * 64,
            latency_receipt_verifier=_Receipts(),
            family_review_receipt_verifier=_Receipts(),
            family_consent_receipt_verifier=family,
            expected_qualification_manifest_sha256=QUALIFICATION_SHA,
        )

    def close_owned() -> None:
        child = owned.pop("composition", None)
        if child is not None:
            cast(Any, child).close()

    owned["receipts"] = receipts
    return AsyncEvidenceVerification(build_dependencies, close_owned), owned


def _unused_gate_inputs(
    tmp_path: Path,
) -> tuple[
    Mapping[str, Path],
    Mapping[str, Mapping[str, Any]],
    SignerRegistry,
]:
    return {}, {}, SignerRegistry({})


def test_async_evidence_group_reuses_real_sqlcipher_family_graph_and_rereads_mutation(
    tmp_path: Path,
    migrated_database: MigratedDatabase,
    clock: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    verification_time = clock.now() + timedelta(minutes=1)
    monkeypatch.setattr(
        release_ceremony_composition,
        "_SystemUtcClock",
        lambda: _FixedVerificationClock(verification_time),
    )
    with asyncio.Runner() as writer:
        granted = writer.run(_grant_trial_receipts(migrated_database, clock))
    receipts = (granted.first, granted.second)
    group, owned = _owned_real_family_group(
        config_path=_production_consent_config(tmp_path, migrated_database),
        tmp_path=tmp_path,
        receipts=receipts,
    )
    calls: list[tuple[object, ...]] = []

    def verify_real_family(
        _paths: object,
        _schemas: object,
        _registry: object,
        _version: object,
        _commit: object,
        _now: object,
        dependencies: VerificationDependencies,
    ) -> object:
        current = cast(tuple[object, ...], owned["receipts"])
        calls.append(current)
        for receipt in current:
            _verify(dependencies.family_consent_receipt_verifier, cast(Any, receipt))
        return current

    monkeypatch.setattr(release_evidence_async, "verify_evidence_set", verify_real_family)
    paths, schemas, registry = _unused_gate_inputs(tmp_path)

    async def exercise() -> None:
        first = await verify_evidence_set_async(
            paths, schemas, registry, VERSION, COMMIT, verification_time, group
        )
        second = await group.verify(paths, schemas, registry, VERSION, COMMIT, verification_time)
        assert first == second == receipts
        await _replace_or_revoke_trial_receipt(
            migrated_database,
            clock,
            granted.first,
            mutation="revocation",
        )
        with pytest.raises(PermissionError, match="family consent receipt rejected"):
            await group.verify(paths, schemas, registry, VERSION, COMMIT, verification_time)
        await group.aclose()

    asyncio.run(exercise())

    runtime = cast(Any, owned["runtime"])
    assert calls == [receipts, receipts, receipts]
    assert runtime.closed
    assert runtime.factory._closed
    assert runtime.factory._active_owner is None


def test_cancelled_real_family_read_drains_before_async_group_close(
    tmp_path: Path,
    migrated_database: MigratedDatabase,
    clock: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    verification_time = clock.now() + timedelta(minutes=1)
    monkeypatch.setattr(
        release_ceremony_composition,
        "_SystemUtcClock",
        lambda: _FixedVerificationClock(verification_time),
    )
    with asyncio.Runner() as writer:
        granted = writer.run(_grant_trial_receipts(migrated_database, clock))
    group, owned = _owned_real_family_group(
        config_path=_production_consent_config(tmp_path, migrated_database),
        tmp_path=tmp_path,
        receipts=(granted.first,),
    )
    entered = threading.Event()
    release = threading.Event()
    original_require_current_in_uow = ConsentReadService.require_current_in_uow

    async def hold_inside_real_uow(
        service: ConsentReadService,
        uow: Any,
        subject_id: Any,
        purpose: Any,
        now: Any,
    ) -> Any:
        entered.set()
        while not release.is_set():
            await asyncio.sleep(0.001)
        return await original_require_current_in_uow(
            service,
            uow,
            subject_id,
            purpose,
            now,
        )

    monkeypatch.setattr(
        ConsentReadService,
        "require_current_in_uow",
        hold_inside_real_uow,
    )

    def held_real_family(
        _paths: object,
        _schemas: object,
        _registry: object,
        _version: object,
        _commit: object,
        _now: object,
        dependencies: VerificationDependencies,
    ) -> object:
        _verify(dependencies.family_consent_receipt_verifier, granted.first)
        return granted.first

    monkeypatch.setattr(release_evidence_async, "verify_evidence_set", held_real_family)
    paths, schemas, registry = _unused_gate_inputs(tmp_path)

    async def exercise() -> None:
        verification = asyncio.create_task(
            group.verify(paths, schemas, registry, VERSION, COMMIT, verification_time)
        )
        assert await asyncio.to_thread(entered.wait, 10)
        verification.cancel()
        await asyncio.sleep(0)
        verification.cancel()
        await asyncio.sleep(0)
        assert not verification.done()
        runtime = cast(Any, owned["runtime"])
        assert runtime.factory._active_owner is not None
        release.set()
        with pytest.raises(asyncio.CancelledError):
            await verification
        await group.aclose()

    asyncio.run(exercise())

    runtime = cast(Any, owned["runtime"])
    assert runtime.closed
    assert runtime.factory._closed
    assert runtime.factory._active_owner is None


def test_async_helper_rejects_borrowed_dependencies_before_work(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    called = False

    def forbidden(*_args: object, **_kwargs: object) -> object:
        nonlocal called
        called = True
        raise AssertionError("borrowed dependency reached evidence work")

    monkeypatch.setattr(release_evidence_async, "verify_evidence_set", forbidden)

    async def exercise() -> None:
        with pytest.raises(TypeError, match="owned async evidence verification required"):
            await verify_evidence_set_async(
                {},
                {},
                SignerRegistry({}),
                VERSION,
                COMMIT,
                clock_now := datetime.now(UTC),
                cast(
                    Any,
                    object.__new__(VerificationDependencies),
                ),
            )
        assert clock_now.tzinfo is not None

    asyncio.run(exercise())
    assert not called


def test_async_group_cleans_partial_initialization_on_worker_and_rejects_overlap(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[tuple[str, int]] = []
    attempt = 0
    entered = threading.Event()
    release = threading.Event()

    def close_owned() -> None:
        events.append(("close", threading.get_ident()))

    def build_dependencies() -> VerificationDependencies:
        nonlocal attempt
        attempt += 1
        events.append(("build", threading.get_ident()))
        if attempt == 1:
            raise RuntimeError("synthetic partial construction failure")
        return cast(VerificationDependencies, object.__new__(VerificationDependencies))

    def held_gate(*_args: object, **_kwargs: object) -> object:
        entered.set()
        assert release.wait(timeout=10)
        return object()

    monkeypatch.setattr(release_evidence_async, "verify_evidence_set", held_gate)
    group = AsyncEvidenceVerification(build_dependencies, close_owned)

    async def exercise() -> None:
        with pytest.raises(RuntimeError, match="partial construction"):
            await group.verify({}, {}, SignerRegistry({}), VERSION, COMMIT, _aware_now())
        verification = asyncio.create_task(
            group.verify({}, {}, SignerRegistry({}), VERSION, COMMIT, _aware_now())
        )
        assert await asyncio.to_thread(entered.wait, 10)
        with pytest.raises(RuntimeError, match="already in progress"):
            await group.verify({}, {}, SignerRegistry({}), VERSION, COMMIT, _aware_now())
        release.set()
        await verification
        await group.aclose()

    asyncio.run(exercise())

    assert events[0][0] == "build"
    assert events[1][0] == "close"
    assert events[0][1] == events[1][1]
    assert events[-1][0] == "close"
    assert events[-1][1] == events[0][1]


def test_composition_registers_lazy_fresh_child_and_cleans_failed_build_on_worker(
    tmp_path: Path,
    migrated_database: MigratedDatabase,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = _production_consent_config(tmp_path, migrated_database)
    outer = load_release_ceremony_composition(config_path)
    events: list[tuple[str, int, object]] = []

    class _OwnedVerifier:
        def close(self) -> None:
            events.append(("close", threading.get_ident(), self))

    def fail_after_child_ownership(
        child: Any,
        *,
        current_candidate: tuple[str, str],
        now: datetime,
    ) -> VerificationDependencies:
        del current_candidate, now
        verifier = _OwnedVerifier()
        child._verifiers.append(verifier)
        events.append(("build", threading.get_ident(), child))
        raise RuntimeError("synthetic child construction failure")

    monkeypatch.setattr(
        release_ceremony_composition.ReleaseCeremonyComposition,
        "release_verification_dependencies",
        fail_after_child_ownership,
    )
    group = outer.async_release_verification_dependencies(
        current_candidate=(VERSION, COMMIT),
        now=_aware_now(),
    )
    assert outer._async_evidence_verifications == [group]
    assert events == []

    async def exercise() -> None:
        with pytest.raises(RuntimeError, match="child construction failure"):
            await group.verify({}, {}, SignerRegistry({}), VERSION, COMMIT, _aware_now())
        await outer.aclose()

    asyncio.run(exercise())

    assert [name for name, _, _ in events] == ["build", "close"]
    assert events[0][1] == events[1][1]
    assert events[0][2] is not outer
    assert outer._async_evidence_verifications == []
    with pytest.raises(RuntimeError, match="composition is closing"):
        outer.async_release_verification_dependencies(
            current_candidate=(VERSION, COMMIT),
            now=_aware_now(),
        )
    with pytest.raises(RuntimeError, match="composition is closing"):
        outer.p1r0_receipt_verifier(current_candidate=(VERSION, COMMIT))
    with pytest.raises(RuntimeError, match="composition is closing"):
        outer._release_runtime("family_review_approval")


def _aware_now() -> Any:
    return datetime.now(UTC)
