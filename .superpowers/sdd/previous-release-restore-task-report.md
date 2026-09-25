# Previous-release rollback implementation handoff

Status: implementation and finite offline checks complete; pending ROOT independent
review and rerun. All three source/test paths are frozen. ALL runtime custody is
returned to ROOT; every owned execution handle is terminal. No commit or release
acceptance is claimed.

## Exact scope

Only these existing files changed relative to the SHA-matched beforeimages:

- `apps/core/src/tuntun_core/deploy/lifecycle.py`
- `tests/integration/deploy/test_core_macos_lifecycle.py`
- `tests/integration/deploy/test_installation_ownership_lifecycle.py`

Added this report and `previous-release-restore-task-terminal.json`. Beforeimages
and their existing manifest were read and preserved. The accepted install recovery
helper/intents, any-success/latest-status helpers, ownership store, original-native
machinery, direct restore helper, migrations, and CLI restore were not edited.
Existing installation tests retain their bodies unchanged.

## Implemented behavior

Old-mode recovery now publishes the permanent rollback fence before link/restore
effects and revalidates the exact recorded previous link, permanent fence, packaged
database head, and parent-owned SQL closure before storage/start/protocol/completion
admission. Historical journals do not need new planned entries to receive these
checks. Failed gates retain safe cleanup and the original lifecycle error.

The production restore method fences and returns immediately after successful
child completion. The controller durably saves `database:restore=True` before any
fallible post-child check. Any historical success prevents child replay; later
False entries describe current validity and can return to True after revalidation.
The final gate invalidates dependent statuses even after their prior effects.

The production verifier invokes the current previous release's
`storage verify-migration-graph --database-state --json`, verifies fence continuity,
reads the synthetic-key-substitutable local key, and calls the accepted synchronous
SQL closure wrapper with no-op publication and the first fence operation ID. No
flock spans a launcher call. Old known schema stays old; current schema projects
`closed_restore`. Existing fence bytes, reason, and first operation ID are preserved.

ROOT identified eager required-verifier lookup during source review. Public
resume/immediate regression tests demonstrated that this bypassed cleanup; both
callers now defer lookup inside the storage gate. This is required lookup with
failure, never an optional success fallback. Install dispatch does not consult it.

The guarantee remains limited to journal-acknowledged child completion. No receipt
protocol or started-but-unacknowledged refusal policy was introduced; the existing
child-success/pre-journal-crash window remains outside this increment.

## Source audit before runtime

New controller tests use temporary release/journal/backup paths, real ownership
store fencing, and FakeOps event methods. The ordering observers delegate to real
link publication/fencing/journal persistence. No executable fixture is launched.

Production cases use `issued_install` with its fixed NOW/FrozenSealClock, synthetic
signer/authority and Keychain substitutions. Both production launcher seams are
intercepted: the old launcher permits exactly restore and packaged graph commands;
the candidate launcher raises if invoked. Each intercepted command acquires the
real temporary OwnershipStore lock, proving no parent flock spans the boundary.

Fixture Alembic setup targets only the resolved temporary layout database, with
`KEY=bytes(range(32))`, and explicitly chooses old `0023_search_status_lifecycle` or
head. The previous release's temporary graph is copied from the matching packaged
history; verification uses the real migration-state checker against that head.
All direct SQL handles close in finally blocks; migration fixture engine disposal
was source-checked. The accepted closure helper owns its factory/engine cleanup,
and success tests assert no retained publisher leases. Injected closure failure
occurs before any resource creation and requires no quarantine/reset authority.

No real launcher, launchctl, network, listeners, browser, native auth, Keychain,
installed database, clock/settings query, providers, devices, VPN, dependency
installation, Git write, additional agent, or worktree setup was performed.

## Actual verification

Complete unaltered tool response objects and exact commands are preserved in
`previous-release-restore-task-terminal.json`; outputs were captured directly from
the execution tools, including all yielded chunks and terminal results.

- Initial behavioral RED: ordering test through public RecoveryCoordinator,
  upgrade and repair both fail (2 failed; session 74624, terminal bb57d8).
- Same-node GREEN: 2 passed (session 6084, terminal f3df6d).
- Initial bounded ownership matrix: 31 passed (50430, 3efe16).
- Public missing-verifier RED: resume and immediate rollback both expose the eager
  AttributeError (2 failed; 63972, d7136c).
- Same-node missing-verifier GREEN: 2 passed (36234, 49588c).
- Final exact ownership selection: 35 passed, 41 deselected (53383, dff1cb),
  including 30 previous-release cases and five unchanged install compatibility
  cases. Earlier full selection also passed 35 (54678, b42929).
- Exact seven core lifecycle selections: 7 passed, 86 deselected (40487, a53875).
- Ruff check, three paths: passed (f45051). One earlier SIM102 finding in the new
  status-list test helper was corrected by combining equivalent conditions; the
  ownership selection was rerun after this final test-only edit.
- Ruff format-check, three paths: passed (4d48df).
- Strict mypy, lifecycle.py only, repository MYPYPATH, no incremental/cache:
  passed (63361, 57b673).
- Exact-path `git diff --check` returned success; source beforeimage deltas were
  read to confirm protected bodies unchanged.

The final acceptance selection total is 42 passing cases. Repeated RED/GREEN and
intermediate runs are evidence, not additional coverage counts. Each pytest command
reported the inherited LangChainPendingDeprecationWarning. Mypy reported the
inherited unused LocalAuthentication configuration note.

## Frozen SHA-256

```text
a636933548d506c62d7804e9bbb4cdf59bc5248cb4755d41e8badfbce7868e04  apps/core/src/tuntun_core/deploy/lifecycle.py
3360148f682cc348155d4c9c377d811026818a6b5b698086896712878dccbfce  tests/integration/deploy/test_core_macos_lifecycle.py
e6d1a5e4429bb476986777698fe2b9222590c7b557c727c41052404bd2f62720  tests/integration/deploy/test_installation_ownership_lifecycle.py
```

Hashes are the actual terminal output 085aa5. All process handles, including initial
failed checks, were polled to terminal: 74624, 6084, 50430, 63972, 36234, 54678,
40487, 31113, 18449, 63361, 53383. No live subprocess/session, held ownership lock,
retained native resource, or ongoing worker-owned runtime remains. Fixture files
are temporary pytest resources; no material user data was deleted.

ROOT now owns ALL runtime for independent source review and the plan's finite rerun.
