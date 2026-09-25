from __future__ import annotations

import asyncio
import importlib.util
import sys
from pathlib import Path
from unittest.mock import patch


def _load_worker_tests():
    path = Path("tests/unit/privacy/test_post_response_worker_supervisor.py")
    spec = importlib.util.spec_from_file_location("cleanup_worker_tests", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("cleanup probe could not load worker tests")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


worker_tests = _load_worker_tests()


class InjectedFailure(RuntimeError):
    pass


async def _run() -> None:
    original_create_task = asyncio.create_task
    original_gate = worker_tests.BlockingStartGate
    created: list[asyncio.Task[object]] = []
    gates: list[worker_tests.BlockingStartGate] = []

    class CapturingGate(original_gate):
        def __init__(self, expected: int) -> None:
            super().__init__(expected)
            gates.append(self)

    def capture_task(coroutine, *, name=None, context=None):
        task = original_create_task(coroutine, name=name, context=context)
        created.append(task)
        return task

    def fail_after_gate(*args, **kwargs) -> None:
        del args, kwargs
        raise InjectedFailure("injected_after_global_gate")

    live_before_probe_cleanup: list[asyncio.Task[object]] = []
    try:
        with (
            patch.object(worker_tests, "BlockingStartGate", CapturingGate),
            patch.object(asyncio, "create_task", capture_task),
            patch.object(
                worker_tests.PrivacyAuthorityStore,
                "reopen_after_verified_owner",
                fail_after_gate,
            ),
        ):
            try:
                await (
                    worker_tests.test_worker_global_stale_native_reopen_reclose_denies_final_credit()
                )
            except InjectedFailure:
                pass
            else:
                raise AssertionError("cleanup probe injection was not reached")
            live_before_probe_cleanup = [task for task in created if not task.done()]
    finally:
        for gate in gates:
            gate.release.set()
        if created:
            await asyncio.gather(*created, return_exceptions=True)

    if live_before_probe_cleanup:
        names = sorted(task.get_name() for task in live_before_probe_cleanup)
        raise AssertionError(f"test_returned_with_live_tasks:{names}")


if __name__ == "__main__":
    asyncio.run(_run())
