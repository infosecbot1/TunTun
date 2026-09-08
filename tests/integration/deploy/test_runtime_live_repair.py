from __future__ import annotations

import json
import multiprocessing
import os
import socket
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI, Response
from tuntun_contracts.budget import BudgetReservationRequest, LlmUsageUnits
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.config.settings import NetworkSettings, Settings
from tuntun_core.deploy import runtime_control as runtime_control_module
from tuntun_core.deploy.lifecycle import InstallationError, ReleaseLayout
from tuntun_core.deploy.runtime_control import (
    SERVICE_PROTOCOL_VERSION,
    ProductionRuntimeControl,
    ProductionServiceRuntime,
    ServiceRuntimeStatus,
    write_service_runtime_status,
)
from tuntun_core.services.budget.guard import BudgetGuard
from tuntun_core.services.budget.month import singapore_month_key

from tests.conftest import create_database, dispose_database

pytest_plugins = ("tests.fixtures.provider_routes", "tests.fixtures.budget")


class _TestInstalledPhase1Runtime:
    def __init__(self, layout: ReleaseLayout, settings: Settings, status: object) -> None:
        self.layout = layout
        self.settings = settings
        self.status = status

    def application(self) -> FastAPI:
        app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

        async def ready(response: Response) -> dict[str, str]:
            response.headers["Cache-Control"] = "no-store"
            response.status_code = 503
            return {"status": "unavailable"}

        app.add_api_route("/health/ready", ready, methods=["GET"], name="health.ready")
        return app

    def reachy_available(self) -> bool | None:
        return None


def _free_port(host: str) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((host, 0))
        return int(listener.getsockname()[1])


def _read_json(url: str) -> dict[str, object]:
    status, payload = _read_json_status(url)
    assert status == 200
    return payload


def _read_json_status(url: str) -> tuple[int, dict[str, object]]:
    request = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=2) as response:
            return int(response.status), dict(json.loads(response.read().decode("utf-8")))
    except urllib.error.HTTPError as error:
        return int(error.code), dict(json.loads(error.read().decode("utf-8")))


def _run_runtime_process(
    home: str,
    admin_port: int,
    edge_port: int,
    database_key_hex: str,
    ready_path: str,
    stop_path: str,
    error_path: str,
) -> None:
    runtime: ProductionServiceRuntime | None = None
    try:
        runtime_control_module.__dict__["InstalledPhase1Runtime"] = _TestInstalledPhase1Runtime
        layout = ReleaseLayout.for_home(Path(home))
        settings = Settings(
            network=NetworkSettings(
                admin_port=admin_port,
                edge_gateway_port=edge_port,
            )
        )
        runtime = ProductionServiceRuntime(
            layout,
            settings,
            lan_address="127.0.0.1",
            require_rfc1918_lan=False,
            database_key=bytes.fromhex(database_key_hex),
            audit_key=b"K" * 32,
        )
        status = runtime.start()
        Path(ready_path).write_text(json.dumps(status.to_json()), encoding="utf-8")
        while not Path(stop_path).exists():
            time.sleep(0.05)
    except BaseException as error:
        Path(error_path).write_text(f"{error.__class__.__name__}: {error}", encoding="utf-8")
        raise
    finally:
        if runtime is not None:
            runtime.stop()


def _wait_for_runtime_child(
    process: multiprocessing.Process,
    ready_path: Path,
    error_path: Path,
) -> None:
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if ready_path.exists():
            return
        if process.exitcode is not None:
            error = error_path.read_text(encoding="utf-8") if error_path.exists() else "no error"
            raise AssertionError(
                f"runtime process exited before ready: {process.exitcode}: {error}"
            )
        time.sleep(0.05)
    raise AssertionError("runtime process did not publish readiness")


