# Final broad regression terminal result

Exit0. Final terminal chunk from the exact broad command in
ptt-first-play-root-verification.md, after all nine Python files were frozen.

```
........ [ 98%]
....................                                                     [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

.venv/lib/python3.12/site-packages/_pytest/config/__init__.py:833
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/_pytest/config/__init__.py:833: PytestAssertRewriteWarning: Module already imported so cannot be rewritten; tests.fixtures.provider_routes
    self.import_plugin(import_spec)

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ============================
SKIPPED [1] tests/unit/poc/test_reachy_a05_dispatcher.py:3969: production descriptor-bound PYTHONPATH proof requires Linux /proc/self/fd
SKIPPED [1] tests/unit/poc/test_reachy_commissioning.py:2133: sandbox does not allow the installed-OpenSSH loopback proof
1818 passed, 2 skipped, 2 warnings in 142.20s (0:02:22)
```
