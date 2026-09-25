# Deterministic cancellation-controller model proposal

ROOT may extract the Python fence below to a temporary script and execute it with the existing pytest-capable Python. The optional first argument is the revision-2 design Markdown path. This proposal itself is Markdown only; its author did not run Python or modify source.

The script parses the **actual complete replacement fence** in revision 2, extracts the controller from `task = None` through both actual byte assertions, and compiles those statements unchanged. It does not copy/reimplement `retain` or controller exception selection. There are no real fixtures, factories, native owners, tasks, sleeps, wall-clock waits or timeout changes. Controlled awaitables are driven synchronously with `send`/`throw`; gather really suspends at a model checkpoint before cancellation is injected. Only boundaries are modeled.

```python
from __future__ import annotations

import ast
import asyncio as real_asyncio
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest


DESIGN = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
    ".superpowers/sdd/approval-event-storage-cancellation-design.md"
)
source = DESIGN.read_text().split("```python\n", 1)[1].split("```", 1)[0]
tree = ast.parse(source, filename=str(DESIGN))
test = next(node for node in tree.body if isinstance(node, ast.AsyncFunctionDef))
exercise = next(
    node for node in test.body
    if isinstance(node, ast.AsyncFunctionDef) and node.name == "exercise"
)
start = next(
    i for i, node in enumerate(exercise.body)
    if isinstance(node, ast.Assign)
    and any(isinstance(t, ast.Name) and t.id == "task" for t in node.targets)
)
body = exercise.body[start:]
assert isinstance(body[-1], ast.Assert) and isinstance(body[-2], ast.Assert)
assert any(isinstance(n, ast.FunctionDef) and n.name == "retain" for n in body)
definition = ast.AsyncFunctionDef(
    name="controller", args=ast.arguments(
        posonlyargs=[], args=[], kwonlyargs=[], kw_defaults=[], defaults=[]
    ), body=body, decorator_list=[], returns=None, type_comment=None,
)
module = ast.fix_missing_locations(ast.Module(body=[definition], type_ignores=[]))
compiled = compile(module, str(DESIGN) + "::actual-controller", "exec")


class Checkpoint:
    def __init__(self, phase):
        self.phase = phase

    def __await__(self):
        yield self
        return None


class Worker:
    def __init__(self, model):
        self.model = model
        self.finished = False
        self.was_cancelled = False
        self.error = None

    def done(self):
        return self.finished

    def cancelled(self):
        assert self.finished
        return self.was_cancelled

    def cancel(self):
        self.model.events.append("cancel")

    def exception(self):
        assert self.finished and not self.was_cancelled
        self.model.events.append("exception")
        return self.error

    def __await__(self):
        assert self.finished, "unbounded task await before settlement"
        self.model.events.append("await_task")
        if self.was_cancelled:
            raise real_asyncio.CancelledError()
        if self.error is not None:
            raise self.error
        if False:
            yield None
        return None


class Model:
    def __init__(self, name, *, controller_error=None, operation_error=None,
                 settlement_error=None, gather_error=None, unresolved=False,
                 settlement_interruption=False, normal_return=False,
                 expected=None, outer=False):
        self.name = name
        self.controller_error = controller_error
        self.operation_error = operation_error
        self.settlement_error = settlement_error
        self.gather_error = gather_error
        self.unresolved = unresolved
        self.settlement_interruption = settlement_interruption
        self.normal_return = normal_return
        self.expected = expected
        self.outer = outer
        self.events = []
        self.custody = {"diagnostics": [], "errors": []}
        self.registry = set()
        self.settle_calls = 0
        self.gather_calls = 0
        self.notes = []
        self.oracles = []
        self.factory = object()
        self.operation_token = object()
        self.worker = Worker(self)
        self.request_key, self.other_key = object(), object()
        self.unrelated = (("original committed bytes",),)

    def note(self, primary, message):
        self.notes.append((primary, message))
        BaseException.add_note(primary, message)

    def release(self):
        self.events.append("release")

    def tracked(self, factory, operation):
        assert factory is self.factory and operation is self.operation_token
        assert not self.registry
        self.registry.add(self.worker)
        self.events.append("tracked")
        return self.worker

    async def entered(self):
        await Checkpoint("entered")

    async def wait_for(self, awaitable, timeout):
        assert timeout == 10, "original entered budget changed"
        return await awaitable

    async def settle(self, factory, worker, release, primary):
        assert factory is self.factory and worker is self.worker
        assert worker in self.registry
        self.settle_calls += 1
        self.events.append("settle_call")
        release.set()
        try:
            if not worker.done():
                worker.cancel()
            await Checkpoint("settle")
            if self.unresolved:
                assert self.settlement_error is not None
                raise self.settlement_error
            worker.finished = True
            worker.was_cancelled = not (
                self.normal_return or self.operation_error is not None
            )
            worker.error = self.operation_error
            # Match the existing helper's exception read before release proof.
            if not worker.cancelled():
                worker.exception()
            if self.settlement_error is not None:
                raise self.settlement_error
            self.registry.remove(worker)
        except BaseException as error:
            self.custody["errors"].append(error)
            if primary is None:
                raise
            self.note(primary, "modeled settlement cleanup secondary")
        finally:
            self.events.append("settle_end")

    async def gather(self, worker, *, return_exceptions):
        assert worker is self.worker and worker.done()
        assert return_exceptions is True
        self.gather_calls += 1
        self.events.append("gather_call")
        await Checkpoint("gather")
        return [worker.error]

    async def stored(self, production, key):
        assert production.factory is self.factory
        assert self.settle_calls == 1 and self.gather_calls == 1
        if key is self.request_key:
            self.oracles.append("target")
            return ()
        assert key is self.other_key
        self.oracles.append("unrelated")
        return self.unrelated

    def namespace(self):
        return dict(
            pytest=pytest,
            case=SimpleNamespace(custody=self.custody),
            production=SimpleNamespace(factory=self.factory),
            request=SimpleNamespace(key=self.request_key),
            other=SimpleNamespace(key=self.other_key),
            unrelated=self.unrelated,
            operation=lambda: self.operation_token,
            entered=SimpleNamespace(wait=self.entered),
            release=SimpleNamespace(set=self.release),
            asyncio=SimpleNamespace(
                wait_for=self.wait_for, gather=self.gather,
                CancelledError=real_asyncio.CancelledError,
            ),
            lockout_support=SimpleNamespace(
                _tracked_worker=self.tracked, _settle_worker=self.settle,
                _cleanup_note=self.note,
            ),
            _accepted_event_stored=self.stored,
        )

    def run(self):
        namespace = self.namespace()
        exec(compiled, namespace)
        coroutine = namespace["controller"]()
        injection = None
        result = None
        checkpoints = []
        while True:
            try:
                if injection is None:
                    checkpoint = coroutine.send(None)
                else:
                    error, injection = injection, None
                    checkpoint = coroutine.throw(error)
            except StopIteration:
                break
            except BaseException as error:
                result = error
                break
            assert isinstance(checkpoint, Checkpoint)
            checkpoints.append(checkpoint.phase)
            self.events.append(checkpoint.phase + "_checkpoint")
            if checkpoint.phase == "entered":
                injection = self.controller_error
            elif checkpoint.phase == "settle":
                if self.settlement_interruption:
                    injection = self.settlement_error
            elif checkpoint.phase == "gather":
                injection = self.gather_error
            else:
                raise AssertionError(checkpoint.phase)

        assert self.settle_calls == 1, self.name
        assert self.gather_calls == int(self.worker.done()), self.name
        assert self.gather_calls <= 1
        assert self.events.index("release") < self.events.index("settle_call")
        for phase in ("await_task", "gather_call"):
            if phase in self.events:
                assert self.events.index("settle_end") < self.events.index(phase)
        retained = self.settlement_error is not None
        assert (self.worker in self.registry) is retained, self.name
        if retained:
            assert any(e is self.settlement_error for e in self.custody["errors"])

        expected = self.expected
        if expected == "assertion":
            expected = self.custody["diagnostics"][0]
            assert isinstance(expected, pytest.fail.Exception)
            assert "DID NOT RAISE" in str(expected)
        assert result is expected, (self.name, result, expected)
        if expected is None:
            assert self.oracles == ["target", "unrelated"]
            assert self.events.index("await_task") < self.events.index("gather_call")
            assert not self.custody["diagnostics"]
        else:
            assert self.oracles == []
            assert any(e is expected for e in self.custody["diagnostics"])

        for error in (self.controller_error, self.operation_error, self.gather_error):
            if error is not None:
                assert any(e is error for e in self.custody["diagnostics"]), self.name
                if error is not expected:
                    assert any(p is expected for p, _ in self.notes), self.name
        if self.settlement_error is not None and self.controller_error is None:
            assert any(e is self.settlement_error for e in self.custody["diagnostics"])
            if self.settlement_error is not expected:
                assert any(p is expected for p, _ in self.notes)
        if self.outer:
            # Model ONLY the outer precedence/result-discard boundary, not the
            # real canonical helper, task timing or native custody behavior.
            outer_error = RuntimeError("modeled outer canonical timeout")
            result = None
            try:
                raise outer_error
            except RuntimeError as surfaced:
                assert surfaced is outer_error
            assert any(e is self.operation_error for e in self.custody["diagnostics"])
        print("PASS", self.name, checkpoints)


def error(label):
    return RuntimeError(label)


models = [Model("happy cancellation")]
for name, controller in (
    ("entered timeout", TimeoutError("entered timeout")),
    ("entered cancellation", real_asyncio.CancelledError("entered cancellation")),
):
    models.append(Model(name, controller_error=controller, expected=controller))
controller, operation, settlement = error("controller"), error("operation"), error("release")
models.append(Model("controller plus operation plus release", controller_error=controller,
                    operation_error=operation, settlement_error=settlement, expected=controller))
operation = error("operation alone")
models.append(Model("operation alone", operation_error=operation, expected=operation))
operation, settlement = error("operation with release failure"), error("release failure")
models.append(Model("operation plus release", operation_error=operation,
                    settlement_error=settlement, expected=operation))
settlement = error("cancelled child release failure")
models.append(Model("cancellation plus release", settlement_error=settlement, expected=settlement))
settlement = error("unresolved settlement timeout")
models.append(Model("unresolved timeout", settlement_error=settlement,
                    unresolved=True, expected=settlement))
settlement = real_asyncio.CancelledError("settlement interrupted")
models.append(Model("unresolved settlement interruption", settlement_error=settlement,
                    unresolved=True, settlement_interruption=True, expected=settlement))
models.append(Model("normal operation return", normal_return=True, expected="assertion"))
for phase in ("controller", "operation", "settlement", "assertion"):
    primary = error("existing " + phase)
    gather = real_asyncio.CancelledError("gather interruption after " + phase)
    kwargs = {"gather_error": gather, "expected": primary}
    if phase == "assertion":
        kwargs.update(normal_return=True, expected="assertion")
    else:
        kwargs[phase + "_error"] = primary
    models.append(Model("gather preserves " + phase, **kwargs))
gather = real_asyncio.CancelledError("first failure at gather")
models.append(Model("gather first failure", gather_error=gather, expected=gather))
operation = error("operation retained across outer timeout")
models.append(Model("outer timeout keeps inner diagnostic", operation_error=operation,
                    expected=operation, outer=True))
assert len(models) == 16
for model in models:
    model.run()
print("PASS: 16 deterministic models cover all 12 design matrix rows")
```

