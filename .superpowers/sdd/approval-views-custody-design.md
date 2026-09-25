# Owner-approval views custody design

Source-only bounded design for the two current views definitions that still reach producer SQL helpers. This is a capability decision and proposed sequencing, not approval to edit or execute.

## Pins and exact scope

- Views module: `c0d3c46003e942cb8423efe95e2afd1db2104918c351ad3b60b64a35c54c71d7`
- Shared owner-memory runtime: `9e01c23028f2983c57786ed9d627ec76c4f3091cb83f4059e45666eabd891a7b`
- Standard migrated database fixture: `10f52a4a70d8de02758ba6c3518293558fc34621bdfd7eae0564d7d25885694d`
- Producer/accepted helper provider: `7b3bc4fa730e7f0313a2bb136205eafa464b3cb6a331bef3a8337064a3617b36`
- Passkey seed helpers: `0a6d6f3372dea539c67ca03a3fd283da043c621be6357de152f4edec7db388c3`
- Custody / canonical support: `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97` / `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc`
- Preceding bounded inventory: `cb8728a7d518450c879ecaaca8bc05f177a714faa3a8d02c6d329c903c89d463`

Only these singleton definitions are in the consumer batch:

1. `test_actual_staging_projects_all_five_kinds_and_exact_filters_and_cursor`, whose remaining legacy producer call is `_sealed`.
2. `test_identity_enrollment_create_and_cancellation_remain_distinct`, whose remaining legacy producer call is `_attach`.

HTTP, passkey revocation, the other views definitions, and the shared runtime's many other callers are outside this batch.

## Current lifecycle and why helper substitution is insufficient

`migrated_database` runs Alembic, creates a plain main engine, yields it, then disposes the engine and unlinks the database. `_owner_memory_runtime` seeds the real owner/passkey/admin-session/session-authority and child rows, creates its own accounting factory, composes the real identity/action-memory/lifecycle-provider/owner-mutation graph, grants actual child durable-memory consent, stages the initial child preference, yields `OwnerMemoryHarness`, and closes the factory in its own `finally`.

That graph is materially richer than `_accepted_action_memory_production`: it includes the authenticated owner principal and passkey session, child/guardian row and consent, lifecycle provider, owner mutation runtime, and initial pending child memory. Replacing it with the guest action-memory seed would change the public reader graph and is not acceptable.

The current main engine is created before any owner custody is installed, and the runtime factory is self-closed. `owner_original(factory)` therefore cannot be introduced locally: `owner_custody_for(factory)` has no registration, earlier native/SQLAlchemy allocations were not observed, and retroactive adoption would contradict the custody invariant that observation precedes allocation. Merely replacing `_attach` / `_sealed` with their accepted names is not a custody migration.

## Existing seams and one missing capability

Existing capability is sufficient after one lifecycle addition:

- `new_owner_custody`, `observe_owner_engine`, `owner_sync_connection`, `owner_original`, `require_owner_observation`, and `close_owner_custody` already cover engine/factory/native/UoW ownership and retained-primary cleanup.
- `_canonical_await` already supplies a bounded tracked worker for the selected test exercise.
- `passkeys._seed_owner_and_passkey`, `_seed_admin_session`, and `_seed_webauthn_session_authority` already accept `custody=` and route through `owner_sync_connection`.
- `_accepted_action_attach` and `_accepted_action_sealed` already preserve the exact source-receipt commit and authenticated request rollback/read semantics once the factory is registered.
- `_stage_action_in_uow` is already transaction-level and can run unchanged inside an owned original.

The missing capability is a **custody-aware migrated-database/runtime lifetime**. It should be introduced and reviewed as a separate major prerequisite:

