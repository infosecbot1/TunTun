# Child-memory owner composition fixture compatibility

Status: **GREEN / FROZEN FOR REVIEW**

## Scope and diagnosis

- Ownership was limited to `tests/unit/api/test_owner_read_composition.py` and this
  report. No production file, owner-memory reader, dependency, Git state, network,
  live system, Keychain, provider, database, or hardware was changed or accessed.
- The accepted production composition declares
  `ActionMemoryRuntime.child_memory_consents` and passes that exact shared authority
  to `SqlMemoryApprovalLocatorService`. The synthetic test runtime initialized only
  the older action-memory fields, so composition failed before its existing read
  assertions could run.
- The minimal fixture correction attaches a distinct consent sentinel, captures the
  locator construction, and asserts both that the runtime retains the constructed
  locator by identity and that its `consents` dependency is the same sentinel by
  identity. Existing exact read-bundle construction and identity assertions remain.
- No fallback dependency or production compatibility path was added.

## RED and GREEN evidence

Untouched focused RED:

```text
.venv/bin/pytest tests/unit/api/test_owner_read_composition.py::test_owner_profile_runtime_builds_reads_once_from_existing_sources -q
1 failed, 1 warning in 0.40s
AttributeError: 'ActionMemoryRuntime' object has no attribute 'child_memory_consents'
tests/unit/api/test_owner_read_composition.py:170 ->
apps/core/src/tuntun_core/bootstrap/owner_mutations.py:127
```

Focused GREEN after the fixture-only correction:

```text
.venv/bin/pytest tests/unit/api/test_owner_read_composition.py::test_owner_profile_runtime_builds_reads_once_from_existing_sources -q
1 passed, 1 warning in 0.24s
```

Required covering run:

```text
.venv/bin/pytest tests/unit/api/test_owner_read_composition.py tests/unit/api/test_memory_action_mapper.py -q
13 passed, 1 warning in 0.22s
```

Scoped static verification:

```text
.venv/bin/ruff check tests/unit/api/test_owner_read_composition.py
All checks passed!

.venv/bin/ruff format --check tests/unit/api/test_owner_read_composition.py
1 file already formatted

git diff --check -- tests/unit/api/test_owner_read_composition.py
exit 0, no output

git diff --no-index --check /dev/null tests/unit/api/test_owner_read_composition.py
exit 1 because the untracked file differs from `/dev/null`, with no whitespace diagnostics
```

The final freeze rerun of the required covering command completed with
`13 passed, 1 warning in 0.24s`.

The single warning in every pytest run is the inherited installed-LangGraph
`LangChainPendingDeprecationWarning` about the future default for
`allowed_objects`; it is unrelated to this fixture correction.

## Changed paths and freeze hash

```text
4d8c10135167d808a18175808fcb1f785b722d9b0e521e65d703c57316a7a2c3  tests/unit/api/test_owner_read_composition.py
.superpowers/sdd/child-memory-composition-fixture-report.md                 report only
```

The test file was already untracked and contained the owner-read work before this
bounded repair; those assertions and edits were preserved. The hash freezes the
complete post-repair test content for independent review.

## Evidence boundary

This is deliberately a synthetic construction/wiring test. Its sentinel is not a
real `ChildMemoryConsentVerifierPort`, and the locator constructor, auth builder,
read builder, mapper, mutation scope, coordinator, and result service are replaced
with test doubles. The identity assertion proves only that production composition
forwards the shared dependency without substitution; it does **not** prove a memory
authorization decision, SQL persistence, revocation behavior, or end-to-end owner
mutation. Those claims require their real service/integration suites.
