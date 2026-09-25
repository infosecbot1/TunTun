# Same-owner search capture/native-drainage Implementation Plan

> **For agentic workers:** Use `superpowers:subagent-driven-development` or `superpowers:executing-plans` only after ROOT reviews and releases the exact slice. ROOT alone edits or executes Python. This document supplies a complete first patch and a deliberately separated successor boundary; it does not enable an incomplete capture phase.

**Goal:** Add an opt-in same-owner real subject/session capture with positively observed native drainage, without starting an owned search operation.

**Architecture:** Reuse the accepted owner custody's exact engine, factory, process lease, epoch, identity services and budget guard. First expose the two minimal existing-subject helper seams needed to root its real session before awaits; then integrate one retained aggregate and proof-only terminal gate into the sole owner finalizer. Do not duplicate a capture implementation or enable its view before that gate exists.

**Tech Stack:** Existing Python pytest fixtures, actual `SessionManager`/`TurnCoordinator`, production subject source and owner-original SQL observation; no new dependency or production behavior.

## Global constraints

- Source-only proposal: no Python/import/runtime, engine/lease/native acquisition, source edit, Git, network, installed state, cleanup or permission change was performed.
- Parent requested Markdown artifact location overrides the writing-plans default. No skill-proposed Git commit or automatic execution is authorized.
- Controlling design: `post-process-search-next-design.md` (`fc6a22d5…`) and independent `post-process-search-next-review.md`. Source helper baseline: `tests/fixtures/search_subject_capture.py` (`ec8a488ebf0e058d3433c3bee4d7d2595cadd67b68063a42c203f3173fa33759`).
- The initial native witness must never call `handoff.begin`, create an operation record, issue start/reservation/route/receipt permits, or manufacture cleanup success. The full original interrupted singleton and actual Gate B producer remain required and outstanding.
- The unapproved audit-source choices were already asked once; this work neither repeats the question nor infers approval.
- Preserve all existing fixture phases, factory identity, registration order, native observation, lease-through-unlink/release order and sole finalizer. No test-local factory/engine close or second native owner.

## Scope decision: two reviewable slices, not one large lifecycle patch

The first patch below is complete and independently testable: two new **test-helper-only** inputs and ten finite no-native construction controls. It does not compose a new authority, mutate production, expose a capture-compatible accepted phase or claim positive cleanup. Its input seams are needed by the next real aggregate, and their partial-setup behavior can be rejected independently of that aggregate's teardown design. This revision addresses independent review `3b4f85aab8ff7c87b905c53b182d8a6116695fc41fac96715570bf6405453372`; the earlier six-control version is superseded.

The second slice must be proposed and reviewed as one complete unit: retained aggregate + actual task observers + optional fixture phase + finalizer gate + finite controls + genuine accepted native positive. Splitting its view publication from its gate would expose unproved cleanup and is prohibited. This document does not supply an incomplete implementation of that second slice.

## Slice 1: real budget input and synchronous pre-await rooting

**Files:**

- Modify only `tests/fixtures/search_subject_capture.py`: `prepare_existing_search_subject_capture` and its `existing_search_subject_capture` wrapper.
- Create `tests/unit/test_search_existing_capture_seams.py` below.
- Do not modify owner support/custody, production, the random-subject helper, borrowed helper, closer, or existing consumers.

**Interfaces:**

- Add keyword-only `budget=None` and `on_capture=None` to both existing-subject entries, preserving every old default.
- `budget` is forwarded unchanged to the real `TurnCoordinator`. Only omitted/None retains the existing `_Budget()` for legacy helper consumers. The future accepted phase must always pass its exact `case.budget_guard`, and independently prove that identity; this optional legacy fixture seam is not an optional production/family authorization dependency.
- `on_capture(capture) -> None` is synchronous. When selected, reject noncallables and recognizable coroutine/async-generator functions or async callable instances before construction; then require the default loop task factory. The callback runs inside the existing sticky setup-error guard, immediately after `_CAPTURE_FIXTURE_CUSTODY.append(capture)` and before the first await, key read, original allocation or session admission. The caller can retain that exact capture and install observers on its real session/coordinator.
- Bind the callback result before rejecting non-None. Only an **exact native `CoroutineType` positively in `inspect.CORO_CREATED`** is closed synchronously, without executing its body, to avoid an unawaited-coroutine warning. Do not call `.close()` on a started/closed coroutine, task, future, generator or arbitrary awaitable; do not await, schedule or cancel any result. Every non-None result still raises the same invalid-return `TypeError`, retained after registration. Unsupported nonclosed values remain referenced by the retained exception's frame/local result, not silently discarded or reported drained. This never-started Python-coroutine disposal is not native resource cleanup or session success.
- A callback exception or invalid return follows the existing exact error retention path. It does not undo the capture registration or imply that setup was clean. Validation failure before construction creates no capture/session and remains an ordinary caller setup failure.

