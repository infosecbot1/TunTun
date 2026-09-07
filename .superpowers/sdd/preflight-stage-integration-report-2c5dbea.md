# Production preflight integration-stage report

Stage branch: `integration/phase1-preflight-stage-c2c6614`

Stage commit: `2c5dbea572f3624b246b827b0eaac5b5fd3c620f`

Parents: current Phase 1 integration `a9c1c9808ff2182152487d87077f4c9fb41be9d7` and repaired preflight candidate `c2c66147d8cde4aacc64c547bdabc6f6b4a703be`.

Status: integration prepared and locally verified; **not approved and not authoritative** until a fresh independent review accepts both the repaired candidate and this combined stage.

## Conflict resolution

The merge exposed five additive conflicts. Resolution retained both sides:

- kept mandatory `0010_production_webauthn.py` wheel packaging and added all three native preflight package artifacts;
- kept the controlled-search fixture group and added the release-preflight fixture group;
- emitted both `release_preflight.json` and `search.json` in deterministic registry order;
- retained all 12 search models and added all 13 release-preflight models;
- updated independent exact oracles to 131 registered models, 82 semantic models, 49 schema-only models, and 183 unique root exports.

No conflict was resolved by choosing one parent wholesale. The user-owned root `README.md` was not modified.

## Verification on the combined tree

- Contract/registry/fixture suite: `158 passed, 1 warning`.
- Native/bootstrap regression pair: `98 passed, 1 warning`.
- Built-package and CLI smoke suite: `10 passed, 1 warning`; this exercises the combined packaged migration/native-asset inventory.
- Ruff affected-tree check: passed.
- Ruff affected-tree format check: 21 files formatted.
- Strict mypy for the three production bootstrap modules: passed.
- Contract fixture, JSON Schema, and OpenAPI generator checks: passed with no drift.
- Native bootstrap and spawn C syntax checks with `-Wall -Wextra -Werror`: passed.
- Darwin arm64 and x86_64 native-bootstrap syntax checks: passed.
- Native bootstrap Darwin link against CoreFoundation, IOKit, and static libcrypto: passed.
- Native bootstrap, native spawn, and source-policy source/package byte parity: passed.
- `git diff --cached --check` before the merge commit: passed.

The only runtime warning was the existing LangGraph pending-deprecation warning.

## Residual gates

- A fresh independent review must inspect the complete candidate and the combined stage before integration.
- A physical FIDO authenticator run on final packaged bytes remains required.
- Intel macOS compile/link/runtime/HID evidence remains required on the user's target MacBook; the local x86_64 syntax check is not a substitute.
- Final release-manifest signer provisioning and the exact owner-enrolled credential ceremony remain external release gates.