## Interpretation and limitations

The 16 cases cover the 12 design rows, splitting controller timeout/cancellation and the four gather-primary types. It tests actual controller retention/arbitration, exact exception identity, diagnostics/error rooting, modeled registration, release-before-settlement, completed-only joins, one settlement/at-most-one gather, and actual appended byte-oracle reachability. It fails if the real extracted algorithm regresses to unguarded gather cancellation or selects release failure ahead of completed operation failure.

The worker, factory identity, event, settlement proof, release state and row bytes are model objects. Settlement approximates the existing helper's visible branch semantics; it does not execute that helper, its 10-second timer, real asyncio.Task cancellation counters, actual `owner_original`, SQL, production worker drain, or rollback. The extracted controller still passes its original entered timeout value, which is asserted to equal 10. The model settlement checkpoint represents expiry/interruption/completion without changing production budgets.

The model's outer-timeout case demonstrates diagnostic rooting after inner result discard and an independently surfaced outer error; it does not verify the actual `_canonical_await` implementation or scheduling. Pending operation completion is controlled at settlement, so other scheduling interleavings are not exhaustively covered. Assertion errors are identified as the exact object first rooted by actual `retain`, since pytest constructs them at runtime. Note assertions verify primary identity and secondary notification, not production wording.

ROOT must still review/execute appropriate static checks and the two real-native tests in the authorized SQL lane. Model success alone is not native drain, rollback, release or authority evidence. This proposal has not been executed by its author.
