from __future__ import annotations

import asyncio
import base64
import json
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from threading import Lock
from uuid import UUID

import pytest
from sqlalchemy.engine import Engine
from tuntun_contracts.policy import AssuranceLevel
from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt

from scripts import run_acceptance
from scripts.approve_family_review import (
    FamilyReviewApprovalRequest,
    build_family_review_binding,
)
from scripts.approve_latency_deviation import PersistedLatencyDeviationReceiptVerifier
from scripts.approve_p1r0 import P1R0ApprovalRequest
from scripts.evidence import canonical
from scripts.evidence_schema_paths import load_evidence_schema_paths
from scripts.record_family_stage import VerifiedFamilyStage
from scripts.release_ceremony_composition import (
    _PersistedFamilyConsentReceiptVerifier,
    _ReleaseRuntime,
    load_release_ceremony_composition,
)
from scripts.verify_p1r0 import build_p1r0_binding
from tests.acceptance.test_latency_deviation_approval import _provision_owner_passkey
from tests.acceptance.test_soak_evidence import _signed_key
from tests.acceptance.test_soak_thresholds import (
    _production_composition_config_for_keys,
    _registry_for_keys,
)
from tests.integration.actions.test_external_execution import (
    _OWNER_PASSKEY_SECRET,
    _SQLCIPHER_KEY,
    _build_environment,
    _seed_owner_authority,
)
from tests.integration.actions.test_external_execution import (
    head_sqlcipher_engine as head_sqlcipher_engine,
)

VERSION = "0.1.0-beta.1"
COMMIT = "a" * 40


class _Clock:
    def __init__(self, now: datetime) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now


class _CurrentConsentService:
    def __init__(self, receipt: ConsentReceipt) -> None:
        self.receipt = receipt
        self.calls: list[tuple[UUID, ConsentPurpose, datetime]] = []

    async def require_current(
        self,
        subject_id: UUID,
        purpose: ConsentPurpose,
        at: datetime,
    ) -> ConsentReceipt:
        self.calls.append((subject_id, purpose, at))
        return self.receipt


class _CurrentConsentRuntime:
    def __init__(self, receipt: ConsentReceipt) -> None:
        self.consents = _CurrentConsentService(receipt)
        self.close_calls = 0

    async def aclose(self) -> None:
        self.close_calls += 1


class _FailingCloseConsentRuntime(_CurrentConsentRuntime):
    def __init__(self, receipt: ConsentReceipt) -> None:
        super().__init__(receipt)
        self.error = RuntimeError("synthetic family runtime shutdown failed")

    async def aclose(self) -> None:
        self.close_calls += 1
        raise self.error


def test_family_consent_verifier_rechecks_exact_receipt_at_stage_start_and_now() -> None:
    stage_start = datetime.now(UTC) - timedelta(minutes=1)
    now = stage_start + timedelta(minutes=2)
    child_id = UUID("10000000-0000-4000-8000-000000000001")
    guardian_id = UUID("20000000-0000-4000-8000-000000000001")
    receipt = ConsentReceipt(
        id=UUID("30000000-0000-4000-8000-000000000001"),
        household_id=UUID("40000000-0000-4000-8000-000000000001"),
        subject_id=child_id,
        actor_id=guardian_id,
        guardian_id=guardian_id,
        guardian_generation=1,
        purpose=ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL,
        granted=True,
        policy_version="phase1-v1",
        disclosure_version="phase1-disclosure-v1",
        commitment_key_id="receipt-key-v1",
        receipt_hmac=b"h" * 32,
        created_at=stage_start - timedelta(minutes=1),
    )
    runtime = _CurrentConsentRuntime(receipt)
    verifier = _PersistedFamilyConsentReceiptVerifier(runtime, _Clock(now))
    try:
        verifier.verify(
            receipt.id,
            child_id,
            guardian_id,
            "private_beta_child_trial",
            stage_start,
        )
    finally:
        verifier.close()

    assert runtime.consents.calls == [
        (child_id, ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL, stage_start),
        (child_id, ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL, now),
    ]
    assert runtime.close_calls == 1


