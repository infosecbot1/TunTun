from __future__ import annotations

import base64
from dataclasses import FrozenInstanceError, replace
from datetime import UTC, datetime, timedelta, timezone
from uuid import UUID

import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from pydantic import TypeAdapter
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_core.adapters.sqlcipher.owner_approval_tokens import (
    ApprovalCursorTarget,
    ApprovalHandleTarget,
    OwnerApprovalTokenCipher,
)
from tuntun_core.api.owner_admin_dtos import ApprovalFilter, ApprovalHandle, OpaquePageCursor
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.services.actions.approval_evidence import ApprovalRequestKey
from tuntun_core.services.storage_time import utc_storage

NOW = datetime(2026, 9, 21, 4, 5, 6, 123456, tzinfo=UTC)
EXPIRY = NOW + timedelta(minutes=4)
ROOT = bytes(range(32))
KEY_ID = "approval-token-test-v1"
HOUSEHOLD = UUID(int=1)
ORDER = "created_at,namespace,request_id,request_version:asc:v1"
ERRORS = (ValueError, TypeError, PermissionError)


def context(**changes):
    values = dict(
        admin_session_id=UUID(int=2),
        household_id=HOUSEHOLD,
        subject_id=UUID(int=3),
        owner_generation=1,
        profile_version=2,
        session_version=3,
        access_mode="loopback",
        authenticated_at=NOW - timedelta(minutes=1),
        idle_expires_at=NOW + timedelta(minutes=15),
        absolute_expires_at=NOW + timedelta(hours=1),
    )
    values.update(changes)
    return OwnerRequestContext(principal=AdminSessionPrincipal.model_validate(values))


def cipher(**changes):
    values = dict(source_root=ROOT, source_key_id=KEY_ID, household_id=HOUSEHOLD)
    values.update(changes)
    return OwnerApprovalTokenCipher(**values)


def handle(namespace="action", target=None, pending=False):
    return ApprovalHandleTarget(
        ApprovalRequestKey(namespace, UUID(int=0), 1), target, pending, EXPIRY
    )


def cursor(namespace="action"):
    return ApprovalCursorTarget(
        NOW - timedelta(days=1), ApprovalRequestKey(namespace, UUID(int=0), 1), EXPIRY
    )


def seal(kind, *, ctx=None, filters=None):
    ctx = context() if ctx is None else ctx
    if kind == "request":
        return cipher().seal_request(ctx, handle())
    return cipher().seal_cursor(ctx, ApprovalFilter() if filters is None else filters, cursor())


def opening(kind, token, *, ctx=None, filters=None, now=NOW, codec=None):
    ctx, codec = context() if ctx is None else ctx, cipher() if codec is None else codec
    if kind == "request":
        return codec.open_request(ctx, token, now=now)
    return codec.open_cursor(ctx, ApprovalFilter() if filters is None else filters, token, now=now)


def aad(kind, ctx=None, filters=None):
    p = (context() if ctx is None else ctx).principal
    data = dict(
        household_id=str(p.household_id),
        subject_id=str(p.subject_id),
        admin_session_id=str(p.admin_session_id),
        owner_generation=p.owner_generation,
        profile_version=p.profile_version,
        session_version=p.session_version,
        access_mode=p.access_mode,
        lan_origin_generation=None,
        authenticated_at=utc_storage(p.authenticated_at),
        absolute_expires_at=utc_storage(p.absolute_expires_at),
        source_key_id=KEY_ID,
        purpose="owner.approval.request.handle.v1"
        if kind == "request"
        else "owner.approval-list.cursor.v1",
    )
    if kind == "cursor":
        f = ApprovalFilter() if filters is None else filters
        data.update(state=f.state, kind=f.kind, risk=f.risk, limit=f.limit, order=ORDER)
    return canonical_mapping_bytes(data)


