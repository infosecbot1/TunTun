# Owner approval reader — full Task6 implementation release

2026-09-22. RELEASED for child_memory_event_writer only. This supersedes the
authoring-only and narrow fixture-only restrictions for the exact paths below.
Root has no live handles and hands this author the sole Python/SQL execution lane.

Read owner-approval-reader-implementation-brief.md first, SHA790931b7: it is the
complete requirements and exact interfaces/algorithm/matrix/gates. Its app-composition
preflight disposition is binding. Full Tasks1–5, child/direct and closure dependencies
are now accepted source/offline and frozen. Read owner-approval-memory-closure-root-final.md.
Do not reimplement those accepted components or widen body/authority access.

## Exact ownership and preserved inputs

Writable new3:
- apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_views.py
- tests/integration/storage/test_owner_approval_views.py
- tests/integration/test_owner_approval_http.py

Writable existing8:
- apps/core/src/tuntun_core/bootstrap/owner_read_views.py
- apps/core/src/tuntun_core/bootstrap/owner_mutations.py
- tests/unit/api/test_owner_read_composition.py
- tests/integration/storage/test_owner_read_runtime.py
- tests/integration/test_owner_overview_http.py
- tests/integration/test_owner_offline_http.py
- tests/integration/test_owner_privacy_http.py
- tests/integration/test_owner_reachy_access_http.py

Read/run only twelfth audit path:
- tests/integration/api/test_owner_app_composition.py

All existing9 exact beforecopies are under owner-approval-reader-before and its
SHA manifest, verified94627e/c9f624. Preserve the read/run-only app-composition hash
b72f5078; its fake ports require no production migration. Actual runtime has no
staged approval, so add healthy empty approval behavior and concrete binding there,
while preserving unrelated corrupt FACE consent/Overview503 cases.

Initial new-test baseline is storagebcc6f428 and HTTP931f77a6. V3 immutable copies,
v2-to-v3 packet6fb80e98 and HTTPfixturefix3de17c78 retain all prior review inputs.
Six v2 findings are resolved in v3 review6f4e1983 (root387e67). The sole additional
HTTP principal-call defect is fixed and independently Approvedac3987f5 with no
C/I/M. Authoring review is not runtime matrix acceptance.

## TDD and implementation order

The genuine connected first RED is now observed by author287366 and independently
by root41116->530f1b: 503 owner_read_unavailable at the expected200 assertion,
not import/setup failure. Root's earlier69087->ff855d and author088ebb were fixture
errors and do not count as reader RED. Do not redo the completed first RED.

1. Add and run actual constructor/composition REDs before source wiring: required
   history-key argument, exact installed object identity, constructor dependency
   capture and the three remaining unavailable ports. Keep correct inputs valid;
   distinguish missing feature from import/fixture errors.
2. Implement the concrete rollback-only reader and required two bootstrap bindings,
   plus the four direct caller keyword migrations. Green the same signed empty
   source node through genuine owner admission and two-stage verified source reads;
   do not introduce a constant-empty success or no-op production dependency.
3. Run named storage/HTTP cases and complete the entire brief algorithm and matrix.
   The authored tests are a specification, not infallible fixtures: trace concrete
   failures before correcting a fixture, report the cause, and preserve its intended
   discriminating assertion. No fabricated producer success evidence, schema bypass,
   suppressed cleanup error, timeout relaxation or auth weakening.
4. Keep full-set pending/consent publication deadlines, actual worker exit, immutable
   context/filter snapshots and real sole-owner checks. No private-body load for GET;
   hint is non-authorizing, and real memory resolver remains full authority boundary.
5. Final gate is the literal nine-module command in the brief; exact12 Ruff/format
   and strict3production modules. Record literal commands, full terminal results,
   warnings, final12hashes and complete caller inventory in the existing report.
   Keep every actual process handle until terminal; no source/test edits during a
   consuming command. Root will review the before-relative delta and run a fresh
   covering gate before acceptance.

No additional production/test path is released. Report a concrete need before
touching one. Ordinary internal implementation choices remain delegated; no major
new design is authorized by this note. Small faithful fixture corrections are in scope.

No Git writes/stage/commit/merge/push/PR/worktree/cleanup, installation/download,
network/browser/listener/SSH/VPN/Reachy/provider/native capture/real installed DB/
Keychain/credentials/commissioning. Existing venv/Node and private synthetic SQLCipher
test keys only. apply_patch for edits. Other agents do not execute/import or modify
this graph while you own it. Full Phase1 goal stays active.
