# Queued contender: source-extracted model proposal

Status: non-executable Markdown draft for ROOT review/application only. It models the exact queued-contender proposal `6eada98863ed2d97d761b0cba3f7de1b129fd31c7a30e5ed0f73bc98ff99f597`, accepted by exact review `c32171a69d8195257e27dca4f0a216d2a6f225d954ddd7b75ad1ac6652484586`, against views `28a5309cec3ad56b6e14884edcc19a3e6758fa6d042b2cca6c511ca4b7e2e785`, custody `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97`, and worker support `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc`.

The draft extracts the proposal's whole `exercise`, actual `_tracked_worker`, `_settle_worker`, `_exit_after_gate`, `close_owner_original`, and `require_owner_originals_released`. Only the lock/original, reader result, factory custody lookup, cleanup-note sink, event-wait fault injection and monkeypatch surface are modeled. Passing this model would not establish SQLCipher/native release, the accepted composition/authority graph, the outer canonical timeout, fixture teardown, or repeated-real-cancellation behavior.

## Exact proposed model file

```python
from __future__ import annotations

import ast
import asyncio
from pathlib import Path
from types import SimpleNamespace
from typing import Any


PROPOSAL = Path(".superpowers/sdd/approval-views-queued-contender-exact-proposal.md")
VIEWS = Path("tests/integration/storage/test_owner_approval_views.py")
SUPPORT = Path("tests/owner_lockout_support.py")
CUSTODY = Path("tests/fixtures/owner_lockout_custody.py")


def python_block_with(text: str, marker: str) -> str:
    blocks = text.split("```python\n")[1:]
    matches = [block.split("```", 1)[0] for block in blocks if marker in block]
    assert len(matches) == 1
    return matches[0]


proposal_source = python_block_with(
    PROPOSAL.read_text(),
    "async def test_queued_contender_waits_for_real_exit_but_can_run_before_public_return",
)
proposal_tree = ast.parse(proposal_source)
test = next(node for node in proposal_tree.body if isinstance(node, ast.AsyncFunctionDef))
exercise = next(node for node in test.body if isinstance(node, ast.AsyncFunctionDef))
exercise_code = compile(
    ast.Module(body=[exercise], type_ignores=[]),
    f"{PROPOSAL}::whole-exercise",
    "exec",
)

support_tree = ast.parse(SUPPORT.read_text())
worker_nodes = [
    node
    for node in support_tree.body
    if getattr(node, "name", None) in {"_tracked_worker", "_settle_worker"}
]
assert {node.name for node in worker_nodes} == {"_tracked_worker", "_settle_worker"}
worker_code = compile(
    ast.Module(body=worker_nodes, type_ignores=[]),
    "actual-worker-helpers",
    "exec",
)

views_tree = ast.parse(VIEWS.read_text())
exit_after_gate = next(
    node for node in views_tree.body if getattr(node, "name", None) == "_exit_after_gate"
)
exit_after_gate_code = compile(
    ast.Module(body=[exit_after_gate], type_ignores=[]),
    "actual-exit-after-gate",
    "exec",
)

custody_tree = ast.parse(CUSTODY.read_text())
custody_nodes = [
    node
    for node in custody_tree.body
    if getattr(node, "name", None)
    in {"close_owner_original", "require_owner_originals_released"}
]
assert {node.name for node in custody_nodes} == {
    "close_owner_original",
    "require_owner_originals_released",
}
custody_code = compile(
    ast.Module(body=custody_nodes, type_ignores=[]),
    "actual-custody-helpers",
    "exec",
)

assert sum(
    isinstance(node, ast.Call)
    and ast.unparse(node.func) == "lockout_support._settle_worker"
    for node in ast.walk(exercise)
) == 1  # One source site iterated over both children.
assert sum(
    isinstance(node, ast.Call) and ast.unparse(node.func) == "close_owner_original"
    for node in ast.walk(exercise)
) == 1
assert sum(
    isinstance(node, ast.Call)
    and ast.unparse(node.func) == "require_owner_originals_released"
    for node in ast.walk(exercise)
) == 1


