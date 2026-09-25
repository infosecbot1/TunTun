# Task 3 connected HTTP evidence correction v2

2026-09-21. Author implementation/verification complete; HTTP file frozen for root
verification and independent review. This is not Task 3 acceptance or a full
Phase 1/installed-application completion claim.

## Scope and final hash

Only `tests/integration/test_owner_privacy_http.py` and this new report changed.
All production, accepted Task 1/2/4, shared fixtures and other Task 3 files stayed
outside this correction's write scope. No dependencies, Git writes, live services,
network/listeners, robot/providers, credentials or process discovery used. Existing
`.venv`, synthetic private SQLCipher fixtures and local ASGI signed HTTP only.
Edits used apply_patch. No unresolved production defect was observed.

Final HTTP SHA256:
`b125e5e362611fc3321ec660b29974b4aba9617d06682200568c29b02e8ed071`.
Root v1 beforecopy SHA256 verified:
`663c0bef5b31f83b2fa0b01a9ff6974b31f29d0f9516d30bbcae87eff75576f9`.

## Review corrections and self-review

- I1: Both owner-generation and second-eligible-owner cases first complete the
  actual reader preparation, then successful **second** ordinary route auth.
  Their separate synthetic engine connection commits after that real auth method
  has fully returned/exited and before final reader UoW entry. Recorded sequence
  is reader_auth_1, prepared, terminal_ordinary_auth, external_commit,
  reader_auth_2. Real combined authorization throws exact PermissionError in each
  case. No reader commit occurs; preparation explicitly rolls back, denied final
  reader unwinds through real UoW cleanup. Both distinct sync UoWs are closed and
  inactive, their async references cleared, factory owner absent, finalizer count
  zero and exact 503 unavailable JSON returned. Existing pre-ordinary-auth
  revocation still returns 401. No fabricated auth return or auth bypass.
- I2 drift: Exact second combined-reader UoW and its exact UnitOfWork identity
  select a real worker `__exit__` gate. Preparation and successful final auth have
  happened; both explicit rollbacks completed, final worker still owns factory
  and is not closed. Native reopen/reclose, same-native-token observation revision
  via the actual store's record_authority, and installed graph consumer identity
  mutations each occur while this actual awaited cleanup is held. Real cleanup
  always runs in the worker wrapper's finally, including gate timeout. All three
  yield exact unavailable JSON, no finalizer call and closed reader transactions.
- I2 ordering: The same exact final-worker gate holds cleanup while an owned
  contender positively signals its attempted same-factory entry. Event.set has
  no await; contender immediately reaches the locked factory acquire before the
  observing test resumes. Assert it is pending, factory lock held, owner still the
  signed request. No sleep sequencing. Once released, recorded order is actual
  cleanup_complete, synchronous finalize, contender_resumed. Finalize verifies
  both SQL objects inactive/closed, both async SQL references cleared, no factory
  owner, unlocked factory and no reader commits. Every request/contender is
  created inside its protecting try/finally; release always occurs, unfinished
  owned tasks are cancelled, and all created tasks are joined. Successful-path
  request/contender errors propagate through explicit awaits; cleanup does not
  replace an already active test failure. No all_tasks discovery.
- I3: Kept the existing snapshot fault under an accurate separate test name.
  New test faults actual PrivacyObservationStore construction before real
  production construction. Native authority remains CLOSED; authority, worker,
  supervisor and reconciler all retain None observers. Actual accessor and
  binding succeed, and fixture's actual read-builder composition succeeds. GET
  returns exact unavailable JSON, native closure remains, and constructor count
  stays exactly one across GET. No field rebinding constructs that missing-store
  graph, no observer synthesized on read, no private exception text exposed.

The implementation uses narrow observation wrappers which invoke real reader,
auth, commit/rollback and exit methods. It retains signed DPoP/passkey auth and
real production/native producer data. No new public DTO/schema semantics.
Ordering proves the specified same-loop/same-factory continuation only; it does
not establish external-connection/native-thread/HTTP-delivery atomicity.

Used receiving-code-review and test-driven-development skills to validate review
claims with failing stage sentinels before correction; verification-before-
completion required the fresh final module/statics evidence below. Read the full
v2 brief, original Task 3 brief, formal design, v1 review, relevant real auth/
reader/UoW/store implementation and the accepted direct worker-exit reference.
Read the complete before-relative final diff during self-review.

## Behavioral RED: old witnesses with stage sentinels

Command (worktree root):

```text
.venv/bin/pytest tests/integration/test_owner_privacy_http.py -q -k 'construction_failure or between_initial or source_change or second_eligible or finalization_follows' --tb=short
```

Handle 59638, initial chunk a2e3f7, terminal chunk 48a3ed, exit 1.
The six sentinels were added without correcting old witness placement. Output:

```text
FFFFFF                                                                   [100%]
=================================== FAILURES ===================================
_________ test_enabled_observation_construction_failure_is_unavailable _________
tests/integration/test_owner_privacy_http.py:400: in test_enabled_observation_construction_failure_is_unavailable
    assert privacy.authority.observations is None, "construction-fault witness must have no observer"
E   AssertionError: construction-fault witness must have no observer
E   assert <tuntun_core.services.privacy.observations.PrivacyObservationStore object at 0x11092c9b0> is None
E    +  where <tuntun_core.services.privacy.observations.PrivacyObservationStore object at 0x11092c9b0> = <tuntun_core.services.privacy.authority_store.PrivacyAuthorityStore object at 0x11092ca40>.observations
E    +    where <tuntun_core.services.privacy.authority_store.PrivacyAuthorityStore object at 0x11092ca40> = PrivacyPostResponseProductionRuntime(authority=<tuntun_core.services.privacy.authority_store.PrivacyAuthorityStore obj...object at 0x110992f90>, lifecycle=<tuntun_core.bootstrap.lifecycle.PrivacyPostResponseLifecycle object at 0x1109932f0>).authority
__ test_owner_revoked_between_initial_and_final_authorization_is_unavailable ___
tests/integration/test_owner_privacy_http.py:465: in test_owner_revoked_between_initial_and_final_authorization_is_unavailable
    assert authorization_errors == [PermissionError], "must reject owner, not finished UoW"
E   AssertionError: must reject owner, not finished UoW
E   assert [] == [<class 'PermissionError'>]
E     
E     Right contains one more item: <class 'PermissionError'>
E     Use -v to get more diff
_ test_source_change_during_final_authorization_exit_is_unavailable[native_version] _
tests/integration/test_owner_privacy_http.py:513: in test_source_change_during_final_authorization_exit_is_unavailable
    assert rollback_complete_at_mutation == [True], "mutation must occur in awaited final exit"
E   AssertionError: mutation must occur in awaited final exit
E   assert [False] == [True]
E     
E     At index 0 diff: False != True
E     Use -v to get more diff
_ test_source_change_during_final_authorization_exit_is_unavailable[process_epoch] _
tests/integration/test_owner_privacy_http.py:513: in test_source_change_during_final_authorization_exit_is_unavailable
    assert rollback_complete_at_mutation == [True], "mutation must occur in awaited final exit"
E   AssertionError: mutation must occur in awaited final exit
E   assert [False] == [True]
E     
E     At index 0 diff: False != True
E     Use -v to get more diff
___ test_second_eligible_owner_committed_after_ordinary_auth_is_unavailable ____
tests/integration/test_owner_privacy_http.py:580: in test_second_eligible_owner_committed_after_ordinary_auth_is_unavailable
    assert ordinary_calls == 2, "mutation must follow terminal ordinary auth, not dependency auth"
E   AssertionError: mutation must follow terminal ordinary auth, not dependency auth
E   assert 1 == 2
___ test_finalization_follows_cleanup_before_same_factory_contender_resumes ____
tests/integration/test_owner_privacy_http.py:671: in test_finalization_follows_cleanup_before_same_factory_contender_resumes
    assert selected_exit_stages == [2], "must select final reader exit, not ordinary auth exit"
E   AssertionError: must select final reader exit, not ordinary auth exit
E   assert [1] == [2]
E     
E     At index 0 diff: 1 != 2
E     Use -v to get more diff
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ============================
FAILED tests/integration/test_owner_privacy_http.py::test_enabled_observation_construction_failure_is_unavailable
FAILED tests/integration/test_owner_privacy_http.py::test_owner_revoked_between_initial_and_final_authorization_is_unavailable
FAILED tests/integration/test_owner_privacy_http.py::test_source_change_during_final_authorization_exit_is_unavailable[native_version]
FAILED tests/integration/test_owner_privacy_http.py::test_source_change_during_final_authorization_exit_is_unavailable[process_epoch]
FAILED tests/integration/test_owner_privacy_http.py::test_second_eligible_owner_committed_after_ordinary_auth_is_unavailable
FAILED tests/integration/test_owner_privacy_http.py::test_finalization_follows_cleanup_before_same_factory_contender_resumes
6 failed, 7 deselected, 1 warning in 5.45s
```

The old revocation test did not reach an observed real combined-auth
PermissionError at all; the sentinel records `[]`, so this report does not claim
that its earlier failure was specifically a finished-UoW exception. The evidence
is that its generic 503 was not proof of final authorization rejection.

## Corrected targeted GREEN

```text
.venv/bin/pytest tests/integration/test_owner_privacy_http.py -q -k 'owner_change or actual_final or queued_factory or construction_failure or snapshot_failure' --tb=short
```

Handle 94801, initial chunk 3f77c4, terminal chunk c16e4a, exit 0:

```text
........                                                                 [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
8 passed, 7 deselected, 1 warning in 8.59s
```

Initial Ruff check passed. Initial format check (chunk 51edf4, aggregate exit 1)
reported only two multiline event lists at lines 589 and 757 as unformatted:
`1 file would be reformatted`. Expanded those two lists using apply_patch; no
behavioral correction was needed after targeted GREEN.

## Final full HTTP GREEN and statics

```text
.venv/bin/pytest tests/integration/test_owner_privacy_http.py -q
```

Handle 80950, initial chunk a9a86b (also printed the read verification skill),
terminal chunk b3ff25, exit 0. Full module run once after correction/formatting:

```text
...............                                                          [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
15 passed, 1 warning in 9.66s
```

Commands, terminal chunk 74c74b exit 0:

```text
.venv/bin/ruff check tests/integration/test_owner_privacy_http.py
.venv/bin/ruff format --check tests/integration/test_owner_privacy_http.py
shasum -a 256 tests/integration/test_owner_privacy_http.py .superpowers/sdd/owner-privacy-read-task-3-v1-before/tests/integration/test_owner_privacy_http.py
```

```text
All checks passed!
1 file already formatted
b125e5e362611fc3321ec660b29974b4aba9617d06682200568c29b02e8ed071  tests/integration/test_owner_privacy_http.py
663c0bef5b31f83b2fa0b01a9ff6974b31f29d0f9516d30bbcae87eff75576f9  .superpowers/sdd/owner-privacy-read-task-3-v1-before/tests/integration/test_owner_privacy_http.py
```

All test handles terminal; no work left running by this author. Full combined
gate and independent v2 review belong to root. Existing LangChain warning remains;
these runs are not described as warning-free. No broader suite repeated.
