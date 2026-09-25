# Current recovery qualification reader implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. ROOT alone applies Python and executes runtime; parallel agents supply Markdown proposals and independent reviews.

**Goal:** Implement the authenticated current-scope recovery lookup required by both eventual family writer fences, without misrepresenting it as onboarding authority.
**Architecture:** A bounded SQL discovery reads actual current owner/recovery epoch and independently selects the current committed run and qualification. Existing HMAC/history/audit readers authenticate exact complete records in the caller original; final current-state rereads reject changes. No writes, own transaction, scope fabrication or historical-session liveness requirement.
**Tech Stack:** Existing Python/Pydantic/SQLCipher/pytest/venv; no dependencies.

## Global Constraints

Existing linked feat/live-cloud-production-composition worktree; dirty changes preserved.
ROOT-only Python/import/runtime; max2 groups,180-second process-group bound,512MiB disk floor.
Tests/type checks use distinct scratch under /private/tmp/tuntun-family.AzDOhY; bytecode and pytest cache disabled.
No Git writes, install/network/installed DB/credentials/nativeauth/listeners/VPN/robot or manual cleanup.
This prerequisite does not satisfy full family eligibility. Both custody-aware writer call sites remain required. Genuine original setup/attended provenance is required for onboarding; the trusted already-owned non-onboarding installed_intact branch permits null original setup and need not wait for that separate producer.

## Task 1: Same-original current qualification reader

**Files:**
- Modify apps/core/src/tuntun_core/services/auth/owner_lockout_ports.py.
- Modify apps/core/src/tuntun_core/adapters/sqlcipher/owner_lockout_repositories.py.
- Add tests/integration/storage/test_owner_lockout_current_qualification.py.

**Interface:** require_current_qualification_in_uow(scope:OwnerLockoutScope, *, now:datetime)->OwnerLockoutQualificationV1.
The exact scope is an already-authenticated caller input, not a browser-provided run selector. Accept internal fixture scope only as internal evidence; do not upgrade its provenance.

Complete reviewed source/code instructions are the two adjacent appendices:
owner-lockout-family-repository-delta.md (three Python blocks: port, helper, method)
and owner-lockout-family-tests-delta.md (first Python block: complete3-case module).
ROOT read both completely; the code is incorporated by reference without placeholders.
Design and missing-prerequisite analysis: owner-lockout-family-current-design.md and owner-lockout-family-composition-delta.md.

- [x] Apply complete three-case module first.
- [x] Run first case bounded: .venv/bin/python -B -m pytest -q --tb=short -p no:cacheprovider --basetemp=/private/tmp/tuntun-family.AzDOhY/reader-red tests/integration/storage/test_owner_lockout_current_qualification.py::test_current_qualification_reader_denies_genuine_login_before_dpop.
  Expected test-body AttributeError for missing reader only after genuine replacement/login, not a fixture failure.
- [x] Add exact port, fixed bounded helper and repository method from reviewed appendix. Preserve all existing methods/schema.
- [x] Run full new module under /private/tmp/tuntun-family.AzDOhY/reader-green. Expected3passed: pending proof denies; qualified receipt authenticates read-only even after old session expiry; changed current epoch denies stale receipt.
- [x] Review actual code, add finite concrete negative coverage if review requires it, run affected units/contracts and prior DPoP controls.
- [x] Run strict mypy on two production files, Ruff/format on changed source/test, inspect diff and pin final source.
- [x] Record actual results, corrected diagnostics if any, lineage and remaining full-family prerequisite. No commit.

## Self-review

No schema/provenance expansion, no optional production family bypass, no caller-run-ID lookup and no epoch initialization.
MAX_GENERATION is readable without requesting capacity for another recovery.
Actual qualification/audit comes from the existing genuine producer graph.
The explicit reader's owner rolls back after observations; both before/after in-original SQL images prevent rollback from hiding writes.
The final family guard must authenticate physical installation custody in its own original and, for onboarding, attended/original setup provenance. Neither is inferred from this reader.

Verified execution: family-reader-root-verification.md records intentionalRED272dea, five native reader cases, three inherited DPoP cases,335 unit/security/contract checks, final static checks and three-file pins. No commit or full-family completion claim.