class Model:
    def __init__(self, name: str, *flags: str, expected: str = "pass") -> None:
        self.name = name
        self.flags = set(flags)
        self.expected = expected
        self.C = ValueError("controller")
        self.RO = LookupError("reader operation")
        self.CO = KeyError("contender operation")
        self.X = RuntimeError("contender exit")
        self.K = OSError("contender close")
        self.LK = LookupError("contender close custody lookup")
        self.R = ArithmeticError("contender worker release")
        self.RS = RuntimeError("reader settlement")
        self.CS = RuntimeError("contender settlement")
        # The proposal monkeypatches AsyncUnitOfWork.__aexit__. Give every case
        # a fresh class so its captured original_exit cannot chain a prior case.
        self.Uow = type(f"IsolatedUow_{id(self)}", (type(self).Uow,), {})
        self.lock = asyncio.Lock()
        self.finish = asyncio.Event()
        self.factory = self.Factory(self)
        self.custody = {
            "pending_original": None,
            "originals": [],
            "errors": [],
            "diagnostics": [],
        }
        self.registry: list[tuple[Any, asyncio.Task[Any]]] = []
        self.tasks: dict[str, asyncio.Task[Any]] = {}
        self.events: list[asyncio.Event] = []
        self.originals: list[Any] = []
        self.trace: list[tuple[Any, ...]] = []
        self.settles: dict[str, int] = {}
        self.close_calls = 0
        self.wait_for_ordinal = 0
        self.settling_role: str | None = None
        self.in_close = False
        self.blocked_cancel_error: asyncio.CancelledError | None = None
        self.acquired_timeout: TimeoutError | None = None

    class Factory:
        def __init__(self, model: Model) -> None:
            self.model = model

        def __call__(self) -> Any:
            return self.model.allocate()

    def role_for_task(self, task: asyncio.Task[Any]) -> str:
        return next(role for role, value in self.tasks.items() if value is task)

    def role_now(self) -> str:
        current = asyncio.current_task()
        assert current is not None
        return self.role_for_task(current)

    def event(self) -> asyncio.Event:
        model = self
        index = len(self.events)

        class ObservedEvent(asyncio.Event):
            def set(self) -> None:
                model.trace.append(("event_set", index))
                super().set()

        event = ObservedEvent()
        self.events.append(event)
        return event

    def create_task(self, coroutine: Any) -> asyncio.Task[Any]:
        role = "reader" if not self.tasks else "contender"
        if role == "contender" and "contender_construct" in self.flags:
            coroutine.close()
            raise self.C
        model = self

        class ObservedTask(asyncio.Task):
            def cancel(self, msg: object = None) -> bool:
                model.trace.append((role, "cancel", msg))
                return super().cancel(msg)

            def result(self) -> Any:
                model.trace.append((role, "result"))
                return super().result()

        task = ObservedTask(coroutine)
        self.tasks[role] = task
        return task

    async def wait_for(self, target: Any, timeout: float) -> Any:
        assert timeout == 2
        ordinal = self.wait_for_ordinal
        self.wait_for_ordinal += 1
        fault_names = (
            "fail_exit_entered_wait",
            "fail_contender_started_wait",
            "fail_actual_exit_done_wait",
            "fail_contender_acquired_wait",
        )
        if fault_names[ordinal] in self.flags:
            if hasattr(target, "close"):
                target.close()
            await asyncio.sleep(0)
            raise self.C
        if ordinal == 2 and "premature_reader" in self.flags:
            self.events[3].set()
        try:
            return await asyncio.wait_for(target, timeout)
        except TimeoutError as error:
            if ordinal == 3:
                self.acquired_timeout = error
            raise

    async def sleep(self, delay: float) -> None:
        assert delay == 0
        await asyncio.sleep(0)
        if "fail_blocked_assertion_stage" in self.flags:
            raise self.C

    async def wait(self, workers: Any, **kwargs: Any) -> Any:
        (worker,) = workers
        role = self.role_for_task(worker)
        if not kwargs:
            if role == "contender" and "fail_contender_completion" in self.flags:
                raise self.C
            if role == "reader" and "fail_reader_completion" in self.flags:
                raise self.C
            return await asyncio.wait(workers)
        assert kwargs == {"timeout": 10}
        if role == "reader" and "reader_settle_interrupt" in self.flags:
            raise self.RS
        if role == "contender" and "contender_settle_interrupt" in self.flags:
            raise self.CS
        return await asyncio.wait(workers, timeout=10)

    def owner_custody_for(self, factory: Any) -> dict[str, Any]:
        assert factory is self.factory
        if self.in_close and "contender_close_lookup" in self.flags:
            raise self.LK
        if self.settling_role == "reader" and "reader_settle_lookup" in self.flags:
            raise self.RS
        if self.settling_role == "contender" and "contender_settle_lookup" in self.flags:
            raise self.CS
        return self.custody

    def allocate(self) -> Any:
        current = asyncio.current_task()
        assert current is not None
        role = self.role_for_task(current)
        original = self.Uow(self, role, current)
        self.originals.append(original)
        self.trace.append((role, "allocate"))
        owner = current
        if role == "contender" and "wrong_contender_record" in self.flags:
            owner = self.controller
        if not (role == "contender" and "missing_contender_record" in self.flags):
            self.custody["pending_original"] = original
            self.custody["originals"].append((original, owner))
            self.custody["pending_original"] = None
        return original

    class Uow:
        def __init__(self, model: Model, role: str, allocated_by: asyncio.Task[Any]) -> None:
            self.model = model
            self.role = role
            self.allocated_by = allocated_by
            self.transaction_outcome: Any = None
            self.terminal_release_complete = False
            self.owns_lock = False
            self.enter_calls = 0
            self.exit_calls = 0
            self.aclose_calls = 0

        def release_lock(self) -> None:
            if self.owns_lock:
                self.model.lock.release()
                self.owns_lock = False

        async def __aenter__(self) -> Any:
            assert asyncio.current_task() is self.allocated_by
            self.enter_calls += 1
            assert self.enter_calls == 1
            self.model.trace.append((self.role, "enter_attempt"))
            if self.role == "contender" and "contender_entry_before_lock" in self.model.flags:
                raise self.model.CO
            try:
                if not (self.role == "reader" and "premature_acquire" in self.model.flags):
                    await self.model.lock.acquire()
                    self.owns_lock = True
            except asyncio.CancelledError as error:
                if self.role == "contender":
                    self.model.blocked_cancel_error = error
                raise
            self.model.trace.append((self.role, "entered"))
            if self.role == "contender" and "contender_entry_after_lock" in self.model.flags:
                self.release_lock()
                raise self.model.CO
            return self

        async def rollback(self) -> None:
            assert asyncio.current_task() is self.allocated_by
            if self.role == "contender" and "contender_hang" in self.model.flags:
                try:
                    await self.model.finish.wait()
                except asyncio.CancelledError:
                    if "contender_error_on_cancel" in self.model.flags:
                        raise self.model.CO from None
                    raise
            if self.role == "contender" and "contender_body_error" in self.model.flags:
                raise self.model.CO
            self.model.trace.append((self.role, "rollback"))
            self.transaction_outcome = SimpleNamespace(
                state="rolled_back",
                exit_complete=False,
            )

        async def __aexit__(self, *_args: Any) -> bool:
            assert asyncio.current_task() is self.allocated_by
            self.exit_calls += 1
            assert self.exit_calls == 1
            self.model.trace.append((self.role, "real_exit"))
            if self.role == "contender" and "contender_exit_error" in self.model.flags:
                self.release_lock()
                raise self.model.X
            if self.role == "contender" and "contender_close_error" in self.model.flags:
                # Model-only seam: genuine exit ran but leaves actual fallback close needed.
                self.release_lock()
                return False
            self.release_lock()
            self.terminal_release_complete = True
            if self.transaction_outcome is not None:
                self.transaction_outcome = SimpleNamespace(
                    state=self.transaction_outcome.state,
                    exit_complete=True,
                )
            return False

        async def aclose(self) -> None:
            assert asyncio.current_task() is self.allocated_by
            self.aclose_calls += 1
            assert self.aclose_calls == 1
            self.model.trace.append((self.role, "aclose"))
            if self.role == "contender" and "contender_close_error" in self.model.flags:
                raise self.model.K
            self.release_lock()
            self.terminal_release_complete = True
            if self.transaction_outcome is not None:
                self.transaction_outcome = SimpleNamespace(
                    state=self.transaction_outcome.state,
                    exit_complete=True,
                )

    async def run(self) -> None:
        model = self

        proxy = SimpleNamespace(
            Event=self.event,
            Task=asyncio.Task,
            CancelledError=asyncio.CancelledError,
            create_task=self.create_task,
            wait_for=self.wait_for,
            wait=self.wait,
            sleep=self.sleep,
            current_task=asyncio.current_task,
            timeout=asyncio.timeout,
        )

        custody_ns = {
            "asyncio": proxy,
            "owner_custody_for": self.owner_custody_for,
            "owner_cleanup_note": lambda error, note: error.add_note(note),
        }
        exec(custody_code, custody_ns)
        actual_close = custody_ns["close_owner_original"]
        actual_proof = custody_ns["require_owner_originals_released"]

        async def close_owner_original(factory: Any, original: Any, primary: Any) -> None:
            self.close_calls += 1
            self.trace.append(("contender", "close_helper"))
            self.in_close = True
            try:
                await actual_close(factory, original, primary)
            finally:
                self.in_close = False

        def local_proof(custody: Any, *, worker: Any = None) -> None:
            actual_proof(custody, worker=worker)
            if "contender_local_release" in self.flags:
                raise self.R

        def settlement_proof(custody: Any, *, worker: Any = None) -> None:
            actual_proof(custody, worker=worker)
            role = self.role_for_task(worker)
            if role == "reader" and "reader_settle_proof" in self.flags:
                raise self.RS
            if role == "contender" and "contender_settle_proof" in self.flags:
                raise self.CS

        worker_ns = {
            "asyncio": proxy,
            "_FIXTURE_WORKERS": self.registry,
            "owner_custody_for": self.owner_custody_for,
            "require_owner_originals_released": settlement_proof,
            "owner_cleanup_note": lambda error, note: error.add_note(note),
        }
        exec(worker_code, worker_ns)
        actual_settle = worker_ns["_settle_worker"]

        async def settle(factory: Any, worker: Any, release: Any, primary: Any) -> None:
            role = self.role_for_task(worker)
            self.settling_role = role
            self.settles[role] = self.settles.get(role, 0) + 1
            assert self.settles[role] == 1
            assert self.events[1].is_set() and self.events[3].is_set()
            self.trace.append((role, "settle"))
            if role == "reader" and "cancel_contender_while_blocked" in self.flags:
                contender = self.tasks.get("contender")
                if contender is not None and not contender.done():
                    assert not self.events[5].is_set()
                    contender.cancel("model blocked contender cancellation")
                    await asyncio.sleep(0)
            if role == "contender" and "release_reader_during_contender_settle" in self.flags:
                reader = self.tasks["reader"]
                assert not reader.done()
                self.trace.append(("contender", "release_reader_during_settle"))
                self.finish.set()
                await asyncio.sleep(0)
                assert reader.done()
            if primary is None:
                assert worker.done(), "normal settlement manufactured an outcome"
            try:
                await actual_settle(factory, worker, release, primary)
                self.trace.append((role, "settle_done"))
            finally:
                self.settling_role = None

        async def reader() -> Any:
            original = self.factory()
            async with original as uow:
                await uow.rollback()
            if "reader_hang" in self.flags:
                try:
                    await self.finish.wait()
                except asyncio.CancelledError:
                    if "reader_error_on_cancel" in self.flags:
                        raise self.RO from None
                    raise
            if "reader_error" in self.flags:
                self.trace.append(("reader", "error"))
                raise self.RO
            self.trace.append(("reader", "return"))
            return SimpleNamespace(items=() if "empty_reader" in self.flags else (object(),))

        def reader_factory(_h: Any) -> Any:
            return SimpleNamespace(approvals=lambda _context, _filters: reader())

        async def harness(_case: Any) -> Any:
            return SimpleNamespace(factory=self.factory, context=object())

        def patch(obj: Any, name: str, value: Any) -> None:
            assert obj is self.Uow and name == "__aexit__"
            setattr(obj, name, value)

        gate_ns = {"Any": Any, "asyncio": proxy}
        exec(exit_after_gate_code, gate_ns)

        case = SimpleNamespace(custody=self.custody)
        exercise_ns = {
            "Any": Any,
            "asyncio": proxy,
            "case": case,
            "AsyncUnitOfWork": self.Uow,
            "_accepted_owner_memory_harness": harness,
            "_reader": reader_factory,
            "ApprovalFilter": lambda: object(),
            "_exit_after_gate": gate_ns["_exit_after_gate"],
            "close_owner_original": close_owner_original,
            "require_owner_observation": lambda custody: actual_proof(custody),
            "require_owner_originals_released": local_proof,
            "monkeypatch": SimpleNamespace(setattr=patch),
            "lockout_support": SimpleNamespace(
                _tracked_worker=worker_ns["_tracked_worker"],
                _settle_worker=settle,
                _cleanup_note=lambda error, note: error.add_note(note),
            ),
        }
        exec(exercise_code, exercise_ns)
        self.controller = asyncio.create_task(exercise_ns["exercise"]())

        caught: BaseException | None = None
        try:
            try:
                await self.controller
            except BaseException as error:
                caught = error

            assert self.events[1].is_set() and self.events[3].is_set()
            assert all(self.settles.get(role) == 1 for role in self.tasks)
            contender_originals = [item for item in self.originals if item.role == "contender"]
            if contender_originals:
                assert self.close_calls == 1

            expected_object = {
                "C": self.C,
                "RO": self.RO,
                "CO": self.CO,
                "X": self.X,
                "K": self.K,
                "LK": self.LK,
                "R": self.R,
                "RS": self.RS,
                "CS": self.CS,
            }.get(self.expected)
            if self.expected == "pass":
                assert caught is None, (self.name, caught)
                assert set(self.tasks) == {"reader", "contender"}
                assert not self.registry and not self.custody["errors"]
                assert not [entry for entry in self.trace if entry[1:2] == ("cancel",)]
                assert self.trace.index(("reader", "real_exit")) < self.trace.index(
                    ("contender", "entered")
                )
                assert self.trace.index(("contender", "real_exit")) < self.trace.index(
                    ("event_set", 3)
                )
                assert self.trace.index(("event_set", 3)) < self.trace.index(
                    ("reader", "return")
                )
                assert all(item.terminal_release_complete for item in self.originals)
                assert all(item.exit_calls == 1 for item in self.originals)
            elif self.expected == "assert":
                assert isinstance(caught, AssertionError), (self.name, caught)
            elif self.expected == "acquired_timeout":
                assert self.acquired_timeout is not None
                assert caught is self.acquired_timeout
                if {
                    "contender_entry_before_lock",
                    "contender_entry_after_lock",
                } & self.flags:
                    operation = self.CO
                    operation_name = "KeyError"
                else:
                    operation = next(
                        error
                        for error in self.custody["diagnostics"]
                        if isinstance(error, AssertionError)
                    )
                    operation_name = "AssertionError"
                assert any(error is operation for error in self.custody["diagnostics"])
                assert any(
                    f"queued_contender_contender_operation_secondary:{operation_name}" in note
                    for note in getattr(caught, "__notes__", ())
                )
            elif self.expected == "blocked_cancel":
                assert caught is self.C
                assert self.blocked_cancel_error is not None
                assert any(
                    error is self.blocked_cancel_error
                    for error in self.custody["diagnostics"]
                )
                assert any(
                    "queued_contender_contender_operation_secondary:CancelledError" in note
                    for note in getattr(self.C, "__notes__", ())
                )
            else:
                assert caught is expected_object, (self.name, caught, self.expected)

            if "reader_error" in self.flags:
                assert any(error is self.RO for error in self.custody["diagnostics"])
            if "contender_body_error" in self.flags:
                assert any(error is self.CO for error in self.custody["diagnostics"])
            if "reader_error" in self.flags and "contender_body_error" in self.flags:
                assert caught is self.RO
                assert any(
                    "queued_contender_contender_operation_secondary:KeyError" in note
                    for note in getattr(self.RO, "__notes__", ())
                )
            if "reader_settle_proof" in self.flags or "reader_settle_interrupt" in self.flags:
                assert self.settles.get("contender") == 1
            if "reader_settle_proof" in self.flags:
                assert (self.factory, self.tasks["reader"]) in self.registry
            if "contender_settle_proof" in self.flags:
                assert (self.factory, self.tasks["contender"]) in self.registry
            if {
                "contender_body_error",
                "contender_exit_error",
                "contender_close_error",
            } <= self.flags:
                notes = getattr(self.CO, "__notes__", ())
                assert any("owner_original_close_secondary:OSError" in note for note in notes)
                assert any("queued_contender_exit_secondary:RuntimeError" in note for note in notes)
                assert any(
                    "queued_contender_release_secondary:RuntimeError" in note
                    for note in notes
                )
            if "reader_error_on_cancel" in self.flags:
                assert any(error is self.RO for error in self.custody["diagnostics"])
                assert any(
                    "queued_contender_reader_operation_secondary:LookupError" in note
                    for note in getattr(self.C, "__notes__", ())
                )
            if "contender_error_on_cancel" in self.flags:
                assert any(error is self.CO for error in self.custody["diagnostics"])
                assert any(
                    "queued_contender_contender_operation_secondary:KeyError" in note
                    for note in getattr(self.C, "__notes__", ())
                )
            if "release_reader_during_contender_settle" in self.flags:
                assert self.tasks["reader"].done()
                assert (self.factory, self.tasks["reader"]) in self.registry
                assert self.trace.index(("contender", "settle")) < self.trace.index(
                    ("contender", "release_reader_during_settle")
                )
                assert self.trace.index(
                    ("contender", "release_reader_during_settle")
                ) < self.trace.index(("reader", "error"))
                assert self.trace.index(("reader", "error")) < self.trace.index(
                    ("contender", "settle_done")
                )
                assert self.trace.index(("contender", "settle_done")) < self.trace.index(
                    ("reader", "result")
                )
                notes = getattr(self.C, "__notes__", ())
                assert any(
                    "queued_contender_reader_operation_secondary:LookupError" in note
                    for note in notes
                )
                assert any(
                    "queued_contender_reader_settlement_secondary:RuntimeError" in note
                    for note in notes
                )
            print("PASS", self.name)
        finally:
            # Model-only draining happens after retention assertions. It is not
            # native release proof and must never be copied into the target test.
            self.finish.set()
            for event in self.events:
                event.set()
            for task in self.tasks.values():
                if not task.done():
                    task.cancel("model drain")
            for task in self.tasks.values():
                done, _ = await asyncio.wait((task,), timeout=1)
                assert task in done, (self.name, "model child did not stop")
                try:
                    task.result()
                except BaseException:
                    pass
            assert self.controller.done()