- [ ] ROOT first adds only the complete unit module. Run its explicit module under the existing no-native unit runner. Against the unchanged helper, the **source-predicted** result is nine unsupported-new-keyword failures plus the one passing `legacy_prepare` control, assuming collection succeeds. The original six alone predict five such failures and one legacy pass. These are setup-capability failures, not authentication/native-release failures; no RED has been observed for this proposal.
- [ ] ROOT reviews the actual RED and then applies the exact helper patch.
- [ ] ROOT reruns the same ten controls; run the existing no-native `tests/unit/test_search_process_custody_control.py` to preserve process-only rejection. No legacy native fixture is authorized by this slice.
- [ ] Independently compare the entire helper module against the baseline: only the two standard-library imports, two signatures, opt-in precondition/root callback/result handling, budget selection and wrapper forwarding may differ. Every SQL/profile/source/clock/session/exception/closer statement otherwise remains unchanged.
- [ ] ROOT records terminal outputs and source pins. Slice 1 completion claims only the construction seams, not a capture/native capability.

### Complete helper patch

```diff
*** Begin Patch
*** Update File: tests/fixtures/search_subject_capture.py
@@
 import asyncio
+import inspect
 from contextlib import asynccontextmanager, suppress
@@
 from pathlib import Path
+from types import CoroutineType
 from uuid import UUID, uuid4
@@
 async def prepare_existing_search_subject_capture(
@@
     consent_evidence,
     expected_display_label,
+    budget=None,
+    on_capture=None,
 ):
@@
     assert bridge._slot is None and bridge._subject_preparation is None
     assert bridge._subject_source is None
+    if on_capture is not None:
+        if not callable(on_capture):
+            raise TypeError("search_capture_observer_callable_required")
+        observer_forms = (on_capture, getattr(type(on_capture), "__call__", None))
+        if any(
+            inspect.iscoroutinefunction(value) or inspect.isasyncgenfunction(value)
+            for value in observer_forms
+        ):
+            raise TypeError("search_capture_synchronous_observer_required")
+        if asyncio.get_running_loop().get_task_factory() is not None:
+            raise RuntimeError("search_capture_default_task_factory_required")
     privacy = tracker.authority
@@
     sessions = SessionManager(
         TurnCoordinator(
-            _Budget(),
+            _Budget() if budget is None else budget,
             _Reachy(),
             clock,
             privacy_authority=privacy,
@@
     _CAPTURE_FIXTURE_CUSTODY.append(custody)
     try:
+        if on_capture is not None:
+            observer_result = on_capture(custody)
+            if observer_result is not None:
+                if (
+                    type(observer_result) is CoroutineType
+                    and inspect.getcoroutinestate(observer_result) == inspect.CORO_CREATED
+                ):
+                    observer_result.close()
+                raise TypeError("search_capture_observer_must_return_none")
         async with asyncio.timeout(10):
@@
 async def existing_search_subject_capture(
@@
     consent_evidence,
     expected_display_label,
+    budget=None,
+    on_capture=None,
 ):
@@
         consent_evidence=consent_evidence,
         expected_display_label=expected_display_label,
+        budget=budget,
+        on_capture=on_capture,
     )
*** End Patch
```

Except for the two explicit standard-library imports, the repeated-context hunks above apply **within the named existing-subject functions only**. In particular the similar random-subject function must not gain a budget input, observer or precondition. The exact affected old function span is the baseline's `prepare_existing_search_subject_capture` through the wrapper, lines 399–554.

