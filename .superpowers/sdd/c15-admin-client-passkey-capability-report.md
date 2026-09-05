# C15 Admin Client Passkey Capability Fix Report

Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/c15-admin-client`
Branch: `feat/c15-admin-client`

## Fix

- Added a generated-client body-field rule for `PasskeyRegistrationOptionsRequest.capability`.
- Allowed only the generated `OwnerCredentialCapability` enum values:
  `owner_admin`, `adult_self_consent`, `profile_persona`.
- Preserved generic JSON-object validation for DTO fields that actually require objects.

## RED

Command:

```bash
pnpm --filter @tuntun/admin test -- tests/unit/admin/client.test.ts -t "passkey registration capabilities"
```

Expected failures before production fix:

- Valid `capability` enum strings were rejected as `request body field is invalid: capability`.
- A plain-object malformed capability reached signing/transport and failed as an ambiguous transport outcome.

## GREEN / Verification

- `pnpm --filter @tuntun/admin test -- tests/unit/admin/client.test.ts -t "passkey registration capabilities"` — 55 passed.
- `pnpm --filter @tuntun/admin test -- tests/unit/admin/client.test.ts` — 55 passed.
- `pnpm --filter @tuntun/admin typecheck` — pass.
- `pnpm --filter @tuntun/admin lint` — pass.
- `pnpm --filter @tuntun/admin build` — pass.
- `.venv/bin/python scripts/generate_openapi.py --check` — pass.
- `./scripts/generate_openapi_client.sh` — pass; generated OpenAPI client had no diff.
- `.venv/bin/pytest tests/integration/api/test_owner_filtered_read_query_parser.py -q -rs` — skipped here because this candidate ancestry marks the authoritative parser regression as integration-head-only.

## Review Fix Addendum: One-Time Download Media

Root cause:

- `TuntunClient.download()` sent `Accept: application/octet-stream` and required
  `application/octet-stream`, while integration head accepts generated one-time
  downloads as either `application/json` or `application/octet-stream`.
- The local OpenAPI generator also emitted only the octet-stream variant for the
  attachment-stream sentinel.

RED:

- `pnpm --filter @tuntun/admin test -- tests/unit/admin/client.test.ts -t "one-time download"` — expected failures on octet-only Accept and JSON media rejection.
- `.venv/bin/pytest tests/contract/test_owner_api_openapi.py::test_owner_openapi_models_request_body_query_path_and_response_kinds -q` — expected failure because generated download content omitted `application/json`.

GREEN / Verification:

- Focused one-time download client test — 56 passed.
- Full admin client test — 56 passed.
- Admin typecheck, lint, build — pass.
- OpenAPI contract file — 8 passed, 1 pre-existing LangGraph deprecation warning.
- `.venv/bin/python scripts/generate_openapi.py --check` and `pnpm --filter @tuntun/admin generate:openapi` — pass.
