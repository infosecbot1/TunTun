# Current scope discovery — applied-source review

2026-09-24. Independent source-only review of the actual workspace production
changes and `tests/integration/storage/test_owner_lockout_current_scope.py`.
No Python edits, imports, tests, native runtime, network, Git, or installed-system
operations were performed. Only this Markdown report was written. Reported RED,
test, and type-check outcomes are not used as evidence for this source verdict.

## Verdict

No blocking correctness finding or concrete test-oracle flaw in this discovery
slice. The applied production code matches the reviewed scope-discovery proposal.
No additional matrix expansion is requested.

## Applied production checks

Production paths below are relative to `apps/core/src/tuntun_core/`.

- `services/auth/owner_lockout_ports.py:213` adds the exact household/owner input
  and derived `OwnerLockoutScope` return to the existing lease protocol. No caller
  expected scope, epoch, run locator, commitment, or provenance input was added.
- `deploy/owner_lockout_scope.py:102` rejects non-exact originals, invalid exact
  identities, an original other than the bound one, missing acquired store, and
  denied custody before native installed-context or SQL lookup. It obtains signed
  installation records through the existing locked verification path, obtains
  current generations through this same original, and derives the full scope from
  those authorities. It uses only constructor-controlled `_provenance`.
- `adapters/sqlcipher/owner_lockout_repositories.py:151` preserves the actual
  restore/database/native-original check, strict ownership singleton, enrolled
  state, canonical intent/digest, closure, household and owner comparison, then
  reads the existing exact current-owner projection. No expected generation is
  invented. The wrapper at `:175` forwards the same values used before extraction.
- `deploy/owner_lockout_scope.py:145` retains the prior frozen-scope comparison
  behavior, including full derived-scope equality. Discovery does not weaken
  the old method into accepting stale run scope.
- This read path allocates no alternate original and performs no SQL writes,
  epoch initialization, commit, rollback, or cleanup. The existing caller still
  owns acquisition, binding, lifetime, and positive release.

## Actual test oracles

The module contains eight cases after parameterization: positive full scope,
changed current generation plus old-comparison denial, two foreign identities,
two real authority mutations, wrong genuine original, and genuine DPoP followed
by scope/qualification composition.

`_read_scope_readonly` at line 38 checks complete user-table SQL images inside
the active original before caller rollback, plus the post-release image. It also
checks the exact lease-bound original, retained ownership lease during reading and
original close, allocation count, same allocating worker, and positive original
release before ownership unlock. Rollback cannot hide a write from the in-original
comparison. The accepted wrong-original case accounts separately for its one
deliberate never-entered allocation and closes that exact allocation.

The generation case at line 105 changes the real SQL owner generation and proves
the newly observed generation differs from the frozen run while all other scope
fields match. It also demands the exact old-comparison rejection. Thus equality
with the initial fixture scope is not the sole discovery oracle.

The authority cases at line 158 mutate a genuinely signed isolated ready record
or the actual SQL closure, assert the intended affected state, and demand the
specific rejection. The wrong-original case at line 201 replaces native-context
and SQL lookup with failing sentinels, so rejection cannot be satisfied by entering
either lookup and failing later. The ordinary positive paths do not replace the
scope reader or its verification authorities.

The composed case at line 242 uses the existing actual replacement/login/signed
DPoP producer helpers, then passes the **returned** `actual_scope` directly to
`original.owner_lockout.require_current_qualification_in_uow` on the same original.
It compares the result with the genuine qualification. No qualification receipt
or discovered scope is fabricated in the new module. Fixture provenance is
explicitly retained as `offline_fixture` with the permitted null setup request.

## Custody and eligibility boundary

The reused `_leased_original` in
`tests/integration/storage/test_owner_lockout_closed_scope.py:90` enters the genuine
original through `owner_original` and then binds it to the already-held lease.
The new tests therefore establish an active bound-original read and release order;
they do **not** establish production binding/retention before original entry or
the future family writer's entry-failure custody. That future shared scope must
acquire ownership and bind/retain the actual original before entering it, for both
identity and prepared-action writers. This limitation does not invalidate the
current reader tests or require pretending this slice implements that scope.

The applied discovery is suitable for trusted already-owned non-onboarding
`installed_intact` scope; its permitted null setup request is not a blanket
onboarding dependency. Production guard construction must preserve trusted
provenance and the existing family authorization checks. Neither this source review
nor the isolated fixture tests establish attended onboarding or completed family
writer/production integration.

## Superseding correction: closure test arrangement

The earlier unqualified statement that there was no test-oracle flaw, and the
paragraph describing a successful mutation of the actual SQL closure, were
incorrect. I had not checked that mutation against the ownership transition
trigger. The initial full run is preserved in `current_scope_green-result.json`,
chunk `a152c8`: **7 passed, 1 failed**, exit 1. The failing closure case attempted
an `UPDATE` of an already `closed_enrolled` row and received `IntegrityError:
installation ownership transition invalid` during its arrangement, before calling
the reader. It supplied no reader-denial evidence for that case.

I have now read `apps/core/migrations/versions/0024_installation_ownership.py`.
Its transition trigger at line 63 permits updates only from `unavailable` or
`eligible`, and also requires a revision increment. A closed-to-closed mutation
is therefore forbidden even if the revision were incremented. This was a test
arrangement error; the production discovery implementation required no correction.

The corrected actual test at
`tests/integration/storage/test_owner_lockout_current_scope.py:158` invokes the
existing `_alter_signed_fixture(case, "closure")`. That helper changes the genuine
isolated external `closed.json` fence's operation identifier under its existing
ownership lock (`test_owner_lockout_closed_scope.py:225`), preserving the enrolled
reason and canonical fence shape. The test proves all actual SQL images remain
unchanged, then calls the real discovery method and requires the specific
`owner_lockout_closed_scope_mismatch`. This exercises the intended external-fence
versus immutable SQL-closure comparison without disabling the trigger or bypassing
the reader. The ready-epoch variant continues using a genuinely signed changed
ready record. No new source blocker was found in this correction.

Saved successor evidence was inspected, not replayed: the complete corrected module
in `current_scope_corrected-result.json`, chunk `056fd1`, exits 0 with **8 passed**;
the inherited comparison module in `current_scope_inherited-result.json`, chunk
`049f62`, exits 0 with **15 passed**. The initial failed run remains failed and is
not counted as an all-green predecessor or added to these successor counts. The
earlier line references for the wrong-original and composed cases precede this
test-only shortening; the production and custody-boundary conclusions are unchanged.
