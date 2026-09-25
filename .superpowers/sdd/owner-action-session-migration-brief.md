# Owner action session persistence repair

C12 requires `ActionBinding.session_id` to be the authenticated admin-session ID.
Current `action_proposals.session_id REFERENCES sessions.id` only accepts
conversation sessions; production login creates only admin sessions. Do not create
a fake device/conversation session to make owner mutations work.

Implement migration `0015_owner_action_sessions` after
`0014_argon2id_human_credentials`, and update only the action-proposal SQL adapter
plus migration/storage tests and exact latest-head expectations that must change.
Root owns `tests/integration/storage/test_owner_profile_mutations.py`; do not edit
it. It prepares and executes a real owner→adult export without a sessions row and
will serve as cross-component validation.

## Schema

Keep the logical `session_id` and its existing length/NOT NULL constraint.
Add nullable `admin_session_id` with FK to `admin_sessions.id` and CHECK that it
is null or (`origin='admin'` and `admin_session_id=session_id`). Add VIRTUAL
generated `conversation_session_id` with expression
`CASE WHEN admin_session_id IS NULL THEN session_id ELSE NULL END`, with FK to
`sessions.id`. Remove only the original FK on logical `session_id` using the
exact-schema-checked writable_schema pattern in 0014; do not rebuild/drop/rename
this heavily referenced parent table. Existing proposals preserve their previous
conversation FK and all bytes. Validate current SQLite generated/FK support using
the actual migrated test DB. Run integrity and FK checks after the entire change.

At SQL insertion choose admin_session_id only for admin origin and an exact match
on logical ID, household, and actor; an ID-only match is insufficient. Otherwise
retain the legacy conversation reference, whose FK still applies. A new admin
row must match the proposal household/actor at the DB boundary too. Keep the
session-reference branch immutable (including logical ID/origin/household/actor)
after insertion; ordinary proposal status/receipt transitions remain allowed.

Downgrade must refuse while any admin-backed action proposal exists. When none
exist, remove new triggers/columns and restore the exact original FK safely,
leaving existing data unchanged, then validate integrity/FKs. Never disable
foreign-key enforcement, ignore integrity errors, delete rows, or use fake rows.

## TDD and verification

Write migration/SQL tests first: admin-only session inserts/loads a proposal;
wrong household/actor/non-admin origin/missing session rejected; valid legacy
conversation proposals preserved; branch changes and parent deletion rejected;
status transition allowed; incoming proposal FK rows survive upgrade; downgrade
allowed without admin proposals and rejected with one. Show red before migration
and green after. Use existing migrated_database and migration helper patterns.
Update expected head strings only where they denote latest head, not historical
0014-specific assertions. Run focused migration/storage/action tests, Ruff,
strict mypy on production/migration files and diff check.

Use apply_patch; preserve all other dirty work. No commits/staging, external
services, hardware, Keychain, or real databases. Report exact red/green evidence
at `.superpowers/sdd/owner-action-session-migration-report.md`.
