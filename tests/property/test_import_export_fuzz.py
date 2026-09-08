from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import ValidationError
from tuntun_contracts.base import ContractParseError, parse_contract_json
from tuntun_core.services.data_lifecycle.export import ProfileTransferManifest


@given(data=st.binary(max_size=1_048_576))
@settings(max_examples=80, deadline=None)
def test_profile_transfer_manifest_is_typed_or_rejected(data: bytes) -> None:
    try:
        value = parse_contract_json(
            ProfileTransferManifest,
            data,
            max_bytes=1_048_576,
            require_canonical=False,
        )
    except (ContractParseError, TypeError, ValueError, UnicodeError):
        return

    assert type(value) is ProfileTransferManifest
    assert value.schema_version == "tuntun.profile-transfer.v1"


def test_profile_transfer_manifest_is_closed_bounded_and_excludes_secrets() -> None:
    values = {
        "schema_version": "tuntun.profile-transfer.v1",
        "profile_id": UUID(int=1),
        "profile_version": 1,
        "exported_at": datetime(2026, 9, 7, tzinfo=UTC),
        "document_sha256": "a" * 64,
        "document_bytes": 1_024,
        "sections": ("profile", "persona", "consents", "memories"),
        "excluded_secrets": (
            "provider_credentials",
            "tls_private_keys",
            "passkey_private_keys",
            "recovery_private_key",
        ),
    }

    manifest = ProfileTransferManifest.model_validate(values)
    assert manifest.excluded_secrets == values["excluded_secrets"]
    with pytest.raises(ValidationError):
        ProfileTransferManifest.model_validate(values | {"document_bytes": 1_048_577})
    with pytest.raises(ValidationError):
        ProfileTransferManifest.model_validate(
            values | {"excluded_secrets": ("provider_credentials",) * 4}
        )
