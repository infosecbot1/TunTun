from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from scripts.verify_tag import TagSignerRecord, TagSignerRegistry, verify_tag

NOW = datetime(2026, 9, 11, 12, 0, tzinfo=UTC)
VERSION = "0.1.0-beta.1"
COMMIT = "b" * 40
GOOD_FINGERPRINT = "A" * 40


@dataclass(frozen=True)
class Result:
    returncode: int
    stdout: str = ""
    stderr: str = ""


class FakeGit:
    def __init__(
        self,
        *,
        fingerprint: str = GOOD_FINGERPRINT,
        commit: str = COMMIT,
        verify_returncode: int = 0,
    ) -> None:
        self.fingerprint = fingerprint
        self.commit = commit
        self.verify_returncode = verify_returncode
        self.calls: list[tuple[str, ...]] = []

    def run(self, argv: tuple[str, ...]) -> Result:
        self.calls.append(tuple(argv))
        if argv == ("git", "verify-tag", "--raw", "v0.1.0-beta.1"):
            return Result(
                self.verify_returncode,
                stderr=f"[GNUPG:] VALIDSIG {self.fingerprint} 2026-09-11 0 4 0 1 10 00\n",
            )
        if argv == ("git", "rev-parse", "v0.1.0-beta.1^{}"):
            return Result(0, stdout=f"{self.commit}\n")
        raise AssertionError(argv)


def _registry(
    *,
    fingerprint: str = GOOD_FINGERPRINT,
    algorithm: str = "OpenPGP",
    purpose: str = "release_tag",
    not_before: datetime | None = None,
    not_after: datetime | None = None,
    revoked_at: datetime | None = None,
) -> TagSignerRegistry:
    return TagSignerRegistry(
        {
            fingerprint: TagSignerRecord(
                fingerprint=fingerprint,
                algorithm=algorithm,
                purpose=purpose,
                approved_at=NOW - timedelta(days=2),
                not_before=not_before or NOW - timedelta(days=1),
                not_after=not_after or NOW + timedelta(days=1),
                revoked_at=revoked_at,
            )
        }
    )


def test_tag_signature_fingerprint_and_commit_must_match() -> None:
    result = verify_tag(
        "v0.1.0-beta.1",
        VERSION,
        "c" * 40,
        _registry(fingerprint="C" * 40),
        NOW,
        FakeGit(fingerprint=GOOD_FINGERPRINT, commit=COMMIT),
    )

    assert result.valid is False
    assert set(result.failures) == {"signer_fingerprint", "tag_commit"}


@pytest.mark.parametrize(
    "registry",
    (
        _registry(revoked_at=NOW - timedelta(minutes=1)),
        _registry(not_after=NOW - timedelta(seconds=1)),
        _registry(not_before=NOW + timedelta(seconds=1)),
        _registry(algorithm="SSH"),
        _registry(purpose="publication"),
    ),
)
def test_tag_signer_lifecycle_algorithm_and_purpose_are_enforced(
    registry: TagSignerRegistry,
) -> None:
    result = verify_tag(
        "v0.1.0-beta.1",
        VERSION,
        COMMIT,
        registry,
        NOW,
        FakeGit(),
    )

    assert result.valid is False
    assert result.failures in {
        ("signer_lifecycle",),
        ("signer_fingerprint",),
    }


def test_tag_name_must_match_release_version() -> None:
    result = verify_tag(
        "v0.1.0-beta.1",
        "0.1.0-beta.2",
        COMMIT,
        _registry(),
        NOW,
        FakeGit(),
    )

    assert result.valid is False
    assert result.failures == ("tag_name",)


def test_checked_in_placeholder_tag_signer_registry_hard_fails_production_load() -> None:
    with pytest.raises(ValueError, match="placeholder"):
        TagSignerRegistry.load(
            Path("release/schemas/authorized-signers-v1.schema.json"),
            Path("release/authorized-signers-v1.json"),
        )