async def main() -> None:
    cases = [
        Model("normal completion before publication"),
        Model(
            "entry failure before lock",
            "contender_entry_before_lock",
            expected="acquired_timeout",
        ),
        Model(
            "entry failure after lock",
            "contender_entry_after_lock",
            expected="acquired_timeout",
        ),
        Model(
            "missing allocation record",
            "missing_contender_record",
            expected="acquired_timeout",
        ),
        Model(
            "wrong allocation owner",
            "wrong_contender_record",
            expected="acquired_timeout",
        ),
        Model("contender body", "contender_body_error", expected="CO"),
        Model("contender exit", "contender_exit_error", expected="X"),
        Model("contender close", "contender_close_error", expected="K"),
        Model("pre-retention close lookup", "contender_close_lookup", expected="LK"),
        Model("contender local release", "contender_local_release", expected="R"),
        Model(
            "body exit close and release precedence",
            "contender_body_error",
            "contender_exit_error",
            "contender_close_error",
            expected="CO",
        ),
        Model("controller before contender", "fail_exit_entered_wait", expected="C"),
        Model("controller at contender start", "fail_contender_started_wait", expected="C"),
        Model("controller while queued", "fail_blocked_assertion_stage", expected="C"),
        Model("controller at actual exit", "fail_actual_exit_done_wait", expected="C"),
        Model("controller at acquisition", "fail_contender_acquired_wait", expected="C"),
        Model("contender construction", "contender_construct", expected="C"),
        Model("premature acquisition", "premature_acquire", expected="assert"),
        Model("premature reader publication", "premature_reader", expected="assert"),
        Model("empty reader success", "empty_reader", expected="assert"),
        Model("reader operation", "reader_error", expected="RO"),
        Model(
            "reader then contender operation precedence",
            "reader_error",
            "contender_body_error",
            expected="RO",
        ),
        Model("reader settlement proof", "reader_settle_proof", expected="RS"),
        Model("reader settlement interrupt", "reader_settle_interrupt", expected="RS"),
        Model("reader settlement lookup", "reader_settle_lookup", expected="RS"),
        Model("contender settlement proof", "contender_settle_proof", expected="CS"),
        Model("contender settlement interrupt", "contender_settle_interrupt", expected="CS"),
        Model("contender settlement lookup", "contender_settle_lookup", expected="CS"),
        Model(
            "both settlement proofs",
            "reader_settle_proof",
            "contender_settle_proof",
            expected="RS",
        ),
        Model(
            "blocked contender cancellation cleanup",
            "fail_blocked_assertion_stage",
            "cancel_contender_while_blocked",
            expected="blocked_cancel",
        ),
        Model(
            "late contender operation from settlement cancellation",
            "contender_hang",
            "contender_error_on_cancel",
            "fail_contender_completion",
            expected="C",
        ),
        Model(
            "late reader operation from settlement cancellation",
            "reader_hang",
            "reader_error_on_cancel",
            "fail_reader_completion",
            expected="C",
        ),
        Model(
            "reader finishes during second settlement after first lookup failure",
            "reader_hang",
            "reader_error",
            "fail_reader_completion",
            "reader_settle_lookup",
            "release_reader_during_contender_settle",
            expected="C",
        ),
        Model(
            "operations precede both settlement failures",
            "reader_error",
            "contender_body_error",
            "reader_settle_proof",
            "contender_settle_proof",
            expected="RO",
        ),
    ]
    for model in cases:
        async with asyncio.timeout(5):
            await model.run()
    print(
        f"PASS: {len(cases)} whole-exercise real-asyncio models; "
        "fake lock/UoW/reader/custody lookup, no native or outer-canonical coverage"
    )