def aead(kind):
    info = (
        b"TunTun/owner-approval-request-aead"
        if kind == "request"
        else b"TunTun/owner-approval-cursor-aead"
    )
    return AESGCM(
        HKDF(
            algorithm=hashes.SHA256(),
            length=32,
            salt=b"TunTun/owner-approval/key-split/v1",
            info=info,
        ).derive(ROOT)
    )


def raw(token):
    text = token[8:]
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def encrypted(kind, plaintext, *, purpose_kind=None):
    nonce = b"synthetic-IV"
    assert len(nonce) == 12
    payload = nonce + aead(kind).encrypt(
        nonce, plaintext, aad(kind if purpose_kind is None else purpose_kind)
    )
    return ("appr_r1_" if kind == "request" else "aprc_r1_") + base64.urlsafe_b64encode(
        payload
    ).rstrip(b"=").decode()


@pytest.mark.parametrize("namespace", ["action", "memory"])
@pytest.mark.parametrize("target", [None, UUID(int=0), UUID(int=9)])
@pytest.mark.parametrize("pending", [False, True])
def test_handle_real_roundtrip_shape_and_random_nonce(namespace, target, pending):
    value, c, ctx = handle(namespace, target, pending), cipher(), context()
    token = c.seal_request(ctx, value)
    assert len(token) == 114 and TypeAdapter(ApprovalHandle).validate_python(token) == token
    assert c.open_request(ctx, token, now=NOW) == value
    assert c.seal_request(ctx, value) != token
    plaintext = aead("request").decrypt(raw(token)[:12], raw(token)[12:], aad("request"))
    assert len(plaintext) == 51 and plaintext[:3] == bytes(
        (1, int(namespace == "memory"), int(target is not None) + 2 * pending)
    )
    assert plaintext[3:19] == UUID(int=0).bytes
    assert plaintext[19:35] == (UUID(int=0) if target is None else target).bytes
    assert plaintext[35:43] == (1).to_bytes(8, "big")
    assert not hasattr(value, "__dict__")
    with pytest.raises(FrozenInstanceError):
        value.target_id = None


@pytest.mark.parametrize("namespace", ["action", "memory"])
@pytest.mark.parametrize(
    "field,values",
    [
        ("state", [None, "pending", "approved", "rejected", "expired", "closed"]),
        ("kind", [None, "memory", "identity_enrollment", "sensitive_change", "budget", "provider"]),
        ("risk", [None, "low", "medium", "high", "critical", "unavailable"]),
    ],
)
def test_cursor_finite_filters_and_complete_key(namespace, field, values):
    for value in values:
        f = ApprovalFilter(**{field: value})
        target = cursor(namespace)
        token = cipher().seal_cursor(context(), f, target)
        assert cipher().seal_cursor(context(), f, target) != token
        assert len(token) == 127 and TypeAdapter(OpaquePageCursor).validate_python(token) == token
        assert cipher().open_cursor(context(), f, token, now=NOW) == target
        assert (
            cipher().open_cursor(context(), f.model_copy(update={"cursor": token}), token, now=NOW)
            == target
        )
        data = raw(token)
        plaintext = aead("cursor").decrypt(data[:12], data[12:], aad("cursor", filters=f))
        assert len(plaintext) == 61 and plaintext[2:29] == utc_storage(target.created_at).encode()
        assert plaintext[29:45] == target.key.request_id.bytes and plaintext[45:53] == (1).to_bytes(
            8, "big"
        )


@pytest.mark.parametrize(
    "field,value", [("state", "closed"), ("kind", "memory"), ("risk", "unavailable"), ("limit", 1)]
)
def test_cursor_filter_mismatch(field, value):
    with pytest.raises(PermissionError, match="^owner_approval_token_invalid$"):
        opening("cursor", seal("cursor"), filters=ApprovalFilter(**{field: value}))