1. Create a parallel owner-custodied migrated-database fixture; do not change the existing fixture. Preserve the same Alembic head migration, path/key, `MigratedDatabase` surface and one main engine. Install `new_owner_custody(path)` before creating the main engine, immediately call `observe_owner_engine`, and let `close_owner_custody` own final factory shutdown, engine disposal and path cleanup with retained-primary handling.
2. Add an opt-in custody branch/counterpart for `_owner_memory_runtime`, leaving every existing call unchanged. Pass custody into the three existing passkey seed helpers; use `owner_sync_connection(..., commit=True)` for the owner-label/child seed and a rolled-back owned sync connection for setup assertions. Require the created accounting factory to be the sole observed custody factory.
3. In the custody branch, do not call `factory.aclose()` from `_owner_memory_runtime`; the outer custody finalizer must perform the one terminal shutdown. On setup/body failure, preserve the original primary and leave partial factory/native reconciliation to that finalizer. Require owner observation after setup, after the selected exercise, and before shutdown.

This adds no application authority, repository facade, schema, seed row, retry, timeout, or cleanup policy. It changes only who proves and performs the existing main engine/factory lifetime. Because `_owner_memory_runtime` is shared across twelve current modules and many call sites, even an opt-in/default-preserving branch is a **major lifecycle capability** and requires its own exact review before the two consumer definitions.

## Smallest safe consumer batch after the major gate

Once the owned runtime capability is accepted, migrate the two definitions together as a two-definition / two-case minor batch. A one-definition batch is possible, but it pays the same major composition cost while leaving the paired `_attach` or `_sealed` debt; there is no semantic advantage.

Run each complete original body against the custody-aware runtime in one bounded canonical exercise, then require final custody observation. Add only views-local accepted routing needed by these bodies:

- Preserve `_producer`'s lazy one-time device/session seed and exact SQL/values, but perform its commit through `owner_sync_connection` or canonical owned SQL. Do not expose the engine as a new authority.
- Preserve `_stage_action`'s current single transaction: source issuance, provenance attachment, `stage_in_uow`, and commit stay on one `owner_original`. Retain its explicit rollback/re-raise path and prove committed/rolled-back release. Do **not** replace it with `_accepted_action_attach` plus public `stage`, which would split the original atomic boundary.
- In the five-kind definition, replace only the legacy request-data read with `_accepted_action_sealed` after the four real public stages. Keep `_reader`, token/cursor opening, and all public filter calls unchanged.
- In the identity definition, use `_accepted_action_attach` for the create action, then retain the separate public `action_proposals.stage` transaction. Stage the cancellation through the accepted single-transaction `_stage_action` counterpart. This preserves the original attach-then-stage boundary and the distinct real create/cancel graph.

## Oracles that must remain exact

The five-kind case must retain the initial child-memory item plus real identity-cancellation, budget, provider, and sensitive-change staging; exact kind set; pending states; created-time/key/version ordering; unique handles; count-impact mapping; authenticated request risk/sensitivity/storage comparison; assurance-derived step-up; one-item cursor traversal and boundary equality; changed-session rejection; state/kind/risk filtering; and cross-filter cursor rejection.

The identity case must retain the exact `identity.enroll` draft fields, child resource/subject, current consent receipt, 365-day reenrollment request, committed source attachment before public staging, separate real `identity.enrollment.cancel` staging, identity-kind filter, exactly two items, and the exact summaries `approval.identity.enroll` / `approval.identity.cancel`.

Do not replace the reader with a test double, merge staging transactions, preseed signed request envelopes, use the guest action-memory graph, alter cursor/session authentication, or claim that this two-case batch accepts the remaining views module.

## Major versus minor decision

- **Major, prerequisite and separately reviewed:** owner-custodied migrated database plus opt-in exact `_owner_memory_runtime` lifetime/teardown.
- **Minor, only after that prerequisite:** the two complete views definitions and narrow local producer/stage routing described above.
- **Not part of either:** HTTP lifecycle, passkey-revocation lifecycle, other views tests, shared-runtime wholesale migration, or production code.

Review method: shell source reads/hashes and bounded reference inspection only, followed by this Markdown patch. No Python, imports, collection, static checks, native tests, Git operations, or source edits were performed.