def test_family_consent_verifier_rejects_replacement_or_wrong_guardian() -> None:
    stage_start = datetime.now(UTC) - timedelta(minutes=1)
    child_id = UUID("10000000-0000-4000-8000-000000000001")
    guardian_id = UUID("20000000-0000-4000-8000-000000000001")
    replacement = ConsentReceipt(
        id=UUID("30000000-0000-4000-8000-000000000002"),
        household_id=UUID("40000000-0000-4000-8000-000000000001"),
        subject_id=child_id,
        actor_id=guardian_id,
        guardian_id=guardian_id,
        guardian_generation=2,
        purpose=ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL,
        granted=True,
        policy_version="phase1-v1",
        disclosure_version="phase1-disclosure-v1",
        commitment_key_id="receipt-key-v1",
        receipt_hmac=b"h" * 32,
        created_at=stage_start - timedelta(minutes=1),
    )
    runtime = _CurrentConsentRuntime(replacement)
    verifier = _PersistedFamilyConsentReceiptVerifier(
        runtime,
        _Clock(stage_start + timedelta(minutes=1)),
    )
    try:
        for receipt_id, expected_guardian in (
            (UUID("30000000-0000-4000-8000-000000000001"), guardian_id),
            (replacement.id, UUID("20000000-0000-4000-8000-000000000002")),
        ):
            try:
                verifier.verify(
                    receipt_id,
                    child_id,
                    expected_guardian,
                    "private_beta_child_trial",
                    stage_start,
                )
            except PermissionError:
                pass
            else:
                raise AssertionError("invalid guardian consent was accepted")
    finally:
        verifier.close()
    assert runtime.close_calls == 1


def test_family_consent_verifier_closes_runner_when_runtime_shutdown_fails() -> None:
    stage_start = datetime.now(UTC) - timedelta(minutes=1)
    child_id = UUID("10000000-0000-4000-8000-000000000001")
    guardian_id = UUID("20000000-0000-4000-8000-000000000001")
    receipt = ConsentReceipt(
        id=UUID("30000000-0000-4000-8000-000000000001"),
        household_id=UUID("40000000-0000-4000-8000-000000000001"),
        subject_id=child_id,
        actor_id=guardian_id,
        guardian_id=guardian_id,
        guardian_generation=1,
        purpose=ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL,
        granted=True,
        policy_version="phase1-v1",
        disclosure_version="phase1-disclosure-v1",
        commitment_key_id="receipt-key-v1",
        receipt_hmac=b"h" * 32,
        created_at=stage_start - timedelta(minutes=1),
    )
    runtime = _FailingCloseConsentRuntime(receipt)
    verifier = _PersistedFamilyConsentReceiptVerifier(runtime, _Clock(stage_start))
    verifier.verify(
        receipt.id,
        child_id,
        guardian_id,
        ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL.value,
        receipt.created_at,
    )
    runner = verifier._runner
    assert runner is not None
    owner_loop = runner.get_loop()

    with pytest.raises(RuntimeError, match="runtime shutdown failed") as raised:
        verifier.close()

    assert raised.value is runtime.error
    assert runtime.close_calls == 1
    assert verifier._closed
    assert verifier._runner is None
    assert owner_loop.is_closed()
    verifier.close()


