# Answer/receipt exception regressions: tests-only handoff

Created only the two new Python paths below and this handoff. Both paths were absent before creation. No adapter/helper/production edit, runtime, import, pytest collection, lint, formatting, Git, installation or network action occurred. TDD skill used for regression-first scope; ROOT must establish actual RED before repairing the adapter. No pass/failure outcome is claimed here.

## Frozen source

```text
tests/fixtures/search_answer_receipt_capture_fault_probe.py 539de35acf021745ec2ccb6548b76765a34589a4066f3aa498d9688a94c26133
tests/integration/search/test_search_answer_receipt_capture_faults.py 11b98882a50969b931763676ea2dd2aa4329d5555873296af86e2200bf7f8315
```

Adapter beforeimage remains `test_search_status_answer_shells.py` SHA97c52d664e022055186d6ecb9aeb94ae489badddc2bf46346d2c79322c65d218; receipt caller remains SHA348d63e73fefdb5c5b98bf2a65df193577ab5257ed7fd327eed2597610915b25. The concurrently owned borrowed helper was not edited or frozen by this handoff.

## Exact scenarios and expected RED locations

Parent selector prefix: `tests/integration/search/test_search_answer_receipt_capture_faults.py::test_answer_receipt_exception_retains_exact_database_hold`.

| Parameter | Genuine seam / oracle | Expected pre-repair RED, not yet run |
| --- | --- | --- |
| `observer_identity` | Delegate to actual `_observe_answer_capture` after copying only the caller's context observation. Production capture/context/source are untouched; save the exact native assertion object. Require record-free native finish plus database first hold identical to that assertion, no AttributeError replacement. | Database first hold is currently the missing-state audit AttributeError rather than the observer assertion. |
| `partial_install` | Fail actual `MonkeyPatch.setattr` for selected `_OperationHandoff._request` after verifying factory and entry hooks installed. Real observer/fixture unwind still run. Require exact supplied installation error, actual native finish and same-error finalizer refusal. | Current adapter fails to retain the exact partial-install exception; database error list is empty. |
| `body_primary_close_error` | Real receipt fixture reaches validating state; allocate through actual counted receipt factory, enter/read/rollback the same original, leave native `aclose` to the fixture. Selected `_release_result_sources_after_unlock` fails only after genuine close/unlock. Require escaping exact P and first database hold C, both retained, actual pending native release state. | Legacy finally drain replaces P with C, so escaping-identity assertion fails. |
| `no_primary_close_error` | Same actual native original/read/rollback/close failure with no body primary. Require escaping exact C, first database hold C and unchanged sticky original/capture roots. | Current first database hold is the later capture pending error, not C. |

The close hook does not invoke/stub `aclose`; it targets only the exact counted original after native sync close, lock release and rollback. It remains faulted through the full assertions/finalizer; no successful retry or reset is used. The probe checks same original in separate count/capture/entry inventories, no finish task for pending-original cases, active exact session/admission and retained capture, plus unchanged SQL snapshot. It does not forge receipt/status/cleanup success.

The two installation cases use the real captured receipt context manager but fail before workflow start/body entry; exact real manager finish task/result and the accepted wrapper's record-free capture removal are asserted separately from sticky database ownership. Caller-observation damage is not repaired, and no manager/source/SQL behavior is replaced.

## Finalization and process protocol

Every case first proves the required first database hold exists. Only then does it invoke actual `_database_at.__aexit__` outside the earlier exception capture and require the exact error object. This prevents a RED missing-hold state from accidentally disposing the database. Error/task lists, factory registration, engine/pool/path/process lease and SQL remain held/unchanged after refusal. Strong probe roots remain reachable until process termination.

Parent runs each scenario in an exact child with inherited ROOT process group, no bytecode, 45-second communicate bound and 5-second kill/reap fallback **classified as failure**. Acceptance requires zero exit, JSON with exact scenario/PID/PGID, completed `Popen` reap and retained scratch database. No scope-wide `pytest.raises` can swallow proof assertions; caught exceptions are checked by identity after the exercised fixture exits.

ROOT next: source-read, optionally format/refreeze, run the four exact parent parameters against unchanged adapter, verify expected behavioral RED rather than import/fixture mistakes, then implement R1/R2 separately. The source checks are unexecuted; any unexpected earlier failure needs diagnosis without relaxing the promised oracle. Existing accepted helper/default tests and ordinary receipt positive-close Gate B/D requirements remain outside this tests-only mutation.
