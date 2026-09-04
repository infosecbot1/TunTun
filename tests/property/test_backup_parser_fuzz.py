from __future__ import annotations

import os
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from tuntun_core.services.data_lifecycle.backup_format import (
    BackupFormatError,
    BackupIdentity,
    BackupReader,
)


@given(raw=st.binary(max_size=4096))
@settings(max_examples=80, deadline=None)
def test_random_archives_fail_closed_without_quarantine_residue(
    raw: bytes,
) -> None:
    with TemporaryDirectory() as directory:
        root = Path(directory)
        archive = root / "fuzz.ttbk"
        archive.write_bytes(raw)
        os.chmod(archive, 0o600)
        quarantine = root / "quarantine"
        quarantine.mkdir(mode=0o700)
        os.chmod(quarantine, 0o700)

        with pytest.raises(BackupFormatError):
            BackupReader(quarantine).verify(
                archive,
                BackupIdentity.local_slot("owner-local", "slot-v1", b"L" * 32),
            )

        assert list(quarantine.iterdir()) == []


@given(prefix=st.binary(max_size=32))
@settings(max_examples=80, deadline=None)
def test_prefix_parser_is_total_for_random_inputs(prefix: bytes) -> None:
    reader = BackupReader(Path("/"))

    try:
        parsed = reader.parse_prefix(prefix)
    except BackupFormatError:
        return

    assert 1 <= parsed.header_length <= 65_536