def test_family_consent_verifier_preserves_shutdown_error_when_runner_cleanup_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stage_start = datetime.now(UTC) - timedelta(minutes=1)
    child_id = UUID("10000000-0000-4000-8000-000000000001")
    guardian_id = UUID("20000000-0000-4000-8000-000000000001")
    receipt = ConsentReceipt(
        id=UUID("30000000-0000-4000-8000-000000000001"),
        household_id=UUID("40000000-0000-4000-8000-000000000001"),
        subject_id=child_id,
        actor_id=guardian_id,
        guardian_id=guardian_id,
        guardian_generation=1,
        purpose=ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL,
        granted=True,
        policy_version="phase1-v1",
        disclosure_version="phase1-disclosure-v1",
        commitment_key_id="receipt-key-v1",
        receipt_hmac=b"h" * 32,
        created_at=stage_start - timedelta(minutes=1),
    )
    runtime = _FailingCloseConsentRuntime(receipt)
    verifier = _PersistedFamilyConsentReceiptVerifier(runtime, _Clock(stage_start))
    verifier.verify(
        receipt.id,
        child_id,
        guardian_id,
        ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL.value,
        receipt.created_at,
    )
    runner = verifier._runner
    assert runner is not None
    original_close = asyncio.Runner.close

    def fail_runner_close(_runner: asyncio.Runner) -> None:
        raise RuntimeError("synthetic runner cleanup failed")

    with monkeypatch.context() as patch:
        patch.setattr(asyncio.Runner, "close", fail_runner_close)
        with pytest.raises(RuntimeError, match="runtime shutdown failed") as raised:
            verifier.close()

    assert raised.value is runtime.error
    assert verifier._closed
    assert verifier._runner is None
    original_close(runner)