@pytest.mark.parametrize("kind", ["request", "cursor"])
@pytest.mark.parametrize(
    "field,value",
    [
        ("admin_session_id", UUID(int=9)),
        ("household_id", UUID(int=9)),
        ("subject_id", UUID(int=9)),
        ("owner_generation", 2),
        ("profile_version", 3),
        ("session_version", 4),
        ("authenticated_at", NOW - timedelta(seconds=30)),
        ("absolute_expires_at", NOW + timedelta(hours=2)),
    ],
)
def test_all_aad_context_changes_fail(kind, field, value):
    with pytest.raises(PermissionError, match="^owner_approval_token_invalid$"):
        opening(kind, seal(kind), ctx=context(**{field: value}))


@pytest.mark.parametrize("kind", ["request", "cursor"])
def test_keys_purpose_tampering_and_token_text(kind):
    token = seal(kind)
    for c in (
        cipher(source_root=bytes(reversed(range(32)))),
        cipher(source_key_id="another-key-v1"),
        cipher(household_id=UUID(int=9)),
    ):
        with pytest.raises(PermissionError):
            opening(kind, token, codec=c)
    for index in (0, 12, len(raw(token)) - 1):
        data = bytearray(raw(token))
        data[index] ^= 1
        bad = token[:8] + base64.urlsafe_b64encode(data).rstrip(b"=").decode()
        with pytest.raises(PermissionError):
            opening(kind, bad)
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
    noncanonical = token[:-1] + alphabet[alphabet.index(token[-1]) + 1]
    for bad in (
        token + "=",
        token[:-1],
        token + "A",
        token[:8] + "!" + token[9:],
        "wrong___" + token[8:],
        "x" * 513,
        noncanonical,
        token.encode(),
        None,
    ):
        with pytest.raises(PermissionError, match="^owner_approval_token_invalid$"):
            opening(kind, bad)
    other = "cursor" if kind == "request" else "request"
    with pytest.raises(PermissionError):
        opening(other, token)
    data = raw(token)
    plaintext = aead(kind).decrypt(data[:12], data[12:], aad(kind))
    with pytest.raises(PermissionError):
        opening(kind, encrypted(kind, plaintext, purpose_kind=other))


@pytest.mark.parametrize("kind", ["request", "cursor"])
@pytest.mark.parametrize(
    "mutation", ["format", "namespace", "version0", "version2", "expiry_overflow", "short", "long"]
)
def test_authenticated_invalid_binary_payload(kind, mutation):
    token = seal(kind)
    data = raw(token)
    plain = bytearray(aead(kind).decrypt(data[:12], data[12:], aad(kind)))
    version = 35 if kind == "request" else 45
    if mutation == "format":
        plain[0] = 2
    elif mutation == "namespace":
        plain[1] = 2
    elif mutation == "version0":
        plain[version : version + 8] = bytes(8)
    elif mutation == "version2":
        plain[version : version + 8] = (2).to_bytes(8, "big")
    elif mutation == "expiry_overflow":
        plain[-8:] = b"\xff" * 8
    elif mutation == "short":
        plain = plain[:-1]
    else:
        plain += b"x"
    with pytest.raises(PermissionError, match="^owner_approval_token_invalid$"):
        opening(kind, encrypted(kind, bytes(plain)))


@pytest.mark.parametrize("mutation", ["flags", "absent_target", "created"])
def test_authenticated_target_and_created_contradictions(mutation):
    kind = "cursor" if mutation == "created" else "request"
    token = seal(kind)
    data = raw(token)
    plain = bytearray(aead(kind).decrypt(data[:12], data[12:], aad(kind)))
    if mutation == "flags":
        plain[2] = 4
    elif mutation == "absent_target":
        plain[19] = 1
    else:
        plain[2:29] = b"2026-09-21T04:05:06.12345Z "
    with pytest.raises(PermissionError):
        opening(kind, encrypted(kind, bytes(plain)))


