from __future__ import annotations

import asyncio
import json
import logging
import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

import pytest
from tuntun_testing.scenario import (
    B2Evidence,
    FoundationResourceEvidence,
    ScenarioGateDocument,
    ScenarioGateRecord,
)
from tuntun_testing.scenario_io import ScenarioInput

from scripts import run_scenarios as scenario_gate

_TERMINAL_RSS_LIMIT = 32 * 1024 * 1024
_PEAK_RSS_LIMIT = 128 * 1024 * 1024
_PRIVACY_BLOCK_P95_LIMIT_MS = 250
_ROOT = Path(__file__).absolute().parents[3]


def _at_limits() -> B2Evidence:
    return B2Evidence(
        status="pass",
        warmup_turns=50,
        terminal_rss_growth_bytes=_TERMINAL_RSS_LIMIT,
        peak_rss_growth_bytes=_PEAK_RSS_LIMIT,
        privacy_block_p95_ms=_PRIVACY_BLOCK_P95_LIMIT_MS,
        private_sentinel_count=0,
        duplicate_effect_count=0,
    )


def test_b2_evidence_accepts_every_exact_threshold() -> None:
    assert _at_limits().status == "pass"


@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("terminal_rss_growth_bytes", _TERMINAL_RSS_LIMIT + 1),
        ("peak_rss_growth_bytes", _PEAK_RSS_LIMIT + 1),
        ("privacy_block_p95_ms", _PRIVACY_BLOCK_P95_LIMIT_MS + 1),
        ("private_sentinel_count", 1),
        ("duplicate_effect_count", 1),
    ),
)
def test_b2_evidence_rejects_one_unit_beyond_every_threshold(
    field: str,
    value: int,
) -> None:
    with pytest.raises(ValueError, match="invalid-b2-evidence"):
        replace(_at_limits(), **{field: value})


@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("terminal_rss_growth_bytes", _TERMINAL_RSS_LIMIT + 1),
        ("peak_rss_growth_bytes", _PEAK_RSS_LIMIT + 1),
        ("privacy_block_p95_ms", _PRIVACY_BLOCK_P95_LIMIT_MS + 1),
        ("private_sentinel_count", 1),
        ("duplicate_effect_count", 1),
    ),
)
def test_parent_rejects_child_b2_claim_one_unit_beyond_threshold(
    field: str,
    value: int,
) -> None:
    valid = _at_limits().to_mapping()
    assert scenario_gate._valid_b2(valid)
    invalid = dict(valid)
    invalid[field] = value
    assert not scenario_gate._valid_b2(invalid)


def test_parent_requires_measured_b2_for_a_500_turn_resource_gate() -> None:
    prepared = scenario_gate._prepare_gate_invocation(
        ["--turns", "500", "--assert-resource-bounds", "--json"],
        _ROOT,
    )
    document_model = ScenarioGateDocument(
        scenarios=(
            ScenarioGateRecord(
                name="guest-hinglish",
                turns=500,
                result_chain_sha256="0" * 64,
            ),
        ),
        foundation_resources=FoundationResourceEvidence(
            status="pass",
            fd_baseline=7,
            fd_after=7,
            fd_delta=0,
            pending_tasks_baseline=0,
            pending_tasks_after=0,
            pending_tasks_delta=0,
        ),
    )
    document = json.loads(document_model.canonical_json())

    assert document["b2"]["status"] == "not_measured"
    assert not scenario_gate._valid_gate_document(document, prepared)


@pytest.mark.parametrize(
    ("platform", "raw", "expected"),
    (
        ("darwin", 4096, 4096),
        ("linux", 4096, 4096 * 1024),
    ),
)
def test_peak_rss_units_are_normalized_to_bytes(
    platform: str,
    raw: int,
    expected: int,
) -> None:
    assert scenario_gate._normalize_peak_rss_bytes(raw, platform=platform) == expected


def test_peak_rss_normalization_fails_on_unsupported_platform() -> None:
    with pytest.raises(RuntimeError, match="rss-measurement-unavailable"):
        scenario_gate._normalize_peak_rss_bytes(4096, platform="unsupported")


def test_b2_builder_uses_nearest_rank_p95_and_counts_duplicate_effects() -> None:
    privacy_samples = (*([249] * 18), 250, 999)
    evidence = scenario_gate._build_b2_evidence(
        terminal_rss_before=100,
        terminal_rss_after=100 + _TERMINAL_RSS_LIMIT,
        peak_rss_before=200,
        peak_rss_after=200 + _PEAK_RSS_LIMIT,
        privacy_block_samples_ms=privacy_samples,
        private_sentinel_count=0,
        effect_ids=("effect-a", "effect-b"),
    )

    assert evidence == _at_limits()

    with pytest.raises(ValueError, match="invalid-b2-evidence"):
        scenario_gate._build_b2_evidence(
            terminal_rss_before=100,
            terminal_rss_after=99,
            peak_rss_before=200,
            peak_rss_after=199,
            privacy_block_samples_ms=(0,),
            private_sentinel_count=0,
            effect_ids=("duplicate", "duplicate"),
        )


