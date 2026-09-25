# Partial release runtime ownership repair

Status: DONE. Source and tests frozen for root review.

## Reviewed defect and bounded repair

Confirmed the Important/P2 finding from `async-task-2-review-v1.md`: `_release_runtime` registered only a completed runtime, while `_build_release_runtime` disposed an engine directly when a later constructor failed. Factory acquisition was therefore outside retained cleanup ownership, and disposal could replace the construction exception.

`_PartialReleaseRuntime` now owns the engine immediately after acquisition and receives the factory immediately after the factory builder returns. It remains in the composition's existing runtime cleanup list until construction succeeds. Successful construction transfers ownership to the full runtime under the existing registration lock. Failed construction rethrows the original exception and leaves cleanup to the composition's existing `close`/`aclose` lifecycle, without running a nested event loop in the synchronous constructor.

Partial cleanup closes a present factory before disposing the engine. It claims closure only after both succeed. Cleanup exceptions annotate the original construction exception, propagate to the existing composition cleanup aggregation, and leave the partial registration retained. Existing terminal composition close semantics remain: a failed close is retained and reported on repeated close, not automatically retried. No factory loop ownership is reset.

## Changed files

- `scripts/release_ceremony_composition.py`
- `tests/integration/storage/test_release_partial_runtime_lifetime.py` (new targeted module; the existing async evidence lifetime test was not edited)
- `.superpowers/sdd/async-partial-runtime-fix-report.md` (this report)

## RED and GREEN evidence

Before modifying production source:

```text
.venv/bin/python -m pytest -q tests/integration/storage/test_release_partial_runtime_lifetime.py
8 failed, 1 warning in 0.54s
```

Six cases failed because no partial runtime was retained; two cleanup failure cases failed because composition cleanup skipped the acquired resource entirely. These were expected assertion failures, not collection or setup errors. Regression cleanup explicitly closed real factory executors even during the failing run.

After repair, the same command returned `8 passed, 1 warning in 0.30s`.

The six construction cases cover key loading before factory acquisition, identity construction after factory acquisition, and action-memory construction after identity construction, each from both synchronous and active-loop callers. They check preserved construction exception identity, retained ownership before close, no premature engine disposal or factory loop binding, successful eventual composition cleanup, factory-before-engine ordering, and executor shutdown. Two more cases inject factory or engine cleanup failure and verify original-error annotation, truthful open state, retained ownership, no premature disposal, and repeated-close failure retention.

Focused composition/evidence regression command:

```text
.venv/bin/python -m pytest -q tests/integration/storage/test_release_partial_runtime_lifetime.py tests/integration/storage/test_release_evidence_async_lifetime.py tests/integration/storage/test_release_mixed_evidence_runtime.py tests/acceptance/test_release_ceremony_family_actions.py tests/release/test_release_ceremony_production.py
46 passed, 1 warning in 6.24s
```

Checks on the changed source and new test:

- `.venv/bin/ruff check scripts/release_ceremony_composition.py tests/integration/storage/test_release_partial_runtime_lifetime.py`: all checks passed.
- `.venv/bin/ruff format --check scripts/release_ceremony_composition.py tests/integration/storage/test_release_partial_runtime_lifetime.py`: two files already formatted, after applying Ruff's single test-format adjustment.
- `.venv/bin/python -m compileall -q scripts/release_ceremony_composition.py tests/integration/storage/test_release_partial_runtime_lifetime.py`: exit 0.
- `git diff --check -- scripts/release_ceremony_composition.py`: exit 0.
- `MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/testing/src:packages/privacy_atomic/src .venv/bin/mypy --strict --follow-imports=silent scripts/release_ceremony_composition.py`: only the three recorded baseline `object` attribute errors (`expires_at`, `candidate_version`, `candidate_commit`) in `_draft_for_request`, now lines 1580, 1582, 1583. No new partial-owner/union diagnostics. Existing unused `LocalAuthentication` configuration note remains.

## Limits and frozen hashes

The new targeted tests use real `AsyncUnitOfWorkFactory` instances and real SQLAlchemy engines associated with empty private temporary SQLite files. They inject synthetic keys/provider and constructor/cleanup failures; they do not open real databases or establish production ceremony readiness. The broader bounded regression set includes existing synthetic SQLCipher tests. The sole pytest warning is the existing `LangChainPendingDeprecationWarning`.

Only the existing `.venv` was used. No installation, network, secrets, Keychain, providers, hardware, git mutation, release, deployment, or activation operations were performed. Root owns the broad final matrix and independent review.

Frozen SHA-256:

```text
d123d249bb0c9b28e1a867b9add099488dd576301e482a07152d0e2ed5cbbc49  scripts/release_ceremony_composition.py
f273a80d5145d323acab0e6134e524b589ee46cbdde512a5b3dc6b8f1b7397ae  tests/integration/storage/test_release_partial_runtime_lifetime.py
```
