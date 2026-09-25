from __future__ import annotations

import base64
import importlib
import importlib.util
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import ModuleType
from typing import Any, cast
from uuid import UUID

import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.api.profile_consent_dtos import ProfileFilter
from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.storage_time import utc_storage

MODULE_NAME = "tuntun_core.adapters.sqlcipher.owner_profile_cursor"
HOUSEHOLD_ID = UUID(int=1)
ADMIN_SESSION_ID = UUID(int=2)
OWNER_SUBJECT_ID = UUID(int=3)
PROFILE_SUBJECT_ID = UUID(int=4)
SOURCE_ROOT = bytes(range(32))
SOURCE_KEY_ID = "owner-profile-source-v1"
NOW = datetime(2026, 9, 20, 12, 0, tzinfo=UTC)
HKDF_SALT = b"TunTun/owner-profile-cursor/key-split/v1"
HKDF_INFO = b"TunTun/owner-profile-cursor-aead"
PURPOSE = "owner.profile-list.cursor.v1"
ORDER = "created_at,id:asc:v1"


def _module() -> ModuleType:
    module_spec = importlib.util.find_spec(MODULE_NAME)
    assert module_spec is not None, "owner profile cursor implementation is required"
    return importlib.import_module(MODULE_NAME)


def _principal(**changes: object) -> AdminSessionPrincipal:
    values: dict[str, object] = {
        "admin_session_id": ADMIN_SESSION_ID,
        "household_id": HOUSEHOLD_ID,
        "subject_id": OWNER_SUBJECT_ID,
        "owner_generation": 7,
        "profile_version": 8,
        "session_version": 9,
        "access_mode": "loopback",
        "authenticated_at": NOW - timedelta(minutes=5),
        "idle_expires_at": NOW + timedelta(minutes=15),
        "absolute_expires_at": NOW + timedelta(hours=1),
    }
    values.update(changes)
    return AdminSessionPrincipal.model_validate(values)


def _context(**principal_changes: object) -> OwnerRequestContext:
    return OwnerRequestContext(principal=_principal(**principal_changes))


def _filters(**changes: object) -> ProfileFilter:
    values: dict[str, object] = {
        "profile_class": ProfileClass.ADULT,
        "active": True,
        "limit": 25,
        "cursor": None,
    }
    values.update(changes)
    return ProfileFilter.model_validate(values)


def _boundary() -> Any:
    module = _module()
    return module.ProfilePageBoundary(created_at=NOW, subject_id=PROFILE_SUBJECT_ID)


def _cipher(
    *,
    root: bytes = SOURCE_ROOT,
    source_key_id: str = SOURCE_KEY_ID,
    household_id: UUID = HOUSEHOLD_ID,
) -> Any:
    module = _module()
    return module.ProfileCursorCipher(
        root,
        source_key_id=source_key_id,
        household_id=household_id,
    )


def _decode(token: str) -> bytes:
    return base64.urlsafe_b64decode(token + "=" * (-len(token) % 4))


def _aad(
    context: OwnerRequestContext,
    filters: ProfileFilter,
    *,
    source_key_id: str = SOURCE_KEY_ID,
) -> bytes:
    principal = context.principal
    return canonical_mapping_bytes(
        {
            "absolute_expires_at": utc_storage(principal.absolute_expires_at),
            "access_mode": principal.access_mode,
            "active": filters.active,
            "admin_session_id": str(principal.admin_session_id),
            "authenticated_at": utc_storage(principal.authenticated_at),
            "household_id": str(principal.household_id),
            "lan_origin_generation": context.lan_origin_generation,
            "limit": filters.limit,
            "order": ORDER,
            "owner_generation": principal.owner_generation,
            "profile_class": (
                None if filters.profile_class is None else filters.profile_class.value
            ),
            "profile_version": principal.profile_version,
            "purpose": PURPOSE,
            "session_version": principal.session_version,
            "source_key_id": source_key_id,
            "subject_id": str(principal.subject_id),
        }
    )


def _controlled_token(
    plaintext: bytes,
    *,
    context: OwnerRequestContext | None = None,
    filters: ProfileFilter | None = None,
) -> str:
    key = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=HKDF_SALT,
        info=HKDF_INFO,
    ).derive(SOURCE_ROOT)
    nonce = bytes(range(12))
    encrypted = AESGCM(key).encrypt(
        nonce,
        plaintext,
        _aad(context or _context(), filters or _filters()),
    )
    return base64.urlsafe_b64encode(nonce + encrypted).rstrip(b"=").decode("ascii")


def _assert_invalid_open(
    cipher: Any,
    token: object,
    *,
    context: Any | None = None,
    filters: Any | None = None,
) -> None:
    with pytest.raises(PermissionError) as caught:
        cipher.open(context or _context(), filters or _filters(), token)
    assert caught.value.args == ("owner_profile_cursor_invalid",)


def test_owner_profile_cursor_module_and_real_aead_roundtrip_are_required() -> None:
    codec = _cipher()
    context = _context()
    filters = _filters()
    boundary = _boundary()

    assert codec.open(context, filters, codec.seal(context, filters, boundary)) == boundary