### Complete new no-native test module

```python
from __future__ import annotations

import asyncio
import inspect
import warnings
from types import CoroutineType, SimpleNamespace
from uuid import UUID

import pytest

from tests.fixtures import search_subject_capture as captures


class _StopBeforeNative(RuntimeError):
    pass


@pytest.fixture
def capture_model(monkeypatch):
    # Construction control models only. No engine, original, executor, native
    # privacy authority, process lease, real session or cleanup result exists.
    events = []
    epoch = UUID("00000000-0000-4000-8000-00000000ca01")
    clock = object()
    stop = _StopBeforeNative("modeled_original_entry_boundary")

    class ModelFactory:
        def __call__(self):
            events.append("original.allocate")
            return ModelOriginal()

    class ModelOriginal:
        async def __aenter__(self):
            events.append("original.enter")
            raise stop

        async def __aexit__(self, *args):
            raise AssertionError("failed entry must not invoke modeled exit")

    class ModelBridge:
        def __init__(self):
            self.clock = clock
            self.process_epoch = epoch
            self._slot = self._subject_preparation = self._subject_source = None

    class ModelPrivacy:
        def state_snapshot(self):
            return SimpleNamespace(process_epoch=epoch)

        def require_open(self):
            events.append("privacy.require_open")

    class ModelTracker:
        def __init__(self, authority):
            self.authority = authority

    class ModelAdmission:
        household_id = UUID("00000000-0000-4000-8000-00000000ca02")
        turn_id = UUID("00000000-0000-4000-8000-00000000ca03")
        context_session_id = UUID("00000000-0000-4000-8000-00000000ca04")
        one_turn_context = False

    class ModelCoordinator:
        def __init__(self, budget, reachy, selected_clock, *, privacy_authority, operations):
            events.append("coordinator.construct")
            self.budget, self.reachy, self.clock = budget, reachy, selected_clock
            self.privacy, self.operations = privacy_authority, operations

    class ModelSessions:
        def __init__(self, coordinator):
            events.append("sessions.construct")
            self.coordinator = coordinator

    monkeypatch.setattr(captures, "AsyncUnitOfWorkFactory", ModelFactory)
    monkeypatch.setattr(captures, "_SearchStatusBridge", ModelBridge)
    monkeypatch.setattr(captures, "PrivacyAuthorityStore", ModelPrivacy)
    monkeypatch.setattr(captures, "PrivacyOperationTracker", ModelTracker)
    monkeypatch.setattr(captures, "SessionAdmission", ModelAdmission)
    monkeypatch.setattr(captures, "TurnCoordinator", ModelCoordinator)
    monkeypatch.setattr(captures, "SessionManager", ModelSessions)
    monkeypatch.setattr(captures, "_CAPTURE_FIXTURE_CUSTODY", [])
    monkeypatch.setattr(captures, "task1_test_identity_keys", lambda: object())
    factory = ModelFactory()
    database = SimpleNamespace(factory=factory, additional_cleanup_errors=[])
    privacy = ModelPrivacy()
    values = dict(
        database=database,
        clock=clock,
        bridge=ModelBridge(),
        tracker=ModelTracker(privacy),
        admission=ModelAdmission(),
        originals=[],
        subject_id=UUID("00000000-0000-4000-8000-00000000ca05"),
        profile_source=object(),
        consent_evidence=object(),
        expected_display_label="Synthetic capture seam adult",
    )
    return SimpleNamespace(
        events=events,
        stop=stop,
        values=values,
        database=database,
        privacy=privacy,
        supplied_budget=[],
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("entry", ("legacy_prepare", "observed_prepare", "observed_context"))
async def test_existing_capture_preserves_budget_and_roots_before_setup(capture_model, entry):
    model = capture_model
    observed = []

    def observe(capture):
        model.events.append("capture.observe")
        assert captures._CAPTURE_FIXTURE_CUSTODY == [capture]
        assert capture.database is model.database
        assert capture.clock is model.values["clock"]
        assert capture.bridge is model.values["bridge"]
        assert capture.tracker is model.values["tracker"]
        assert capture.admission is model.values["admission"]
        assert capture.source_privacy is model.privacy
        assert capture.originals is model.values["originals"]
        assert capture.setup_originals == []
        assert capture.record is None and not capture.setup_complete
        assert "original.allocate" not in model.events
        coordinator = capture.sessions.coordinator
        assert coordinator.budget is model.supplied_budget
        assert coordinator.clock is model.values["clock"]
        assert coordinator.operations is model.values["tracker"]
        assert coordinator.privacy is model.privacy
        assert type(coordinator.reachy) is captures._Reachy
        observed.append(capture)

    kwargs = dict(model.values)
    if entry != "legacy_prepare":
        kwargs.update(budget=model.supplied_budget, on_capture=observe)
    with pytest.raises(_StopBeforeNative, match="modeled_original_entry_boundary") as raised:
        if entry == "observed_context":
            async with captures.existing_search_subject_capture(**kwargs):
                raise AssertionError("setup failure cannot yield a capture")
        else:
            await captures.prepare_existing_search_subject_capture(**kwargs)
    assert raised.value is model.stop
    assert len(captures._CAPTURE_FIXTURE_CUSTODY) == 1
    capture = captures._CAPTURE_FIXTURE_CUSTODY[0]
    assert capture.setup_error is model.stop
    assert model.database.additional_cleanup_errors == [model.stop]
    assert len(capture.setup_originals) == 1
    assert capture.finish_task is None and not capture.session_finished
    expected = ["privacy.require_open", "coordinator.construct", "sessions.construct"]
    if entry == "legacy_prepare":
        assert observed == []
        assert type(capture.sessions.coordinator.budget) is captures._Budget
    else:
        assert observed == [capture]
        expected.append("capture.observe")
    assert model.events == [*expected, "original.allocate", "original.enter"]


@pytest.mark.asyncio
async def test_existing_capture_observer_failure_is_sticky_before_original(capture_model):
    model = capture_model
    primary = RuntimeError("modeled_observer_failed")
    observed = []

    def fail(capture):
        assert captures._CAPTURE_FIXTURE_CUSTODY == [capture]
        observed.append(capture)
        raise primary

    with pytest.raises(RuntimeError, match="modeled_observer_failed") as raised:
        await captures.prepare_existing_search_subject_capture(
            **model.values, budget=model.supplied_budget, on_capture=fail
        )
    assert raised.value is primary
    assert captures._CAPTURE_FIXTURE_CUSTODY == observed
    assert len(observed) == 1
    capture = observed[0]
    assert capture.setup_error is primary
    assert capture.setup_originals == [] and capture.finish_task is None
    assert model.database.additional_cleanup_errors == [primary]
    assert model.events == ["privacy.require_open", "coordinator.construct", "sessions.construct"]


@pytest.mark.asyncio
async def test_existing_capture_requires_default_task_factory_before_construction(
    capture_model, monkeypatch
):
    model = capture_model
    observed = []
    loop = asyncio.get_running_loop()
    # Model only the getter's observation. Do not install or execute a task factory.
    with monkeypatch.context() as patch:
        patch.setattr(loop, "get_task_factory", lambda: object())
        with pytest.raises(RuntimeError, match="search_capture_default_task_factory_required"):
            await captures.prepare_existing_search_subject_capture(
                **model.values,
                budget=model.supplied_budget,
                on_capture=lambda capture: observed.append(capture),
            )
    assert observed == [] and model.events == []
    assert captures._CAPTURE_FIXTURE_CUSTODY == []
    assert model.database.additional_cleanup_errors == []


@pytest.mark.asyncio
async def test_existing_capture_rejects_observer_result_without_starting_setup(capture_model):
    model = capture_model
    with pytest.raises(TypeError, match="search_capture_observer_must_return_none") as raised:
        await captures.prepare_existing_search_subject_capture(
            **model.values, budget=model.supplied_budget, on_capture=lambda capture: object()
        )
    assert len(captures._CAPTURE_FIXTURE_CUSTODY) == 1
    capture = captures._CAPTURE_FIXTURE_CUSTODY[0]
    assert capture.setup_error is raised.value
    assert model.database.additional_cleanup_errors == [raised.value]
    assert capture.setup_originals == [] and capture.finish_task is None
    assert model.events == ["privacy.require_open", "coordinator.construct", "sessions.construct"]


@pytest.mark.asyncio
@pytest.mark.parametrize("invalid", ("noncallable", "async_function", "async_instance"))
async def test_existing_capture_rejects_invalid_callback_before_construction(
    capture_model, invalid
):
    model = capture_model
    executed = []

    async def async_observer(capture):
        executed.append(capture)

    class AsyncObserver:
        async def __call__(self, capture):
            executed.append(capture)

    if invalid == "noncallable":
        callback = object()
        reason = "search_capture_observer_callable_required"
    elif invalid == "async_function":
        callback = async_observer
        reason = "search_capture_synchronous_observer_required"
    else:
        callback = AsyncObserver()
        reason = "search_capture_synchronous_observer_required"
    with pytest.raises(TypeError, match=reason):
        await captures.prepare_existing_search_subject_capture(
            **model.values, budget=model.supplied_budget, on_capture=callback
        )
    assert executed == [] and model.events == []
    assert captures._CAPTURE_FIXTURE_CUSTODY == []
    assert model.database.additional_cleanup_errors == []


@pytest.mark.asyncio
async def test_existing_capture_discards_only_fresh_native_coroutine_without_running_it(
    capture_model, monkeypatch
):
    model = capture_model
    executed, returned, scheduling = [], [], []

    async def unused_body():
        executed.append("body ran")

    def returning_coroutine(capture):
        assert captures._CAPTURE_FIXTURE_CUSTODY == [capture]
        value = unused_body()
        assert type(value) is CoroutineType
        assert inspect.getcoroutinestate(value) == inspect.CORO_CREATED
        returned.append(value)
        return value

    def reject_scheduling(*args, **kwargs):
        scheduling.append((args, kwargs))
        raise AssertionError("observer result must never be scheduled")

    with warnings.catch_warnings(record=True) as observed_warnings:
        warnings.simplefilter("always", RuntimeWarning)
        with monkeypatch.context() as patch:
            patch.setattr(captures.asyncio, "create_task", reject_scheduling)
            with pytest.raises(TypeError, match="search_capture_observer_must_return_none") as raised:
                await captures.prepare_existing_search_subject_capture(
                    **model.values,
                    budget=model.supplied_budget,
                    on_capture=returning_coroutine,
                )
        assert len(returned) == 1
        # A CLOSED native coroutine cannot later emit an unawaited warning;
        # an empty warning list alone, while a coroutine is retained, cannot prove this.
        assert inspect.getcoroutinestate(returned[0]) == inspect.CORO_CLOSED
        assert not any(
            issubclass(item.category, RuntimeWarning)
            and "was never awaited" in str(item.message)
            for item in observed_warnings
        )
    assert executed == scheduling == []
    assert len(captures._CAPTURE_FIXTURE_CUSTODY) == 1
    capture = captures._CAPTURE_FIXTURE_CUSTODY[0]
    assert capture.setup_error is raised.value
    assert model.database.additional_cleanup_errors == [raised.value]
    assert capture.setup_originals == [] and capture.finish_task is None
    assert model.events == ["privacy.require_open", "coordinator.construct", "sessions.construct"]
```

