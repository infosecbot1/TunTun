from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Annotated

import typer
from tuntun_core.adapters.openai.activation_commissioning import (
    OpenAIProductionSpeechActivationClient,
)
from tuntun_core.adapters.openai.client import build_openai_client_from_runtime_identity
from tuntun_core.adapters.openai.runtime_identity import (
    production_openai_runtime_provider_identities,
)
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
    SqlCloudActivationEvidenceStore,
)
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.deploy.lifecycle import InstallationError
from tuntun_core.deploy.runtime_control import ProductionRuntimeControl
from tuntun_core.services.identity.runtime import SecretProviderTask1IdentityKeyProvider
from tuntun_core.services.providers.openai_speech_activation_commissioning import (
    OpenAISpeechActivationApproval,
    OpenAISpeechActivationCommissioner,
    SqlOpenAISpeechActivationCommissioningGateway,
    SqlOpenAISpeechActivationPolicyGuard,
)
from tuntun_core.services.providers.tts_activation import (
    ProductionCloudSttActivationEvidenceVerifier,
    ProductionCloudTtsActivationEvidenceVerifier,
)
from tuntun_core.services.secrets import SECRET_IDS

from ._lifecycle_common import emit_json, fail_closed, keychain, layout

providers_app = typer.Typer(no_args_is_help=True, help="Coordinate provider lifecycle gates.")
_OWNER_APPROVAL_REQUIRED = "openai-speech-activation-owner-approval-required"
_COMMISSIONING_UNAVAILABLE = "openai-speech-activation-commissioning-unavailable"


class _SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


@providers_app.command("disable-new")
def disable_new(
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
) -> None:
    """Disable new provider egress through the installed lifecycle gate."""
    try:
        payload = ProductionRuntimeControl(layout()).disable_new_provider_attempts()
    except InstallationError as error:
        fail_closed(str(error))
    emit_json(payload, enabled=json_output)


@providers_app.command("drain")
def drain(
    timeout_seconds: Annotated[int, typer.Option("--timeout-seconds", min=1, max=300)] = 30,
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
) -> None:
    """Wait for in-flight provider network calls to reach zero."""
    try:
        payload = ProductionRuntimeControl(layout()).drain_provider_calls(timeout_seconds)
    except InstallationError as error:
        fail_closed(str(error))
    emit_json(payload, enabled=json_output)


@providers_app.command("commission-openai-speech")
def commission_openai_speech(
    owner_explicit_activation_commissioning: Annotated[
        bool,
        typer.Option(
            "--owner-explicit-activation-commissioning",
            help="Attest that the owner is explicitly commissioning OpenAI speech activation.",
        ),
    ] = False,
    allow_paid_openai_stt_probe: Annotated[
        bool,
        typer.Option(
            "--allow-paid-openai-stt-probe",
            help="Allow the bounded paid OpenAI speech-to-text activation probe.",
        ),
    ] = False,
    allow_paid_openai_tts_probe: Annotated[
        bool,
        typer.Option(
            "--allow-paid-openai-tts-probe",
            help="Allow the bounded paid OpenAI text-to-speech activation probe.",
        ),
    ] = False,
    commit_current_sql_evidence: Annotated[
        bool,
        typer.Option(
            "--commit-current-sql-evidence",
            help="Commit the signed current STT/TTS activation evidence to SQLCipher.",
        ),
    ] = False,
    json_output: Annotated[bool, typer.Option("--json", help="Emit JSON status.")] = False,
) -> None:
    """Commission current OpenAI STT/TTS activation evidence after exact owner opt-in."""
    if (
        owner_explicit_activation_commissioning is not True
        or allow_paid_openai_stt_probe is not True
        or allow_paid_openai_tts_probe is not True
        or commit_current_sql_evidence is not True
    ):
        typer.echo(_OWNER_APPROVAL_REQUIRED, err=True)
        raise typer.Exit(code=70)
    approval = OpenAISpeechActivationApproval(
        owner_explicit_activation_commissioning=True,
        allow_paid_openai_stt_probe=True,
        allow_paid_openai_tts_probe=True,
        commit_current_sql_evidence=True,
    )
    try:
        result = asyncio.run(build_openai_speech_activation_commissioner().commission(approval))
    except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
        typer.echo(_COMMISSIONING_UNAVAILABLE, err=True)
        raise typer.Exit(code=70) from None
    emit_json(result.to_public_dict(), enabled=json_output)


def build_openai_speech_activation_commissioner() -> OpenAISpeechActivationCommissioner:
    secrets = keychain()
    task1_keys = SecretProviderTask1IdentityKeyProvider(secrets).current_keys()
    database_key = secrets.get(*SECRET_IDS["database"])
    clock = _SystemClock()
    uow_factory = AsyncUnitOfWorkFactory(create_sqlcipher_engine(layout().database, database_key))
    runtime_identities = production_openai_runtime_provider_identities()
    stt_verifier = ProductionCloudSttActivationEvidenceVerifier(
        commitment_root=task1_keys.receipt.root_key,
        key_id=task1_keys.receipt.key_id,
    )
    tts_verifier = ProductionCloudTtsActivationEvidenceVerifier(
        commitment_root=task1_keys.receipt.root_key,
        key_id=task1_keys.receipt.key_id,
    )
    store = SqlCloudActivationEvidenceStore(
        uow_factory,
        stt_verifier=stt_verifier,
        tts_verifier=tts_verifier,
        clock=clock,
    )
    policy_guard = SqlOpenAISpeechActivationPolicyGuard(
        uow_factory,
        runtime_identities,
        clock,
    )
    commissioning_gateway = SqlOpenAISpeechActivationCommissioningGateway(
        uow_factory,
        policy_guard=policy_guard,
        clock=clock,
    )

    def client_factory() -> OpenAIProductionSpeechActivationClient:
        return OpenAIProductionSpeechActivationClient(
            build_openai_client_from_runtime_identity(
                secrets,
                runtime_identities,
            ),
            gateway=commissioning_gateway,
        )

    return OpenAISpeechActivationCommissioner(
        policy_guard=policy_guard,
        client_factory=client_factory,
        evidence_store=store,
        clock=clock,
        commitment_root=task1_keys.receipt.root_key,
        key_id=task1_keys.receipt.key_id,
    )
