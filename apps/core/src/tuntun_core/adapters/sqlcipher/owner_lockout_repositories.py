from __future__ import annotations

import base64
import hashlib
import hmac
import json
from collections.abc import Mapping
from dataclasses import replace
from datetime import datetime
from functools import partial
from pathlib import Path
from typing import Literal, cast, overload
from uuid import UUID, uuid4

from sqlalchemy.engine import Row
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.audit import AuditDraft
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_core.adapters.sqlcipher.installation_ownership import ownership_row_in_tx
from tuntun_core.adapters.sqlcipher.restore_ownership import _require_restore_database_in_tx
from tuntun_core.services.actions.receipts import ActionReceiptValidator
from tuntun_core.services.audit.ledger import AuditLedger, compute_chain_values
from tuntun_core.services.auth.dpop import (
    LoopbackDpopVerification,
    canonicalize_p256_jwk_json,
    require_dpop_iat_freshness,
)
from tuntun_core.services.auth.local import (
    LocalAuthenticationService,
    _recovery_grant_binding_from_blob,
)
from tuntun_core.services.auth.local_presence import (
    LocalPresenceKeychainAuthority,
    LocalPresenceReceipt,
    _payload_for_receipt,
)
from tuntun_core.services.auth.owner_lockout_challenge import OwnerLockoutChallengeVerifier
from tuntun_core.services.auth.owner_lockout_ports import OwnerLockoutUnitOfWork
from tuntun_core.services.auth.owner_lockout_qualification_audit import (
    qualification_audit_draft,
)
from tuntun_core.services.auth.owner_lockout_records import (
    MAX_GENERATION,
    OwnerLockoutFactorEvidenceV1,
    OwnerLockoutLoginEvidenceV1,
    OwnerLockoutQualificationV1,
    OwnerLockoutRecordAuthenticator,
    OwnerLockoutReplacementEvidenceV1,
    OwnerLockoutRun,
    OwnerLockoutRunView,
    OwnerLockoutScope,
    RetirementKind,
    RetirementMember,
    RetirementReceipt,
    RetirementSelection,
    RetirementSnapshot,
    authenticated_projection,
    login_evidence_columns,
    parse_login_evidence_columns,
    parse_qualification_columns,
    parse_receipt_columns,
    parse_record,
    parse_run_columns,
    parse_snapshot_columns,
    qualification_columns,
    require_pending_finish_time,
    require_retirement_capacity,
    run_columns,
    run_view,
    scope_from_authenticated_installation,
)
from tuntun_core.services.auth.owner_passkeys import _require_webauthn_challenge_slot
from tuntun_core.services.auth.persistence import WebAuthnChallengeRecord, WebAuthnCredentialRecord
from tuntun_core.services.auth.recovery import _recovery_audit_draft
from tuntun_core.services.identity.installation_ownership import OwnershipIntent
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

PackedRow = tuple[tuple[str, object], ...]
PackedRows = tuple[tuple[str, PackedRow], ...]


def _text_value(value: object) -> str:
    if type(value) is not str:
        raise PermissionError("owner_lockout_sql_text_invalid")
    return value


def _bytes_value(value: object) -> bytes:
    if type(value) is not bytes:
        raise PermissionError("owner_lockout_sql_bytes_invalid")
    return value


def current_owner_projection_in_tx(
    tx: UnitOfWorkProtocol,
    household_id: str,
    subject_id: str,
) -> tuple[int, int, int]:
    rows = tx.exec_driver_sql(
        "SELECT owner.owner_generation,subject.version,subject.authority_generation,"
        "subject.active,subject.revoked_at,subject.profile_class "
        "FROM current_owner_authority AS owner JOIN subjects AS subject "
        "ON subject.id=owner.subject_id AND subject.household_id=owner.household_id "
        "WHERE owner.household_id=? AND owner.subject_id=? LIMIT 2",
        (household_id, subject_id),
    ).fetchall()
    if len(rows) != 1:
        raise PermissionError("owner_lockout_current_owner_required")
    generation, version, authority, active, revoked, profile_class = tuple(rows[0])
    if (
        any(
            type(value) is not int or not 1 <= value <= 9223372036854775807
            for value in (generation, version, authority)
        )
        or type(active) is not int
        or active != 1
        or revoked is not None
        or type(profile_class) is not str
        or profile_class != "owner"
    ):
        raise PermissionError("owner_lockout_current_owner_required")
    return generation, version, authority


def initialize_owner_recovery_epoch_in_tx(
    tx: UnitOfWorkProtocol,
    household_id: UUID,
    subject_id: UUID,
) -> None:
    if type(household_id) is not UUID or type(subject_id) is not UUID:
        raise TypeError("owner_lockout_exact_identity_required")
    current_owner_projection_in_tx(tx, str(household_id), str(subject_id))
    tx.exec_driver_sql(
        "INSERT INTO owner_admin_recovery_epochs "
        "(household_id,owner_subject_id,owner_admin_recovery_generation) VALUES (?,?,1) "
        "ON CONFLICT(household_id,owner_subject_id) DO NOTHING",
        (str(household_id), str(subject_id)),
    )
    row = tx.exec_driver_sql(
        "SELECT owner_admin_recovery_generation FROM owner_admin_recovery_epochs "
        "WHERE household_id=? AND owner_subject_id=?",
        (str(household_id), str(subject_id)),
    ).fetchone()
    if row is None or type(row[0]) is not int or not 1 <= row[0] <= 9223372036854775807:
        raise PermissionError("owner_lockout_epoch_invalid")


def closed_owner_identity_projection_in_tx(
    tx: UnitOfWorkProtocol,
    database: Path,
    intent_json: bytes,
    intent_digest: str,
    closure_id: str,
    *,
    household_id: str,
    owner_subject_id: str,
) -> tuple[int, int, int]:
    _require_restore_database_in_tx(tx, database=database)
    row = ownership_row_in_tx(tx)
    if (
        row["state"] != "closed_enrolled"
        or row["scope_json"] != intent_json.decode("utf-8")
        or row["scope_sha256"] != intent_digest
        or row["closure_id"] != closure_id
        or row["household_id"] != household_id
        or row["subject_id"] != owner_subject_id
    ):
        raise PermissionError("owner_lockout_closed_scope_mismatch")
    return current_owner_projection_in_tx(tx, household_id, owner_subject_id)


def closed_owner_projection_in_tx(
    tx: UnitOfWorkProtocol,
    database: Path,
    intent_json: bytes,
    intent_digest: str,
    closure_id: str,
    expected: OwnerLockoutScope,
) -> tuple[int, int, int]:
    return closed_owner_identity_projection_in_tx(
        tx,
        database,
        intent_json,
        intent_digest,
        closure_id,
        household_id=expected.household_id,
        owner_subject_id=expected.owner_subject_id,
    )


_MEMBER_SPEC = {
    "webauthn_credentials": (
        "id",
        "credential_version",
        frozenset({"sign_count", "last_used_at"}),
        frozenset({"revoked_at", "credential_version"}),
    ),
    "auth_credentials": (
        "id",
        "version",
        frozenset({"failed_attempts", "throttle_until", "last_failed_at"}),
        frozenset({"active", "revoked_at"}),
    ),
    "admin_sessions": (
        "id",
        "session_version",
        frozenset(),
        frozenset({"revoked_at", "session_version"}),
    ),
    "loopback_session_proofs": (
        "token_sha256",
        None,
        frozenset({"current_nonce_sha256", "nonce_issued_at"}),
        frozenset({"revoked_at"}),
    ),
    "lan_admin_sessions": (
        "admin_session_id",
        None,
        frozenset(),
        frozenset({"revoked_at", "revocation_reason"}),
    ),
    "webauthn_challenges": ("id", None, frozenset(), frozenset({"consumed_at"})),
    "authentication_challenges": ("id", None, frozenset(), frozenset({"state", "verified_at"})),
    "authentication_grants": ("id", None, frozenset(), frozenset({"consumed_at", "revoked_at"})),
    "local_presence_receipts": ("id", None, frozenset(), frozenset({"consumed_at"})),
    "prepared_mutations": (
        "id",
        "session_version",
        frozenset(),
        frozenset({"state", "receipt_id", "executed_at", "authority_retired_at"}),
    ),
    "action_proposals": (
        "id",
        "subject_authority_generation",
        frozenset(),
        frozenset({"status", "execution_receipt_id", "authority_retired_at"}),
    ),
}

_SELECT_PRIOR = {
    "webauthn_credentials": (
        "SELECT r.* FROM webauthn_credentials r WHERE r.subject_id=:S AND "
        "r.capability='owner_admin' AND r.revoked_at IS NULL"
    ),
    "auth_credentials": (
        "SELECT r.* FROM auth_credentials r WHERE r.subject_id=:S AND r.factor='passkey' AND "
        "r.capability='owner_admin' AND (r.active=1 OR r.revoked_at IS NULL)"
    ),
    "admin_sessions": (
        "SELECT r.* FROM admin_sessions r WHERE r.subject_id=:S AND r.revoked_at IS NULL"
    ),
    "loopback_session_proofs": (
        "SELECT r.* FROM loopback_session_proofs r JOIN admin_sessions a ON "
        "a.id=r.admin_session_id WHERE a.subject_id=:S AND r.revoked_at IS NULL"
    ),
    "lan_admin_sessions": (
        "SELECT r.* FROM lan_admin_sessions r JOIN admin_sessions a ON a.id=r.admin_session_id "
        "WHERE a.subject_id=:S AND r.revoked_at IS NULL"
    ),
    "webauthn_challenges": (
        "SELECT r.* FROM webauthn_challenges r LEFT JOIN admin_sessions a ON "
        "a.id=r.admin_session_id WHERE r.consumed_at IS NULL AND ((r.capability='owner_admin' "
        "AND (r.subject_id=:S OR (r.household_id=:H AND r.subject_id IS NULL AND "
        "r.purpose='login'))) OR a.subject_id=:S)"
    ),
    "authentication_challenges": (
        "SELECT r.* FROM authentication_challenges r WHERE r.subject_id=:S AND r.state='open'"
    ),
    "authentication_grants": (
        "SELECT r.* FROM authentication_grants r WHERE r.subject_id=:S AND r.revoked_at IS NULL"
    ),
    "local_presence_receipts": (
        "SELECT r.* FROM local_presence_receipts r WHERE r.subject_id=:S AND r.consumed_at IS NULL"
    ),
    "prepared_mutations": (
        "SELECT r.* FROM prepared_mutations r JOIN admin_sessions a ON a.id=r.admin_session_id "
        "WHERE a.subject_id=:S AND r.state IN ('open','external_pending') AND "
        "r.authority_retired_at IS NULL"
    ),
    "action_proposals": (
        "SELECT r.* FROM action_proposals r WHERE r.status='pending' AND r"
        ".authority_retired_at IS NULL AND (r.subject_id=:S OR EXISTS (SEL"
        "ECT 1 FROM admin_sessions a WHERE a.id=r.admin_session_id AND a.s"
        "ubject_id=:S) OR EXISTS (SELECT 1 FROM prepared_mutations p JOIN "
        "admin_sessions a ON a.id=p.admin_session_id WHERE p.proposal_id=r"
        ".id AND a.subject_id=:S) OR EXISTS (SELECT 1 FROM authentication_"
        "grants g WHERE g.subject_id=:S AND COALESCE(json_extract(g.bindin"
        "g_json,'$.proposal_id'),json_extract(g.binding_json,'$.action_bin"
        "ding.proposal_id'))=r.id))"
    ),
}


def _scalar_row(row: Row[tuple[object, ...]]) -> dict[str, object]:
    values = dict(row._mapping)
    for value in values.values():
        if value is not None and type(value) not in {str, int, bytes}:
            raise PermissionError("owner_lockout_sql_scalar_invalid")
    return values


def _pack_row(row: Mapping[str, object]) -> tuple[tuple[str, object], ...]:
    return tuple(sorted(row.items()))


def _canonical_uuid(value: object) -> str:
    if type(value) is not str or len(value) != 36:
        raise PermissionError("owner_lockout_row_uuid_invalid")
    try:
        result = UUID(value)
    except ValueError as error:
        raise PermissionError("owner_lockout_row_uuid_invalid") from error
    if result.int == 0 or str(result) != value:
        raise PermissionError("owner_lockout_row_uuid_invalid")
    return value


def _exact_scope(row: Mapping[str, object], scope: OwnerLockoutScope) -> None:
    if (
        row.get("household_id") != scope.household_id
        or row.get("subject_id") != scope.owner_subject_id
    ):
        raise PermissionError("owner_lockout_authority_cross_scope")


def _row_by_id_in_tx(tx: UnitOfWorkProtocol, table: str, locator: object) -> dict[str, object]:
    if table not in _MEMBER_SPEC:
        raise TypeError("owner_lockout_member_table_invalid")
    column = _MEMBER_SPEC[table][0]
    rows = tx.exec_driver_sql(
        f"SELECT * FROM {table} WHERE {column}=? LIMIT 2", (locator,)
    ).fetchall()
    if len(rows) != 1:
        raise PermissionError("owner_lockout_member_missing")
    return _scalar_row(rows[0])


def _require_member_links_in_tx(
    tx: UnitOfWorkProtocol, kind: str, row: Mapping[str, object], scope: OwnerLockoutScope
) -> None:
    if "household_id" in row:
        if row["household_id"] != scope.household_id:
            raise PermissionError("owner_lockout_authority_cross_scope")
        subject = row.get("subject_id")
        household_login = (
            kind == "webauthn_challenges"
            and subject is None
            and row.get("purpose") == "login"
            and row.get("capability") == "owner_admin"
        )
        if not household_login and subject != scope.owner_subject_id:
            raise PermissionError("owner_lockout_authority_cross_scope")
    session_id = row.get("admin_session_id")
    if session_id is not None:
        _canonical_uuid(session_id)
        _exact_scope(_row_by_id_in_tx(tx, "admin_sessions", session_id), scope)
    if kind == "admin_sessions" and row["auth_grant_id"] is not None:
        _exact_scope(_row_by_id_in_tx(tx, "authentication_grants", row["auth_grant_id"]), scope)
    if kind == "prepared_mutations":
        _exact_scope(_row_by_id_in_tx(tx, "action_proposals", row["proposal_id"]), scope)
        if row["grant_id"] is not None:
            _exact_scope(_row_by_id_in_tx(tx, "authentication_grants", row["grant_id"]), scope)
    if kind == "authentication_grants":
        challenge = _row_by_id_in_tx(tx, "authentication_challenges", row["challenge_id"])
        _exact_scope(challenge, scope)
        if row["assurance_source"] == "recovery":
            binding, _, _, generation = _recovery_grant_binding_from_blob(row["binding_json"])
            matching = (
                canonical_bytes(binding) == challenge["binding_json"]
                and generation == row["subject_authority_generation"]
            )
        else:
            matching = all(
                row[name] == challenge[name]
                for name in ("binding_json", "binding_hmac_key_id", "binding_hmac")
            )
        if not matching:
            raise PermissionError("owner_lockout_grant_challenge_binding_mismatch")
    if (
        kind in {"loopback_session_proofs", "lan_admin_sessions", "prepared_mutations"}
        and session_id is None
    ):
        raise PermissionError("owner_lockout_session_link_required")


def _member_lifecycle(kind: str, row: Mapping[str, object]) -> str:
    if kind in {"prepared_mutations", "authentication_challenges"}:
        return _text_value(row["state"])
    if kind == "action_proposals":
        return _text_value(row["status"])
    if kind in {"webauthn_challenges", "local_presence_receipts"}:
        return "open" if row["consumed_at"] is None else "consumed"
    if kind == "auth_credentials":
        return "retired" if row["active"] == 0 and row["revoked_at"] is not None else "live"
    return "live" if row["revoked_at"] is None else "retired"


