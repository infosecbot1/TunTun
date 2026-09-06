from __future__ import annotations

import inspect

from scripts.collect_target_runtime import (
    BOOT_ID_COMMAND,
    HARDWARE_ID_COMMAND,
    collect_target_runtime,
)
from scripts.run_network_vantage_scan import scan_target
from tests.security.task5_evidence_support import make_target_receipts


def test_target_collector_executes_real_process_dns_socket_and_packet_sources(tmp_path) -> None:
    receipts = make_target_receipts(tmp_path)
    runner = receipts.runner.target_runner
    runtime = receipts.receipts["target_runtime"]

    assert set(runner.commands) >= {
        ("ps", "-axo", "pid=,ppid=,uid=,comm="),
        ("scutil", "--dns"),
        ("lsof", "-nP", "-iTCP", "-sTCP:LISTEN"),
        ("lsof", "-nP", "-i"),
        HARDWARE_ID_COMMAND,
        BOOT_ID_COMMAND,
    }
    assert any(call[:2] == ("openssl", "x509") for call in runner.commands)
    assert runner.packet_header_capture_started
    assert runner.endpoint_count_raw_fact_roles == {
        "process_tree",
        "dns",
        "listeners",
        "sockets",
        "packet_egress",
    }
    assert runtime.payload["fact_artifacts"].keys() == {
        "process_tree",
        "dns",
        "listeners",
        "sockets",
        "packet_egress",
    }
    assert runner.packet_payload_bytes_retained == 0
    assert runtime.payload["commit"] == receipts.candidate.commit
    assert runtime.payload["candidate_version"] == receipts.candidate.version
    assert (
        runtime.payload["installed_artifact_sha256"] == receipts.candidate.installed_artifact_sha256
    )
    assert runtime.payload["config_sha256"] == receipts.runner.config_sha256()
    assert runtime.payload["boot_id"]
    assert (
        runtime.payload["collection_nonce_b64"]
        == receipts.requests["target_runtime"].payload["nonce_b64"]
    )


def test_runtime_collector_has_no_candidate_or_caller_fact_payload_seam() -> None:
    assert tuple(inspect.signature(collect_target_runtime).parameters) == (
        "commissioning_envelope",
        "commissioning_schema",
        "request_envelope",
        "request_schema",
        "registry",
        "runner",
        "signer",
        "runtime_root",
        "config_root",
    )
    assert tuple(inspect.signature(scan_target).parameters) == (
        "commissioning_envelope",
        "commissioning_schema",
        "request_envelope",
        "request_schema",
        "runtime_envelope",
        "runtime_schema",
        "registry",
        "vantage",
        "scanner",
        "signer",
    )


def test_lan_and_outer_scanners_execute_from_distinct_commissioned_nodes(tmp_path) -> None:
    receipts = make_target_receipts(tmp_path)
    lan = receipts.receipts["lan_scan"]
    outer = receipts.receipts["outer_scan"]

    assert lan.payload["scanner_identity"] != outer.payload["scanner_identity"]
    assert {lan.payload["vantage"], outer.payload["vantage"]} == {"lan", "outer"}
    assert lan.payload["runtime_receipt_sha256"] == outer.payload["runtime_receipt_sha256"]
    assert (
        lan.payload["boot_id"]
        == outer.payload["boot_id"]
        == receipts.receipts["target_runtime"].payload["boot_id"]
    )
    assert all(call[:3] == ("nmap", "-sT", "-Pn") for call in receipts.runner.network_scan_calls)
