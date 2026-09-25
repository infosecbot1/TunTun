# Shared identity/action mutation ownership Implementation Plan

ROOT RELEASE: adopted under delegated small internal design authority after
complete main-read67014b and source/fixture self-review621821/6dfa88/2bb9a7/2765d1.
The shared primitive preserves authority and adds exact factory recognition;
no public policy/capability or transaction owner changes. Exact FOUR named
source/test paths are released to spec_plan after the dispatch message. Their
beforecopies are verifieda8db9b in owner-approval-identity-scope-before.sha256.
The fifth captured identity-history test stays READ/RUN ONLY, unchangedc164639d.
Use subagent-driven development in this session; source implementation/review
and fresh gates remain mandatory. All Task2 dependencies are frozen/accepted;
no root live handles. Spec_plan owns the sole SQL lane during this repair.
The read-only/wait instructions below describe the original authoring checkpoint
and are superseded only for the four explicitly released paths.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task after explicit root source/lane release. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let actual identity services recognize an action-owned UoW only for the
same task and exact configured factory, without weakening their exact-UoW guards.

**Architecture:** One internal MutationScopeAuthority in the existing transaction
scope module owns the existing module ContextVar. Its immutable record adds exact
factory identity; both existing scope classes delegate ownership operations to it.
Identity retains its typed facade and special post-open failure cleanup.

**Tech Stack:** Existing Python asyncio/contextvars/typing, pytest, private
SQLCipher integration fixtures. No dependencies or migration.

## Global Constraints

- Source READ-ONLY until root explicitly releases exact paths and test lane.
- Preserve task+exact-factory+UoW identity; no equality/structural factory matching.
- Preserve identity _SqlIdentityMutationContext post-open cleanup and service guards.
- No auth/provider/schema changes, private ContextVar patching, borrowed transaction,
  optional permissive fallback, or removal of checks.
- Both scope opens reject any active same-task/copy ownership before factory acquisition;
  activation rechecks; cleanup resets tokens even cancellation.
- Wrong-factory failure must be distinct from absence and must not be swallowed by
  EnrollmentService._active_uow_or_none.
- Preserve current absent/copied/nested error vocabulary; no implicit commit.
- Apply_patch only; no Git writes, installs, network/live/credentials operations.
- Root coordinates sole heavy SQL lane. Preserve Task2/Task4 and all other freezes.

## Decision / alternatives

Adopt shared factory-bound ownership, not enrollment-specific borrowing. A second
transaction would violate atomic enrollment/event rollback. Removing the service
scope guard would admit unrelated UoWs. A borrowing wrapper would need the same
factory/task authority plus extra provider wiring and bidirectional nesting state.
None is smaller than the common primitive. Public APIs and enrollment result
carrier remain unchanged. No container edit is needed: container.py:3739 passes
the actual async factory via a typing cast (not a runtime wrapper), while action
and owner Atomic scopes receive that same object.

## Exact proposed ownership

Modify only these four existing files after root captures beforecopies:

1. `apps/core/src/tuntun_core/services/transactions/mutation_scope.py` — common
   primitive and Atomic delegation.
2. `apps/core/src/tuntun_core/services/identity/runtime.py` — remove instance-local
   ownership record/context; delegate to common authority; retain identity context.
3. `tests/unit/transactions/test_mutation_scope.py` — cross-scope/factory/task/
   cancellation/activation tests using its existing ScopeProbeFactory fixture.
4. `tests/integration/identity/test_subject_revocation_handlers.py` — preserve and
   extend post-open activation cleanup and real SQL scope ownership tests.

READ/RUN unchanged `tests/unit/identity/test_enrollment.py` exact-UoW negatives
and `tests/integration/actions/test_owner_approval_identity_history.py` real3-case
integration. No fixture edit is preauthorized to make those pass. If source
typing or real fixtures require a fifth path, stop and obtain exact authority.

## Task 1: Failing ownership regressions

