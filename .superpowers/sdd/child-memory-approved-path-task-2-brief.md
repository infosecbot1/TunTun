# Task2 brief — shared metadata-first reads and exports

Dispatch only after Task1 source freeze and its review gate. Read the authoritative
child-memory-approved-path-spec.md Task2 and accepted-policy interpretation, plus
child-memory-projection-implementation-design.md. The spec overrides stale design
schema names, class equality, guardian-account-generation and owner-policy shortcut.
Accepted capture and consent cancellation are done; do not reimplement them.

Own new adapters/sqlcipher/memory_projection.py, the query portion/helpers of
local_memory.py, data_lifecycle.py, services/data_lifecycle/export.py, projection
composition in bootstrap/action_memory.py, and focused memory/export tests.
Preserve the Task1 writer and registration. No concurrent source writers on these
files, no schema/generator change unless an actual interface requires it.
TDD, apply_patch, private SQL only. No Git writes/install/listener/real systems.

Coordinated follow-on ownership: remove obsolete exports from
services/data_lifecycle/__init__.py as required by the projector replacement.
In bootstrap/action_memory.py also expose child_memory_consents on ActionMemoryRuntime
with the appropriate existing service/verifier type, assigning the exact
identity_services.consents in its sole constructor. Task3 consumes that public
authority field; no new verifier or optional fallback. Preserve one file owner.

Use Task1's services/memory/child_authority.py exact interfaces:
ChildMemoryRecordAuthority, AuthenticatedChildMemoryRecordAuthority,
MemoryChildAuthorityCommitments.require_record and require_final_claim. The parser
child_memory_record_authority(tx,memory_id,memory_version) in
adapters/sqlcipher/child_memory_decisions.py executes only inside run_sync.
Internal BaseModel values cannot escape the worker, including nested inside
dataclasses. Return immutable scalar/JSON snapshots then strict-reconstruct outside;
do not widen any repository/worker facade allowlist.

Implement the documented public authorize_metadata_in_uow and
read_authorized_body_in_uow methods, immutable metadata/authorization values and a
metadata-only exact loader. Authorization snapshots are never capabilities.
Every body call reloads/exact-compares metadata and revalidates current authority.
High-level calls use a fresh body UoW so a committed change between phases is seen.
SQL body SELECT is last, scoped to exact metadata/version/expiry; typed content then
passes final-claim HMAC. Do not conflate current records with retained history.

Real ConsentService.require_current_in_uow returns ConsentDenied reasons:
current_consent_required or current_primary_guardian_consent_required are known
ineligibility; consent_receipt_hmac_invalid is integrity failure. Do not broad-catch
PermissionError/Exception into empty success. Missing legacy record authority is
ineligible, malformed/partial/substituted authority is corruption. Preserve exact
original receipt equality even after newer consent; current class is K2 or N1,
not equal-to-captured class. Historically child-bound rows cannot become ordinary
adult rows merely because current profile class changed.

All visibility decisions are per-record. Guest gets none. A child gets its own
guardian_child or explicitly child-safe household_all only, never policy/another
namespace. Current guardian gets guardian_child; same-household current adults
get explicitly child-safe household_all. Child policy requires BOTH all current
child authority and actual current owner authority. Adult policy is owner-only.
Use real current owner authority, not merely profile_class='owner'. Existing
_require_profile_export_current_owner_authority in data_lifecycle.py demonstrates
the repository's authority checks; avoid a circular import by placing/reusing a
focused shared helper as needed. No new disclosure/retention policy.

Recall query retains its exact kind/sensitivity/order/expiry and maximum six.
Candidate SELECT is metadata-only; denied rows never reach content SELECT.
Before returning a multi-record result, revalidate its exact metadata/current
authority in a fresh final batch so later per-record awaits cannot leave an earlier
now-ineligible body in the returned tuple. Reuse the common authorization boundary.
Profile export retains maximum64, its profile/owner generation checks, exact
snapshot intersection and redacted count. Replace body-bearing
authorize_record_body and authorize_profile_export_records with metadata
fingerprints and revalidate_profile_export_records_in_uow. Final fresh UoW must
run the caller's revalidate_profile and exact current record authorization before
immediate serialization. Do not authorize by bodies already fetched.

Single export replaces MemoryExportRepositoryPort, MemoryProjectionPolicyPort,
MemoryBodyDecryptorPort and MemoryExportAuthorization with
MemoryExportProjectorPort.project_exact(command,auth)->MemoryRecord.
SqlMemoryExportProjector uses the same canonical query service and two phases.
MemoryExportService keeps _require_authorized before projection and exact result
receipt/expiry/no-store/grant/profile/version/filename behavior. Reject malformed
or mismatched projector results rather than serializing a different record.
Remove obsolete SQL policy/decryptor implementations/exports and update production
build_lifecycle_external_action_provider and all relevant test constructions.
No permissive compatibility wrapper for the old body-first pipeline.

The read-only memory-recall-consumer-seam.md confirms there is no current conversation
recall consumer or alternate reader. Installed guest composition correctly emits
zero memories. This task secures canonical query and both actual export consumers;
it must not claim provider delivery/identified recall from a query return alone.
No broad new context architecture or fake provider belongs in this task. Broader
identified recall integration remains required by the full project goal.

The initial real RED is already frozen in child-memory-projection-red-report.md
and tests/integration/memory/test_child_memory_projection.py:4behavioral failures
across K2/N1 for newer consent and missing exact authority, with actual full body
returned and SQL observer seeing content_json. Reuse and turn those tests GREEN;
do not repeat a design audit or count setup/import errors as RED. Use actual Task1 writer fixtures
for valid authority; seeded malformed rows are only negative-boundary fixtures.
Do not prove the allowed path with a hand-signed fabricated grant. Cover K2/N1,
both audiences, adult/owner/guest/guardian/child matrix, six durable kinds as
applicable, legacy/missing/corrupt/HMAC evidence and current owner conjunction.

Committed race tests: authorize metadata, close UoW, mutate on second connection,
then fresh body UoW. Cover exact receipt revoke/new grant, guardian reassignment,
child generation, replacement/version, deletion, expiry equality and evidence
substitution. SQLAlchemy statement observation must prove denied cases never read
content_json; allowed cases have metadata and authority first. Final-claim
corruption necessarily reads only after authority, then raises integrity failure.
Final serialization races and bounded ordering/count regressions are required.

Run focused tests while iterating, one covering affected memory/export suite,
Ruff/format and scoped strict production typing. No broad repeated tests or live
systems. Report exact RED/GREEN, changed files, self-review, debt and source/test
freeze in child-memory-approved-path-task-2-report.md. Root handles independent
Spec+Quality review and final verification. Task3 actual prepared WebAuthn remains
required; this task alone is not the increment or full project completion.
