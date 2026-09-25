# Task3C1 pure history normalization

Status: DONE, frozen for independent review after root resource release and final pure gates below. Not yet root-accepted; this component is normalization only, not complete history support. Only new owner_approval_history.py and its new unit test changed; Task2C and all existing source remain frozen.

Read complete task brief, authoring brief, adopted typed-transfer formal section, event adjudications, actual source scalar contracts and TDD skill. Exact declared aliases and frozen/slotted rows/snapshot are implemented; no verifier placeholder, keys/decisions/projection, SQL, UoW, current auth, callback, clock, private body or IO added.

## Behavioral RED

Created declared types and an importable callable raising NotImplementedError, then ran exactly:

```sh
.venv/bin/pytest --noconftest tests/unit/api/test_owner_approval_history_snapshot.py::test_empty_snapshot_is_a_valid_normalization_input -q --tb=short
```

Handle52222, terminal80e464, exit1:1failed0.56s. Failure was NotImplementedError INSIDE approval_history_snapshot_from_data on valid empty input, not import/collection failure. Then implemented normalization. No full tests or statics run while privacy32492 owns resource window.

## Implementation and scope

- Exact tuple at every layer, closed nine field schemas, exact primitive scalars, typed UUID/time (no coercion), nullable only declared fields. Duplicate field and row identity rejection; evidence identity includes namespace/version/kind.
- Fresh immutable tuple pairs/rows/snapshot, preserving values. Action+memory candidates collectively4096, all supports collectively4096, total8192 early bound; no iterable consumption or partial-success return.
- Action express actor/generation, created/deadline and status/receipt invariants retained. Generations are positive exact ints without JS-safe cap. Memory target version remains distinct positive integer, request version1 and markers0/1.
- Actual ActionExecutionClaim validates six-state/time/receipt shape; returned snapshot stays primitive. Actual CommitmentValue/SealedApprovalEvidence validate envelope only, bytes remain opaque; no signature success asserted. Other support chronology/history integrity intentionally reserved for verifier.
- Added exact tuple/primitive subclass rejection and fresh-pair witnesses to previously authored all-nine/bounds/claim/duplicate tests. No relaxed tests or invented direct-path decision facts.

## Resource-hold checkpoint

After explicit root release: full --noconftest new unit module; Ruff/check-format both paths; strict mypy only new production with dedicated `/private/tmp/tuntun-approval-history-normalization-mypy` cache. Report terminal results, warnings and final hashes here. Only tiny RED handle existed and is terminal; no live task handles at this checkpoint.

## Released validation and final evidence

Root released pure validation after the shared dependency integration gate was terminal. Ran:

```sh
.venv/bin/pytest --noconftest tests/unit/api/test_owner_approval_history_snapshot.py -q --tb=short
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py tests/unit/api/test_owner_approval_history_snapshot.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py tests/unit/api/test_owner_approval_history_snapshot.py
.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-approval-history-normalization-mypy apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py
```

Initial full tests34690/cde1ec exit0:201passed2.94s, no warnings. Initial Ruff16bdd8 exit1 found one long action-shape line; chained format check had not run. Initial strict99382/586ae1 exit1 found one redundant int cast, plus inherited unused `LocalAuthentication` configuration note. Waited for both test/type handles to terminate before editing. Removed redundant cast, then ran `.venv/bin/ruff format` on exactly both owned files. No runtime behavior change or test requirement relaxation.

Final formatter/check/check-format5c5e69 exit0:2files reformatted, all checks passed,2files already formatted. Final full pytest58030/39800d exit0:201passed2.72s, no warnings. Final strict12639/9add82 exit0: no issues in1source file; inherited unused `LocalAuthentication` configuration note remains. These final tests/statics ran on the final hashes below; no later source/test edits.

Fresh SHA256caa453:

```text
5415806a160efa0564f08dc41114bf0656091033d57caa4f12ec036aab3dcf19 apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py
9825995b41ce03f9143ed71e043d77a06b870ede55a660c8312b7a52daaa78c8 tests/unit/api/test_owner_approval_history_snapshot.py
```

Self-review: all nine schemas' exact field sets, primitive/null validators, counts, evidence identities, source-local action relationships, and real claim/envelope reuse checked against assigned contract. No model/domain objects enter output, no field/row-order constraint invented, no cross-row historical decision inference or current admission added. Errors are content-free TypeError/ValueError; reused validators describe shapes without supplied data. All examined handles52222/34690/99382/58030/12639 are terminal; no live handles. No tests imported conftest, no SQL suite/installed source or accepted dependency changed. Full signed verifier, writers, direct-path evidence question and eventual GET remain subsequent obligations, not claimed delivered by this component.
