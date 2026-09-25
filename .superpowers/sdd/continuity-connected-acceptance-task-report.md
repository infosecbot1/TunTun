# Connected installation continuity acceptance — implementation report

Status: DONE_WITH_CONCERNS; runtime custody returned to ROOT. No process handles
remain live.

## Source scope

- Added `tests/integration/deploy/test_installation_ownership_connected_acceptance.py`
  with the four planned direct, managed, fresh-Mac, and runtime-uninstall nodes.
- Added only the requested marker byte-preservation assertions to the two existing
  test paths. No production, packaging, accepted-report, or ledger source changed.
- The new file received the two ROOT-authorized `fence.reason == "restore"`
  assertions, then permitted mechanical Ruff formatting/import ordering only.

Beforeimages matched before implementation. The exact three-path review delta is
in `continuity-connected-acceptance-task-review.diff`; final hashes are in
`continuity-connected-acceptance-task-final.sha256`.

## Runtime evidence

The four connected nodes each passed individually: 1 passed / 1 warning each.
The passkey preservation node passed. The profile-deletion node failed in the
existing production route-removal path with:

`PermissionError: search_route_cleanup_integrity`

The failure occurs under `subject_revocation.py` → `route_authorization.py`
(`_require_unowned_route_removal_preflight`), before the new marker assertions.
Per plan, this is a ROOT-scoped production diagnostic; this task did not weaken
the test or edit production.

The exact six-node gate therefore reported 5 passed, 1 failed, 1 warning. The
unchanged package/head source assertions reported 2 passed, 1 warning. Static
checks initially reported the new file's import/layout issues; permitted
mechanical formatting and import ordering were applied, after which the exact
three-path Ruff check passed and format check reported 3 files already formatted.

## Terminal evidence fidelity

`continuity-connected-acceptance-task-terminal.json` records the bounded commands
and returned result fields. Several output strings were transcribed from the
displayed tool results rather than captured into a programmatic raw-object store;
where warning text or traceback whitespace may differ, treat those strings as
normalized observations, not verbatim raw output. The displayed results above are
the source of truth for pass/fail counts and exit codes.

No external network, listener, browser, SSH/VPN, native authentication, installed
home, Keychain, real credential, package/install, Git write, or dependency-sync
operation was performed.
