# mypy: disable-error-code="no-untyped-def"
from __future__ import annotations

from pathlib import Path

import yaml


def test_face_bundle_is_manifested_but_blocked_until_owner_acceptance() -> None:
    production_manifest = yaml.safe_load(Path("models/manifest.yaml").read_text(encoding="utf-8"))
    production_ids = {item["id"] for item in production_manifest["models"]}
    face = yaml.safe_load(Path("models/blocked/face-yunet-sface.yaml").read_text(encoding="utf-8"))

    assert "face-yunet-sface" not in production_ids
    assert face["status"] == "blocked_owner_acceptance"
    assert face["approved_purpose"] == "face_personalization"
    assert face["runtime"] == "onnxruntime_not_installed"
    assert face["production_ready"] is False
    assert all(item["hash_status"] == "missing_owner_review" for item in face["artifacts"])
    assert "no action authorization" in face["output_contract"]
