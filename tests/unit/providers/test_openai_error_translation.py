from __future__ import annotations

import httpx
import pytest
from openai import APIStatusError, OpenAIError
from tuntun_core.adapters.openai.errors import translate_openai_error


def _status_error(status_code: int) -> APIStatusError:
    request = httpx.Request("POST", "https://api.openai.invalid/v1/responses")
    response = httpx.Response(status_code, request=request)
    return APIStatusError("synthetic provider failure", response=response, body=None)


def test_transport_error_after_gateway_claim_is_never_releasable_as_unsent() -> None:
    error = httpx.ConnectError("synthetic secret must not be serialized")

    translated = translate_openai_error(error, after_claim=True)

    assert translated.disposition == "unknown"
    assert translated.status_code == 0
    assert translated.evidence_code == "openai_transport"
    assert "secret" not in str(translated)


def test_only_preclaim_transport_failure_can_be_proven_never_sent() -> None:
    translated = translate_openai_error(httpx.ConnectError("synthetic"), after_claim=False)

    assert translated.disposition == "never_sent"


def test_retryable_status_before_gateway_claim_remains_unsent() -> None:
    translated = translate_openai_error(_status_error(429), after_claim=False)

    assert translated.status_code == 429
    assert translated.disposition == "never_sent"
    assert translated.evidence_code == "http_429"


def test_nonretryable_client_status_is_counted_as_sent_even_before_claim() -> None:
    translated = translate_openai_error(_status_error(401), after_claim=False)

    assert translated.status_code == 401
    assert translated.disposition == "sent"
    assert translated.evidence_code == "http_401"


def test_server_status_after_gateway_claim_remains_unknown() -> None:
    translated = translate_openai_error(_status_error(500), after_claim=True)

    assert translated.status_code == 500
    assert translated.disposition == "unknown"
    assert translated.evidence_code == "http_500"


def test_timeout_translates_to_retryable_408_without_provider_message() -> None:
    translated = translate_openai_error(
        httpx.ReadTimeout("synthetic private prompt text"),
        after_claim=False,
    )

    assert translated.status_code == 408
    assert translated.disposition == "never_sent"
    assert translated.evidence_code == "http_408"
    assert "private prompt" not in str(translated)


def test_openai_base_error_is_treated_as_transport_failure() -> None:
    translated = translate_openai_error(OpenAIError("synthetic"), after_claim=False)

    assert translated.status_code == 0
    assert translated.disposition == "never_sent"
    assert translated.evidence_code == "openai_transport"


def test_non_provider_error_is_rejected() -> None:
    with pytest.raises(TypeError, match="not an OpenAI transport error"):
        translate_openai_error(ValueError("local bug"), after_claim=False)
