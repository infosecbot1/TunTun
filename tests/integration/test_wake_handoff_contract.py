from __future__ import annotations

from uuid import UUID

from tuntun_core.services.poc.wake_handoff import captured_turn_from_wake_handoff_frame
from tuntun_edge.bootstrap import wake as edge_wake
from tuntun_edge.bootstrap.wake import PostWakeTurn, WakeHandoffAdmission

TURN_ID = UUID("12345678-1234-5678-1234-567812345678")
PCM = b"\x01\x00\x02\x00"


def test_edge_stdio_handoff_payload_decodes_to_core_captured_turn() -> None:
    active_deployment_generation = 17
    admission = WakeHandoffAdmission(turn_id=TURN_ID, generation=active_deployment_generation)
    turn = PostWakeTurn(
        turn_id=TURN_ID,
        wav_bytes=edge_wake._pcm16_mono_wav(PCM),
        handoff_generation=active_deployment_generation,
        admission=admission,
    )

    frame = edge_wake._encode_wake_handoff_payload(turn)
    captured = captured_turn_from_wake_handoff_frame(
        frame,
        expected_handoff_generation=active_deployment_generation,
    )

    assert captured.turn_id == TURN_ID
    assert captured.handoff_generation == active_deployment_generation
    assert captured.claim_pcm() == bytearray(PCM)
