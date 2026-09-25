# Record-authority canonical UTC correction

This is a bounded Task1 follow-on discovered while integrating Tasks2/3. Read
child-memory-approved-path-spec.md Task1's migration/time and replacement-retention
requirements. Own ONLY apps/core/migrations/versions/0020_child_memory_record_auth.py,
tests/integration/storage/test_child_memory_record_authority_migration.py, and a
new child-memory-record-time-fix-report.md in this directory. Source is currently
frozen; root authorizes this exact two-file correction under the user's small-change
waiver. No other worker owns these two files. Preserve all prior dirty edits.

Root concrete private SQLCipher probe using the test's _private_database,
_seed_dependencies, _authority_values and _insert_authority accepted all four:
approved_at=2026-00-20T09:00:00.000000Z;
valid_until=2026-13-20T09:00:00.000000Z;
valid_until=2026-09-20T99:00:00.000000Z;
approved_at=2026-02-29T09:00:00.000000Z.
Cause: _utc_shape only checks text length and digit/separator positions. The
required canonical UTC contract includes valid calendar and clock fields. Existing
0021 now has a COALESCE-normalized strftime comparison that fails on NULL parsing;
inspect that focused pattern before fixing. Avoid trusting SQLite NULL CHECKs.

TDD: add failing real encrypted migration insert tests for BOTH approved_at and
valid_until invalid month/day/leap-day/hour/minute/second/year domains as relevant.
Preserve canonical six-digit microseconds and valid leap-day/extreme-year behavior.
Add positive finite/past/null validity tests: do NOT introduce valid_until>approved_at
or any other lifetime rule; replace must retain past and null target deadlines.
Keep the schema's immutable UPDATE, ID-only memory FK/history, explicit deletion,
no-backfill and populated downgrade refusal unchanged. Do not change revision IDs
or add a migration for this unreleased schema. No helper import across migrations.

Implement the minimal validation correction after observing expected RED.
Use apply_patch; formatters allowed. Existing .venv/bin/python or pytest/ruff/mypy
only; no uv/Corepack/install/network, no Git writes, no real system/listener/robot/
provider/installed DB/Keychain/credentials. Private synthetic SQL fixtures only.
Root diagnostic originally hit unsafe database path with the OS /var alias;
explicit /private/tmp TemporaryDirectory resolved it. That setup error is not RED.

Run focused new cases then the complete record-authority migration test file and
the locator migration file plus tests/integration/memory/test_child_memory_decisions.py
once as covering regression; Ruff/format for both owned files and scoped migration
mypy. Root owns broad graph scans and final integrated tests. Report exact commands,
RED/GREEN output, preservation semantics, changed files and SHA-256 freeze to
child-memory-record-time-fix-report.md; return concise DONE/DONE_WITH_CONCERNS.