def test_cursor_has_fixed_canonical_shape_random_nonce_and_no_clear_metadata() -> None:
    codec = _cipher()
    context = _context()
    filters = _filters()
    boundary = _boundary()

    first = codec.seal(context, filters, boundary)
    second = codec.seal(context, filters, boundary)
    first_raw = _decode(first)

    assert len(first) == 96
    assert len(first_raw) == 72
    assert base64.urlsafe_b64encode(first_raw).rstrip(b"=").decode("ascii") == first
    assert first != second
    assert first_raw[:12] != _decode(second)[:12]
    assert utc_storage(boundary.created_at).encode("ascii") not in first_raw
    assert boundary.subject_id.bytes not in first_raw
    assert filters.profile_class.value.encode("ascii") not in first_raw


def test_cursor_reconstructs_across_independent_instances_with_same_key_identity() -> None:
    token = _cipher().seal(_context(), _filters(), _boundary())

    assert _cipher().open(_context(), _filters(), token) == _boundary()


@pytest.mark.parametrize("offset", (0, 12, 71))
def test_cursor_rejects_modified_nonce_ciphertext_and_tag(offset: int) -> None:
    codec = _cipher()
    raw = bytearray(_decode(codec.seal(_context(), _filters(), _boundary())))
    raw[offset] ^= 1
    changed = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")

    _assert_invalid_open(codec, changed)


@pytest.mark.parametrize(
    "token",
    (
        "A" * 95,
        "A" * 97,
        "A" * 95 + "=",
        "A" * 95 + "+",
        "A" * 95 + "/",
        "A" * 95 + "é",
        type("DerivedCursor", (str,), {})("A" * 96),
        b"A" * 96,
    ),
)
def test_cursor_rejects_wrong_size_padding_alphabet_and_nonexact_text(token: object) -> None:
    _assert_invalid_open(_cipher(), token)


@pytest.mark.parametrize(
    "plaintext",
    (
        b"\x02" + utc_storage(NOW).encode("ascii") + PROFILE_SUBJECT_ID.bytes,
        b"\x01" + b"2026-09-20T12:00:00.00000XZ" + PROFILE_SUBJECT_ID.bytes,
        b"\x01" + utc_storage(NOW).encode("ascii") + PROFILE_SUBJECT_ID.bytes[:-1],
        b"\x01" + utc_storage(NOW).encode("ascii") + PROFILE_SUBJECT_ID.bytes + b"x",
    ),
)
def test_cursor_rejects_authenticated_wrong_version_time_and_payload_size(
    plaintext: bytes,
) -> None:
    _assert_invalid_open(_cipher(), _controlled_token(plaintext))


@pytest.mark.parametrize(
    "principal_changes",
    (
        {"household_id": UUID(int=20)},
        {"admin_session_id": UUID(int=21)},
        {"subject_id": UUID(int=22)},
        {"owner_generation": 70},
        {"profile_version": 80},
        {"session_version": 90},
        {"authenticated_at": NOW - timedelta(minutes=10)},
        {"absolute_expires_at": NOW + timedelta(hours=2)},
    ),
)
def test_cursor_binds_every_stable_principal_field(
    principal_changes: dict[str, object],
) -> None:
    token = _cipher().seal(_context(), _filters(), _boundary())

    _assert_invalid_open(_cipher(), token, context=_context(**principal_changes))


@pytest.mark.parametrize(
    ("access_mode", "lan_origin_generation"),
    (("lan_https", None), ("loopback", 2)),
)
def test_cursor_rejects_changed_access_mode_and_lan_origin_generation(
    access_mode: str,
    lan_origin_generation: int | None,
) -> None:
    token = _cipher().seal(_context(), _filters(), _boundary())
    lan_principal = _principal(access_mode=access_mode)
    lan_context = object.__new__(OwnerRequestContext)
    object.__setattr__(lan_context, "principal", lan_principal)
    object.__setattr__(lan_context, "lan_origin_generation", lan_origin_generation)

    _assert_invalid_open(_cipher(), token, context=lan_context)


@pytest.mark.parametrize(
    ("codec_changes", "filter_changes"),
    (
        ({"household_id": UUID(int=30)}, {}),
        ({"source_key_id": "owner-profile-source-v2"}, {}),
        ({"root": bytes(reversed(range(32)))}, {}),
        ({}, {"profile_class": ProfileClass.K2}),
        ({}, {"active": False}),
        ({}, {"limit": 26}),
    ),
)
def test_cursor_binds_installed_household_key_identity_root_and_filters(
    codec_changes: dict[str, object],
    filter_changes: dict[str, object],
) -> None:
    token = _cipher().seal(_context(), _filters(), _boundary())

    _assert_invalid_open(
        _cipher(**cast(Any, codec_changes)),
        token,
        filters=_filters(**filter_changes),
    )


