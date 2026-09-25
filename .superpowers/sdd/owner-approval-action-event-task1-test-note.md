# Action-event Task1 — tests-only authoring checkpoint

## Root main-read and static correction (current)

Root fully main-read the386-line new semantic module and184-line storage append
(6c782d), actual shared helper462+ and production fixture74+ (588add/920f91/b5d8b9).
AuthContext's strict Python-mode assurance is an enum, not a wire string; root
changed the authored fixture to AssuranceLevel.CONFIRMED before execution. This
is source-grounded fixture correction, not a behavioral RED or production change.

Only these two tests were formatted. Ruff/format33fb20 passed; neither module was
imported or executed. Fresh0816b0 hashes:

- semantic test31b9f65d30dcefb34b2d0c68e5c682b714128e0c2891477d0236edec272b7224
- storage test874e0b00a896ec0dbb3b30283b1528cb4855b54cb7ace515e93a53307037eeb3

The original32324-byte storage prefix still compares byte-identical to its exact
50055acc beforecopy. Independent tests-only review is pending. Source/callable/
SQL release is still withheld while the pure projection/C2 correction runs.
Earlier hashes below describe the author's pre-static checkpoint only.

Status: authored, not imported, collected, formatted, executed, or accepted. No
behavioral RED/GREEN claim. Production service and paired-read APIs are intentionally
not implemented in this task. Root must release the callable/source and SQL lane
before execution. No source or existing fixture edits were made.

## Exact ownership and preservation

- NEW `tests/unit/actions/test_approval_history.py`:
  `6bb21ec4ede834a5ba5f1946fd586492e31f52a665f44a163cff67740be3a54e`.
- APPENDED `tests/integration/storage/test_owner_approval_event_storage.py`:
  `92d5c0e15eac2096c062937436228a71739ce5ec028e611c54a38edd1f60c146`.
- This note only; no other writes.

The first 32,324 bytes of the storage module hash to
`50055acc1209faff27c27d30cc3307e03d73f616c42bf6ff1ecdd7bd40e7a32c`, exactly
the preserved beforecopy. All old tests/imports/helpers are byte-preserved.
Read-only verification chunk `d6ece7` exit0 records both hashes. BSD `cmp` earlier
reported EOF on the shorter beforecopy, so the explicit prefix hash is the
preservation evidence, not that ambiguous compound-command status.

## Authored matrix

Storage uses the existing actual SQLCipher production fixture and real staging,
request/event signer and repository. Added action/memory sync and async exact
original-pair positives with a coexisting closure; sync converts equality to a
primitive within the worker rather than leaking dataclasses through its facade.
Async watches exactly one real `run_sync`, checks all three openers run on the
caller thread, and captures SQL with a finally-removed listener to require actual
SELECTs and no writes. Canonical marker0 is reached through legal transactional
request deletion/source-marker update and rolled back.

The negative matrix covers missing decision, closure-only, bad decision,
malformed opposite closure, validly signed wrong request commitment, source scalar
drift, marker0 with retained evidence, and missing format1 request, in both
namespaces. It captures damaged bytes before the read, checks no repair writes,
and verifies original request/event bytes after rollback. It does not bypass FKs
or immutability triggers. Existing accepted storage tests retain additional
key/purpose/cross-parent envelope coverage.

Semantic tests use real frozen request/evidence constructors, real signer,
ValidatedActionProposal/ActionBinding/AuthContext and StagedActionProposal.
The strict scripted storage port checks UoW identity, exact expected key/household,
records named calls, and rejects unexpected operations. It is not a fake current
authentication service. An opaque caller-owned UoW makes SQL/commit/rollback
ownership an error rather than silently succeeding.

Cases cover initial request-only preflight, local/external fixed event mapping,
exact original grant and consumed/reviewed time, canonical legacy skip, propagated
authentication error, staged request actor/generation/household/action/resource/
parameter/session/turn/idempotency/policy/origin/time mismatch, all ordinary auth
binding fields plus parameter commitment, forged auth model-copy revalidation,
claim/receipt/enrollment exclusivity, exact local identity enrollment ID and missing
ID denial, replay without any retry-auth parameter, original actor/workflow/
enrollment/cause mismatch, and no write on denial/replay.

## Source review of controlling corrections

The root's initial preflight correction is necessary. Existing authenticated
proposal reload is not an authenticated approval-request read. The repository's
`require_existing_request_in_uow` currently performs that separate read/open;
recording only after local execution cannot establish zero earlier consumption
or provider calls. The semantic preflight test requires no existing decision and
no write; later coordinator integration must prove placement before consumption
and provider calls. These unit tests do not claim that future placement is done.

The root's manifest correction is also concrete: paired reads belong in the
existing event-storage module; direct executor return assertions must separately
move to the new carrier contract. Only the former is owned here. No executor,
carrier, authentication, coordinator or composition file was changed.

Actual `AuthContext` validates grant-backed source/subject shape, while
`LocalAuthenticationService.require_consumed_context_in_uow` loads the original
grant and checks its exact binding/current authority. The new semantic service
must consume that supplied context, not replace this authority with a clock,
grant lookup stub or invented grant. Unit contexts test semantic mapping only;
actual consumption provenance remains the later connected coordinator gate.

No blocking API gap found. Runtime fixture validity, static/style results and
behavioral assertions remain unverified until release; missing imports are not
RED. No live command handles exist: all inspection/apply-patch calls terminated.

## M2 bounded static-only correction

At root's explicit release, added source restoration oracles ONLY within the
appended paired-read section. The new read helper selects only the source marker
plus action policy_version / memory sensitivity, using bound identity parameters;
it reads no encrypted body and does not alter schema/FKs/triggers. Canonical
legacy now proves marker1→0 inside the transaction and original marker/scalar
restoration after rollback. Every negative captures source values before damage,
proves the intended source-drift/marker mutations actually changed those values,
checks the failed read did not repair them, and compares the original values after
actual UoW exit. Other negative cases explicitly keep the source values unchanged.

No imports, collection, pytest or SQL ran. Scoped static commands only:

```sh
.venv/bin/ruff format tests/integration/storage/test_owner_approval_event_storage.py
.venv/bin/ruff check tests/integration/storage/test_owner_approval_event_storage.py
.venv/bin/ruff format --check tests/integration/storage/test_owner_approval_event_storage.py
```

Terminal exit0 evidence: format `0d45cd`; Ruff `8da946` all checks passed;
format-check `66fe70` one file already formatted. Final `6c5346` verifies original
32,324-byte prefix still hashes to `50055acc1209faff27c27d30cc3307e03d73f616c42bf6ff1ecdd7bd40e7a32c`.
Current full storage test SHA256:
`2bac229007e195e1b3a34eb8484137ba52f8cb3c692bfc1995c8494b816f80c8`.
Earlier hashes above are historical checkpoints; the independently released
semantic unit module has its current evidence in the service task report.
All handles terminal; module frozen awaiting explicit paired-port/repository and
SQL release. M2 is authored and statically checked, not yet behaviorally proven.
