from __future__ import annotations
import ast
import asyncio
from pathlib import Path
from types import SimpleNamespace
import pytest

PROPOSAL = Path(".superpowers/sdd/approval-views-full-projected-deadline-proposal.md")
source = PROPOSAL.read_text().split(chr(96)*3+"python\n",1)[1].split(chr(96)*3,1)[0]
test = next(n for n in ast.parse(source).body if isinstance(n,ast.AsyncFunctionDef))
exercise = next(n for n in test.body if isinstance(n,ast.AsyncFunctionDef))
start = next(i for i,n in enumerate(exercise.body) if isinstance(n,ast.AnnAssign) and isinstance(n.target,ast.Name) and n.target.id=="task")
controller = ast.AsyncFunctionDef(name="controller",args=ast.arguments(posonlyargs=[],args=[],kwonlyargs=[],kw_defaults=[],defaults=[]),body=exercise.body[start:],decorator_list=[])
controller_code = compile(ast.fix_missing_locations(ast.Module(body=[controller],type_ignores=[])),str(PROPOSAL)+"::actual-controller","exec")
support=ast.parse(Path("tests/owner_lockout_support.py").read_text())
helpers=[n for n in support.body if getattr(n,"name",None) in {"_tracked_worker","_settle_worker"}]
assert len(helpers)==2
views_ast=ast.parse(Path("tests/integration/storage/test_owner_approval_views.py").read_text())
gate=next(n for n in views_ast.body if getattr(n,"name",None)=="_exit_after_gate")
gate_code=compile(ast.Module(body=[gate],type_ignores=[]),"actual-pre-exit-helper","exec")
gated=next(n for n in exercise.body if getattr(n,"name",None)=="gated_exit")
gated_code=compile(ast.Module(body=[gated],type_ignores=[]),str(PROPOSAL)+"::actual-gate","exec")
helper_code=compile(ast.Module(body=helpers,type_ignores=[]),"actual-support-helpers","exec")
assert sum(isinstance(n,ast.Call) and ast.unparse(n.func)=="task.result" for n in ast.walk(controller))==1
assert not any(isinstance(n,ast.Call) and ast.unparse(n.func) in {"task.cancel","asyncio.gather"} for n in ast.walk(controller))

