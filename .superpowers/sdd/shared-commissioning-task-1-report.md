# Shared commissioning public contracts — task report

Status: DONE_WITH_CONCERNS

## Scope and starting state

Only the three named implementation paths were changed. No Git writes, dependency
installation, network, listener, hardware, credential, or distribution-build action
was performed. Starting source identity matched the beforeimage:

```text
shasum -a 256 apps/edge/src/tuntun_edge/transport/commissioning.py .superpowers/sdd/shared-commissioning-before.py
8310b4b901bf1757bc90adbe7f84a268d4d5e0f34d87269a24c5f00a89f1cae1  (both files)
test ! -e packages/contracts/src/tuntun_contracts/reachy_commissioning.py  # exit 0
test ! -e tests/contract/reachy/test_commissioning_public_contracts.py    # exit 0
```

## TDD evidence

The required ownership RED was run before creating the shared module:

```text
.venv/bin/python -m pytest -q tests/contract/reachy/test_commissioning_public_contracts.py::test_public_models_are_owned_by_contracts --tb=short
5 failed, 1 warning in 0.56s
```

All five failures were ordinary assertions showing the models were still owned by
`tuntun_edge.transport.commissioning`; collection succeeded. The unchanged-source
compatibility selection produced 170 passed, 24 deselected, and 3 expected import
failures from identity parametrizations that necessarily import the absent destination
module. No production validation was changed to address those expected missing-module
failures.

After the exact move/re-export, the complete new contract module passed:

```text
.venv/bin/python -m pytest -q tests/contract/reachy/test_commissioning_public_contracts.py --tb=short
197 passed, 1 warning in 0.99s
```

## Regression and static evidence

```text
commissioning/security/ceremony/pairing/CLI regression:
368 passed, 2 deselected, 2 warnings in 4.59s

contracts + event canonicalization:
458 passed, 2 warnings in 5.37s

ruff check (three paths): All checks passed!
ruff format --check (three paths): 3 files already formatted
mypy --strict (three paths): Success: no issues found in 3 source files
ruff check --target-version py311 (shared module): All checks passed!
mypy --strict --python-version 3.11 (shared module): Success: no issues found in 1 source file
```

Warnings were inherited: LangChain pending deprecation, `audioop` deprecation, and
the existing mypy note about unused macOS configuration sections. The two distribution
tests remained deliberately deselected because they invoke `uv build`, dependency
resolution, installation, and wheel extraction; they were not claimed as passed.

## Source review and final identities

The moved module contains exactly the five public models, shared aliases/constants, and
three pure helpers. Edge retains private proof, assurance, state, artifact, protocol,
generator, issuer, and lifecycle implementation; `KeyId` remains Edge-local. Validation
values, error strings, schema digests, canonical wire behavior, and real Edge consumer
identity are covered by the new tests. No producer, authenticated broker exchange,
physical collector, Mac-owned service, or attended qualification was added.

Final SHA-256:

```text
596bc9eea4c4428ca7e0cb73f467ed0510ed770df2a055cb3ece97c5c140c077  packages/contracts/src/tuntun_contracts/reachy_commissioning.py
bbfbc1546e18d89e92744e65585b86ef952408c7606956f37f29f8ffabda17ed  apps/edge/src/tuntun_edge/transport/commissioning.py
a60846137a07f8f4e237461c83fa59da4b70ed9b3334b145cc012fdab0bf6629  tests/contract/reachy/test_commissioning_public_contracts.py
```

No commit or external action follows. All runtime/test/static terminal ownership and
all three source paths are handed back to root; source is frozen for independent review.

## Full command and terminal evidence

All commands below were run from the worktree stated in the brief using the existing
`.venv`. Each completed synchronously in the tool call (there was no persistent terminal
session or chunk handle; therefore session/chunk is `none`). Exit codes are recorded
explicitly.

1. `shasum -a 256 apps/edge/src/tuntun_edge/transport/commissioning.py .superpowers/sdd/shared-commissioning-before.py; test ! -e packages/contracts/src/tuntun_contracts/reachy_commissioning.py; test ! -e tests/contract/reachy/test_commissioning_public_contracts.py` — exit 0, 0.4s. Raw output: both SHA lines were `8310b4b901bf1757bc90adbe7f84a268d4d5e0f34d87269a24c5f00a89f1cae1`; both destinations absent.

