# Budget shell test draft — root handoff

2026-09-23. Source-only preparation is released to the existing budget writer,
`/root/search_status_budget_writer_execution`. This is not test acceptance.

Root read the complete report (f30da4) and all 620 source lines (be1fcb,
ca518c), then verified all three hashes (4ac5b1):

- `tests/integration/search/test_search_status_budget_shell.py`:
  `376765baf2e1bbe7299d6d65a97e4066323806548f9b0064f03cbe6ebff49154`.
- `search-status-budget-shell-tests-preparation-report.md`:
  `481681c1f0d9fc1a4afb537758538c1a11eba5eca3c332a95e70ce9a63fb8dad`.
- `search-status-budget-shell-tests-preparation-full.patch`:
  `c0d6ff99279dc064225f0cfb25da8a03f4330ccba7ca7603209a52e33b083000`.

Eight functions / 31 source-counted cases remain UNEXECUTED at handoff. Capture
the exact draft before modifications. Writer now exclusively owns this file,
may resolve actual fixture/API wiring, and must obtain genuine runtime evidence
without weakening the contract. Distinguish prerequisite/fixture failures from
behavioral REDs. Include this file in final targeted/full gates, statics, frozen
manifest, full-context delta and independent review. Preserve source-only draft
artifacts; do not describe draft counts as executed results.

Root review found deterministic worker barriers released in finally; genuine
original-task close recovery; no positive fabricated source/outcome/cleanup;
and actual cleanup-task waiting after body suspension/quiescence. Runtime must
still establish termination, including assertion-failure teardown. A wait timeout
is a test failure, never terminal proof or permission to restart/kill a worker.

The report's native-note limitation is retained explicitly. Shell-added notes
are opaque, but unchanged UnitOfWork._record_cleanup_failure includes exception
text. These tests do not establish sanitization of inherited native notes, and
this handoff does not waive any broader safe-note requirement. Original UoW
source remains outside this writer's scope; root will adjudicate separately.

Python/SQL ownership remains solely with the budget writer. Continue its exact
live handle before another runtime command. Root and route preparer remain
source-only. The future route draft is not released for import or collection.
All existing Git/external/install/credential/robot/cleanup/policy holds persist.
