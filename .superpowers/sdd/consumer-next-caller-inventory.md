# Remaining identity-builder callers and next accepted consumer

Source-only snapshot: 2026-09-24 17:47:40 UTC (2026-09-25 Singapore). No Python, imports, test execution, native operations, Git, or implementation edits were performed for this inventory.

## Count and scope

Searched `tests`, `scripts`, and `apps/core/src` for named expressions matching `build_task1_identity_(services_container|container)(`, excluding function definitions. Imports, aliases, indirect helper users, and test parametrization are not counted as additional expressions.

| Scope | Full builder | Services-only builder | Classification |
|---|---:|---:|---|
| Tests, all named expressions | 57 | 1 | 58 expressions, not 58 tests/cases |
| Accepted test expressions | 1 | 1 | Existing owner-lifetime fixture plus newly migrated services-only test |
| Remaining legacy test expressions | **56** | **0** | Full calls span **23 files** |
| Scripts | 0 | 0 | Capability-specific script extraction removed both former services-only calls |
| Application composition | 1 | 1 | Real application full builder and its internal services-only forwarding call |
| All searched source, excluding definitions | 58 | 2 | 60 named expressions |

The complete test inventory occupies 24 distinct files because both accepted and legacy calls occur in `test_subject_revocation_handlers.py`. Counts are textual obligations for future source review, not assertions that all remaining calls have identical failure modes or are currently authorized native targets. In particular, some calls are intentional constructor rejection tests.

Accepted expressions:

- `tests/owner_lockout_support.py:2031`: the existing accepted fixture builds the full identity container once with its exact factory, budget guard, and required `owner_lockout_authority=scope_authority`, before its first original. Reuse this composition; do not count it as an unmigrated consumer.
- `tests/integration/identity/test_subject_revocation_handlers.py:1680`: `test_task1_identity_services_container_composes_without_provider_workers`, locally marked for `lockout_case[identity_services_only_inputs]`, now passes the accepted authority and sole fixture factory. Its text call intentionally remains. The fixture branch at `tests/owner_lockout_support.py:1962` precedes the accounting/full-identity path; the test preserves its services/handler/provider-worker oracles and verifies no original is allocated by composition. This is **zero remaining services-only test obligations**, not zero services-only text calls.

Application expressions, outside migration inventory: `apps/core/src/tuntun_core/bootstrap/container.py:2882` and `:4705`. Builder declarations are at `:4584` and `:4688` and are excluded.

## Complete remaining full-builder expression inventory

All paths below are relative to this worktree. Line numbers identify direct named calls in the fresh snapshot.

| File | Call lines | Count |
|---|---|---:|
| `tests/identity_support.py` | 4913, 4930 | 2 |
| `tests/fixtures/search_answer_path.py` | 216 | 1 |
| `tests/security/test_persisted_suppression_receipts.py` | 148 | 1 |
| `tests/integration/actions/test_external_execution.py` | 535 | 1 |
| `tests/integration/data_lifecycle/test_profile_search_transaction.py` | 210 | 1 |
| `tests/integration/data_lifecycle/test_export_delete.py` | 1833, 2239, 3091, 3170, 5765, 6275, 6457, 6591, 6690, 6805 | 10 |
| `tests/integration/faults/state_boundary_support.py` | 819 | 1 |
| `tests/integration/identity/test_local_authentication.py` | 3621 | 1 |
| `tests/integration/identity/test_subject_revocation_handlers.py` | 971, 1479, 1603, 1623, 1656, 1718, 1775, 2183 | 8 |
| `tests/integration/test_owner_provider_budget_http.py` | 177 | 1 |
| `tests/integration/identity/test_enrollment_sql.py` | 288, 364, 420, 473, 522, 572, 623, 689, 755, 806, 861 | 11 |
| `tests/integration/identity/test_profile_consent_migration.py` | 249 | 1 |
| `tests/integration/storage/test_owner_profile_results.py` | 157 | 1 |
| `tests/integration/storage/test_production_owner_passkeys.py` | 963 | 1 |
| `tests/integration/storage/test_owner_read_runtime.py` | 344 | 1 |
| `tests/integration/storage/test_owner_profile_mutations.py` | 168 | 1 |
| `tests/integration/memory/test_child_memory_proposal_authority.py` | 188 | 1 |
| `tests/integration/storage/test_owner_metadata_views.py` | 668 | 1 |
| `tests/integration/storage/test_family_consent_release_runtime.py` | 131, 169, 206 | 3 |
| `tests/integration/storage/test_owner_approval_evidence_producers.py` | 83 | 1 |
| `tests/integration/storage/test_owner_recovery_runtime.py` | 212, 245 | 2 |
| `tests/integration/storage/test_enrolled_face_templates.py` | 84, 787, 849, 906 | 4 |
| `tests/integration/storage/test_owner_memory_mutations.py` | 164 | 1 |
| **Total** | | **56** |

The persisted-suppression call at line 148 belongs to the unchanged CLI composition helper, **not** the five migrated async definitions / 14 accepted cases. The CLI helper and three CLI tests remain excluded native targets. Migrating those 14 cases was meaningful integration progress even though the module's one direct full-builder call remains. Likewise, the newly accepted services-only test retains its required direct constructor expression.

Relative to the older `family-nonfamily-remaining-inventory.md`, the single metadata persona caller has now been removed (58 to 57 total test full calls), both script services-only dependencies have been replaced by real narrow capabilities, and the services-only test expression has been accepted. Do not carry the historical report's script or services-only missing-authority findings forward.

## Recommended next consumer: real local-authority revocation

Exact node:

`tests/integration/identity/test_local_authentication.py::test_subject_revocation_closes_local_auth_authorities`