@pytest.mark.parametrize("kind", ["request", "cursor"])
def test_exact_session_and_time_boundaries(kind):
    token = seal(kind)
    assert opening(kind, token, now=context().principal.authenticated_at)
    assert opening(kind, token, now=EXPIRY - timedelta(microseconds=1))
    for now in (
        EXPIRY,
        EXPIRY + timedelta(microseconds=1),
        NOW - timedelta(minutes=2),
        NOW.replace(tzinfo=None),
        NOW.astimezone(timezone(timedelta(hours=1))),
    ):
        with pytest.raises(PermissionError):
            opening(kind, token, now=now)
    assert opening(kind, token, ctx=context(idle_expires_at=NOW + timedelta(minutes=20)))
    with pytest.raises(PermissionError):
        opening(kind, token, ctx=context(idle_expires_at=NOW))
    with pytest.raises(PermissionError):
        opening(kind, token, ctx=context(idle_expires_at=NOW + timedelta(minutes=2)))
    for expiry in (
        context().principal.authenticated_at,
        NOW + timedelta(minutes=16),
        NOW + timedelta(hours=2),
    ):
        with pytest.raises(ERRORS):
            if kind == "request":
                cipher().seal_request(context(), replace(handle(), expires_at=expiry))
            else:
                cipher().seal_cursor(
                    context(), ApprovalFilter(), replace(cursor(), expires_at=expiry)
                )


@pytest.mark.parametrize(
    "field,value",
    [
        ("source_root", b"x" * 31),
        ("source_root", bytearray(ROOT)),
        ("source_key_id", ".bad-key"),
        ("household_id", "secret"),
    ],
)
def test_constructor_material_exact(field, value):
    with pytest.raises(ERRORS):
        cipher(**{field: value})


@pytest.mark.parametrize(
    "field,value",
    [
        ("pending_at_issuance", 1),
        ("target_id", "secret"),
        ("expires_at", NOW.replace(tzinfo=None)),
        ("expires_at", datetime(1969, 1, 1, tzinfo=UTC)),
        ("expires_at", NOW.astimezone(timezone(timedelta(hours=1)))),
    ],
)
def test_target_exact_values(field, value):
    with pytest.raises(ERRORS):
        replace(handle(), **{field: value})


def test_modified_models_are_revalidated_at_each_boundary():
    class Text(str):
        pass

    class Number(int):
        pass

    for changes in (
        {"owner_generation": True},
        {"profile_version": Number(2)},
        {"access_mode": Text("loopback")},
    ):
        p = context().principal.model_copy(update=changes)
        ctx = OwnerRequestContext(principal=p)
        with pytest.raises(ERRORS):
            seal("request", ctx=ctx)
        with pytest.raises(PermissionError):
            opening("request", seal("request"), ctx=ctx)
    for changes in (
        {"limit": True},
        {"limit": Number(50)},
        {"state": Text("pending")},
        {"cursor": 1},
    ):
        f = ApprovalFilter().model_copy(update=changes)
        with pytest.raises(ERRORS):
            seal("cursor", filters=f)
        with pytest.raises(PermissionError):
            opening("cursor", seal("cursor"), filters=f)
    for kind in ("request", "cursor"):
        target = handle() if kind == "request" else cursor()
        object.__setattr__(target.key, "version", True)
        with pytest.raises(ERRORS):
            if kind == "request":
                cipher().seal_request(context(), target)
            else:
                cipher().seal_cursor(context(), ApprovalFilter(), target)
    ctx = context()
    object.__setattr__(ctx, "lan_origin_generation", 0)
    with pytest.raises(PermissionError):
        opening("request", seal("request"), ctx=ctx)