2. `.venv/bin/python -m pytest -q tests/contract/reachy/test_commissioning_public_contracts.py::test_public_models_are_owned_by_contracts --tb=short` — exit 1, 4.5s. Raw result: `FFFFF [100%]`; five ordinary `AssertionError`s, each comparing `tuntun_edge.transport.commissioning` against `tuntun_contracts.reachy_commissioning`; `5 failed, 1 warning in 0.56s`.

3. `.venv/bin/python -m pytest -q tests/contract/reachy/test_commissioning_public_contracts.py -k 'schema or canonical or rejects or accepted' --tb=short` — exit 1, 3.6s. Raw result: `FFF.....................................................................` then all remaining selected cases passed; exact selector-contamination failures were `test_shared_alias_and_helper_identity[CANONICAL_UUID_PATTERN]`, `test_shared_alias_and_helper_identity[_canonical_rfc1918_ipv4]`, and `test_shared_alias_and_helper_identity[_canonical_unicast_mac]`, each `ModuleNotFoundError: No module named 'tuntun_contracts.reachy_commissioning'`. Aggregate: `3 failed, 170 passed, 24 deselected, 1 warning in 0.57s`. These are not production compatibility failures: `-k canonical` also matches the shared-alias parametrized test, while the destination was intentionally absent before the move.

4. `.venv/bin/python -m pytest -q tests/contract/reachy/test_commissioning_public_contracts.py --tb=short` — exit 0, 4.3s. Raw result: `197 passed, 1 warning in 0.99s`.

5. `.venv/bin/python -m pytest -q tests/security/test_reachy_endpoint_commissioning.py tests/security/test_reachy_local_ceremony.py tests/security/test_reachy_ceremony_hardening.py tests/security/test_reachy_pairing.py tests/unit/edge/test_edge_cli_commissioning.py -k 'not test_edge_distributions_ship_no_core_private_issuer_surface and not test_edge_wheel_registers_only_the_tuntun_edge_dispatcher' -m 'not live_cloud and not reachy_hardware' --tb=short` — exit 0, 7.8s. Raw result: `368 passed, 2 deselected, 2 warnings in 4.59s`.

6. `.venv/bin/python -m pytest -q tests/contract/reachy tests/contract/test_event_canonicalization.py -m 'not live_cloud and not reachy_hardware' --tb=short` — exit 0, 8.3s. Raw result: `458 passed, 2 warnings in 5.37s`.

7. `.venv/bin/python -m ruff format packages/contracts/src/tuntun_contracts/reachy_commissioning.py apps/edge/src/tuntun_edge/transport/commissioning.py tests/contract/reachy/test_commissioning_public_contracts.py` — exit 0, 0.5s. Raw result: `3 files left unchanged` on final run.

8. `.venv/bin/python -m ruff check packages/contracts/src/tuntun_contracts/reachy_commissioning.py apps/edge/src/tuntun_edge/transport/commissioning.py tests/contract/reachy/test_commissioning_public_contracts.py` — exit 0, 1.2s. Raw result: `All checks passed!`.

9. `.venv/bin/python -m ruff format --check packages/contracts/src/tuntun_contracts/reachy_commissioning.py apps/edge/src/tuntun_edge/transport/commissioning.py tests/contract/reachy/test_commissioning_public_contracts.py` — exit 0, 1.2s. Raw result: `3 files already formatted`.

10. `.venv/bin/python -m mypy --strict --follow-imports=silent packages/contracts/src/tuntun_contracts/reachy_commissioning.py apps/edge/src/tuntun_edge/transport/commissioning.py tests/contract/reachy/test_commissioning_public_contracts.py` — exit 0, 1.2s. Raw result: `Success: no issues found in 3 source files`; existing note: unused pyproject macOS sections.

11. `.venv/bin/python -m ruff check --target-version py311 packages/contracts/src/tuntun_contracts/reachy_commissioning.py` — exit 0, 2.3s (same final static batch). Raw result: `All checks passed!`.

12. `.venv/bin/python -m mypy --strict --python-version 3.11 --follow-imports=silent packages/contracts/src/tuntun_contracts/reachy_commissioning.py` — exit 0, 2.3s (same final static batch). Raw result: `Success: no issues found in 1 source file`; existing note: unused pyproject macOS sections.

13. `shasum -a 256 packages/contracts/src/tuntun_contracts/reachy_commissioning.py apps/edge/src/tuntun_edge/transport/commissioning.py tests/contract/reachy/test_commissioning_public_contracts.py` — exit 0, 0.4s. Raw output is the three final hashes listed above.