def _member_from_row(
    kind: str,
    row: Mapping[str, object],
    authenticator: OwnerLockoutRecordAuthenticator,
) -> RetirementMember:
    if kind not in _MEMBER_SPEC:
        raise TypeError("owner_lockout_retirement_kind_invalid")
    locator_column, version_column, volatile, lifecycle_fields = _MEMBER_SPEC[kind]
    value = row[locator_column]
    if kind == "loopback_session_proofs":
        if type(value) is not bytes or len(value) != 32:
            raise PermissionError("owner_lockout_proof_locator_invalid")
        locator = value.hex()
    else:
        locator = _canonical_uuid(value)
    for name, value in row.items():
        if (
            value is not None
            and name.endswith("_at")
            and (
                type(value) is not str
                or len(value) != 27
                or utc_storage(parse_utc_storage(value)) != value
            )
        ):
            raise PermissionError("owner_lockout_authority_timestamp_invalid")
    version = None if version_column is None else row[version_column]
    if version is not None and (type(version) is not int or not 1 <= version <= MAX_GENERATION):
        raise PermissionError("owner_lockout_authority_version_invalid")
    stable = {name: value for name, value in row.items() if name not in volatile}
    immutable = {name: value for name, value in stable.items() if name not in lifecycle_fields}
    return RetirementMember(
        kind=cast(RetirementKind, kind),
        locator=locator,
        authority_version=version,
        projection_commitment=authenticator.commitment(
            f"auth.owner-lockout.member.{kind}.v1",
            authenticated_projection(stable),
        ),
        immutable_projection_commitment=authenticator.commitment(
            f"auth.owner-lockout.immutable.{kind}.v1",
            authenticated_projection(immutable),
        ),
        lifecycle=_member_lifecycle(kind, row),
    )


def _select_prior_in_tx(
    tx: UnitOfWorkProtocol, scope: OwnerLockoutScope
) -> tuple[tuple[str, tuple[tuple[str, object], ...]], ...]:
    packed: list[tuple[str, PackedRow]] = []
    for kind in sorted(_SELECT_PRIOR):
        remaining = 4097 - len(packed)
        locator_column = _MEMBER_SPEC[kind][0]
        rows = tx.exec_driver_sql(
            _SELECT_PRIOR[kind] + f" ORDER BY r.{locator_column} LIMIT :N",
            {"H": scope.household_id, "S": scope.owner_subject_id, "N": remaining},
        ).fetchall()
        for raw in rows:
            row = _scalar_row(raw)
            _require_member_links_in_tx(tx, kind, row, scope)
            packed.append((kind, _pack_row(row)))
        if len(packed) > 4096:
            raise PermissionError("owner_lockout_member_limit_exceeded")
    return tuple(packed)


def _preserved_rows_in_tx(tx: UnitOfWorkProtocol, scope: OwnerLockoutScope) -> PackedRows:
    queries = {
        "households": (
            "SELECT * FROM households WHERE id=? ORDER BY id LIMIT 4097",
            scope.household_id,
        ),
        "subjects": (
            "SELECT * FROM subjects WHERE household_id=? ORDER BY id LIMIT 4097",
            scope.household_id,
        ),
        "current_owner_authority": (
            (
                "SELECT * FROM current_owner_authority WHERE household_id=? ORDER BY "
                "household_id LIMIT 4097"
            ),
            scope.household_id,
        ),
        "auth_credentials": (
            (
                "SELECT * FROM auth_credentials WHERE subject_id=? AND NOT (factor='passkey' AND "
                "capability='owner_admin') ORDER BY id LIMIT 4097"
            ),
            scope.owner_subject_id,
        ),
        "webauthn_credentials": (
            (
                "SELECT * FROM webauthn_credentials WHERE subject_id=? AND "
                "capability<>'owner_admin' ORDER BY id LIMIT 4097"
            ),
            scope.owner_subject_id,
        ),
    }
    result = []
    for kind, (sql, value) in queries.items():
        rows = tx.exec_driver_sql(sql, (value,)).fetchall()
        if len(rows) > 4096:
            raise PermissionError("owner_lockout_preserved_state_limit_exceeded")
        for raw in rows:
            row = _scalar_row(raw)
            if kind in {"auth_credentials", "webauthn_credentials"}:
                _exact_scope(row, scope)
            result.append((kind, _pack_row(row)))
    return tuple(result)


def _preserved_commitment(
    packed: PackedRows,
    authenticator: OwnerLockoutRecordAuthenticator,
    *,
    consumed_code: OwnerLockoutFactorEvidenceV1 | None = None,
) -> str:
    # Only invoke consumed_code normalization after actual factor verification.
    # No other retained row may drift between reservation and the final writer.
    values = {}
    normalized = 0
    for index, (kind, items) in enumerate(packed):
        row = dict(items)
        if kind == "auth_credentials":
            for name in ("failed_attempts", "throttle_until", "last_failed_at"):
                row.pop(name, None)  # normal failed PIN/code attempts are not authority changes
            if consumed_code is not None and row["id"] == consumed_code.recovery_code_credential_id:
                if row["active"] != 0 or row["revoked_at"] != consumed_code.consumed_at:
                    raise PermissionError("owner_lockout_consumed_code_transition_invalid")
                row["active"], row["revoked_at"] = 1, None
                normalized += 1
        if kind == "webauthn_credentials":
            row.pop("sign_count")
            row.pop("last_used_at")
        values[f"{index:05d}:{kind}"] = authenticated_projection(row)
    if consumed_code is not None and normalized != 1:
        raise PermissionError("owner_lockout_consumed_code_history_missing")
    return authenticator.commitment(
        "auth.owner-lockout.preserved-state.v1",
        authenticated_projection(values),
    )


def _retirement_updates(kind: str, row: Mapping[str, object], timestamp: str) -> dict[str, object]:
    if kind == "webauthn_credentials":
        if (
            type(row["credential_version"]) is not int
            or row["credential_version"] >= MAX_GENERATION
        ):
            raise PermissionError("owner_lockout_authority_version_overflow")
        return {"revoked_at": timestamp, "credential_version": row["credential_version"] + 1}
    if kind == "auth_credentials":
        return {"active": 0, "revoked_at": timestamp}
    if kind == "admin_sessions":
        if type(row["session_version"]) is not int or row["session_version"] >= MAX_GENERATION:
            raise PermissionError("owner_lockout_authority_version_overflow")
        return {"revoked_at": timestamp, "session_version": row["session_version"] + 1}
    if kind == "lan_admin_sessions":
        return {"revoked_at": timestamp, "revocation_reason": "owner_lockout_recovery"}
    if kind in {"loopback_session_proofs", "authentication_grants"}:
        return {"revoked_at": timestamp}
    if kind in {"webauthn_challenges", "local_presence_receipts"}:
        return {} if row["consumed_at"] is not None else {"consumed_at": timestamp}
    if kind == "authentication_challenges":
        # 0004 requires verified_at for every terminal state; do not rewrite
        # the time of a challenge already verified by an actual factor producer.
        return {"state": "denied", "verified_at": timestamp} if row["state"] == "open" else {}
    if kind in {"prepared_mutations", "action_proposals"}:
        return {"authority_retired_at": timestamp}
    raise TypeError("owner_lockout_retirement_kind_invalid")


def _replace_member_in_tx(
    tx: UnitOfWorkProtocol,
    kind: str,
    original: Mapping[str, object],
    updates: Mapping[str, object],
) -> PackedRow:
    if kind not in _MEMBER_SPEC or not set(updates) <= _MEMBER_SPEC[kind][3]:
        raise TypeError("owner_lockout_retirement_columns_invalid")
    if not updates:
        return _pack_row(original)
    columns, compared = tuple(sorted(updates)), tuple(sorted(original))
    # All columns, including blobs and NULLs, take part in the exact row CAS.
    # Identifiers originate only from the closed table inventory and SQL row.
    changed = tx.exec_driver_sql(
        f"UPDATE {kind} SET "
        + ",".join(f"{name}=?" for name in columns)
        + " WHERE "
        + " AND ".join(f"{name} IS ?" for name in compared),
        tuple(updates[name] for name in columns) + tuple(original[name] for name in compared),
    ).rowcount
    if changed != 1:
        raise PermissionError("owner_lockout_retirement_member_changed")
    locator = original[_MEMBER_SPEC[kind][0]]
    return _pack_row(_row_by_id_in_tx(tx, kind, locator))


def _audit_row_in_tx(tx: UnitOfWorkProtocol, event_id: str) -> PackedRow:
    rows = tx.exec_driver_sql(
        (
            "SELECT * FROM audit_receipts WHERE json_extract(canonical_body_json,'$.event_id')=? "
            "LIMIT 2"
        ),
        (event_id,),
    ).fetchall()
    if len(rows) != 1:
        raise PermissionError("owner_lockout_exact_audit_event_required")
    return _pack_row(_scalar_row(rows[0]))


class OwnerLockoutFactorVerifier:
    def __init__(
        self,
        authentication: LocalAuthenticationService,
        presence: LocalPresenceKeychainAuthority,
        audit_chain: AuditLedger,
        *,
        audit_root: bytes,
        audit_key_id: str,
    ) -> None:
        if (
            type(authentication) is not LocalAuthenticationService
            or type(presence) is not LocalPresenceKeychainAuthority
        ):
            raise TypeError("owner_lockout_exact_factor_verifiers_required")
        if type(audit_chain) is not AuditLedger:
            raise TypeError("owner_lockout_exact_audit_verifier_required")
        commit_private(
            audit_root, audit_key_id, "auth.recovery.audit.payload", b"constructor-validation"
        )
        self.authentication, self.presence, self.audit_chain = authentication, presence, audit_chain
        self.audit_root, self.audit_key_id = audit_root, audit_key_id

    def require_uow_factory(self, factory: object) -> None:
        self.authentication.require_uow_factory(factory)

    def require_audit(self, row: Mapping[str, object], expected: AuditDraft) -> None:
        if type(row["canonical_body_json"]) is not str:
            raise PermissionError("owner_lockout_audit_shape_invalid")
        raw = row["canonical_body_json"].encode("utf-8")
        if not 1 <= len(raw) <= 16384:
            raise PermissionError("owner_lockout_audit_shape_invalid")
        draft = AuditDraft.model_validate_json(raw, strict=True)
        if canonical_bytes(draft) != raw or draft != expected:
            raise PermissionError("owner_lockout_audit_link_mismatch")
        previous_hash = row["previous_public_hash_hex"]
        if previous_hash is not None and type(previous_hash) is not str:
            raise PermissionError("owner_lockout_audit_shape_invalid")
        chain = compute_chain_values(
            previous_hash,
            draft,
            self.audit_chain.key_id,
            self.audit_chain.key,
        )
        if (
            row["hmac_key_id"] != self.audit_chain.key_id
            or row["public_hash_hex"] != chain.public_hash_hex
            or row["canonical_body_json"] != chain.canonical_body_json
            or type(row["hmac_b64"]) is not str
            or not hmac.compare_digest(row["hmac_b64"], chain.hmac_b64)
            or row["occurred_at"] != utc_storage(draft.occurred_at)
        ):
            raise PermissionError("owner_lockout_audit_authentication_failed")

    def require_rows(self, run: OwnerLockoutRun, rows: Mapping[str, Mapping[str, object]]) -> None:
        factors, binding = run.factors, run.binding
        if factors is None or binding is None or binding.subject_id is None:
            raise PermissionError("owner_lockout_factors_required")
        pin, pin_challenge, pin_credential = (
            rows["pin"],
            rows["pin_challenge"],
            rows["pin_credential"],
        )
        code, presence = rows["code"], rows["presence"]
        recovery, recovery_challenge = rows["recovery"], rows["recovery_challenge"]
        for row in (
            pin,
            pin_challenge,
            pin_credential,
            code,
            presence,
            recovery,
            recovery_challenge,
        ):
            _exact_scope(row, run.scope)
        normal_key, normal_digest = self.authentication.binding_hmac_material(binding)
        normal_json = canonical_bytes(binding)
        for row in (pin, pin_challenge, recovery_challenge):
            if (row["binding_json"], row["binding_hmac_key_id"], row["binding_hmac"]) != (
                normal_json,
                normal_key,
                normal_digest,
            ):
                raise PermissionError("owner_lockout_factor_binding_mismatch")
        recovery_material = self.authentication.recovery_grant_binding_material(
            binding,
            owner_generation=run.scope.owner_generation,
            profile_version=run.scope.profile_version,
            subject_authority_generation=run.scope.subject_authority_generation,
        )
        if (
            recovery["binding_hmac_key_id"],
            recovery["binding_json"],
            recovery["binding_hmac"],
        ) != recovery_material:
            raise PermissionError("owner_lockout_recovery_binding_mismatch")
        if (
            pin["id"] != factors.pin_grant_id
            or pin["challenge_id"] != pin_challenge["id"]
            or pin["assurance"] != "pin_verified"
            or pin["assurance_source"] != "pin"
            or pin["consumed_at"] != factors.consumed_at
            or pin["subject_authority_generation"] != run.scope.subject_authority_generation
            or pin_challenge["credential_id"] != factors.pin_credential_id
            or pin_challenge["state"] != "verified"
            or pin_challenge["factor"] != "pin"
            or pin_challenge["requested_assurance"] != "pin_verified"
            or not run.reservation.created_at
            <= _text_value(pin_challenge["verified_at"])
            <= factors.consumed_at
            or not _text_value(pin["issued_at"])
            <= factors.consumed_at
            < _text_value(pin["expires_at"])
            or pin_credential["id"] != factors.pin_credential_id
            or pin_credential["factor"] != "pin"
            or pin_credential["capability"] != "owner_admin"
            or pin_credential["active"] != 1
            or pin_credential["revoked_at"] is not None
            or pin_credential["version"] != factors.pin_credential_version
            or pin_credential["authority_generation"] != run.scope.subject_authority_generation
            or code["id"] != factors.recovery_code_credential_id
            or code["factor"] != "recovery"
            or code["capability"] != "owner_admin"
            or code["active"] != 0
            or code["revoked_at"] != factors.consumed_at
            or code["version"] != factors.recovery_code_credential_version
            or code["authority_generation"] != run.scope.subject_authority_generation
            or recovery["id"] != factors.recovery_grant_id
            or recovery["challenge_id"] != factors.recovery_challenge_id
            or recovery["assurance"] != "recovery_verified"
            or recovery["assurance_source"] != "recovery"
            or recovery["issued_at"] != factors.consumed_at
            or recovery["expires_at"] != factors.recovery_grant_expires_at
            or recovery["subject_authority_generation"] != run.scope.subject_authority_generation
            or recovery_challenge["id"] != factors.recovery_challenge_id
            or recovery_challenge["credential_id"] != factors.recovery_code_credential_id
            or recovery_challenge["factor"] != "recovery"
            or recovery_challenge["state"] != "verified"
            or recovery_challenge["requested_assurance"] != "recovery_verified"
            or recovery_challenge["issued_at"] != factors.consumed_at
            or recovery_challenge["verified_at"] != factors.consumed_at
            or recovery_challenge["expires_at"] != factors.recovery_grant_expires_at
            or presence["id"] != factors.presence_receipt_id
            or presence["binding_json"] != normal_json
            or presence["consumed_at"] != factors.consumed_at
            or not _text_value(presence["issued_at"])
            <= factors.consumed_at
            < _text_value(presence["expires_at"])
        ):
            raise PermissionError("owner_lockout_factor_producer_link_mismatch")
        receipt = LocalPresenceReceipt(
            receipt_id=UUID(factors.presence_receipt_id),
            household_id=binding.household_id,
            subject_id=binding.subject_id,
            binding=binding,
            purpose_id=_text_value(presence["purpose_id"]),
            key_id=_text_value(presence["key_id"]),
            nonce=_bytes_value(presence["nonce"]),
            signature=_bytes_value(presence["signature"]),
            issued_at=parse_utc_storage(_text_value(presence["issued_at"])),
            expires_at=parse_utc_storage(_text_value(presence["expires_at"])),
        )
        payload = _payload_for_receipt(receipt)
        if payload != presence["payload_json"] or not self.presence.verify(
            key_id=receipt.key_id,
            purpose_id=receipt.purpose_id,
            payload_json=payload,
            signature=receipt.signature,
        ):
            raise PermissionError("owner_lockout_presence_authentication_failed")
        for name, action, reason, correlation, event_id, audit_payload in (
            (
                "code_audit",
                "auth.recovery.code_consumed",
                "recovery_code_consumed",
                factors.recovery_code_credential_id,
                factors.code_consumed_audit_event_id,
                {
                    "credential_id": factors.recovery_code_credential_id,
                    "credential_version": factors.recovery_code_credential_version,
                    "owner_generation": run.scope.owner_generation,
                    "profile_version": run.scope.profile_version,
                },
            ),
            (
                "grant_audit",
                "auth.recovery.grant_issued",
                "recovery_grant_issued",
                factors.recovery_grant_id,
                factors.grant_issued_audit_event_id,
                {
                    "challenge_id": factors.recovery_challenge_id,
                    "expires_at": factors.recovery_grant_expires_at,
                    "grant_id": factors.recovery_grant_id,
                },
            ),
        ):
            expected = _recovery_audit_draft(
                action,
                reason,
                binding,
                parse_utc_storage(factors.consumed_at),
                audit_root=self.audit_root,
                audit_key_id=self.audit_key_id,
                correlation_id=UUID(correlation),
                binding_hmac_key_id=normal_key,
                binding_hmac=normal_digest,
                payload=audit_payload,
            ).model_copy(update={"event_id": UUID(event_id)})
            self.require_audit(rows[name], expected)


