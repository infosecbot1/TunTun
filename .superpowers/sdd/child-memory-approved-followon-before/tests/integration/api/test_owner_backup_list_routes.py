from __future__ import annotations

from dataclasses import replace
from typing import cast

import pytest
from tuntun_core.api.lifecycle_dtos import BackupFilter, BackupListView, BackupSummaryView
from tuntun_core.api.owner_app import create_owner_app
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.api.owner_reads import BackupListReader

from tests.integration.api.test_owner_app_composition import (
    _NOW,
    _app_with_read_ports,
    _dependencies,
    _Login,
    _owner_headers,
    _read_ports,
    _Reads,
    _request,
    _Sessions,
)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "path",
    (
        "/api/v1/backups?unknown=private-query-sentinel",
        "/api/v1/backups?limit=100",
        "/api/v1/backups?cursor=curh_v1_abcdefghijkl&cursor=curh_v1_qrstuvwxyzab",
    ),
)
async def test_backup_list_rejects_noncontract_queries_before_reader(path: str) -> None:
    reads = _Reads()
    app = _app_with_read_ports(_read_ports(reads))

    response = await _request(app, "GET", path, headers=_owner_headers())

    assert response.status_code == 422
    assert response.headers["cache-control"] == "no-store"
    assert "private-query-sentinel" not in response.text
    assert "backups" not in reads.contexts


@pytest.mark.asyncio
async def test_backup_list_passes_exact_cursor_filter_to_reader() -> None:
    reads = _Reads()
    app = _app_with_read_ports(_read_ports(reads))
    cursor = "curh_v1_abcdefghijkl"

    response = await _request(
        app,
        "GET",
        f"/api/v1/backups?cursor={cursor}",
        headers=_owner_headers(),
    )

    assert response.status_code == 200
    assert type(reads.arguments["backups"]) is BackupFilter
    assert reads.arguments["backups"] == BackupFilter(cursor=cursor)


@pytest.mark.asyncio
@pytest.mark.parametrize("failure_kind", ("result_subclass", "invalid_row", "row_subclass"))
async def test_backup_list_rejects_nonexact_reader_results(failure_kind: str) -> None:
    reads = _Reads()

    class _BackupListSubclass(BackupListView):
        pass

    class _BackupSummarySubclass(BackupSummaryView):
        pass

    async def wrong_backups(
        context: OwnerRequestContext,
        filters: object,
    ) -> BackupListView:
        reads._record("backups", context)
        reads.arguments["backups"] = filters
        if failure_kind == "result_subclass":
            return _BackupListSubclass(items=(), next_cursor=None)
        if failure_kind == "invalid_row":
            return BackupListView.model_construct(
                items=({"private": "backup-row-sentinel"},),
                next_cursor=None,
            )
        row = _BackupSummarySubclass(
            backup_handle="backh_v1_0123456789abcdef",
            confirmation_label="backup-2026-09-20",
            state="available",
            created_at=_NOW,
            completed_at=_NOW,
            expires_at=None,
            size_band="small",
            chunk_count_band="few",
            integrity_state="not_verified",
            manifest_hash_hex=None,
        )
        return BackupListView(items=(row,), next_cursor=None)

    ports = replace(
        _read_ports(reads),
        backup_list_reader=cast(BackupListReader, wrong_backups),
    )
    response = await _request(
        _app_with_read_ports(ports),
        "GET",
        "/api/v1/backups",
        headers=_owner_headers(),
    )

    assert response.status_code == 503
    assert response.headers["cache-control"] == "no-store"
    assert "backup-row-sentinel" not in response.text


@pytest.mark.asyncio
async def test_backup_list_revalidates_authority_after_reader_await() -> None:
    login = _Login()
    sessions = _Sessions()
    sessions.reject_current_principal_after = 2
    reads = _Reads()
    app = create_owner_app(_dependencies(login=login, sessions=sessions, reads=_read_ports(reads)))

    response = await _request(
        app,
        "GET",
        "/api/v1/backups",
        headers=_owner_headers(),
    )

    assert "backups" in reads.contexts
    assert sessions.current_principal_calls == 2
    assert response.status_code == 401
    assert response.headers["cache-control"] == "no-store"
