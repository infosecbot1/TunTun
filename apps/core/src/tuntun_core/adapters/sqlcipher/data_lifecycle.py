from __future__ import annotations

import asyncio
from collections.abc import Mapping
from datetime import timedelta
from typing import Protocol, cast
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from sqlalchemy import Engine
from tuntun_contracts.memory import MemoryReadContext, MemoryRecord
from tuntun_contracts.policy import AuthContext
from tuntun_contracts.ports import ClockPort
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.domain.profile import Profile
from tuntun_core.services.data_lifecycle.deletion import (
    BackupReconciliationResult,
    DeletionJobState,
    ManagedBackupReconciliationPending,
    PostDeletionBackup,
    ProfileDeletionCommand,
    ProfileDeletionJob,
)
from tuntun_core.services.data_lifecycle.export import MemoryExportAuthorization
from tuntun_core.services.identity.subject_revocation import SubjectAuthorityRevocationCascade
from tuntun_core.services.memory.local import LocalMemoryQueryService
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

_PROFILE_DELETION_OPERATION = "profile.delete"
_PROFILE_DELETION_JOB_NAMESPACE = uuid5(
    NAMESPACE_URL,
    "https://tuntun.local/profile-deletion/job/v1",
)
_PROFILE_DELETION_TOMBSTONE_NAMESPACE = uuid5(
    NAMESPACE_URL,
    "https://tuntun.local/profile-deletion/tombstone/v1",
)
_PROFILE_DELETION_BACKUP_NAMESPACE = uuid5(
    NAMESPACE_URL,
    "https://tuntun.local/profile-deletion/post-backup/v1",
)
_PROFILE_DELETION_TIMER_CANCEL_NAMESPACE = uuid5(
    NAMESPACE_URL,
    "https://tuntun.local/profile-deletion/timer-cancel/v1",
)
_DELETION_JOB_TTL = timedelta(days=30)
_DeletionJobSnapshot = tuple[str, str, DeletionJobState]


class _RowMappingSource(Protocol):
    @property
    def _mapping(self) -> Mapping[str, object]: ...


def _row_to_dict(row: object | None) -> dict[str, object] | None:
    if row is None:
        return None
    return dict(cast(_RowMappingSource, row)._mapping)


def _uuid_field(value: object, reason: str) -> UUID:
    if type(value) is not str or len(value) != 36:
        raise ValueError(reason)
    try:
        return UUID(value)
    except ValueError:
        raise ValueError(reason) from None


def _int_field(value: object, reason: str) -> int:
    if type(value) is not int:
        raise ValueError(reason)
    return value


def _optional_uuid_text(value: object) -> str | None:
    if value is None:
        return None
    return str(_uuid_field(value, "profile row corrupt"))


def _deletion_job_scope(profile_id: UUID) -> str:
    return f"profile:{profile_id}"


def _profile_from_deletion_scope(scope: object) -> UUID:
    if type(scope) is not str or not scope.startswith("profile:"):
        raise ValueError("profile deletion job scope corrupt")
    return _uuid_field(scope.removeprefix("profile:"), "profile deletion job scope corrupt")


def _profile_deletion_job_id(profile_id: UUID, idempotency_key: UUID) -> UUID:
    return uuid5(_PROFILE_DELETION_JOB_NAMESPACE, f"{profile_id}:{idempotency_key}")


def _profile_deletion_tombstone_id(profile_id: UUID, idempotency_key: UUID) -> UUID:
    return uuid5(_PROFILE_DELETION_TOMBSTONE_NAMESPACE, f"{profile_id}:{idempotency_key}")


def _post_deletion_backup_id(job_id: UUID, profile_id: UUID) -> UUID:
    return uuid5(_PROFILE_DELETION_BACKUP_NAMESPACE, f"{job_id}:{profile_id}")


def _timer_cancel_idempotency_key(profile_id: UUID, idempotency_key: UUID) -> UUID:
    return uuid5(_PROFILE_DELETION_TIMER_CANCEL_NAMESPACE, f"{profile_id}:{idempotency_key}")


def _state_field(value: object) -> DeletionJobState:
    if value in {"open", "backup_reconciliation_pending", "complete"}:
        return cast(DeletionJobState, value)
    raise ValueError("profile deletion job state corrupt")


