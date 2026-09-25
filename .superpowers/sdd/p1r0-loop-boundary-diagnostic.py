"""Synthetic diagnostic, not a release ceremony or production readiness test.

The actual async approval -> evidence gate -> signed family trial -> production
SQLCipher consent verifier chain is retained. Unrelated security/acceptance/soak
semantic gates and family-review/passkey services are bounded existing test doubles.
"""

from __future__ import annotations

import asyncio
import tempfile
from contextlib import suppress
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from tuntun_testing.fake_clock import FakeClock

from scripts import release_ceremony_composition, release_evidence_gate
from scripts.approve_p1r0 import approve_p1r0
from scripts.evidence import EvidenceSigner, SignerRegistry, canonical, write_new_private_file
from scripts.record_family_stage import verify_trial
from scripts.release_ceremony_composition import load_release_ceremony_composition
from scripts.release_evidence_gate import ReleaseEvidenceError, verify_evidence_set
from tests.acceptance.test_family_trial import COMMIT, NOW, VERSION, _child_trial, _Clock
from tests.acceptance.test_p1r0_approval import (
    _ApprovalService,
    _context,
    _CountingSigner,
    _registry,
    _schema,
)
from tests.acceptance.test_release_evidence_gate import _fixture
from tests.integration.storage.conftest import migrated_database
from tests.integration.storage.test_family_consent_release_runtime import (
    _grant_trial_receipts,
    _production_consent_config,
)


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="tuntun-p1r0-boundary-") as temporary:
        root = Path(temporary)
        database_generator = migrated_database.__wrapped__(root)
        database = next(database_generator)
        composition = None
        try:
            writer_clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
            with asyncio.Runner() as writer:
                granted = writer.run(_grant_trial_receipts(database, writer_clock))
            with pytest.MonkeyPatch.context() as patch:
                patch.setattr(release_ceremony_composition, "_SystemUtcClock", lambda: _Clock(NOW))
                config_path = _production_consent_config(root, database)
                composition = load_release_ceremony_composition(config_path)
                consents = composition.family_consent_receipt_verifier()
                trial, family_schemas, family_registry, reviews = _child_trial()
                payload = trial.model_dump(mode="json")["payload"]
                child_payload = payload["child_stage"]["payload"]
                child_payload["children"] = [
                    {
                        "child_subject_id": str(granted.first.subject_id),
                        "guardian_subject_id": str(granted.first.guardian_id),
                        "guardian_consent_receipt_id": str(granted.first.id),
                    }
                ]
                child_signer = EvidenceSigner(
                    "family-stage-v1",
                    "family_stage",
                    Ed25519PrivateKey.from_private_bytes(bytes([1]) * 32),
                    _Clock(NOW - timedelta(hours=19)),
                )
                payload["child_stage"] = child_signer.sign(child_payload).model_dump(mode="json")
                trial_signer = EvidenceSigner(
                    "family-trial-v1",
                    "family_trial",
                    Ed25519PrivateKey.from_private_bytes(bytes([3]) * 32),
                    _Clock(NOW),
                )
                trial = trial_signer.sign(payload)
                # Existing test fixture owns only these synthetic files and substitutes
                # unrelated gates; restore the actual family-trial verifier below.
                paths, schemas, dependencies, _ = _fixture(root, patch)
                trial_path = root / "actual-signed-child-trial.json"
                write_new_private_file(
                    trial_path, canonical(trial.model_dump(mode="json")), max_bytes=1_048_576
                )
                paths["family_trial"] = trial_path
                schemas.update(family_schemas)
                schemas["p1r0_approval"] = _schema()
                patch.setattr(release_evidence_gate, "verify_trial", verify_trial)
                dependencies = replace(
                    dependencies,
                    family_review_receipt_verifier=reviews,
                    family_consent_receipt_verifier=consents,
                )
                registry = SignerRegistry({**family_registry.records, **_registry().records})
                verified = verify_evidence_set(
                    paths, schemas, registry, VERSION, COMMIT, NOW, dependencies
                )
                assert verified.version == VERSION
                assert len(reviews.calls) == 2
                print(
                    "SYNCHRONOUS POSITIVE CONTROL: actual signed trial "
                    "and real SQLCipher consent passed"
                )
                service = _ApprovalService()
                signer = _CountingSigner()
                try:
                    asyncio.run(
                        approve_p1r0(
                            paths,
                            schemas,
                            registry,
                            version=VERSION,
                            commit=COMMIT,
                            now=NOW,
                            expires_at=NOW + timedelta(minutes=4),
                            verification_dependencies=dependencies,
                            binding_context=_context(),
                            approval_service=service,
                            signer=signer,
                        )
                    )
                except ReleaseEvidenceError as error:
                    assert "family_trial" in str(error)
                    assert "child_stage:guardian_consent" in str(error)
                    assert not service.approval_calls
                    assert not service.calls
                    assert signer.calls == 0
                    assert len(reviews.calls) == 4
                    print("ASYNC APPROVAL REPRODUCED:", str(error))
                    print(
                        "BOUNDARY: actual trial-to-consent chain reached; "
                        "no owner prompt/receipt/signing"
                    )
                else:
                    raise AssertionError(
                        "Expected current async boundary failure was not reproduced"
                    )
                runtime = composition._runtimes[-1]
                composition.close()
                assert runtime.closed and runtime.factory._closed
                print("CLEANUP: real factory closed after diagnostic")
                composition = None
                # A separate unregistered runtime demonstrates the existing general
                # wrong-loop cleanup path, while retaining the owner loop solely so
                # this diagnostic can subsequently shut the real executor down.
                cleanup_composition = load_release_ceremony_composition(config_path)
                cleanup_runtime = cleanup_composition._release_runtime("family_review_approval")
                with asyncio.Runner() as owner:
                    try:
                        current = owner.run(
                            cleanup_runtime.consents.require_current(
                                granted.first.subject_id,
                                granted.first.purpose,
                                NOW,
                            )
                        )
                        assert current.id == granted.first.id
                        asyncio.run(cleanup_runtime.aclose())
                        assert cleanup_runtime.closed
                        assert not cleanup_runtime.factory._closed
                        print(
                            "WRONG-LOOP CLEANUP REPRODUCED: "
                            "runtime.closed=True, factory._closed=False"
                        )
                    finally:
                        owner.run(cleanup_runtime.factory.aclose())
                        cleanup_runtime.engine.dispose()
                        cleanup_composition.close()
                assert cleanup_runtime.factory._closed
                print(
                    "DIAGNOSTIC CLEANUP: retained owner loop drained the actual factory; "
                    "no live worker left"
                )
        finally:
            if composition is not None:
                composition.close()
            with suppress(StopIteration):
                next(database_generator)


if __name__ == "__main__":
    main()
