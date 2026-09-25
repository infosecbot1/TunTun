from __future__ import annotations
import __future__
import ast
import asyncio
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace as NS
from uuid import UUID, uuid4

PROPOSAL = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".superpowers/sdd/approval-final-boundaries-missing-action-table-proposal.md")
body = PROPOSAL.read_text().split(chr(96) * 3 + "python\n", 1)[1].split(chr(96) * 3, 1)[0]
target = next(n for n in ast.parse(body).body if isinstance(n, ast.AsyncFunctionDef))
exercise = next(n for n in target.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "exercise")

def selected(path, names):
    tree = ast.parse(Path(path).read_text())
    nodes = [n for n in tree.body if getattr(n, "name", None) in names]
    assert len(nodes) == len(names), names
    return nodes

real_helpers = selected("tests/fixtures/owner_lockout_custody.py", {
    "owner_custody_for", "owner_cleanup_note", "require_owner_originals_released",
    "require_owner_observation", "close_owner_original", "owner_original",
}) + selected("tests/owner_lockout_support.py", {"_canonical_sql", "_cleanup_note"})
real_boundary = selected("apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py", {"SqlEnrollmentActionOwnershipBoundary"})

def code(nodes, name):
    return compile(ast.Module(body=nodes, type_ignores=[]), name, "exec",
                   flags=__future__.annotations.compiler_flag)

class Binding:
    def __init__(self):
        self.proposal_id = uuid4()

class WrongPermission(PermissionError):
    pass

