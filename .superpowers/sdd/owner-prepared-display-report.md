# Prepared-display adapter report

## Status

Implemented the accepted C12 prepared-display encryption adapter without wiring it into a
workflow. Changes are limited to the new adapter and unit test plus the required
`RecordContext` extension in `crypto.py`.

The adapter:

- derives a purpose-separated AES-GCM root and derived key ID with HKDF-SHA-256;
- fixes household scope at construction and binds prepared-mutation, proposal, and admin-session
  UUIDs in the dedicated `prepared_mutations` / `prepared-mutation-display` AAD context;
- emits and validates the existing 24-byte concatenated nonce / 48-byte wrapped-DEK envelope;
- rejects malformed envelopes before decryption and maps malformed/tampered opens to the
  content-free `PermissionError("prepared_mutation_display_invalid")`;
- enforces nonempty display text capped at 256 Unicode scalar values and 1024 UTF-8 bytes,
  rejecting control characters and invalid Unicode.

## RED evidence

Command:

```text
.venv/bin/python -m pytest tests/unit/api/test_prepared_display_crypto.py -vv
```

Observed before production implementation:

```text
collected 0 items / 1 error
E   ModuleNotFoundError: No module named 'tuntun_core.adapters.sqlcipher.prepared_display_crypto'
ERROR tests/unit/api/test_prepared_display_crypto.py
```

This was the expected missing-adapter failure.

## GREEN and regression evidence

Focused adapter run after implementation and correction of a test-only Unicode fixture typo:

```text
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q tests/unit/api/test_prepared_display_crypto.py
.....................................                                    [100%]
37 passed, 1 warning in 0.18s
```

Fresh final adapter plus existing record/action crypto regressions:

```text
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONWARNINGS=ignore .venv/bin/python -m pytest -q \
  tests/unit/api/test_prepared_display_crypto.py \
  tests/security/test_record_crypto.py \
  tests/security/test_action_proposal_crypto.py
........................................................................ [ 97%]
..                                                                       [100%]
74 passed, 1 warning in 2.28s
```

Static verification:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/crypto.py \
  apps/core/src/tuntun_core/adapters/sqlcipher/prepared_display_crypto.py \
  tests/unit/api/test_prepared_display_crypto.py
All checks passed!

.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/crypto.py \
  apps/core/src/tuntun_core/adapters/sqlcipher/prepared_display_crypto.py \
  tests/unit/api/test_prepared_display_crypto.py
3 files already formatted

.venv/bin/mypy --strict apps/core/src/tuntun_core/adapters/sqlcipher/crypto.py \
  apps/core/src/tuntun_core/adapters/sqlcipher/prepared_display_crypto.py
Success: no issues found in 2 source files

git diff --check
# exit 0, no output
```

## Concerns

- Pytest reports one pre-existing `LangChainPendingDeprecationWarning` from
  `langgraph.checkpoint.base`; the selected tests pass and the warning is unrelated to these
  edits.
- Other dirty files were already present and changed concurrently. They were not edited as part
  of this owner task.
- No commit or staging operation was performed, and no hardware, Keychain, or network access was
  used.
