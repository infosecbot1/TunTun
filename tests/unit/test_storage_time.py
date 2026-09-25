from datetime import UTC, date, datetime, timedelta, timezone, tzinfo
from typing import cast
from zoneinfo import ZoneInfo

import pytest
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage


class _DatetimeSubclass(datetime):
    pass


class _StringSubclass(str):
    pass


class _NoOffset(tzinfo):
    def utcoffset(self, value: datetime | None) -> None:
        return None


class _InvalidOffset(tzinfo):
    def utcoffset(self, value: datetime | None) -> timedelta:
        return timedelta(days=1)


class _RaisingOffset(tzinfo):
    def __init__(self, error: Exception) -> None:
        self.error = error

    def utcoffset(self, value: datetime | None) -> timedelta | None:
        raise self.error


def _legacy_format(value: datetime) -> str:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise TypeError("stored timestamp must be timezone-aware")
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _legacy_parse(value: str) -> datetime:
    if type(value) is not str:
        raise TypeError("stored timestamp must be an exact UTC string")
    try:
        parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=UTC)
    except ValueError as error:
        raise ValueError("stored timestamp must be canonical UTC") from error
    if _legacy_format(parsed) != value:
        raise ValueError("stored timestamp must be canonical UTC")
    return parsed


def test_utc_storage_preserves_legacy_bytes_for_every_supported_year() -> None:
    for year in range(1, 10000):
        value = datetime(year, 6, 15, 12, 34, 56, 123456, UTC)
        expected = _legacy_format(value)
        assert utc_storage(value) == expected
        # Preserve the actual legacy parser domain, including platform %Y
        # behavior before year1000, without assuming padding or acceptance.
        try:
            parsed = _legacy_parse(expected)
        except ValueError as prior:
            with pytest.raises(ValueError) as current:
                parse_utc_storage(expected)
            assert (type(current.value), current.value.args) == (type(prior), prior.args)
        else:
            assert parse_utc_storage(expected) == parsed == value


@pytest.mark.parametrize("microsecond", [0, 1, 123456, 999999])
@pytest.mark.parametrize(
    "offset",
    [
        timedelta(0),
        timedelta(hours=8),
        -timedelta(hours=5, minutes=30),
        timedelta(hours=23, minutes=59, seconds=59, microseconds=999999),
        -timedelta(hours=23, minutes=59, seconds=59, microseconds=999999),
    ],
)
@pytest.mark.parametrize("fold", [0, 1])
def test_utc_storage_preserves_timezone_conversion_and_microseconds(
    microsecond: int, offset: timedelta, fold: int
) -> None:
    value = datetime(2024, 3, 1, 0, 0, 0, microsecond, timezone(offset), fold=fold)
    expected = _legacy_format(value)
    assert utc_storage(value) == expected
    assert len(expected) == 27 and expected.endswith("Z")
    assert parse_utc_storage(expected) == value.astimezone(UTC)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (datetime(2024, 2, 29, 23, 59, 59, 1, UTC), "2024-02-29T23:59:59.000001Z"),
        (datetime(2026, 1, 1, tzinfo=UTC), "2026-01-01T00:00:00.000000Z"),
        (datetime.max.replace(tzinfo=UTC), "9999-12-31T23:59:59.999999Z"),
    ],
)
def test_utc_storage_canonical_examples(value: datetime, expected: str) -> None:
    assert utc_storage(value) == expected
    assert parse_utc_storage(expected) == value


@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        1,
        "2026-01-01T00:00:00.000000Z",
        b"2026-01-01T00:00:00.000000Z",
        date(2026, 1, 1),
        datetime(2026, 1, 1),
        _DatetimeSubclass(2026, 1, 1, tzinfo=UTC),
        datetime(2026, 1, 1, tzinfo=_NoOffset()),
    ],
)
def test_utc_storage_rejects_nonexact_or_naive_values(value: object) -> None:
    with pytest.raises(TypeError) as prior:
        _legacy_format(cast(datetime, value))
    with pytest.raises(TypeError, match="^stored timestamp must be timezone-aware$") as current:
        utc_storage(cast(datetime, value))
    assert (type(current.value), current.value.args) == (type(prior.value), prior.value.args)