class Model:
    def __init__(self, name, **cfg):
        self.name, self.cfg = name, cfg
        self.schema = set(cfg.get("schema", ("action_proposals",)))
        self.trace, self.reads = [], 0
        self.stage = "initial"
        self.restore_calls, self.request_calls, self.ownership_calls = 0, 0, 0
        self.allocations, self.sql, self.ddl = {}, {}, []
        self.binding = Binding()
        self.S = asyncio.CancelledError("setup cancel") if cfg.get("s_cancel") else RuntimeError("setup sentinel")
        self.O = {
            "wrong": PermissionError("wrong missing table error"),
            "subclass": WrongPermission("action_ownership_store_unavailable"),
            "unexpected": LookupError("operation sentinel"),
            "cancel": asyncio.CancelledError("operation cancel"),
        }.get(cfg.get("operation"), None)
        if cfg.get("s_exact"):
            self.S = PermissionError("action_ownership_store_unavailable")
        self.R = asyncio.CancelledError("restoration cancel") if cfg.get("r_cancel") else RuntimeError("restoration sentinel")
        if cfg.get("r_exact"):
            self.R = PermissionError("action_ownership_store_unavailable")
        self.C = ValueError("instrumentation sentinel")
        self.K = ArithmeticError("sticky custody sentinel")
        self.restore_error = None
        self.setup_error = None
        self.operation_error = None
        self.result_error = None
        self.custody = dict(factory=None, pending_original=None, originals=[],
                            pending_native=None, pending_engine=None, pending_connection=None,
                            native_connections=[], connections=[], paths=("model-only",),
                            errors=[], diagnostics=[])
        self.factory = self.Factory(self)
        self.custody["factory"] = self.factory
        self.ns = dict(asyncio=asyncio, asynccontextmanager=asynccontextmanager,
                       OWNER_LOCKOUT_CUSTODY=[self.custody],
                       _registry_snapshot=lambda path: None, UUID=UUID, ActionBinding=Binding)
        exec(code(real_helpers + real_boundary, "actual-owner-helpers-and-ownership-boundary"), self.ns)
        self.actual_sql = self.ns["_canonical_sql"]
        self.data = ((), (), ("pending", None), None, 0, (("original-audit",),))
        self.ownership = self.ns["SqlEnrollmentActionOwnershipBoundary"]()
        self.family = NS(require_lockout_recovery_qualified_in_uow=self.never_family)
        self.service = NS(_action_ownership=self.ownership, _lockout_family=self.family)
        self.h = NS(factory=self.factory, child_id=uuid4(), identity=NS(identity_services=NS(
            enrollments=self.service, enrollment_mutations=NS(request=self.request))))
        self.case = NS(factory=self.factory, custody=self.custody)
        self.ns.update(case=self.case, h=self.h, consent=object(),
                       lockout_support=NS(_canonical_sql=self.canonical_sql,
                                          _cleanup_note=self.ns["_cleanup_note"]),
                       _coordinator=lambda h, consent: object(), _prepare=self.prepare,
                       _request_command=lambda prepared: NS(action_binding=self.binding),
                       _rollback_state=self.rollback_state,
                       monkeypatch=NS(context=self.PatchContextFactory))
        exec(code([exercise], str(PROPOSAL) + "::whole-exercise"), self.ns)

    class Factory:
        def __init__(self, model):
            self.model = model
            self._active_owner = None
        def __call__(self):
            m = self.model
            assert self._active_owner is None
            u = m.Original(m, m.stage)
            m.allocations[m.stage] = m.allocations.get(m.stage, 0) + 1
            m.custody["originals"].append((u, asyncio.current_task()))
            return u

    class Original:
        def __init__(self, model, role):
            self.m, self.role = model, role
            self.terminal_release_complete = False
            self.transaction_outcome = None
            self.local_schema = None
            self.committed = False
        def failure(self):
            return self.m.cfg.get("setup" if self.role == "setup" else "restore", "") if self.role in {"setup", "restore"} else ""
        def error(self):
            return self.m.S if self.role == "setup" else self.m.R
        async def __aenter__(self):
            assert self.m.factory._active_owner is None
            self.m.factory._active_owner = asyncio.current_task()
            self.local_schema = set(self.m.schema)
            return self
        async def run_sync(self, operation):
            self.m.sql[self.role] = self.m.sql.get(self.role, 0) + 1
            if self.failure() == "run_before":
                raise self.error()
            result = operation(self.m.Tx(self))
            if self.failure() == "run_after":
                raise self.error()
            return result
        async def commit(self):
            if self.failure() == "commit_before":
                raise self.error()
            self.m.schema = set(self.local_schema)
            self.committed = True
            self.transaction_outcome = NS(state="committed", exit_complete=False)
            if self.failure() == "commit_after":
                raise self.error()
        async def rollback(self):
            self.transaction_outcome = NS(state="rolled_back", exit_complete=False)
        def release(self):
            if self.transaction_outcome is None:
                self.transaction_outcome = NS(state="rolled_back", exit_complete=False)
            self.transaction_outcome.exit_complete = True
            self.terminal_release_complete = True
            self.m.factory._active_owner = None
        async def __aexit__(self, et, error, tb):
            if self.transaction_outcome is None:
                await self.rollback()
            if self.role == "request" and self.m.cfg.get("request_retained"):
                return False
            if self.failure() == "exit_retained":
                raise self.error()
            self.release()
            if self.failure() == "exit_released":
                raise self.error()
            return False
        async def aclose(self):
            if self.failure() == "exit_retained":
                raise RuntimeError("model retained native")
            self.release()

    class Tx:
        def __init__(self, original):
            self.u = original
        def exec_driver_sql(self, sql, params=()):
            m, names = self.u.m, self.u.local_schema
            if sql == "SELECT name FROM sqlite_master WHERE type='table' AND name IN (?,?)":
                assert params == ("action_proposals", "damaged_action_proposals")
                rows = [(n,) for n in sorted(names) if n in params]
                return NS(fetchall=lambda: rows)
            if sql == "ALTER TABLE action_proposals RENAME TO damaged_action_proposals":
                assert "action_proposals" in names and "damaged_action_proposals" not in names
                names.remove("action_proposals"); names.add("damaged_action_proposals")
                m.ddl.append((self.u.role, sql))
                return NS()
            if sql == "ALTER TABLE damaged_action_proposals RENAME TO action_proposals":
                assert "damaged_action_proposals" in names and "action_proposals" not in names
                names.remove("damaged_action_proposals"); names.add("action_proposals")
                m.ddl.append((self.u.role, sql))
                return NS()
            if sql == "SELECT 1 FROM sqlite_master WHERE type='table' AND name='action_proposals'":
                return NS(first=lambda: (1,) if "action_proposals" in names else None)
            if sql == "SELECT 1 FROM action_proposals WHERE id=?":
                assert params == (str(m.binding.proposal_id),)
                return NS(first=lambda: (1,))
            raise AssertionError(("unmodeled SQL", sql))

    async def prepare(self, h, coordinator):
        assert h is self.h
        return None, None, NS(binding=self.binding), uuid4()

    def rollback_state(self, tx, proposal, grant, child):
        assert proposal == self.binding.proposal_id and child == self.h.child_id
        # The original six-component read is an explicit detached-data seam.
        # Initial ambiguous-schema cases model only the two-name fixture fault.
        return self.data

    async def canonical_sql(self, factory, operation, *, commit=False):
        assert factory is self.factory
        stage = {"hide_action_table": "setup", "restore_action_table": "restore"}.get(operation.__name__)
        if stage is None:
            self.reads += 1
            stage = "before" if self.reads == 1 else "after"
        self.stage = stage
        self.trace.append(("canonical", stage, commit))
        if stage == "restore":
            self.restore_calls += 1
            if self.cfg.get("sticky"):
                sticky = self.setup_error if self.cfg["sticky"] == "same_setup" else self.K
                assert sticky is not None
                self.custody["errors"].append(sticky)
                if self.cfg.get("pre_record"):
                    self.custody["diagnostics"].append(sticky)
        try:
            return await self.actual_sql(factory, operation, commit=commit)
        except BaseException as error:
            if stage == "restore":
                self.restore_error = error
            elif stage == "setup":
                self.setup_error = error
            raise

    async def never_family(self, *args, **kwargs):
        raise AssertionError("unexpected family call")

    async def request(self, command, grant):
        self.stage = "request"
        self.request_calls += 1
        try:
            async with self.factory() as uow:
                try:
                    self.ownership_calls += 1
                    await self.ownership.require_unstaged_in_uow(uow, command.action_binding)
                except BaseException as error:
                    assert type(error) is PermissionError and error.args == ("action_ownership_store_unavailable",)
                    mode = self.cfg.get("operation", "expected")
                    if mode == "returned":
                        return object()
                    if mode == "expected":
                        self.O = error
                    raise self.O
                raise AssertionError("ownership unexpectedly returned")
        except BaseException as error:
            self.operation_error = error
            raise
        finally:
            if "schema_after_request" in self.cfg:
                self.schema = set(self.cfg["schema_after_request"])

    class PatchContext:
        def __init__(self, model):
            self.m, self.saved, self.sets = model, [], 0
        def __enter__(self):
            if self.m.cfg.get("patch") == "enter":
                raise self.m.C
            return self
        def setattr(self, obj, name, value):
            self.sets += 1
            if self.m.cfg.get("patch") == "set" + str(self.sets):
                raise self.m.C
            self.saved.append((obj, name, getattr(obj, name)))
            setattr(obj, name, value)
        def __exit__(self, *args):
            for obj, name, value in reversed(self.saved):
                setattr(obj, name, value)
            if self.m.cfg.get("patch") == "exit":
                raise self.m.C
            return False

    def PatchContextFactory(self):
        return self.PatchContext(self)

    async def run(self):
        try:
            await self.ns["exercise"]()
        except BaseException as error:
            self.result_error = error
        self.check()
        print("PASS", self.name)

    def check(self):
        c, caught = self.cfg, self.result_error
        assert self.restore_calls == 1, (self.name, "restoration skipped", self.trace)
        blocked = bool(c.get("sticky") or c.get("request_retained") or c.get("setup") == "exit_retained")
        assert self.allocations.get("restore", 0) == (0 if blocked else 1), (self.name, self.allocations)
        assert self.sql.get("restore", 0) == (0 if blocked else 1), (self.name, self.sql)
        if self.setup_error is not None:
            expected = self.setup_error
            assert self.request_calls == 0
        elif self.operation_error is not None and not (type(self.operation_error) is PermissionError and self.operation_error.args == ("action_ownership_store_unavailable",)):
            expected = self.operation_error
        elif c.get("patch"):
            expected = self.C
        elif self.restore_error is not None:
            expected = self.restore_error
        elif c.get("operation") == "returned":
            expected = "returned"
        else:
            expected = None
        if expected == "returned":
            assert type(caught) is AssertionError and caught.args == ("missing action table request unexpectedly returned",)
        else:
            assert caught is expected, (self.name, "primary", repr(caught), repr(expected))
        if self.restore_error is not None:
            for key in ("errors", "diagnostics"):
                assert sum(e is self.restore_error for e in self.custody[key]) == 1, (self.name, key)
            if caught is not self.restore_error:
                note = "missing_action_table_restoration_secondary:" + type(self.restore_error).__name__
                assert note in getattr(caught, "__notes__", ()), (self.name, getattr(caught, "__notes__", ()))
        if c.get("patch") == "exit" and self.operation_error is not None and expected is self.operation_error:
            assert any("instrumentation_secondary" in note for note in getattr(caught, "__notes__", ())), (self.name, "lost exit failure")
        if caught is None:
            assert self.reads == 2
            assert self.schema == {"action_proposals"}
            assert self.ownership_calls == 1
            self.ns["require_owner_observation"](self.custody)
        else:
            assert self.reads == 1, (self.name, "state read after failure")
        if self.restore_error is None:
            assert self.schema == {"action_proposals"}
        if c.get("restore") in {"commit_after", "exit_released", "exit_retained"}:
            assert self.schema == {"action_proposals"}, (self.name, "committed restore not reflected")
        if c.get("setup") in {"run_before", "run_after", "commit_before"} and not self.restore_error:
            assert not any(role == "restore" for role, _ in self.ddl), (self.name, "already-original restore must do no DDL")

