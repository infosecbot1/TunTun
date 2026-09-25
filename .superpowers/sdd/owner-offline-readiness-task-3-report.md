# Owner offline readiness Task 3 report

2026-09-21. Implemented by root; frozen for independent spec/quality review.
No commits. This is the GET contract/client component, not runtime acceptance.

## Scope

Thirteen paths: operational_read_dtos.py, route_contract.py, owner_reads.py,
routes/owner_reads.py, new api/owner_offline_read.py; three mapped contract tests;
test_owner_app_composition.py; owner-console-client.ts and its test; generated
admin-v1.yaml and admin-v1.ts. Task 5 UI and Task 4 runtime are separate owners.

Added the strict OwnerOfflineStatusView with the seven initialization states,
required nullable privacy fact, exact ordered nine-prompt registry and ordered
aware-UTC source/response times. Legacy OfflineCapabilityView and prompt mutation
schema hashes remain asserted unchanged. Only GET routing changes.

The frozen, redacted OwnerOfflineReadResult carries a synchronous finalizer.
The helper requires the exact envelope, awaits terminal owner revalidation,
then finalizes and strictly reconstructs the exact DTO and each exact nested
prompt from raw fields. Unexpected coroutine results are closed and rejected,
not awaited. Cancellation is preserved, and revoked owner authority never
finalizes. Production callback single-use belongs to Task 4. The TypeScript
client validates the complete new contract including microsecond timestamp order.

## RED evidence

- Root handle 11265: 22 expected failures because OwnerOfflineStatusView was
  missing; one legacy hash test passed, 34 deselected, exit 1.
- Root handle 56692: nine new app tests failed for missing DTO, exit 1.
- Root handle 98442: two client failures showed the new shape rejected and
  obsolete GET shape accepted, exit 1.
- Root self-review handle 26667: one failure/one pass, 141 deselected, exit 1.
  A model_construct nested prompt value with permissive equality passed the
  registry comparison, then failed serialization. Strict reconstruction of
  nested raw fields closes this gap; the regression is retained.

## Final verification on frozen candidate

All handles below are terminal; do not restart or poll them.

Root 40626, exit 0, 261 passed / one inherited LangGraph warning in 26.40s:

```text
.venv/bin/pytest tests/contract/test_owner_operational_read_dtos.py tests/contract/test_owner_operational_dtos.py tests/contract/test_owner_api_contract.py tests/contract/test_owner_api_dto_registry.py tests/contract/test_owner_api_openapi.py tests/integration/api/test_owner_app_composition.py -q --tb=short
```

Root 77295, exit 0, 64 passed (cwd apps/admin):

```text
node ../../node_modules/vitest/vitest.mjs run src/api/owner-console-client.test.ts --reporter=dot
```

Root 95827: strict mypy on five changed production modules passed (existing
unused LocalAuthentication/Quartz/Security configuration note); focused client
ESLint passed. Root 71168: git diff --check, Ruff check/format on nine Python
paths, and explicit Python generator --check passed. Root 62433: whole admin
TypeScript passed after Task 5 fixtures were updated. Root 13838: explicit
Python generator --check and TypeScript regeneration to private temporary file
plus byte comparison passed. Generated source was written by existing generators
(79991, exit 0). No suppressed type errors or schema widening.

Legacy schema SHA-256 oracles:

```text
OfflineCapabilityView e0542d1d942658e7303e994ceec4753ba293a50bc74250f4ee3a0dab4e9450d7
OfflinePromptTestRequest dcf018559ad5179cb5159da509d002a20c768cee5da3d6ff38e0ef56e0dd3950
OfflinePromptOptionView 1e0d1edc505009a8785eb2d799b1c922168de136d91d0c0661a495e3764795ee
```

## Limits

Only existing offline tools and synthetic fixtures ran. No Git writes, installs,
network/listener/browser, real provider/Reachy/VPN, audio, installed database,
Keychain, credentials or commissioning. No runtime binding or home-readiness
claim. Current immutable source hashes are in the task-3-v1 review packet.
