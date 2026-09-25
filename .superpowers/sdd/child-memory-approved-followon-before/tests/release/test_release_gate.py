from __future__ import annotations

import base64
import json
import sys
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from scripts.assemble_release import REQUIRED_ROLES, SIGNED_BUILD_ROLES
from scripts.evidence import EvidenceSigner, SignerRecord, SignerRegistry, canonical
from scripts.generate_evidence_schema_registry import (
    SCHEMA_PATHS,
    build_registry,
)
from scripts.generate_evidence_schema_registry import (
    main as generate_schema_registry,
)
from scripts.release_gate import (
    EVIDENCE_SCHEMA_ROLES,
    VerifiedCandidate,
    decide,
    load_evidence_schemas,
    merge_verified_draft_assets,
    record_verified_draft,
    verify_candidate,
    verify_publication_authorization,
    verify_publication_record,
)
from scripts.release_gate import (
    main as release_gate_main,
)


def test_default_publication_evidence_verifier_is_async(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import scripts.release_gate as release

    async def verifier(*_args: object, **_kwargs: object) -> object:
        return object()

    monkeypatch.setitem(
        sys.modules,
        "scripts.release_evidence_async",
        SimpleNamespace(verify_evidence_set_async=verifier),
    )

    assert release._default_evidence_verifier() is verifier


NOW = datetime(2026, 9, 11, 12, 0, tzinfo=UTC)
VERSION = "0.1.0-beta.1"
COMMIT = "d" * 40


class Clock:
    def now(self) -> datetime:
        return NOW


class RuntimeClock:
    def __init__(self, now: datetime) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now


def test_p1r0_and_all_evidence_hashes_must_match_candidate() -> None:
    hashes = {
        "acceptance_report_sha256": "a" * 64,
        "security_evidence_sha256": "b" * 64,
        "soak_evidence_sha256": "c" * 64,
        "family_trial_sha256": "d" * 64,
    }
    candidate = VerifiedCandidate(VERSION, COMMIT, "9" * 64, hashes, "8" * 64)
    p1r0 = SimpleNamespace(
        allowed=True,
        candidate_version=VERSION,
        candidate_commit=COMMIT,
        evidence_hashes={**hashes, "soak_evidence_sha256": "f" * 64},
    )
    tag = SimpleNamespace(valid=True, commit=COMMIT)

    result = decide(candidate, p1r0, tag, COMMIT)

    assert result.allowed is False
    assert result.failures == ("p1r0_binding",)


@pytest.fixture
def schema_registry_files(tmp_path: Path) -> tuple[Path, Path]:
    schema_dir = tmp_path / "schemas"
    schema_dir.mkdir()
    rows = []
    for role in sorted(EVIDENCE_SCHEMA_ROLES):
        path = schema_dir / f"{role}.schema.json"
        path.write_bytes(canonical({"type": "object", "additionalProperties": True}))
        rows.append(
            {
                "role": role,
                "status": "resolved",
                "path": str(path.relative_to(tmp_path)),
                "sha256": sha256(path.read_bytes()).hexdigest(),
            }
        )
    registry = tmp_path / "evidence-schema-paths-v1.json"
    registry.write_bytes(
        canonical({"schema_version": "tuntun.evidence-schema-paths.v1", "schemas": rows})
    )
    registry_schema = tmp_path / "evidence-schema-paths-v1.schema.json"
    registry_schema.write_text(
        json.dumps(
            json.loads(Path("release/schemas/evidence-schema-paths-v1.schema.json").read_text())
        ),
        encoding="utf-8",
    )
    return registry, registry_schema


@pytest.mark.parametrize("mutation", ("escape", "missing_role", "hash_drift"))
def test_schema_path_registry_rejects_escape_missing_role_and_hash_drift(
    schema_registry_files: tuple[Path, Path],
    tmp_path: Path,
    mutation: str,
) -> None:
    registry, registry_schema = schema_registry_files
    raw = json.loads(registry.read_text())
    if mutation == "escape":
        raw["schemas"][0]["path"] = "../escape.schema.json"
        (tmp_path.parent / "escape.schema.json").write_text("{}", encoding="utf-8")
    elif mutation == "missing_role":
        raw["schemas"].pop()
    elif mutation == "hash_drift":
        raw["schemas"][0]["sha256"] = "0" * 64
    else:
        raise AssertionError(mutation)
    changed = tmp_path / f"{mutation}.json"
    changed.write_bytes(canonical(raw))

    with pytest.raises(ValueError):
        load_evidence_schemas(tmp_path, changed, registry_schema)


def test_checked_in_schema_registry_is_complete_and_hash_bound_after_task8() -> None:
    registry_path = Path("release/evidence-schema-paths-v1.json")
    raw = json.loads(registry_path.read_text(encoding="utf-8"))
    rows = {item["role"]: item for item in raw["schemas"]}

    assert set(rows) == EVIDENCE_SCHEMA_ROLES
    for role, row in rows.items():
        path = Path(row["path"])
        assert path.is_file(), role
        assert row["status"] == "resolved"
        assert row["sha256"] == sha256(path.read_bytes()).hexdigest()

    schemas = load_evidence_schemas(
        Path("."),
        registry_path,
        Path("release/schemas/evidence-schema-paths-v1.schema.json"),
    )
    assert set(schemas) == EVIDENCE_SCHEMA_ROLES


def test_evidence_schema_registry_regeneration_is_deterministic_on_task10_base() -> None:
    generated = canonical(build_registry(Path(".")))

    assert Path("release/evidence-schema-paths-v1.json").read_bytes() in {
        generated,
        generated + b"\n",
    }


def test_evidence_schema_registry_regeneration_can_require_task8_completion(
    tmp_path: Path,
) -> None:
    with pytest.raises(SystemExit, match="pending evidence schemas"):
        generate_schema_registry(("--repo-root", str(tmp_path), "--require-complete"))

    for role, relative in SCHEMA_PATHS.items():
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"schema": role}), encoding="utf-8")

    output = tmp_path / "release/evidence-schema-paths-v1.json"
    output.parent.mkdir(parents=True, exist_ok=True)

    assert (
        generate_schema_registry(
            (
                "--repo-root",
                str(tmp_path),
                "--output",
                str(output),
                "--require-complete",
            )
        )
        == 0
    )
    generated = build_registry(tmp_path)

    assert output.read_bytes() == canonical(generated)
    assert {row["status"] for row in generated["schemas"]} == {"resolved"}


