# Startup ownership continuity — implementation report

Status: worker implementation and finite verification complete. This report covers
only the seven-path startup ownership task. It does not claim full Phase 1, installed
readiness, setup capability, home play, or whole-project acceptance.

## Result

- Added the target-bound `InstallationOwnershipReconciler` using the shared exact
  `AsyncUnitOfWorkFactory` under the retained installation lease.
- Initial classification is terminal before any positive authority observation.
  Exact-positive validation uses a second target-checked original. Durable negative
  fencing bridges inspection to the accepted restore projection helper.
- Added the shared locked-record verifier and guarded the retained-lease diagnostic
  so hostile `__notes__` cannot replace the exact primary.
- Added the neutral optional service hook after restore/stager rollback and before
  deletion/result cleanup, and mandatory production composition with the configured
  database path and shared factory.
- Added the complete temporary real-SQLCipher/synthetic-authority decision, target,
  lifetime, cleanup, cancellation, and construction-only wiring matrix.

## TDD evidence

- Hostile-notes exact node RED: exit 1, `TypeError: Cannot add note: __notes__ is
  not a list`, replacing the original `KeyboardInterrupt` as expected.
- Guarded diagnostic GREEN: exact True node 1 passed; both parameter cases 2 passed.
- First startup API seam RED: exit 4, missing `ownership_reconciliation` module at
  collection. This is recorded only as API-seam evidence, not behavioral proof.
- First behavioral startup gate after adapter/hook: 7 passed.
- Lease-exit earlier plain-`with lease` RED: 1 failed/1 passed; the True case exposed
  the distinct delegated cleanup exception instead of the decision primary.
- Restored outer guard GREEN: 2 passed.

Exact commands and unaltered returned `exec_command`/`write_stdin` objects are in
`startup-ownership-continuity-task-terminal.json`. The only yielded session was
54731; its second raw response records exit 0. No session or child group remains live.

## Final finite gates

- Full new startup file: 62 passed, 1 inherited LangChain warning, 28.82s (final).
- Construction-only production wiring plus dependency contract: 3 passed.
- Public positive-ready/native compatibility selection: 5 passed.
- Accepted target-binding/restore/fresh-Mac compatibility selection: 9 passed.
- Ruff check on exact seven paths: `All checks passed!`.
- Ruff format check on exact seven paths: `7 files already formatted`.
- Strict mypy on four production paths: `Success: no issues found in 4 source files`.

An earlier full-file diagnostic completed with 56 passed/6 failed. All six were
fixture expectation/accounting issues: SQLAlchemy-wrapped wrong-key error, concrete
Pydantic/OSError unsafe-store errors, and one pool cleanup native-close attempt in
addition to the adapter's three `aclose` calls. Corrections are at the current test
file lines 846, 898, and 1210-1310. The targeted rerun passed 8 cases, followed by
the two clean 62-case full-file runs. No production policy changed for those fixes.

## Coverage and cleanup notes

- Terminal SQL precedence includes all three causes with absent/corrupt positive
  files and explicit zero authority observations.
- Positive preservation proves the first original terminal and writer lock free
  before authority while the installation lease remains held; the second original
  is terminal before eligibility is preserved.
- Existing fences, unavailable/known-old SQL, incomplete/foreign/malformed signed
  records, foreign target/key/account/home, epoch/genesis mismatch, SQL scope/history,
  authority exception/cancellation, malformed current/legacy SQL, unsafe stores,
  missing/wrong-key databases, wrong/switching actual targets, second-stage terminal
  SQL, and non-PermissionError positive validation are covered.
- Hook ordering covers rollback → stager cleanup → ownership → deletion → result,
  exact error/cancellation propagation, and omitted capability-neutral behavior.
- Lifetime coverage includes transient close at both inspection stages, persistent
  native close with quarantine-validator failure, post-unlock release failure,
  delegated lease-exit failure, prebind unknown native, and repeated task cancellation.
- Retained fixtures resolve the lease from the registration observer even after an
  earlier assertion failure. They restore only the injected fault, physically clean
  the independently recorded exact original/native on its owned worker where needed,
  dispose there, shut down its executor only after physical cleanup, and release the
  real retained store context. They do not reset factory denial, quarantine state,
  native terminal capture, or registry membership.
- Construction wiring creates no ownership SQL/authority access and does not invoke
  startup, providers, Reachy, presence, or native authentication.

## Frozen artifacts

- `startup-ownership-continuity-task-review.diff`: exact seven-path delta against
  the five SHA-verified dispatch beforeimages plus `/dev/null` for both new paths.
- `startup-ownership-continuity-task-final.sha256`: final hashes for all seven paths.
- `startup-ownership-continuity-task-terminal.json`: exact commands and raw tool
  response objects, including the final yielded session and terminal response.

Final hashes:

```text
3296d5614e1c4bad48a8f5d159aaf028075f6cba9a4ef1952c05d20eabb8779c  apps/core/src/tuntun_core/adapters/sqlcipher/ownership_reconciliation.py
4c2da77602c84f99d1f03b304cc6d780628c18ddfdfe3531ab83ccfc100d3817  apps/core/src/tuntun_core/deploy/installation_ownership.py
bcb1d86f597650d426e16c3b8516261f6bf8e004be07c1f7232e42f7ab03c0a6  apps/core/src/tuntun_core/services/data_lifecycle/recovery.py
783837597b5a6dd098a1b9fdf8d71c68d0bffa5ed51d2bdd502d4a195dd4f677  apps/core/src/tuntun_core/bootstrap/container.py
8c6d35fd3ec5b3604cabb7ad570b27d437335a864e0407a0e591a75595ace3ba  tests/integration/data_lifecycle/test_ownership_reconciliation.py
7a4cdbe37c04442d8d2ff7e05c290a9d5198b9c895a8f9e97aab65c71c71756a  tests/integration/deploy/test_installation_ownership_lifecycle.py
6b3cedb009750c0931e699e19f947b3ac2d79f26a744987cd3575194019f1dfb  tests/integration/identity/test_production_container_wiring.py
```

ROOT retains independent source review, finite rerun, and acceptance authority.