CASES = [
    ("normal", {}),
    ("patch_entry", {"patch": "enter"}),
    ("patch_set1", {"patch": "set1"}),
    ("patch_set2", {"patch": "set2"}),
    ("patch_exit_expected", {"patch": "exit"}),
    ("patch_exit_unexpected", {"patch": "exit", "operation": "unexpected"}),
    ("patch_exit_cancel", {"patch": "exit", "operation": "cancel"}),
    ("returned", {"operation": "returned"}),
    ("unexpected", {"operation": "unexpected"}),
    ("wrong_permission", {"operation": "wrong"}),
    ("permission_subclass", {"operation": "subclass"}),
    ("operation_cancel", {"operation": "cancel"}),
    ("setup_before", {"setup": "run_before"}),
    ("setup_after_ddl", {"setup": "run_after"}),
    ("setup_commit_before", {"setup": "commit_before"}),
    ("setup_commit_after_cancel", {"setup": "commit_after", "s_cancel": True}),
    ("setup_exit_released", {"setup": "exit_released"}),
    ("setup_exact_sentinel", {"setup": "run_before", "s_exact": True}),
    ("setup_retained", {"setup": "exit_retained"}),
    ("request_retained", {"request_retained": True}),
    ("request_cancel_retained", {"request_retained": True, "operation": "cancel"}),
    ("sticky_admission", {"sticky": True}),
    ("sticky_same_setup", {"setup": "run_before", "sticky": "same_setup", "pre_record": True}),
    ("restore_callback_before", {"restore": "run_before"}),
    ("restore_callback_after", {"restore": "run_after"}),
    ("restore_commit_before", {"restore": "commit_before"}),
    ("restore_commit_after", {"restore": "commit_after"}),
    ("restore_exit_released", {"restore": "exit_released"}),
    ("restore_exit_retained", {"restore": "exit_retained"}),
    ("restore_cancel", {"restore": "run_before", "r_cancel": True}),
    ("restore_exact_sentinel", {"restore": "run_before", "r_exact": True}),
    ("unexpected_plus_restore", {"operation": "unexpected", "restore": "run_after"}),
    ("cancel_plus_restore", {"operation": "cancel", "restore": "run_after"}),
    ("setup_plus_restore", {"setup": "run_before", "restore": "run_before"}),
    ("setup_cancel_plus_restore", {"setup": "commit_after", "s_cancel": True, "restore": "run_before"}),
    ("patch_enter_plus_restore", {"patch": "enter", "restore": "run_before"}),
    ("patch_exit_unexpected_plus_restore", {"patch": "exit", "operation": "unexpected", "restore": "run_before"}),
    ("both_names_setup", {"schema": ("action_proposals", "damaged_action_proposals")}),
    ("neither_name_setup", {"schema": ()}),
    ("both_names_restore", {"schema_after_request": ("action_proposals", "damaged_action_proposals")}),
    ("neither_name_restore", {"schema_after_request": ()}),
]

async def main():
    subset = sys.argv[2:] if len(sys.argv) > 2 else []
    cases = [(n, c) for n, c in CASES if not subset or n in subset]
    assert cases
    for name, cfg in cases:
        await Model(name, **cfg).run()
    print("PASS", len(cases), "whole-exercise models; actual owner/helpers/boundary; fake native/state seams; no outer canonical/real cancellation/SQLCipher proof")

asyncio.run(main())