def test_production_composition_executes_and_reopens_family_and_p1r0_actions(
    tmp_path: Path,
    head_sqlcipher_engine: Engine,
) -> None:
    engine = head_sqlcipher_engine
    with engine.connect() as connection:
        database_rows = connection.exec_driver_sql("PRAGMA database_list").mappings().all()
    main_database_paths = [Path(str(row["file"])) for row in database_rows if row["name"] == "main"]
    if len(main_database_paths) != 1:
        raise AssertionError("expected exactly one main SQLCipher database")
    database_path = main_database_paths[0]
    household_id, subject_id, session_id = _seed_owner_authority(engine)
    environment = _build_environment(engine, action_authorities_installed=True)
    asyncio.run(_provision_owner_passkey(environment, household_id, subject_id))

    keys = {
        "acceptance": _signed_key("acceptance-v1", "acceptance"),
        "bilingual_persona_score": _signed_key(
            "bilingual-persona-score-v1", "bilingual_persona_score"
        ),
        "hardware": _signed_key("hardware-evidence-v1", "hardware"),
        "latency_deviation": _signed_key("latency-owner-v1", "latency_deviation"),
        "live_provider": _signed_key("live-provider-evidence-v1", "live_provider"),
        "private_data_scan": _signed_key("private-data-scan-v1", "private_data_scan"),
    }
    registry_path = _registry_for_keys(tmp_path, keys)
    passkey_path = tmp_path / "owner-passkey.txt"
    passkey_path.write_text(_OWNER_PASSKEY_SECRET, encoding="utf-8")
    config_path = _production_composition_config_for_keys(
        tmp_path,
        keys,
        registry_path=registry_path,
        database_path=database_path,
        passkey_response_path=passkey_path,
        household_id=household_id,
        subject_id=subject_id,
        session_id=session_id,
    )
    raw = json.loads(config_path.read_bytes())
    secret_path = Path(raw["secret_provider"]["path"])
    secrets = json.loads(secret_path.read_bytes())
    secrets["secrets"].append(
        {
            "service": "tuntun.database",
            "account": "root-v1",
            "value_b64": base64.b64encode(_SQLCIPHER_KEY).decode("ascii"),
        }
    )
    secret_path.write_bytes(canonical(secrets))
    common = {
        "kind": "local_passkey_sqlite",
        "database": {
            "kind": "sqlcipher",
            "path": str(database_path),
            "key_service": "tuntun.database",
            "key_account": "root-v1",
        },
        "household_id": str(household_id),
        "subject_id": str(subject_id),
        "session_id": str(session_id),
        "passkey_response_file": str(passkey_path),
    }
    raw["latency_approval"]["database"] = common["database"]
    raw["family_review_approval"] = {**common, "expires_seconds": 604_800}
    raw["p1r0_approval"] = {**common, "expires_seconds": 300}
    schema_paths = load_evidence_schema_paths(
        Path("release/evidence-schema-paths-v1.json"),
        Path("release/schemas/evidence-schema-paths-v1.schema.json"),
    )
    raw["evidence_schemas"] = {role: str(path) for role, path in sorted(schema_paths.items())}
    security_path = tmp_path / "security-evidence.json"
    security_path.write_bytes(b"signed-security-envelope")
    qualification_path = tmp_path / "qualification-manifest.json"
    qualification_path.write_bytes(b"signed-qualification-envelope")
    production_paths = {
        role: tmp_path / f"{role}.json" for role in run_acceptance.PRODUCTION_EVIDENCE_KEYS
    }
    for role, path in production_paths.items():
        path.write_bytes(f"signed-{role}".encode("ascii"))
    candidate_path = tmp_path / "acceptance-candidate-binding.json"
    binding_hashes = {
        role: f"{index:x}" * 64 for index, role in enumerate(run_acceptance.CANDIDATE_BINDING_KEYS)
    }
    candidate_path.write_bytes(
        canonical(
            {
                "schema_version": "tuntun.acceptance-candidate-binding.v1",
                "version": VERSION,
                "commit": COMMIT,
                "security_evidence_sha256": sha256(security_path.read_bytes()).hexdigest(),
                "binding_hashes": binding_hashes,
            }
        )
    )
    measured_suites, measured_metrics = run_acceptance.SyntheticAcceptanceRunner().run(
        run_acceptance.CandidateBinding(
            VERSION,
            COMMIT,
            sha256(security_path.read_bytes()).hexdigest(),
            binding_hashes,
        )
    )
    measurements_path = tmp_path / "acceptance-measurements.json"
    measurements_path.write_bytes(
        canonical(
            {
                "schema_version": "tuntun.acceptance-measurements.v1",
                "candidate_binding": {
                    "schema_version": "tuntun.acceptance-candidate-binding.v1",
                    "version": VERSION,
                    "commit": COMMIT,
                    "security_evidence_sha256": sha256(security_path.read_bytes()).hexdigest(),
                    "binding_hashes": binding_hashes,
                },
                "suite_results": {
                    name: result.to_report() for name, result in measured_suites.items()
                },
                "metrics": measured_metrics,
                "severity_0_count": 0,
                "severity_1_count": 0,
                "started_at": (datetime.now(UTC) - timedelta(minutes=2))
                .isoformat()
                .replace("+00:00", "Z"),
                "ended_at": (datetime.now(UTC) - timedelta(minutes=1))
                .isoformat()
                .replace("+00:00", "Z"),
            }
        )
    )
    raw["acceptance_verification"] = {
        "kind": "bound_artifacts",
        "candidate_binding": str(candidate_path),
        "qualification_manifest": str(qualification_path),
        "measurements": {
            "kind": "content_free_acceptance_measurements_v1",
            "path": str(measurements_path),
        },
        "signer_service": "tuntun.release.acceptance",
        "artifact_roots": [str(tmp_path)],
        "output_roots": [str(tmp_path)],
        "production_evidence": {role: str(path) for role, path in sorted(production_paths.items())},
    }
    config_path.write_bytes(canonical(raw))

    composition = load_release_ceremony_composition(config_path)
    try:
        composition.require_release_schema_paths(schema_paths)
        composition.require_signer_registry_paths(
            registry_path,
            Path("security/schemas/evidence-signers-v1.schema.json").resolve(),
        )
        now = datetime.now(UTC)
        family_service = composition.family_review_approval_service(
            current_candidate=(VERSION, COMMIT)
        )
        family_flow_runtime = family_service._action_flow._runtime
        family_dispose_after_factory_close: list[bool] = []
        family_dispose = family_flow_runtime.engine.dispose

        def observe_family_dispose() -> None:
            family_dispose_after_factory_close.append(family_flow_runtime.factory._closed)
            family_dispose()

        family_flow_runtime.engine.dispose = observe_family_dispose
        family_context = composition.family_review_binding_context()
        family_request = FamilyReviewApprovalRequest(
            candidate_version=VERSION,
            candidate_commit=COMMIT,
            reviewed_stage_sha256="b" * 64,
            decision="proceed",
            expires_at=composition.family_review_expires_at(now),
        )
        stage = VerifiedFamilyStage(
            stage_kind="owner",
            candidate_version=VERSION,
            candidate_commit=COMMIT,
            envelope_sha256="b" * 64,
            installed_artifact_sha256="c" * 64,
            started_at=now - timedelta(days=2),
            ended_at=now - timedelta(seconds=1),
        )
        family_binding = build_family_review_binding(
            stage,
            family_request,
            family_context,
            family_service,
        )

        family_approval = family_service.approve(family_request, family_binding)

        assert family_approval.binding == family_binding
        assert family_flow_runtime.closed
        assert family_flow_runtime.factory._closed
        assert family_dispose_after_factory_close == [True]
        assert family_approval.auth.subject_id == subject_id
        assert family_approval.auth.assurance is AssuranceLevel.PASSKEY_VERIFIED
        assert (
            family_service.verify_owner(
                family_approval.receipt_id,
                family_binding,
                family_approval.auth.consumed_at,
            )
            == family_approval.auth
        )

        p1r0_service = composition.p1r0_approval_service(current_candidate=(VERSION, COMMIT))
        p1r0_flow_runtime = p1r0_service._action_flow._runtime
        p1r0_dispose_after_factory_close: list[bool] = []
        p1r0_dispose = p1r0_flow_runtime.engine.dispose

        def observe_p1r0_dispose() -> None:
            p1r0_dispose_after_factory_close.append(p1r0_flow_runtime.factory._closed)
            p1r0_dispose()

        p1r0_flow_runtime.engine.dispose = observe_p1r0_dispose
        p1r0_context = composition.p1r0_binding_context()
        evidence_hashes = {
            "acceptance_report_sha256": "1" * 64,
            "security_evidence_sha256": "2" * 64,
            "soak_evidence_sha256": "3" * 64,
            "family_trial_sha256": "4" * 64,
        }
        p1r0_request = P1R0ApprovalRequest(
            candidate_version=VERSION,
            candidate_commit=COMMIT,
            evidence_hashes=evidence_hashes,
            expires_at=composition.p1r0_expires_at(datetime.now(UTC)),
        )
        p1r0_binding = build_p1r0_binding(
            VERSION,
            COMMIT,
            evidence_hashes,
            p1r0_context,
            p1r0_service,
            expires_at=p1r0_request.expires_at,
        )

        p1r0_approval = asyncio.run(p1r0_service.approve(p1r0_request, p1r0_binding))

        assert p1r0_approval.binding == p1r0_binding
        assert p1r0_flow_runtime.closed
        assert p1r0_flow_runtime.factory._closed
        assert p1r0_dispose_after_factory_close == [True]
        assert p1r0_approval.auth.subject_id == subject_id
        assert p1r0_approval.auth.assurance is AssuranceLevel.PASSKEY_VERIFIED
        assert (
            asyncio.run(
                p1r0_service.verify(
                    p1r0_approval.receipt_id,
                    p1r0_binding,
                    p1r0_approval.auth.consumed_at,
                )
            )
            == p1r0_approval.auth
        )

        passkey_path.unlink()
        read_only_verifier = composition.p1r0_receipt_verifier(current_candidate=(VERSION, COMMIT))
        assert (
            asyncio.run(
                read_only_verifier.verify(
                    p1r0_approval.receipt_id,
                    p1r0_binding,
                    p1r0_approval.auth.consumed_at,
                )
            )
            == p1r0_approval.auth
        )

        dependencies = composition.release_verification_dependencies(
            current_candidate=(VERSION, COMMIT),
            now=datetime.now(UTC),
        )
        assert dict(dependencies.expected_candidate_binding) == binding_hashes
        assert (
            dependencies.expected_acceptance_evidence_hashes["security_evidence_sha256"]
            == sha256(security_path.read_bytes()).hexdigest()
        )
        assert (
            dependencies.expected_acceptance_evidence_hashes["bilingual_persona_score_sha256"]
            == sha256(production_paths["bilingual_persona_score_sha256"].read_bytes()).hexdigest()
        )
        assert (
            dependencies.expected_acceptance_evidence_hashes["private_data_scan_sha256"]
            == sha256(production_paths["private_data_scan_sha256"].read_bytes()).hexdigest()
        )
        assert set(dependencies.acceptance_production_evidence_paths) == set(
            run_acceptance.PRODUCTION_EVIDENCE_KEYS
        )
        assert (
            dependencies.expected_qualification_manifest_sha256
            == sha256(qualification_path.read_bytes()).hexdigest()
        )
        assert (
            dependencies.expected_acceptance_measurements_sha256
            == sha256(measurements_path.read_bytes()).hexdigest()
        )

        signer = composition.acceptance_signer(
            "tuntun.release.acceptance",
            "acceptance.production",
            datetime.now(UTC),
        )
        payload = b'{"candidate":"bound"}'
        assert dependencies.acceptance_verifier.verify(
            payload,
            signer.sign(payload),
            signer.key_id,
        )
        inputs = composition.production_acceptance_inputs(
            current_candidate=(VERSION, COMMIT),
            now=datetime.now(UTC),
            signer_service="tuntun.release.acceptance",
        )
        assert inputs.candidate == run_acceptance.load_acceptance_candidate_binding(
            candidate_path,
            roots=inputs.artifact_roots,
        )
        assert (
            inputs.measurements.measurements_sha256
            == sha256(measurements_path.read_bytes()).hexdigest()
        )
        assert inputs.signer.purpose == run_acceptance.PRODUCTION_SIGNER_PURPOSE
    finally:
        composition.close()


