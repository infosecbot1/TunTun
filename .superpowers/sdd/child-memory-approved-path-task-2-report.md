# Child memory approved path — Task2 report

Status: DONE_WITH_CONCERNS. Implementation and scoped verification complete;
independent Spec+Quality review belongs to root. Source/test freeze confirmed
2026-09-20 12:17 UTC. No production or test edits followed the covering run.

## Delivered boundary

LocalMemoryQueryService remains the public boundary and inherits the focused
MemoryProjectionReader implementation. It exposes load_metadata_in_uow,
authorize_metadata_in_uow, read_authorized_body_in_uow and the prescribed final
profile-export metadata revalidation method. Frozen metadata and authorization
values are expected snapshots, never read capabilities. The loader uses an exact
current-version LEFT JOIN and separately detects historical child binding through
record history or original child-proposal evidence. An old child row cannot become
ordinary adult memory after a profile class change.

Only scalar JSON snapshots cross run_sync: the existing Task1 record-authority
parser and signed model are confined to its worker callback and serialized there;
strict models are reconstructed outside. No facade/worker allowlist changed.
Metadata is authenticated and compared again before current child/guardian/
generation/original-receipt checks in the fresh body UoW. Only known ConsentDenied
currentness reasons become ineligibility. Receipt and record HMAC corruption
propagate as errors. Current K2/N1 membership is checked without captured-class
equality or a new guardian-account-generation rule. Actual current owner authority
is shared between policy projection and profile export; child policy requires
both current owner and full child authority.

The sole content_json SELECT is last in the body transaction and predicates exact
metadata, version, source receipts, liveness and expiry. Strict typed content then
passes the Task1 final-claim HMAC. Fresh final batch checks prevent an earlier body
remaining visible after a later per-record await. Query candidate fingerprints
also retain the exact original kind/sensitivity/order selection across phases.

SqlProfileExportSource keeps its 64-record bound, original profile/owner generation
checks, exact initial snapshot intersection and redacted count. It serializes the
retained body mappings immediately after final metadata/profile revalidation.
SqlMemoryExportProjector replaces the old repository/policy/decryptor pipeline and
uses the canonical reader with fresh metadata/body/final phases. MemoryExportService
authorizes the command before projection, strictly rejects substituted/malformed
results, and retains JSON/no-store/grant/receipt/expiry/profile/version/filename.
No permissive old interface compatibility wrapper remains.

Production composition injects existing real consent and action-parameter HMAC
services, preserves the Task1 writer and provider registration, and exposes the
same actual consent service as ActionMemoryRuntime.child_memory_consents for Task3.

## Actual positive consumers and final races

All positive child record evidence comes from the actual Task1 stager/coordinator/
writer. Its credential-boundary seeded approval grant fixture is explicitly not
a WebAuthn claim; root owns the separate actual Task3 WebAuthn-to-query test.

- Recall: test_child_memory_projection.py tests both K2/N1, all six durable kinds
  and both audiences, actor guardian/own child/other child/adult/owner/Guest,
  owner-policy conjunction, valid K2↔N1 transition, real replacement with retained
  history, missing legacy authority and complete current consent.
- Actual profile serialization: test_profile_export_authority_gate.py::
  test_profile_export_final_gate_revalidates_real_writer_authority[unchanged]
  sends two real approved child records through SqlProfileExportSource and checks
  both exported body records. Both K2/N1 run. Sibling parameter cases change the
  original consent, actual owner generation, profile version or an earlier record
  after projection but before final serialization; results deny or redact exactly.
- Actual single serialization: test_memory_export_projection.py::
  test_single_export_real_projection_rechecks_exact_child_authority[none] uses
  SqlMemoryExportProjector → MemoryExportService for both K2/N1 and asserts exact
  content JSON, no-store, filename, grant, profile, memory ID and version.
  The after_body case commits child-generation change after the body transaction
  closes, before the fresh final transaction, and denies serialization.
- Recall final batch: test_recall_final_batch_excludes_earlier_body_changed_during_later_await
  changes the earlier record after the later body transaction closes. The earlier
  body is absent from the returned tuple.
- Public metadata/body phase races commit on a separate connection between UoWs:
  real consent revoke/new grant/regrant, guardian reassignment, child generation,
  inactive guardian, version change, deletion, expiry equality, child→adult
  transition, record evidence substitution, receipt HMAC, and final-claim mutation.
  Denied cases execute no body SELECT. Final-claim corruption reads only after
  authority then raises. Partial evidence/child-safe/source/key corruption and
  original consent expiry equality also have SQL-observed negative coverage.
- Adult/legacy regressions retain allowed ordinary adult projection, actual-owner
  policy precedence, exact six-record ordering/expiry/sensitivity, and profile
  cap64/overflow-before-decrypt. Legacy positive child fixtures now explicitly
  assert denial; they are not used as proof of the real approved success path.

## Exact RED/GREEN evidence

1. Original frozen tests re-run before production edits:
   .venv/bin/pytest tests/integration/memory/test_child_memory_projection.py -q
   Result: 4 failed (K2/N1 newer receipt and missing exact authority), actual full
   body returned and SQL observer saw content_json. Same command after shared
   reader implementation: 4 passed.

2. Self-review added test_query_filter_snapshot_cannot_rebind_after_candidate_selection:
   .venv/bin/pytest tests/integration/memory/test_sql_memory.py -q --tb=short -k 'filter_snapshot or six_limit'
   RED: 1 failed,1 passed,58 deselected. An ID-only candidate became RESTRICTED
   between phases and its body escaped a PUBLIC query. Retaining immutable
   candidate metadata fixed it. Same command GREEN: 2 passed,58 deselected.

