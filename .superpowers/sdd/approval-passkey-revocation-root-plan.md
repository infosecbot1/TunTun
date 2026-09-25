# Passkey subject-revocation custody implementation plan

> **For agentic workers:** Use superpowers:subagent-driven-development; ROOT alone edits source and executes validation.

**Goal:** Migrate the single subject-revocation passkey test to existing observed async ownership without changing its behavioral contract.
**Architecture:** Existing empty issued-install lockout_case supplies the sole factory and bound authority. Real accounting/identity/action services are composed before originals; canonical worker owns setup and all transactions. Fixture owns finalization.
**Tech Stack:** Python, pytest, real SQLCipher, existing owner custody.

## Global constraints

- Only tests/integration/storage/test_production_owner_passkeys.py changes; existing helper defaults and all other definitions stay exact.
- Every original SQL statement/value/order, real handler call, failed deletion, rollback/full snapshot restoration and ten final assertions remain.
- No production/shared lifecycle/authority changes, second factory, registration reopening, manual teardown or installed/network/provider/robot action.
- ROOT source/Python/static/native only; native alone under existing 180s supervisor, 512MiB floor, disabled bytecode/cache, unique scratch.
- No Git writes or dependency installs. User authorizes small internal changes.
- Exact code is the complete proposal in .superpowers/sdd/approval-passkey-revocation-exact-proposal.md (7d5d30d9...), plus independently reviewed precondition additions if required.

## Task 1 — preserve oracles and repair ownership

- [x] Read original target/helpers, fixture canonical route, accepted helper counterparts and complete exact proposal.
- [x] Freeze baseline at /private/tmp/tuntun-passkey-revocation.sBLi8h/before.py; original hash 0a6d6f3372dea539c67ca03a3fd283da043c621be6357de152f4edec7db388c3.
- [x] Write /private/tmp/tuntun-passkey-revocation.sBLi8h/verify.py before source edits. RED b20989 exit1: target still uses unowned migrated_database fixture. Source/AST-only; intentionally do not launch unsafe legacy native setup.
- [x] Independent review and resolve concrete findings against source.
- [x] Apply exact additive imports/plugin, optional-custody seed helper, detached snapshot helper, whole canonical test. Preserve local plugin import to avoid circular initialization.
- [x] Run PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B /private/tmp/tuntun-passkey-revocation.sBLi8h/verify.py; expect PASS exact SQL/original assertions/raises/unchanged definitions and owned shape.
- [x] Run .venv/bin/ruff check --no-cache target and .venv/bin/ruff format --check --no-cache target; formatter-only changes allowed with AST recheck.
- [x] Run target singleton plus three existing composition controls via boundedBase/pytest -q --tb=short -p no:cacheprovider and unique /private/tmp/tuntun-passkey-revocation.sBLi8h/native4.
- [x] Source diff/applied review in parallel with frozen-source native execution. Acceptance requires terminal exit0 plus review; no source edits or Python/static concurrency while native lives.
- [x] Save results/hash manifest, update delivery/recovery checkpoints. Other passkey tests, views/HTTP, full Phase1 and actual home play remain incomplete.

## Parallel first-play controls

Nine source-audited nonnative connection/cancellation/composer controls ran separately: session16550, terminal6fec7a exit0, 9 passed/1 dependency warning in0.70s. These do not validate installed SQL, hardware or cloud readiness. Current home rehearsal is stale and held for a custody/layout design.

Closure: native4 terminal5d03d6 exit0, 4passed/1dependencywarning3.58s. Applied/source+saved-evidence reviewc3c25c6d accepted and ROOT-read501f87. Source394cd970 only delta among101paths;100 unchanged. Final staticd1f252 passes; original unused factory import removed after F401 and verified no dependent reexport use. Whole passkey module not run or claimed. No production/shared lifecycle change.
