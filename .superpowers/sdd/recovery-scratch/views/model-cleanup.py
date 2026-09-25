from __future__ import annotations
import ast
import asyncio
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any
import pytest

PROPOSAL=Path(".superpowers/sdd/approval-views-cleanup-failure-cancellation-proposal.md")
source=PROPOSAL.read_text().split(chr(96)*3+"python\n",1)[1].split(chr(96)*3,1)[0]
test=next(n for n in ast.parse(source).body if isinstance(n,ast.AsyncFunctionDef))
exercise=next(n for n in test.body if isinstance(n,ast.AsyncFunctionDef))
exercise_code=compile(ast.Module(body=[exercise],type_ignores=[]),str(PROPOSAL)+"::whole-exercise","exec")
support=ast.parse(Path("tests/owner_lockout_support.py").read_text())
helpers=[n for n in support.body if getattr(n,"name",None) in {"_tracked_worker","_settle_worker"}]
assert len(helpers)==2
helper_code=compile(ast.Module(body=helpers,type_ignores=[]),"actual-worker-helpers","exec")
assert sum(isinstance(n,ast.Call) and ast.unparse(n.func)=="lockout_support._settle_worker" for n in ast.walk(exercise))==2

class Model:
    def __init__(self,name,*flags,failure="cancel",expected="pass"):
        self.name=name
        self.flags=set(flags)
        self.failure=failure
        self.expected=expected
        self.C=RuntimeError(f"{failure} gate") if "controller_matching" in flags else ValueError("controller")
        self.O=RuntimeError("wrong operation args") if "wrong_message" in flags else LookupError("unexpected reader")
        if "matching_note" in flags:
            self.O.add_note(f"{failure} gate")
        self.P=asyncio.CancelledError("probe cancel") if "probe_cancel" in flags else LookupError("probe operation")
        self.S=asyncio.CancelledError("settlement interrupt") if any("interrupt" in f for f in flags) else RuntimeError(f"{failure} gate" if "settlement_matching" in flags else "release proof")
        self.factory=object()
        self.custody={"errors":[],"diagnostics":[]}
        self.registry=[]
        self.tasks={}
        self.originals=[]
        self.event_objects=[]
        self.trace=[]
        self.settles={}
        self.failed_proof=set()
        self.reader_error=None
        self.probe_wait_error=None
        self.external_error=None

    def event(self):
        event=asyncio.Event()
        self.event_objects.append(event)
        return event

    def released(self):
        return self.event_objects[1].is_set()

    def create_task(self,coro):
        role="reader" if not self.tasks else "probe"
        if role=="probe" and "probe_construct" in self.flags:
            coro.close()  # Explicit injected task-construction failure; model-only coroutine.
            raise self.C
        model=self
        class ObservedTask(asyncio.Task):
            def cancel(self,msg=None):
                model.trace.append((role,"cancel",msg))
                if role=="reader" and msg is None:
                    if "absent_cancel" in model.flags:
                        model.event_objects[1].set()
                        return False
                return super().cancel(msg)
        task=ObservedTask(coro)
        self.tasks[role]=task
        return task

    async def wait_for(self,target,timeout):
        assert timeout==2
        if isinstance(target,asyncio.Task):
            assert target is self.tasks["probe"]
            if "probe_controller" in self.flags:
                await asyncio.sleep(0)
                raise self.C
            try:
                return await asyncio.wait_for(target,timeout)
            except BaseException as error:
                self.probe_wait_error=error
                raise
        if "entered_error" in self.flags or "early_reader" in self.flags:
            target.close()
            await asyncio.sleep(0)
            raise self.C
        return await asyncio.wait_for(target,timeout)

    async def wait(self,workers,**kwargs):
        task,=workers
        role=next(role for role,t in self.tasks.items() if t is task)
        if not kwargs:
            assert role=="reader"
            if "after_cancel" in self.flags:
                raise self.C
            if "external" in self.flags:
                await self.exit_started.wait()
                before=task.cancelling()
                asyncio.current_task().cancel("external controller")
                try:
                    return await asyncio.wait(workers)
                except asyncio.CancelledError as error:
                    self.external_error=error
                    assert task.cancelling()==before,"completion propagated cancellation"
                    raise
            return await asyncio.wait(workers)
        assert kwargs=={"timeout":10}
        if role+"_interrupt" in self.flags:
            raise self.S
        if role=="reader" and "unresolved" in self.flags:
            await asyncio.sleep(0)
            assert not task.done()
            return set(),{task}
        return await asyncio.wait(workers,timeout=10)

    def lookup(self,factory):
        assert factory is self.factory
        role=self.settling_role
        if role+"_lookup" in self.flags:
            raise self.S
        return self.custody

    def proof(self,custody,*,worker):
        assert custody is self.custody and worker.done()
        role=next(role for role,t in self.tasks.items() if t is worker)
        if role+"_proof" in self.flags or any(u.owner is worker and not u.terminal_release_complete for u in self.originals):
            self.failed_proof.add(role)
            raise self.S

    def patch(self,obj,name,value):
        assert obj is self.Uow and name in ("__aexit__","rollback")
        setattr(obj,name,value)

    async def run(self):
        model=self
        self.finish=asyncio.Event()
        self.exit_started=asyncio.Event()
        class Uow:
            def __init__(self):
                self.owner=None
                self.transaction_outcome=None
                self.terminal_release_complete=False
                self.exit_calls=0
            async def __aenter__(self):
                self.owner=asyncio.current_task()
                assert self.owner in model.tasks.values()
                self.role=next(r for r,t in model.tasks.items() if t is self.owner)
                model.originals.append(self)
                model.trace.append((self.role,"enter"))
                return self
            async def rollback(self):
                assert asyncio.current_task() is self.owner
                if self.role=="probe":
                    if "probe_timeout" in model.flags:
                        await model.finish.wait()
                    if "probe_error" in model.flags or "probe_cancel" in model.flags:
                        raise model.P
                model.trace.append((self.role,"rollback"))
                self.transaction_outcome=SimpleNamespace(state="rolled_back",exit_complete=False)
            async def __aexit__(self,*args):
                assert asyncio.current_task() is self.owner
                self.exit_calls+=1
                assert self.exit_calls==1
                model.trace.append((self.role,"real_exit"))
                if self.role=="reader":
                    model.exit_started.set()
                    if "external" in model.flags:
                        await model.finish.wait()
                    if "unresolved" in model.flags:
                        try:
                            await model.finish.wait()
                        except asyncio.CancelledError:
                            await model.finish.wait()
                    if "original_exit_error" in model.flags:
                        raise model.O
                self.terminal_release_complete=True
                self.transaction_outcome=SimpleNamespace(state="rolled_back",exit_complete=True)
        self.Uow=Uow

        async def reader():
            if "early_reader" in self.flags:
                raise self.O
            try:
                async with Uow() as uow:
                    self.trace.append(("reader","rollback_request"))
                    await uow.rollback()
            except BaseException as error:
                self.reader_error=error
                self.trace.append(("reader","operation_caught"))
                if "reader_error" in self.flags:
                    raise self.O
                if "reader_return" in self.flags:
                    return object()
                raise
            return object()

        def reader_factory(h):
            if "reader_construct" in self.flags:
                raise self.C
            return SimpleNamespace(approvals=lambda context,filters:reader())

        @asynccontextmanager
        async def owner_original(factory):
            assert factory is self.factory
            assert asyncio.current_task() is self.tasks["probe"]
            assert self.tasks["reader"].done() and self.settles["reader"]==1
            async with Uow() as uow:
                yield uow

        async def harness(case):
            return SimpleNamespace(factory=self.factory,context=object())

        proxy=SimpleNamespace(Event=self.event,Task=asyncio.Task,CancelledError=asyncio.CancelledError,
                              create_task=self.create_task,wait_for=self.wait_for,wait=self.wait)
        helper_ns={"asyncio":proxy,"_FIXTURE_WORKERS":self.registry,"owner_custody_for":self.lookup,
                   "require_owner_originals_released":self.proof,"owner_cleanup_note":lambda e,n:e.add_note(n)}
        exec(helper_code,helper_ns)
        actual_settle=helper_ns["_settle_worker"]
        async def settle(factory,worker,release,primary):
            role=next(r for r,t in self.tasks.items() if t is worker)
            self.settling_role=role
            self.settles[role]=self.settles.get(role,0)+1
            assert self.settles[role]==1 and self.released() and release.is_set()
            if primary is None:
                assert worker.done(),"normal settlement manufactured outcome"
            self.trace.append((role,"settle"))
            return await actual_settle(factory,worker,release,primary)
        ns={"asyncio":proxy,"sys":sys,"pytest":pytest,"Any":Any,"case":SimpleNamespace(custody=self.custody),
            "failure":self.failure,"AsyncUnitOfWork":Uow,"_accepted_owner_memory_harness":harness,
            "_reader":reader_factory,"ApprovalFilter":lambda:object(),"owner_original":owner_original,
            "monkeypatch":SimpleNamespace(setattr=self.patch),"lockout_support":SimpleNamespace(
                _tracked_worker=helper_ns["_tracked_worker"],_settle_worker=settle,_cleanup_note=lambda e,n:e.add_note(n))}
        exec(exercise_code,ns)
        self.controller=asyncio.create_task(ns["exercise"]())
        caught=None
        try:
            try:
                await self.controller
            except BaseException as error:
                caught=error
            assert self.released()
            assert all(self.settles.get(role)==1 for role in self.tasks)
            if self.expected=="pass":
                assert caught is None,(self.name,caught)
                assert set(self.tasks)==({"reader","probe"} if self.failure=="cancel" else {"reader"})
                assert self.reader_error.args==(() if self.failure=="cancel" else (f"{self.failure} gate",))
                assert self.trace.index(("reader","rollback_request")) < self.trace.index(("reader","real_exit")) < self.trace.index(("reader","operation_caught"))
                cancellations=[x for x in self.trace if x[:2]==("reader","cancel")]
                assert cancellations==([("reader","cancel",None)] if self.failure=="cancel" else [])
                if self.failure=="rollback":
                    assert ("reader","rollback") not in self.trace
                assert any(e is self.reader_error for e in self.custody["diagnostics"])
                assert not self.registry and not self.custody["errors"]
                assert all(u.terminal_release_complete and u.exit_calls==1 for u in self.originals)
                if self.failure=="cancel":
                    assert self.tasks["reader"] is not self.tasks["probe"]
                    assert self.trace.index(("reader","real_exit"))<self.trace.index(("probe","enter"))
            elif self.expected in {"C","O","S","P"}:
                assert caught is getattr(self,self.expected),(self.name,caught,self.expected)
            elif self.expected=="external":
                assert caught is self.external_error and isinstance(caught,asyncio.CancelledError)
            elif self.expected=="probe_wait":
                assert caught is self.probe_wait_error and isinstance(caught,TimeoutError)
            elif self.expected=="assert":
                assert isinstance(caught,AssertionError),(self.name,caught)
            elif self.expected=="pytest":
                assert isinstance(caught,pytest.fail.Exception),(self.name,caught)
            else:
                raise AssertionError(self.expected)
            if caught is self.C:
                assert any(e is self.C for e in self.custody["diagnostics"])
            if "early_reader" in self.flags or "reader_error" in self.flags:
                assert any(e is self.O for e in self.custody["diagnostics"])
            if "probe_error" in self.flags or "probe_cancel" in self.flags:
                assert any(e is self.P for e in self.custody["diagnostics"])
            for role in self.tasks:
                retained=role in self.failed_proof or role+"_lookup" in self.flags or role+"_interrupt" in self.flags or (role=="reader" and "unresolved" in self.flags)
                assert ((self.factory,self.tasks[role]) in self.registry)==retained,(self.name,role,self.registry)
                if role+"_lookup" in self.flags:
                    assert any(e is self.S for e in self.custody["diagnostics"])
            if ("reader_error" in self.flags and "reader_proof" in self.flags):
                assert any("cleanup_reader_settlement_secondary:" in n for n in self.O.__notes__)
            if ("probe_controller" in self.flags and "probe_error" in self.flags):
                assert any("cleanup_probe_operation_secondary:" in n for n in self.C.__notes__)
            if ("entered_error" in self.flags and "reader_proof" in self.flags) or ("probe_error" in self.flags and "probe_proof" in self.flags):
                primary=self.C if {"entered_error","probe_controller"} & self.flags else self.P
                assert any("owner_lockout_worker_cleanup_unresolved:" in n for n in primary.__notes__)
            if "original_exit_error" in self.flags and self.failure=="cancel":
                assert any("owner approval cancellation cleanup raised LookupError: unexpected reader" in n for n in self.reader_error.__notes__)
            if "wrong_message" in self.flags and "reader_proof" in self.flags and self.expected=="O":
                assert any("cleanup_reader_settlement_secondary:" in n for n in self.O.__notes__)
            if "reader_proof" in self.flags:
                assert any(error is self.S for error in self.custody["errors"])
            if {"early_reader","wrong_message","reader_proof"} <= self.flags:
                assert any("cleanup_reader_operation_secondary:" in note for note in self.C.__notes__)
                assert any("owner_lockout_worker_cleanup_unresolved:" in note for note in self.C.__notes__)
            print("PASS",self.name)
        finally:
            # Model-only task draining after retention assertions, never native release proof.
            for event in self.event_objects:
                event.set()
            self.finish.set()
            for task in self.tasks.values():
                done,_=await asyncio.wait((task,),timeout=1)
                assert task in done,"model child did not stop"
                try:
                    task.result()
                except BaseException:
                    pass
            assert self.controller.done()

