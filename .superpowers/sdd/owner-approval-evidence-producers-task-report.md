# Approval evidence Task2C producer report

Status: DONE_WITH_CONCERNS, implementation frozen for independent review. Final compatibility handle82664 is terminal exit0. The inherited dependency-direction failure remains a whole-increment blocker, not suppressed. This is request production only, not decision/closure/read/endpoint completion.

## Implementation and witnesses

- Mandatory service-owned `ApprovalRequestEvidencePort` and separate exact `ApprovalEvidenceCommitments`; no optional no-op. Bootstrap constructs one actual SQL repository and signer over the exact existing action-parameters key material and shares them across both writers.
- Validator captures the actual frozen rule in one lookup; existing validation and assurance floor remain authoritative. Action staging inserts source then signed evidence and marker in the same caller-owned UoW before audit/return. Memory staging performs its synchronous insert/evidence inside its existing worker callback. No factory, nested UoW, commit, rollback or body reading in the new repository.
- SQL loads primitive snapshots; async authentication occurs after worker transfer. Exact keys, source scalar matching, marker/evidence coherence, authenticated bytes, and identical retries are enforced. Explicit legacy marker0/no-evidence retries retain bytes and do not backfill; contradictory/missing/corrupt format1 evidence fails.
- Forty-eight real producer tests cover all five kinds; single-rule capture; actor/target distinction; actorless/nullable resources; memory create/replace/delete; approve/edit_approve/reject/expire references; intended-stage/full-draft commitments; independent underlying production; changed reasons/deadlines/session/subject; actual child authority rollback; poison insert/marker write; caller rollback; cancellation after actual worker write; exact composition identity; and original-time/risk/digest byte-preserving retries.
- Exact action generation `2**53` is staged, opened as the original integer, persisted as canonical decimal string under the accepted pure contract, and retained byte-identically on retry. No source/public generation constraint changed here.
- Existing fixture constructors use real signing/SQL in integration and an honest recording port only in the fake-UoW security fixture. No constructor expansion outside owned paths was needed. Container is unchanged.

## Tests-first history and diagnostics

Commands run from the worktree. All pytest invocations use private synthetic fixtures, no installed DB or actual provider/native operations.

1. `.venv/bin/pytest tests/integration/storage/test_owner_approval_evidence_producers.py -q --tb=short`
   - Initial8913/160dd0:2fail; memory marker0 is behavioral RED, first action fixture mistakenly used old foundation schema. Corrected fixture before source implementation.
   - Corrected59801/aebf29:2fail,9.23s, both actual staging markers0: definitive behavioral RED.
2. `.venv/bin/pytest tests/integration/storage/test_owner_approval_evidence_producers.py tests/security/test_action_proposal_boundary.py -q --tb=short`
   -81510/0c81db:19pass,3.62s after called hooks.
3. Expanded producer iterations:51014/b8d31c33pass/2fixtureFKfail; corrected replacement/deletion setup using actual target memory. Focused66719/a8c6d1:7pass/3fail/38deselected; two child helper invocation errors corrected and deliberate subclass-key RED fixed with exact key guard. No accepted dependency was edited; imports held during parent's pure generation correction and resumed only after freeze.
4. Producer-only final command as step1:15149/ee969b exit0,48passed35.02s.

## Exact covering gates

```sh
.venv/bin/pytest tests/integration/storage/test_owner_approval_evidence_producers.py tests/unit/actions/test_approval_evidence.py tests/security/test_action_proposal_boundary.py tests/security/test_action_proposal_crypto.py tests/unit/providers/test_proposal_staging.py tests/integration/memory/test_child_memory_proposal_authority.py tests/contract/test_dependency_direction.py -q --tb=short
```

1721/4b869a terminal exit1:287passed,1failed,111.74s. Only failure is existing `test_domain_services_and_workflows_do_not_import_adapters`. Root independently reproduced four AST entries from two preexisting files: `services/auth/owner_passkeys.py` and `services/privacy/reconciliation_boundary.py` importing `AsyncUnitOfWorkFactory`. New modules are clean. Detector unchanged; no allowlist or unrelated repair. Source task may be reviewed with this explicit blocker; whole increment cannot be called green.

```sh
.venv/bin/pytest tests/integration/actions/test_action_repository.py tests/integration/actions/test_external_execution.py tests/integration/memory/test_sql_memory.py -q --tb=short
```

99786/2a2272 terminal exit1:110passed,2failed62.80s. Both inherited fixture mismatches: one outdated foundation-schema fixture lacked the new marker; profile-export synthetic provider still supplied obsolete JSON instead of the already-required encrypted archive. Parent authorized narrow fixes in owned file only. First now uses existing head fixture. Second calls genuine in-memory `BackupWriter.write_payload_bytes` with synthetic local-slot/archive keys; octet-stream/ttbk payload, immutable archive metadata. Deliberate private sentinel remains in metadata as test poison so original LIKE leak assertion is nonvacuous. No archive is published. Production guards and cancellation assertions unchanged.

Fixture correction local iterations were not all green:54419/361b0f misplaced fixture setup NameError;73811/f90fef missing required document;54585/f9aa22 None document rejected. Intermediate full83283/365613 exit1:111passed/1failed80.52s for that same None-document mismatch. All terminal before final fixture edit. Exact original cancellation test then GREEN:

```sh
.venv/bin/pytest tests/integration/actions/test_external_execution.py::test_profile_export_result_cancelled_after_target_delete_commits_without_document_leak -q --tb=short
```

59958/8955cd exit0:1passed2.33s. Full affected compatibility rerun82664 follows on final frozen bytes (terminal result appended below).

All pytest runs emit the existing LangGraph `allowed_objects` pending-deprecation warning; no pristine-output claim.

## Statics and self-review

`.venv/bin/ruff check` and `.venv/bin/ruff format --check` against all eleven paths in the final manifest: e7e42d exit0, all checks passed/11formatted. These were also run before final fixture amendment; e7e42d is the final-byte result.

```sh
.venv/bin/mypy --strict apps/core/src/tuntun_core/services/actions/approval_evidence_port.py apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py apps/core/src/tuntun_core/services/actions/validator.py apps/core/src/tuntun_core/services/actions/proposals.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/bootstrap/action_memory.py
```

Initial51112/c64361 found four local cast/type errors; corrected without suppressions. Final65612/f3cca3 exit0:6files passed; inherited unused `LocalAuthentication` configuration note retained. Production unchanged since. Read-only beforecopy diffs of all nine existing assigned paths checked; changes limited to called evidence wiring and constructor fixtures, with parent-authorized external fixture corrections above. Container diff empty. No source API DTO/dependency/authentication authority or decision/event production added. No tests claim dedup, HTTP, current guardian authorization or live deployment completion.

## Final SHA256 manifest

```text
3814385e74c3b25cb8e531a8822fb462c199cd7d54352c8ea3caefc9b9379cf2 apps/core/src/tuntun_core/services/actions/approval_evidence_port.py
fbc3ac1225c46a92afe7ba79910ac01dfcc79f9c6c9fa62e242f931989a79729 apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py
2e60cf6723ccc6230507f076e5a35770ae3d0f8e330458dd487e5f37ddfca660 tests/integration/storage/test_owner_approval_evidence_producers.py
d22941b17b80649ddc0d73ec5c627e4daca76e66c7e602f516ce20b464c1969c apps/core/src/tuntun_core/services/actions/validator.py
1a9418dc50d5efee2a2f013abd763645545d61bbd4a7bb4528b6d20a7ba42605 apps/core/src/tuntun_core/services/actions/proposals.py
0b077bdd035ec7a4a776357d5b37e824b961a6d1ddb60985c9ab479966ac1aa8 apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
b57ba75f8494930849e04a196ef83e9fe3ec4672b80c8451eb7a0a7510b28bba apps/core/src/tuntun_core/bootstrap/action_memory.py
9aa2e225e4eae4deee5e2d6e574b0aec67816329beec9763c85b11fc61f953fa tests/integration/actions/test_action_repository.py
2c0052d1fe2b8e5532df5f3700124e642323188d2e9c1dadf8b71f894cd29827 tests/integration/actions/test_external_execution.py
de1f3d96e34794c4429326732537a35922c9eb136bc58335c411ac62db688433 tests/integration/memory/test_sql_memory.py
437ae896f667e8e1538e2e0adc43196415eb811564566b2d176ba61ebb84d068 tests/security/test_action_proposal_boundary.py
```

Original nine existing beforecopy hashes (relative to `.superpowers/sdd/owner-approval-read-before/`):

```text
5842da1e094e627da267cf1ab4452f21a70f686637c7ba1e4acc5ce27dd77ddf apps/core/src/tuntun_core/services/actions/validator.py
77e5d3e4930e232e2538fc12c4ab511f51dbb261fcaba95402b9e66d89070010 apps/core/src/tuntun_core/services/actions/proposals.py
e8fae4d54c914336011e4694c9e6cc818823c1ef557287fbca2d6494529432bf apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
a7e65c087f803f7ec042e7ae1b050e01cbf7c99854da7955ee3781835f174b7e apps/core/src/tuntun_core/bootstrap/action_memory.py
70c3bd4b438e59208a9c1bdd3a3f83d716ba6563531927b332842a429f25c128 tests/integration/actions/test_action_repository.py
1ac8fa3c1f186c734d73c09cc12f513ca04aab24fc1bc02d76d2bb9b759b77b6 tests/integration/actions/test_external_execution.py
152d952ecfa45682bdf3ca6c039ad71967c057d742bd9ceb609cd1dfecbbe9d1 tests/integration/memory/test_sql_memory.py
f5b6aa1150ecd52ab9d24e7db921f960a031b3b9cbfc7b0096515bb45c7419ca tests/security/test_action_proposal_boundary.py
3f53a8b4112d592ea972b02a7485fa1df843985c077e900a2c74390e5321b0c2 apps/core/src/tuntun_core/bootstrap/container.py
```

Fresh489124 confirms unchanged container and accepted pure source b8742312, pure test950cd678, migration9eed68e3. No accepted display/schema/pure files edited. Root owns full cross-task preservation proof and acceptance.

Final compatibility82664/7cb993 output:112passed,1existingwarning71.47s; terminal0b5095 exit0. All handles listed above are terminal; none remain live. No further source/test edits planned until review. Only remaining gate failure is the independently confirmed inherited dependency-direction violation, explicitly retained.
