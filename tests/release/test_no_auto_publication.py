from __future__ import annotations

from pathlib import Path


def test_release_workflow_cannot_publish_or_tag() -> None:
    text = Path(".github/workflows/release.yml").read_text(encoding="utf-8").lower()

    assert "contents: read" in text
    for forbidden in (
        "contents: write",
        "gh release create",
        "gh release edit",
        "gh release upload",
        "git tag",
        "npm publish",
        "pages: write",
    ):
        assert forbidden not in text


def test_manual_runbook_keeps_draft_private_until_redownload_receipt_and_recheck() -> None:
    text = Path("docs/operations/publish-release.md").read_text(encoding="utf-8")

    create = text.index("gh release create")
    download = text.index("gh release download", create)
    verify = text.index("scripts/verify_published_download.py", download)
    assets_output = text.index("--assets-output", verify)
    merge = text.index("merge-draft-assets", assets_output)
    receipt = text.index("record-verified-draft", merge)
    verify_receipt = text.index("verify-publication-record", receipt)
    private_data = text.index("scripts/verify_private_data.py", verify_receipt)
    inventory_after = text.index("assets-after.json", private_data)
    compare = text.index("cmp ", inventory_after)
    publish = text.index("gh release edit", compare)

    assert "--draft" in text[create:download]
    assert "--draft=false" in text[publish:]
    assert "draft remains private" in text.lower()
    assert create < download < verify < assets_output < merge < receipt
    assert receipt < verify_receipt < private_data < inventory_after < compare < publish