def _verified_assets() -> dict[str, dict[str, Any]]:
    return {
        key: {
            "name": f"{key}.bin" if key in REQUIRED_ROLES else key,
            "size": index + 1,
            "sha256": f"{index + 1:064x}",
        }
        for index, key in enumerate(
            ("release-candidate.json", "SHA256SUMS", *sorted(REQUIRED_ROLES))
        )
    }


def _candidate_artifact_path(role: str) -> str:
    if role == "reachy_package":
        return "artifacts/reachy/tuntun-edge-0.1.0-beta.1.tar.gz"
    if role == "reachy_package_sha256":
        return "artifacts/reachy/tuntun-edge-0.1.0-beta.1.tar.gz.sha256"
    if role == "reachy_package_manifest":
        return "artifacts/reachy/tuntun-edge-0.1.0-beta.1.tar.gz.manifest.json"
    return f"artifacts/{role}/{role}.json"


def _write_candidate_tree(root: Path) -> tuple[Path, dict[str, dict[str, int | str]]]:
    inventory: dict[str, dict[str, int | str]] = {}
    rows: list[dict[str, Any]] = []
    for role in sorted(REQUIRED_ROLES):
        relative = Path(_candidate_artifact_path(role))
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        if role == "reachy_package":
            payload = b"synthetic reachy archive\n"
        elif role == "reachy_package_sha256":
            payload = b""
        else:
            payload = canonical({"role": role, "version": VERSION, "commit": COMMIT})
        path.write_bytes(payload)
    archive = root / _candidate_artifact_path("reachy_package")
    archive_hash = sha256(archive.read_bytes()).hexdigest()
    (root / _candidate_artifact_path("reachy_package_sha256")).write_text(
        f"{archive_hash}  {archive.name}\n",
        encoding="utf-8",
    )
    for role in sorted(REQUIRED_ROLES):
        path = root / _candidate_artifact_path(role)
        row = {"sha256": sha256(path.read_bytes()).hexdigest(), "size": path.stat().st_size}
        inventory[role] = row
        rows.append({"role": role, "path": _candidate_artifact_path(role), **row})
    evidence_hashes = {
        "acceptance_report_sha256": inventory["acceptance_evidence"]["sha256"],
        "security_evidence_sha256": inventory["security_evidence"]["sha256"],
        "soak_evidence_sha256": inventory["soak_evidence"]["sha256"],
        "family_trial_sha256": inventory["family_trial_evidence"]["sha256"],
    }
    manifest = {
        "schema_version": "tuntun.release-candidate.v1",
        "version": VERSION,
        "commit": COMMIT,
        "evidence_hashes": evidence_hashes,
        "p1r0_approval_sha256": inventory["p1r0_approval"]["sha256"],
        "artifacts": sorted(rows, key=lambda item: item["path"]),
    }
    manifest_path = root / "release-candidate.json"
    manifest_path.write_bytes(canonical(manifest))
    (root / "SHA256SUMS").write_text(
        "".join(
            f"{item['sha256']}  {item['path']}\n"
            for item in sorted(rows, key=lambda item: item["path"])
        ),
        encoding="utf-8",
    )
    return manifest_path, inventory