def test_release_runtime_does_not_dispose_or_claim_closed_after_wrong_loop_failure() -> None:
    class _Engine:
        def __init__(self) -> None:
            self.dispose_calls = 0

        def dispose(self) -> None:
            self.dispose_calls += 1

    class _Factory:
        _closed = False

        async def aclose(self) -> None:
            raise RuntimeError("async unit-of-work factory belongs to another event loop")

    engine = _Engine()
    runtime = _ReleaseRuntime(
        engine=engine,
        factory=_Factory(),
        authentication=object(),
        action_memory=object(),
        consents=object(),
        keys=object(),
        clock=_Clock(datetime.now(UTC)),
    )

    with pytest.raises(RuntimeError, match="belongs to another event loop"):
        asyncio.run(runtime.aclose())

    assert not runtime.closed
    assert engine.dispose_calls == 0


def test_latency_verifier_closes_runner_when_dependency_shutdown_fails() -> None:
    dependency_error = RuntimeError("synthetic latency dependency shutdown failed")

    class _Factory:
        async def aclose(self) -> None:
            raise dependency_error

    verifier = object.__new__(PersistedLatencyDeviationReceiptVerifier)
    verifier._uow_factory = _Factory()
    verifier._runner = asyncio.Runner()
    verifier._closed = False
    runner = verifier._runner
    owner_loop = runner.get_loop()

    with pytest.raises(RuntimeError, match="dependency shutdown failed") as raised:
        verifier.close()

    assert raised.value is dependency_error
    assert verifier._closed
    assert verifier._runner is None
    assert owner_loop.is_closed()