**Consumes:** existing AtomicMutationScope(factory), SqlIdentityMutationScope(factory),
ScopeProbeFactory active/persisted/rollbacks counters and require_active_uow APIs.
**Produces:** behavioral RED on currently separated identity/Atomic ownership and
Atomic's currently unbound factory lookup. Missing imports are not RED.

- [ ] Append a counted callable wrapper and these exact parameterized tests to the
  unit scope module (import SqlIdentityMutationScope; do not modify conftest):

```python
class CountedFactory:
    def __init__(self, delegate):
        self.delegate, self.calls = delegate, 0

    def __call__(self):
        self.calls += 1
        return self.delegate()

    def __eq__(self, other):
        return True  # identity, never permissive equality, must govern ownership


@pytest.mark.asyncio
@pytest.mark.parametrize("outer_type", [AtomicMutationScope, SqlIdentityMutationScope])
@pytest.mark.parametrize("reader_type", [AtomicMutationScope, SqlIdentityMutationScope])
async def test_shared_scope_exact_factory_and_nested_admission(
    async_uow_factory, outer_type, reader_type
):
    factory = CountedFactory(async_uow_factory)
    other_factory = CountedFactory(async_uow_factory)
    outer, reader = outer_type(factory), reader_type(factory)
    wrong = reader_type(other_factory)
    kind = "atomic" if reader_type is AtomicMutationScope else "identity"
    async with outer.open() as uow:
        assert reader.require_active_uow() is uow
        with pytest.raises(RuntimeError, match="mutation scope factory mismatch"):
            wrong.require_active_uow()
        for nested in (reader, wrong):
            with pytest.raises(RuntimeError, match=f"nested {kind} mutation scope"):
                async with nested.open():
                    pytest.fail("nested body reached")
        assert factory.calls == 1 and other_factory.calls == 0
        assert async_uow_factory.active == 1
        assert async_uow_factory.persisted == 0
    assert async_uow_factory.active == 0 and async_uow_factory.persisted == 0
    assert async_uow_factory.rollbacks == 1
    with pytest.raises(RuntimeError, match="no active atomic mutation scope"):
        reader.require_active_uow()


@pytest.mark.asyncio
@pytest.mark.parametrize("outer_type", [AtomicMutationScope, SqlIdentityMutationScope])
@pytest.mark.parametrize("child_type", [AtomicMutationScope, SqlIdentityMutationScope])
async def test_copied_cross_scope_context_never_acquires_factory(
    async_uow_factory, outer_type, child_type
):
    factory = CountedFactory(async_uow_factory)
    outer, child_scope = outer_type(factory), child_type(factory)
    kind = "atomic" if child_type is AtomicMutationScope else "identity"

    async def child():
        with pytest.raises(RuntimeError, match="no active atomic mutation scope"):
            child_scope.require_active_uow()
        with pytest.raises(RuntimeError, match=f"copied {kind} mutation scope authority"):
            async with child_scope.open():
                pytest.fail("copied child acquired authority")

    async with outer.open() as uow:
        task = asyncio.create_task(child())
        try:
            await task
        finally:
            if not task.done():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        assert factory.calls == 1
        assert outer.require_active_uow() is uow
```

- [ ] Add exception/cancellation tests for BOTH outer scope classes. Same-factory
  opposite-class reader must work inside the owner task, and be absent after exit
  in that SAME task. For ordinary exceptions raise one sentinel RuntimeError in
  body and assert caught object identity, zero persisted, active0, rollbacks1.
  For cancellation use the following protected ownership pattern (parameterized
  scope/reader creation is identical to the tests above):

