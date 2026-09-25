# Action-only collection cycle — independent source review

2026-09-25. **The proposed module import plus runtime member lookup is a supported narrow fix.** Followed the systematic-debugging skill: read the complete saved failure, traced each import edge and member use, and compared the existing module-reference pattern. No Python/import/test/native/runtime or Git execution by this reviewer.

## Cause and evidence classification

`action-only-import-red.json` records terminal `85207c`, exit 4: collection fails because `_canonical_await` is requested from partially initialized `tests.owner_lockout_support`. This is **not** the intended generation-7 RED and exercises no native test case. Its “no collectors” message is secondary to the import error, not evidence that the selected parameter ID is wrong.

The actual source cycle is:

1. Approval test module eagerly imported `_canonical_await, _canonical_sql` at its then-line 75.
2. `tests/owner_lockout_support.py:199` imports four helpers from `test_production_owner_passkeys` before defining canonical helpers at lines 918 and 933.
3. `test_production_owner_passkeys.py:99` imports the approval module as `approval_support`.
4. The approval module's eager helper import therefore asks for attributes that the interrupted support module has not defined yet, exactly matching the saved traceback.

The passkeys module does **not** dereference `approval_support` during import: all five accesses are inside its async test body at lines 987–992. `tests/__init__.py` contains only its package docstring; there is no custom attribute/import hook. The direct `owner_original` import is from the separate custody module and is not the failing edge.

## Minimal correction and inspected successor

Replace the eager function import with:

```python
from tests import owner_lockout_support as lockout_support
```

Use `lockout_support._canonical_sql(...)` and `lockout_support._canonical_await(...)` only inside the new async helper/test bodies. The package/module dependency cycle still exists, but import-time code retains the module object rather than prematurely requesting its later-defined functions. By test execution, normal module initialization supplies those same canonical function objects.

A fresh successor source read already shows ROOT's module alias at line 40 and qualified calls inside `_accepted_action_production` (line 269) and the first migrated test (line 371), with no eager canonical import left. Carry the same lookup form into all remaining proposed accepted helper/test blocks. Keep `pytest_plugins = ("tests.owner_lockout_support",)` unchanged. Do not add a module-level assignment such as `_canonical_await = lockout_support._canonical_await`, an evaluated default argument, or an import fallback: those either reintroduce eager access or hide an actual failure.

This changes test import binding only. It creates no delayed factory, engine, original, fixture, authorization, or alternate helper implementation; does not change accepted custody; and requires no production, shared support, passkeys-helper, or legacy-test behavior edit.

## Verification boundary

ROOT should rerun the **same exact selected node**, retaining generation 1 in the deliberate RED helper so the original literal generation-7 assertion can be reached. Only that subsequent result can establish that collection is repaired and the genuine generation RED occurred. The saved import RED must remain separately classified. This review supports the mechanism and inspected source change; it does not claim a successful rerun, generation acceptance, or broader test result.