def _table_exists(tx: UnitOfWorkProtocol, table_name: str) -> bool:
    row = tx.exec_driver_sql(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,),
    ).fetchone()
    return row is not None


def _mark_deletion_job_tombstone_pending(
    tx: UnitOfWorkProtocol,
    *,
    profile_id: UUID,
    idempotency_key: UUID,
    now_text: str,
) -> None:
    updated = tx.exec_driver_sql(
        "UPDATE idempotency_receipts SET state=?,last_seen_at=? "
        "WHERE operation=? AND scope=? AND idempotency_key=? "
        "AND state IN ('open','backup_reconciliation_pending')",
        (
            "backup_reconciliation_pending",
            now_text,
            _PROFILE_DELETION_OPERATION,
            _deletion_job_scope(profile_id),
            str(idempotency_key),
        ),
    )
    if updated.rowcount != 1:
        raise PermissionError("profile_deletion_job_state_invalid")


def _close_profile_deletion_inventories(
    tx: UnitOfWorkProtocol,
    *,
    household_id: UUID,
    profile_id: UUID,
    actor_id: UUID,
    proposal_id: UUID,
    idempotency_key: UUID,
    now_text: str,
) -> None:
    tx.exec_driver_sql(
        "UPDATE sessions SET speaker_subject_id=NULL,last_activity_at=? "
        "WHERE speaker_subject_id=? AND closed_at IS NULL",
        (now_text, str(profile_id)),
    )
    if _table_exists(tx, "current_owner_authority"):
        tx.exec_driver_sql(
            "DELETE FROM current_owner_authority WHERE household_id=? AND subject_id=?",
            (str(household_id), str(profile_id)),
        )
    if _table_exists(tx, "consent_receipts"):
        tx.exec_driver_sql(
            "UPDATE consent_receipts SET expires_at=CASE "
            "WHEN expires_at IS NULL OR expires_at>? THEN ? ELSE expires_at END "
            "WHERE household_id=? AND subject_id=?",
            (now_text, now_text, str(household_id), str(profile_id)),
        )
    if _table_exists(tx, "enrollment_sessions"):
        tx.exec_driver_sql(
            "UPDATE enrollment_sessions SET state='cancelled',closed_at=? "
            "WHERE subject_id=? AND closed_at IS NULL "
            "AND state IN ('requested','capturing','calibrating')",
            (now_text, str(profile_id)),
        )
    if _table_exists(tx, "biometric_templates"):
        tx.exec_driver_sql(
            "UPDATE biometric_templates SET revoked_at=?,"
            "expires_at=CASE WHEN expires_at IS NULL OR expires_at>? THEN ? ELSE expires_at END "
            "WHERE subject_id=? AND revoked_at IS NULL",
            (now_text, now_text, now_text, str(profile_id)),
        )
    if _table_exists(tx, "runtime_settings"):
        tx.exec_driver_sql(
            "DELETE FROM runtime_settings WHERE key GLOB 'route.authorization.*' "
            "AND json_type(value_json,'$.route.subject_id')='text' "
            "AND json_extract(value_json,'$.route.subject_id')=?",
            (str(profile_id),),
        )
    if _table_exists(tx, "auth_credentials"):
        tx.exec_driver_sql(
            "UPDATE auth_credentials SET active=0,revoked_at=? "
            "WHERE household_id=? AND subject_id=? AND revoked_at IS NULL",
            (now_text, str(household_id), str(profile_id)),
        )
    if _table_exists(tx, "authentication_challenges"):
        tx.exec_driver_sql(
            "UPDATE authentication_challenges SET state='expired',verified_at=? "
            "WHERE household_id=? AND subject_id=? AND state='open'",
            (now_text, str(household_id), str(profile_id)),
        )
    if _table_exists(tx, "authentication_grants"):
        tx.exec_driver_sql(
            "UPDATE authentication_grants SET consumed_at=? "
            "WHERE household_id=? AND subject_id=? AND consumed_at IS NULL",
            (now_text, str(household_id), str(profile_id)),
        )
    if _table_exists(tx, "admin_sessions"):
        tx.exec_driver_sql(
            "UPDATE admin_sessions SET revoked_at=? "
            "WHERE household_id=? AND subject_id=? AND revoked_at IS NULL",
            (now_text, str(household_id), str(profile_id)),
        )
    if _table_exists(tx, "action_proposals"):
        tx.exec_driver_sql(
            "UPDATE action_proposals SET status='expired' "
            "WHERE household_id=? AND subject_id=? AND status='pending'",
            (str(household_id), str(profile_id)),
        )
    if _table_exists(tx, "memory_records"):
        tx.exec_driver_sql(
            "UPDATE memory_records SET deleted_at=?,deleted_by_subject_id=?,"
            "deleted_proposal_id=?,updated_at=? "
            "WHERE household_id=? AND subject_id=? AND deleted_at IS NULL",
            (
                now_text,
                str(actor_id),
                str(proposal_id),
                now_text,
                str(household_id),
                str(profile_id),
            ),
        )
    if _table_exists(tx, "memory_proposals"):
        tx.exec_driver_sql(
            "UPDATE memory_proposals SET status='expired',decided_at=?,"
            "decided_by_subject_id=?,decision_grant_id=NULL "
            "WHERE household_id=? AND subject_id=? AND status='pending'",
            (now_text, str(actor_id), str(household_id), str(profile_id)),
        )
    if _table_exists(tx, "timers"):
        tx.exec_driver_sql(
            "UPDATE timers SET state='cancelled',version=version+1,terminal_at=?,"
            "cancel_idempotency_key=? "
            "WHERE household_id=? AND subject_id=? AND state='scheduled'",
            (
                now_text,
                str(_timer_cancel_idempotency_key(profile_id, idempotency_key)),
                str(household_id),
                str(profile_id),
            ),
        )