def _rehash_manifest_and_sums(root: Path) -> None:
    manifest_path = root / "release-candidate.json"
    manifest = json.loads(manifest_path.read_text())
    for item in manifest["artifacts"]:
        path = root / item["path"]
        item["sha256"] = sha256(path.read_bytes()).hexdigest()
        item["size"] = path.stat().st_size
    manifest["evidence_hashes"] = {
        "acceptance_report_sha256": next(
            item["sha256"]
            for item in manifest["artifacts"]
            if item["role"] == "acceptance_evidence"
        ),
        "security_evidence_sha256": next(
            item["sha256"] for item in manifest["artifacts"] if item["role"] == "security_evidence"
        ),
        "soak_evidence_sha256": next(
            item["sha256"] for item in manifest["artifacts"] if item["role"] == "soak_evidence"
        ),
        "family_trial_sha256": next(
            item["sha256"]
            for item in manifest["artifacts"]
            if item["role"] == "family_trial_evidence"
        ),
    }
    manifest["p1r0_approval_sha256"] = next(
        item["sha256"] for item in manifest["artifacts"] if item["role"] == "p1r0_approval"
    )
    manifest_path.write_bytes(canonical(manifest))
    (root / "SHA256SUMS").write_text(
        "".join(
            f"{item['sha256']}  {item['path']}\n"
            for item in sorted(manifest["artifacts"], key=lambda row: row["path"])
        ),
        encoding="utf-8",
    )


@pytest.mark.asyncio
async def test_rehashed_artifact_still_must_match_signed_security_inventory(
    tmp_path: Path,
) -> None:
    manifest_path, original_inventory = _write_candidate_tree(tmp_path / "candidate")
    (tmp_path / "candidate" / _candidate_artifact_path("python_wheels")).write_bytes(
        b"substituted wheels"
    )
    _rehash_manifest_and_sums(tmp_path / "candidate")
    schema = json.loads(Path("release/schemas/release-candidate-v1.schema.json").read_text())
    manifest = json.loads(manifest_path.read_text())

    def evidence_verifier(*_args: Any, **_kwargs: Any) -> SimpleNamespace:
        return SimpleNamespace(
            evidence_hashes=manifest["evidence_hashes"],
            artifact_inventory={
                role: original_inventory[role] for role in sorted(SIGNED_BUILD_ROLES)
            },
        )

    def p1r0_verifier(**kwargs: Any) -> SimpleNamespace:
        return SimpleNamespace(
            allowed=True,
            failures=(),
            candidate_version=kwargs["version"],
            candidate_commit=kwargs["commit"],
            evidence_hashes=dict(kwargs["evidence_hashes"]),
        )

    with pytest.raises(ValueError, match="signed artifact mismatch: python_wheels"):
        await verify_candidate(
            manifest_path,
            schema,
            {"p1r0_approval": {"type": "object"}},
            object(),
            NOW,
            object(),
            object(),
            object(),
            evidence_verifier=evidence_verifier,
            p1r0_verifier=p1r0_verifier,
            reachy_verifier=lambda **_kwargs: None,
        )