def test_composition_close_attempts_every_owned_resource_after_cleanup_failure() -> None:
    events: list[str] = []

    class _Closer:
        def __init__(self, name: str, *, fails: bool = False) -> None:
            self.name = name
            self.fails = fails

        def close(self) -> None:
            events.append(self.name)
            if self.fails:
                raise RuntimeError(f"{self.name} failed")

    class _Runtime:
        async def aclose(self) -> None:
            events.append("runtime")

    composition = object.__new__(
        __import__(
            "scripts.release_ceremony_composition",
            fromlist=["ReleaseCeremonyComposition"],
        ).ReleaseCeremonyComposition
    )
    failing = _Closer("failing", fails=True)
    composition._verifiers = [
        _Closer("first"),
        failing,
        _Closer("last"),
    ]
    composition._runtimes = [_Runtime()]
    composition._async_evidence_verifications = []
    composition._close_lock = Lock()
    composition._async_close_task = None
    composition._sync_close_started = False
    composition._sync_close_complete = False
    composition._sync_close_error = None

    with pytest.raises(RuntimeError, match="failing failed"):
        composition.close()

    assert events == ["last", "failing", "first", "runtime"]
    assert composition._verifiers == [failing]
    assert composition._runtimes == []

    with pytest.raises(RuntimeError, match="failing failed"):
        composition.close()
    assert events == ["last", "failing", "first", "runtime"]