class Model:
    def __init__(self,name,*,operation="deny",entered_error=False,patch_error=False,
                 controller_permission=False,cancel_completion=False,proof=False,
                 settlement_permission=False,interrupt_settle=False,unresolved=False,
                 construction=False,before_enter=False,during_settle=False,lookup_fault=False):
        self.name=name
        self.during_settle=during_settle
        self.lookup_fault=lookup_fault
        self.original_calls=0
        self.operation=operation
        self.entered_error=entered_error
        self.patch_error=patch_error
        self.cancel_completion=cancel_completion
        self.proof=proof
        self.interrupt_settle=interrupt_settle
        self.unresolved=unresolved
        self.construction=construction
        self.before_enter=before_enter
        self.C=(PermissionError if controller_permission else RuntimeError)("controller")
        self.P=PermissionError("reader denial")
        self.O=asyncio.CancelledError("reader cancellation") if operation=="cancel" else ValueError("unexpected reader")
        self.S=asyncio.CancelledError("settlement interruption") if interrupt_settle else (PermissionError if settlement_permission else RuntimeError)("release proof")
        self.worker=None
        self.registry=[]
        self.custody={"errors":[],"diagnostics":[]}
        self.events=[]
        self.settle_calls=0
        self.proof_calls=0
        self.captured_controller=None
        self.controller_task=None
        self.factory=object()
        self.boundary=object()
        self.clock=SimpleNamespace(now=lambda:None)

    async def reader(self):
        self.events.append("reader_started")
        if self.before_enter:
            raise self.O
        try:
            await self.gated_exit(object())
        except asyncio.CancelledError:
            if self.during_settle:
                raise self.O
            if not self.unresolved:
                raise
        if self.unresolved:
            try:
                await self.finish.wait()
            except asyncio.CancelledError:
                self.events.append("intentional_retained_child")
                await self.finish.wait()
        elif self.cancel_completion:
            await self.finish.wait()
        self.events.append("reader_completed")
        if self.operation=="deny":
            raise self.P
        if self.operation in {"unexpected","cancel"}:
            raise self.O
        return object()

    async def real_exit(self,uow,*args):
        assert asyncio.current_task() is self.worker
        assert self.entered.is_set()
        self.original_calls+=1
        assert self.original_calls==1
        self.events.append("actual_exit_delegated")
        return None

    def lookup(self,factory):
        assert factory is self.factory
        if self.lookup_fault:
            raise self.S
        return self.custody

    def reader_factory(self,h):
        if self.construction:
            raise self.C
        return SimpleNamespace(approvals=lambda context,filters:self.reader())

    def create_task(self,coro):
        assert self.worker is None
        self.worker=asyncio.create_task(coro)
        self.events.append("allocated")
        return self.worker

    async def wait_for(self,coro,timeout):
        assert timeout==2
        self.events.append("entered_wait")
        if self.entered_error or self.before_enter:
            coro.close()
            await asyncio.sleep(0)
            raise self.C
        return await asyncio.wait_for(coro,timeout)

    async def wait(self,workers,**kwargs):
        assert workers==(self.worker,)
        if not kwargs:
            self.events.append("completion_wait")
            assert self.release.is_set() and self.entered.is_set()
            self.completion_observation.set()
            try:
                result=await asyncio.wait(workers)
            except asyncio.CancelledError as error:
                self.captured_controller=error
                assert self.worker.cancelling()==0,"completion wait propagated cancel"
                self.events.append("controller_cancel_observed")
                raise
            assert self.worker in result[0]
            self.events.append("completion_observed")
            return result
        assert kwargs=={"timeout":10}
        self.events.append("settlement_wait")
        if self.interrupt_settle:
            raise self.S
        if self.unresolved:
            await asyncio.sleep(0)
            assert not self.worker.done()
            return set(),{self.worker}
        return await asyncio.wait(workers,timeout=10)

    def patch(self,obj,attribute,value):
        assert obj is self.clock and attribute=="now"
        assert self.entered.is_set() and self.original_calls==0
        self.events.append("boundary_patch")
        if self.patch_error:
            raise self.C
        setattr(obj,attribute,value)
        assert obj.now() is self.boundary

    def proof_check(self,custody,*,worker):
        assert custody is self.custody and worker is self.worker
        assert worker.done()
        self.proof_calls+=1
        self.events.append("proof")
        if self.proof:
            raise self.S

    def note(self,primary,message):
        primary.add_note(message)

    async def run(self):
        self.entered=asyncio.Event()
        self.release=asyncio.Event()
        self.finish=asyncio.Event()
        self.completion_observation=asyncio.Event()
        proxy=SimpleNamespace(create_task=self.create_task,wait_for=self.wait_for,wait=self.wait,Task=asyncio.Task)
        helper_ns={"asyncio":proxy,"_FIXTURE_WORKERS":self.registry,
                   "owner_custody_for":self.lookup,
                   "require_owner_originals_released":self.proof_check,
                   "owner_cleanup_note":self.note}
        exec(helper_code,helper_ns)
        actual_settle=helper_ns["_settle_worker"]
        async def settle(factory,worker,release,primary):
            self.settle_calls+=1
            assert self.settle_calls==1
            assert factory is self.factory and worker is self.worker and release is self.release
            assert release.is_set()
            assert primary is not self.P
            if primary is None:
                assert worker.done(),"normal settlement started before completion"
            self.events.append("settlement_start")
            return await actual_settle(factory,worker,release,primary)
        namespace={"asyncio":proxy,"pytest":pytest,"case":SimpleNamespace(custody=self.custody),
                   "h":SimpleNamespace(factory=self.factory,context=object(),clock=self.clock),
                   "entered":self.entered,"release":self.release,"boundary":self.boundary,
                   "monkeypatch":SimpleNamespace(setattr=self.patch),"_reader":self.reader_factory,
                   "ApprovalFilter":lambda **kwargs:object(),"lockout_support":SimpleNamespace(
                       _tracked_worker=helper_ns["_tracked_worker"],_settle_worker=settle,_cleanup_note=self.note)}
        namespace["original_exit"]=self.real_exit
        exec(gate_code,namespace)
        exec(gated_code,namespace)
        self.gated_exit=namespace["gated_exit"]
        exec(controller_code,namespace)
        self.controller_task=asyncio.create_task(namespace["controller"]())
        caught=None
        try:
            if self.cancel_completion:
                await self.completion_observation.wait()
                self.controller_task.cancel("external controller")
            try:
                await self.controller_task
            except BaseException as error:
                caught=error
            assert self.release.is_set()
            assert self.settle_calls==(0 if self.construction else 1)
            C=self.captured_controller if self.cancel_completion else self.C
            has_controller=self.entered_error or self.patch_error or self.cancel_completion or self.before_enter or self.construction
            if has_controller:
                assert caught is C,(self.name,caught,C)
                assert any(e is C for e in self.custody["diagnostics"])
            elif self.operation in {"unexpected","cancel"}:
                assert caught is self.O,(self.name,caught,self.O)
            elif self.proof or self.interrupt_settle or self.lookup_fault:
                assert caught is self.S,(self.name,caught,self.S)
            elif self.operation=="return":
                assert isinstance(caught,pytest.fail.Exception) and "DID NOT RAISE" in str(caught)
            else:
                assert caught is None,(self.name,caught)
                assert any(e is self.P for e in self.custody["diagnostics"])
            retained=self.proof or self.interrupt_settle or self.unresolved or self.lookup_fault
            assert bool(self.registry)==bool(retained and not self.construction),(self.name,self.registry)
            if self.lookup_fault:
                assert self.proof_calls==0 and not self.custody["errors"]
                assert any(e is self.S for e in self.custody["diagnostics"])
                if has_controller:
                    assert any("projected_deadline_settlement_secondary:" in n for n in getattr(C,"__notes__",()))
            elif retained:
                assert self.custody["errors"]
                expected_error=self.custody["errors"][-1] if self.unresolved else self.S
                assert any(e is expected_error for e in self.custody["errors"])
                if self.unresolved:
                    assert str(expected_error)=="owner_lockout_fixture_worker_unresolved"
                    assert not self.worker.done()
                if has_controller:
                    assert any("owner_lockout_worker_cleanup_unresolved:" in n for n in getattr(C,"__notes__",()))
                else:
                    assert any(e is self.S for e in self.custody["diagnostics"])
                    if self.operation in {"unexpected","cancel"}:
                        assert any("projected_deadline_settlement_secondary:" in n for n in getattr(self.O,"__notes__",()))
            if not has_controller and self.worker is not None:
                assert self.events.index("completion_observed") < self.events.index("settlement_start")
                assert self.worker.cancelling()==0
            if has_controller and (self.before_enter or self.during_settle):
                assert any(e is self.O for e in self.custody["diagnostics"])
                assert any("projected_deadline_operation_secondary:" in n for n in getattr(C,"__notes__",()))
            if self.proof and not has_controller and self.operation=="deny":
                assert any(e is self.P for e in self.custody["diagnostics"])
            if self.during_settle:
                assert any(e is self.O for e in self.custody["diagnostics"])
            if not self.lookup_fault and not self.construction and not self.before_enter:
                # Actual gate delegates the fake original on the exact reader task.
                assert self.original_calls==1
                if not has_controller:
                    assert self.events.index("boundary_patch") < self.events.index("actual_exit_delegated") < self.events.index("reader_completed")
            print("PASS",self.name)
        finally:
            # Model-only drain of deliberately retained synthetic tasks, never native cleanup.
            self.release.set()
            self.finish.set()
            if self.worker is not None:
                done,_=await asyncio.wait((self.worker,),timeout=1)
                assert self.worker in done,"model-only child teardown failed"
                try:
                    self.worker.result()
                except BaseException:
                    pass
            if not self.controller_task.done():
                self.controller_task.cancel()
                try:
                    await self.controller_task
                except BaseException:
                    pass

