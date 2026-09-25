# Managed restore continuity implementation report

Status: PARTIAL (all runtime handed back to ROOT; no missing user context).

The command/result entries below are concise recorded summaries of the actual
tool results, not verbatim raw tool-output transcripts.

## Actual checkpoints

- Baseline command, before new implementation imports:
  `env TMPDIR=/private/tmp .venv/bin/python -m pytest -q -p no:cacheprovider tests/integration/data_lifecycle/test_restore_ownership_projection.py::test_managed_restore_requires_permanent_external_exclusion --tb=short`
  Result: exit 1, `1 failed, 1 warning in 1.01s`; failure was `PermissionError: ownership_closure_unconfirmed` at `OwnershipStore.require_fenced()`.
- After connected production wiring, the same baseline file-only test failed at the intended migrated-schema boundary with `PermissionError: ownership_legacy_schema_invalid`; it is not the final acceptance fixture.
- Existing file-mechanics compatibility command:
  `env TMPDIR=/private/tmp .venv/bin/python -m pytest -q -p no:cacheprovider tests/integration/data_lifecycle/test_backup_restore.py --tb=short`
  Result: exit 0, `18 passed, 1 warning in 2.38s`.
- Connected managed test command (temporary four-test implementation): exit 0, `4 passed, 1 warning in 2.98s`.
- Exact production-container path test: exit 0, `1 passed, 1 warning in 0.82s`.
- Strict mypy command over the eight production paths: exit 0, `Success: no issues found in 8 source files`; mypy emitted only its existing unused-section note.
- Bounded compatibility command: exit 1, `106 passed, 3 failed, 1 warning in 11.73s`.
  Failed nodes were `test_managed_projection_failure_preserves_completed_restore_and_original_error`, `test_managed_repeated_cancellation_keeps_flock_until_real_projection_terminal`, and `test_domain_services_and_workflows_do_not_import_adapters`. The first two were temporary test re-export omissions (`restore_ownership.restore_requires_reconciliation`, subsequently corrected). The dependency-direction failure reported six dirty-tree violations; the available output identified `apps/core/src/tuntun_core/services/search/two_pass.py: tuntun_core.adapters.sqlcipher.search_status_repository` first, with five additional search imports not retained verbatim here. This is outside the slice.
- Ruff check passed after scoped fixes; scoped format was run on the listed paths. A final post-alias statics rerun was not yet performed.

## Current implementation state

Implemented in the scoped production paths: dependency-neutral restore reconciliation classification; publisher invocation/owned connection; factory publisher/UoW quarantine guards; pre-registered restore holder and managed projection; managed switcher target/fence/cleanup guards; service catalog gate; default production database-path wiring. Existing file-mechanics tests have the module-local projection stub.

The current new acceptance file is intentionally incomplete relative to the brief: it has four managed tests (success, projection error, cancellation, persistent close) but still omits the required actual `closed_restore` SELECT assertion, complete persistent-close assertions, known/malformed legacy cases, public-UoW rejection, transient close, terminal-noncommitted case, and the full native supplemental fault matrix. These must be added before any completion claim.

No commits, Git writes, installs, downloads, network, listeners, native auth, or installed database operations were used. No async process/session/cell handles are live; all observed commands returned synchronously. ALL runtime ownership is handed back to ROOT.

## Completion pass

Status: DONE_WITH_CONCERNS (managed restore acceptance complete; independent search dependency-direction failure remains ROOT-owned).

The inherited 228-line/four-test acceptance file was completed to 1,072 lines and 59 selected cases. The final suite now proves actual `installation_ownership.state='closed_restore'` SQL, all 23 frozen legacy heads, all 13 malformed legacy namespace/schema cases, active/unfailed/completed public-UoW rejection, transient and persistent exact-original close behavior, terminal-but-not-committed denial, and the complete publisher/projection captured/rejected/prebind/observer/snapshot/classifier/cancellation matrix. Global retention assertions are factory-specific. Fixture cleanup runs on the recorded creator worker and leaves sticky production quarantine intact after physical cleanup.

No further production defect was reproduced after the complete acceptance matrix was populated, so no additional production change was made during this completion pass. The previously written eight-path runtime wiring passed every managed test in the exact focused and bounded selections.

Exact commands, exit codes, terminal chunk identifiers, and unaltered command outputs are recorded in `managed-restore-continuity-final-output.json` beside this report. The final focused suite was exit 0 (`59 passed, 1 warning in 16.68s`). Exact Ruff check was exit 0 (`All checks passed!`), exact Ruff format-check was exit 0 (`11 files already formatted`), and strict mypy was exit 0 (`Success: no issues found in 8 source files`).

The final bounded compatibility command was exit 1 with `163 passed, 1 failed, 1 warning in 23.83s`. Its only failure was `tests/contract/test_dependency_direction.py::test_domain_services_and_workflows_do_not_import_adapters`, reporting the known six search-service adapter-import violations. Those search paths are outside this task's owned paths; the contract was not weakened or excluded and no search file was edited. The inherited LangChain warning remains unchanged maintenance noise.

Final SHA-256 hashes:

- `be9a0266f11ca0d2d2b691b1441ecdf44ea47b4eb41c46fc149ff4456d5fd4a4`  `apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py`
- `884d2be9c3630c396f6e3c4d6ba7c124090a688572caeec9a3931e326681449b`  `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py`
- `c4094ec55cc26e7e194ffb0127ea4c8bd46ab039c2f28c5c5bfe176df1efa6b3`  `apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py`
- `f563ef0e0a73c4d7e313e936d3b448f1de0c93af6304ba6b1e49238101890325`  `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py`
- `ffbb517cc0bb543e339aec4d1d4893700096c955a400ad4522c3d0efa060e44b`  `apps/core/src/tuntun_core/services/data_lifecycle/restore_reconciliation.py`
- `3b7be6f273b42829fc8ecc6b0362cbf41290843ff57326c4d7cbb5c2d2bde422`  `apps/core/src/tuntun_core/services/data_lifecycle/backup.py`
- `b1b3d1096d051296e8b8a8398d9d04a201517dc6014641f376dad6e8adb41530`  `apps/core/src/tuntun_core/bootstrap/action_memory.py`
- `bf0a2ff15aec9cdc81286e33748a684d70e7c9a6404543a9092abfc96cf2e9ae`  `apps/core/src/tuntun_core/bootstrap/container.py`
- `aead20397abac34f3215238bf500cbbf3fc9e109bcc3f18c4c8e7e29c1445f18`  `tests/integration/data_lifecycle/test_restore_ownership_projection.py`
- `c4d511b8781eb461f6af9eeaf6a2581541ea420a127752e023b1f6e1ea502e6c`  `tests/integration/data_lifecycle/test_backup_restore.py`
- `a201915889d013e6ed4240aa7432df236256b414cd6e44c9fde95c98c121301c`  `tests/integration/identity/test_production_container_wiring.py`

All commands are terminal and no command/session/cell handles remain live. All managed-restore runtime ownership is explicitly handed back to ROOT. CLI/fresh-Mac/startup/old-release and full owner/Phase-1 qualification remain explicitly outside this acceptance.
