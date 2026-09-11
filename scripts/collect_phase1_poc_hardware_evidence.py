#!/usr/bin/env python3
"""Collect content-free Phase 1 physical POC evidence from a trusted adapter."""

from __future__ import annotations

import argparse
import asyncio
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from tuntun_core.adapters.poc.phase1_hardware_harness import (
    build_phase1_poc_hardware_collector,
    require_phase1_poc_hardware_gate,
    write_owner_only_phase1_poc_evidence,
)
from tuntun_core.services.poc.phase1_hardware_harness import (
    Phase1PocEvidenceBindings,
    Phase1PocHardwareCollector,
    Phase1PocHardwareHarnessError,
    canonical_phase1_poc_evidence,
)

CollectorFactory = Callable[[], Phase1PocHardwareCollector]
_CONTROL_FLOW_EXCEPTIONS = (
    asyncio.CancelledError,
    KeyboardInterrupt,
    SystemExit,
    GeneratorExit,
)


def main(
    argv: Sequence[str] | None = None,
    *,
    environ: Mapping[str, str] | None = None,
    collector_factory: CollectorFactory | None = None,
) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--expected-source-commit", required=True)
    parser.add_argument("--expected-a05-evidence-sha256", required=True)
    parser.add_argument("--expected-capability-report-sha256", required=True)
    parser.add_argument("--expected-commissioning-state-sha256", required=True)
    parser.add_argument("--expected-runtime-inventory-sha256", required=True)
    parser.add_argument("--expected-wake-model-receipt-sha256", required=True)
    parser.add_argument("--expected-stop-model-receipt-sha256", required=True)
    parser.add_argument("--expected-vad-model-receipt-sha256", required=True)
    args = parser.parse_args(argv)

    try:
        require_phase1_poc_hardware_gate(environ)
        factory = (
            build_phase1_poc_hardware_collector if collector_factory is None else collector_factory
        )
        collector = factory()
        observations = collector.collect()
        raw = canonical_phase1_poc_evidence(
            Phase1PocEvidenceBindings(
                source_commit=args.expected_source_commit,
                a05_evidence_sha256=args.expected_a05_evidence_sha256,
                capability_report_sha256=args.expected_capability_report_sha256,
                commissioning_state_sha256=args.expected_commissioning_state_sha256,
                runtime_inventory_sha256=args.expected_runtime_inventory_sha256,
                wake_model_receipt_sha256=args.expected_wake_model_receipt_sha256,
                stop_model_receipt_sha256=args.expected_stop_model_receipt_sha256,
                vad_model_receipt_sha256=args.expected_vad_model_receipt_sha256,
            ),
            observations,
        )
        write_owner_only_phase1_poc_evidence(args.output, raw)
    except Phase1PocHardwareHarnessError as error:
        parser.exit(70, f"{error}\n")
    except (OSError, TypeError, ValueError):
        parser.exit(70, "phase1-poc-hardware-evidence-rejected\n")
    except BaseException as error:
        if isinstance(error, _CONTROL_FLOW_EXCEPTIONS):
            raise
        parser.exit(70, "phase1-poc-hardware-evidence-rejected\n")
    print("phase1-poc-hardware-evidence=written-untrusted")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