async def main():
    cases=[
        Model("normal rollback",failure="rollback"),
        Model("normal exit",failure="exit"),
        Model("normal argument-free cancellation"),
        Model("absent cancellation","absent_cancel",expected="pytest"),
        Model("rollback returned","reader_return",failure="rollback",expected="pytest"),
        Model("exit returned","reader_return",failure="exit",expected="pytest"),
        Model("cancel returned","reader_return",expected="pytest"),
        Model("unexpected reader outcome","reader_error",expected="O"),
        Model("wrong rollback message","reader_error","wrong_message",failure="rollback",expected="O"),
        Model("wrong exit message plus matching note","reader_error","wrong_message","matching_note",failure="exit",expected="O"),
        Model("wrong rollback message plus proof","reader_error","wrong_message","reader_proof",failure="rollback",expected="O"),
        Model("wrong args matching note plus proof","reader_error","wrong_message","matching_note","reader_proof",failure="exit",expected="O"),
        Model("controller before cancellation","entered_error",expected="C"),
        Model("controller after cancellation","after_cancel",expected="C"),
        Model("matching controller error not expected O","entered_error","controller_matching",failure="rollback",expected="C"),
        Model("matching settlement error not expected O","reader_proof","settlement_matching",failure="exit",expected="S"),
        Model("external completion cancellation nonpropagation","external",expected="external"),
        Model("reader failure before entered","early_reader",expected="C"),
        Model("reader construction","reader_construct",expected="C"),
        Model("reader proof failure","reader_proof",expected="S"),
        Model("operation plus reader proof","reader_error","reader_proof",expected="O"),
        Model("controller plus reader proof","entered_error","reader_proof",expected="C"),
        Model("controller operation and reader proof","early_reader","reader_proof",expected="C"),
        Model("controller wrongmessage matchingnote proof","early_reader","wrong_message","matching_note","reader_proof",failure="exit",expected="C"),
        Model("pre-retention reader lookup","reader_lookup",expected="S"),
        Model("controller operation lookup","early_reader","reader_lookup",expected="C"),
        Model("reader settlement interruption","reader_interrupt",expected="S"),
        Model("controller settlement interruption","entered_error","reader_interrupt",expected="C"),
        Model("unresolved reader retained","after_cancel","unresolved",expected="C"),
        Model("same-task rescue exit failure","original_exit_error",expected="S"),
        Model("probe operation","probe_error",expected="P"),
        Model("probe cancellation","probe_cancel",expected="P"),
        Model("actual two-second probe timeout","probe_timeout",expected="probe_wait"),
        Model("probe proof","probe_proof",expected="S"),
        Model("probe operation plus proof","probe_error","probe_proof",expected="P"),
        Model("probe construction","probe_construct",expected="C"),
        Model("probe controller operation proof","probe_controller","probe_error","probe_proof",expected="C"),
        Model("probe pre-retention lookup","probe_lookup",expected="S"),
        Model("probe settlement interruption","probe_interrupt",expected="S"),
    ]
    for model in cases:
        async with asyncio.timeout(5):
            await model.run()
    print(f"PASS: {len(cases)} whole-exercise real-asyncio models; fake UoW/reader/proof, no native or outer-canonical coverage")

asyncio.run(main())

