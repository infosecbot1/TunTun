# Direct memory history isolated pure-stage report

Date: 2026-09-22

## Scope and result

Implemented only the released pure two-file stage:

- `apps/core/src/tuntun_core/services/memory/direct_approval_history.py`
- `tests/unit/memory/test_direct_approval_history.py`

The new synchronous semantic writer validates exact request/scalar/time inputs before
the evidence port call, revalidates the returned frozen request, treats coherent
canonical legacy `None` as a no-op, requires the direct actor to equal the request
target, allows grant consumption before request creation, requires consumption at
or before review, requires review inside `[created_at, expires_at)`, and writes the
frozen `direct_memory_decision` evidence shape with all four support IDs null.

The pure tests use the actual approval-evidence signer and the existing
`tests.unit.actions.test_approval_evidence.memory()` helper. The scripted storage
is explicitly only an interaction witness. It does not assert call-argument
identity or authenticate authority; wrong returned request key, household, and
target therefore fail in the service itself.

## TDD provenance

Callable scaffold RED command:

```sh
.venv/bin/python -m pytest --noconftest tests/unit/memory/test_direct_approval_history.py -q --tb=short
```

Handle `d3d1df`, exit 1: `36 failed, 1 passed in 1.46s`. The 36 semantic cases
reached `DirectMemoryApprovalHistory.record_direct_memory_decision_in_tx` and
failed at the deliberate `NotImplementedError`; there was no module, import,
constructor, collection, or fixture setup failure. The one passing case was the
constructor's exact-commitments guard supplied by the permitted callable scaffold.

First GREEN command:

```sh
.venv/bin/python -m pytest --noconftest tests/unit/memory/test_direct_approval_history.py -q --tb=short
```

Handle `0d2e86`, exit 0: `37 passed in 1.17s`.

The first quality pass used these exact commands:

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/services/memory/direct_approval_history.py tests/unit/memory/test_direct_approval_history.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/memory/direct_approval_history.py tests/unit/memory/test_direct_approval_history.py
.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-direct-memory-history-pure-mypy apps/core/src/tuntun_core/services/memory/direct_approval_history.py
```

Handles `35fab9`, `e9db9a`, and `6882eb`: lint passed, strict mypy passed, and
format-check identified only two parametrization entries in the test file. That
format was corrected with `apply_patch`; no formatter wrote the files.

## Fresh final verification

```sh
.venv/bin/python -m pytest --noconftest tests/unit/memory/test_direct_approval_history.py -q --tb=short
```

Handle `35d426`, exit 0: `37 passed in 1.13s`.

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/services/memory/direct_approval_history.py tests/unit/memory/test_direct_approval_history.py
```

Handle `96fc01`, exit 0: `All checks passed!`.

```sh
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/memory/direct_approval_history.py tests/unit/memory/test_direct_approval_history.py
```

Handle `dd1825`, exit 0: `2 files already formatted`.

```sh
.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-direct-memory-history-pure-mypy apps/core/src/tuntun_core/services/memory/direct_approval_history.py
```

Handle `00a6a2`, exit 0: `Success: no issues found in 1 source file`.
Mypy also emitted the repository configuration note
`unused section(s): module = ['LocalAuthentication']`; it is not a type error.

Hash command:

```sh
shasum -a 256 apps/core/src/tuntun_core/services/memory/direct_approval_history.py tests/unit/memory/test_direct_approval_history.py
```

Handle `bab4c2`, exit 0.

Final two hashes:

```text
e055b1cffe28937215853ca94e7b0b855a36a4101fe64e8d90c1773cfe3d1dcc  apps/core/src/tuntun_core/services/memory/direct_approval_history.py
25d04479e0361f203a7f33aacb062310cbc31406e4c698676f415eae8ead15d7  tests/unit/memory/test_direct_approval_history.py
```

All commands completed; there are no live terminal/session handles.

## Qualifications and freeze

This stage proves pure input/value/time/legacy/replay semantics and actual signer
compatibility only. Scripted storage is not evidence of an authentic consumed
grant, current authority, transaction atomicity, SQL persistence, or immutable
repository replay. Those claims remain reserved for the unreleased source/SQL and
integration stage.