These are six definitions/ten cases (3 + 1 + 1 + 1 + 3 + 1). They deliberately stop at modeled construction/entry errors and never run or claim a real cleanup. Their recording budget is **not** a positive accounting or family authority. The final control uses only a never-started Python coroutine and verifies its actual closed state, no body execution and no scheduling; it proves no native/session teardown. The real accepted positive belongs exclusively to Slice 2. Async-generator metadata is rejected by the same early check; no additional asynchronous-generator or native matrix is introduced.

## Slice 2: exact successor deliverable and review gate

This is the next complete proposal task, not permission to implement the following interfaces piecemeal. Keep its changes restricted to:

- New `tests/fixtures/owner_search_capture.py`: the optional aggregate, observer installation, capture-only execution wrapper and terminal proof.
- `tests/fixtures/owner_lockout_custody.py`: opt-in aggregate registration/validation and a proof-only call before ordinary shutdown; existing lease tail stays unchanged.
- `tests/owner_lockout_support.py`: new explicit `search_capture_inputs` selection; same existing process acquisition before main engine and same identity-base setup/factory.
- New `tests/unit/test_owner_search_capture_control.py`: finite modeled failure/control flow only.
- New `tests/integration/storage/test_owner_search_capture_accepted.py`: one genuine accepted native witness, no operation start.