asyncio.run(main())
```

## ROOT review notes

The `contender_close_error` seam deliberately makes a genuine fake exit leave terminal release incomplete so the extracted `close_owner_original` must call the fake's actual `aclose`; it is not a production-behavior claim. Likewise the settlement wrappers inject proof/lookup failures only after running the extracted production-shaped checks where applicable. The blocked-cancellation case cancels the contender before reader settlement releases the fake lock, ensuring the extracted local `contend` handles cancellation from inside `__aenter__` and still calls the extracted close helper on its allocating task.

Each model instance uses its own subclass of the fake UoW, so the proposal's monkeypatch and captured `original_exit` cannot chain across cases. Entry failures and wrong/missing custody records intentionally preserve the real fourth two-second wait: the controller's actual `TimeoutError` is primary by identity, while the completed contender operation is retained as its secondary diagnostic/note. The late-reader case leaves the reader registered after a pre-retention reader-settlement lookup failure, releases it during contender settlement, and proves the post-both-settlement result pass captures its exact operation error. Both cancellation-generated late-operation cases separately require the RO/CO object in diagnostics and the corresponding note on the controller primary.

Before execution, ROOT should independently inspect/copy this block, pin the generated executable's hash, and run structural assertions before the model. If any case reveals an incorrect expectation or harness defect, fix the model and re-review it; do not alter the accepted proposal merely to satisfy the fake. Model pass is a prerequisite only. It cannot replace the exact applied comparison, Ruff, bounded native singleton/controls, terminal exit, fixture teardown, or fresh source manifest.

Only shell source/hash reads and this Markdown write were performed. No Python/import, static/model/native/test, Git, network or application-source action occurred.