No SQL, integration fixture, production import, collection-wide test, shared
bootstrap/source/evidence/port/auth edit, Git, install, network, listener, live
system, credential, VPN, or robot action was performed. The other four paths in
the six-path brief remain untouched and unreleased. The two implementation paths
above are frozen pending owner review and full release.

## Integration test authoring-only packet

The current test-authoring release was read on 2026-09-22 after root acceptance
of the pure pair. Under that bounded release, the previously absent path below
was authored and is now frozen:

- `tests/integration/memory/test_direct_memory_approval_history.py`

No existing source or test file was edited. The accepted pure source and unit
test remained frozen and retain their accepted hashes.

The new module authors the full direct-focused real-auth/history/atomicity matrix:

- the first connected RED expects a fabricated nonexistent stored grant to be
  denied before mutation using the current real proposal fixture/service;
- the second connected RED independently constructs the actual
  `LocalAuthenticationService`, performs start/verify/consume in the same real
  fixture database, then expects the currently absent signed direct event;
- grant-before-request and post-consumption grant-expiry positives;
- approve/reject/edit-approve and create/replace/delete transitions, including
  signed request/decision opening, source facts, null support IDs, and request
  version 1 versus replacement memory version 2;
- nonexistent, unconsumed, binding-mismatched, generation-changed, revoked, and
  supplied assurance/source/time/nested-binding authority failures;
- strict reconstructed command rejection, malformed real-verifier return,
  identical UoW observation, and a zero-reconsumption oracle;
- source change and cancellation across the real verifier await;
- equal/after request expiry, eventless expiry, expiry with nonexistent and
  unconsumed grants, and review-before-create rollback;
- canonical format-0 no-backfill plus marker-1 missing envelope, bad MAC,
  cross-request envelope, source drift, and opposite closure rollback;
- event-insert fault observation and full rollback for approve, reject, replace,
  and delete, preserving the previously consumed grant;
- cancellation after real source/result/event writes and before commit;
- terminal public retry byte preservation, actual repository same-fact replay,
  conflict preservation, and production composition identity for real
  authentication plus shared direct/child history repository and signer.

The first two cases do not import or call a proposed helper that is currently
absent. They use existing fixture helpers, and the real-grant case constructs the
actual authentication service independently with the fixture's canonical keys.
Consequently their later RED cannot be a missing-helper/attribute setup error.

Only these permitted static commands were run on the new file:

```sh
.venv/bin/ruff check tests/integration/memory/test_direct_memory_approval_history.py
.venv/bin/ruff format --check tests/integration/memory/test_direct_memory_approval_history.py
```

The first static authoring pass used handles `a20196` and `0d3e6b`; it reported
ordinary line formatting plus a misplaced precomputation block, all corrected
with `apply_patch`. Intermediate handles `a865b8` and `f317e0` then showed lint
passing and two remaining formatter-directed wraps. The fresh final static gates
are:

- handle `1c5aab`, exit 0: `All checks passed!`;
- handle `8996bc`, exit 0: `1 file already formatted`.

Hash command:

```sh
shasum -a 256 tests/integration/memory/test_direct_memory_approval_history.py apps/core/src/tuntun_core/services/memory/direct_approval_history.py tests/unit/memory/test_direct_approval_history.py
```

Handle `7706dc`, exit 0. Authored-file hash and unchanged accepted-pair hashes:

```text
f9e966ca728899f23427d0e16e1a265b2de61f3400b3ea9668581b1b789008ea  tests/integration/memory/test_direct_memory_approval_history.py
e055b1cffe28937215853ca94e7b0b855a36a4101fe64e8d90c1773cfe3d1dcc  apps/core/src/tuntun_core/services/memory/direct_approval_history.py
25d04479e0361f203a7f33aacb062310cbc31406e4c698676f415eae8ead15d7  tests/unit/memory/test_direct_approval_history.py
```