_EVIDENCE_LOOKUPS = frozenset(
    {
        ("owner_lockout_runs", "id"),
        ("owner_lockout_runs", "reserved_credential_id"),
        ("owner_lockout_retirement_snapshots", "run_id"),
        ("owner_lockout_retirement_receipts", "run_id"),
        ("owner_lockout_qualifications", "run_id"),
        ("owner_lockout_login_evidence", "admin_session_id"),
    }
)


def _evidence_row_in_tx(
    tx: UnitOfWorkProtocol, table: str, key: str, value: str
) -> PackedRow | None:
    if (table, key) not in _EVIDENCE_LOOKUPS:
        raise TypeError("owner_lockout_evidence_lookup_invalid")
    rows = tx.exec_driver_sql(f"SELECT * FROM {table} WHERE {key}=? LIMIT 2", (value,)).fetchall()
    if len(rows) > 1:
        raise PermissionError("owner_lockout_duplicate_evidence")
    return None if not rows else _pack_row(_scalar_row(rows[0]))


def _insert_evidence_in_tx(
    tx: UnitOfWorkProtocol, table: str, values: Mapping[str, object]
) -> None:
    allowed = {
        "owner_lockout_qualifications": {
            "id",
            "run_id",
            "installation_epoch_id",
            "household_id",
            "owner_subject_id",
            "recovery_generation",
            "replacement_credential_id",
            "login_challenge_id",
            "login_admin_session_id",
            "qualified_at",
            "receipt_json",
            "integrity_key_id",
            "integrity_hmac",
        },
        "owner_lockout_login_evidence": {
            "admin_session_id",
            "run_id",
            "login_challenge_id",
            "session_proof_key_sha256",
            "authenticated_at",
            "evidence_json",
            "integrity_key_id",
            "integrity_hmac",
        },
        "owner_lockout_runs": {
            "id",
            "idempotency_key",
            "installation_epoch_id",
            "household_id",
            "owner_subject_id",
            "owner_generation",
            "profile_version",
            "subject_authority_generation",
            "recovery_generation_before",
            "recovery_generation_after",
            "browser_proof_key_sha256",
            "reserved_credential_id",
            "registration_challenge_id",
            "reservation_json",
            "candidate_json",
            "binding_json",
            "recovery_grant_id",
            "factor_evidence_json",
            "replacement_evidence_json",
            "state",
            "revision",
            "created_at",
            "expires_at",
            "updated_at",
            "closed_at",
            "close_reason",
            "integrity_key_id",
            "integrity_hmac",
        },
        "owner_lockout_retirement_snapshots": {
            "run_id",
            "members_json",
            "member_count",
            "integrity_key_id",
            "integrity_hmac",
        },
        "owner_lockout_retirement_receipts": {
            "id",
            "run_id",
            "retired_at",
            "receipt_json",
            "integrity_key_id",
            "integrity_hmac",
        },
    }
    if table not in allowed or set(values) != allowed[table]:
        raise TypeError("owner_lockout_evidence_write_invalid")
    columns = tuple(sorted(values))
    changed = tx.exec_driver_sql(
        f"INSERT INTO {table} ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})",
        tuple(values[column] for column in columns),
    ).rowcount
    if changed != 1:
        raise RuntimeError("owner_lockout_evidence_write_lost")


def _reservation_requests_in_tx(
    tx: UnitOfWorkProtocol,
    *,
    installation_epoch_id: str,
    idempotency_key: str,
) -> tuple[PackedRow, ...]:
    return tuple(
        _pack_row(_scalar_row(row))
        for row in tx.exec_driver_sql(
            "SELECT * FROM owner_lockout_runs "
            "WHERE installation_epoch_id=? AND idempotency_key=? LIMIT 2",
            (installation_epoch_id, idempotency_key),
        ).fetchall()
    )


def _current_qualification_rows_in_tx(
    tx: UnitOfWorkProtocol,
    *,
    scope: OwnerLockoutScope,
) -> tuple[int, PackedRow, PackedRow]:
    observed = current_owner_projection_in_tx(tx, scope.household_id, scope.owner_subject_id)
    if observed != (
        scope.owner_generation,
        scope.profile_version,
        scope.subject_authority_generation,
    ):
        raise PermissionError("owner_lockout_current_scope_changed")
    epochs = tx.exec_driver_sql(
        "SELECT owner_admin_recovery_generation FROM owner_admin_recovery_epochs "
        "WHERE household_id=? AND owner_subject_id=? LIMIT 2",
        (scope.household_id, scope.owner_subject_id),
    ).fetchall()
    if len(epochs) != 1 or type(epochs[0][0]) is not int or not 1 <= epochs[0][0] <= MAX_GENERATION:
        raise PermissionError("owner_lockout_epoch_invalid")
    generation = epochs[0][0]
    parameters = (
        scope.installation_epoch_id,
        scope.household_id,
        scope.owner_subject_id,
        generation,
    )
    runs = tx.exec_driver_sql(
        "SELECT * FROM owner_lockout_runs "
        "WHERE installation_epoch_id=? AND household_id=? AND owner_subject_id=? "
        "AND recovery_generation_after=? "
        "AND (state IN ('replacement_committed','replacement_login_verified') "
        "OR replacement_evidence_json IS NOT NULL) LIMIT 2",
        parameters,
    ).fetchall()
    qualifications = tx.exec_driver_sql(
        "SELECT * FROM owner_lockout_qualifications "
        "WHERE installation_epoch_id=? AND household_id=? AND owner_subject_id=? "
        "AND recovery_generation=? LIMIT 2",
        parameters,
    ).fetchall()
    if len(runs) > 1 or len(qualifications) > 1:
        raise PermissionError("owner_lockout_current_qualification_ambiguous")
    if len(runs) != 1 or len(qualifications) != 1:
        raise PermissionError("owner_lockout_current_qualification_required")
    return (
        generation,
        _pack_row(_scalar_row(runs[0])),
        _pack_row(_scalar_row(qualifications[0])),
    )


def _require_reservation_ids_available_in_tx(tx: UnitOfWorkProtocol, run: OwnerLockoutRun) -> None:
    reservation = run.reservation
    if (
        tx.exec_driver_sql(
            "SELECT 1 FROM owner_lockout_runs WHERE id=? OR reserved_credential_id=? "
            "OR registration_challenge_id=? OR (installation_epoch_id=? AND household_id=? "
            "AND owner_subject_id=? AND state IN "
            "('reserved','candidate_verified','factors_consumed','replacement_committed')) LIMIT 1",
            (
                reservation.run_id,
                reservation.reserved_credential_id,
                reservation.registration_challenge_id,
                reservation.installation_epoch_id,
                reservation.household_id,
                reservation.owner_subject_id,
            ),
        ).fetchone()
        is not None
    ):
        raise PermissionError("owner_lockout_reservation_conflict")
    if (
        tx.exec_driver_sql(
            "SELECT 1 FROM webauthn_challenges WHERE id=? OR credential_id=? LIMIT 1",
            (reservation.registration_challenge_id, reservation.reserved_credential_id),
        ).fetchone()
        is not None
    ):
        raise PermissionError("owner_lockout_registration_reservation_conflict")
    if (
        tx.exec_driver_sql(
            "SELECT 1 FROM webauthn_credentials WHERE id=? LIMIT 1",
            (reservation.reserved_credential_id,),
        ).fetchone()
        is not None
    ):
        raise PermissionError("owner_lockout_replacement_credential_collision")


def _login_rows_in_tx(
    tx: UnitOfWorkProtocol,
    *,
    credential_id: str,
    challenge_id: str,
    admin_session_id: str,
    token_sha256: bytes,
) -> PackedRows:
    authority_rows = tx.exec_driver_sql(
        "SELECT * FROM webauthn_session_authorities WHERE admin_session_id=? LIMIT 2",
        (admin_session_id,),
    ).fetchall()
    proof_rows = tx.exec_driver_sql(
        "SELECT * FROM loopback_session_proofs WHERE admin_session_id=? LIMIT 2",
        (admin_session_id,),
    ).fetchall()
    if len(authority_rows) != 1 or len(proof_rows) != 1:
        raise PermissionError("owner_lockout_login_session_link_missing")
    proof = _scalar_row(proof_rows[0])
    if proof["token_sha256"] != token_sha256:
        raise PermissionError("owner_lockout_login_token_mismatch")
    if (
        tx.exec_driver_sql(
            "SELECT 1 FROM loopback_dpop_replays WHERE token_sha256=? LIMIT 1",
            (token_sha256,),
        ).fetchone()
        is not None
    ):
        raise PermissionError("owner_lockout_login_proof_already_used")
    rows = {
        "credential": _row_by_id_in_tx(tx, "webauthn_credentials", credential_id),
        "challenge": _row_by_id_in_tx(tx, "webauthn_challenges", challenge_id),
        "session": _row_by_id_in_tx(tx, "admin_sessions", admin_session_id),
        "authority": _scalar_row(authority_rows[0]),
        "proof": proof,
    }
    return tuple((name, _pack_row(row)) for name, row in sorted(rows.items()))


def _require_login_evidence_slot_in_tx(
    tx: UnitOfWorkProtocol, *, admin_session_id: str, login_challenge_id: str
) -> None:
    if (
        tx.exec_driver_sql(
            "SELECT 1 FROM owner_lockout_login_evidence "
            "WHERE admin_session_id=? OR login_challenge_id=? LIMIT 1",
            (admin_session_id, login_challenge_id),
        ).fetchone()
        is not None
    ):
        raise PermissionError("owner_lockout_login_evidence_conflict")


def _login_challenge_columns(
    challenge: WebAuthnChallengeRecord, authenticated_at: str
) -> dict[str, object]:
    # require_login established that every optional login binding is absent.
    return {
        "id": str(challenge.id),
        "purpose": "login",
        "challenge_bytes": challenge.challenge_bytes,
        "challenge_sha256": challenge.challenge_sha256,
        "public_key_options_json": challenge.public_key_options_json,
        "binding_json": None,
        "binding_hmac_key_id": None,
        "binding_hmac": None,
        "snapshot_hmac_key_id": challenge.snapshot_hmac_key_id,
        "snapshot_hmac": challenge.snapshot_hmac,
        "household_id": str(challenge.household_id),
        "subject_id": None,
        "credential_id": None,
        "prepared_mutation_id": None,
        "auth_grant_id": None,
        "admin_session_id": None,
        "idempotency_key": None,
        "access_mode": "loopback",
        "rp_id": challenge.rp_id,
        "origin": challenge.origin,
        "capability": "owner_admin",
        "owner_generation": challenge.owner_generation,
        "profile_version": challenge.profile_version,
        "session_version": None,
        "issued_at": utc_storage(challenge.issued_at),
        "expires_at": utc_storage(challenge.expires_at),
        "consumed_at": authenticated_at,
    }


def _require_login_rows(
    rows: Mapping[str, Mapping[str, object]],
    run: OwnerLockoutRun,
    *,
    credential: WebAuthnCredentialRecord,
    challenge: WebAuthnChallengeRecord,
    principal: AdminSessionPrincipal,
    token_sha256: bytes,
    proof_public_key_p256_jwk_json: bytes,
    now: datetime,
) -> None:
    candidate, replacement = run.candidate, run.replacement
    if candidate is None or replacement is None:
        raise PermissionError("owner_lockout_replacement_not_committed")
    timestamp = utc_storage(now)
    authenticated = utc_storage(principal.authenticated_at)
    canonical = candidate.canonical_record(
        run.reservation, parse_utc_storage(replacement.committed_at)
    )
    if (
        type(credential.sign_count) is not int
        or not canonical.sign_count <= credential.sign_count <= 4294967295
        or credential
        != replace(
            canonical, sign_count=credential.sign_count, last_used_at=credential.last_used_at
        )
        or (
            credential.last_used_at is not None
            and not replacement.committed_at
            <= utc_storage(credential.last_used_at)
            <= authenticated
        )
        or not run.updated_at <= authenticated <= timestamp
        or principal.household_id != UUID(run.scope.household_id)
        or principal.subject_id != UUID(run.scope.owner_subject_id)
        or principal.owner_generation != run.scope.owner_generation
        or principal.profile_version != run.scope.profile_version
        or principal.session_version != 1
        or principal.access_mode != "loopback"
        or not principal.authenticated_at <= now < principal.idle_expires_at
        or not now < principal.absolute_expires_at
    ):
        raise PermissionError("owner_lockout_login_authority_mismatch")
    count = rows["credential"]["sign_count"]
    if (
        type(count) is not int
        or not 0 <= count <= 4294967295
        or not ((count == 0 and credential.sign_count == 0) or count > credential.sign_count)
    ):
        raise PermissionError("owner_lockout_login_counter_mismatch")
    expected_credential: dict[str, object] = {
        "id": str(canonical.id),
        "household_id": str(canonical.household_id),
        "subject_id": str(canonical.subject_id),
        "capability": canonical.capability,
        "credential_id_bytes": canonical.credential_id_bytes,
        "credential_id_sha256": canonical.credential_id_sha256,
        "public_key_cose": canonical.public_key_cose,
        "user_handle": canonical.user_handle,
        "sign_count": count,
        "transports_json": json.dumps(list(canonical.transports), separators=(",", ":")),
        "rp_id": canonical.rp_id,
        "origin": canonical.origin,
        "owner_generation": canonical.owner_generation,
        "profile_version": canonical.profile_version,
        "credential_version": 1,
        "aaguid": canonical.aaguid,
        "attestation_format": canonical.attestation_format,
        "device_type": canonical.device_type,
        "backed_up": 1 if canonical.backed_up else 0,
        "created_at": utc_storage(canonical.created_at),
        "last_used_at": authenticated,
        "revoked_at": None,
    }
    if rows["credential"] != expected_credential:
        raise PermissionError("owner_lockout_login_credential_mismatch")
    if rows["challenge"] != _login_challenge_columns(challenge, authenticated):
        raise PermissionError("owner_lockout_login_consumed_challenge_mismatch")
    expected_session: dict[str, object] = {
        "id": str(principal.admin_session_id),
        "household_id": str(principal.household_id),
        "subject_id": str(principal.subject_id),
        "auth_grant_id": None,
        "owner_generation": principal.owner_generation,
        "profile_version": principal.profile_version,
        "session_version": 1,
        "access_mode": "loopback",
        "authenticated_at": authenticated,
        "idle_expires_at": utc_storage(principal.idle_expires_at),
        "absolute_expires_at": utc_storage(principal.absolute_expires_at),
        "revoked_at": None,
    }
    if rows["session"] != expected_session:
        raise PermissionError("owner_lockout_login_session_mismatch")
    if rows["authority"] != {
        "admin_session_id": str(principal.admin_session_id),
        "credential_id": str(canonical.id),
        "credential_version": 1,
        "created_at": authenticated,
    }:
        raise PermissionError("owner_lockout_login_session_authority_mismatch")
    nonce = rows["proof"]["current_nonce_sha256"]
    if type(nonce) is not bytes or len(nonce) != 32:
        raise PermissionError("owner_lockout_login_nonce_invalid")
    if rows["proof"] != {
        "token_sha256": token_sha256,
        "admin_session_id": str(principal.admin_session_id),
        "proof_public_key_p256_jwk_json": proof_public_key_p256_jwk_json,
        "current_nonce_sha256": nonce,
        "issued_at": authenticated,
        "nonce_issued_at": authenticated,
        "revoked_at": None,
    }:
        raise PermissionError("owner_lockout_login_proof_mismatch")


def _session_authority_in_tx(tx: UnitOfWorkProtocol, admin_session_id: str) -> PackedRow:
    rows = tx.exec_driver_sql(
        "SELECT * FROM webauthn_session_authorities WHERE admin_session_id=? LIMIT 2",
        (admin_session_id,),
    ).fetchall()
    if len(rows) != 1:
        raise PermissionError("owner_lockout_dpop_session_link_missing")
    row = _scalar_row(rows[0])
    if (
        set(row) != {"admin_session_id", "credential_id", "credential_version", "created_at"}
        or row["admin_session_id"] != admin_session_id
        or type(row["credential_version"]) is not int
        or row["credential_version"] < 1
    ):
        raise PermissionError("owner_lockout_dpop_session_link_invalid")
    _canonical_uuid(row["credential_id"])
    created = _text_value(row["created_at"])
    if utc_storage(parse_utc_storage(created)) != created:
        raise PermissionError("owner_lockout_dpop_session_link_invalid")
    return _pack_row(row)