def test_b2_builder_clamps_released_rss_to_zero_growth() -> None:
    evidence = scenario_gate._build_b2_evidence(
        terminal_rss_before=200,
        terminal_rss_after=100,
        peak_rss_before=200,
        peak_rss_after=100,
        privacy_block_samples_ms=(0,),
        private_sentinel_count=0,
        effect_ids=("effect-a",),
    )

    assert evidence.terminal_rss_growth_bytes == 0
    assert evidence.peak_rss_growth_bytes == 0


@pytest.mark.asyncio
async def test_private_sentinel_capture_observes_stdout_stderr_logs_and_trace() -> None:
    sentinel = "synthetic-private-sentinel-c23"

    class LeakingRunner:
        async def run_async(self, _value: object, *, turn_index: int) -> object:
            assert turn_index == 7
            print(sentinel)
            print(sentinel, file=sys.stderr)
            logging.getLogger("tuntun.c23.sink-test").warning(sentinel)
            return SimpleNamespace(events=(sentinel,))

    _result, sinks = await scenario_gate._run_captured_turn(LeakingRunner(), object(), 7)

    assert sinks.count(sentinel.encode()) == 4


@pytest.mark.asyncio
@pytest.mark.parametrize("leak", ("fd", "task"))
async def test_foundation_resource_gate_checks_fd_and_task_leaks_independently(
    leak: str,
) -> None:
    raw = (_ROOT / "tests/fixtures/scenarios/guest-hinglish.yaml").read_bytes()
    value = ScenarioInput("guest-hinglish.yaml", raw, 1, 1)
    descriptors: list[int] = []
    tasks: list[asyncio.Task[None]] = []

    async def wait_forever() -> None:
        await asyncio.Event().wait()

    def observer(_turn_index: int) -> None:
        if leak == "fd":
            descriptors.append(os.open("/dev/null", os.O_RDONLY))
        else:
            tasks.append(asyncio.create_task(wait_forever()))

    try:
        with pytest.raises(AssertionError, match="resource-bound-failed"):
            await scenario_gate._execute((value,), 1, True, observer)
    finally:
        for descriptor in descriptors:
            os.close(descriptor)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


@pytest.mark.asyncio
async def test_b2_privacy_probe_uses_supervisor_path_not_fake_reachy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tuntun_testing.fake_reachy import FakeReachy
    from tuntun_testing.privacy_supervisor_probe import (
        shutdown_privacy_supervisor_probe_harnesses,
    )

    async def forbidden_stop_all(self: FakeReachy, turn_id: UUID | None) -> object:
        del self, turn_id
        raise AssertionError("legacy FakeReachy.stop_all path used")

    monkeypatch.setattr(FakeReachy, "stop_all", forbidden_stop_all)

    try:
        latency = await scenario_gate._measure_privacy_block_ms(0)
    finally:
        cleanup = await shutdown_privacy_supervisor_probe_harnesses()

    assert type(latency) is int
    assert 0 <= latency <= _PRIVACY_BLOCK_P95_LIMIT_MS
    assert cleanup.closed_harnesses >= 1
    assert cleanup.temp_roots_removed


@pytest.mark.asyncio
async def test_b2_privacy_probe_bootstraps_real_sqlcipher_production_runtime() -> None:
    from tuntun_core.services.privacy.component_reconciliation import ACK_NAMES
    from tuntun_testing.privacy_supervisor_probe import (
        run_privacy_supervisor_activation_probe,
        shutdown_privacy_supervisor_probe_harnesses,
    )

    try:
        result = await run_privacy_supervisor_activation_probe(0)
    finally:
        cleanup = await shutdown_privacy_supervisor_probe_harnesses()

    assert result.bootstrap_runtime_type == "PrivacyPostResponseProductionRuntime"
    assert result.authority_store_type == "PrivacyAuthorityStore"
    assert result.authority_native_close_count >= 1
    assert result.repository_type == "PrivacyPostResponseJobRepository"
    assert result.activation_receipt_id == result.receipt.receipt_id
    assert result.activation_job_persisted is True
    assert result.activation_component_count == len(result.receipt.missing_acknowledgements)
    assert result.activation_component_count > 0
    assert result.persisted_job_count >= 1
    assert result.persisted_component_count >= len(ACK_NAMES)
    assert result.slow_ack_started == (
        "stt",
        "llm",
        "tts",
        "outputs",
        "graph",
        "ephemeral",
        "identity_buffers",
        "admin_cache",
    )
    assert result.circuit_open_observed is False
    assert result.saturated_mailbox_depth >= 128
    assert result.global_sweep_requested
    assert cleanup.closed_harnesses >= 1
    assert cleanup.temp_roots_removed