```python
entered = asyncio.Event()
task = waiter = None

async def mutation():
    try:
        async with outer.open() as uow:
            assert reader.require_active_uow() is uow
            entered.set()
            await asyncio.Future()
    finally:
        with pytest.raises(RuntimeError, match="no active atomic mutation scope"):
            reader.require_active_uow()

try:
    task = asyncio.create_task(mutation())
    waiter = asyncio.create_task(entered.wait())
    done, _ = await asyncio.wait({task, waiter}, timeout=5,
                                return_when=asyncio.FIRST_COMPLETED)
    if task in done:
        await task
        pytest.fail("mutation exited before cancellation barrier")
    assert waiter in done
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
finally:
    for owned in (task, waiter):
        if owned is not None and not owned.done():
            owned.cancel()
    await asyncio.gather(*(x for x in (task, waiter) if x is not None),
                         return_exceptions=True)
assert async_uow_factory.active == async_uow_factory.persisted == 0
assert async_uow_factory.rollbacks == 1
```

- [ ] Run ONLY the unit scope module after root releases imports:
  `.venv/bin/python -m pytest tests/unit/transactions/test_mutation_scope.py -q --tb=short`.
  Record failures: current same-factory cross-class lookup reports absence;
  Atomic wrong-factory lookup incorrectly succeeds; copied identity open currently
  is not rejected by the instance-local early check. Record actual output, not
  expected counts. Existing integration3fail57150→e1e679 is separate genuine RED.

## Task 2: Shared primitive and two delegates

**Produces:** internal `MutationScopeAuthority(factory: object, *, kind:
Literal["atomic", "identity"])` with `reject_active() -> None`,
`activate(uow: AsyncUnitOfWorkProtocol) -> MutationScopeToken`,
`clear(token: MutationScopeToken) -> None`, and
`require_active_uow() -> AsyncUnitOfWorkProtocol`. Factory object is captured,
never called by this primitive. `MutationScopeToken` is a typed ContextVar token.

- [ ] In mutation_scope.py retain imports/protocol; add Token and Literal imports,
  replace the ownership record/helper with this complete shared implementation:

```python
@dataclass(frozen=True, slots=True)
class _MutationAuthority:
    uow: AsyncUnitOfWorkProtocol
    owner: asyncio.Task[object]
    factory: object

type MutationScopeToken = Token[_MutationAuthority | None]

_CURRENT_MUTATION: ContextVar[_MutationAuthority | None] = ContextVar(
    "tuntun_current_atomic_mutation", default=None
)

class MutationScopeAuthority:
    def __init__(self, factory: object, *, kind: Literal["atomic", "identity"]) -> None:
        self._factory = factory
        self._kind = kind

    def _owner(self) -> asyncio.Task[object]:
        try:
            current = asyncio.current_task()
        except RuntimeError:
            current = None
        if current is None:
            message = ("identity mutation scope requires an asyncio task"
                       if self._kind == "identity" else "no active atomic mutation scope")
            raise RuntimeError(message)
        return current

    def reject_active(self) -> None:
        owner = self._owner()
        active = _CURRENT_MUTATION.get()
        if active is not None:
            if active.owner is owner:
                raise RuntimeError(f"nested {self._kind} mutation scope")
            raise RuntimeError(f"copied {self._kind} mutation scope authority")

    def activate(self, uow: AsyncUnitOfWorkProtocol) -> MutationScopeToken:
        self.reject_active()
        return _CURRENT_MUTATION.set(_MutationAuthority(uow, self._owner(), self._factory))

    def clear(self, token: MutationScopeToken) -> None:
        _CURRENT_MUTATION.reset(token)

    def require_active_uow(self) -> AsyncUnitOfWorkProtocol:
        active = _CURRENT_MUTATION.get()
        try:
            owner = self._owner()
        except RuntimeError:
            raise RuntimeError("no active atomic mutation scope") from None
        if active is None or active.owner is not owner:
            raise RuntimeError("no active atomic mutation scope")
        if active.factory is not self._factory:
            raise RuntimeError("mutation scope factory mismatch")
        return active.uow
```

- [ ] Keep AtomicMutationScope's existing factory annotation; set
  `self._authority = MutationScopeAuthority(factory, kind="atomic")` in init.
  Replace only its open/read bodies:

```python
@asynccontextmanager
async def open(self) -> AsyncIterator[AsyncUnitOfWorkProtocol]:
    self._authority.reject_active()
    async with self._factory() as uow:
        token = self._authority.activate(uow)
        try:
            yield uow
        finally:
            self._authority.clear(token)

def require_active_uow(self) -> AsyncUnitOfWorkProtocol:
    return self._authority.require_active_uow()
```

Activation is inside the real context so its rejection invokes that context's
exit. Clearing occurs synchronously before any awaited exit/cleanup. No new
commit, rollback, factory, lock or auth lookup. Remove now-unused _current_task.

- [ ] In identity/runtime.py import MutationScopeAuthority/MutationScopeToken from
  transactions.mutation_scope, remove only `_ActiveIdentityScope` plus now-unused
  asyncio/ContextVar/Token imports. Keep `_uow_factory` and `_open_uow` unchanged.
  Replace the identity ownership methods with:

```python
# In existing __init__, after assigning self._uow_factory:
self._authority = MutationScopeAuthority(uow_factory, kind="identity")

def require_active_uow(self) -> IdentityUnitOfWork:
    return cast(IdentityUnitOfWork, self._authority.require_active_uow())

def _reject_nested_active(self) -> None:
    self._authority.reject_active()

def _set_active(self, uow: IdentityUnitOfWork) -> MutationScopeToken:
    return self._authority.activate(uow)

def _clear_active(self, token: MutationScopeToken) -> None:
    self._authority.clear(token)
```

The cast preserves its typed facade over an already configured identical factory;
it does not establish new runtime authority or replace service checks. Change
`_SqlIdentityMutationContext._token` annotation to `MutationScopeToken | None`.
Keep its existing __aenter__ activation-error unwind, cleanup-error note and
primary rethrow; keep __aexit__ token clear before underlying awaited exit.
No enrollment/consent/profile/service guard edits. Wrong factory message contains
neither accepted absence substring in enrollment.py:272–282, so it propagates.
Copied task read retains existing absence error; attempted fallback open rejects
the inherited ownership BEFORE calling its factory.

- [ ] Re-run the unit scope module; require all tests GREEN. Run scoped Ruff/format
  and strict mypy on the TWO production files. Fix typing without importing adapters
  or adding Any/fallback ownership paths.

## Task 3: Post-open cleanup / exact production regression

- [ ] Preserve existing real identity task-local and post-open rejecting-context
  tests in `test_subject_revocation_handlers.py:348–409`. Add a parameterized
  cleanup failure version using the same `_PostOpenRejectingMutationScope` wrapper:
  its second factory context calls ordinary `_LeakTrackingUowContext.__aexit__`
  (sets closed/logs RuntimeError), then raises RuntimeError("exit fault") or
  asyncio.CancelledError("exit fault"). Do not patch any ContextVar/private token.
  Assert the caught primary remains nested identity RuntimeError, second UoW
  closed/exited exactly once, note contains cleanup type/message, first scope still
  returns its exact UoW, and outer exit leaves no authority. Code for the second
  context's exit override and decisive assertion:

```python
async def __aexit__(self, exc_type, exc, traceback):
    await super().__aexit__(exc_type, exc, traceback)
    raise cleanup_type("exit fault")

with pytest.raises(RuntimeError, match="nested identity mutation scope") as raised:
    async with _SqlIdentityMutationContext(scope):
        pytest.fail("activation must reject")
assert "cleanup failure after rejected activation" in raised.value.__notes__[0]
assert cleanup_type.__name__ in raised.value.__notes__[0]
assert scope.require_active_uow() is outer_uow
```

Use the existing factory's `contexts` list to choose only its second context for
this override; outer context remains ordinary. `scope` is the existing test-only
early-rejection wrapper, not a production bypass or shared-state patch.

- [ ] Add Atomic post-open activation witness to the unit scope module: a test
  callable context enters its ordinary counted probe context, then explicitly
  enters a second Atomic scope before returning the first UoW. Outer activation
  must reject nested atomic ownership. Its context exit unwinds second scope then
  first probe in finally. Assert both probe exits, no commit, no active authority.
  This exercises actual __aenter__ reentrancy without monkeypatching authority:

```python
@asynccontextmanager
async def entering_factory():
    async with first_factory() as uow:
        async with AtomicMutationScope(second_factory).open():
            yield uow

with pytest.raises(RuntimeError, match="nested atomic mutation scope"):
    async with AtomicMutationScope(entering_factory).open():
        pytest.fail("post-open authority was overwritten")
assert first_factory.calls == second_factory.calls == 1
assert async_uow_factory.active == async_uow_factory.persisted == 0
assert async_uow_factory.rollbacks == 2
```

Add the `asynccontextmanager` import; first_factory and second_factory are separate
CountedFactory wrappers over the same existing probe factory. Author this witness
before Task2 source edits so original missing activation recheck produces RED.

- [ ] In existing real-SQL identity scope test, instantiate both Atomic and identity
  scopes over exact `uow_factory`; inside each scope assert both readers return the
  same exact UoW, copied tasks cannot read/open either, and factory identity mismatch
  propagates. Close the actual factory in finally (including assertion failures).
  Use a counted wrapper ONLY as a distinct wrong-factory identity with zero calls;
  do not replace the working configured factory for either positive scope.

- [ ] Preserve/run unchanged enrollment exact-UoW guard tests, including request,
  cancel, capture/calibration/complete mismatch negatives. Run the real3 identity
  history tests unchanged: their original provider service guard failure must
  disappear through shared authority, not fixture context injection. Generated
  UUID/event, failed-insert rollback and detached association must all pass.

## Verification commands / handoff

After source freeze and root's exclusive SQL release, run the bounded modules
sequentially (root may combine once for efficiency, never parallel heavy lanes):

```sh
.venv/bin/python -m pytest tests/unit/transactions/test_mutation_scope.py tests/unit/identity/test_enrollment.py -q --tb=short
.venv/bin/python -m pytest tests/integration/identity/test_subject_revocation_handlers.py tests/integration/actions/test_owner_approval_identity_history.py -q --tb=short
.venv/bin/python -m pytest tests/integration/identity/test_enrollment_sql.py tests/integration/identity/test_consent_revocation.py tests/integration/identity/test_profile_revocation.py -q --tb=short
.venv/bin/python -m pytest tests/integration/actions/test_owner_approval_action_history.py tests/integration/storage/test_owner_memory_mutations.py tests/contract/test_dependency_direction.py -q --tb=short
.venv/bin/ruff check apps/core/src/tuntun_core/services/transactions/mutation_scope.py apps/core/src/tuntun_core/services/identity/runtime.py tests/unit/transactions/test_mutation_scope.py tests/integration/identity/test_subject_revocation_handlers.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/transactions/mutation_scope.py apps/core/src/tuntun_core/services/identity/runtime.py tests/unit/transactions/test_mutation_scope.py tests/integration/identity/test_subject_revocation_handlers.py
.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-identity-scope-repair-mypy apps/core/src/tuntun_core/services/transactions/mutation_scope.py apps/core/src/tuntun_core/services/identity/runtime.py
```

Expected final result: all chosen tests/static gates pass; report actual counts,
warnings/inherited diagnostics and complete terminal outputs, not an invented
expected count. No installs, commits or broad repeated inventories. Preserve
beforecopy-relative four-file packet and hashes; root independently reviews and
verifies before acceptance. This is one bounded component, not full Task3 or
approval GET completion. Execution choice is already root-controlled: await root
approval/release rather than spawning work or starting tests from this plan.

## Self-review

Task+factory exactness, identity/Atomic both-direction nesting and copied contexts
are covered; factory admission is checked before acquisition and after enter.
Service exact-UoW guards remain unchanged and separately exercised. Factory error
cannot become absence. Cancellation resets ownership without implicit commit;
identity activation cleanup retains original error/notes. Production manifest is
two files, no composition/authority/provider/schema change. Tests include real
previously failing enrollment/event paths and shared identity regressions.
No source/test/import/execution was performed while writing this plan.