def _verified_session_rows_in_tx(
    tx: UnitOfWorkProtocol,
    *,
    admin_session_id: str,
    credential_id: str,
    jti_sha256: bytes,
) -> PackedRows:
    authority = dict(_session_authority_in_tx(tx, admin_session_id))
    proofs = tx.exec_driver_sql(
        "SELECT * FROM loopback_session_proofs WHERE admin_session_id=? LIMIT 2",
        (admin_session_id,),
    ).fetchall()
    replays = tx.exec_driver_sql(
        "SELECT * FROM loopback_dpop_replays WHERE jti_sha256=? LIMIT 2",
        (jti_sha256,),
    ).fetchall()
    if len(proofs) != 1 or len(replays) != 1:
        raise PermissionError("owner_lockout_actual_dpop_transition_required")
    rows = {
        "authority": authority,
        "session": _row_by_id_in_tx(tx, "admin_sessions", admin_session_id),
        "credential": _row_by_id_in_tx(tx, "webauthn_credentials", credential_id),
        "proof": _scalar_row(proofs[0]),
        "replay": _scalar_row(replays[0]),
    }
    return tuple((name, _pack_row(row)) for name, row in sorted(rows.items()))


def _historical_login_challenge(
    row: Mapping[str, object], run: OwnerLockoutRun
) -> WebAuthnChallengeRecord:
    # This creates the original unconsumed snapshot solely for authenticating it.
    # The caller compares every actual consumed SQL column afterward.
    return WebAuthnChallengeRecord(
        id=UUID(_canonical_uuid(row["id"])),
        purpose="login",
        challenge_bytes=_bytes_value(row["challenge_bytes"]),
        challenge_sha256=_bytes_value(row["challenge_sha256"]),
        public_key_options_json=_bytes_value(row["public_key_options_json"]),
        binding_json=None,
        binding_hmac_key_id=None,
        binding_hmac=None,
        snapshot_hmac_key_id=_text_value(row["snapshot_hmac_key_id"]),
        snapshot_hmac=_bytes_value(row["snapshot_hmac"]),
        household_id=UUID(run.scope.household_id),
        subject_id=None,
        credential_id=None,
        prepared_mutation_id=None,
        auth_grant_id=None,
        admin_session_id=None,
        idempotency_key=None,
        access_mode="loopback",
        rp_id=run.reservation.rp_id,
        origin=run.reservation.origin,
        capability="owner_admin",
        owner_generation=run.scope.owner_generation,
        profile_version=run.scope.profile_version,
        session_version=None,
        issued_at=parse_utc_storage(_text_value(row["issued_at"])),
        expires_at=parse_utc_storage(_text_value(row["expires_at"])),
        consumed_at=None,
    )


def _require_verified_session_rows(
    rows: Mapping[str, Mapping[str, object]],
    run: OwnerLockoutRun,
    *,
    principal: AdminSessionPrincipal,
    verification: LoopbackDpopVerification,
    proof_public_key_p256_jwk_json: bytes,
    next_nonce_sha256: bytes,
    verified_at: datetime,
    now: datetime,
) -> None:
    replacement, candidate = run.replacement, run.candidate
    if replacement is None or candidate is None:
        raise PermissionError("owner_lockout_replacement_not_committed")
    authenticated = utc_storage(principal.authenticated_at)
    observed = utc_storage(verified_at)
    timestamp = utc_storage(now)
    if (
        principal.household_id != UUID(run.scope.household_id)
        or principal.subject_id != UUID(run.scope.owner_subject_id)
        or principal.owner_generation != run.scope.owner_generation
        or principal.profile_version != run.scope.profile_version
        or principal.session_version != 1
        or principal.access_mode != "loopback"
        or not replacement.committed_at <= authenticated <= observed <= timestamp
        or run.updated_at > observed
        or not now < principal.idle_expires_at
        or not now < principal.absolute_expires_at
    ):
        raise PermissionError("owner_lockout_dpop_authority_mismatch")
    canonical = candidate.canonical_record(
        run.reservation, parse_utc_storage(replacement.committed_at)
    )
    credential = rows["credential"]
    count, last_used = credential["sign_count"], credential["last_used_at"]
    if (
        type(count) is not int
        or not canonical.sign_count <= count <= 4294967295
        or type(last_used) is not str
        or not authenticated <= last_used <= timestamp
        or utc_storage(parse_utc_storage(last_used)) != last_used
    ):
        raise PermissionError("owner_lockout_dpop_credential_lifecycle_invalid")
    expected_credential: dict[str, object] = {
        "id": str(canonical.id),
        "household_id": str(canonical.household_id),
        "subject_id": str(canonical.subject_id),
        "capability": canonical.capability,
        "credential_id_bytes": canonical.credential_id_bytes,
        "credential_id_sha256": canonical.credential_id_sha256,
        "public_key_cose": canonical.public_key_cose,
        "user_handle": canonical.user_handle,
        "sign_count": count,
        "transports_json": json.dumps(list(canonical.transports), separators=(",", ":")),
        "rp_id": canonical.rp_id,
        "origin": canonical.origin,
        "owner_generation": canonical.owner_generation,
        "profile_version": canonical.profile_version,
        "credential_version": 1,
        "aaguid": canonical.aaguid,
        "attestation_format": canonical.attestation_format,
        "device_type": canonical.device_type,
        "backed_up": 1 if canonical.backed_up else 0,
        "created_at": utc_storage(canonical.created_at),
        "last_used_at": last_used,
        "revoked_at": None,
    }
    if credential != expected_credential:
        raise PermissionError("owner_lockout_dpop_credential_mismatch")
    if rows["session"] != {
        "id": str(principal.admin_session_id),
        "household_id": str(principal.household_id),
        "subject_id": str(principal.subject_id),
        "auth_grant_id": None,
        "owner_generation": principal.owner_generation,
        "profile_version": principal.profile_version,
        "session_version": 1,
        "access_mode": "loopback",
        "authenticated_at": authenticated,
        "idle_expires_at": utc_storage(principal.idle_expires_at),
        "absolute_expires_at": utc_storage(principal.absolute_expires_at),
        "revoked_at": None,
    }:
        raise PermissionError("owner_lockout_dpop_session_mismatch")
    if rows["authority"] != {
        "admin_session_id": str(principal.admin_session_id),
        "credential_id": replacement.replacement_credential_id,
        "credential_version": 1,
        "created_at": authenticated,
    }:
        raise PermissionError("owner_lockout_dpop_session_authority_mismatch")
    if rows["proof"] != {
        "token_sha256": verification.token_sha256,
        "admin_session_id": str(principal.admin_session_id),
        "proof_public_key_p256_jwk_json": proof_public_key_p256_jwk_json,
        "current_nonce_sha256": next_nonce_sha256,
        "issued_at": authenticated,
        "nonce_issued_at": observed,
        "revoked_at": None,
    }:
        raise PermissionError("owner_lockout_dpop_post_nonce_mismatch")
    if rows["replay"] != {
        "jti_sha256": verification.jti_sha256,
        "token_sha256": verification.token_sha256,
        "seen_at": observed,
        "expires_at": utc_storage(principal.absolute_expires_at),
    }:
        raise PermissionError("owner_lockout_dpop_replay_transition_mismatch")