def test_concurrent_composition_aclose_shares_verifier_before_runtime_cleanup() -> None:
    events: list[str] = []
    verifier_entered = asyncio.Event()
    release_verifier = asyncio.Event()

    class _Verifier:
        async def aclose(self) -> None:
            events.append("verifier-entered")
            verifier_entered.set()
            await release_verifier.wait()
            events.append("verifier-closed")

    class _Runtime:
        async def aclose(self) -> None:
            events.append("runtime-closed")

    composition = object.__new__(
        __import__(
            "scripts.release_ceremony_composition",
            fromlist=["ReleaseCeremonyComposition"],
        ).ReleaseCeremonyComposition
    )
    composition._verifiers = [_Verifier()]
    composition._runtimes = [_Runtime()]
    composition._async_evidence_verifications = []
    composition._close_lock = Lock()
    composition._async_close_task = None
    composition._sync_close_started = False
    composition._sync_close_complete = False
    composition._sync_close_error = None

    async def exercise() -> None:
        first = asyncio.create_task(composition.aclose())
        await verifier_entered.wait()
        second = asyncio.create_task(composition.aclose())
        await asyncio.sleep(0)
        assert not first.done()
        assert not second.done()
        assert events == ["verifier-entered"]
        release_verifier.set()
        await asyncio.gather(first, second)

    asyncio.run(exercise())

    assert events == ["verifier-entered", "verifier-closed", "runtime-closed"]
    assert composition._verifiers == []
    assert composition._runtimes == []


