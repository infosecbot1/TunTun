# Restore target binding task report

Scope was limited to the two owned paths:

- `apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py`
- `tests/integration/data_lifecycle/test_restore_target_binding.py`

The saved production beforeimage SHA-256 was
`138f09db0f9bd91f88c9fbdf1c20ff5524f31b471464bf23eb1f65b0959acd8f`, and it
matched the production file before editing. The new test path was absent before
the edit. No beforeimage was overwritten.

Implementation delta:

- Added imports for `QualifiedSQLCipherConnection`, `UnitOfWork`, and
  `absolute_lexical_path`.
- Added private `_require_restore_database_in_tx`, which validates the exact
  captured native/wrapper/guard, revalidates storage, checks `PRAGMA
  database_list`, and raises `restore_projection_database_mismatch` for a
  requested/actual target mismatch.
- Added mandatory private
  `_project_restore_closure_for_database` wrapper around the existing closure
  projection.
- Normalized `database` only after the existing factory-quarantine guard and
  replaced only the original projection `run_sync` callback.
- Added the prescribed synthetic two-database `wrong`, `switch`, and `matching`
  regression test. No public signature, lifecycle, classifier, cleanup,
  publication, or quarantine contract changed.

Historical v1 before/after file evidence (superseded by I1 final hashes below):

| file | before | after |
| --- | --- | --- |
| `apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py` | `6470ad68414920a3311581922ca489e1338f7986565784170108c997f95bd21e` (I1 before) | `bb2fee5fb294d48b03e4e0395de015f11efcb650dee48ee1e950848989426d97` |
| `tests/integration/data_lifecycle/test_restore_target_binding.py` | `3bd93487f64355b3edff4839167aeeaf3b5204057e48db9d5a4b43cb47ef46b5` (I1 before) | `565889a9c12981e3435decb7df4a339f6b537f88729680be84284fe6d5ab44c1` |

The exact production delta is the unified diff from the saved beforeimage to
the final source. The test delta is the complete new file from the absent marker
(156 lines at v1; 250 lines after the I1 regression). The v1 working-tree status
for the owned source paths showed
only those two untracked task files; no other task source path was edited.

Historical v1 verification summary (all executable gates used the plan's exact bounded
180-second owned-child process-group wrapper; all children exited and were
reaped):

- RED wrong-target node: exit 1 for the expected assertion only; baseline
  returned `publication-receipt`, left requested A `unavailable`, and closed B
  as `closed_restore`.
- GREEN exact RED node: 1 passed.
- New regression matrix: 3 passed (`wrong`, `switch`, `matching`).
- Managed compatibility selection: 27 passed.
- Direct compatibility selection: 3 passed.
- Fresh-Mac compatibility selection: 7 passed.
- Ruff check: `All checks passed!`.
- Ruff format check: `2 files already formatted`.
- Strict mypy: `Success: no issues found in 1 source file` (with the existing
  pyproject unused-section note).

Pytest emitted the pre-existing LangChain pending-deprecation warning in each
process; it did not affect any result. The original v1 terminal artifact is
historical normalized evidence; it is not claimed to contain complete raw
response objects. Exact I1 response objects are in
`.superpowers/sdd/restore-target-binding-i1-terminal.json`.

## I1 correction

Final production SHA-256:
`bb2fee5fb294d48b03e4e0395de015f11efcb650dee48ee1e950848989426d97`.
Final test SHA-256:
`565889a9c12981e3435decb7df4a339f6b537f88729680be84284fe6d5ab44c1`.

The I1 before-fix hashes were frozen in
`.superpowers/sdd/restore-target-binding-i1-before.sha256`. RED against the
outside-`try` implementation produced the expected two cleanup failures. After
moving only normalization to the first line inside the existing `try`, the
focused cases passed 2/2, the new five-case matrix passed 5/5, the exact
managed/direct/fresh compatibility selections passed 27/3/7, Ruff check and
format passed, and strict mypy passed. Exact serialized I1 command responses
are in `.superpowers/sdd/restore-target-binding-i1-terminal.json`.

Evidence integrity: every v1 entry in the historical terminal JSON is labeled
as normalized evidence, not a complete raw response object. The standalone
mypy response object/chunk identifier was not retained there, and some
inherited pytest warning blocks were abbreviated; no `write_stdin` handle
existed. No installed/live/full-project/acceptance claim is made. Independent review and
ROOT's finite rerun remain required. Runtime custody is returned with no active
terminal handles, no owned child processes, and no held fixture locks.