3. Selected compatibility run after old interface/test migrations:
   .venv/bin/pytest tests/integration/memory/test_sql_memory.py tests/integration/data_lifecycle/test_export_delete.py tests/integration/data_lifecycle/test_profile_export_source_bounds.py -q --tb=short
   139 passed,1 existing dependency warning in40.91s.

4. Real profile final gate file:12 passed. Post-body recall/single-export and
   malformed projector focused subset:11 passed,96 deselected. Corrupt-evidence/
   receipt-expiry subset:10 passed,86 deselected. Later replacement/revoke/regrant/
   guardian/verifier subset:40 passed,64 deselected. Final covering run below
   supersedes these incremental counts.

Fixture/schema mistakes and attempts to mutate while the BEGIN IMMEDIATE read
UoW remained open were corrected; they are not counted as behavioral RED. Final
race fixtures commit after the selected UoW rollback and before the next UoW.

## Final covering verification

.venv/bin/pytest tests/integration/memory tests/integration/data_lifecycle/test_export_delete.py tests/integration/data_lifecycle/test_memory_export_projection.py tests/integration/data_lifecycle/test_profile_export_authority_gate.py tests/integration/data_lifecycle/test_profile_export_source_bounds.py tests/integration/identity/test_production_container_wiring.py tests/unit/memory/test_child_authority.py tests/unit/data_lifecycle/test_profile_export_document.py -q --tb=short

Result:601 passed,1 existing dependency warning in239.40s (3m59s).
This includes root's actual Task3 WebAuthn-to-canonical-query regression as it
existed at test collection, all existing writer/capture/revocation tests in the
memory directory, actual export positives/negatives/races, current production
container wiring and the affected contract/document unit checks.

Ruff check: all12 owned source/test files passed.
Ruff format --check:12 files already formatted.
Strict .venv/bin/mypy --follow-imports=silent on all6 owned production files:
Success, no issues. Existing unused LocalAuthentication override note remains.
No old MemoryExportAuthorization/repository/policy/decryptor or body-authorizer
interface references remain in production or affected integration tests.

## Files, self-review and limits

The12 source/test paths and SHA-256 freeze are below. This report is the only
additional artifact. No Task3 schema/mapper/locator/generator files, Task1 writer
behavior, baseline JSON, Git state, installs, network, listeners, real systems,
installed DB or credentials were modified. Existing dirty changes were preserved; root owns
the combined baseline verification and independent reviews.

Self-review found and fixed the candidate filter race described above, and checked
the exact body SELECT, type/worker boundary, owner-child conjunction, historical
binding, retained history, corruption propagation and final batching.

Known limits/debt:
- Test helpers have partial annotations and existing Any use; only production
  modules received scoped strict typing. No claim of strict typing for test files.
- Recall collects matching metadata candidates so denied rows do not consume the
  six visible-body slots; body reads/returned records remain <=6. Metadata scan
  cost on very large subject namespaces is unbenchmarked.
- Existing dependency warning: LangGraph JsonPlusSerializer allowed_objects future
  default change. No dependency/config change is bundled.
- This secures the canonical query and actual export consumers. No current
  identified conversation recall/provider consumer exists; this task does not
  claim provider delivery, browser memory surfaces, new-claim reapproval/delete
  ceremonies, installed/hardware readiness, or completion of the full project.
- Independent Spec+Quality review and integrated Task3 acceptance remain root work.

Freeze SHA-256:
```text
eb9d0bdaabe1bae9081fedfa30d486bb21133f77e1ddf47fb91c518d9951c2d7  apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py
27e09eaa4f00aa2a7d61430e29ab6bcd002510ef89592f913d1bef35752b7fae  apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
23e8ea4834696bc5dee3dd659d70928a85174928cbe9c05f1ad48367603d2ba4  apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py
486f544b632e3b39a683bef7459d605be86fe08e4fdb6606956495a6f63a7396  apps/core/src/tuntun_core/services/data_lifecycle/export.py
0c0b6bf356b6510f0273d1e4359890bc37905e36e7bb8112ba6f6e25a39bd2e3  apps/core/src/tuntun_core/services/data_lifecycle/__init__.py
a7e65c087f803f7ec042e7ae1b050e01cbf7c99854da7955ee3781835f174b7e  apps/core/src/tuntun_core/bootstrap/action_memory.py
645dae0ba9dd1216593632c810b997dee0198a8800c616ed5c0221c7b4ec5912  tests/integration/memory/test_child_memory_projection.py
152d952ecfa45682bdf3ca6c039ad71967c057d742bd9ceb609cd1dfecbbe9d1  tests/integration/memory/test_sql_memory.py
bac5b65018491b3c436c329863dad9f9b7beac9003380ea73553b67c95103e32  tests/integration/data_lifecycle/test_export_delete.py
9afd8f75ce2ab473035ef7406fc7816b615f756115e6cd643ef24e5eb762e187  tests/integration/data_lifecycle/test_memory_export_projection.py
cfb3e9878c76acb35116950e01fbbcdcee1493181f3aba028e8e044a232fd13c  tests/integration/data_lifecycle/test_profile_export_authority_gate.py
c045b9e472cc0d7c31f05b91424016048c5096ce916e52c9596baaf382fd685c  tests/integration/data_lifecycle/test_profile_export_source_bounds.py
```