@pytest.mark.parametrize(
    ("mutation", "reason"),
    (
        ("missing", "not closed"),
        ("extra", "not closed"),
        ("hash_only", "path rejected"),
        ("outside", "outside approved"),
        ("symlink", "cannot open regular file"),
        ("wrong_commit", "candidate binding mismatch"),
    ),
)
def test_production_acceptance_composition_rejects_untrusted_artifact_configuration(
    tmp_path: Path,
    mutation: str,
    reason: str,
) -> None:
    keys = {"acceptance": _signed_key("acceptance-v1", "acceptance")}
    registry_path = _registry_for_keys(tmp_path, keys)
    config_path = _production_composition_config_for_keys(
        tmp_path,
        keys,
        registry_path=registry_path,
    )
    root = tmp_path / "accepted-artifacts"
    root.mkdir()
    security = root / "security.json"
    security.write_bytes(b"security")
    qualification = root / "qualification.json"
    qualification.write_bytes(b"qualification")
    production_paths = {
        role: root / f"{role}.json" for role in run_acceptance.PRODUCTION_EVIDENCE_KEYS
    }
    for role, path in production_paths.items():
        path.write_bytes(role.encode("ascii"))
    commit = "f" * 40 if mutation == "wrong_commit" else COMMIT
    candidate = root / "acceptance-candidate-binding.json"
    candidate.write_bytes(
        canonical(
            {
                "schema_version": "tuntun.acceptance-candidate-binding.v1",
                "version": VERSION,
                "commit": commit,
                "security_evidence_sha256": sha256(security.read_bytes()).hexdigest(),
                "binding_hashes": {
                    role: f"{index:x}" * 64
                    for index, role in enumerate(run_acceptance.CANDIDATE_BINDING_KEYS)
                },
            }
        )
    )
    configured_paths: dict[str, str] = {role: str(path) for role, path in production_paths.items()}
    if mutation == "missing":
        configured_paths.pop("hardware_evidence_sha256")
    elif mutation == "extra":
        configured_paths["unknown_evidence_sha256"] = str(root / "unknown.json")
    elif mutation == "hash_only":
        configured_paths["hardware_evidence_sha256"] = "e" * 64
    elif mutation == "outside":
        outside = tmp_path / "outside.json"
        outside.write_bytes(b"outside")
        configured_paths["hardware_evidence_sha256"] = str(outside)
    elif mutation == "symlink":
        link = root / "hardware-link.json"
        link.symlink_to(production_paths["hardware_evidence_sha256"])
        configured_paths["hardware_evidence_sha256"] = str(link)
    measurement_candidate = run_acceptance.CandidateBinding(
        VERSION,
        commit,
        sha256(security.read_bytes()).hexdigest(),
        {
            role: f"{index:x}" * 64
            for index, role in enumerate(run_acceptance.CANDIDATE_BINDING_KEYS)
        },
    )
    suites, metrics = run_acceptance.SyntheticAcceptanceRunner().run(measurement_candidate)
    current = datetime.now(UTC)
    measurements = root / "acceptance-measurements.json"
    measurements.write_bytes(
        canonical(
            {
                "schema_version": "tuntun.acceptance-measurements.v1",
                "candidate_binding": {
                    "schema_version": "tuntun.acceptance-candidate-binding.v1",
                    "version": measurement_candidate.version,
                    "commit": measurement_candidate.commit,
                    "security_evidence_sha256": (measurement_candidate.security_evidence_sha256),
                    "binding_hashes": dict(measurement_candidate.binding_hashes),
                },
                "suite_results": {name: result.to_report() for name, result in suites.items()},
                "metrics": metrics,
                "severity_0_count": 0,
                "severity_1_count": 0,
                "started_at": (current - timedelta(minutes=2)).isoformat().replace("+00:00", "Z"),
                "ended_at": (current - timedelta(minutes=1)).isoformat().replace("+00:00", "Z"),
            }
        )
    )
    raw = json.loads(config_path.read_bytes())
    raw["acceptance_verification"] = {
        "kind": "bound_artifacts",
        "candidate_binding": str(candidate),
        "qualification_manifest": str(qualification),
        "measurements": {
            "kind": "content_free_acceptance_measurements_v1",
            "path": str(measurements),
        },
        "signer_service": "tuntun.release.acceptance",
        "artifact_roots": [str(root)],
        "output_roots": [str(root)],
        "production_evidence": configured_paths,
    }
    config_path.write_bytes(canonical(raw))

    composition = load_release_ceremony_composition(config_path)
    try:
        with pytest.raises((PermissionError, ValueError), match=reason):
            composition.release_verification_dependencies(
                current_candidate=(VERSION, COMMIT),
                now=datetime.now(UTC),
            )
    finally:
        composition.close()


def test_release_composition_rejects_equivalent_but_unconfigured_signer_registry_path(
    tmp_path: Path,
) -> None:
    keys = {"acceptance": _signed_key("acceptance-v1", "acceptance")}
    registry_path = _registry_for_keys(tmp_path, keys)
    copied_registry = tmp_path / "copied-signers.json"
    copied_registry.write_bytes(registry_path.read_bytes())
    config_path = _production_composition_config_for_keys(
        tmp_path,
        keys,
        registry_path=registry_path,
    )

    composition = load_release_ceremony_composition(config_path)
    try:
        with pytest.raises(PermissionError, match="registry path mismatch"):
            composition.require_signer_registry_paths(
                copied_registry,
                Path("security/schemas/evidence-signers-v1.schema.json").resolve(),
            )
    finally:
        composition.close()