def test_utc_storage_retains_invalid_offset_failure() -> None:
    value = datetime(2026, 1, 1, tzinfo=_InvalidOffset())
    with pytest.raises(ValueError) as prior:
        _legacy_format(value)
    with pytest.raises(ValueError, match="offset must be a timedelta") as current:
        utc_storage(value)
    assert (type(current.value), current.value.args) == (type(prior.value), prior.value.args)


@pytest.mark.parametrize(
    "value",
    [
        datetime.min.replace(tzinfo=timezone(timedelta(hours=1))),
        datetime.max.replace(tzinfo=timezone(-timedelta(hours=1))),
    ],
)
def test_utc_storage_retains_utc_conversion_overflow(value: datetime) -> None:
    with pytest.raises(OverflowError) as prior:
        _legacy_format(value)
    with pytest.raises(OverflowError) as current:
        utc_storage(value)
    assert (type(current.value), current.value.args) == (type(prior.value), prior.value.args)


def test_utc_storage_preserves_distinct_real_timezone_folds() -> None:
    zone = ZoneInfo("America/New_York")
    values = [datetime(2024, 11, 3, 1, 30, tzinfo=zone, fold=fold) for fold in (0, 1)]
    expected = [_legacy_format(value) for value in values]
    assert expected == ["2024-11-03T05:30:00.000000Z", "2024-11-03T06:30:00.000000Z"]
    assert [utc_storage(value) for value in values] == expected


def test_utc_storage_preserves_source_timezone_error_identity() -> None:
    error = RuntimeError("timezone source failed")
    value = datetime(2026, 1, 1, tzinfo=_RaisingOffset(error))
    with pytest.raises(RuntimeError) as prior:
        _legacy_format(value)
    with pytest.raises(RuntimeError) as current:
        utc_storage(value)
    assert prior.value is error and current.value is error


@pytest.mark.parametrize("year", [1, 9, 99, 999])
@pytest.mark.parametrize("padded", [False, True])
def test_parse_utc_storage_preserves_platform_low_year_domain(year: int, padded: bool) -> None:
    prefix = f"{year:04d}" if padded else str(year)
    value = prefix + "-01-01T00:00:00.000000Z"
    try:
        expected = _legacy_parse(value)
    except ValueError as prior:
        with pytest.raises(ValueError) as current:
            parse_utc_storage(value)
        assert (type(current.value), current.value.args) == (type(prior), prior.args)
    else:
        assert parse_utc_storage(value) == expected


@pytest.mark.parametrize("value", [None, b"2026-01-01T00:00:00.000000Z", _StringSubclass("")])
def test_parse_utc_storage_requires_exact_strings(value: object) -> None:
    with pytest.raises(TypeError) as prior:
        _legacy_parse(cast(str, value))
    with pytest.raises(
        TypeError, match="^stored timestamp must be an exact UTC string$"
    ) as current:
        parse_utc_storage(cast(str, value))
    assert (type(current.value), current.value.args) == (type(prior.value), prior.value.args)


@pytest.mark.parametrize(
    "value",
    [
        "",
        "2026-01-01T00:00:00Z",
        "2026-01-01T00:00:00.00000Z",
        "2026-01-01T00:00:00.0000000Z",
        "2026-01-01T00:00:00.000000+00:00",
        "2026-01-01T00:00:00.000000z",
        "2026-01-01 00:00:00.000000Z",
        "2026-1-01T00:00:00.000000Z",
        "2026-02-29T00:00:00.000000Z",
        "2024-02-30T00:00:00.000000Z",
        "2026-01-01T00:00:60.000000Z",
        "2026-01-01T00:00:00.000000Z ",
    ],
)
def test_parse_utc_storage_keeps_exact_canonical_grammar(value: str) -> None:
    with pytest.raises(ValueError, match="^stored timestamp must be canonical UTC$"):
        parse_utc_storage(value)