### Locked interfaces and ownership

1. `register_owner_search_capture(custody)` creates and stores one aggregate immediately after successful existing process acquisition and before the main engine is allocated. Existing phase calls do not register it. Fields root the exact existing process record, later real view/capture, setup/body task, observer patch, retained task records/results, errors, and setup/published/terminal stages. Its errors alias `custody["errors"]`.
2. After existing identity-base setup and `bind_owner_search_inputs`, `bind_owner_search_capture(custody, case)` correlates exact factory, process tuple, clock, keys, real guard and services. The new phase exposes `case.search` as the unchanged process-only payload and `case.search_capture` as the distinct aggregate. No broader phase gains capture aliases. Binding may not allocate a factory/original/session/task.
3. `owner_search_subject_capture(case, *, admission, subject_id, expected_display_label)` is an async context manager used **inside one tracked canonical exercise**. It verifies the new phase/exact aggregate and default task factory before side effects, roots the current task, creates one real bridge/privacy/tracker at the already-recorded epoch, and configures the exact existing process binding. The real isolated privacy authority uses its current API; it is not owner/family authorization.
4. The wrapper passes the exact services and `budget=case.budget_guard` to `prepare_existing_search_subject_capture`, with `on_capture` retaining the exact capture and installing delegating observers before the first setup await. The narrow database view carries the exact same factory/path/process lease/epoch and aliases aggregate cleanup-task storage and ordinary errors. It creates no engine/closer. Pre-return global capture registration remains correlated by view on failure.
5. The task observers retain actual returned manager, barrier, reconciliation and background tasks through final proof; they delegate the existing `_spawn_operation`, `_create_barrier`, `_retain_reconciliation`, `_retain_background`, and health failure recorder. They reject a nondefault task factory, wrong turn, duplicate/foreign task, changed roots or pre-existing unaccounted work. They preserve every original exception and make fallback failure sticky, even if inline fallback later returns. No global task-factory interception.
6. Only actual capture/session cleanup runs. No `_OperationHandoff` is constructed or supplied; `capture.record` and `bridge._slot` must remain None before body publication, before close and at final proof. Install a deny-only observer on this exact bridge instance's `_begin` before exposure: record the original attempted-use exception in the aggregate/ordinary error list and raise without invoking the real `_begin`. This is an unsupported-use tripwire, not fabricated operation/cleanup success. If an external test constructs a handoff anyway, its `begin` may enter a lease before reaching the tripwire; its existing failure path owns that lease, and the retained attempted-use error forbids accepting the aggregate even if the handoff subsequently releases it. Do not erase the error or claim zero pre-tripwire side effects. Source-scoped supported consumers create no handoff; this is not a malicious-code sandbox for arbitrary outer `case.factory` access.
7. The wrapper's finally invokes the genuine capture closer while task observers remain installed. It retains the real outer finish task before waiting and preserves the body's primary error. Its completion is only session/native drainage: require actual manager/coordinate results, idle state, no context leases/end operations, ended/notified explicit context, drained/retired exact tracker binding, no tracker fault, no capture-registry entry for the view, no original/quarantine hold, no retained error and no unjoined task. Parent/body task cancellation is not child completion. Successful task result retrieval also checks each role's semantic result; no owned-operation `_Result` is accepted because owned operations are excluded.
8. `require_owner_search_capture_drained(custody)` is a proof-only gate called after the existing process tuple gate and before ordinary native observation/factory shutdown. A registered but never-published aggregate can follow the existing partial-setup path only if it never created capture/session/task resources; a started/failed setup remains retained. The gate neither starts cleanup nor retries/clears failures. Keep the same actual shutdown task, all engine/native observation, patch undo, exact unlink while lease held, actual lease release and final custody removal afterward.

