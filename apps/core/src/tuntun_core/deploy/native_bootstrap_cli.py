from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from tuntun_core.deploy.bootstrap_preflight import production_clean_bootstrap_preflight
from tuntun_core.deploy.native_bootstrap import (
    open_production_external_owner_authority,
    reap_native_ctap2_proxy,
    verified_candidate_context_from_native_descriptors,
)
from tuntun_core.deploy.preflight import (
    Check,
    PreflightReport,
    serialize_content_safe_report,
)


def _report(reason: str) -> PreflightReport:
    return PreflightReport(
        "tuntun.preflight.v1",
        "install",
        False,
        (Check("trusted_owner_target", False, reason),),
        None,
        None,
        None,
        None,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Native bootstrap descriptor handoff.")
    parser.add_argument("--native-bootstrap-context-fd", type=int, required=True)
    parser.add_argument("--native-bootstrap-ctap2-proxy-pid", type=int, default=0)
    parser.add_argument("--native-launcher", type=Path, required=True)
    parser.add_argument("--native-launcher-fd", type=int, required=True)
    parser.add_argument("--candidate-dir", type=Path, required=True)
    parser.add_argument("--manifest-fd", type=int, required=True)
    parser.add_argument("--authorization", type=Path, required=True)
    parser.add_argument("--authorization-fd", type=int, required=True)
    parser.add_argument("--owner-trust", type=Path, required=True)
    parser.add_argument("--owner-trust-fd", type=int, required=True)
    parser.add_argument("--owner-presence", type=Path, required=True)
    parser.add_argument("--owner-presence-fd", type=int, required=True)
    parser.add_argument("--enrolled-owner-credential-fd", type=int, required=True)
    parser.add_argument("--runtime-root", type=Path, required=True)
    parser.add_argument("--runtime-root-fd", type=int, required=True)
    parser.add_argument("--runtime-manifest", type=Path, required=True)
    parser.add_argument("--runtime-manifest-fd", type=int, required=True)
    parser.add_argument("--source-policy-fd", type=int, required=True)
    parser.add_argument("--runtime-python-fd", type=int, required=True)
    parser.add_argument("--home", type=Path, default=Path.home())
    args = parser.parse_args()
    try:
        os.fstat(args.native_bootstrap_context_fd)
        os.fstat(args.enrolled_owner_credential_fd)
        external_owner_authority = open_production_external_owner_authority(
            native_bootstrap_context_fd=args.native_bootstrap_context_fd,
            enrolled_owner_credential_fd=args.enrolled_owner_credential_fd,
        )
        with verified_candidate_context_from_native_descriptors(
            candidate_dir=args.candidate_dir,
            manifest_fd=args.manifest_fd,
            authorization_path=args.authorization,
            authorization_fd=args.authorization_fd,
            owner_trust_path=args.owner_trust,
            owner_trust_fd=args.owner_trust_fd,
            owner_presence_receipt_path=args.owner_presence,
            owner_presence_receipt_fd=args.owner_presence_fd,
            enrolled_owner_credential_fd=args.enrolled_owner_credential_fd,
            external_owner_authority=external_owner_authority,
            materialized_runtime_root=args.runtime_root,
            materialized_runtime_manifest_path=args.runtime_manifest,
            materialized_runtime_root_fd=args.runtime_root_fd,
            materialized_runtime_manifest_fd=args.runtime_manifest_fd,
            source_policy_fd=args.source_policy_fd,
            runtime_python_fd=args.runtime_python_fd,
            native_launcher_path=args.native_launcher,
            native_launcher_fd=args.native_launcher_fd,
        ):
            verified = production_clean_bootstrap_preflight(
                candidate_dir=args.candidate_dir,
                authorization_path=args.authorization,
                owner_trust_path=args.owner_trust,
                owner_presence_receipt_path=args.owner_presence,
                home=args.home,
            )
            report = verified.report
    except Exception:
        report = _report("trusted_bootstrap_unavailable")
    finally:
        reap_native_ctap2_proxy(args.native_bootstrap_ctap2_proxy_pid)
    print(json.dumps(serialize_content_safe_report(report), sort_keys=True, separators=(",", ":")))
    raise SystemExit(0 if report.ok else 78)


if __name__ == "__main__":
    main()