def test_cursor_excludes_only_mutable_idle_expiry_and_input_cursor() -> None:
    codec = _cipher()
    token = codec.seal(_context(), _filters(), _boundary())
    changed_context = _context(idle_expires_at=NOW + timedelta(minutes=30))
    changed_filters = _filters(cursor="opaque-prior-page-token")

    assert codec.open(changed_context, changed_filters, token) == _boundary()


@pytest.mark.parametrize(
    ("root", "source_key_id", "household_id"),
    (
        (b"short", SOURCE_KEY_ID, HOUSEHOLD_ID),
        (bytearray(SOURCE_ROOT), SOURCE_KEY_ID, HOUSEHOLD_ID),
        (SOURCE_ROOT, "short", HOUSEHOLD_ID),
        (SOURCE_ROOT, "bad key identity", HOUSEHOLD_ID),
        (SOURCE_ROOT, type("DerivedKeyId", (str,), {})(SOURCE_KEY_ID), HOUSEHOLD_ID),
        (SOURCE_ROOT, SOURCE_KEY_ID, "not-a-uuid"),
    ),
)
def test_cursor_rejects_invalid_construction_inputs(
    root: object,
    source_key_id: object,
    household_id: object,
) -> None:
    module = _module()
    with pytest.raises((TypeError, ValueError)):
        module.ProfileCursorCipher(
            cast(Any, root),
            source_key_id=cast(Any, source_key_id),
            household_id=cast(Any, household_id),
        )


@pytest.mark.parametrize(
    ("context", "filters", "boundary"),
    (
        (object(), _filters(), None),
        (_context(), object(), None),
        (_context(), _filters(), object()),
        (
            _context(),
            ProfileFilter.model_construct(profile_class="adult", active=True, limit=25),
            None,
        ),
        (
            _context(),
            ProfileFilter.model_construct(profile_class=ProfileClass.ADULT, active=1, limit=25),
            None,
        ),
        (
            _context(),
            ProfileFilter.model_construct(
                profile_class=ProfileClass.ADULT, active=True, limit="25"
            ),
            None,
        ),
    ),
)
def test_seal_rejects_nonexact_or_unvalidated_inputs(
    context: object,
    filters: object,
    boundary: object | None,
) -> None:
    codec = _cipher()
    with pytest.raises((TypeError, ValueError)):
        codec.seal(
            cast(Any, context),
            cast(Any, filters),
            _boundary() if boundary is None else cast(Any, boundary),
        )


@pytest.mark.parametrize(
    ("created_at", "subject_id"),
    (
        ("2026-09-20T12:00:00.000000Z", PROFILE_SUBJECT_ID),
        (NOW.replace(tzinfo=None), PROFILE_SUBJECT_ID),
        (NOW, str(PROFILE_SUBJECT_ID)),
    ),
)
def test_boundary_rejects_nonexact_time_and_uuid_fields(
    created_at: object,
    subject_id: object,
) -> None:
    module = _module()
    with pytest.raises((TypeError, ValueError)):
        module.ProfilePageBoundary(
            created_at=cast(Any, created_at),
            subject_id=cast(Any, subject_id),
        )


def test_seal_revalidates_constructed_principal_and_mutated_boundary() -> None:
    invalid_principal = AdminSessionPrincipal.model_construct(
        **(_principal().model_dump(mode="python") | {"owner_generation": "7"})
    )
    invalid_context = object.__new__(OwnerRequestContext)
    object.__setattr__(invalid_context, "principal", invalid_principal)
    object.__setattr__(invalid_context, "lan_origin_generation", None)
    boundary = _boundary()
    object.__setattr__(boundary, "subject_id", str(PROFILE_SUBJECT_ID))

    with pytest.raises((TypeError, ValueError)):
        _cipher().seal(invalid_context, _filters(), _boundary())
    with pytest.raises((TypeError, ValueError)):
        _cipher().seal(_context(), _filters(), boundary)


def test_open_collapses_invalid_context_filter_and_authenticated_payload_detail() -> None:
    token = _cipher().seal(_context(), _filters(), _boundary())
    invalid_filter = ProfileFilter.model_construct(
        profile_class=ProfileClass.ADULT,
        active=True,
        limit="25",
        cursor=None,
    )

    _assert_invalid_open(_cipher(), token, filters=invalid_filter)
    _assert_invalid_open(_cipher(), _controlled_token(b"x" * 44))


def test_profile_boundary_preserves_arbitrary_exact_uuid_bytes() -> None:
    module = _module()
    boundary = module.ProfilePageBoundary(created_at=NOW, subject_id=UUID(bytes=b"\xff" * 16))
    token = _cipher().seal(_context(), _filters(), boundary)

    assert _cipher().open(_context(), _filters(), token) == boundary


def test_boundary_is_frozen_and_slotted() -> None:
    boundary = _boundary()

    with pytest.raises((AttributeError, TypeError)):
        replace(boundary, subject_id=cast(Any, "not-a-uuid"))
    with pytest.raises((AttributeError, TypeError)):
        boundary.extra = True