This is authored-only evidence, not RED, GREEN, collection, import, SQL, runtime,
or integration verification. No pytest invocation, Python import, collection,
migration, database operation, SQL listener registration, shared-source edit,
Git, install, network, live-system, credential, VPN, or robot action was run.
The three existing direct paths remain unreleased and unchanged. Actual connected
RED/GREEN and the full compatibility gates remain pending root's later full
source/SQL-lane release after child acceptance.

## Full six-path implementation — interim frozen packet

Root released the full six-path graph and sole SQL lane after accepting the child
writer. The accepted pure pair was not changed. The production proposal service
now requires the exact real `LocalAuthenticationService` and the direct semantic
history port. It strictly reconstructs command and supplied/returned auth values,
performs complete admission before and after the real consumed-grant await in one
owned UoW, authenticates the initial request and both event slots through the
existing `ApprovalEventEvidencePort`, and writes the direct decision only after
the source/result transition. Elapsed expiry remains eventless and now also fails
closed for malformed format-1 evidence or a pre-existing event slot.

The first connected behavioral RED used:

```sh
.venv/bin/python -m pytest tests/integration/memory/test_direct_memory_approval_history.py::test_nonexistent_stored_grant_is_denied_before_direct_mutation tests/integration/memory/test_direct_memory_approval_history.py::test_real_consumed_grant_records_direct_decision_without_action_row -q --tb=short
```

Session `77315`, terminal chunk `a8af8a`, exit 1: `2 failed, 1 warning in
1.60s`. The existing service accepted the nonexistent persisted grant instead of
raising, and the independently consumed real grant approved the source but left
the event table empty. There was no import, collection, constructor, or fixture
setup failure. After implementation the identical command used session `35691`,
terminal chunk `0360d6`, exit 0: `2 passed, 1 warning in 1.31s`.

Root's independent source review identified an expiry integrity refinement. The
focused genuine RED was:

```sh
.venv/bin/python -m pytest tests/integration/memory/test_direct_memory_approval_history.py::test_expiry_authenticates_format_one_request_and_empty_event_slots -q --tb=short
```

Session `7875`, terminal chunk `8ab9d8`, exit 1: all three deadline cases
(missing request, bad MAC, and pre-existing closure) did not raise. The approved
smallest correction reused the already frozen
`ApprovalEventEvidencePort.require_initial_request_in_uow`; it added no port or
repository API. The identical node then used session `2588`, terminal chunk
`d598f3`, exit 0: `3 passed, 1 warning in 1.88s`. Canonical format 0 remains a
no-backfill, eventless expiry path, and the complete row/current-source admission
still repeats after this added await.

The fresh full focused command was:

```sh
.venv/bin/python -m pytest tests/integration/memory/test_direct_memory_approval_history.py tests/integration/memory/test_sql_memory.py -q --tb=short
```

Session `53215`, terminal chunk `556b6b`, exit 0: `100 passed, 2 warnings in
52.76s`. The warnings were:

- inherited `LangChainPendingDeprecationWarning` from
  `.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17`
  about the future `allowed_objects` default;
- intentional Pydantic `UserWarning` from the forged nested-binding test:
  `PydanticSerializationUnexpectedValue(Expected uuid ... proposal_id='forged')`.

Neither warning is a product failure or suppressed by this packet. The former is
third-party/inherited; the latter is the expected serialization witness for a
deliberately bypassed `model_copy` value that strict reconstruction rejects.

Additional completed gates so far:

```sh
.venv/bin/python -m pytest --noconftest tests/unit/memory/test_direct_approval_history.py -q --tb=short
```

Session `58367`, terminal chunk `48485d`, exit 0: `37 passed in 1.12s`.

```sh
.venv/bin/python -m pytest tests/integration/memory/test_child_memory_decisions.py tests/integration/storage/test_owner_approval_evidence_producers.py tests/integration/storage/test_owner_memory_mutations.py tests/contract/test_dependency_direction.py -q --tb=short
```

Session `3229`, terminal chunk `744a1d`, exit 0: `269 passed, 1 inherited
LangChainPendingDeprecationWarning in 246.13s`.

