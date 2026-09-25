# Direct storage restore continuity task report

Date: 2026-09-24

Status: implementation and bounded offline verification complete; ROOT acceptance is
still required. This report covers only synchronous `tuntunctl storage restore`
continuity. It does not claim lifecycle rollback, old-release rollback, fresh-Mac
continuity, whole-installation continuity, installed readiness, or Phase 1
completion.

## Prerequisite and TDD record

- Confirmed ROOT's managed prerequisite acceptance in
  `managed-search-root-acceptance.md` before editing an owned path.
- Confirmed all four saved beforeimages matched their recorded SHA-256 values and
  that the new direct suite was absent.
- Established the required behavioral RED through the existing Typer CLI before
  production edits. The CLI returned zero and restored the temporary database, then
  the assertion failed at `OwnershipStore.require_fenced()` with exact
  `PermissionError: ownership_closure_unconfirmed` (`82f6bb`: 1 failed, 1 warning).
- After the bounded production implementation, the same single node passed
  (`cbd741`: 1 passed, 1 warning).
- Exact command strings and actual captured tool outputs are preserved in
  `direct-restore-continuity-task-terminal.json`.

## Implemented scope

Production:

- `restore_ownership.py` preserves the accepted PEP 695 generic, three diagnostic
  guards, `_preserve`, native/UoW cleanup and managed behavior. Its managed helper
  changes are the approved optional `finish_scope` validation/callback and the new
  synchronous `restore_with_sql_closure` composition boundary. Constructor failure
  disposes the created engine before any holder/fence exists and retains the
  constructor exception as primary.
- `probe.py` now probes through the accepted short `owned_connection(path=..., key=...)`
  scope, retaining failed exact natives under the accepted policy.
- `storage_probe.py` retains the public restore function, moves its existing file
  mechanics body to `_restore_verified_sqlcipher_backup_locked`, runs that body on
  the one-operation factory publisher worker, and makes
  `publisher_cleanup_pending()` the first statement of its exception branch. The
  outer `finally` still performs descriptor cleanup; pending-native pathname cleanup
  is suppressed.

Tests:

- Added the seven-function/eight-case real direct continuity matrix covering CLI
  success, projection failure, source/staging native close failure, standalone
  probe retention and creator-thread cleanup, cleanup error precedence,
  constructor failure, and existing-event-loop rejection.
- Added one explicit `file_only_restore_scope` fixture and requested it in exactly
  the eleven existing byte-oriented `test_storage_restore_*` signatures. Their
  bodies are unchanged and the fixture is neither module-wide nor autouse.

## Fresh final bounded gates

- Direct real suite: 8 passed, 1 inherited LangGraph warning (`76329f`).
- Exact installed-storage `-k 'storage_restore'` selection: 11 passed, 3 deselected,
  1 inherited warning (`ae88dc`). The help subprocess did not run.
- Exact probe/native lifetime nodes: 3 passed, 1 inherited warning (`6ec811`).
- Exact managed default-caller compatibility nodes: 4 passed, 1 inherited warning
  (`1e90f3`).
- Ruff check on the exact five paths: pass (`8ed3a1`).
- Ruff format check on the exact five paths: 5 already formatted (`a46ae3`).
- Strict mypy on the exact three production sources with `--no-incremental` and
  `--cache-dir=/dev/null`: success, no issues in 3 files; inherited unused
  `LocalAuthentication` configuration note (`e19b5e`).

The first Ruff check exposed only three local style findings in the plan-provided
code: constructor-primary `B904`, import grouping and nested contexts. They were
repaired mechanically within owned paths, after which the complete behavioral and
static gates above were rerun fresh.

## Final SHA-256 manifest

```text
138f09db0f9bd91f88c9fbdf1c20ff5524f31b471464bf23eb1f65b0959acd8f  apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py
3a14b53a766d9a14457d3ed884d16146f683f92fd23e52bc93a0de74d44b55d7  apps/core/src/tuntun_core/adapters/sqlcipher/probe.py
e1ee0584a618b628bb12b6400a718c0cef5b7b5b919c13a614e87af5958a01f7  apps/core/src/tuntun_core/cli/commands/storage_probe.py
9507d8a5bb4836b8ac1ce160093e6c988f286f148d76f29550533141195571ec  tests/integration/cli/test_direct_restore_continuity.py
5eca35108d4194edc82943759ba3005682b1915397160c2af2108afd681925d5  tests/integration/cli/test_installed_storage_cli.py
57e3a340abb2af1605692e5ad2afc1544a8ba40a606b72430bd02810aa21a890  .superpowers/sdd/direct-restore-continuity-task-terminal.json
```

## Final audit and holds

- Beforeimage diffs show changes only in the three selected production paths and
  existing selected test path, plus the required new direct test, report and raw
  evidence artifact.
- Callback order is projection terminal acknowledgement, direct factory close,
  engine dispose, ownership-context exit, failure classification, then holder/state
  retirement.
- Source and staging probes execute inside the issued publisher scope on one factory
  worker. Exact close failure is retried three times and retained without resetting
  quarantine or deleting retained records.
- Shared managed callers omit `finish_scope` and retain their accepted long-lived
  factory behavior.
- No lifecycle, backup CLI, managed switcher, ownership store, startup, migration,
  producer, credential, install-failure, old-rollback or fresh-Mac path was edited.
- No Git write/read command, commit, staging, install, download, network, listener,
  browser, SSH, VPN, robot, provider, native authentication, Keychain, real
  credential/database, clock or settings operation was performed.
- All commands and tool handles are terminal. There is no blocker. Runtime custody
  is ready for explicit handback to ROOT for independent rerun and review.