@pytest.mark.asyncio
async def test_b2_campaign_excludes_exactly_fifty_warmup_turns(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tuntun_testing import scenario as scenario_module

    raw = (_ROOT / "tests/fixtures/scenarios/guest-hinglish.yaml").read_bytes()
    value = ScenarioInput("guest-hinglish.yaml", raw, 1, 1)
    calls: list[int] = []
    original = scenario_module.ScenarioRunner.run_async

    async def counted_run(
        self: object,
        scenario: ScenarioInput,
        *,
        turn_index: int = 0,
    ) -> object:
        calls.append(turn_index)
        return await original(self, scenario, turn_index=turn_index)  # type: ignore[arg-type]

    rss = iter((1_000_000, 1_000_000))
    peak = iter((2_000_000, 2_000_000))
    privacy_samples: list[int] = []

    async def privacy_probe(turn_index: int) -> int:
        privacy_samples.append(turn_index)
        return 1

    async def warm_privacy_runtime() -> None:
        return None

    monkeypatch.setattr(scenario_module.ScenarioRunner, "run_async", counted_run)
    monkeypatch.setattr(scenario_gate, "_current_rss_bytes", lambda: next(rss))
    monkeypatch.setattr(scenario_gate, "_peak_rss_bytes", lambda: next(peak))
    monkeypatch.setattr(
        scenario_gate,
        "_warm_privacy_block_measurement_runtime",
        warm_privacy_runtime,
    )
    monkeypatch.setattr(scenario_gate, "_measure_privacy_block_ms", privacy_probe)

    records, resources, b2 = await scenario_gate._execute(
        (value,),
        500,
        True,
        None,
    )

    assert len(calls) == 550
    assert calls[:50] == list(range(50))
    assert calls[50:] == list(range(500))
    assert privacy_samples == list(range(500))
    assert len(records) == 1
    assert resources.status == "pass"
    assert b2 == B2Evidence(
        status="pass",
        warmup_turns=50,
        terminal_rss_growth_bytes=0,
        peak_rss_growth_bytes=0,
        privacy_block_p95_ms=1,
        private_sentinel_count=0,
        duplicate_effect_count=0,
    )


def test_real_child_b2_gate_uses_only_manifested_runtime_imports() -> None:
    result = subprocess.run(
        (
            sys.executable,
            str(_ROOT / "scripts/run_scenarios.py"),
            "--turns",
            "500",
            "--assert-resource-bounds",
            "--json",
        ),
        cwd=_ROOT,
        check=False,
        capture_output=True,
        timeout=int(
            scenario_gate._CHILD_TIMEOUT_SECONDS + scenario_gate._CHILD_CLEANUP_SECONDS + 30
        ),
    )

    assert result.returncode == 0
    assert result.stderr == b""
    assert json.loads(result.stdout)["b2"]["status"] == "pass"


@pytest.mark.parametrize(
    "setup",
    (
        ("rss = iter((0, 32 * 1024 * 1024 + 1))\ngate._current_rss_bytes = lambda: next(rss)"),
        ("peak = iter((0, 128 * 1024 * 1024 + 1))\ngate._peak_rss_bytes = lambda: next(peak)"),
        "gate._measure_privacy_block_ms = lambda _index: 251",
        (
            "original_capture = gate._run_captured_turn\n"
            "async def leaking_capture(runner, value, turn_index):\n"
            "    result, sinks = await original_capture(runner, value, turn_index)\n"
            "    return result, sinks + b'synthetic-namaste-hello'\n"
            "gate._run_captured_turn = leaking_capture"
        ),
        "gate._effect_ids_for_result = lambda _result: ('duplicate-effect',)",
        (
            "def unsupported_rss():\n"
            "    raise RuntimeError('rss-measurement-unavailable')\n"
            "gate._current_rss_bytes = unsupported_rss"
        ),
    ),
)
def test_every_b2_invariant_failure_has_one_bounded_content_free_diagnostic(
    setup: str,
) -> None:
    code = f"""
from pathlib import Path
from scripts import run_scenarios as gate
gate._current_rss_bytes = lambda: 0
gate._peak_rss_bytes = lambda: 0
gate._measure_privacy_block_ms = lambda _index: 0
{setup}
raise SystemExit(gate.main(
    ["--turns", "500", "--assert-resource-bounds", "--json"],
    _turn_observer=lambda _index: None,
    _repository_root=Path.cwd(),
))
"""
    result = subprocess.run(
        (sys.executable, "-c", code),
        cwd=_ROOT,
        check=False,
        capture_output=True,
        timeout=int(
            scenario_gate._CHILD_TIMEOUT_SECONDS + scenario_gate._CHILD_CLEANUP_SECONDS + 30
        ),
    )

    assert result.returncode == 1
    assert result.stdout == b""
    assert result.stderr == b"scenario-gate: failed\n"
    assert b"synthetic-namaste-hello" not in result.stdout + result.stderr