def test_old_cursor_creation_and_integer_microsecond_expiry():
    value = replace(cursor(), created_at=datetime(1900, 1, 1, tzinfo=UTC))
    token = cipher().seal_cursor(context(), ApprovalFilter(), value)
    assert cipher().open_cursor(context(), ApprovalFilter(), token, now=NOW) == value
    data = raw(seal("request"))
    plain = aead("request").decrypt(data[:12], data[12:], aad("request"))
    delta = EXPIRY - datetime(1970, 1, 1, tzinfo=UTC)
    expected = (delta.days * 86400 + delta.seconds) * 1000000 + delta.microseconds
    assert int.from_bytes(plain[-8:], "big") == expected


@pytest.mark.parametrize("field", ["authenticated_at", "admin_session_id"])
def test_principal_scalar_subclasses_cannot_survive_model_validation(field):
    class Date(datetime):
        pass

    class Identifier(UUID):
        pass

    value = (
        Date.fromisoformat(context().principal.authenticated_at.isoformat())
        if field == "authenticated_at"
        else Identifier(int=2)
    )
    ctx = OwnerRequestContext(principal=context().principal.model_copy(update={field: value}))
    with pytest.raises(ERRORS):
        seal("request", ctx=ctx)
    with pytest.raises(PermissionError, match="^owner_approval_token_invalid$"):
        opening("request", seal("request"), ctx=ctx)


def test_constructed_models_and_bypassed_targets_are_not_trusted():
    invalid_principal = AdminSessionPrincipal.model_construct(
        **(context().principal.model_dump(mode="python") | {"owner_generation": "1"})
    )
    ctx = OwnerRequestContext(principal=invalid_principal)
    with pytest.raises(PermissionError):
        opening("request", seal("request"), ctx=ctx)
    for f in (
        ApprovalFilter.model_construct(limit=0),
        ApprovalFilter.model_construct(limit=50, state="unknown"),
    ):
        with pytest.raises(ERRORS):
            seal("cursor", filters=f)
    value = handle()
    object.__setattr__(value, "pending_at_issuance", 1)
    with pytest.raises(ERRORS):
        cipher().seal_request(context(), value)
    value = cursor()
    object.__setattr__(value, "created_at", NOW.replace(tzinfo=None))
    with pytest.raises(ERRORS):
        cipher().seal_cursor(context(), ApprovalFilter(), value)


def test_canonical_context_offsets_and_session_limit_equality():
    offset = timezone(timedelta(hours=8))
    p = context().principal
    offset_context = context(
        authenticated_at=p.authenticated_at.astimezone(offset),
        idle_expires_at=p.idle_expires_at.astimezone(offset),
        absolute_expires_at=p.absolute_expires_at.astimezone(offset),
    )
    assert opening("request", seal("request"), ctx=offset_context) == handle()
    for expiry in (p.idle_expires_at, p.absolute_expires_at):
        ctx = context(idle_expires_at=expiry)
        value = replace(handle(), expires_at=expiry)
        token = cipher().seal_request(ctx, value)
        assert cipher().open_request(ctx, token, now=expiry - timedelta(microseconds=1)) == value
        with pytest.raises(PermissionError):
            cipher().open_request(ctx, token, now=expiry)


def test_non_loopback_and_exact_outer_instances_fail_closed():
    class Context(OwnerRequestContext):
        pass

    class Filter(ApprovalFilter):
        pass

    class Handle(ApprovalHandleTarget):
        pass

    ctx = context()
    object.__setattr__(
        ctx, "principal", ctx.principal.model_copy(update={"access_mode": "lan_https"})
    )
    for bad_context in (ctx, Context(principal=context().principal), object()):
        with pytest.raises(PermissionError, match="^owner_approval_token_invalid$"):
            opening("request", seal("request"), ctx=bad_context)
    with pytest.raises(PermissionError):
        opening("cursor", seal("cursor"), filters=Filter())
    with pytest.raises(ERRORS):
        cipher().seal_request(context(), Handle(handle().key, None, False, EXPIRY))
    assert opening(
        "cursor",
        seal("cursor", filters=ApprovalFilter(limit=100)),
        filters=ApprovalFilter(limit=100),
    )