def test_github_asset_inventory_must_exactly_match_frozen_download_inventory() -> None:
    verified = _verified_assets()
    api = [
        {
            "id": index + 100,
            "name": item["name"],
            "size": item["size"],
            "digest": "sha256:" + item["sha256"],
        }
        for index, item in enumerate(verified.values())
    ]

    merged = merge_verified_draft_assets(api, verified)

    assert set(merged) == set(verified)
    assert all(set(item) == {"id", "name", "size", "sha256"} for item in merged.values())

    for mutation in (
        "missing",
        "extra",
        "duplicate_name",
        "duplicate_id",
        "null_digest",
        "wrong_size",
        "wrong_digest",
    ):
        changed = [dict(item) for item in api]
        if mutation == "missing":
            changed.pop()
        elif mutation == "extra":
            changed.append({"id": 9999, "name": "extra", "size": 0, "digest": "sha256:" + "0" * 64})
        elif mutation == "duplicate_name":
            changed[-1]["name"] = changed[0]["name"]
        elif mutation == "duplicate_id":
            changed[-1]["id"] = changed[0]["id"]
        elif mutation == "null_digest":
            changed[0]["digest"] = None
        elif mutation == "wrong_size":
            changed[0]["size"] += 1
        elif mutation == "wrong_digest":
            changed[0]["digest"] = "sha256:" + "f" * 64
        else:
            raise AssertionError(mutation)
        with pytest.raises(ValueError, match="draft asset"):
            merge_verified_draft_assets(changed, verified)


def _publication_authorization_payload(**updates: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "schema_version": "tuntun.publication-authorization.v1",
        "decision": "authorized_for_manual_publication",
        "version": VERSION,
        "commit": COMMIT,
        "tag": "v0.1.0-beta.1",
        "tag_signer_fingerprint": "B" * 40,
        "candidate_manifest_sha256": "1" * 64,
        "p1r0_approval_sha256": "2" * 64,
        "evidence_hashes": {
            "acceptance_report_sha256": "a" * 64,
            "security_evidence_sha256": "b" * 64,
            "soak_evidence_sha256": "c" * 64,
            "family_trial_sha256": "d" * 64,
        },
        "installed_commit": COMMIT,
        "authorized_at": NOW.isoformat().replace("+00:00", "Z"),
    }
    payload.update(updates)
    return payload


def _publication_registry(
    private_key: Ed25519PrivateKey,
    *,
    purpose: str = "publication",
    revoked_at: datetime | None = None,
    not_before: datetime | None = None,
    not_after: datetime | None = None,
    key_id: str = "publication-owner-v1",
) -> SignerRegistry:
    public_key = private_key.public_key()
    public_bytes = public_key.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return SignerRegistry(
        {
            key_id: SignerRecord(
                key_id=key_id,
                algorithm="Ed25519",
                public_key=public_key,
                public_key_bytes=public_bytes,
                key_role="owner",
                purposes=frozenset({purpose}),
                not_before=not_before or NOW - timedelta(days=1),
                not_after=not_after or NOW + timedelta(days=1),
                revoked_at=revoked_at,
            )
        }
    )


def _authorization_schema() -> dict[str, Any]:
    return json.loads(Path("release/schemas/publication-authorization-v1.schema.json").read_text())


def _record_schema() -> dict[str, Any]:
    return json.loads(Path("release/schemas/publication-record-v1.schema.json").read_text())


def _write_signed_evidence(path: Path, envelope: Any) -> None:
    path.write_bytes(canonical(envelope.model_dump(mode="json")))


def _write_publication_registry(
    tmp_path: Path,
    private_key: Ed25519PrivateKey,
    now: datetime,
) -> Path:
    public_bytes = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    path = tmp_path / "evidence-signers-v1.json"
    path.write_bytes(
        canonical(
            {
                "schema_version": "tuntun.evidence-signers.v1",
                "signers": [
                    {
                        "key_id": "publication-owner-v1",
                        "algorithm": "Ed25519",
                        "public_key_b64": base64.b64encode(public_bytes).decode("ascii"),
                        "key_role": "owner",
                        "purposes": ["publication"],
                        "not_before": (now - timedelta(days=1)).isoformat(),
                        "not_after": (now + timedelta(days=1)).isoformat(),
                        "revoked_at": None,
                    }
                ],
            }
        )
    )
    return path


def _asset_inventory_and_hashes() -> tuple[dict[str, str], dict[str, dict[str, Any]]]:
    hashes = {role: f"{index + 10:064x}" for index, role in enumerate(sorted(REQUIRED_ROLES))}
    asset_inventory = {
        **{
            "release-candidate.json": {
                "id": 1,
                "name": "release-candidate.json",
                "size": 1,
                "sha256": "1" * 64,
            },
            "SHA256SUMS": {"id": 2, "name": "SHA256SUMS", "size": 1, "sha256": "3" * 64},
        },
        **{
            role: {
                "id": index + 3,
                "name": f"{role}.bin",
                "size": index + 1,
                "sha256": hashes[role],
            }
            for index, role in enumerate(sorted(REQUIRED_ROLES))
        },
    }
    return hashes, asset_inventory