### Finite controls required in the complete Slice 2 proposal

Use explicit control models, never pass their results off as actual native/capture success:

1. Existing phases take no new branch; a never-started new aggregate preserves existing proved partial-runtime cleanup and primary error.
2. Capture root exists before observer/setup failure; exact error and pre-return capture remain retained; no shutdown/disposal/unlink/release follows failed gate.
3. Live or cancelled outer finish with a live shielded manager/barrier child blocks teardown. Completed children remain retained after their actual registry callbacks remove them.
4. Manager false/wrong result, barrier failure, reconciliation failure, safety/background failure or task-factory fallback error cannot pass a gate merely because task construction/await completed. A finite parametrized role model is sufficient; do not expand a combinatorial matrix.
5. Non-null operation record/live slot/observed begin use rejects the capture-only capability, including apparently completed use; no synthetic terminal proof.
6. Genuine successful role observations allow the unchanged sole native tail, whose existing process tests already establish lease-through-unlink/release order. Reuse those tests, not a new model of lease release.

### Exact genuine positive witness acceptance

One definition, `test_owner_search_capture_uses_one_custody_and_drains_real_session`, selects only `lockout_case[search_capture_inputs]`. It runs one tracked canonical exercise. Seed one fixed active adult generation 1 with a real encrypted display label using `case.keys` through the accepted same-factory owner-original SQL path; preserve the existing owner and all qualification counts at zero. No family writer, fake grant or recovery acquisition is needed.

