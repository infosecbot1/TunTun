# C07 Backup Format TDD Report

## RED

- Command:
  `PYTHONPATH=apps/core/src:packages/contracts/src:packages/testing/src:apps/edge/src /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-integration/.venv/bin/pytest tests/unit/data_lifecycle/test_backup_format.py tests/property/test_backup_parser_fuzz.py -q`
- Result: expected collection failure before production code:
  `ModuleNotFoundError: No module named 'tuntun_core.services.data_lifecycle'`.

## GREEN

- Focused tests:
  `PYTHONPATH=apps/core/src:packages/contracts/src:packages/testing/src:apps/edge/src /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-integration/.venv/bin/pytest tests/unit/data_lifecycle/test_backup_format.py tests/property/test_backup_parser_fuzz.py -q`
  passed with `29 passed, 1 warning`.
- Ruff:
  `PYTHONPATH=apps/core/src:packages/contracts/src:packages/testing/src:apps/edge/src /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-integration/.venv/bin/ruff check apps/core/src/tuntun_core/services/data_lifecycle/backup_format.py tests/unit/data_lifecycle/test_backup_format.py tests/property/test_backup_parser_fuzz.py`
  passed with `All checks passed!`.
- Mypy:
  `PYTHONPATH=apps/core/src:packages/contracts/src:packages/testing/src:apps/edge/src /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-integration/.venv/bin/mypy apps/core/src`
  passed with `Success: no issues found in 171 source files`.
- Diff check: `git diff --check` passed.

## Review-fix RED

- Command:
  `PYTHONPATH=apps/core/src:packages/contracts/src:packages/testing/src:apps/edge/src /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-integration/.venv/bin/pytest tests/unit/data_lifecycle/test_backup_format.py tests/property/test_backup_parser_fuzz.py -q`
- Result: expected failures before the review-fix implementation:
  `8 failed, 28 passed, 1 warning`.
- Reproduced failures covered:
  same-inode temp mutation published without a final fd digest check; tampered unselected slot reached chunk auth/temp creation instead of header authentication; non-C07 `chunk_bytes=9` was accepted; malformed/all-zero X25519 exchange errors escaped as raw `ValueError`; and authenticated hostile manifests using the new header-auth shape failed against the old parser.

## Late-review RED

- Command against throwaway `923788b` archive copy:
  `PYTHONPATH=apps/core/src:packages/contracts/src:packages/testing/src:apps/edge/src /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-integration/.venv/bin/pytest tests/unit/data_lifecycle/test_backup_format.py::test_writer_detects_source_mutation_during_encryption_and_cleans_archive_parent tests/unit/data_lifecycle/test_backup_format.py::test_writer_fsyncs_archive_parent_after_success tests/unit/data_lifecycle/test_backup_format.py::test_restore_fsyncs_quarantine_after_temp_cleanup_and_preserves_primary_error tests/unit/data_lifecycle/test_backup_format.py::test_canonical_key_collision_is_normalized_to_backup_format_error -q`
- Result: expected failures before the late-review implementation:
  `4 failed, 1 warning`.
- Reproduced failures covered:
  writer accepted source mutation between scan and encryption; writer did not fsync the archive parent after success; restore cleanup did not fsync the quarantine dir after unlink and therefore could not prove primary-error preservation; `_canonical()` leaked canonical key-collision `ValueError`.

## Review-fix GREEN

- Focused tests:
  `PYTHONPATH=apps/core/src:packages/contracts/src:packages/testing/src:apps/edge/src /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-integration/.venv/bin/pytest tests/unit/data_lifecycle/test_backup_format.py tests/property/test_backup_parser_fuzz.py -q`
  passed with `41 passed, 1 warning`.
- Ruff:
  `PYTHONPATH=apps/core/src:packages/contracts/src:packages/testing/src:apps/edge/src /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-integration/.venv/bin/ruff check apps/core/src/tuntun_core/services/data_lifecycle/backup_format.py tests/unit/data_lifecycle/test_backup_format.py tests/property/test_backup_parser_fuzz.py`
  passed with `All checks passed!`.
- Mypy:
  `PYTHONPATH=apps/core/src:packages/contracts/src:packages/testing/src:apps/edge/src /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-integration/.venv/bin/mypy apps/core/src`
  passed with `Success: no issues found in 171 source files`.
- Diff check: `git diff --check` passed.
