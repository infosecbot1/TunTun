# Task 3 fixture cleanup correction v2

Date: 2026-09-21 (Asia/Singapore)

## Scope and outcome

This bounded correction closes review-v1 Minor M1 only in:

- `tests/integration/test_owner_offline_http.py`
- `tests/integration/test_owner_reachy_access_http.py`

Both fixtures now protect resources from the first owned
`AsyncUnitOfWorkFactory` onward. Production and offline lifecycle handles are
tracked as optional until successfully acquired. Cleanup independently attempts
offline lifecycle stop, process-lease release, and factory close; one cleanup
failure cannot skip later owned cleanup. If the protected body already raised,
cleanup failures are attached as notes to that primary exception. Without a body
exception, the first cleanup failure is raised and subsequent failures are
attached as notes.

No assertion, production code, authority, source binding, client/schema, route,
or behavior outside fixture ownership was changed.

## Failure-path witness

The offline module adds one injected cleanup witness. Each wrapper first performs
the real cleanup, then raises a distinct synthetic failure. The test verifies all
three cleanup operations are attempted and that lease/factory failures are joined
to the first lifecycle failure.

Focused command:

```text
.venv/bin/pytest tests/integration/test_owner_offline_http.py::test_runtime_cleanup_attempts_every_owned_resource_after_failures -q
```

Observed:

```text
1 passed, 1 warning in 0.82s
```

The warning is the existing LangGraph `allowed_objects` pending deprecation; this
run is not described as warning-free.

## Final verification

Both complete modules:

```text
.venv/bin/pytest tests/integration/test_owner_offline_http.py tests/integration/test_owner_reachy_access_http.py -q
```

Observed:

```text
13 passed, 1 warning in 10.51s
```

Exact Ruff check:

```text
.venv/bin/ruff check tests/integration/test_owner_offline_http.py tests/integration/test_owner_reachy_access_http.py
All checks passed!
```

Exact format check:

```text
.venv/bin/ruff format --check tests/integration/test_owner_offline_http.py tests/integration/test_owner_reachy_access_http.py
2 files already formatted
```

## Hashes

Root-captured review-v1 hashes:

```text
f45983252e2cb7aafabd0dd1c29a51fc73bf2dff5a70c53084b9e8f78fb156f7  tests/integration/test_owner_offline_http.py
62736a61c6fadf88e389682ae6b1e54c3b465ba400fadd2816cf06ec75644aa4  tests/integration/test_owner_reachy_access_http.py
```

Final hashes:

```text
657a47b8dc4db00cbeafcecb174faabb19dacb7cf19c61b246a24f54e588a35e  tests/integration/test_owner_offline_http.py
6b5e8a38bd41f637405fa9ca52d3e2fd0d22364d618c29edb3236046181f3519  tests/integration/test_owner_reachy_access_http.py
```

## Cleanup, terminals and concerns

All commands exited synchronously; no terminal handle remains. The failure-path
witness calls the real lifecycle, lease, and factory cleanup before injecting its
errors, so it does not intentionally leave owned resources live. No dependency,
network, browser, listener, service, live database, Keychain, provider, hardware,
Git index, worktree, or commit operation was created.

The two corrected files are frozen at the final hashes above. There is no
unresolved M1 concern. Review-v1 I1/I2/I3 belong to the separately assigned Privacy
HTTP witness owner and are outside this correction.
