from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import pytest
import tuntun_core.cli.commands.providers as providers_commands
from tuntun_core.cli.main import app
from tuntun_core.services.providers.openai_speech_activation_commissioning import (
    OpenAISpeechActivationApproval,
    OpenAISpeechActivationCommissioningResult,
    OpenAISpeechActivationPolicySnapshot,
)
from typer.testing import CliRunner


def test_openai_speech_activation_default_denies_before_builder(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    called = False

    def build() -> object:
        nonlocal called
        called = True
        raise AssertionError

    monkeypatch.setattr(providers_commands, "build_openai_speech_activation_commissioner", build)

    result = CliRunner().invoke(app, ["providers", "commission-openai-speech"])

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "openai-speech-activation-owner-approval-required\n"
    assert called is False


def test_openai_speech_activation_missing_one_exact_opt_in_flag_denies_before_builder(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    called = False

    def build() -> object:
        nonlocal called
        called = True
        raise AssertionError

    monkeypatch.setattr(providers_commands, "build_openai_speech_activation_commissioner", build)

    result = CliRunner().invoke(
        app,
        [
            "providers",
            "commission-openai-speech",
            "--owner-explicit-activation-commissioning",
            "--allow-paid-openai-stt-probe",
            "--commit-current-sql-evidence",
        ],
    )

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "openai-speech-activation-owner-approval-required\n"
    assert called is False


def test_openai_speech_activation_success_output_is_operator_safe_json(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    approvals: list[OpenAISpeechActivationApproval] = []

    class Commissioner:
        async def commission(
            self,
            approval: OpenAISpeechActivationApproval,
        ) -> OpenAISpeechActivationCommissioningResult:
            approvals.append(approval)
            return OpenAISpeechActivationCommissioningResult(
                status="commissioned",
                policy=OpenAISpeechActivationPolicySnapshot(
                    provider="openai",
                    endpoint="https://api.openai.com/v1",
                    region="global",
                    review_version=7,
                    project_id_commitment_sha256="a" * 64,
                    stt_model="gpt-transcribe",
                    tts_model="tts-1",
                ),
                stt_receipt_id=UUID(int=11),
                tts_receipt_id=UUID(int=12),
                stt_provider_request_id="req_stt_live_probe",
                tts_provider_request_id="req_tts_live_probe",
                measured_at=datetime(2026, 9, 9, 9, tzinfo=UTC),
                expires_at=datetime(2026, 9, 10, 9, tzinfo=UTC),
            )

    monkeypatch.setattr(
        providers_commands,
        "build_openai_speech_activation_commissioner",
        lambda: Commissioner(),
    )

    result = CliRunner().invoke(
        app,
        [
            "providers",
            "commission-openai-speech",
            "--owner-explicit-activation-commissioning",
            "--allow-paid-openai-stt-probe",
            "--allow-paid-openai-tts-probe",
            "--commit-current-sql-evidence",
            "--json",
        ],
    )

    assert result.exit_code == 0
    assert result.stderr == ""
    assert "private" not in result.stdout
    assert "sk-proj-" not in result.stdout
    assert "req_stt_live_probe" in result.stdout
    assert approvals == [
        OpenAISpeechActivationApproval(
            owner_explicit_activation_commissioning=True,
            allow_paid_openai_stt_probe=True,
            allow_paid_openai_tts_probe=True,
            commit_current_sql_evidence=True,
        )
    ]


def test_openai_speech_activation_runtime_failure_is_redacted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Commissioner:
        async def commission(self, approval: OpenAISpeechActivationApproval) -> object:
            del approval
            raise RuntimeError("private child phrase sk-proj-secret")

    monkeypatch.setattr(
        providers_commands,
        "build_openai_speech_activation_commissioner",
        lambda: Commissioner(),
    )

    result = CliRunner().invoke(
        app,
        [
            "providers",
            "commission-openai-speech",
            "--owner-explicit-activation-commissioning",
            "--allow-paid-openai-stt-probe",
            "--allow-paid-openai-tts-probe",
            "--commit-current-sql-evidence",
        ],
    )

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "openai-speech-activation-commissioning-unavailable\n"