Use one fixed household/turn/context/adult tuple, the actual existing profile/consent services, real `SessionManager`/`TurnCoordinator`, actual source capture and exact real budget guard. Assert inside the context: expected captured SQL subject/class/generation/context, exact source/factory/privacy/epoch linkage, one real active admission, no record/slot, no budget reservation/provider call/search-status-current rows and no new qualification. Do not infer production human identification from the explicitly synthetic upstream identity fixture.

After normal exit, assert actual session/context end, coordinator idle, retired/drained tracker, every retained child terminal with its correct result, originals released, no registry/error/operation hold, and same process lease still held. Return only builtin readbacks across canonical SQL boundaries; keep live subject/context/capture inside the owning exercise. The shared fixture alone subsequently executes its existing factory/engine/unlink/lease tail. ROOT must observe the terminal fixture outcome, not only the test body's pass.

This is a source-grounded acceptance recipe, not runnable positive code or a claimed result. The exact complete aggregate/observer/gate and test code must be reviewed together as Slice 2; no native selection is runnable until that coherent patch exists. This deliberate boundary avoids treating helper construction controls as real session/native evidence.

## Explicitly outside both slices

Do not migrate `test_subject_revocation_cancels_matching_live_controlled_search_after_commit` yet. Its actual subject-worker settlement, distinct route outbox handling, body cancellation ownership and exact original assertions remain required. Full completion additionally needs the genuinely approved audit-source contract, interruption producer, terminal projection and successful cleanup proof. Do not replace those with the new preparatory witness, `_NoResources`, `_ScriptedCleanup`, a successful receipt, manual tracker/slot reset, a second native fixture, or a permanent unavailable/excluded product path.

## Self-review and current status

- Slice 1 contains complete code/test content and does not publish an unproved capability.
- All new test helper inputs are forwarded by the existing context wrapper; its legacy defaults/SQL/closer remain unchanged.
- Ten controls are counted as 3 + 1 + 1 + 1 + 3 + 1, not as native evidence; expected unchanged-source RED is nine failures plus one legacy pass. The only future real positive is explicitly assigned to the coherent Slice 2 patch.
- Recognizable asynchronous callbacks are rejected before constructing anything; an invoked synchronous callback's fresh native coroutine result is closed only while positively never-started, then rejected with sticky post-registration error retention. Other results are neither awaited, scheduled, cancelled nor closed.
- Task-factory observation, pre-await root, exact error retention, actual guard identity, separate aggregate, sole finalizer and full-operation exclusion are explicit requirements.
- No Python source has been applied and no test/import/runtime has been run for this plan. Parent/root source review is the next action. The broader goal remains active.
