# Child-memory registry oracle correction report

Status: **DONE_WITH_CONCERNS**

## Scope and result

- Ownership remained limited to `tests/contract/test_v1_types_and_ports.py` and this report.
- No production, schema, generator, fixture, mapper, binding, action, or unit-action file was edited.
- The existing `private_beta_child_trial` test edit in the owned file was preserved.
- The exact/unique root-export assertion and exact registry-size assertion remain closed. The oracle now
  expects 186 unique root exports and 133 registered contract models.
- The same test explicitly proves that root `ChildMemoryDecisionEvidence` is the actions-module type and
  that the type is present in the closed registry.
- No Git write or commit was performed.

## Count provenance and root cause

The named test failed because its root-export count was already stale at HEAD, then the legitimate
child-memory model added one export and one registry entry:

1. Static AST inventory of `HEAD:packages/contracts/src/tuntun_contracts/__init__.py` reported:
   `head_exports 185 185`, `head_registry_entries 132 132`, and no
   `ChildMemoryDecisionEvidence` in either family.
2. Static worktree inventory reported:
   `worktree_exports 186 186`, `worktree_registry_entries 133 133`, with
   `ChildMemoryDecisionEvidence` in both families.
3. Runtime inventory independently reported `current_exports 186 186`, `current_registry 133`, and
   the registered model `tuntun_contracts.actions.ChildMemoryDecisionEvidence`.
4. `git diff HEAD -- packages/contracts/src/tuntun_contracts/__init__.py` showed exactly three
   corresponding lines for the same type: actions import, `_REGISTERED_CONTRACT_MODELS` entry, and
   `__all__` entry. There was no second worktree export addition.

Therefore, the previous expected export count of 184 was one low even at HEAD; the new legitimate
model changes the grounded exact values from HEAD's 185/132 to the worktree's 186/133.

## RED/GREEN and verification

Initial RED attempt:

```text
uv run pytest tests/contract/test_v1_types_and_ports.py::test_root_exports_registry_and_public_type_families_are_exact -q
```

Result: test collection did not start because the managed sandbox denied uv's user-cache path
`/Users/smishra9/.cache/uv/sdists-v9/.git`. No install or network operation was attempted.

Behavioral RED with a writable temporary uv cache:

```text
UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/contract/test_v1_types_and_ports.py::test_root_exports_registry_and_public_type_families_are_exact -q
```

Result: **1 failed, 1 warning in 0.32s**. Failure was the exact assertion
`assert len(exports) == len(set(exports)) == 184`; actual export length and unique length were both
186.

Focused GREEN after the oracle correction:

```text
UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/contract/test_v1_types_and_ports.py::test_root_exports_registry_and_public_type_families_are_exact -q
```

Result: **1 passed, 1 warning in 0.26s**.

Fresh final covering selection after the formatter-only adjustment:

```text
UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/contract/test_v1_types_and_ports.py tests/contract/test_v1_fixtures.py -q
```

Result: **113 passed, 1 warning in 15.03s**.

Fresh scoped lint, formatting, and whitespace checks:

```text
UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run ruff check tests/contract/test_v1_types_and_ports.py
UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run ruff format --check tests/contract/test_v1_types_and_ports.py
git diff --check -- tests/contract/test_v1_types_and_ports.py
```

Result: **All checks passed; 1 file already formatted; diff check exit 0 with no output**.

The first combined Ruff run had lint GREEN but format RED because the new identity assertion used a
non-canonical line break. That was corrected mechanically before the fresh final covering run above.

## Diff and freeze evidence

`git diff --numstat -- tests/contract/test_v1_types_and_ports.py` reported `9 2`. This includes the
pre-existing one-line `private_beta_child_trial` addition; this task's semantic delta is the local
`registered` binding, the two exact count corrections, and the two explicit child-memory type
assertions.

Final owned-test SHA-256:

```text
600f7795d73915576f830603ae3a33e04a11d3af95d1b1281a74a91d8583578f  tests/contract/test_v1_types_and_ports.py
```

The authenticated-kind worker's frozen files retained the same hashes before and after this task:

```text
192ef0e8cb1a60eda69aab00903c8ba38eee62bf16ad25b706a54f88f39f1e1f  packages/contracts/src/tuntun_contracts/actions.py
8a5b4164daf9a0a2c1f01ce63008feb92a90fa8065670b9615ece7c2b00ca888  apps/core/src/tuntun_core/api/memory_action_mapper.py
f7bb4249bbed7732cb32bd5ba9e95e5a8ceef4ef63ad08cbb1dac343fdb4439b  apps/core/src/tuntun_core/services/actions/parameter_binding.py
6fe2f96dd27d2b24ae73d3c670f47d14132e963afccfb5a1d134515ed1bbab0e  tests/unit/actions/test_parameter_binding.py
955e84445627bfce4309588a22631d4d595b2836209a32e73edd22111651c369  tests/unit/api/test_memory_action_mapper.py
```

## Caveats

- The sole pytest warning is the pre-existing `LangChainPendingDeprecationWarning` from the installed
  `langgraph` dependency concerning the future `allowed_objects` default.
- This is a bounded test-oracle correction only. It does not claim full-project completion or replace
  the authenticated-kind worker's covering runs.