14. `git diff --check -- apps/edge/src/tuntun_edge/transport/commissioning.py packages/contracts/src/tuntun_contracts/reachy_commissioning.py tests/contract/reachy/test_commissioning_public_contracts.py .superpowers/sdd/shared-commissioning-task-1-report.md` — exit 0, 0.4s; no output. The report is ignored by the repository’s `.superpowers/sdd/` rule but exists on disk (verified with `test -f`, exit 0).

## Review-fix addendum — broad Ruff suppressions and constant `getattr`

The bounded review identified two module-level Ruff suppressions and constant-name
`getattr` calls in the new contract test. The production and test suppressions were
removed. The Edge import block was sorted with the scoped Ruff fixer; the test keeps
only dynamic parametrized `getattr(..., name)` calls. Constant-name lookups at the
real Edge-boundary assertions now use direct shared-module attributes. No shared
contract module or other source was modified, and no behavior/assertion scope changed.

Final verification was run from the worktree in this report, synchronously with no
persistent terminal session or chunk handle (`session/chunk: none`):

15. `.venv/bin/python -m pytest -q tests/security/test_reachy_endpoint_commissioning.py tests/security/test_reachy_local_ceremony.py tests/security/test_reachy_ceremony_hardening.py tests/security/test_reachy_pairing.py tests/unit/edge/test_edge_cli_commissioning.py tests/contract/reachy tests/contract/test_event_canonicalization.py -k 'not test_edge_distributions_ship_no_core_private_issuer_surface and not test_edge_wheel_registers_only_the_tuntun_edge_dispatcher' -m 'not live_cloud and not reachy_hardware' --tb=short` — exit 0, 12.1s. Raw result: `826 passed, 2 deselected, 2 warnings in 9.25s`. Warnings are the inherited LangChain pending deprecation and `audioop` deprecation.

16. `.venv/bin/python -m ruff format apps/edge/src/tuntun_edge/transport/commissioning.py tests/contract/reachy/test_commissioning_public_contracts.py` — exit 0, 0.9s. Raw result: `1 file reformatted, 1 file left unchanged`.

17. `.venv/bin/python -m ruff check packages/contracts/src/tuntun_contracts/reachy_commissioning.py apps/edge/src/tuntun_edge/transport/commissioning.py tests/contract/reachy/test_commissioning_public_contracts.py && .venv/bin/python -m ruff format --check packages/contracts/src/tuntun_contracts/reachy_commissioning.py apps/edge/src/tuntun_edge/transport/commissioning.py tests/contract/reachy/test_commissioning_public_contracts.py && .venv/bin/python -m mypy --strict --follow-imports=silent packages/contracts/src/tuntun_contracts/reachy_commissioning.py apps/edge/src/tuntun_edge/transport/commissioning.py tests/contract/reachy/test_commissioning_public_contracts.py` — exit 0, 0.9s. Raw result: `All checks passed!`; `3 files already formatted`; `Success: no issues found in 3 source files`. Mypy emitted the inherited unused macOS configuration note.

18. `.venv/bin/python -m ruff check --target-version py311 packages/contracts/src/tuntun_contracts/reachy_commissioning.py && .venv/bin/python -m mypy --strict --python-version 3.11 --follow-imports=silent packages/contracts/src/tuntun_contracts/reachy_commissioning.py` — exit 0, 0.3s. Raw result: `All checks passed!`; `Success: no issues found in 1 source file`. Mypy emitted the inherited unused macOS configuration note.

19. `shasum -a 256 apps/edge/src/tuntun_edge/transport/commissioning.py tests/contract/reachy/test_commissioning_public_contracts.py` — exit 0, 0.5s. Final hashes after the review fix:

```text
2582364ee62e29aa8b906ca97d1b8e533800a372201263cc6301e7c52009698d  apps/edge/src/tuntun_edge/transport/commissioning.py
3b4b15a7c9c9f1006b95729412638c63287f2f20fa84984c52b7fbe408121df5  tests/contract/reachy/test_commissioning_public_contracts.py
```

20. `git diff --check -- apps/edge/src/tuntun_edge/transport/commissioning.py tests/contract/reachy/test_commissioning_public_contracts.py .superpowers/sdd/shared-commissioning-task-1-report.md` — exit 0, 0.5s; no output.

Review-fix status: complete. The frozen source set is the shared contract module,
Edge commissioning module, and public contract test; no source outside the two
requested fix files was edited by this addendum. No commit, Git write, install,
dependency resolution, network, listener, hardware, credential, or external runtime
action occurred. All Python/test/static runtime ownership and terminal handling are
explicitly handed back to root.