def test_publication_authorization_must_be_verified_before_use() -> None:
    private_key = Ed25519PrivateKey.generate()
    signer = EvidenceSigner("publication-owner-v1", "publication", private_key, Clock())
    authorization = signer.sign(_publication_authorization_payload())
    registry = _publication_registry(private_key)

    verified = verify_publication_authorization(
        authorization,
        _authorization_schema(),
        registry,
        NOW,
    )

    assert verified.payload["decision"] == "authorized_for_manual_publication"
    assert verified.envelope == authorization

    tampered = authorization.model_copy(
        update={
            "payload": {
                **authorization.payload,
                "candidate_manifest_sha256": "f" * 64,
            }
        }
    )
    with pytest.raises(ValueError, match="signature|authorization"):
        verify_publication_authorization(tampered, _authorization_schema(), registry, NOW)

    wrong_purpose = EvidenceSigner(
        "publication-owner-v1",
        "p1r0_approval",
        private_key,
        Clock(),
    ).sign(_publication_authorization_payload())
    with pytest.raises(ValueError, match="purpose|authorization"):
        verify_publication_authorization(wrong_purpose, _authorization_schema(), registry, NOW)

    with pytest.raises(ValueError, match="revoked|authorization"):
        verify_publication_authorization(
            authorization,
            _authorization_schema(),
            _publication_registry(private_key, revoked_at=NOW - timedelta(minutes=1)),
            NOW,
        )

    with pytest.raises(ValueError, match="lifecycle|authorization"):
        verify_publication_authorization(
            authorization,
            _authorization_schema(),
            _publication_registry(private_key, not_after=NOW - timedelta(seconds=1)),
            NOW,
        )


def test_verified_draft_receipt_binds_authorization_release_assets_and_every_role() -> None:
    private_key = Ed25519PrivateKey.generate()
    signer = EvidenceSigner(
        "publication-owner-v1",
        "publication",
        private_key,
        Clock(),
    )
    authorization = signer.sign(_publication_authorization_payload())
    verified_authorization = verify_publication_authorization(
        authorization,
        _authorization_schema(),
        _publication_registry(private_key),
        NOW,
    )
    hashes, asset_inventory = _asset_inventory_and_hashes()

    receipt = record_verified_draft(
        verified_authorization,
        123,
        "v0.1.0-beta.1",
        hashes,
        asset_inventory,
        signer,
        NOW,
    )

    assert receipt.payload["decision"] == "draft_assets_verified"
    assert receipt.payload["artifact_hashes"] == hashes
    assert receipt.payload["draft_release_id"] == 123
    assert set(receipt.payload["assets"]) == {
        "release-candidate.json",
        "SHA256SUMS",
        *REQUIRED_ROLES,
    }

    with pytest.raises(TypeError, match="verified publication authorization"):
        record_verified_draft(
            authorization,  # type: ignore[arg-type]
            123,
            "v0.1.0-beta.1",
            hashes,
            asset_inventory,
            signer,
            NOW,
        )


def test_publication_record_verification_rejects_bad_envelopes() -> None:
    private_key = Ed25519PrivateKey.generate()
    signer = EvidenceSigner("publication-owner-v1", "publication", private_key, Clock())
    registry = _publication_registry(private_key)
    authorization = verify_publication_authorization(
        signer.sign(_publication_authorization_payload()),
        _authorization_schema(),
        registry,
        NOW,
    )
    hashes, asset_inventory = _asset_inventory_and_hashes()
    record = record_verified_draft(
        authorization,
        123,
        "v0.1.0-beta.1",
        hashes,
        asset_inventory,
        signer,
        NOW,
    )

    payload = verify_publication_record(authorization, record, _record_schema(), registry, NOW)

    assert payload["decision"] == "draft_assets_verified"

    tampered = record.model_copy(
        update={"payload": {**record.payload, "candidate_manifest_sha256": "f" * 64}}
    )
    with pytest.raises(ValueError, match="signature|record"):
        verify_publication_record(authorization, tampered, _record_schema(), registry, NOW)

    wrong_purpose = EvidenceSigner(
        "publication-owner-v1",
        "p1r0_approval",
        private_key,
        Clock(),
    ).sign(record.payload)
    with pytest.raises(ValueError, match="purpose|record"):
        verify_publication_record(authorization, wrong_purpose, _record_schema(), registry, NOW)

    with pytest.raises(ValueError, match="revoked|record"):
        verify_publication_record(
            authorization,
            record,
            _record_schema(),
            _publication_registry(private_key, revoked_at=NOW - timedelta(minutes=1)),
            NOW,
        )

    with pytest.raises(ValueError, match="lifecycle|record"):
        verify_publication_record(
            authorization,
            record,
            _record_schema(),
            _publication_registry(private_key, not_after=NOW - timedelta(seconds=1)),
            NOW,
        )


