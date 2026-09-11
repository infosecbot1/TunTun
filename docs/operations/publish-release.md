# Publish the Phase 1 preview release

This runbook is a manual owner checkpoint. GitHub Actions builds and attests only; no workflow has permission to create, edit, or publish a release. The release stays a private draft until the exact downloaded bytes, GitHub asset inventory, and signed publication receipt have all been verified.

Run this only after Ceremony E has produced `dist/release-candidate`, `var/release/publication-authorization.json`, and a verified signed tag for the same frozen commit.
The checked-in `release/authorized-signers-v1.json` is a revoked placeholder example and must fail production loading. Before this runbook can succeed, the owner-provisioning ceremony must replace it with the exact current tag signer fingerprint and validity window.

```bash
set -euo pipefail

tag=v0.1.0-beta.1
candidate=dist/release-candidate
authorization=var/release/publication-authorization.json

test -z "$(git status --porcelain)"
test "$(git rev-parse HEAD)" = "$(git rev-list -n 1 "$tag")"
test ! -e var/release/publication-receipt.json

mapfile -d '' assets < <(python3 - "$candidate" <<'PY'
import pathlib
import sys
from scripts.control_files import parse_control_json

root = pathlib.Path(sys.argv[1])
manifest = parse_control_json(
    root / "release-candidate.json",
    max_bytes=1_048_576,
    require_canonical=True,
)
paths = [
    root / "release-candidate.json",
    root / "SHA256SUMS",
    *(root / item["path"] for item in manifest["artifacts"]),
]
for path in paths:
    sys.stdout.buffer.write(str(path).encode() + b"\0")
PY
)

gh release create "$tag" --draft --verify-tag \
  --title "Tuntun v0.1.0-beta.1 — Phase 1 preview" \
  --notes "Phase 1 preview only; Phase 2–6 support and program C0/C1 gates are not included." \
  "${assets[@]}"

draft_id=$(gh api "repos/{owner}/{repo}/releases/tags/$tag" --jq 'select(.draft == true) | .id')
test -n "$draft_id"

fresh=$(mktemp -d)
published=0
cleanup() {
  status=$?
  trap - EXIT
  rm -rf -- "$fresh"
  if [ "$status" -ne 0 ] && [ "$published" -eq 0 ]; then
    echo "Verification failed; draft remains private for diagnosis." >&2
  fi
  exit "$status"
}
trap cleanup EXIT HUP INT TERM

gh api "repos/{owner}/{repo}/releases/$draft_id/assets" --paginate \
  --jq 'sort_by(.id)|map({id,name,size,digest})' > "$fresh/assets-before.json"

gh release download "$tag" --dir "$fresh/download"

uv run python scripts/verify_published_download.py \
  --root "$fresh/download" \
  --candidate-schema release/schemas/release-candidate-v1.schema.json \
  --expected-candidate-manifest-sha256 "$(uv run python scripts/release_gate.py publication-field --authorization "$authorization" --field candidate_manifest_sha256 --authorization-schema release/schemas/publication-authorization-v1.schema.json --signer-registry security/evidence-signers-v1.json --signer-registry-schema security/schemas/evidence-signers-v1.schema.json)" \
  --hashes-output "$fresh/verified-hashes.json" \
  --assets-output "$fresh/verified-assets.json"

uv run python scripts/release_gate.py merge-draft-assets \
  --api-inventory "$fresh/assets-before.json" \
  --verified-assets "$fresh/verified-assets.json" \
  --output "$fresh/merged-assets.json"

uv run python scripts/release_gate.py record-verified-draft \
  --authorization "$authorization" \
  --authorization-schema release/schemas/publication-authorization-v1.schema.json \
  --signer-registry security/evidence-signers-v1.json \
  --signer-registry-schema security/schemas/evidence-signers-v1.schema.json \
  --draft-release-id "$draft_id" \
  --draft-tag "$tag" \
  --asset-inventory "$fresh/merged-assets.json" \
  --verified-hashes "$fresh/verified-hashes.json" \
  --publication-signer-service tuntun.release.publication \
  --output var/release/publication-receipt.json

uv run python scripts/release_gate.py verify-publication-record \
  --authorization "$authorization" \
  --authorization-schema release/schemas/publication-authorization-v1.schema.json \
  --signer-registry security/evidence-signers-v1.json \
  --signer-registry-schema security/schemas/evidence-signers-v1.schema.json \
  --record var/release/publication-receipt.json \
  --schema release/schemas/publication-record-v1.schema.json

uv run python scripts/verify_private_data.py "$fresh/download" var/release/publication-receipt.json

gh api "repos/{owner}/{repo}/releases/$draft_id/assets" --paginate \
  --jq 'sort_by(.id)|map({id,name,size,digest})' > "$fresh/assets-after.json"
cmp "$fresh/assets-before.json" "$fresh/assets-after.json"

test "$(gh api "repos/{owner}/{repo}/releases/$draft_id" --jq '.draft')" = true
gh release edit "$tag" --draft=false
published=1
trap - EXIT HUP INT TERM
rm -rf -- "$fresh"
```

If any command fails before the final `gh release edit "$tag" --draft=false`, the draft remains private. Diagnose against the unchanged private draft or explicitly delete it with `gh release delete "$tag" --yes` and restart from draft creation.