Interim frozen six-path hashes (before final static gates) are:

```text
e055b1cffe28937215853ca94e7b0b855a36a4101fe64e8d90c1773cfe3d1dcc  apps/core/src/tuntun_core/services/memory/direct_approval_history.py
25d04479e0361f203a7f33aacb062310cbc31406e4c698676f415eae8ead15d7  tests/unit/memory/test_direct_approval_history.py
5cd8d2ef51c9e6a7fe23b11570806dc1ac3466c3086d91280ee74d27f38c20ab  tests/integration/memory/test_direct_memory_approval_history.py
e946a276dc1d9f75253684e28c775342aa66fdff2f7c4701b5f01549583d9395  apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
9d69a3dbae50af2c9b0c54823e0bd62ba74deb6e399c1607f7fa20ea321f7c67  apps/core/src/tuntun_core/bootstrap/action_memory.py
da843a57e1d26adbbdd2b2b4be3b81f75b27f600db85ff461198d093fbdede97  tests/integration/memory/test_sql_memory.py
```

No test/source packet handle is live. Final six-file lint, format, strict typing,
hash confirmation, and the final no-live-handle statement remain pending below
this interim checkpoint.

## Final static verification and freeze

The first six-file format check, handle `5cbca3`, identified only two mechanical
wraps in migrated negative-fixture candidate construction. They were applied with
`apply_patch`; no formatter wrote source. The fresh final static command pair was:

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/services/memory/direct_approval_history.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/bootstrap/action_memory.py tests/unit/memory/test_direct_approval_history.py tests/integration/memory/test_direct_memory_approval_history.py tests/integration/memory/test_sql_memory.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/memory/direct_approval_history.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/bootstrap/action_memory.py tests/unit/memory/test_direct_approval_history.py tests/integration/memory/test_direct_memory_approval_history.py tests/integration/memory/test_sql_memory.py
```

Handle `323f75`, exit 0: `All checks passed!` and `6 files already formatted`.

```sh
.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-direct-memory-history-mypy apps/core/src/tuntun_core/services/memory/direct_approval_history.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/bootstrap/action_memory.py
```

Session `8269`, terminal chunk `28d1e2`, exit 0: `Success: no issues found in
3 source files`. Mypy also emitted the inherited repository configuration note
`unused section(s): module = ['LocalAuthentication']`; it is not a type error.

The final constructor inventory remains exactly two sites:

```text
tests/integration/memory/test_sql_memory.py:126
apps/core/src/tuntun_core/bootstrap/action_memory.py:679
```

Both inject mandatory real authentication and a direct writer sharing the exact
existing approval repository/signer. Production retains the accepted child
decision/history wiring. Positive direct fixtures use the real
start/verify/consume ceremony and close their owned factory; lower repository and
deliberate early-denial `_auth` cases remain synthetic. A direct decision failure
does not roll back the fixture's separately committed prior grant consumption.

Final six-path hashes are:

```text
e055b1cffe28937215853ca94e7b0b855a36a4101fe64e8d90c1773cfe3d1dcc  apps/core/src/tuntun_core/services/memory/direct_approval_history.py
25d04479e0361f203a7f33aacb062310cbc31406e4c698676f415eae8ead15d7  tests/unit/memory/test_direct_approval_history.py
5cd8d2ef51c9e6a7fe23b11570806dc1ac3466c3086d91280ee74d27f38c20ab  tests/integration/memory/test_direct_memory_approval_history.py
e946a276dc1d9f75253684e28c775342aa66fdff2f7c4701b5f01549583d9395  apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
9d69a3dbae50af2c9b0c54823e0bd62ba74deb6e399c1607f7fa20ea321f7c67  apps/core/src/tuntun_core/bootstrap/action_memory.py
4411d38e8fba5c271649e5076b3e7ebf0005c01aa790756e399aa9db53fbaef3  tests/integration/memory/test_sql_memory.py
```

All named test and static commands reached terminal state. There are no live
terminal/session handles. The six source/test paths are frozen for independent
review. No Git, install, network, live-system, credential, VPN, or robot action
was performed.
