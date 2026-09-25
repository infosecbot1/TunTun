from datetime import UTC, datetime

import pytest
from tuntun_core.adapters.sqlcipher import owner_overview_snapshots as snapshots
from tuntun_core.services import storage_time


class _NonExactText(str):
    pass


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("2026-09-05T12:00:00.000000Z", datetime(2026, 9, 5, 12, tzinfo=UTC)),
        ("2024-02-29T23:59:59.123456Z", datetime(2024, 2, 29, 23, 59, 59, 123456, UTC)),
        ("2026-12-31T23:59:59.999999Z", datetime(2026, 12, 31, 23, 59, 59, 999999, UTC)),
    ],
)
def test_stored_time_preserves_canonical_utc(value: str, expected: datetime) -> None:
    result = snapshots._stored_time(value)
    assert type(result) is datetime
    assert result == expected
    assert storage_time.utc_storage(result) == value


@pytest.mark.parametrize(
    "value",
    [
        "",
        "not-a-time",
        "2026-9-05T12:00:00.000000Z",
        "2026-09-05T12:00:00.00000Z",
        "2026-09-05T12:00:00.000000",
        "2026-09-05T12:00:00.000000+00:00",
        "2026-09-05T12:00:00.000000z",
        "2026-02-29T12:00:00.000000Z",
        "2026-09-05T12:00:60.000000Z",
        "2026-09-05T12:00:00.000000Z ",
        None,
        b"2026-09-05T12:00:00.000000Z",
        1,
        True,
        [],
        _NonExactText("2026-09-05T12:00:00.000000Z"),
    ],
)
def test_stored_time_rejects_noncanonical_values(value: object) -> None:
    with pytest.raises(ValueError, match="^owner_overview_time_invalid$"):
        snapshots._stored_time(value)


def test_stored_time_performs_one_real_canonical_roundtrip(monkeypatch: pytest.MonkeyPatch) -> None:
    actual_formatter = storage_time.utc_storage
    formatted: list[datetime] = []

    def record_formatter(value: datetime) -> str:
        formatted.append(value)
        return actual_formatter(value)

    monkeypatch.setattr(storage_time, "utc_storage", record_formatter)
    # Observe the old redundant alias too, without replacing the real parser.
    monkeypatch.setattr(snapshots, "utc_storage", record_formatter, raising=False)
    expected = datetime(2026, 9, 5, 12, tzinfo=UTC)
    assert snapshots._stored_time("2026-09-05T12:00:00.000000Z") == expected
    assert formatted == [expected]