async def main():
    models=[
        Model("normal denial"),
        Model("unexpected return",operation="return"),
        Model("unexpected operation",operation="unexpected"),
        Model("reader cancellation",operation="cancel"),
        Model("entered wait failure",entered_error=True),
        Model("boundary patch failure",patch_error=True),
        Model("boundary PermissionError is not reader denial",patch_error=True,controller_permission=True),
        Model("controller cancellation during completion",cancel_completion=True),
        Model("expected denial plus proof failure",proof=True),
        Model("settlement PermissionError is not reader denial",proof=True,settlement_permission=True),
        Model("unexpected operation plus proof failure",operation="unexpected",proof=True),
        Model("unexpected return plus proof failure",operation="return",proof=True),
        Model("controller operation and proof failure",operation="unexpected",before_enter=True,proof=True),
        Model("second interruption during settlement",entered_error=True,interrupt_settle=True),
        Model("settlement interruption without controller",interrupt_settle=True),
        Model("operation plus settlement interruption",operation="unexpected",interrupt_settle=True),
        Model("unresolved retained child",entered_error=True,unresolved=True),
        Model("reader failure before entered",before_enter=True,operation="unexpected"),
        Model("reader construction failure",construction=True),
        Model("operation emerges during settlement",operation="unexpected",entered_error=True,during_settle=True),
        Model("operation during settlement plus proof failure",operation="unexpected",entered_error=True,during_settle=True,proof=True),
        Model("controller plus pre-retention settlement fault",entered_error=True,lookup_fault=True),
        Model("controller operation plus pre-retention settlement fault",before_enter=True,operation="unexpected",lookup_fault=True),
        Model("expected denial plus pre-retention settlement fault",lookup_fault=True),
        Model("unexpected operation plus pre-retention settlement fault",operation="unexpected",lookup_fault=True),
    ]
    entered_timeout=Model("entered timeout",entered_error=True)
    entered_timeout.C=TimeoutError("entered timeout")
    models.append(entered_timeout)
    for model in models:
        async with asyncio.timeout(5):
            await model.run()
    print(f"PASS: {len(models)} exact-controller/actual-worker-and-preexit-helper real-asyncio models; no native, canonical outer-timeout, or authority coverage")

asyncio.run(main())

