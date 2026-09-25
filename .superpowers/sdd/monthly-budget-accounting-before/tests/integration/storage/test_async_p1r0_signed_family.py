"""Exercise async approval's real signed-trial/current-consent boundary.

Security, acceptance and soak semantics and the final owner service are synthetic
fixtures. Family signatures, schemas, exact child bindings, current consent SQL
reads and async execution/cleanup are production code.
"""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from tuntun_testing.fake_clock import FakeClock

from scripts import release_ceremony_composition, release_evidence_gate
from scripts.approve_p1r0 import approve_p1r0
from scripts.evidence import EvidenceSigner, SignerRegistry, canonical
from scripts.record_family_stage import verify_trial
from scripts.release_ceremony_composition import load_release_ceremony_composition
from scripts.release_evidence_async import AsyncEvidenceVerification
from tests.acceptance import test_p1r0_approval as p1r0_fixture
from tests.acceptance.test_family_trial import NOW, _child_trial
from tests.acceptance.test_release_evidence_gate import COMMIT, VERSION, _fixture
from tests.integration.storage.conftest import MigratedDatabase
from tests.integration.storage.test_family_consent_release_runtime import (
    _FixedVerificationClock,
    _grant_trial_receipts,
    _production_consent_config,
    _replace_or_revoke_trial_receipt,
)


@pytest.mark.asyncio
async def test_async_approval_reopens_signed_children_before_owner_action_and_signing(
    migrated_database: MigratedDatabase,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    writer_clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
    granted = await _grant_trial_receipts(migrated_database, writer_clock)
    monkeypatch.setattr(
        release_ceremony_composition,
        "_SystemUtcClock",
        lambda: _FixedVerificationClock(NOW),
    )
    # Approval happens after this test's evidence-verification instant, not the
    # older consumption time in the standalone owner-service fixture.
    monkeypatch.setattr(p1r0_fixture, "APPROVED_AT", NOW)
    config_path = _production_consent_config(tmp_path, migrated_database)
    trial, family_schemas, family_registry, reviews = _child_trial()
    payload = trial.model_dump(mode="json")["payload"]
    child_payload = payload["child_stage"]["payload"]
    child_payload["children"] = [
        {
            "child_subject_id": str(receipt.subject_id),
            "guardian_subject_id": str(receipt.guardian_id),
            "guardian_consent_receipt_id": str(receipt.id),
        }
        for receipt in (granted.first, granted.second)
    ]
    payload["child_stage"] = (
        EvidenceSigner(
            "family-stage-v1",
            "family_stage",
            Ed25519PrivateKey.from_private_bytes(bytes([1]) * 32),
            _FixedVerificationClock(NOW - timedelta(hours=19)),
        )
        .sign(child_payload)
        .model_dump(mode="json")
    )
    trial = EvidenceSigner(
        "family-trial-v1",
        "family_trial",
        Ed25519PrivateKey.from_private_bytes(bytes([3]) * 32),
        _FixedVerificationClock(NOW),
    ).sign(payload)
    paths, schemas, base_dependencies, _ = _fixture(tmp_path, monkeypatch)
    paths["family_trial"].write_bytes(canonical(trial.model_dump(mode="json")))
    schemas.update(family_schemas)
    schemas["p1r0_approval"] = p1r0_fixture._schema()
    monkeypatch.setattr(release_evidence_gate, "verify_trial", verify_trial)
    registry = SignerRegistry({**family_registry.records, **p1r0_fixture._registry().records})
    owned: dict[str, Any] = {}
    reads: list[tuple[object, asyncio.AbstractEventLoop]] = []

    def build() -> release_evidence_gate.VerificationDependencies:
        composition = load_release_ceremony_composition(config_path)
        owned["composition"] = composition
        consents = composition.family_consent_receipt_verifier()
        owned["runtime"] = composition._runtimes[-1]
        owned["verifier"] = consents
        actual = consents._consents.require_current

        async def tracked(child: Any, purpose: Any, at: Any) -> Any:
            reads.append((child, asyncio.get_running_loop()))
            return await actual(child, purpose, at)

        consents._consents.require_current = tracked
        return replace(
            base_dependencies,
            family_review_receipt_verifier=reviews,
            family_consent_receipt_verifier=consents,
        )

    def close() -> None:
        composition = owned.get("composition")
        if composition is not None:
            composition.close()

    group = AsyncEvidenceVerification(build, close)
    service = p1r0_fixture._ApprovalService()
    signer = p1r0_fixture._CountingSigner()

    async def approve() -> Any:
        return await approve_p1r0(
            paths,
            schemas,
            registry,
            version=VERSION,
            commit=COMMIT,
            now=NOW,
            expires_at=NOW + timedelta(minutes=4),
            verification_dependencies=group,
            binding_context=p1r0_fixture._context(),
            approval_service=service,
            signer=signer,
        )

    try:
        result = await approve()
        assert result.payload["candidate_commit"] == COMMIT
        assert signer.calls == 1
        assert len(service.approval_calls) == 1
        assert len(service.calls) == 2
        await group.verify(paths, schemas, registry, VERSION, COMMIT, NOW)
        assert [child for child, _ in reads] == [
            granted.first.subject_id,
            granted.first.subject_id,
            granted.second.subject_id,
            granted.second.subject_id,
        ] * 2
        owner_loop = reads[0][1]
        assert owner_loop is not asyncio.get_running_loop()
        assert all(loop is owner_loop for _, loop in reads)
        await _replace_or_revoke_trial_receipt(
            migrated_database,
            writer_clock,
            granted.first,
            mutation="revocation",
        )
        with pytest.raises(release_evidence_gate.ReleaseEvidenceError, match="guardian_consent"):
            await approve()
        assert signer.calls == 1
        assert len(service.approval_calls) == 1
        assert len(service.calls) == 2
    finally:
        await group.aclose()
    assert owned["runtime"].closed
    assert owned["runtime"].factory._closed
    assert owned["runtime"].factory._active_owner is None
    assert owned["verifier"]._runner is None
    assert reads[0][1].is_closed()