def _open_action_claim_ids_for_profile(
    tx: UnitOfWorkProtocol,
    *,
    household_id: UUID,
    profile_id: UUID,
) -> tuple[UUID, ...]:
    if not _table_exists(tx, "action_execution_claims") or not _table_exists(
        tx,
        "action_proposals",
    ):
        return ()
    rows = tx.exec_driver_sql(
        "SELECT claims.id FROM action_execution_claims AS claims "
        "JOIN action_proposals AS proposals ON proposals.id=claims.proposal_id "
        "WHERE proposals.household_id=? AND proposals.subject_id=? "
        "AND claims.state IN ('pending','sent','ambiguous') "
        "ORDER BY claims.created_at,claims.id",
        (str(household_id), str(profile_id)),
    ).fetchall()
    return tuple(
        _uuid_field(
            cast(_RowMappingSource, row)._mapping["id"],
            "action execution claim id corrupt",
        )
        for row in rows
    )


def _job_from_parts(
    *,
    profile_id: UUID,
    idempotency_key: UUID,
    state: DeletionJobState,
) -> ProfileDeletionJob:
    job_id = _profile_deletion_job_id(profile_id, idempotency_key)
    tombstone_receipt_id = (
        _profile_deletion_tombstone_id(profile_id, idempotency_key)
        if state in {"backup_reconciliation_pending", "complete"}
        else None
    )
    post_deletion_backup_id = (
        _post_deletion_backup_id(job_id, profile_id) if state == "complete" else None
    )
    return ProfileDeletionJob(
        job_id=job_id,
        profile_id=profile_id,
        idempotency_key=idempotency_key,
        state=state,
        tombstone_receipt_id=tombstone_receipt_id,
        post_deletion_backup_id=post_deletion_backup_id,
    )


def _job_snapshot_from_parts(
    *,
    profile_id: UUID,
    idempotency_key: UUID,
    state: DeletionJobState,
) -> _DeletionJobSnapshot:
    return (_deletion_job_scope(profile_id), str(idempotency_key), state)


def _job_snapshot_from_row(row: Mapping[str, object]) -> _DeletionJobSnapshot:
    scope = row["scope"]
    idempotency_key = row["idempotency_key"]
    if type(scope) is not str or type(idempotency_key) is not str:
        raise ValueError("profile deletion job row corrupt")
    return (scope, idempotency_key, _state_field(row["state"]))


def _job_from_snapshot(snapshot: _DeletionJobSnapshot) -> ProfileDeletionJob:
    scope, idempotency_key, state = snapshot
    return _job_from_parts(
        profile_id=_profile_from_deletion_scope(scope),
        idempotency_key=_uuid_field(idempotency_key, "profile deletion idempotency corrupt"),
        state=state,
    )