def test_protocol_verification_rejects_fabricated_status_without_live_endpoint(
    tmp_path: Path,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    layout.ensure_owner_only_roots()
    write_service_runtime_status(
        layout,
        ServiceRuntimeStatus(
            pid=os.getpid(),
            protocol_version=SERVICE_PROTOCOL_VERSION,
            listeners=(
                "Python TCP 127.0.0.1:8787 (LISTEN)",
                "Python TCP 192.168.50.10:7443 (LISTEN)",
            ),
            probes={
                "privacy": True,
                "listener": True,
                "storage": True,
                "network": True,
                "device": True,
            },
            reachy_available=False,
        ),
    )

    with pytest.raises(InstallationError, match="service protocol verification unavailable"):
        ProductionRuntimeControl(layout).verify_protocol()


def test_production_service_runtime_serves_live_protocol_and_fails_after_stop(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        runtime_control_module,
        "InstalledPhase1Runtime",
        _TestInstalledPhase1Runtime,
    )
    isolated_edge_host = "127.0.0.1"
    admin_port = _free_port("127.0.0.1")
    edge_port = _free_port(isolated_edge_host)
    layout = ReleaseLayout.for_home(tmp_path)
    layout.ensure_owner_only_roots()
    database = create_database(layout.database)
    settings = Settings(
        network=NetworkSettings(
            admin_port=admin_port,
            edge_gateway_port=edge_port,
        )
    )
    runtime = ProductionServiceRuntime(
        layout,
        settings,
        lan_address=isolated_edge_host,
        require_rfc1918_lan=False,
        database_key=database.key,
        audit_key=b"K" * 32,
    )
    control = ProductionRuntimeControl(
        layout,
        database_key=database.key,
        audit_key=b"K" * 32,
    )

    try:
        status = runtime.start()
        protocol = _read_json(f"http://127.0.0.1:{admin_port}/health/protocol")

        assert status.pid == os.getpid()
        assert protocol["protocol_version"] == SERVICE_PROTOCOL_VERSION
        assert protocol["admin"] == {"host": "127.0.0.1", "port": admin_port}
        assert protocol["edge_gateway"] == {"host": isolated_edge_host, "port": edge_port}
        assert protocol["reachy_available"] is None
        assert control.verify_protocol()["protocol_version"] == SERVICE_PROTOCOL_VERSION
        ready_code, ready_payload = _read_json_status(f"http://127.0.0.1:{admin_port}/health/ready")
        assert ready_code == 503
        assert ready_payload == {"status": "unavailable"}
        assert control.probe_service("privacy")["ok"] is True
        with pytest.raises(InstallationError, match="reachy hardware unavailable"):
            control.probe_service("reachy")
    finally:
        runtime.stop()
        dispose_database(database)

    with pytest.raises(InstallationError, match="service protocol verification unavailable"):
        control.verify_protocol()


def test_production_service_runtime_child_process_owns_live_protocol(
    tmp_path: Path,
) -> None:
    admin_port = _free_port("127.0.0.1")
    edge_port = _free_port("127.0.0.1")
    layout = ReleaseLayout.for_home(tmp_path)
    layout.ensure_owner_only_roots()
    database = create_database(layout.database)
    ready_path = tmp_path / "runtime-ready.json"
    stop_path = tmp_path / "runtime-stop"
    error_path = tmp_path / "runtime-error.txt"
    process = multiprocessing.Process(
        target=_run_runtime_process,
        args=(
            str(tmp_path),
            admin_port,
            edge_port,
            database.key.hex(),
            str(ready_path),
            str(stop_path),
            str(error_path),
        ),
    )
    control = ProductionRuntimeControl(
        layout,
        database_key=database.key,
        audit_key=b"K" * 32,
    )

    try:
        process.start()
        _wait_for_runtime_child(process, ready_path, error_path)
        protocol = _read_json(f"http://127.0.0.1:{admin_port}/health/protocol")

        assert process.pid is not None
        assert protocol["pid"] == process.pid
        assert control.verify_protocol()["protocol_version"] == SERVICE_PROTOCOL_VERSION
        with pytest.raises(InstallationError, match="reachy hardware unavailable"):
            control.probe_service("reachy")
    finally:
        stop_path.write_text("stop", encoding="utf-8")
        process.join(timeout=5)
        if process.is_alive():
            process.terminate()
            process.join(timeout=5)
        dispose_database(database)

    assert process.exitcode == 0
    with pytest.raises(InstallationError):
        control.verify_protocol()


@pytest.mark.asyncio
async def test_privacy_activation_freezes_real_budget_guard_across_runtime_restart(
    tmp_path: Path,
    route_clock: Any,
    catalog: Any,
    provider_reviews: Any,
    budget_evidence: Any,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    layout.ensure_owner_only_roots()
    database = create_database(layout.database)
    factory = AsyncUnitOfWorkFactory(database.engine)
    month_key = singapore_month_key(route_clock.now())

    def control() -> ProductionRuntimeControl:
        return ProductionRuntimeControl(
            layout,
            database_key=database.key,
            clock=route_clock.now,
        )

    async def reserve_with_new_guard() -> str:
        guard = BudgetGuard(
            factory,
            route_clock,
            catalog,
            provider_reviews,
            budget_evidence,
            hard_limit=150_000_000,
        )
        reservation = await guard.reserve(
            BudgetReservationRequest(
                household_id=uuid4(),
                turn_id=uuid4(),
                request_id=uuid4(),
                attempt_id=uuid4(),
                provider="openai",
                model="gpt-5.6-sol",
                category="llm",
                usage_ceiling=LlmUsageUnits(category="llm", input_tokens=1, output_tokens=1),
                month_key=month_key,
            )
        )
        return reservation.outcome

    try:
        control().activate_privacy_shield("packaging")

        assert await reserve_with_new_guard() == "deny_cloud_egress_frozen"
        assert await reserve_with_new_guard() == "deny_cloud_egress_frozen"
    finally:
        await factory.aclose()
        dispose_database(database)