The current body is at lines 3599–3751; it owns the file's sole full-builder expression at line 3621. This is a substantive single integration case, not another constructor-only test. Migrating it would remove **one** remaining full expression and one remaining file, leaving 55 full expressions across 22 files, assuming no concurrent changes.

Use the existing explicit `lockout_case[identity_base]` view. It already exposes the full `case.identity`, `case.services.authentication`, keys, clock, household/owner, exact factory, bound closed authority, and sole custody lifetime. Its setup asserts zero lockout runs and qualifications (`tests/owner_lockout_support.py:2041–2089`). No new setup branch, engine, factory, authority, qualification, family writer, or permissions are needed.

Preserve this exact legacy sequence and all its existing values:

1. Provision a real offline `LocalCredentialBootstrapService` credential through the actual `LocalAuthenticationService`: existing `_OWNER_PASSKEY_SECRET`, factor `passkey`, capability `owner_admin`.
2. Open the unverified passkey challenge for `timer.cancel`, reason `subject revoked`.
3. Produce the real confirmation grant for `timer.create`, duration 300 and label `tea`, using `CONFIRM`; leave it unconsumed.
4. Produce the real local passkey grant for `access.change`, resource `access` / ID `None`, parameters `access_mode=loopback`, `expected_access_version=1`; consume it through actual `open_local_admin_session`.
5. Invoke the existing `case.identity.transactional_subject_revocation_handlers["action_authorities"].revoke_in_uow` in an owned original, with the existing `through_generation=2`, reason `profile_revoked`, and the exact current fixture time; commit.
6. Read back the same four rows and preserve exact assertions: credential `(0, utc_storage(now))`; open challenge `("expired", utc_storage(now))`; confirmation grant consumed at `now`; admin session revoked at `now`.
7. Retry consumption of the original confirmation grant in a new owned original; preserve `PermissionError` matching `auth_grant_already_consumed`, then rollback.

Source compatibility evidence:

- `ActionAuthoritySubjectRevocationHandler.revoke_in_uow`, `apps/core/src/tuntun_core/services/auth/local.py:200–253`, writes local authorities and invokes its already-composed SQL approval closure writer within the caller's same `uow.run_sync`. It does not call a family writer or recovery qualifier.
- The full identity builder already supplies `SqlActionApprovalClosureWriter` directly (`bootstrap/container.py:4615–4640`). Its closure reader uses SQL plus its actual repository/commitments; it does not need an action-runtime facade or `_compose_action_surfaces` registration (`adapters/sqlcipher/approval_action_history.py:19–129`). An empty pending-proposal set is the original test condition, not a fabricated allow collaborator.
- `LocalAuthenticationService.open_local_admin_session` uses the real consumed passkey grant and current owner/profile authority. `_require_owner_session_authority` (`services/auth/local.py:2001–2027`) checks the active current owner and versions. It does not require a family qualification. The accepted base provides this original household/owner instead of requiring the test's duplicate `_seed_subject` insertion.
- `_revoke_local_auth_authorities` (`services/auth/local.py:2285`) also revokes any installed WebAuthn authority rows. In `identity_base`, that includes its genuine base credential. This is expected same-owner revocation, not an obstacle or a reason to create a second owner. The old assertions target `auth_credentials`, challenge, local grant and admin-session rows; preserve them without relabeling this local-secret test as WebAuthn qualification. Fixture teardown owns only terminal custody/lifetime cleanup, not an active-credential invariant.

Migration mechanics for a later patch: add the fixture plugin if needed and a test-local indirect marker; use case keys/time/IDs and existing container; wrap service work in `_canonical_await`; use `owner_original` for writer/rollback operations and `_canonical_sql` for the four-row read; remove only this node's factory construction, household/owner seeding, raw engine access, and local `aclose`. Keep all other tests and their legacy owners untouched. The existing `_binding` helper can be reused with the accepted keys and IDs. Its real parameter commitments, the local credential bootstrap, the challenges, grants, and principal must remain actual service-produced values. No fake grant/principal, noop closer, production trust label, or family qualification substitute is appropriate.

This remains a **source-compatible next migration recommendation**, not a claim the migrated node has run. A future ROOT-only patch should preserve the five denial/state oracles above and run only the selected node under the accepted fixture.

## Secondary meaningful slice, not the shortest direct-call reduction

Two exact nodes in `tests/integration/identity/test_profile_consent_migration.py` can independently reuse `identity_base` guest-consent services without family qualification:

- `test_sql_guest_consent_roundtrip_revokes_current_receipt_and_records_guest_audits` (line 953): preserve real challenge / `haan` acceptance / current receipt / revoke; exact revoked time `now + 1 second`; subsequent `current_guest_session_consent_required`; challenge accepted/consumed timestamp; two ordered signed receipt rows; both grant/revoke audit events.
- `test_sql_guest_challenge_decline_consumes_challenge_without_minting_receipt` (line 1045): preserve real CLOUD_TTS challenge / `no` decline; `guest_disclosure_declined`; challenge `("denied", now)` and zero guest-consent receipts.

They need the original test-controlled device/session/presentation inputs on the accepted household, not the helper's duplicate household insert. Those inputs do not prove attended device provenance; keep that claim boundary unchanged. The shared full-builder helper at line 249 has 12 current test-definition consumers, so migrating only these two does **not** remove its direct named call. This is a useful later batch, but the single local-authority revocation node is the smaller complete direct-caller migration.

Do not select `test_external_execution.py`'s helper solely because the suppression tests formerly used it: the remaining external-execution consumers require providers/execution/coordinator surfaces that `action_evidence` deliberately does not expose. Likewise, remaining family/enrollment consumers cannot be converted into `identity_base` recovery-denial tests to lower this inventory. Preserve each existing semantic oracle and choose its real capability/qualification path separately.
