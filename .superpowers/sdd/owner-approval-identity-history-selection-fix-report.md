# Exact enrollment selection witness — correction/freeze

Changed only `tests/integration/actions/test_owner_approval_identity_history.py`
plus this report. Full brief read first (d1e9dd). Baseline c164639d remains under
owner-approval-identity-scope-before. No production/schema/context/authority edit.

## Correction

The earlier wrong association pointed at a second accepted grant, which remained
in create_grants and could satisfy the fallback selector. The test now prepares
and P256-verifies a third legitimate enrollment action WITHOUT execution. All
three grants are distinct; third has no event and remains unconsumed.
The helper returns the actual authenticated selection alongside snapshot/supports/
keys. Before corruption it asserts the first signed ID in selection[7], third
grant absent from selection[8], and positive full-history verification.
After rebinding the original row to that third grant, actual stage1+stage2 reload
again proves signed-ID inclusion and absent fallback grant, both accepted IDs in
supports, and the exact detached row carrying third grant. Full verification must
reject. Existing rollback restoration and exact unchanged event bytes remain.
The second legitimate same-subject enrollment remains the substitution foil.
Header now describes actual private test boundary, not stale authoring status.

No invented grant, constraint bypass, fake auth success, direct event write or
disabled fallback. This is test-evidence precision, not a production bug; no new
production RED is claimed. Earlier scope-guard RED/shared-scope GREEN are separate.

## Exact execution evidence

Command, run twice for the sequencing reason below:

```sh
.venv/bin/python -m pytest tests/integration/actions/test_owner_approval_identity_history.py -q --tb=short
```

First start7c27c9: empty output, session57581. Poll a7ac41: `..`, still57581.
Terminal031027 exit0:

```text
.                                                                      [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
3 passed, 1 warning in 17.75s
```

Scoped static commands ran while that first already-collected module was running:

```sh
.venv/bin/ruff format tests/integration/actions/test_owner_approval_identity_history.py
.venv/bin/ruff check tests/integration/actions/test_owner_approval_identity_history.py
.venv/bin/ruff format --check tests/integration/actions/test_owner_approval_identity_history.py
```

ca7b5d exit0, complete output:

```text
1 file reformatted
All checks passed!
1 file already formatted
```

Because formatting changed bytes after collection, a final identical full-module
gate ran AFTER formatting on frozen bytes. Start e2d81f: empty output, session56435.
Terminal fc3a70 exit0, complete output:

```text
...                                                                      [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
3 passed, 1 warning in 8.95s
```

The inherited LangChain warning is unchanged; no suppression/dependency change.
Both SQL handles terminal; no nested/live handle remains. SQL lane released.

## Final hash / limits

`shasum -a 256 tests/integration/actions/test_owner_approval_identity_history.py`
939468 exit0:
`d611b0906e31b303cd3c67c27875635fae7c0d0585a1b82e41f7699054ba0df2`.
Bytes frozen before final gate, unchanged afterward. All three tests pass on final
bytes. Root independent review/covering acceptance remains separate. No claim of
installed HTTP identity intent, biometric readiness or complete Approval GET.