class SqlOwnerLockoutRepository:
    async def find_session_run_in_uow(self, admin_session_id: UUID) -> OwnerLockoutRun | None:
        if type(admin_session_id) is not UUID or admin_session_id.int == 0:
            raise TypeError("owner_lockout_exact_session_id_required")
        authority = dict(
            await self._uow.run_sync(lambda tx: _session_authority_in_tx(tx, str(admin_session_id)))
        )
        credential_id = UUID(_canonical_uuid(authority["credential_id"]))
        run = await self.find_replacement_credential_in_uow(credential_id)
        login_row = await self._row(
            "owner_lockout_login_evidence",
            "admin_session_id",
            str(admin_session_id),
            required=False,
        )
        if run is None:
            if login_row is not None:
                raise PermissionError("owner_lockout_dpop_orphan_login_evidence")
            return None
        if run.state not in {"replacement_committed", "replacement_login_verified"}:
            raise PermissionError("owner_lockout_replacement_not_committed")
        if login_row is None:
            if run.state != "replacement_login_verified":
                raise PermissionError("owner_lockout_dpop_login_evidence_missing")
        else:
            login = parse_login_evidence_columns(login_row, run, self._authenticator)
            if login.admin_session_id != str(
                admin_session_id
            ) or login.replacement_credential_id != str(credential_id):
                raise PermissionError("owner_lockout_dpop_login_evidence_mismatch")
        return run

    async def require_verified_session_in_uow(
        self,
        run: OwnerLockoutRun,
        *,
        principal: AdminSessionPrincipal,
        verification: LoopbackDpopVerification,
        proof_public_key_p256_jwk_json: bytes,
        next_nonce_sha256: bytes,
        verified_at: datetime,
        now: datetime,
    ) -> OwnerLockoutLoginEvidenceV1 | None:
        if (
            type(run) is not OwnerLockoutRun
            or type(principal) is not AdminSessionPrincipal
            or type(verification) is not LoopbackDpopVerification
            or type(proof_public_key_p256_jwk_json) is not bytes
            or any(
                type(value) is not bytes or len(value) != 32
                for value in (
                    verification.token_sha256,
                    verification.jti_sha256,
                    next_nonce_sha256,
                )
            )
        ):
            raise TypeError("owner_lockout_exact_dpop_inputs_required")
        if any(
            type(identifier) is not UUID or identifier.int == 0
            for identifier in (
                principal.admin_session_id,
                principal.household_id,
                principal.subject_id,
            )
        ):
            raise TypeError("owner_lockout_exact_dpop_identifiers_required")
        if (
            AdminSessionPrincipal.model_validate(principal.model_dump(mode="python"), strict=True)
            != principal
        ):
            raise PermissionError("owner_lockout_dpop_principal_invalid")
        require_dpop_iat_freshness(verification.iat, now=verified_at)
        require_dpop_iat_freshness(verification.iat, now=now)
        try:
            canonical_key = canonicalize_p256_jwk_json(proof_public_key_p256_jwk_json)
        except (TypeError, ValueError) as error:
            raise PermissionError("owner_lockout_dpop_proof_key_invalid") from error
        if canonical_key != proof_public_key_p256_jwk_json:
            raise PermissionError("owner_lockout_dpop_proof_key_not_canonical")
        if await self.find_session_run_in_uow(principal.admin_session_id) != run:
            raise PermissionError("owner_lockout_dpop_run_changed")
        await self.require_committed_effects_in_uow(run)
        replacement = run.replacement
        if replacement is None:
            raise PermissionError("owner_lockout_replacement_not_committed")
        login_row = await self._row(
            "owner_lockout_login_evidence",
            "admin_session_id",
            str(principal.admin_session_id),
            required=False,
        )
        login = (
            None
            if login_row is None
            else parse_login_evidence_columns(login_row, run, self._authenticator)
        )
        challenge_row: dict[str, object] | None = None
        if login is None:
            if (
                run.state != "replacement_login_verified"
                or utc_storage(principal.authenticated_at) < run.updated_at
            ):
                raise PermissionError("owner_lockout_dpop_login_evidence_missing")
        else:
            if (
                login.admin_session_id != str(principal.admin_session_id)
                or login.authenticated_at != utc_storage(principal.authenticated_at)
                or login.session_proof_key_sha256 != hashlib.sha256(canonical_key).hexdigest()
            ):
                raise PermissionError("owner_lockout_dpop_login_evidence_mismatch")
            challenge_row = await self._authority_row(
                "webauthn_challenges", login.login_challenge_id
            )
            challenge = _historical_login_challenge(challenge_row, run)
            self._challenges.require_login(
                challenge, run, authenticated_at=principal.authenticated_at
            )
            if challenge_row != _login_challenge_columns(challenge, login.authenticated_at):
                raise PermissionError("owner_lockout_dpop_consumed_challenge_mismatch")
        read_rows = partial(
            _verified_session_rows_in_tx,
            admin_session_id=str(principal.admin_session_id),
            credential_id=replacement.replacement_credential_id,
            jti_sha256=verification.jti_sha256,
        )
        before = await self._uow.run_sync(read_rows)
        _require_verified_session_rows(
            {name: dict(items) for name, items in before},
            run,
            principal=principal,
            verification=verification,
            proof_public_key_p256_jwk_json=canonical_key,
            next_nonce_sha256=next_nonce_sha256,
            verified_at=verified_at,
            now=now,
        )
        # Reauthenticate the entire history/current epoch after awaited SQL work;
        # retain and compare actual request rows as well as evidence/challenge rows.
        await self.require_committed_effects_in_uow(run)
        if await self._uow.run_sync(read_rows) != before:
            raise PermissionError("owner_lockout_dpop_authority_changed")
        if (
            await self._row(
                "owner_lockout_login_evidence",
                "admin_session_id",
                str(principal.admin_session_id),
                required=False,
            )
            != login_row
        ):
            raise PermissionError("owner_lockout_dpop_login_evidence_changed")
        if (
            login is not None
            and await self._authority_row("webauthn_challenges", login.login_challenge_id)
            != challenge_row
        ):
            raise PermissionError("owner_lockout_dpop_login_challenge_changed")
        return login

    async def record_qualification_in_uow(
        self,
        run: OwnerLockoutRun,
        *,
        principal: AdminSessionPrincipal,
        verification: LoopbackDpopVerification,
        proof_public_key_p256_jwk_json: bytes,
        next_nonce_sha256: bytes,
        verified_at: datetime,
        audit_event_id: UUID,
        now: datetime,
    ) -> OwnerLockoutQualificationV1:
        if type(audit_event_id) is not UUID or audit_event_id.int == 0:
            raise TypeError("owner_lockout_exact_qualification_audit_id_required")
        login = await self.require_verified_session_in_uow(
            run,
            principal=principal,
            verification=verification,
            proof_public_key_p256_jwk_json=proof_public_key_p256_jwk_json,
            next_nonce_sha256=next_nonce_sha256,
            verified_at=verified_at,
            now=now,
        )
        replacement, factors = run.replacement, run.factors
        if (
            run.state != "replacement_committed"
            or run.revision != 4
            or login is None
            or replacement is None
            or factors is None
        ):
            raise PermissionError("owner_lockout_pending_qualification_required")
        old = await self._row("owner_lockout_runs", "id", str(run.run_id))
        if parse_run_columns(old, self._authenticator) != run:
            raise PermissionError("owner_lockout_run_changed")
        login_row = await self._row(
            "owner_lockout_login_evidence", "admin_session_id", login.admin_session_id
        )
        if parse_login_evidence_columns(login_row, run, self._authenticator) != login:
            raise PermissionError("owner_lockout_dpop_login_evidence_changed")
        observed = utc_storage(verified_at)
        qualification = OwnerLockoutQualificationV1.model_validate(
            {
                **run.scope.model_dump(mode="python"),
                "schema_version": "tuntun.owner-lockout.qualification.v1",
                "receipt_id": str(uuid4()),
                "run_id": str(run.run_id),
                "recovery_generation": replacement.recovery_generation_after,
                "replacement_credential_id": replacement.replacement_credential_id,
                "replacement_credential_id_sha256": replacement.replacement_credential_id_sha256,
                "replacement_public_key_sha256": replacement.replacement_public_key_sha256,
                "replacement_credential_version": replacement.replacement_credential_version,
                "rp_id": run.reservation.rp_id,
                "origin": run.reservation.origin,
                "recovery_proof_key_sha256": run.reservation.browser_proof_key_sha256,
                "login_proof_key_sha256": login.session_proof_key_sha256,
                "login_proof_jti_sha256": verification.jti_sha256.hex(),
                "login_proof_verified_at": observed,
                "binding_commitment": replacement.binding_commitment,
                "factor_evidence_commitment": self._authenticator.commitment(
                    "auth.owner-lockout.factors.v1", factors.canonical()
                ),
                "replacement_evidence_commitment": self._authenticator.commitment(
                    "auth.owner-lockout.replacement.v1", replacement.canonical()
                ),
                "retirement_receipt_id": replacement.retirement_receipt_id,
                "retirement_receipt_commitment": replacement.retirement_receipt_commitment,
                "login_challenge_id": login.login_challenge_id,
                "login_admin_session_id": login.admin_session_id,
                "login_audit_event_id": str(audit_event_id),
                "qualified_at": observed,
            },
            strict=True,
        )
        updated = OwnerLockoutRun.model_validate(
            {
                **run.model_dump(mode="python"),
                "state": "replacement_login_verified",
                "revision": 5,
                "updated_at": observed,
            },
            strict=True,
        )
        receipt_values = qualification_columns(qualification)
        receipt_values["integrity_key_id"], receipt_values["integrity_hmac"] = (
            self._authenticator.seal("auth.owner-lockout.qualification.v1", receipt_values)
        )
        if (
            parse_qualification_columns(receipt_values, login_row, updated, self._authenticator)
            != qualification
        ):
            raise PermissionError("owner_lockout_qualification_link_mismatch")
        # This is the audit agent's real-row/authenticated reader, not an ID check.
        await self._require_qualification_audit(updated, qualification, login)
        values = run_columns(updated)
        values["integrity_key_id"], values["integrity_hmac"] = self._authenticator.seal(
            "auth.owner-lockout.run.v1", values
        )
        if parse_run_columns(values, self._authenticator) != updated:
            raise PermissionError("owner_lockout_qualification_run_mismatch")
        await self._uow.run_sync(
            lambda tx: _insert_evidence_in_tx(tx, "owner_lockout_qualifications", receipt_values)
        )
        names = tuple(sorted(name for name in values if name != "id"))
        changed = await self._uow.run_sync(
            lambda tx: (
                tx.exec_driver_sql(
                    "UPDATE owner_lockout_runs SET "
                    + ",".join(f"{name}=?" for name in names)
                    + " WHERE id=? AND revision=? AND state=? "
                    + "AND integrity_key_id=? AND integrity_hmac=?",
                    tuple(values[name] for name in names)
                    + (
                        str(run.run_id),
                        4,
                        "replacement_committed",
                        old["integrity_key_id"],
                        old["integrity_hmac"],
                    ),
                ).rowcount
            )
        )
        if changed != 1:
            raise PermissionError("owner_lockout_run_concurrent_transition")
        if await self.load_in_uow(run.run_id) != updated:
            raise PermissionError("owner_lockout_qualification_run_readback_mismatch")
        stored = await self._row("owner_lockout_qualifications", "run_id", str(run.run_id))
        stored_login = await self._row(
            "owner_lockout_login_evidence", "admin_session_id", login.admin_session_id
        )
        loaded = parse_qualification_columns(stored, stored_login, updated, self._authenticator)
        if loaded != qualification or stored != receipt_values or stored_login != login_row:
            raise PermissionError("owner_lockout_qualification_readback_mismatch")
        if (
            await self.require_verified_session_in_uow(
                updated,
                principal=principal,
                verification=verification,
                proof_public_key_p256_jwk_json=proof_public_key_p256_jwk_json,
                next_nonce_sha256=next_nonce_sha256,
                verified_at=verified_at,
                now=now,
            )
            != login
        ):
            raise PermissionError("owner_lockout_qualification_authority_changed")
        return loaded

    async def require_qualification_in_uow(
        self, run: OwnerLockoutRun
    ) -> OwnerLockoutQualificationV1:
        if type(run) is not OwnerLockoutRun:
            raise TypeError("owner_lockout_exact_run_required")
        if run.state != "replacement_login_verified" or run.revision != 5:
            raise PermissionError("owner_lockout_qualification_required")
        if await self.load_in_uow(run.run_id) != run:
            raise PermissionError("owner_lockout_run_changed")
        row = await self._row("owner_lockout_qualifications", "run_id", str(run.run_id))
        self._authenticator.require("auth.owner-lockout.qualification.v1", row)
        preliminary = parse_record(OwnerLockoutQualificationV1, row["receipt_json"], 32768)
        login_row = await self._row(
            "owner_lockout_login_evidence", "admin_session_id", preliminary.login_admin_session_id
        )
        qualification = parse_qualification_columns(row, login_row, run, self._authenticator)
        login = parse_login_evidence_columns(login_row, run, self._authenticator)
        await self._require_qualification_audit(run, qualification, login)
        return qualification

    async def require_current_qualification_in_uow(
        self, scope: OwnerLockoutScope, *, now: datetime
    ) -> OwnerLockoutQualificationV1:
        if type(scope) is not OwnerLockoutScope:
            raise TypeError("owner_lockout_exact_scope_required")
        validated = OwnerLockoutScope.model_validate(scope.model_dump(mode="python"), strict=True)
        if validated != scope:
            raise PermissionError("owner_lockout_current_qualification_scope_mismatch")
        timestamp = utc_storage(now)
        read_rows = partial(_current_qualification_rows_in_tx, scope=validated)
        before = await self._uow.run_sync(read_rows)
        generation, run_items, qualification_items = before
        observed = parse_run_columns(dict(run_items), self._authenticator)
        if (
            observed.scope != validated
            or observed.state != "replacement_login_verified"
            or observed.revision != 5
            or observed.reservation.recovery_generation_after != generation
        ):
            raise PermissionError("owner_lockout_current_qualification_scope_mismatch")
        run = await self.load_in_uow(observed.run_id)
        if run != observed:
            raise PermissionError("owner_lockout_run_changed")
        if await self._row("owner_lockout_qualifications", "run_id", str(run.run_id)) != dict(
            qualification_items
        ):
            raise PermissionError("owner_lockout_current_qualification_lookup_mismatch")
        await self.require_committed_effects_in_uow(run)
        qualification = await self.require_qualification_in_uow(run)
        if qualification.qualified_at > timestamp:
            raise PermissionError("owner_lockout_qualification_clock_regressed")
        await self.require_current_scope_in_uow(run, committed=True)
        if await self._uow.run_sync(read_rows) != before:
            raise PermissionError("owner_lockout_current_qualification_changed")
        return qualification

    async def find_replacement_credential_in_uow(
        self, credential_id: UUID
    ) -> OwnerLockoutRun | None:
        if type(credential_id) is not UUID or credential_id.int == 0:
            raise TypeError("owner_lockout_exact_credential_id_required")
        row = await self._row(
            "owner_lockout_runs", "reserved_credential_id", str(credential_id), required=False
        )
        if row is None:
            return None
        observed = parse_run_columns(row, self._authenticator)
        if observed.reservation.reserved_credential_id != str(credential_id):
            raise PermissionError("owner_lockout_replacement_lookup_mismatch")
        loaded = await self.load_in_uow(observed.run_id)
        if loaded != observed:
            raise PermissionError("owner_lockout_run_changed")
        return loaded

    async def record_login_in_uow(
        self,
        run: OwnerLockoutRun,
        *,
        credential: WebAuthnCredentialRecord,
        challenge: WebAuthnChallengeRecord,
        principal: AdminSessionPrincipal,
        token_sha256: bytes,
        proof_public_key_p256_jwk_json: bytes,
        now: datetime,
    ) -> OwnerLockoutLoginEvidenceV1:
        if (
            type(run) is not OwnerLockoutRun
            or type(credential) is not WebAuthnCredentialRecord
            or type(challenge) is not WebAuthnChallengeRecord
            or type(principal) is not AdminSessionPrincipal
        ):
            raise TypeError("owner_lockout_exact_login_inputs_required")
        if (
            type(token_sha256) is not bytes
            or len(token_sha256) != 32
            or type(proof_public_key_p256_jwk_json) is not bytes
        ):
            raise TypeError("owner_lockout_exact_login_proof_inputs_required")
        if any(
            type(identifier) is not UUID or identifier.int == 0
            for identifier in (
                credential.id,
                challenge.id,
                principal.admin_session_id,
                principal.household_id,
                principal.subject_id,
            )
        ):
            raise TypeError("owner_lockout_exact_login_identifiers_required")
        if (
            AdminSessionPrincipal.model_validate(principal.model_dump(mode="python"), strict=True)
            != principal
        ):
            raise PermissionError("owner_lockout_login_principal_invalid")
        try:
            canonical_key = canonicalize_p256_jwk_json(proof_public_key_p256_jwk_json)
        except (TypeError, ValueError) as error:
            raise PermissionError("owner_lockout_login_proof_key_invalid") from error
        if canonical_key != proof_public_key_p256_jwk_json:
            raise PermissionError("owner_lockout_login_proof_key_not_canonical")
        timestamp = utc_storage(now)
        authenticated = utc_storage(principal.authenticated_at)
        replacement = run.replacement
        if (
            run.state != "replacement_committed"
            or run.revision != 4
            or run.candidate is None
            or run.binding is None
            or run.factors is None
            or replacement is None
            or run.closed_at is not None
            or run.close_reason is not None
        ):
            raise PermissionError("owner_lockout_login_pending_replacement_required")
        if (
            str(credential.id) != replacement.replacement_credential_id
            or not run.updated_at <= authenticated <= timestamp
        ):
            raise PermissionError("owner_lockout_login_run_link_mismatch")
        if await self.load_in_uow(run.run_id) != run:
            raise PermissionError("owner_lockout_run_changed")
        # Includes current scope/after-epoch, immutable retirement history,
        # replacement public material and original replacement audit.
        # Historical mode permits this genuine new session and counter movement.
        await self.require_committed_effects_in_uow(run)
        self._challenges.require_login(challenge, run, authenticated_at=principal.authenticated_at)
        read_rows = partial(
            _login_rows_in_tx,
            credential_id=str(credential.id),
            challenge_id=str(challenge.id),
            admin_session_id=str(principal.admin_session_id),
            token_sha256=token_sha256,
        )
        before = await self._uow.run_sync(read_rows)
        rows = {name: dict(items) for name, items in before}
        _require_login_rows(
            rows,
            run,
            credential=credential,
            challenge=challenge,
            principal=principal,
            token_sha256=token_sha256,
            proof_public_key_p256_jwk_json=canonical_key,
            now=now,
        )
        evidence = OwnerLockoutLoginEvidenceV1.model_validate(
            {
                "schema_version": "tuntun.owner-lockout.login-evidence.v1",
                "run_id": str(run.run_id),
                "admin_session_id": rows["session"]["id"],
                "login_challenge_id": rows["challenge"]["id"],
                "replacement_credential_id": rows["credential"]["id"],
                "replacement_credential_id_sha256": _bytes_value(
                    rows["credential"]["credential_id_sha256"]
                ).hex(),
                "replacement_credential_version": rows["credential"]["credential_version"],
                "recovery_generation": replacement.recovery_generation_after,
                "session_proof_key_sha256": hashlib.sha256(
                    _bytes_value(rows["proof"]["proof_public_key_p256_jwk_json"])
                ).hexdigest(),
                "run_replacement_evidence_commitment": self._authenticator.commitment(
                    "auth.owner-lockout.replacement.v1", replacement.canonical()
                ),
                "authenticated_at": rows["session"]["authenticated_at"],
            },
            strict=True,
        )
        values = login_evidence_columns(evidence)
        values["integrity_key_id"], values["integrity_hmac"] = self._authenticator.seal(
            "auth.owner-lockout.login-evidence.v1", values
        )
        if parse_login_evidence_columns(values, run, self._authenticator) != evidence:
            raise PermissionError("owner_lockout_login_evidence_link_mismatch")
        await self._uow.run_sync(
            partial(
                _require_login_evidence_slot_in_tx,
                admin_session_id=evidence.admin_session_id,
                login_challenge_id=evidence.login_challenge_id,
            )
        )
        await self._uow.run_sync(
            lambda tx: _insert_evidence_in_tx(tx, "owner_lockout_login_evidence", values)
        )
        stored = await self._row(
            "owner_lockout_login_evidence", "admin_session_id", evidence.admin_session_id
        )
        loaded = parse_login_evidence_columns(stored, run, self._authenticator)
        if loaded != evidence or stored != values:
            raise PermissionError("owner_lockout_login_evidence_readback_mismatch")
        # The insertion must neither alter its authenticated run/retirement chain
        # nor mutate any of the actual login facts from which it was derived.
        await self.require_committed_effects_in_uow(run)
        after = await self._uow.run_sync(read_rows)
        if after != before:
            raise PermissionError("owner_lockout_login_authority_changed")
        _require_login_rows(
            {name: dict(items) for name, items in after},
            run,
            credential=credential,
            challenge=challenge,
            principal=principal,
            token_sha256=token_sha256,
            proof_public_key_p256_jwk_json=canonical_key,
            now=now,
        )
        if await self.load_in_uow(run.run_id) != run:
            raise PermissionError("owner_lockout_run_changed")
        return loaded

    def __init__(
        self,
        uow: OwnerLockoutUnitOfWork,
        authenticator: OwnerLockoutRecordAuthenticator,
        challenges: OwnerLockoutChallengeVerifier,
        factors: OwnerLockoutFactorVerifier,
    ) -> None:
        if type(authenticator) is not OwnerLockoutRecordAuthenticator:
            raise TypeError("owner_lockout_exact_authenticator_required")
        if type(challenges) is not OwnerLockoutChallengeVerifier:
            raise TypeError("owner_lockout_exact_challenge_verifier_required")
        if type(factors) is not OwnerLockoutFactorVerifier:
            raise TypeError("owner_lockout_exact_factor_verifier_required")
        self._uow, self._authenticator, self._challenges = uow, authenticator, challenges
        self._factors = factors

    async def require_reservation_scope_in_uow(self, scope: OwnerLockoutScope) -> int:
        if type(scope) is not OwnerLockoutScope:
            raise TypeError("owner_lockout_exact_scope_required")
        observed = await self._uow.run_sync(
            lambda tx: current_owner_projection_in_tx(
                tx, scope.household_id, scope.owner_subject_id
            )
        )
        if observed != (
            scope.owner_generation,
            scope.profile_version,
            scope.subject_authority_generation,
        ):
            raise PermissionError("owner_lockout_current_scope_changed")
        epoch = await self._uow.run_sync(
            lambda tx: tuple(
                tx.exec_driver_sql(
                    "SELECT owner_admin_recovery_generation FROM owner_admin_recovery_epochs "
                    "WHERE household_id=? AND owner_subject_id=? LIMIT 2",
                    (scope.household_id, scope.owner_subject_id),
                )
                .scalars()
                .all()
            )
        )
        if len(epoch) != 1 or type(epoch[0]) is not int or epoch[0] < 1:
            raise PermissionError("owner_lockout_epoch_invalid")
        if epoch[0] >= MAX_GENERATION:
            raise PermissionError("owner_lockout_recovery_generation_overflow")
        return epoch[0]

    async def find_reservation_request_in_uow(
        self,
        *,
        installation_epoch_id: UUID,
        idempotency_key: UUID,
    ) -> OwnerLockoutRun | None:
        if any(
            type(value) is not UUID or value.int == 0
            for value in (installation_epoch_id, idempotency_key)
        ):
            raise TypeError("owner_lockout_exact_request_identifiers_required")
        rows = await self._uow.run_sync(
            partial(
                _reservation_requests_in_tx,
                installation_epoch_id=str(installation_epoch_id),
                idempotency_key=str(idempotency_key),
            )
        )
        if len(rows) > 1:
            raise PermissionError("owner_lockout_reservation_request_ambiguous")
        if not rows:
            return None
        observed = parse_run_columns(dict(rows[0]), self._authenticator)
        if observed.scope.installation_epoch_id != str(
            installation_epoch_id
        ) or observed.reservation.idempotency_key != str(idempotency_key):
            raise PermissionError("owner_lockout_reservation_request_mismatch")
        loaded = await self.load_in_uow(observed.run_id)
        if loaded != observed:
            raise PermissionError("owner_lockout_reservation_changed")
        return loaded

    async def require_reservation_bundle_in_uow(
        self, run: OwnerLockoutRun, *, now: datetime
    ) -> WebAuthnChallengeRecord:
        if type(run) is not OwnerLockoutRun or run.state not in {
            "reserved",
            "candidate_verified",
            "factors_consumed",
        }:
            raise PermissionError("owner_lockout_live_reservation_required")
        if await self.load_in_uow(run.run_id) != run:
            raise PermissionError("owner_lockout_reservation_changed")
        await self.require_current_scope_in_uow(run, committed=False)
        timestamp = utc_storage(now)
        if not run.updated_at <= timestamp < run.reservation.expires_at:
            raise PermissionError("owner_lockout_original_deadline_elapsed")
        challenge = await self._uow.webauthn_challenges.find_open_by_id_in_uow(
            "owner_recovery", UUID(run.reservation.registration_challenge_id), now=now
        )
        if run.state == "reserved":
            self._challenges.require_reserved(challenge, run, self._authenticator, now=now)
        else:
            # Existing readers retain candidate collisions, exact prepare/final
            # binding equality and, for factors, actual producer/audit linkage.
            expected = (
                await self.require_factors_and_challenge_in_uow(run, now=now)
                if run.state == "factors_consumed"
                else await self._require_candidate_and_challenge_in_uow(run, now=now)
            )
            if expected != challenge:
                raise PermissionError("owner_lockout_challenge_readback_mismatch")
        return challenge

    async def insert_reserved_in_uow(
        self,
        run: OwnerLockoutRun,
        snapshot: RetirementSnapshot,
        challenge: WebAuthnChallengeRecord,
        *,
        now: datetime,
    ) -> OwnerLockoutRun:
        if (
            type(run) is not OwnerLockoutRun
            or type(snapshot) is not RetirementSnapshot
            or type(challenge) is not WebAuthnChallengeRecord
        ):
            raise TypeError("owner_lockout_exact_reservation_bundle_required")
        # Round-trip the complete run through its authenticated strict parser;
        # caller-created/model_copy instances are not a validation shortcut.
        values = run_columns(run)
        values["integrity_key_id"], values["integrity_hmac"] = self._authenticator.seal(
            "auth.owner-lockout.run.v1", values
        )
        validated = parse_run_columns(values, self._authenticator)
        if validated != run:
            raise PermissionError("owner_lockout_reservation_projection_mismatch")
        self._challenges.require_reserved(challenge, validated, self._authenticator, now=now)
        reservation = validated.reservation
        existing = await self.find_reservation_request_in_uow(
            installation_epoch_id=UUID(reservation.installation_epoch_id),
            idempotency_key=UUID(reservation.idempotency_key),
        )
        if existing is not None:
            # Replay belongs to the caller's authenticated lookup branch, not
            # this insertion primitive; no new key/scope bypass is possible.
            raise PermissionError("owner_lockout_reservation_request_exists")
        generation = await self.require_reservation_scope_in_uow(validated.scope)
        if generation != validated.recovery_generation_before:
            raise PermissionError("owner_lockout_recovery_generation_changed")
        await self._uow.run_sync(lambda tx: _require_reservation_ids_available_in_tx(tx, validated))
        await self._uow.run_sync(
            lambda tx: _require_webauthn_challenge_slot(
                tx, household_id=UUID(reservation.household_id), now=now
            )
        )
        # This is deliberately before any INSERT. The new canonical challenge
        # must not become one of the run's frozen prior-authority members.
        fresh = await self.snapshot_prior_owner_authority_in_uow(
            validated.scope,
            run_id=validated.run_id,
            recovery_generation=validated.recovery_generation_before,
        )
        if fresh != snapshot:
            raise PermissionError("owner_lockout_prior_authority_changed")
        snapshot_values = {
            "run_id": str(validated.run_id),
            "members_json": fresh.canonical(),
            "member_count": len(fresh.members),
        }
        snapshot_values["integrity_key_id"], snapshot_values["integrity_hmac"] = (
            self._authenticator.seal("auth.owner-lockout.retirement-snapshot.v1", snapshot_values)
        )
        if parse_snapshot_columns(snapshot_values, validated, self._authenticator) != fresh:
            raise PermissionError("owner_lockout_snapshot_link_mismatch")
        # The worker return is a detached data record, not a canonical record
        # instance. Authenticate the actual by-ID SQL readback below instead.
        await self._uow.webauthn_challenges.insert_in_uow(challenge)
        await self._uow.run_sync(
            lambda tx: _insert_evidence_in_tx(tx, "owner_lockout_runs", values)
        )
        await self._uow.run_sync(
            lambda tx: _insert_evidence_in_tx(
                tx, "owner_lockout_retirement_snapshots", snapshot_values
            )
        )
        loaded = await self.load_in_uow(validated.run_id)
        if loaded != validated or await self._snapshot(loaded) != fresh:
            raise PermissionError("owner_lockout_reservation_readback_mismatch")
        canonical = await self.require_reservation_bundle_in_uow(loaded, now=now)
        if canonical != challenge:
            raise PermissionError("owner_lockout_challenge_readback_mismatch")
        return loaded

    @overload
    async def _row(
        self, table: str, key: str, value: str, *, required: Literal[True] = True
    ) -> dict[str, object]: ...

    @overload
    async def _row(
        self, table: str, key: str, value: str, *, required: Literal[False]
    ) -> dict[str, object] | None: ...

    async def _row(
        self, table: str, key: str, value: str, *, required: bool = True
    ) -> dict[str, object] | None:
        packed = await self._uow.run_sync(lambda tx: _evidence_row_in_tx(tx, table, key, value))
        if packed is None:
            if required:
                raise PermissionError("owner_lockout_evidence_missing")
            return None
        return dict(packed)

    async def _authority_row(self, kind: str, locator: str) -> dict[str, object]:
        value = bytes.fromhex(locator) if kind == "loopback_session_proofs" else locator
        packed = await self._uow.run_sync(lambda tx: _pack_row(_row_by_id_in_tx(tx, kind, value)))
        return dict(packed)

    async def _snapshot(self, run: OwnerLockoutRun) -> RetirementSnapshot:
        row = await self._row("owner_lockout_retirement_snapshots", "run_id", str(run.run_id))
        return parse_snapshot_columns(row, run, self._authenticator)

    async def load_in_uow(self, run_id: UUID) -> OwnerLockoutRun:
        if type(run_id) is not UUID or run_id.int == 0:
            raise TypeError("owner_lockout_exact_run_id_required")
        row = await self._row("owner_lockout_runs", "id", str(run_id))
        run = parse_run_columns(row, self._authenticator)
        snapshot = await self._snapshot(run)
        receipt_row = await self._row(
            "owner_lockout_retirement_receipts", "run_id", str(run_id), required=False
        )
        if run.replacement is None:
            if receipt_row is not None:
                raise PermissionError("owner_lockout_receipt_without_replacement")
        else:
            if receipt_row is None:
                raise PermissionError("owner_lockout_retirement_receipt_missing")
            parse_receipt_columns(
                receipt_row,
                run,
                snapshot,
                self._authenticator,
                allowed_run_owned_locators=await self._run_owned_locators(run),
            )
        qualified_row = await self._row(
            "owner_lockout_qualifications", "run_id", str(run_id), required=False
        )
        if run.state == "replacement_login_verified":
            if qualified_row is None:
                raise PermissionError("owner_lockout_qualification_missing")
            self._authenticator.require("auth.owner-lockout.qualification.v1", qualified_row)
            qualified = parse_record(
                OwnerLockoutQualificationV1, qualified_row["receipt_json"], 32768
            )
            login_row = await self._row(
                "owner_lockout_login_evidence", "admin_session_id", qualified.login_admin_session_id
            )
            qualification = parse_qualification_columns(
                qualified_row, login_row, run, self._authenticator
            )
            login = parse_login_evidence_columns(login_row, run, self._authenticator)
            await self._require_qualification_audit(run, qualification, login)
        elif qualified_row is not None:
            raise PermissionError("owner_lockout_qualification_state_mismatch")
        return run

    async def _run_owned_locators(self, run: OwnerLockoutRun) -> frozenset[tuple[str, str]]:
        factors = run.factors
        if factors is None or run.binding is None:
            return frozenset({("webauthn_challenges", run.reservation.registration_challenge_id)})
        pin = await self._authority_row("authentication_grants", factors.pin_grant_id)
        binding = self._challenges.require_binding(
            pin["binding_json"],
            pin["binding_hmac_key_id"],
            pin["binding_hmac"],
        )
        if (
            binding != run.binding
            or pin["assurance"] != "pin_verified"
            or pin["assurance_source"] != "pin"
        ):
            raise PermissionError("owner_lockout_pin_artifact_binding_mismatch")
        _exact_scope(pin, run.scope)
        pin_challenge = _canonical_uuid(pin["challenge_id"])
        return frozenset(
            {
                ("webauthn_challenges", run.reservation.registration_challenge_id),
                ("authentication_grants", factors.pin_grant_id),
                ("authentication_challenges", pin_challenge),
                ("local_presence_receipts", factors.presence_receipt_id),
                ("authentication_challenges", factors.recovery_challenge_id),
                ("authentication_grants", factors.recovery_grant_id),
            }
        )

    async def _factor_rows(self, run: OwnerLockoutRun) -> dict[str, dict[str, object]]:
        if run.factors is None or run.candidate is None:
            raise PermissionError("owner_lockout_factors_required")
        factors = run.factors
        pin = await self._authority_row("authentication_grants", factors.pin_grant_id)
        rows = {"pin": pin}
        for name, kind, locator in (
            ("pin_challenge", "authentication_challenges", _canonical_uuid(pin["challenge_id"])),
            ("pin_credential", "auth_credentials", factors.pin_credential_id),
            ("code", "auth_credentials", factors.recovery_code_credential_id),
            ("presence", "local_presence_receipts", factors.presence_receipt_id),
            ("recovery", "authentication_grants", factors.recovery_grant_id),
            ("recovery_challenge", "authentication_challenges", factors.recovery_challenge_id),
        ):
            rows[name] = await self._authority_row(kind, locator)
        for name, event in (
            ("code_audit", factors.code_consumed_audit_event_id),
            ("grant_audit", factors.grant_issued_audit_event_id),
        ):
            rows[name] = dict(await self._uow.run_sync(partial(_audit_row_in_tx, event_id=event)))
        self._factors.require_rows(run, rows)
        # Actual producer linkage, not merely an identifier inside run JSON.
        for name in ("pin", "pin_challenge", "presence", "recovery", "recovery_challenge"):
            issued = rows[name]["issued_at"]
            if (
                type(issued) is not str
                or not run.candidate.verified_at <= issued <= factors.consumed_at
            ):
                raise PermissionError("owner_lockout_run_artifact_time_mismatch")
        return rows

    async def _require_candidate_prior_authority_in_uow(
        self, run: OwnerLockoutRun
    ) -> RetirementSnapshot:
        if (
            type(run) is not OwnerLockoutRun
            or run.state not in {"reserved", "candidate_verified"}
            or run.factors is not None
            or run.replacement is not None
        ):
            raise PermissionError("owner_lockout_candidate_phase_required")
        snapshot = await self._snapshot(run)
        owned = ("webauthn_challenges", run.reservation.registration_challenge_id)
        frozen = {(member.kind, member.locator): member for member in snapshot.members}
        if owned in frozen:
            raise PermissionError("owner_lockout_run_artifact_collision")
        packed = await self._uow.run_sync(lambda tx: _select_prior_in_tx(tx, run.scope))
        live = {}
        for kind, items in packed:
            member = _member_from_row(kind, dict(items), self._authenticator)
            live[(member.kind, member.locator)] = member
        if owned not in live:
            raise PermissionError("owner_lockout_run_artifact_missing")
        if {key: member for key, member in live.items() if key != owned} != frozen:
            raise PermissionError("owner_lockout_prior_authority_changed")
        if await self._preserved(run.scope) != snapshot.preserved_owner_state_commitment:
            raise PermissionError("owner_lockout_preserved_authority_changed")
        return snapshot

    async def stage_candidate_in_uow(
        self,
        observed_run: OwnerLockoutRun,
        staged_run: OwnerLockoutRun,
        *,
        now: datetime,
    ) -> OwnerLockoutRun:
        if type(observed_run) is not OwnerLockoutRun or type(staged_run) is not OwnerLockoutRun:
            raise TypeError("owner_lockout_exact_candidate_transition_required")
        timestamp = utc_storage(now)
        old = await self._row("owner_lockout_runs", "id", str(observed_run.run_id))
        current = parse_run_columns(old, self._authenticator)
        if current != observed_run:
            raise PermissionError("owner_lockout_run_changed")
        if (
            current.state != "reserved"
            or current.revision != 1
            or current.updated_at != current.reservation.created_at
            or any(
                value is not None
                for value in (
                    current.candidate,
                    current.binding,
                    current.factors,
                    current.replacement,
                    current.closed_at,
                    current.close_reason,
                )
            )
        ):
            raise PermissionError("owner_lockout_reserved_run_required")
        if not current.updated_at <= timestamp < current.reservation.expires_at:
            raise PermissionError("owner_lockout_original_deadline_elapsed")

        # This reloads the actual complete reserved bundle, authenticates its
        # snapshot and canonical by-ID challenge, and requires the before-epoch.
        challenge = await self.require_reservation_bundle_in_uow(current, now=now)

        # Reparse canonical serialized fields rather than trusting an exact-class
        # model_construct/model_copy value or a caller's claim of validation.
        values = run_columns(staged_run)
        values["integrity_key_id"], values["integrity_hmac"] = self._authenticator.seal(
            "auth.owner-lockout.run.v1", values
        )
        staged = parse_run_columns(values, self._authenticator)
        if staged != staged_run:
            raise PermissionError("owner_lockout_candidate_projection_mismatch")
        candidate = staged.candidate
        if (
            staged.reservation != current.reservation
            or staged.state != "candidate_verified"
            or staged.revision != 2
            or candidate is None
            or staged.binding is None
            or staged.factors is not None
            or staged.replacement is not None
            or staged.closed_at is not None
            or staged.close_reason is not None
            or staged.updated_at != timestamp
            or candidate.verified_at != timestamp
            or candidate.expires_at != current.reservation.expires_at
        ):
            raise PermissionError("owner_lockout_candidate_transition_invalid")

        # Existing candidate checker retains the exact prepare/final binding
        # equality and canonical UUID/hash/credential-bytes/COSE collision check.
        # It only reads; it neither requires persistence of staged nor consumes.
        candidate_challenge = await self._require_candidate_and_challenge_in_uow(staged, now=now)
        if candidate_challenge != challenge:
            raise PermissionError("owner_lockout_challenge_readback_mismatch")
        snapshot = await self._require_candidate_prior_authority_in_uow(current)

        # Only these seven columns may differ. The HMAC covers all run columns,
        # including the unchanged reservation/scope/deadline/empty factor fields.
        names = (
            "candidate_json",
            "binding_json",
            "state",
            "revision",
            "updated_at",
            "integrity_key_id",
            "integrity_hmac",
        )
        for name in values:
            if name not in names and (
                type(values[name]) is not type(old[name]) or values[name] != old[name]
            ):
                raise PermissionError("owner_lockout_candidate_immutable_column_changed")
        changed = await self._uow.run_sync(
            lambda tx: (
                tx.exec_driver_sql(
                    "UPDATE owner_lockout_runs SET candidate_json=?,binding_json=?,state=?,"
                    "revision=?,updated_at=?,integrity_key_id=?,integrity_hmac=? "
                    "WHERE id=? AND state='reserved' AND revision=1 "
                    "AND integrity_key_id=? AND integrity_hmac=?",
                    tuple(values[name] for name in names)
                    + (
                        str(current.run_id),
                        old["integrity_key_id"],
                        old["integrity_hmac"],
                    ),
                ).rowcount
            )
        )
        if changed != 1:
            raise PermissionError("owner_lockout_run_concurrent_transition")

        # SQL readback, not a transition object returned through run_sync. Scalar
        # packed rows are copied across the worker; parsing occurs here.
        loaded = await self.load_in_uow(current.run_id)
        readback = await self._row("owner_lockout_runs", "id", str(current.run_id))
        if loaded != staged or readback != values:
            raise PermissionError("owner_lockout_candidate_readback_mismatch")
        canonical = await self.require_reservation_bundle_in_uow(loaded, now=now)
        if canonical != challenge:
            raise PermissionError("owner_lockout_challenge_readback_mismatch")
        if await self._require_candidate_prior_authority_in_uow(loaded) != snapshot:
            raise PermissionError("owner_lockout_snapshot_link_mismatch")
        return loaded

    async def _require_candidate_and_challenge_in_uow(
        self,
        run: OwnerLockoutRun,
        *,
        now: datetime,
    ) -> WebAuthnChallengeRecord:
        candidate = run.candidate
        if candidate is None or run.binding is None:
            raise PermissionError("owner_lockout_candidate_required")
        challenge = await self._uow.webauthn_challenges.find_open_by_challenge_hash_in_uow(
            "owner_recovery",
            bytes.fromhex(candidate.registration_challenge_sha256),
            now=now,
        )
        self._challenges.require_pending(challenge, run, self._authenticator, now=now)
        collisions = await self._uow.run_sync(
            lambda tx: tuple(
                tuple(row)
                for row in tx.exec_driver_sql(
                    "SELECT id FROM webauthn_credentials WHERE id=? OR credential_id_sha256=? "
                    "OR credential_id_bytes=? OR public_key_cose=? LIMIT 2",
                    (
                        run.reservation.reserved_credential_id,
                        bytes.fromhex(candidate.credential_id_sha256),
                        base64.b64decode(candidate.credential_id_bytes_b64),
                        base64.b64decode(candidate.public_key_cose_b64),
                    ),
                ).fetchall()
            )
        )
        if collisions:
            raise PermissionError("owner_lockout_replacement_credential_collision")
        return challenge

    async def require_factors_and_challenge_in_uow(
        self,
        run: OwnerLockoutRun,
        *,
        now: datetime,
    ) -> WebAuthnChallengeRecord:
        require_pending_finish_time(run, now)
        rows = await self._factor_rows(run)
        if (
            rows["pin"]["revoked_at"] is not None
            or rows["recovery"]["revoked_at"] is not None
            or rows["recovery"]["consumed_at"] is not None
        ):
            raise PermissionError("owner_lockout_factor_authority_retired")
        return await self._require_candidate_and_challenge_in_uow(run, now=now)

    async def require_factor_target_in_uow(
        self,
        run_id: UUID,
        binding: ActionBinding,
        *,
        now: datetime,
    ) -> OwnerLockoutRun:
        if type(binding) is not ActionBinding:
            raise TypeError("owner_lockout_exact_factor_binding_required")
        timestamp = utc_storage(now)
        run = await self.load_in_uow(run_id)
        candidate = run.candidate
        if (
            run.state != "candidate_verified"
            or run.revision != 2
            or candidate is None
            or run.binding is None
            or run.factors is not None
            or run.replacement is not None
            or run.closed_at is not None
            or run.close_reason is not None
        ):
            raise PermissionError("owner_lockout_factor_target_required")
        if run.binding != binding:
            raise PermissionError("owner_lockout_factor_binding_mismatch")
        if (
            not run.reservation.created_at <= timestamp < run.reservation.expires_at
            or not candidate.verified_at <= timestamp < candidate.expires_at
            or timestamp < run.updated_at
        ):
            raise PermissionError("owner_lockout_original_deadline_elapsed")
        await self.require_current_scope_in_uow(run, committed=False)
        await self._require_candidate_and_challenge_in_uow(run, now=now)
        return run

    async def record_factors_in_uow(
        self,
        run: OwnerLockoutRun,
        *,
        pin_grant_id: UUID,
        presence_receipt_id: UUID,
        recovery_grant_id: UUID,
        code_consumed_audit_event_id: UUID,
        grant_issued_audit_event_id: UUID,
        consumed_at: datetime,
        now: datetime,
    ) -> OwnerLockoutRun:
        if type(run) is not OwnerLockoutRun or run.binding is None:
            raise TypeError("owner_lockout_exact_factor_run_required")
        identifiers = (
            pin_grant_id,
            presence_receipt_id,
            recovery_grant_id,
            code_consumed_audit_event_id,
            grant_issued_audit_event_id,
        )
        if any(type(value) is not UUID or value.int == 0 for value in identifiers):
            raise TypeError("owner_lockout_exact_factor_identifiers_required")
        consumed_timestamp = utc_storage(consumed_at)
        timestamp = utc_storage(now)
        if not run.updated_at <= consumed_timestamp <= timestamp:
            raise PermissionError("owner_lockout_factor_time_invalid")

        current = await self.require_factor_target_in_uow(run.run_id, run.binding, now=now)
        if current != run:
            raise PermissionError("owner_lockout_run_changed")
        old = await self._row("owner_lockout_runs", "id", str(run.run_id))
        if parse_run_columns(old, self._authenticator) != run:
            raise PermissionError("owner_lockout_run_changed")

        pin = await self._authority_row("authentication_grants", str(pin_grant_id))
        pin_challenge = await self._authority_row(
            "authentication_challenges", _canonical_uuid(pin["challenge_id"])
        )
        pin_credential = await self._authority_row(
            "auth_credentials", _canonical_uuid(pin_challenge["credential_id"])
        )
        presence = await self._authority_row("local_presence_receipts", str(presence_receipt_id))
        recovery = await self._authority_row("authentication_grants", str(recovery_grant_id))
        recovery_challenge = await self._authority_row(
            "authentication_challenges", _canonical_uuid(recovery["challenge_id"])
        )
        code = await self._authority_row(
            "auth_credentials", _canonical_uuid(recovery_challenge["credential_id"])
        )

        evidence = OwnerLockoutFactorEvidenceV1.model_validate(
            {
                "schema_version": "tuntun.owner-lockout.factors.v1",
                "run_id": str(run.run_id),
                "binding_commitment": self._authenticator.commitment(
                    "auth.owner-lockout.binding.v1", canonical_bytes(run.binding)
                ),
                "pin_grant_id": str(pin_grant_id),
                "pin_credential_id": _canonical_uuid(pin_credential["id"]),
                "pin_credential_version": pin_credential["version"],
                "presence_receipt_id": str(presence_receipt_id),
                "recovery_code_credential_id": _canonical_uuid(code["id"]),
                "recovery_code_credential_version": code["version"],
                "recovery_challenge_id": _canonical_uuid(recovery_challenge["id"]),
                "recovery_grant_id": str(recovery_grant_id),
                "code_consumed_audit_event_id": str(code_consumed_audit_event_id),
                "grant_issued_audit_event_id": str(grant_issued_audit_event_id),
                "consumed_at": consumed_timestamp,
                "recovery_grant_expires_at": recovery["expires_at"],
            },
            strict=True,
        )
        updated = OwnerLockoutRun.model_validate(
            {
                **run.model_dump(mode="python"),
                "factors": evidence,
                "state": "factors_consumed",
                "revision": 3,
                "updated_at": timestamp,
            },
            strict=True,
        )
        values = run_columns(updated)
        values["integrity_key_id"], values["integrity_hmac"] = self._authenticator.seal(
            "auth.owner-lockout.run.v1", values
        )
        # Authenticate the complete new phase, projection and binding links.
        parse_run_columns(values, self._authenticator)

        # This independently verifies the actual factors/audit rows, challenge,
        # exact six run-owned artifacts, frozen prior set and preserved state.
        # It does not retire anything or advance the recovery generation.
        await self.require_exact_prior_authority_in_uow(updated, now=now)

        # The source rows have now passed the strict durable factor verifier.
        # Do not record a factor completion already expired at this observation.
        if any(not timestamp < _text_value(row["expires_at"]) for row in (pin, presence, recovery)):
            raise PermissionError("owner_lockout_factor_deadline_elapsed")

        names = tuple(sorted(name for name in values if name != "id"))
        changed = await self._uow.run_sync(
            lambda tx: (
                tx.exec_driver_sql(
                    "UPDATE owner_lockout_runs SET "
                    + ",".join(f"{name}=?" for name in names)
                    + (
                        " WHERE id=? AND revision=? AND state=? "
                        "AND integrity_key_id=? AND integrity_hmac=?"
                    ),
                    tuple(values[name] for name in names)
                    + (
                        str(run.run_id),
                        run.revision,
                        run.state,
                        old["integrity_key_id"],
                        old["integrity_hmac"],
                    ),
                ).rowcount
            )
        )
        if changed != 1:
            raise PermissionError("owner_lockout_run_concurrent_transition")
        return updated

    async def _preserved(
        self, scope: OwnerLockoutScope, *, factors: OwnerLockoutFactorEvidenceV1 | None = None
    ) -> str:
        packed = await self._uow.run_sync(lambda tx: _preserved_rows_in_tx(tx, scope))
        return _preserved_commitment(packed, self._authenticator, consumed_code=factors)

    async def snapshot_prior_owner_authority_in_uow(
        self,
        scope: OwnerLockoutScope,
        *,
        run_id: UUID,
        recovery_generation: int,
    ) -> RetirementSnapshot:
        if type(scope) is not OwnerLockoutScope or type(run_id) is not UUID or run_id.int == 0:
            raise TypeError("owner_lockout_snapshot_scope_required")
        if type(recovery_generation) is not int or not 1 <= recovery_generation < MAX_GENERATION:
            raise PermissionError("owner_lockout_recovery_generation_overflow")
        observed = await self._uow.run_sync(
            lambda tx: current_owner_projection_in_tx(
                tx,
                scope.household_id,
                scope.owner_subject_id,
            )
        )
        if observed != (
            scope.owner_generation,
            scope.profile_version,
            scope.subject_authority_generation,
        ):
            raise PermissionError("owner_lockout_current_scope_changed")
        epoch = await self._uow.run_sync(
            lambda tx: tuple(
                tx.exec_driver_sql(
                    "SELECT owner_admin_recovery_generation FROM owner_admin_recovery_epochs "
                    "WHERE household_id=? AND owner_subject_id=? LIMIT 2",
                    (scope.household_id, scope.owner_subject_id),
                )
                .scalars()
                .all()
            )
        )
        if len(epoch) != 1 or type(epoch[0]) is not int or epoch[0] != recovery_generation:
            raise PermissionError("owner_lockout_recovery_generation_changed")
        packed = await self._uow.run_sync(lambda tx: _select_prior_in_tx(tx, scope))
        # The complete selector has already checked scope and row links. An
        # over-count set cannot reserve the six run-owned artifacts, so reject
        # before building thousands of commitments. The full check below still
        # enforces receipt-byte capacity for every count that can be admitted.
        if len(packed) + 6 > 4096:
            raise PermissionError("owner_lockout_retirement_capacity_exceeded")
        members = tuple(
            sorted(
                (
                    _member_from_row(kind, dict(items), self._authenticator)
                    for kind, items in packed
                ),
                key=lambda member: (member.kind, member.locator),
            )
        )
        snapshot = RetirementSnapshot(
            schema_version="tuntun.owner-lockout.retirement-snapshot.v1",
            run_id=str(run_id),
            scope=scope,
            recovery_generation=recovery_generation,
            members=members,
            preserved_owner_state_commitment=await self._preserved(scope),
        )
        require_retirement_capacity(snapshot)
        return snapshot

    async def require_exact_prior_authority_in_uow(
        self,
        run: OwnerLockoutRun,
        *,
        now: datetime,
    ) -> RetirementSelection:
        # Repeat actual producer checks rather than trusting call order.
        await self.require_factors_and_challenge_in_uow(run, now=now)
        snapshot = await self._snapshot(run)
        owned = await self._run_owned_locators(run)
        frozen: dict[tuple[str, str], RetirementMember] = {
            (member.kind, member.locator): member for member in snapshot.members
        }
        if len(owned) != 6 or owned & frozen.keys():
            raise PermissionError("owner_lockout_run_artifact_collision")
        packed = await self._uow.run_sync(lambda tx: _select_prior_in_tx(tx, run.scope))
        live = {}
        for kind, items in packed:
            member = _member_from_row(kind, dict(items), self._authenticator)
            live[(kind, member.locator)] = member
        observed_prior = {key: member for key, member in live.items() if key not in owned}
        if observed_prior != frozen:
            raise PermissionError("owner_lockout_prior_authority_changed")
        if (
            await self._preserved(run.scope, factors=run.factors)
            != snapshot.preserved_owner_state_commitment
        ):
            raise PermissionError("owner_lockout_preserved_authority_changed")
        effective = dict(frozen)
        for kind, locator in sorted(owned):
            row = await self._authority_row(kind, locator)
            await self._uow.run_sync(
                partial(_require_member_links_in_tx, kind=kind, row=row, scope=run.scope)
            )
            effective[(kind, locator)] = _member_from_row(kind, row, self._authenticator)
        return RetirementSelection(
            snapshot=snapshot, before=tuple(effective[key] for key in sorted(effective))
        )

    async def retire_prior_owner_authority_in_uow(
        self,
        run: OwnerLockoutRun,
        selection: RetirementSelection,
        *,
        now: datetime,
        recovery_consumed_at: datetime,
    ) -> RetirementReceipt:
        require_pending_finish_time(run, now, consumed_at=recovery_consumed_at)
        if run.factors is None:
            raise PermissionError("owner_lockout_factors_required")
        snapshot = await self._snapshot(run)
        if type(selection) is not RetirementSelection or selection.snapshot != snapshot:
            raise PermissionError("owner_lockout_retirement_selection_mismatch")
        owned = await self._run_owned_locators(run)
        frozen = {(item.kind, item.locator) for item in snapshot.members}
        effective = {(item.kind, item.locator) for item in selection.before}
        if len(owned) != 6 or frozen & owned or effective != frozen | owned:
            raise PermissionError("owner_lockout_retirement_selection_mismatch")
        timestamp, grant_consumed = utc_storage(now), utc_storage(recovery_consumed_at)
        after = []
        for before in selection.before:
            row = await self._authority_row(before.kind, before.locator)
            compared = dict(row)
            if (before.kind, before.locator) == (
                "webauthn_challenges",
                run.reservation.registration_challenge_id,
            ):
                if row["consumed_at"] != timestamp:
                    raise PermissionError("owner_lockout_challenge_consumption_mismatch")
                compared["consumed_at"] = None
            if (before.kind, before.locator) == (
                "authentication_grants",
                run.factors.recovery_grant_id,
            ):
                if row["consumed_at"] != grant_consumed:
                    raise PermissionError("owner_lockout_grant_consumption_mismatch")
                compared["consumed_at"] = None
            if _member_from_row(before.kind, compared, self._authenticator) != before:
                raise PermissionError("owner_lockout_retirement_member_changed")
            updates = _retirement_updates(before.kind, row, timestamp)
            packed = await self._uow.run_sync(
                partial(_replace_member_in_tx, kind=before.kind, original=row, updates=updates)
            )
            actual = dict(packed)
            if actual != {**row, **updates}:
                raise PermissionError("owner_lockout_retirement_effect_mismatch")
            after.append(_member_from_row(before.kind, actual, self._authenticator))
        if (
            await self._preserved(run.scope, factors=run.factors)
            != snapshot.preserved_owner_state_commitment
        ):
            raise PermissionError("owner_lockout_preserved_authority_changed")
        receipt = RetirementReceipt(
            schema_version="tuntun.owner-lockout.retirement-receipt.v1",
            receipt_id=str(uuid4()),
            run_id=str(run.run_id),
            snapshot_commitment=run.reservation.retirement_intent.snapshot_commitment,
            recovery_generation_before=run.reservation.recovery_generation_before,
            recovery_generation_after=run.reservation.recovery_generation_after,
            retired_at=timestamp,
            before=selection.before,
            after=tuple(after),
            consumed_recovery_grant_id=run.factors.recovery_grant_id,
            consumed_recovery_challenge_id=run.reservation.registration_challenge_id,
            preserved_owner_state_commitment=snapshot.preserved_owner_state_commitment,
        )
        parse_record(RetirementReceipt, receipt.canonical(), 1048576)
        values = {
            "id": receipt.receipt_id,
            "run_id": receipt.run_id,
            "retired_at": receipt.retired_at,
            "receipt_json": receipt.canonical(),
        }
        values["integrity_key_id"], values["integrity_hmac"] = self._authenticator.seal(
            "auth.owner-lockout.retirement-receipt.v1",
            values,
        )
        await self._uow.run_sync(
            lambda tx: _insert_evidence_in_tx(tx, "owner_lockout_retirement_receipts", values)
        )
        return receipt

    async def require_current_scope_in_uow(self, run: OwnerLockoutRun, *, committed: bool) -> None:
        expected = (
            run.scope.owner_generation,
            run.scope.profile_version,
            run.scope.subject_authority_generation,
        )
        observed = await self._uow.run_sync(
            lambda tx: current_owner_projection_in_tx(
                tx,
                run.scope.household_id,
                run.scope.owner_subject_id,
            )
        )
        if observed != expected:
            raise PermissionError("owner_lockout_current_scope_changed")
        epoch = await self._uow.run_sync(
            lambda tx: tuple(
                tx.exec_driver_sql(
                    "SELECT owner_admin_recovery_generation FROM owner_admin_recovery_epochs "
                    "WHERE household_id=? AND owner_subject_id=? LIMIT 2",
                    (run.scope.household_id, run.scope.owner_subject_id),
                )
                .scalars()
                .all()
            )
        )
        required = (
            run.reservation.recovery_generation_after
            if committed
            else run.reservation.recovery_generation_before
        )
        if len(epoch) != 1 or type(epoch[0]) is not int or epoch[0] != required:
            raise PermissionError("owner_lockout_recovery_generation_changed")
        if not committed and required >= MAX_GENERATION:
            raise PermissionError("owner_lockout_recovery_generation_overflow")

    async def advance_recovery_generation_in_uow(
        self, scope: OwnerLockoutScope, *, expected: int
    ) -> None:
        if type(expected) is not int or not 1 <= expected < MAX_GENERATION:
            raise PermissionError("owner_lockout_recovery_generation_overflow")
        changed = await self._uow.run_sync(
            lambda tx: (
                tx.exec_driver_sql(
                    "UPDATE owner_admin_recovery_epochs SET owner_admin_recovery_generation=? "
                    "WHERE household_id=? AND owner_subject_id=? AND "
                    "owner_admin_recovery_generation=?",
                    (expected + 1, scope.household_id, scope.owner_subject_id, expected),
                ).rowcount
            )
        )
        if changed != 1:
            raise PermissionError("owner_lockout_recovery_generation_changed")

    async def require_no_inflight_owner_claims_in_uow(self, scope: OwnerLockoutScope) -> None:
        packed = await self._uow.run_sync(
            lambda tx: tuple(
                tuple(row)
                for row in tx.exec_driver_sql(
                    "SELECT c.proposal_id,p.household_id,p.subject_id,g.household_id,g.subject_id "
                    "FROM action_execution_claims c LEFT JOIN action_proposals p ON "
                    "p.id=c.proposal_id "
                    "LEFT JOIN authentication_grants g ON g.id=c.grant_id "
                    "WHERE p.subject_id=? OR g.subject_id=? ORDER BY c.id LIMIT 4097",
                    (scope.owner_subject_id, scope.owner_subject_id),
                ).fetchall()
            )
        )
        if len(packed) > 4096:
            raise PermissionError("owner_lockout_claim_limit_exceeded")
        for proposal_id, ph, ps, gh, gs in packed:
            if (ph, ps, gh, gs) != (scope.household_id, scope.owner_subject_id) * 2:
                raise PermissionError("owner_lockout_claim_cross_scope")
            claim = await self._uow.action_execution_claims.get_by_proposal(
                UUID(_canonical_uuid(proposal_id))
            )
            if claim is None or claim.proposal_id != UUID(proposal_id):
                raise PermissionError("owner_lockout_claim_missing")
            if claim.state in {"sent", "ambiguous"}:
                raise PermissionError("owner_lockout_external_effect_unresolved")
            if claim.state not in {
                "pending",
                "succeeded",
                "cancelled_subject_revoked",
                "settled_subject_revoked",
            }:
                raise PermissionError("owner_lockout_claim_state_invalid")

    async def record_replacement_in_uow(
        self,
        run: OwnerLockoutRun,
        receipt: RetirementReceipt,
        audit_event_id: UUID,
        *,
        now: datetime,
    ) -> OwnerLockoutRunView:
        if run.state != "factors_consumed" or run.candidate is None or run.binding is None:
            raise PermissionError("owner_lockout_factors_required")
        old = await self._row("owner_lockout_runs", "id", str(run.run_id))
        authenticated_old = parse_run_columns(old, self._authenticator)
        if authenticated_old != run:
            raise PermissionError("owner_lockout_run_changed")
        timestamp = utc_storage(now)
        evidence = OwnerLockoutReplacementEvidenceV1(
            schema_version="tuntun.owner-lockout.replacement.v1",
            run_id=str(run.run_id),
            binding_commitment=self._authenticator.commitment(
                "auth.owner-lockout.binding.v1", canonical_bytes(run.binding)
            ),
            replacement_credential_id=run.reservation.reserved_credential_id,
            replacement_credential_id_sha256=run.candidate.credential_id_sha256,
            replacement_public_key_sha256=run.candidate.public_key_sha256,
            replacement_credential_version=1,
            recovery_generation_after=run.reservation.recovery_generation_after,
            retirement_receipt_id=receipt.receipt_id,
            retirement_receipt_commitment=self._authenticator.commitment(
                "auth.owner-lockout.retirement-receipt.v1", receipt.canonical()
            ),
            replacement_audit_event_id=str(audit_event_id),
            enrollment_closure_id=run.scope.enrollment_closure_id,
            committed_at=timestamp,
        )
        updated = OwnerLockoutRun.model_validate(
            {
                **run.model_dump(mode="python"),
                "replacement": evidence,
                "state": "replacement_committed",
                "revision": run.revision + 1,
                "updated_at": timestamp,
            },
            strict=True,
        )
        values = run_columns(updated)
        values["integrity_key_id"], values["integrity_hmac"] = self._authenticator.seal(
            "auth.owner-lockout.run.v1", values
        )
        # Validate complete new row shape/linkage before issuing its CAS.
        parse_run_columns(values, self._authenticator)
        names = tuple(sorted(name for name in values if name != "id"))
        changed = await self._uow.run_sync(
            lambda tx: (
                tx.exec_driver_sql(
                    "UPDATE owner_lockout_runs SET "
                    + ",".join(f"{name}=?" for name in names)
                    + (
                        " WHERE id=? AND revision=? AND state=? "
                        "AND integrity_key_id=? AND integrity_hmac=?"
                    ),
                    tuple(values[name] for name in names)
                    + (
                        str(run.run_id),
                        run.revision,
                        run.state,
                        old["integrity_key_id"],
                        old["integrity_hmac"],
                    ),
                ).rowcount
            )
        )
        if changed != 1:
            raise PermissionError("owner_lockout_run_concurrent_transition")
        return run_view(updated)

    async def _require_replacement_credential(
        self, run: OwnerLockoutRun, *, immediate: bool
    ) -> None:
        if run.candidate is None or run.replacement is None:
            raise PermissionError("owner_lockout_replacement_not_committed")
        candidate = run.candidate.canonical_record(
            run.reservation, parse_utc_storage(run.replacement.committed_at)
        )
        expected = {
            "id": str(candidate.id),
            "household_id": str(candidate.household_id),
            "subject_id": str(candidate.subject_id),
            "capability": candidate.capability,
            "credential_id_bytes": candidate.credential_id_bytes,
            "credential_id_sha256": candidate.credential_id_sha256,
            "public_key_cose": candidate.public_key_cose,
            "user_handle": candidate.user_handle,
            "sign_count": candidate.sign_count,
            "transports_json": json.dumps(list(candidate.transports), separators=(",", ":")),
            "rp_id": candidate.rp_id,
            "origin": candidate.origin,
            "owner_generation": candidate.owner_generation,
            "profile_version": candidate.profile_version,
            "credential_version": 1,
            "aaguid": candidate.aaguid,
            "attestation_format": candidate.attestation_format,
            "device_type": candidate.device_type,
            "backed_up": 1 if candidate.backed_up else 0,
            "created_at": utc_storage(candidate.created_at),
            "last_used_at": None,
            "revoked_at": None,
        }
        row = await self._authority_row("webauthn_credentials", str(candidate.id))
        _member_from_row(
            "webauthn_credentials", row, self._authenticator
        )  # stored type/time checks
        if immediate:
            matching = row == expected
        else:
            # Historical success survives ordinary later login/counter movement
            # and a genuine later revocation; immutable public material cannot change.
            lifecycle = {"sign_count", "last_used_at", "revoked_at", "credential_version"}
            matching = (
                set(row) == set(expected)
                and all(
                    row[key] == value for key, value in expected.items() if key not in lifecycle
                )
                and type(row["sign_count"]) is int
                and candidate.sign_count <= row["sign_count"] <= 4294967295
                and (
                    row["last_used_at"] is None
                    or _text_value(row["last_used_at"]) >= run.replacement.committed_at
                )
                and (
                    (row["revoked_at"] is None and row["credential_version"] == 1)
                    or (
                        type(row["revoked_at"]) is str
                        and row["revoked_at"] >= run.replacement.committed_at
                        and row["credential_version"] == 2
                    )
                )
            )
        if not matching:
            raise PermissionError("owner_lockout_replacement_credential_effect_mismatch")

    async def _require_completed_history(
        self,
        run: OwnerLockoutRun,
        expected: RetirementMember,
        row: Mapping[str, object],
    ) -> None:
        if expected.kind not in {"prepared_mutations", "action_proposals"}:
            raise PermissionError("owner_lockout_retirement_effect_changed")
        if run.replacement is None:
            raise PermissionError("owner_lockout_replacement_not_committed")
        normalized = dict(row)
        proposal: Mapping[str, object]
        if row["authority_retired_at"] != run.replacement.committed_at:
            raise PermissionError("owner_lockout_retirement_marker_changed")
        if expected.kind == "prepared_mutations":
            if expected.lifecycle != "external_pending" or row["state"] != "executed":
                raise PermissionError("owner_lockout_prepared_history_transition_invalid")
            proposal = await self._authority_row(
                "action_proposals", _canonical_uuid(row["proposal_id"])
            )
            receipt_id = _canonical_uuid(row["receipt_id"])
            normalized.update(state="external_pending", receipt_id=None, executed_at=None)
        else:
            if expected.lifecycle != "pending" or row["status"] != "executed":
                raise PermissionError("owner_lockout_proposal_history_transition_invalid")
            proposal, receipt_id = row, _canonical_uuid(row["execution_receipt_id"])
            normalized.update(status="pending", execution_receipt_id=None)
        if _member_from_row(expected.kind, normalized, self._authenticator) != expected:
            raise PermissionError("owner_lockout_immutable_history_changed")
        _exact_scope(proposal, run.scope)
        proposal_id = UUID(_canonical_uuid(proposal["id"]))
        receipt = await self._uow.action_receipts.get_by_proposal(proposal_id)
        receipt = ActionReceiptValidator().require_exact(
            receipt,
            proposal_id=proposal_id,
            household_id=UUID(run.scope.household_id),
            action_name=_text_value(proposal["action_name"]),
            resource_scope=_text_value(proposal["resource_scope"]),
            resource_id=None
            if proposal["resource_id"] is None
            else UUID(_canonical_uuid(proposal["resource_id"])),
            idempotency_key=UUID(_canonical_uuid(proposal["idempotency_key"])),
        )
        if (
            str(receipt.receipt_id) != receipt_id
            or utc_storage(receipt.occurred_at) > run.replacement.committed_at
        ):
            raise PermissionError("owner_lockout_history_receipt_mismatch")
        claim = await self._uow.action_execution_claims.get_by_proposal(proposal_id)
        if expected.kind == "prepared_mutations":
            if (
                claim is None
                or claim.state != "succeeded"
                or claim.receipt_id != receipt.receipt_id
                or str(claim.claim_id) != row["claim_id"]
                or str(claim.grant_id) != row["grant_id"]
                or claim.provider_name != row["provider_name"]
                or claim.finished_at is None
                or utc_storage(claim.finished_at) > run.replacement.committed_at
                or row["executed_at"] != utc_storage(receipt.occurred_at)
            ):
                raise PermissionError("owner_lockout_history_claim_mismatch")
        elif claim is not None and (
            claim.state != "succeeded"
            or claim.receipt_id != receipt.receipt_id
            or claim.finished_at is None
            or utc_storage(claim.finished_at) > run.replacement.committed_at
        ):
            raise PermissionError("owner_lockout_history_claim_mismatch")

    async def _require_qualification_audit(
        self,
        run: OwnerLockoutRun,
        qualification: OwnerLockoutQualificationV1,
        login: OwnerLockoutLoginEvidenceV1,
    ) -> None:
        # The caller has authenticated the complete SQL projections and all
        # run/qualification/login links with parse_qualification_columns.
        expected = qualification_audit_draft(
            run,
            login,
            login_proof_jti_sha256=bytes.fromhex(qualification.login_proof_jti_sha256),
            verified_at=parse_utc_storage(qualification.login_proof_verified_at),
            event_id=UUID(qualification.login_audit_event_id),
            commit_payload=partial(
                commit_private,
                self._factors.audit_root,
                self._factors.audit_key_id,
            ),
        )
        row = dict(
            await self._uow.run_sync(lambda tx: _audit_row_in_tx(tx, str(expected.event_id)))
        )
        self._factors.require_audit(row, expected)

    async def _require_replacement_audit(
        self, run: OwnerLockoutRun, receipt: RetirementReceipt
    ) -> None:
        if run.replacement is None:
            raise PermissionError("owner_lockout_replacement_not_committed")
        body = canonical_mapping_bytes(
            {
                "schema_version": "tuntun.owner-lockout.replacement-audit.v1",
                "run_id": str(run.run_id),
                "receipt_id": receipt.receipt_id,
                "candidate_id": run.reservation.reserved_credential_id,
                "generation_before": run.reservation.recovery_generation_before,
                "generation_after": run.reservation.recovery_generation_after,
                "retired_member_count": len(receipt.before),
            }
        )
        expected = AuditDraft(
            event_id=UUID(run.replacement.replacement_audit_event_id),
            occurred_at=parse_utc_storage(run.replacement.committed_at),
            actor_pseudonym=f"subject:{run.scope.owner_subject_id}",
            action_code="auth.owner_lockout.replacement_committed",
            outcome="allow",
            reason_code="owner_lockout_recovery",
            correlation_id=run.run_id,
            payload_commitment=commit_private(
                self._factors.audit_root,
                self._factors.audit_key_id,
                "auth.owner-lockout.audit.v1",
                body,
            ),
        )
        row = dict(
            await self._uow.run_sync(lambda tx: _audit_row_in_tx(tx, str(expected.event_id)))
        )
        self._factors.require_audit(row, expected)

    async def _require_effects(
        self, run: OwnerLockoutRun, *, immediate: bool
    ) -> OwnerLockoutRunView:
        if (
            run.state not in {"replacement_committed", "replacement_login_verified"}
            or run.replacement is None
        ):
            raise PermissionError("owner_lockout_replacement_not_committed")
        if await self.load_in_uow(run.run_id) != run:
            raise PermissionError("owner_lockout_run_changed")
        await self.require_current_scope_in_uow(run, committed=True)
        snapshot = await self._snapshot(run)
        receipt = parse_receipt_columns(
            await self._row("owner_lockout_retirement_receipts", "run_id", str(run.run_id)),
            run,
            snapshot,
            self._authenticator,
            allowed_run_owned_locators=await self._run_owned_locators(run),
        )
        for expected in receipt.after:
            row = await self._authority_row(expected.kind, expected.locator)
            await self._uow.run_sync(
                partial(_require_member_links_in_tx, kind=expected.kind, row=row, scope=run.scope)
            )
            observed = _member_from_row(expected.kind, row, self._authenticator)
            if observed != expected:
                if immediate:
                    raise PermissionError("owner_lockout_immediate_retirement_effect_mismatch")
                await self._require_completed_history(run, expected, row)
        await self._require_replacement_credential(run, immediate=immediate)
        ownership = dict(await self._uow.run_sync(lambda tx: _pack_row(ownership_row_in_tx(tx))))
        if (
            ownership["state"],
            ownership["closure_id"],
            ownership["household_id"],
            ownership["subject_id"],
        ) != (
            "closed_enrolled",
            run.scope.enrollment_closure_id,
            run.scope.household_id,
            run.scope.owner_subject_id,
        ):
            raise PermissionError("owner_lockout_original_closure_changed")
        intent = OwnershipIntent.model_validate_json(
            _text_value(ownership["scope_json"]), strict=True
        )
        derived = scope_from_authenticated_installation(
            intent,
            enrollment_closure_id=_text_value(ownership["closure_id"]),
            household_id=run.scope.household_id,
            owner_subject_id=run.scope.owner_subject_id,
            owner_generation=run.scope.owner_generation,
            profile_version=run.scope.profile_version,
            subject_authority_generation=run.scope.subject_authority_generation,
            execution_provenance=run.scope.execution_provenance,
        )
        if derived != run.scope:
            raise PermissionError("owner_lockout_original_scope_changed")
        await self._require_replacement_audit(run, receipt)
        if immediate:
            await self._factor_rows(run)
            if (
                await self._preserved(run.scope, factors=run.factors)
                != snapshot.preserved_owner_state_commitment
            ):
                raise PermissionError("owner_lockout_preserved_authority_changed")
            remaining = await self._uow.run_sync(lambda tx: _select_prior_in_tx(tx, run.scope))
            keys = tuple(
                (kind, _member_from_row(kind, dict(items), self._authenticator).locator)
                for kind, items in remaining
            )
            if keys != (("webauthn_credentials", run.reservation.reserved_credential_id),):
                raise PermissionError("owner_lockout_old_authority_remains_live")
        return run_view(run)

    async def require_immediate_postconditions_in_uow(self, run: OwnerLockoutRun) -> None:
        await self._require_effects(run, immediate=True)

    async def require_committed_effects_in_uow(self, run: OwnerLockoutRun) -> OwnerLockoutRunView:
        return await self._require_effects(run, immediate=False)