def test_publication_record_cli_subcommands_verify_signed_envelopes(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    now = datetime.now(UTC).replace(microsecond=0)
    private_key = Ed25519PrivateKey.generate()
    signer = EvidenceSigner(
        "publication-owner-v1",
        "publication",
        private_key,
        RuntimeClock(now),
    )
    registry_path = _write_publication_registry(tmp_path, private_key, now)
    authorization = signer.sign(
        _publication_authorization_payload(authorized_at=now.isoformat().replace("+00:00", "Z"))
    )
    authorization_path = tmp_path / "publication-authorization.json"
    _write_signed_evidence(authorization_path, authorization)
    registry_schema_path = Path("security/schemas/evidence-signers-v1.schema.json")
    authorization_schema_path = Path("release/schemas/publication-authorization-v1.schema.json")

    assert (
        release_gate_main(
            (
                "publication-field",
                "--authorization",
                str(authorization_path),
                "--field",
                "candidate_manifest_sha256",
                "--authorization-schema",
                str(authorization_schema_path),
                "--signer-registry",
                str(registry_path),
                "--signer-registry-schema",
                str(registry_schema_path),
            )
        )
        == 0
    )
    assert capsys.readouterr().out.strip() == "1" * 64

    wrong_registry_dir = tmp_path / "wrong-registry"
    wrong_registry_dir.mkdir()
    wrong_registry_path = _write_publication_registry(
        wrong_registry_dir,
        Ed25519PrivateKey.generate(),
        now,
    )
    with pytest.raises(ValueError, match="authorization"):
        release_gate_main(
            (
                "publication-field",
                "--authorization",
                str(authorization_path),
                "--field",
                "candidate_manifest_sha256",
                "--authorization-schema",
                str(authorization_schema_path),
                "--signer-registry",
                str(wrong_registry_path),
                "--signer-registry-schema",
                str(registry_schema_path),
            )
        )

    verified = verify_publication_authorization(
        authorization,
        _authorization_schema(),
        _publication_registry(
            private_key,
            not_before=now - timedelta(days=1),
            not_after=now + timedelta(days=1),
        ),
        now,
    )
    hashes, asset_inventory = _asset_inventory_and_hashes()
    record = record_verified_draft(
        verified,
        123,
        "v0.1.0-beta.1",
        hashes,
        asset_inventory,
        signer,
        now,
    )
    record_path = tmp_path / "publication-record.json"
    _write_signed_evidence(record_path, record)

    assert (
        release_gate_main(
            (
                "verify-publication-record",
                "--authorization",
                str(authorization_path),
                "--authorization-schema",
                str(authorization_schema_path),
                "--signer-registry",
                str(registry_path),
                "--signer-registry-schema",
                str(registry_schema_path),
                "--record",
                str(record_path),
                "--schema",
                "release/schemas/publication-record-v1.schema.json",
            )
        )
        == 0
    )
    assert capsys.readouterr().out.strip() == "publication-record: PASS"


def test_release_decision_requires_signed_tag_and_installed_commit() -> None:
    hashes = {
        "acceptance_report_sha256": "a" * 64,
        "security_evidence_sha256": "b" * 64,
        "soak_evidence_sha256": "c" * 64,
        "family_trial_sha256": "d" * 64,
    }
    candidate = VerifiedCandidate(VERSION, COMMIT, "9" * 64, hashes, "8" * 64)
    p1r0 = SimpleNamespace(
        allowed=True,
        candidate_version=VERSION,
        candidate_commit=COMMIT,
        evidence_hashes=hashes,
    )

    result = decide(
        candidate,
        p1r0,
        SimpleNamespace(valid=False, commit=COMMIT),
        "e" * 40,
    )

    assert result.allowed is False
    assert result.failures == ("signed_tag", "accepted_install_commit")
