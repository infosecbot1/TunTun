# Task3 delegated locator migration/package slice

Worktree: live-cloud-production-composition. This slice runs alongside Task2
shared projections and Task3 mapper/real-passkey implementation; source ownership
is exclusive. Task3 has handed over its initial migration and will not edit it.

## Actual schema contract

File apps/core/migrations/versions/0021_child_memory_locators.py;
revision0021_child_memory_locators; down_revision0020_child_memory_record_auth.
Table child_memory_approval_locators is actively consumed by Task3's
adapters/sqlcipher/memory_approval_locators.py. Fields are digest, key_id,
scope_hmac, household_id, guardian_id, proposal_id, proposal_version, created_at,
expires_at. Digest is the primary key. Both digest and scope_hmac are canonical
base64 encodings of32-byte purpose-separated HMACs, length44 with one '=' and
zero unused pad bits. Key ID uses the existing PrivateCommitmentService key ID
contract. Household/guardian/proposal IDs are canonical lower-case UUID strings.
Proposal version is a positive exact stored integer within the contract bound;
timestamps are canonical UTC storage strings with six microseconds and Z,
length27, and expiry is strictly after creation. Malformed rows must fail closed.

Keep the actual used column names and revision. Preserve indexes/foreign keys:
households.id and subjects.id, and exact (proposal_id,proposal_version) capture
reference to memory_proposal_child_authorities. CASCADE is permitted ONLY for
these ephemeral locator mappings; do not alter immutable approval/record history.
These mappings are locators, not approval capabilities or durable evidence.
Pruning and downgrade may remove them; do not invent permanent retention, UPDATE
immutability or a populated-downgrade ban for this ephemeral table. No backfill.
No raw opaque token, memory body or plaintext claim column may be added.

## Owned files

- Only this0021 migration and a new
  tests/integration/storage/test_child_memory_approval_locator_migration.py.
- apps/core/pyproject.toml, Makefile, tests/unit/test_package_smoke.py and only
  actual-current-head assertions in existing migration/storage/deploy/security
  fixtures (the prior record-packaging report lists the affected inventory).
- Do not edit0020, production locator/mapper/owner sources, Task2 sources or
  generators. Notify root and Task3 of schema/API ambiguity before changing it.

## Work and evidence

Use TDD against actual synthetic SQLCipher. Add/observe behavioral RED for
noncanonical digests/pad bits, UUID/time/version constraints as applicable, then
the minimal migration constraints. Prove valid inserts, scope FKs, ephemeral
expiry-index/delete behavior, upgrade preservation and downgrade policy. Update
wheel force-include/source inventory and actual graph head assertions; preserve
historical feature-specific migration tests. No actual wheel build is required
where build/hatchling are absent; report that limitation honestly, no installs.

Run focused new tests during iteration and one selected affected packaging/head
regression suite, Ruff/format, strict migration typing and diff checks. Use the
existing .venv directly. No uv/Corepack/new dependencies, Git writes, live
listeners/browser/service subprocess tests, network/hardware/keys/real systems.

Supplementary pre-followon baseline is already captured under
child-memory-approved-followon (251 dirty paths); do not overwrite it. Use
apply_patch except formatter commands. Preserve all unrelated dirty changes.
Write .superpowers/sdd/child-memory-locator-packaging-report.md with exact
commands/results, RED/GREEN, file list, self-review/concerns and source/test freeze.
Return concise DONE/DONE_WITH_CONCERNS/NEEDS_CONTEXT plus report path; no commits.