def _job_from_row(row: Mapping[str, object]) -> ProfileDeletionJob:
    return _job_from_snapshot(_job_snapshot_from_row(row))


def _find_deletion_job_snapshot_by_id(
    tx: UnitOfWorkProtocol,
    job_id: UUID,
) -> _DeletionJobSnapshot:
    rows = tx.exec_driver_sql(
        "SELECT scope,idempotency_key,state FROM idempotency_receipts "
        "WHERE operation=? ORDER BY first_seen_at,id",
        (_PROFILE_DELETION_OPERATION,),
    ).fetchall()
    for row in rows:
        snapshot = _job_snapshot_from_row(cast(_RowMappingSource, row)._mapping)
        if _job_from_snapshot(snapshot).job_id == job_id:
            return snapshot
    raise PermissionError("profile_deletion_job_not_found")


class SqlProfileExportSource:
    def __init__(self, uow_factory: AsyncUnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def export_profile(
        self,
        profile_id: UUID,
        expected_version: int,
        auth: AuthContext,
    ) -> Mapping[str, object]:
        if type(profile_id) is not UUID or type(expected_version) is not int:
            raise TypeError("profile export requires exact identity values")
        if expected_version < 1 or type(auth) is not AuthContext or auth.subject_id is None:
            raise PermissionError("profile_export_not_authorized")

        def export_in_tx(tx: UnitOfWorkProtocol) -> Mapping[str, object]:
            row = _row_to_dict(
                tx.exec_driver_sql(
                    "SELECT id,household_id,guardian_id,guardian_generation,profile_class,"
                    "active,authority_generation,version,next_reenrollment_reminder_at,"
                    "created_at,updated_at,revoked_at FROM subjects WHERE id=?",
                    (str(profile_id),),
                ).fetchone()
            )
            if row is None:
                raise PermissionError("profile_export_not_authorized")
            household_id = _uuid_field(row["household_id"], "profile row corrupt")
            if (
                household_id != auth.binding.household_id
                or _int_field(row["version"], "profile row corrupt") != expected_version
                or _int_field(row["active"], "profile row corrupt") != 1
                or row["revoked_at"] is not None
            ):
                raise PermissionError("profile_export_not_authorized")
            active_consent_count = int(
                tx.exec_driver_sql(
                    "SELECT COUNT(*) FROM consent_receipts "
                    "WHERE household_id=? AND subject_id=? AND granted=1 "
                    "AND (expires_at IS NULL OR expires_at>?)",
                    (
                        str(household_id),
                        str(profile_id),
                        utc_storage(auth.consumed_at),
                    ),
                ).scalar_one()
            )
            return {
                "profile_id": str(profile_id),
                "profile_version": expected_version,
                "household_id": str(household_id),
                "profile_class": str(row["profile_class"]),
                "guardian_id": _optional_uuid_text(row["guardian_id"]),
                "guardian_generation": _int_field(
                    row["guardian_generation"], "profile row corrupt"
                ),
                "authority_generation": _int_field(
                    row["authority_generation"], "profile row corrupt"
                ),
                "next_reenrollment_reminder_at": row["next_reenrollment_reminder_at"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
                "active_consent_receipt_count": active_consent_count,
            }

        async with self._uow_factory() as uow:
            document = await uow.run_sync(export_in_tx)
            await uow.commit()
        return document


class SqlMemoryExportProjectionPolicy:
    def __init__(self, memory_queries: LocalMemoryQueryService) -> None:
        if type(memory_queries) is not LocalMemoryQueryService:
            raise TypeError("memory export projection requires canonical memory query service")
        self._memory_queries = memory_queries

    async def authorize_encrypted_metadata(
        self,
        encrypted: object,
        auth: AuthContext,
    ) -> MemoryExportAuthorization:
        if type(auth) is not AuthContext:
            raise TypeError("memory export auth must be exact")
        if type(encrypted) is not MemoryRecord or auth.subject_id is None:
            return MemoryExportAuthorization(may_decrypt_body=False)
        binding = auth.binding
        if (
            binding.action_name != "memory.export"
            or binding.household_id != encrypted.household_id
            or binding.resource_id != encrypted.memory_id
        ):
            return MemoryExportAuthorization(may_decrypt_body=False)
        may_decrypt = await self._memory_queries.authorize_record_body(
            encrypted,
            MemoryReadContext(
                household_id=encrypted.household_id,
                actor_subject_id=auth.subject_id,
            ),
        )
        return MemoryExportAuthorization(
            may_decrypt_body=may_decrypt,
        )


class SqlMemoryBodyDecryptor:
    async def decrypt_exact(
        self,
        encrypted: object,
        memory_id: UUID,
        expected_version: int,
    ) -> object:
        if (
            type(encrypted) is not MemoryRecord
            or encrypted.memory_id != memory_id
            or encrypted.version != expected_version
        ):
            raise PermissionError("memory_export_scope_mismatch")
        return encrypted.content


class SqlProfileSessionRevocations:
    def __init__(self, uow_factory: AsyncUnitOfWorkFactory, clock: ClockPort) -> None:
        self._uow_factory = uow_factory
        self._clock = clock

    async def revoke_subject(self, profile_id: UUID) -> None:
        if type(profile_id) is not UUID:
            raise TypeError("profile session revocation requires exact profile id")

        def revoke_in_tx(tx: UnitOfWorkProtocol) -> None:
            tx.exec_driver_sql(
                "UPDATE sessions SET speaker_subject_id=NULL,last_activity_at=? "
                "WHERE speaker_subject_id=? AND closed_at IS NULL",
                (utc_storage(self._clock.now()), str(profile_id)),
            )

        async with self._uow_factory() as uow:
            await uow.run_sync(revoke_in_tx)
            await uow.commit()


class SqlProfileDataDestroyer:
    def __init__(
        self,
        uow_factory: AsyncUnitOfWorkFactory,
        clock: ClockPort,
        *,
        subject_revocations: SubjectAuthorityRevocationCascade | None = None,
    ) -> None:
        self._uow_factory = uow_factory
        self._clock = clock
        self._subject_revocations = subject_revocations

    async def destroy_profile_data(
        self,
        profile_id: UUID,
        expected_version: int,
        auth: AuthContext,
    ) -> UUID:
        if type(profile_id) is not UUID or type(expected_version) is not int:
            raise TypeError("profile data destruction requires exact profile identity")
        if expected_version < 1 or type(auth) is not AuthContext or auth.subject_id is None:
            raise PermissionError("profile_deletion_not_authorized")
        if self._subject_revocations is not None:
            return await self._destroy_with_subject_revocation_cascade(
                profile_id,
                expected_version,
                auth,
            )

        return await self._destroy_without_subject_revocation_cascade(
            profile_id,
            expected_version,
            auth,
        )

    async def _destroy_with_subject_revocation_cascade(
        self,
        profile_id: UUID,
        expected_version: int,
        auth: AuthContext,
    ) -> UUID:
        subject_revocations = self._subject_revocations
        if subject_revocations is None:
            raise RuntimeError("profile deletion subject revocation cascade required")
        now = self._clock.now()
        now_text = utc_storage(now)
        actor_id = cast(UUID, auth.subject_id)
        tombstone_receipt_id = _profile_deletion_tombstone_id(
            profile_id,
            auth.binding.idempotency_key,
        )
        async with self._uow_factory() as uow:
            identity_uow = cast(IdentityUnitOfWork, uow)
            try:
                current = await identity_uow.profiles.get(profile_id)
            except KeyError as exc:
                raise PermissionError("profile_deletion_not_authorized") from exc
            if current.household_id != auth.binding.household_id:
                raise PermissionError("profile_deletion_not_authorized")
            if (
                current.version == expected_version + 1
                and not current.active
                and current.revoked_at is not None
            ):
                await self._dispose_open_action_claims_for_profile(
                    identity_uow,
                    current,
                    now,
                )

                def fence_and_close(tx: UnitOfWorkProtocol) -> None:
                    _mark_deletion_job_tombstone_pending(
                        tx,
                        profile_id=profile_id,
                        idempotency_key=auth.binding.idempotency_key,
                        now_text=now_text,
                    )
                    _close_profile_deletion_inventories(
                        tx,
                        household_id=current.household_id,
                        profile_id=profile_id,
                        actor_id=actor_id,
                        proposal_id=auth.binding.proposal_id,
                        idempotency_key=auth.binding.idempotency_key,
                        now_text=now_text,
                    )

                await uow.run_sync(fence_and_close)
                await uow.commit()
                return tombstone_receipt_id
            if current.version != expected_version or not current.active or current.revoked_at:
                raise PermissionError("profile_deletion_not_authorized")
            await uow.run_sync(
                lambda tx: _mark_deletion_job_tombstone_pending(
                    tx,
                    profile_id=profile_id,
                    idempotency_key=auth.binding.idempotency_key,
                    now_text=now_text,
                )
            )
            revoke_profile = (
                identity_uow.profiles.revoke_and_advance_authority_generation_expected_version
            )
            revoked = await revoke_profile(
                profile_id,
                expected_version,
                current.authority_generation,
                now,
            )
            await subject_revocations.apply_in_uow(identity_uow, current, revoked, auth, now)
            await self._dispose_open_action_claims_for_profile(
                identity_uow,
                current,
                now,
            )
            await uow.run_sync(
                lambda tx: _close_profile_deletion_inventories(
                    tx,
                    household_id=current.household_id,
                    profile_id=profile_id,
                    actor_id=actor_id,
                    proposal_id=auth.binding.proposal_id,
                    idempotency_key=auth.binding.idempotency_key,
                    now_text=now_text,
                )
            )
            await uow.commit()
        return tombstone_receipt_id

    async def _dispose_open_action_claims_for_profile(
        self,
        uow: IdentityUnitOfWork,
        current: Profile,
        now: object,
    ) -> None:
        claim_ids = await uow.run_sync(
            lambda tx: _open_action_claim_ids_for_profile(
                tx,
                household_id=current.household_id,
                profile_id=current.id,
            )
        )
        if not claim_ids:
            return
        claims = getattr(uow, "action_execution_claims", None)
        dispose_subject_revoked = getattr(claims, "dispose_subject_revoked", None)
        if not callable(dispose_subject_revoked):
            raise ManagedBackupReconciliationPending(
                "profile_deletion_action_claim_reconciliation_pending"
            )
        for claim_id in claim_ids:
            await dispose_subject_revoked(claim_id, now)

    async def _destroy_without_subject_revocation_cascade(
        self,
        profile_id: UUID,
        expected_version: int,
        auth: AuthContext,
    ) -> UUID:
        def destroy_in_tx(tx: UnitOfWorkProtocol) -> UUID:
            row = _row_to_dict(
                tx.exec_driver_sql(
                    "SELECT household_id,version,active,revoked_at FROM subjects WHERE id=?",
                    (str(profile_id),),
                ).fetchone()
            )
            if row is None:
                raise PermissionError("profile_deletion_not_authorized")
            household_id = _uuid_field(row["household_id"], "profile row corrupt")
            version = _int_field(row["version"], "profile row corrupt")
            active = _int_field(row["active"], "profile row corrupt")
            tombstone_receipt_id = _profile_deletion_tombstone_id(
                profile_id,
                auth.binding.idempotency_key,
            )
            if household_id != auth.binding.household_id:
                raise PermissionError("profile_deletion_not_authorized")
            now_text = utc_storage(self._clock.now())
            if version == expected_version + 1 and active == 0 and row["revoked_at"] is not None:
                _mark_deletion_job_tombstone_pending(
                    tx,
                    profile_id=profile_id,
                    idempotency_key=auth.binding.idempotency_key,
                    now_text=now_text,
                )
                _close_profile_deletion_inventories(
                    tx,
                    household_id=household_id,
                    profile_id=profile_id,
                    actor_id=cast(UUID, auth.subject_id),
                    proposal_id=auth.binding.proposal_id,
                    idempotency_key=auth.binding.idempotency_key,
                    now_text=now_text,
                )
                return tombstone_receipt_id
            if version != expected_version or active != 1 or row["revoked_at"] is not None:
                raise PermissionError("profile_deletion_not_authorized")
            _mark_deletion_job_tombstone_pending(
                tx,
                profile_id=profile_id,
                idempotency_key=auth.binding.idempotency_key,
                now_text=now_text,
            )
            actor_id = cast(UUID, auth.subject_id)
            _close_profile_deletion_inventories(
                tx,
                household_id=household_id,
                profile_id=profile_id,
                actor_id=actor_id,
                proposal_id=auth.binding.proposal_id,
                idempotency_key=auth.binding.idempotency_key,
                now_text=now_text,
            )
            updated = tx.exec_driver_sql(
                "UPDATE subjects SET active=0,authority_generation=authority_generation+1,"
                "version=version+1,updated_at=?,revoked_at=? "
                "WHERE id=? AND version=? AND active=1 AND revoked_at IS NULL",
                (now_text, now_text, str(profile_id), expected_version),
            )
            if updated.rowcount != 1:
                raise PermissionError("profile_deletion_not_authorized")
            return tombstone_receipt_id

        async with self._uow_factory() as uow:
            tombstone_receipt_id = await uow.run_sync(destroy_in_tx)
            await uow.commit()
        return tombstone_receipt_id


class SqlProfileDeletionJobRepository:
    def __init__(self, uow_factory: AsyncUnitOfWorkFactory, clock: ClockPort) -> None:
        self._uow_factory = uow_factory
        self._clock = clock

    async def begin_or_resume(
        self,
        command: ProfileDeletionCommand,
        auth: AuthContext,
    ) -> ProfileDeletionJob:
        if type(command) is not ProfileDeletionCommand or type(auth) is not AuthContext:
            raise TypeError("profile deletion job requires exact command and auth")
        now = self._clock.now()
        now_text = utc_storage(now)
        expires_at = utc_storage(now + _DELETION_JOB_TTL)
        scope = _deletion_job_scope(command.profile_id)

        def begin_in_tx(tx: UnitOfWorkProtocol) -> _DeletionJobSnapshot:
            tx.exec_driver_sql(
                "INSERT INTO idempotency_receipts "
                "(id,operation,scope,idempotency_key,state,result_hmac_key_id,"
                "result_hmac_b64,first_seen_at,last_seen_at,expires_at) "
                "VALUES (?,?,?,?,?,NULL,NULL,?,?,?) "
                "ON CONFLICT(operation,scope,idempotency_key) "
                "DO UPDATE SET last_seen_at=excluded.last_seen_at",
                (
                    str(uuid4()),
                    _PROFILE_DELETION_OPERATION,
                    scope,
                    str(command.idempotency_key),
                    "open",
                    now_text,
                    now_text,
                    expires_at,
                ),
            )
            row = _row_to_dict(
                tx.exec_driver_sql(
                    "SELECT scope,idempotency_key,state FROM idempotency_receipts "
                    "WHERE operation=? AND scope=? AND idempotency_key=?",
                    (
                        _PROFILE_DELETION_OPERATION,
                        scope,
                        str(command.idempotency_key),
                    ),
                ).fetchone()
            )
            if row is None:
                raise PermissionError("profile_deletion_job_not_found")
            return _job_snapshot_from_row(row)

        async with self._uow_factory() as uow:
            snapshot = await uow.run_sync(begin_in_tx)
            await uow.commit()
        return _job_from_snapshot(snapshot)

    async def mark_backup_reconciliation_pending(
        self,
        job_id: UUID,
        tombstone_receipt_id: UUID,
    ) -> ProfileDeletionJob:
        if type(job_id) is not UUID or type(tombstone_receipt_id) is not UUID:
            raise TypeError("profile deletion job ids must be exact UUIDs")

        def pending_in_tx(tx: UnitOfWorkProtocol) -> _DeletionJobSnapshot:
            current = _job_from_snapshot(_find_deletion_job_snapshot_by_id(tx, job_id))
            expected = _profile_deletion_tombstone_id(
                current.profile_id,
                current.idempotency_key,
            )
            if tombstone_receipt_id != expected:
                raise PermissionError("profile_deletion_tombstone_mismatch")
            if current.state == "open":
                tx.exec_driver_sql(
                    "UPDATE idempotency_receipts SET state=?,last_seen_at=? "
                    "WHERE operation=? AND scope=? AND idempotency_key=?",
                    (
                        "backup_reconciliation_pending",
                        utc_storage(self._clock.now()),
                        _PROFILE_DELETION_OPERATION,
                        _deletion_job_scope(current.profile_id),
                        str(current.idempotency_key),
                    ),
                )
                return _job_snapshot_from_parts(
                    profile_id=current.profile_id,
                    idempotency_key=current.idempotency_key,
                    state="backup_reconciliation_pending",
                )
            return _job_snapshot_from_parts(
                profile_id=current.profile_id,
                idempotency_key=current.idempotency_key,
                state=current.state,
            )

        async with self._uow_factory() as uow:
            snapshot = await uow.run_sync(pending_in_tx)
            await uow.commit()
        return _job_from_snapshot(snapshot)

    async def complete_once(
        self,
        job_id: UUID,
        post_deletion_backup_id: UUID,
    ) -> ProfileDeletionJob:
        if type(job_id) is not UUID or type(post_deletion_backup_id) is not UUID:
            raise TypeError("profile deletion job ids must be exact UUIDs")

        def complete_in_tx(tx: UnitOfWorkProtocol) -> _DeletionJobSnapshot:
            current = _job_from_snapshot(_find_deletion_job_snapshot_by_id(tx, job_id))
            expected = _post_deletion_backup_id(current.job_id, current.profile_id)
            if post_deletion_backup_id != expected:
                raise PermissionError("profile_deletion_post_backup_mismatch")
            if current.state == "complete":
                return _job_snapshot_from_parts(
                    profile_id=current.profile_id,
                    idempotency_key=current.idempotency_key,
                    state=current.state,
                )
            if current.state != "backup_reconciliation_pending":
                raise PermissionError("profile_deletion_job_state_invalid")
            tx.exec_driver_sql(
                "UPDATE idempotency_receipts SET state=?,last_seen_at=? "
                "WHERE operation=? AND scope=? AND idempotency_key=?",
                (
                    "complete",
                    utc_storage(self._clock.now()),
                    _PROFILE_DELETION_OPERATION,
                    _deletion_job_scope(current.profile_id),
                    str(current.idempotency_key),
                ),
            )
            return _job_snapshot_from_parts(
                profile_id=current.profile_id,
                idempotency_key=current.idempotency_key,
                state="complete",
            )

        async with self._uow_factory() as uow:
            snapshot = await uow.run_sync(complete_in_tx)
            await uow.commit()
        return _job_from_snapshot(snapshot)


class SqlManagedBackupCatalog:
    async def delete_all_containing(self, profile_id: UUID) -> BackupReconciliationResult:
        if type(profile_id) is not UUID:
            raise TypeError("managed backup profile id must be exact UUID")
        raise ManagedBackupReconciliationPending("managed_backup_catalog_unavailable")

    async def create_verified_post_deletion_once(
        self,
        job_id: UUID,
        profile_id: UUID,
    ) -> PostDeletionBackup:
        if type(job_id) is not UUID or type(profile_id) is not UUID:
            raise TypeError("managed backup ids must be exact UUIDs")
        raise ManagedBackupReconciliationPending("managed_backup_catalog_unavailable")


class SqlDatabaseMaintenance:
    def __init__(self, uow_factory: AsyncUnitOfWorkFactory) -> None:
        self._engine: Engine = uow_factory._engine

    async def checkpoint_truncate_wal(self) -> None:
        await asyncio.to_thread(self._checkpoint_truncate_wal_sync)

    def _checkpoint_truncate_wal_sync(self) -> None:
        with self._engine.connect() as connection:
            connection = connection.execution_options(isolation_level="AUTOCOMMIT")
            rows = connection.exec_driver_sql("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
        if len(rows) != 1 or len(rows[0]) != 3:
            raise ManagedBackupReconciliationPending("wal_checkpoint_incomplete")
        busy, log_frames, checkpointed_frames = rows[0]
        if (
            type(busy) is not int
            or type(log_frames) is not int
            or type(checkpointed_frames) is not int
            or busy != 0
            or log_frames != checkpointed_frames
        ):
            raise ManagedBackupReconciliationPending("wal_checkpoint_incomplete")


__all__ = [
    "SqlDatabaseMaintenance",
    "SqlManagedBackupCatalog",
    "SqlMemoryBodyDecryptor",
    "SqlMemoryExportProjectionPolicy",
    "SqlProfileDataDestroyer",
    "SqlProfileDeletionJobRepository",
    "SqlProfileExportSource",
    "SqlProfileSessionRevocations",
]
