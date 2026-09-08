from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st
from tuntun_contracts.reachy_media import (
    MAX_AUDIO_PAYLOAD,
    MAX_CAMERA_PAYLOAD,
    MAX_HEADER,
    MEDIA_TYPE_AUDIO,
    MEDIA_TYPE_CAMERA,
    PREFIX,
    parse_prefix,
)


@given(data=st.binary(min_size=PREFIX.size, max_size=PREFIX.size))
@settings(max_examples=100, deadline=None)
def test_media_prefix_is_bounded_or_typed_reject(data: bytes) -> None:
    try:
        media_type, flags, header_bytes, payload_bytes = parse_prefix(data)
    except (TypeError, ValueError):
        return

    assert media_type in {MEDIA_TYPE_AUDIO, MEDIA_TYPE_CAMERA}
    assert flags == 0
    assert 0 <= header_bytes <= MAX_HEADER
    maximum_payload = MAX_CAMERA_PAYLOAD if media_type == MEDIA_TYPE_CAMERA else MAX_AUDIO_PAYLOAD
    assert 0 <= payload_bytes <= maximum_payload
