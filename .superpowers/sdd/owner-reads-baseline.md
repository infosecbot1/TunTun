# Owner reads baseline

2026-09-20. Existing authoritative linked worktree, not submodule. HEAD f779ee813929fdcf142d4adc681d2704c83f3a09. No AGENTS.md/CLAUDE.md found in scoped workspace. Prior goal turn made progress: persona-version prerequisite accepted; do not repeat it or async repair.

127 pre-existing dirty/untracked paths hashed in owner-reads-before-hashes.txt before implementation. Exact copies of bootstrap/owner_mutations.py and services/auth/owner_passkeys.py in /private/tmp/tuntun-owner-reads-before.YOpkUU. The two new owner-read design/plan documents are excluded from that127 baseline.

Fresh root baseline:

```text
.venv/bin/python -m pytest -q tests/integration/api/test_owner_app_composition.py tests/integration/storage/test_production_owner_passkeys.py tests/integration/storage/test_owner_profile_mutations.py tests/unit/api/test_owner_profile_composition.py
176 passed,1 inherited LangGraph warning in76.89s; process exit0.

MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/testing/src:packages/privacy_atomic/src .venv/bin/python -m mypy --strict --follow-imports=silent apps/core/src/tuntun_core/bootstrap/owner_mutations.py apps/core/src/tuntun_core/services/auth/owner_passkeys.py
Success: no issues found in2 source files; exit0. Existing unused LocalAuthentication section note.
```

Task3 was explicitly held from modifying both existing sources until both baselines finished. Task1 and Task2 own only new files. Root confirmed no other ordinary OwnerProfileMutationRuntime construction call sites beyond its builder. Existing metadata route wrappers still sanitize exceptions and revalidate authority after awaiting the reader; public interfaces remain unchanged.

Plan clarification before implementation: every16-byte UUID payload is structurally valid. Cursor tests reject malformed payload lengths and preserve arbitrary UUID bytes; no new nil/version restriction is authorized or needed. Brief/plan updated consistently.

Task4 exact-Unicode correction was added after root reproduced NFC label conversion. Before any Task4 edit, api/profile_consent_dtos.py was copied into the same exact-backup directory; both hashes were65cc35c49ad65dc747ba24d573d9fc0e5bcd7513fdd59c971b4ba8c66310e014. This is the third authorized baseline overlap. Root terminal reproduction exited0 and printed same_label False for input Cafe\\u0301 and NFC output Café; task contract regressions capture meaningful RED. No DTO field/schema change is authorized.

No installs, new venv, network, real data/secrets/Keychain/providers/hardware/listener, staging, commits, merge, push or activation.
