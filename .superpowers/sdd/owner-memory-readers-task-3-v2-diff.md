# owner-memory-readers incremental review task-3-v2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py
index e69de29..668dfa6 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py
@@ -0,0 +1,452 @@
+from __future__ import annotations
+
+from dataclasses import dataclass
+from datetime import datetime, timedelta
+from functools import partial
+from typing import cast
+from uuid import UUID
+
+from tuntun_contracts.actions import ActionBinding, MemoryActionDraft, ValidatedActionProposal
+from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
+from tuntun_core.adapters.sqlcipher.memory_projection import MemoryReadMetadata
+from tuntun_core.adapters.sqlcipher.owner_memory_tokens import MemoryPageBoundary
+from tuntun_core.api.identity_memory_dtos import MemoryFilter
+from tuntun_core.services.actions.proposals import (
+    ActionProposalService,
+    ActionProposalUnitOfWork,
+    StagedActionProposal,
+)
+from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
+from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
+
+_MAX_PENDING = 64
+_DIRECT_ACTION_BATCH_SIZE = 128
+_MAX_SAFE_INTEGER = 2**53 - 1
+_SENSITIVITY_BY_BAND = {
+    "low": ("public", "household"),
+    "personal": ("personal",),
+    "high": ("sensitive", "restricted"),
+}
+
+
+@dataclass(frozen=True, slots=True)
+class MemoryPendingFacts:
+    pending_erasure: bool
+    pending_lifecycle_actions: int
+    next_change_at: datetime | None
+
+    def __post_init__(self) -> None:
+        if type(self.pending_erasure) is not bool:
+            raise TypeError("memory pending erasure must be an exact bool")
+        if (
+            type(self.pending_lifecycle_actions) is not int
+            or not 0 <= self.pending_lifecycle_actions <= _MAX_PENDING
+        ):
+            raise ValueError("memory pending lifecycle count must be an exact integer from 0 to 64")
+        if self.pending_erasure and self.pending_lifecycle_actions == 0:
+            raise ValueError("memory pending erasure requires pending lifecycle work")
+        if self.next_change_at is not None:
+            _require_utc(self.next_change_at, "memory pending next change")
+
+
+def select_memory_candidate_rows(
+    tx: UnitOfWorkProtocol,
+    household_id: UUID,
+    filters: MemoryFilter,
+    boundary: MemoryPageBoundary | None,
+    *,
+    batch_size: int = 128,
+) -> tuple[tuple[str, str], ...]:
+    """Return body-free owner-browser scan candidates in canonical keyset order."""
+
+    if not isinstance(tx, UnitOfWorkProtocol):
+        raise TypeError("memory candidate transaction is invalid")
+    if type(household_id) is not UUID:
+        raise TypeError("memory candidate household id must be an exact UUID")
+    validated_filters = _validated_filters(filters)
+    if boundary is not None:
+        if type(boundary) is not MemoryPageBoundary:
+            raise TypeError("memory candidate boundary must be exact")
+        boundary.__post_init__()
+    if type(batch_size) is not int or not 1 <= batch_size <= _DIRECT_ACTION_BATCH_SIZE:
+        raise ValueError("memory candidate batch size must be an exact integer from 1 to 128")
+
+    # No persisted authoritative review timestamp exists, and the current
+    # schema has no suspended state. These filters are valid empty projections.
+    if validated_filters.review_before is not None or (
+        validated_filters.states and set(validated_filters.states).issubset({"suspended"})
+    ):
+        return ()
+
+    predicates = [
+        "m.household_id=?",
+        "m.deleted_at IS NULL",
+        "s.active=1",
+        "s.revoked_at IS NULL",
+    ]
+    parameters: list[object] = [str(household_id)]
+    if validated_filters.profile_id is not None:
+        predicates.append("m.subject_id=?")
+        parameters.append(str(validated_filters.profile_id))
+    if validated_filters.kinds:
+        predicates.append(f"m.kind IN ({_placeholders(len(validated_filters.kinds))})")
+        parameters.extend(validated_filters.kinds)
+    if validated_filters.created_after is not None:
+        predicates.append("m.created_at>?")
+        parameters.append(utc_storage(validated_filters.created_after))
+    if validated_filters.created_before is not None:
+        predicates.append("m.created_at<?")
+        parameters.append(utc_storage(validated_filters.created_before))
+    if validated_filters.expires_before is not None:
+        predicates.extend(("m.valid_until IS NOT NULL", "m.valid_until<?"))
+        parameters.append(utc_storage(validated_filters.expires_before))
+    if validated_filters.sensitivity_bands:
+        sensitivities = tuple(
+            value
+            for band in validated_filters.sensitivity_bands
+            for value in _SENSITIVITY_BY_BAND[band]
+        )
+        predicates.append(f"m.sensitivity IN ({_placeholders(len(sensitivities))})")
+        parameters.extend(sensitivities)
+    if boundary is not None:
+        created_at = utc_storage(boundary.created_at)
+        predicates.append("(m.created_at>? OR (m.created_at=? AND m.memory_id>?))")
+        parameters.extend((created_at, created_at, str(boundary.memory_id)))
+    parameters.append(batch_size)
+    rows = tx.exec_driver_sql(
+        "SELECT m.memory_id,m.created_at "
+        "FROM memory_records AS m JOIN subjects AS s "
+        "ON s.id=m.subject_id AND s.household_id=m.household_id "
+        f"WHERE {' AND '.join(predicates)} "
+        "ORDER BY m.created_at ASC,m.memory_id ASC LIMIT ?",
+        tuple(parameters),
+    ).fetchall()
+    result: list[tuple[str, str]] = []
+    for row in rows:
+        memory_id, created_at = row
+        if type(memory_id) is not str or type(created_at) is not str:
+            raise PermissionError("owner_memory_candidate_metadata_invalid")
+        result.append((memory_id, created_at))
+    return tuple(result)
+
+
+async def load_memory_pending_facts_in_uow(
+    uow: AsyncUnitOfWork,
+    metadata: MemoryReadMetadata,
+    *,
+    now: datetime,
+    action_proposals: ActionProposalService,
+) -> MemoryPendingFacts:
+    """Load exact lifecycle work facts without reading memory or proposal bodies."""
+
+    if type(uow) is not AsyncUnitOfWork:
+        raise TypeError("memory pending facts require an exact async unit of work")
+    if type(metadata) is not MemoryReadMetadata:
+        raise TypeError("memory pending facts require exact metadata")
+    metadata.__post_init__()
+    _require_utc(now, "memory pending assessment time")
+    if type(action_proposals) is not ActionProposalService:
+        raise TypeError("memory pending facts require the exact action proposal service")
+
+    qualified: set[tuple[str, UUID]] = set()
+    pending_erasure = False
+    next_change_at: datetime | None = None
+    proposal_last_id: str | None = None
+    while True:
+        proposal_rows = await uow.run_sync(
+            partial(
+                _select_memory_proposal_rows,
+                metadata=metadata,
+                now=now,
+                after=proposal_last_id,
+            )
+        )
+        if not proposal_rows:
+            break
+        for row in proposal_rows:
+            proposal_id, operation, created_at, expires_at = _validated_memory_proposal_row(
+                row,
+                metadata,
+            )
+            proposal_last_id = str(proposal_id)
+            if created_at > now:
+                next_change_at = _earlier(next_change_at, created_at)
+                continue
+            _add_qualified(qualified, ("memory_proposal", proposal_id))
+            if operation == "delete":
+                pending_erasure = True
+            next_change_at = _earlier(next_change_at, expires_at)
+        if len(proposal_rows) < _DIRECT_ACTION_BATCH_SIZE:
+            break
+
+    last_id: str | None = None
+    while True:
+        action_ids = await uow.run_sync(
+            partial(
+                _select_direct_action_ids,
+                metadata=metadata,
+                now=now,
+                after=last_id,
+            )
+        )
+        if not action_ids:
+            break
+        for action_id_text in action_ids:
+            action_id = _canonical_uuid(action_id_text, "direct action proposal id")
+            staged = await action_proposals.reload_validated_in_uow(
+                cast(ActionProposalUnitOfWork, uow),
+                action_id,
+            )
+            draft, created_at, expires_at = _validated_direct_delete(
+                staged,
+                action_id,
+                metadata,
+                now,
+            )
+            if (
+                draft.subject_id != metadata.subject_id
+                or draft.memory_id != metadata.memory_id
+                or draft.expected_version != metadata.version
+            ):
+                continue
+            if created_at > now:
+                next_change_at = _earlier(next_change_at, created_at)
+                continue
+            _add_qualified(qualified, ("action_proposal", action_id))
+            pending_erasure = True
+            next_change_at = _earlier(next_change_at, expires_at)
+        last_id = action_ids[-1]
+        if len(action_ids) < _DIRECT_ACTION_BATCH_SIZE:
+            break
+
+    return MemoryPendingFacts(
+        pending_erasure=pending_erasure,
+        pending_lifecycle_actions=len(qualified),
+        next_change_at=next_change_at,
+    )
+
+
+def _select_memory_proposal_rows(
+    tx: UnitOfWorkProtocol,
+    metadata: MemoryReadMetadata,
+    now: datetime,
+    *,
+    after: str | None,
+) -> tuple[tuple[object, ...], ...]:
+    boundary = "" if after is None else " AND proposal_id>?"
+    parameters: list[object] = [
+        str(metadata.household_id),
+        str(metadata.subject_id),
+        str(metadata.memory_id),
+        metadata.version,
+        utc_storage(now),
+    ]
+    if after is not None:
+        parameters.append(after)
+    parameters.append(_DIRECT_ACTION_BATCH_SIZE)
+    rows = tx.exec_driver_sql(
+        "SELECT proposal_id,household_id,subject_id,target_memory_id,"
+        "expected_memory_version,status,operation,created_at,expires_at "
+        "FROM memory_proposals WHERE household_id=? AND subject_id=? "
+        "AND target_memory_id=? AND expected_memory_version=? AND status='pending' "
+        "AND operation IN ('replace','delete') AND expires_at>? "
+        f"{boundary} ORDER BY proposal_id ASC LIMIT ?",
+        tuple(parameters),
+    ).fetchall()
+    return tuple(tuple(row) for row in rows)
+
+
+def _validated_memory_proposal_row(
+    row: tuple[object, ...],
+    metadata: MemoryReadMetadata,
+) -> tuple[UUID, str, datetime, datetime]:
+    if type(row) is not tuple or len(row) != 9:
+        raise PermissionError("owner_memory_pending_proposal_invalid")
+    (
+        proposal_id_raw,
+        household_id_raw,
+        subject_id_raw,
+        memory_id_raw,
+        version,
+        status,
+        operation,
+        created_raw,
+        expires_raw,
+    ) = row
+    try:
+        proposal_id = _canonical_uuid(proposal_id_raw, "memory proposal id")
+        household_id = _canonical_uuid(household_id_raw, "memory proposal household")
+        subject_id = _canonical_uuid(subject_id_raw, "memory proposal subject")
+        memory_id = _canonical_uuid(memory_id_raw, "memory proposal target")
+        created_at = _canonical_time(created_raw, "memory proposal creation")
+        expires_at = _canonical_time(expires_raw, "memory proposal expiry")
+    except (TypeError, ValueError) as error:
+        raise PermissionError("owner_memory_pending_proposal_invalid") from error
+    if (
+        household_id != metadata.household_id
+        or subject_id != metadata.subject_id
+        or memory_id != metadata.memory_id
+        or type(version) is not int
+        or not 1 <= version <= _MAX_SAFE_INTEGER
+        or version != metadata.version
+        or type(status) is not str
+        or status != "pending"
+        or type(operation) is not str
+        or operation not in {"replace", "delete"}
+        or expires_at <= created_at
+    ):
+        raise PermissionError("owner_memory_pending_proposal_invalid")
+    return proposal_id, operation, created_at, expires_at
+
+
+def _select_direct_action_ids(
+    tx: UnitOfWorkProtocol,
+    metadata: MemoryReadMetadata,
+    now: datetime,
+    *,
+    after: str | None,
+) -> tuple[str, ...]:
+    boundary = "" if after is None else " AND id>?"
+    parameters: list[object] = [
+        str(metadata.household_id),
+        str(metadata.memory_id),
+        utc_storage(now),
+    ]
+    if after is not None:
+        parameters.append(after)
+    parameters.append(_DIRECT_ACTION_BATCH_SIZE)
+    rows = tx.exec_driver_sql(
+        "SELECT id FROM action_proposals WHERE household_id=? "
+        "AND action_name='memory.delete' AND resource_type='memory' "
+        "AND resource_id=? AND status='pending' AND expires_at>?"
+        f"{boundary} ORDER BY id ASC LIMIT ?",
+        tuple(parameters),
+    ).fetchall()
+    result: list[str] = []
+    for row in rows:
+        if len(row) != 1 or type(row[0]) is not str:
+            raise PermissionError("owner_memory_pending_action_index_invalid")
+        result.append(row[0])
+    return tuple(result)
+
+
+def _validated_direct_delete(
+    staged: StagedActionProposal,
+    action_id: UUID,
+    metadata: MemoryReadMetadata,
+    now: datetime,
+) -> tuple[MemoryActionDraft, datetime, datetime]:
+    if type(staged) is not StagedActionProposal:
+        raise PermissionError("owner_memory_pending_action_invalid")
+    validated = staged.validated
+    if type(validated) is not ValidatedActionProposal:
+        raise PermissionError("owner_memory_pending_action_invalid")
+    try:
+        exact_validated = ValidatedActionProposal.model_validate(
+            validated.model_dump(mode="python", warnings=False),
+            strict=True,
+        )
+    except (TypeError, ValueError) as error:
+        raise PermissionError("owner_memory_pending_action_invalid") from error
+    if exact_validated != validated:
+        raise PermissionError("owner_memory_pending_action_invalid")
+    draft = validated.draft
+    binding = validated.binding
+    if type(draft) is not MemoryActionDraft or type(binding) is not ActionBinding:
+        raise PermissionError("owner_memory_pending_action_invalid")
+    try:
+        created_at = _exact_utc(staged.created_at, "direct action creation")
+        expires_at = _exact_utc(staged.expires_at, "direct action expiry")
+    except (TypeError, ValueError) as error:
+        raise PermissionError("owner_memory_pending_action_invalid") from error
+    if (
+        staged.proposal_id != action_id
+        or type(staged.origin) is not str
+        or staged.origin not in {"provider", "admin", "local"}
+        or type(staged.provenance_receipt_id) is not UUID
+        or (
+            staged.subject_authority_generation is not None
+            and (
+                type(staged.subject_authority_generation) is not int
+                or not 1 <= staged.subject_authority_generation <= _MAX_SAFE_INTEGER
+            )
+        )
+        or staged.status != "pending"
+        or staged.execution_receipt_id is not None
+        or expires_at <= created_at
+        or expires_at <= now
+        or binding.household_id != metadata.household_id
+        or binding.proposal_id != action_id
+        or binding.action_name != "memory.delete"
+        or binding.resource_type != "memory"
+        or binding.resource_id != metadata.memory_id
+        or draft.action_name != "memory.delete"
+        or draft.resource_type != "memory"
+        or draft.resource_id != metadata.memory_id
+    ):
+        raise PermissionError("owner_memory_pending_action_invalid")
+    return draft, created_at, expires_at
+
+
+def _validated_filters(filters: MemoryFilter) -> MemoryFilter:
+    if type(filters) is not MemoryFilter:
+        raise TypeError("memory candidate filters must be exact")
+    validated = MemoryFilter.model_validate(dict(filters.__dict__), strict=True)
+    for value in (
+        validated.created_after,
+        validated.created_before,
+        validated.review_before,
+        validated.expires_before,
+    ):
+        if value is not None:
+            _require_utc(value, "memory filter timestamp")
+            parse_utc_storage(utc_storage(value))
+    return validated
+
+
+def _canonical_uuid(value: object, field: str) -> UUID:
+    if type(value) is not str:
+        raise TypeError(f"{field} must be canonical UUID text")
+    parsed = UUID(value)
+    if str(parsed) != value:
+        raise ValueError(f"{field} must be canonical UUID text")
+    return parsed
+
+
+def _canonical_time(value: object, field: str) -> datetime:
+    if type(value) is not str:
+        raise TypeError(f"{field} must be canonical UTC text")
+    parsed = parse_utc_storage(value)
+    if utc_storage(parsed) != value:
+        raise ValueError(f"{field} must be canonical UTC text")
+    return parsed
+
+
+def _exact_utc(value: object, field: str) -> datetime:
+    if type(value) is not datetime:
+        raise TypeError(f"{field} must be an exact datetime")
+    _require_utc(value, field)
+    parse_utc_storage(utc_storage(value))
+    return value
+
+
+def _require_utc(value: datetime, field: str) -> None:
+    if type(value) is not datetime or value.utcoffset() != timedelta(0):
+        raise ValueError(f"{field} must be an exact UTC datetime")
+
+
+def _placeholders(count: int) -> str:
+    return ",".join("?" for _ in range(count))
+
+
+def _earlier(current: datetime | None, candidate: datetime) -> datetime:
+    return candidate if current is None or candidate < current else current
+
+
+def _add_qualified(
+    qualified: set[tuple[str, UUID]],
+    key: tuple[str, UUID],
+) -> None:
+    qualified.add(key)
+    if len(qualified) > _MAX_PENDING:
+        raise ValueError("memory pending lifecycle actions exceed exact maximum 64")

## apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py
index e68437f..265bd7f 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py
@@ -1,15 +1,16 @@
 from __future__ import annotations
 
 import base64
 import binascii
 import hmac
+import json
 from collections.abc import Callable, Mapping
 from typing import Literal, cast
 from uuid import UUID
 
 from tuntun_contracts.actions import ActionReceipt
 from tuntun_contracts.base import Commitment, canonical_bytes
 from tuntun_core.services.actions.proposals import (
     ActionIdempotencyScope,
     EncryptedActionProposal,
     PersistedActionProposal,
@@ -24,20 +25,21 @@ from tuntun_core.services.actions.receipts import (
 from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
 from tuntun_core.services.transactions.protocols import (
     AsyncUnitOfWorkProtocol,
     UnitOfWorkProtocol,
 )
 
 _HMAC_BYTES = 32
 _NONCE_ENVELOPE_BYTES = 24
 _WRAPPED_DEK_BYTES = 48
 _MAX_CIPHERTEXT_BYTES = 131_088
+_MAX_PACKED_ACTION_ROW_BYTES = 1_000_000
 
 
 class _FacadeFactory:
     def __init__(self, factory: Callable[[AsyncUnitOfWorkProtocol], object]) -> None:
         self._factory = factory
 
     def bind(self, uow: object) -> object:
         return self._factory(cast(AsyncUnitOfWorkProtocol, uow))
 
 
@@ -260,20 +262,103 @@ def _proposal_from_row(row: Mapping[str, object]) -> PersistedActionProposal:
         idempotency_key=_row_uuid(row, "idempotency_key"),
         policy_version=_row_text(row, "policy_version", maximum=128),
         required_assurance=assurance,
         status=status,
         execution_receipt_id=_optional_uuid(row, "execution_receipt_id"),
         created_at=parse_utc_storage(_row_text(row, "created_at", maximum=27)),
         expires_at=parse_utc_storage(_row_text(row, "expires_at", maximum=27)),
     )
 
 
+def _pack_action_proposal_values(row: Mapping[str, object]) -> bytes:
+    fields: list[list[object]] = []
+    for key, value in sorted(row.items()):
+        if type(key) is not str:
+            raise ValueError("action proposal row key is invalid")
+        if value is None:
+            encoded: list[object] = [key, "n"]
+        elif type(value) is str:
+            encoded = [key, "s", value]
+        elif type(value) is int:
+            encoded = [key, "i", value]
+        elif isinstance(value, (bytes, bytearray, memoryview)):
+            encoded = [key, "b", base64.b64encode(bytes(value)).decode("ascii")]
+        else:
+            raise ValueError("action proposal row scalar is invalid")
+        fields.append(encoded)
+    packed = json.dumps(fields, separators=(",", ":"), ensure_ascii=True).encode("ascii")
+    if len(packed) > _MAX_PACKED_ACTION_ROW_BYTES:
+        raise ValueError("action proposal row is too large")
+    return packed
+
+
+def _unpack_action_proposal_row(packed: bytes) -> dict[str, object]:
+    if type(packed) is not bytes or not 1 <= len(packed) <= _MAX_PACKED_ACTION_ROW_BYTES:
+        raise ValueError("packed action proposal row is invalid")
+    try:
+        fields = json.loads(packed.decode("ascii"))
+    except (UnicodeDecodeError, json.JSONDecodeError) as error:
+        raise ValueError("packed action proposal row is invalid") from error
+    if type(fields) is not list:
+        raise ValueError("packed action proposal row is invalid")
+    result: dict[str, object] = {}
+    for field in fields:
+        if (
+            type(field) is not list
+            or len(field) not in {2, 3}
+            or type(field[0]) is not str
+            or type(field[1]) is not str
+            or field[0] in result
+        ):
+            raise ValueError("packed action proposal row is invalid")
+        key, tag = field[0], field[1]
+        if tag == "n" and len(field) == 2:
+            value: object = None
+        elif len(field) == 3 and (
+            (tag == "s" and type(field[2]) is str) or (tag == "i" and type(field[2]) is int)
+        ):
+            value = field[2]
+        elif tag == "b" and len(field) == 3 and type(field[2]) is str:
+            encoded = field[2]
+            try:
+                value = base64.b64decode(encoded, validate=True)
+            except (ValueError, binascii.Error) as error:
+                raise ValueError("packed action proposal row is invalid") from error
+            if base64.b64encode(value).decode("ascii") != encoded:
+                raise ValueError("packed action proposal row is invalid")
+        else:
+            raise ValueError("packed action proposal row is invalid")
+        result[key] = value
+    return result
+
+
+def _pack_action_proposal_row(
+    tx: UnitOfWorkProtocol,
+    proposal_id: UUID,
+) -> bytes | None:
+    row = (
+        tx.exec_driver_sql(
+            "SELECT * FROM action_proposals WHERE id=?",
+            (str(proposal_id),),
+        )
+        .mappings()
+        .first()
+    )
+    if row is None:
+        return None
+    values = cast(Mapping[str, object], row)
+    for key in ("subject_authority_generation", "uncertainty_micros"):
+        if values.get(key) is not None:
+            _row_int(values, key)
+    return _pack_action_proposal_values(values)
+
+
 class SqlActionProposalRepository:
     def __init__(self, uow: AsyncUnitOfWorkProtocol) -> None:
         self._uow = uow
 
     async def find_scope_locked(
         self,
         scope: ActionIdempotencyScope,
     ) -> PersistedActionProposal | None:
         if (
             type(scope) is not tuple
@@ -291,31 +376,24 @@ class SqlActionProposalRepository:
                     "AND action_name=? AND resource_scope=? AND idempotency_key=?",
                     (str(scope[0]), scope[1], scope[2], str(scope[3])),
                 ).fetchone()
             )
         )
         return None if row is None else _proposal_from_row(row)
 
     async def lock(self, proposal_id: UUID) -> PersistedActionProposal:
         if type(proposal_id) is not UUID:
             raise TypeError("action proposal id must be an exact UUID")
-        row = await self._uow.run_sync(
-            lambda tx: _row_dict(
-                tx.exec_driver_sql(
-                    "SELECT * FROM action_proposals WHERE id=?",
-                    (str(proposal_id),),
-                ).fetchone()
-            )
-        )
-        if row is None:
+        packed = await self._uow.run_sync(lambda tx: _pack_action_proposal_row(tx, proposal_id))
+        if packed is None:
             raise KeyError(proposal_id)
-        return _proposal_from_row(row)
+        return _proposal_from_row(_unpack_action_proposal_row(packed))
 
     async def insert(self, proposal: PersistedActionProposal) -> None:
         if type(proposal) is not PersistedActionProposal:
             raise TypeError("persisted action proposal must be exact")
         changed = await self._uow.run_sync(lambda tx: _insert_proposal(tx, proposal))
         if changed != 1:
             raise RuntimeError("action_proposal_insert_lost_ownership")
 
     async def mark_executed(
         self,

## tests/integration/storage/test_owner_memory_snapshots.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/integration/storage/test_owner_memory_snapshots.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_memory_snapshots.py
index e69de29..4c5d0d9 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/integration/storage/test_owner_memory_snapshots.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_memory_snapshots.py
@@ -0,0 +1,1181 @@
+from __future__ import annotations
+
+import importlib
+import json
+from dataclasses import FrozenInstanceError
+from datetime import timedelta
+from typing import Any, Literal
+from uuid import UUID, uuid4
+
+import pytest
+import sqlalchemy as sa
+from cryptography.hazmat.primitives.asymmetric import ec
+from tuntun_contracts.actions import MemoryActionDraft
+from tuntun_contracts.base import canonical_mapping_bytes
+from tuntun_contracts.memory import ProposalContext
+from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
+from tuntun_core.adapters.sqlcipher.owner_memory_tokens import MemoryPageBoundary
+from tuntun_core.api.identity_memory_dtos import MemoryFilter
+from tuntun_core.services.storage_time import utc_storage
+
+from tests.integration.storage import test_production_owner_passkeys as passkeys
+from tests.integration.storage.test_owner_memory_mutations import (
+    _owner_memory_runtime,
+    _prepare,
+    _verify,
+)
+
+pytestmark = pytest.mark.asyncio
+
+_SNAPSHOT_MODULE = "tuntun_core.adapters.sqlcipher.owner_memory_snapshots"
+_PREFERENCE_CONTENT = json.dumps(
+    {
+        "category": "voice",
+        "key": "detail",
+        "kind": "preference",
+        "strength_micros": 900000,
+        "value": "brief",
+    },
+    separators=(",", ":"),
+    sort_keys=True,
+)
+
+
+def _snapshots() -> Any:
+    return importlib.import_module(_SNAPSHOT_MODULE)
+
+
+def _is_dml(statement: str) -> bool:
+    return statement.lstrip().split(maxsplit=1)[0].upper() in {
+        "DELETE",
+        "INSERT",
+        "REPLACE",
+        "UPDATE",
+    }
+
+
+def _projects_memory_or_proposal_body(statement: str) -> bool:
+    normalized = " ".join(statement.lower().split())
+    if not normalized.startswith(("select ", "with ")):
+        return False
+    projection = normalized.split(" from ", maxsplit=1)[0]
+    if "memory_records" in normalized:
+        return "content_json" in projection or "*" in projection
+    if "memory_proposals" in normalized:
+        return any(
+            field in projection
+            for field in (
+                "claim_commitment_json",
+                "content_json",
+                "reason",
+                "source_receipt_ids_json",
+                "*",
+            )
+        )
+    # Authenticated direct-action reload is intentionally allowed to open its
+    # encrypted envelope through the existing repository's wildcard projection.
+    return False
+
+
+def _clone_subject(
+    connection: Any,
+    *,
+    source_id: UUID,
+    subject_id: UUID,
+    household_id: UUID | None = None,
+    active: bool = True,
+    revoked_at: str | None = None,
+) -> None:
+    connection.exec_driver_sql(
+        "INSERT INTO subjects "
+        "(id,household_id,guardian_id,guardian_generation,profile_class,"
+        "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
+        "active,authority_generation,version,next_reenrollment_reminder_at,created_at,"
+        "updated_at,revoked_at) SELECT ?,COALESCE(?,household_id),NULL,0,'adult',"
+        "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
+        "?,authority_generation,version,next_reenrollment_reminder_at,created_at,updated_at,? "
+        "FROM subjects WHERE id=?",
+        (
+            str(subject_id),
+            None if household_id is None else str(household_id),
+            int(active),
+            revoked_at,
+            str(source_id),
+        ),
+    )
+
+
+def _insert_memory_record(
+    connection: Any,
+    *,
+    memory_id: UUID,
+    household_id: UUID,
+    subject_id: UUID,
+    created_at: Any,
+    version: int = 1,
+    kind: str = "preference",
+    sensitivity: str = "personal",
+    valid_until: Any | None = None,
+    deleted: bool = False,
+) -> None:
+    deleted_at = utc_storage(created_at + timedelta(seconds=1)) if deleted else None
+    connection.exec_driver_sql(
+        "INSERT INTO memory_records "
+        "(memory_id,household_id,subject_id,version,kind,audience,sensitivity,content_json,"
+        "approved_proposal_id,source_receipt_ids_json,valid_until,created_at,updated_at,"
+        "deleted_at,deleted_by_subject_id,deleted_proposal_id) "
+        "VALUES(?,?,?,?,?,'subject_private',?,?,?,'[]',?,?,?,?,?,?)",
+        (
+            str(memory_id),
+            str(household_id),
+            str(subject_id),
+            version,
+            kind,
+            sensitivity,
+            _PREFERENCE_CONTENT,
+            str(uuid4()),
+            None if valid_until is None else utc_storage(valid_until),
+            utc_storage(created_at),
+            utc_storage(created_at),
+            deleted_at,
+            str(subject_id) if deleted else None,
+            str(uuid4()) if deleted else None,
+        ),
+    )
+
+
+def _insert_memory_proposal(
+    connection: Any,
+    *,
+    proposal_id: UUID,
+    household_id: UUID,
+    subject_id: UUID,
+    actor_id: UUID,
+    target_memory_id: UUID | None,
+    expected_memory_version: int | None,
+    operation: str,
+    status: str,
+    created_at: Any,
+    expires_at: Any,
+) -> None:
+    decision_fields = (
+        (None, None, None)
+        if status == "pending"
+        else (utc_storage(created_at), str(actor_id), None)
+    )
+    is_delete = operation == "delete"
+    is_create = operation == "create"
+    connection.exec_driver_sql(
+        "INSERT INTO memory_proposals "
+        "(proposal_id,proposal_version,status,operation,household_id,subject_id,session_id,"
+        "turn_id,actor_subject_id,idempotency_key,target_memory_id,expected_memory_version,"
+        "kind,audience,sensitivity,content_json,confidence_micros,reason,claim_commitment_json,"
+        "source_receipt_ids_json,expires_at,created_at,decided_at,decided_by_subject_id,"
+        "decision_grant_id) VALUES(?,1,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+        (
+            str(proposal_id),
+            status,
+            operation,
+            str(household_id),
+            str(subject_id),
+            str(uuid4()),
+            str(uuid4()),
+            str(actor_id),
+            str(uuid4()),
+            None if is_create else str(target_memory_id),
+            None if is_create else expected_memory_version,
+            None if is_delete else "preference",
+            None if is_delete else "subject_private",
+            "personal",
+            None if is_delete else _PREFERENCE_CONTENT,
+            900000,
+            "pending lifecycle",
+            "{}",
+            "[]",
+            utc_storage(expires_at),
+            utc_storage(created_at),
+            *decision_fields,
+        ),
+    )
+
+
+def _seed_subjectless_conversation_session(harness: Any) -> UUID:
+    device_id, session_id = uuid4(), uuid4()
+    with harness.database.engine.begin() as connection:
+        connection.exec_driver_sql(
+            "INSERT INTO devices "
+            "(id,household_id,kind,certificate_fingerprint,signing_public_key,"
+            "signing_key_id,last_sequence,paired_at,revoked_at) "
+            "VALUES(?,?,?,?,?,?,0,?,NULL)",
+            (
+                str(device_id),
+                str(harness.context.principal.household_id),
+                "reachy-mini",
+                f"subjectless-{device_id}",
+                b"s" * 32,
+                "subjectless-action-test-v1",
+                utc_storage(harness.clock.now()),
+            ),
+        )
+        connection.exec_driver_sql(
+            "INSERT INTO sessions "
+            "(id,household_id,device_id,state,speaker_subject_id,opened_at,"
+            "last_activity_at,closed_at) VALUES(?,?,?,'active',NULL,?,?,NULL)",
+            (
+                str(session_id),
+                str(harness.context.principal.household_id),
+                str(device_id),
+                utc_storage(harness.clock.now()),
+                utc_storage(harness.clock.now()),
+            ),
+        )
+    return session_id
+
+
+async def _stage_direct_deletes(
+    harness: Any,
+    memory_id: UUID,
+    *,
+    proposal_ids: tuple[UUID, ...],
+    target_subject_id: UUID | None = None,
+    expected_version: int = 1,
+    expires_in: timedelta = timedelta(minutes=5),
+    subjectless_actor: bool = False,
+    origin: Literal["admin", "local"] = "admin",
+    session_id: UUID | None = None,
+) -> tuple[Any, ...]:
+    principal = harness.context.principal
+    target = harness.child_id if target_subject_id is None else target_subject_id
+    actor = None if subjectless_actor else principal.subject_id
+    staged: list[Any] = []
+    async with harness.factory() as uow:
+        for proposal_id in proposal_ids:
+            proposal_context = ProposalContext(
+                household_id=principal.household_id,
+                subject_id=actor,
+                actor_subject_id=actor,
+                session_id=principal.admin_session_id if session_id is None else session_id,
+                turn_id=uuid4(),
+            )
+            parameters = {
+                "subject_id": target,
+                "memory_id": memory_id,
+                "expected_version": expected_version,
+            }
+            draft = MemoryActionDraft(
+                proposal_id=proposal_id,
+                schema_version="1.0",
+                action_name="memory.delete",
+                resource_type="memory",
+                resource_id=memory_id,
+                parameters_commitment=(
+                    harness.actions.action_parameter_commitments.commit_private(
+                        "action.parameters",
+                        canonical_mapping_bytes(parameters),
+                    )
+                ),
+                uncertainty_micros=0,
+                expires_at=harness.clock.now() + expires_in,
+                idempotency_key=uuid4(),
+                subject_id=target,
+                memory_id=memory_id,
+                expected_version=expected_version,
+            )
+            source_id = await harness.actions.local_action_sources.issue_in_uow(
+                uow,
+                proposal_context,
+                origin=origin,
+            )
+            harness.actions.action_provenance.attach_local(
+                draft,
+                proposal_context,
+                source_receipt_id=source_id,
+                origin=origin,
+            )
+            staged.append(
+                await harness.actions.action_proposals.stage_in_uow(
+                    uow,
+                    draft,
+                    proposal_context,
+                )
+            )
+        await uow.commit()
+    return tuple(staged)
+
+
+async def test_candidate_rows_are_body_free_bounded_and_strictly_keyset_ordered(
+    migrated_database: Any,
+) -> None:
+    private_key = ec.generate_private_key(ec.SECP256R1())
+    household_id, subject_id = passkeys._seed_owner_and_passkey(
+        migrated_database.engine,
+        private_key,
+    )
+    created_at = passkeys._NOW - timedelta(days=2)
+    valid_until = passkeys._NOW + timedelta(days=2)
+    inactive_id, revoked_id = UUID(int=50_001), UUID(int=50_002)
+    other_household_id, other_subject_id = UUID(int=50_003), UUID(int=50_004)
+    with migrated_database.engine.begin() as connection:
+        _clone_subject(
+            connection,
+            source_id=subject_id,
+            subject_id=inactive_id,
+            active=False,
+        )
+        _clone_subject(
+            connection,
+            source_id=subject_id,
+            subject_id=revoked_id,
+            active=False,
+            revoked_at=utc_storage(passkeys._NOW),
+        )
+        connection.exec_driver_sql(
+            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
+            "VALUES(?,?,?,?)",
+            (
+                str(other_household_id),
+                b"other-household",
+                "Asia/Singapore",
+                utc_storage(passkeys._NOW),
+            ),
+        )
+        _clone_subject(
+            connection,
+            source_id=subject_id,
+            subject_id=other_subject_id,
+            household_id=other_household_id,
+        )
+        for offset in range(130):
+            _insert_memory_record(
+                connection,
+                memory_id=UUID(int=10_000 + offset),
+                household_id=household_id,
+                subject_id=subject_id,
+                created_at=created_at,
+                valid_until=valid_until,
+            )
+        for memory_id, row_household, row_subject, deleted in (
+            (UUID(int=20_001), household_id, subject_id, True),
+            (UUID(int=20_002), household_id, inactive_id, False),
+            (UUID(int=20_003), household_id, revoked_id, False),
+            (UUID(int=20_004), other_household_id, other_subject_id, False),
+        ):
+            _insert_memory_record(
+                connection,
+                memory_id=memory_id,
+                household_id=row_household,
+                subject_id=row_subject,
+                created_at=created_at,
+                valid_until=valid_until,
+                deleted=deleted,
+            )
+
+    snapshots = _snapshots()
+    filters = MemoryFilter(
+        profile_id=subject_id,
+        kinds=("preference",),
+        sensitivity_bands=("personal",),
+        created_after=created_at - timedelta(microseconds=1),
+        created_before=created_at + timedelta(microseconds=1),
+        expires_before=valid_until + timedelta(microseconds=1),
+    )
+    statements: list[str] = []
+
+    def observe(
+        connection: object,
+        cursor: object,
+        statement: str,
+        parameters: object,
+        context: object,
+        executemany: bool,
+    ) -> None:
+        del connection, cursor, parameters, context, executemany
+        statements.append(statement)
+
+    sa.event.listen(migrated_database.engine, "before_cursor_execute", observe)
+    try:
+        async with AsyncUnitOfWorkFactory(migrated_database.engine)() as uow:
+            first = await uow.run_sync(
+                lambda tx: snapshots.select_memory_candidate_rows(
+                    tx,
+                    household_id,
+                    filters,
+                    None,
+                )
+            )
+            boundary = MemoryPageBoundary(
+                created_at=created_at,
+                memory_id=UUID(first[-1][0]),
+            )
+            second = await uow.run_sync(
+                lambda tx: snapshots.select_memory_candidate_rows(
+                    tx,
+                    household_id,
+                    filters,
+                    boundary,
+                )
+            )
+            await uow.rollback()
+    finally:
+        sa.event.remove(migrated_database.engine, "before_cursor_execute", observe)
+
+    assert type(first) is tuple and len(first) == 128
+    assert type(second) is tuple and len(second) == 2
+    assert all(
+        type(row) is tuple and len(row) == 2 and type(row[0]) is str and type(row[1]) is str
+        for row in first + second
+    )
+    assert [UUID(row[0]) for row in first + second] == [
+        UUID(int=10_000 + offset) for offset in range(130)
+    ]
+    assert all(row[1] == utc_storage(created_at) for row in first + second)
+    selects = [
+        statement for statement in statements if statement.lstrip().upper().startswith("SELECT")
+    ]
+    assert len(selects) == 2
+    assert not any(_projects_memory_or_proposal_body(statement) for statement in statements)
+    normalized = " ".join(selects[0].lower().split())
+    assert "select m.memory_id,m.created_at" in normalized
+    assert "content_json" not in normalized
+    assert "reason" not in normalized
+    assert "claim" not in normalized
+    assert "receipt" not in normalized
+
+
+async def test_candidate_rows_honor_safe_filters_and_empty_authorityless_projections(
+    migrated_database: Any,
+) -> None:
+    private_key = ec.generate_private_key(ec.SECP256R1())
+    household_id, subject_id = passkeys._seed_owner_and_passkey(
+        migrated_database.engine,
+        private_key,
+    )
+    created_at = passkeys._NOW - timedelta(days=1)
+    with migrated_database.engine.begin() as connection:
+        for offset, (kind, sensitivity, expiry) in enumerate(
+            (
+                ("preference", "public", None),
+                ("semantic", "household", passkeys._NOW + timedelta(days=1)),
+                ("preference", "personal", passkeys._NOW + timedelta(days=2)),
+                ("preference", "sensitive", passkeys._NOW + timedelta(days=3)),
+                ("preference", "restricted", passkeys._NOW + timedelta(days=4)),
+            )
+        ):
+            _insert_memory_record(
+                connection,
+                memory_id=UUID(int=30_000 + offset),
+                household_id=household_id,
+                subject_id=subject_id,
+                created_at=created_at + timedelta(seconds=offset),
+                kind=kind,
+                sensitivity=sensitivity,
+                valid_until=expiry,
+            )
+
+    snapshots = _snapshots()
+    async with AsyncUnitOfWorkFactory(migrated_database.engine)() as uow:
+        high = await uow.run_sync(
+            lambda tx: snapshots.select_memory_candidate_rows(
+                tx,
+                household_id,
+                MemoryFilter(
+                    profile_id=subject_id,
+                    kinds=("preference",),
+                    sensitivity_bands=("high",),
+                    created_after=created_at + timedelta(seconds=2),
+                    created_before=created_at + timedelta(seconds=5),
+                    expires_before=passkeys._NOW + timedelta(days=5),
+                ),
+                None,
+            )
+        )
+        review_empty = await uow.run_sync(
+            lambda tx: snapshots.select_memory_candidate_rows(
+                tx,
+                household_id,
+                MemoryFilter(review_before=passkeys._NOW),
+                None,
+            )
+        )
+        suspended_empty = await uow.run_sync(
+            lambda tx: snapshots.select_memory_candidate_rows(
+                tx,
+                household_id,
+                MemoryFilter(states=("suspended",)),
+                None,
+            )
+        )
+        await uow.rollback()
+    assert tuple(UUID(row[0]) for row in high) == (UUID(int=30_003), UUID(int=30_004))
+    assert review_empty == ()
+    assert suspended_empty == ()
+
+
+async def test_pending_direct_delete_uses_authenticated_actor_target_envelope(
+    migrated_database: Any,
+) -> None:
+    async with _owner_memory_runtime(migrated_database) as harness:
+        intent, idempotency_key, prepared = await _prepare(harness)
+        grant = await _verify(harness, prepared, idempotency_key)
+        receipt = await harness.owner.mutations.execute(
+            harness.context,
+            intent,
+            idempotency_key,
+            grant.step_up_grant_id,
+        )
+        assert receipt.outcome == "executed"
+        evidence = prepared.proposal.draft.child_decision_evidence
+        assert evidence is not None
+        memory_id = evidence.result_memory_id
+        assert type(memory_id) is UUID
+
+        principal = harness.context.principal
+        proposal_context = ProposalContext(
+            household_id=principal.household_id,
+            subject_id=principal.subject_id,
+            actor_subject_id=principal.subject_id,
+            session_id=principal.admin_session_id,
+            turn_id=uuid4(),
+        )
+        expected_version = 1
+        parameters = {
+            "subject_id": harness.child_id,
+            "memory_id": memory_id,
+            "expected_version": expected_version,
+        }
+        draft = MemoryActionDraft(
+            proposal_id=uuid4(),
+            schema_version="1.0",
+            action_name="memory.delete",
+            resource_type="memory",
+            resource_id=memory_id,
+            parameters_commitment=harness.actions.action_parameter_commitments.commit_private(
+                "action.parameters",
+                canonical_mapping_bytes(parameters),
+            ),
+            uncertainty_micros=0,
+            expires_at=harness.clock.now() + timedelta(minutes=2),
+            idempotency_key=uuid4(),
+            subject_id=harness.child_id,
+            memory_id=memory_id,
+            expected_version=expected_version,
+        )
+        async with harness.factory() as uow:
+            source_id = await harness.actions.local_action_sources.issue_in_uow(
+                uow,
+                proposal_context,
+                origin="admin",
+            )
+            await uow.commit()
+        harness.actions.action_provenance.attach_local(
+            draft,
+            proposal_context,
+            source_receipt_id=source_id,
+            origin="admin",
+        )
+        staged = await harness.actions.action_proposals.stage(draft, proposal_context)
+
+        async with harness.factory() as uow:
+            reloaded = await harness.actions.action_proposals.reload_validated_in_uow(
+                uow,
+                staged.proposal_id,
+            )
+            metadata = await harness.actions.memory_queries.load_metadata_in_uow(
+                uow,
+                memory_id,
+            )
+            await uow.rollback()
+        assert reloaded == staged
+        assert reloaded.status == "pending"
+        assert reloaded.validated.binding.subject_id == principal.subject_id
+        assert reloaded.validated.draft.subject_id == harness.child_id
+        assert reloaded.validated.binding.subject_id != reloaded.validated.draft.subject_id
+        assert reloaded.validated.draft.memory_id == memory_id
+        assert reloaded.validated.draft.expected_version == expected_version
+        assert metadata is not None
+        assert metadata.memory_id == memory_id
+        assert metadata.subject_id == harness.child_id
+        assert metadata.version == expected_version
+
+        memory_proposal_expiry = harness.clock.now() + timedelta(minutes=1)
+        with harness.database.engine.begin() as connection:
+            _insert_memory_proposal(
+                connection,
+                proposal_id=staged.proposal_id,
+                household_id=principal.household_id,
+                subject_id=harness.child_id,
+                actor_id=principal.subject_id,
+                target_memory_id=memory_id,
+                expected_memory_version=expected_version,
+                operation="delete",
+                status="pending",
+                created_at=harness.clock.now(),
+                expires_at=memory_proposal_expiry,
+            )
+
+        snapshots = _snapshots()
+        load_pending = snapshots.load_memory_pending_facts_in_uow
+        statements: list[str] = []
+        rollbacks = 0
+
+        def observe(
+            connection: object,
+            cursor: object,
+            statement: str,
+            parameters: object,
+            context: object,
+            executemany: bool,
+        ) -> None:
+            del connection, cursor, parameters, context, executemany
+            statements.append(statement)
+
+        def record_rollback(connection: object) -> None:
+            nonlocal rollbacks
+            del connection
+            rollbacks += 1
+
+        sa.event.listen(harness.database.engine, "before_cursor_execute", observe)
+        sa.event.listen(harness.database.engine, "rollback", record_rollback)
+        try:
+            async with harness.factory() as uow:
+                pending = await load_pending(
+                    uow,
+                    metadata,
+                    now=harness.clock.now(),
+                    action_proposals=harness.actions.action_proposals,
+                )
+                await uow.rollback()
+        finally:
+            sa.event.remove(harness.database.engine, "before_cursor_execute", observe)
+            sa.event.remove(harness.database.engine, "rollback", record_rollback)
+
+        assert type(pending).__name__ == "MemoryPendingFacts"
+        assert pending.pending_erasure is True
+        assert pending.pending_lifecycle_actions == 2
+        assert pending.next_change_at == memory_proposal_expiry
+        with pytest.raises(FrozenInstanceError):
+            pending.pending_erasure = False
+        assert rollbacks == 1
+        assert statements
+        assert not any(_is_dml(statement) for statement in statements)
+        assert not any(_projects_memory_or_proposal_body(statement) for statement in statements)
+
+
+async def test_pending_direct_delete_accepts_authenticated_subjectless_actor_target(
+    migrated_database: Any,
+) -> None:
+    async with _owner_memory_runtime(migrated_database) as harness:
+        intent, idempotency_key, prepared = await _prepare(harness)
+        grant = await _verify(harness, prepared, idempotency_key)
+        receipt = await harness.owner.mutations.execute(
+            harness.context,
+            intent,
+            idempotency_key,
+            grant.step_up_grant_id,
+        )
+        assert receipt.outcome == "executed"
+        evidence = prepared.proposal.draft.child_decision_evidence
+        assert evidence is not None and type(evidence.result_memory_id) is UUID
+        memory_id = evidence.result_memory_id
+        proposal_id = uuid4()
+        session_id = _seed_subjectless_conversation_session(harness)
+
+        (staged,) = await _stage_direct_deletes(
+            harness,
+            memory_id,
+            proposal_ids=(proposal_id,),
+            subjectless_actor=True,
+            origin="local",
+            session_id=session_id,
+        )
+        assert staged.proposal_id == proposal_id
+        assert staged.validated.binding.subject_id is None
+        assert staged.subject_authority_generation is None
+        draft = staged.validated.draft
+        assert type(draft) is MemoryActionDraft
+        assert draft.subject_id == harness.child_id
+        assert draft.memory_id == memory_id
+        assert draft.expected_version == 1
+
+        snapshots = _snapshots()
+        async with harness.factory() as uow:
+            metadata = await harness.actions.memory_queries.load_metadata_in_uow(
+                uow,
+                memory_id,
+            )
+            assert metadata is not None
+            pending = await snapshots.load_memory_pending_facts_in_uow(
+                uow,
+                metadata,
+                now=harness.clock.now(),
+                action_proposals=harness.actions.action_proposals,
+            )
+            await uow.rollback()
+
+        assert pending.pending_erasure is True
+        assert pending.pending_lifecycle_actions == 1
+        assert pending.next_change_at == staged.expires_at
+
+
+async def test_memory_proposal_pending_facts_are_exact_and_capture_future_boundaries(
+    migrated_database: Any,
+) -> None:
+    async with _owner_memory_runtime(migrated_database) as harness:
+        intent, idempotency_key, prepared = await _prepare(harness)
+        grant = await _verify(harness, prepared, idempotency_key)
+        await harness.owner.mutations.execute(
+            harness.context,
+            intent,
+            idempotency_key,
+            grant.step_up_grant_id,
+        )
+        evidence = prepared.proposal.draft.child_decision_evidence
+        assert evidence is not None and type(evidence.result_memory_id) is UUID
+        memory_id = evidence.result_memory_id
+        principal = harness.context.principal
+        now = harness.clock.now()
+        other_memory_id = uuid4()
+        other_household_id, other_subject_id = uuid4(), uuid4()
+        with harness.database.engine.begin() as connection:
+            _insert_memory_record(
+                connection,
+                memory_id=other_memory_id,
+                household_id=principal.household_id,
+                subject_id=harness.child_id,
+                created_at=now - timedelta(days=1),
+            )
+            connection.exec_driver_sql(
+                "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
+                "VALUES(?,?,?,?)",
+                (
+                    str(other_household_id),
+                    b"other-household",
+                    "Asia/Singapore",
+                    utc_storage(now),
+                ),
+            )
+            _clone_subject(
+                connection,
+                source_id=principal.subject_id,
+                subject_id=other_subject_id,
+                household_id=other_household_id,
+            )
+            other_household_memory = uuid4()
+            _insert_memory_record(
+                connection,
+                memory_id=other_household_memory,
+                household_id=other_household_id,
+                subject_id=other_subject_id,
+                created_at=now - timedelta(days=1),
+            )
+            cases = (
+                # Included at creation equality; replace does not imply erasure.
+                (
+                    principal.household_id,
+                    harness.child_id,
+                    memory_id,
+                    1,
+                    "replace",
+                    "pending",
+                    now,
+                    now + timedelta(seconds=20),
+                ),
+                # Included delete supplies pending erasure.
+                (
+                    principal.household_id,
+                    harness.child_id,
+                    memory_id,
+                    1,
+                    "delete",
+                    "pending",
+                    now,
+                    now + timedelta(seconds=30),
+                ),
+                # Future creation is excluded from count but is a time boundary.
+                (
+                    principal.household_id,
+                    harness.child_id,
+                    memory_id,
+                    1,
+                    "replace",
+                    "pending",
+                    now + timedelta(seconds=10),
+                    now + timedelta(seconds=40),
+                ),
+                # Old version.
+                (
+                    principal.household_id,
+                    harness.child_id,
+                    memory_id,
+                    2,
+                    "delete",
+                    "pending",
+                    now,
+                    now + timedelta(seconds=40),
+                ),
+                # Wrong target.
+                (
+                    principal.household_id,
+                    harness.child_id,
+                    other_memory_id,
+                    1,
+                    "delete",
+                    "pending",
+                    now,
+                    now + timedelta(seconds=40),
+                ),
+                # Wrong target subject.
+                (
+                    principal.household_id,
+                    principal.subject_id,
+                    memory_id,
+                    1,
+                    "delete",
+                    "pending",
+                    now,
+                    now + timedelta(seconds=40),
+                ),
+                # Wrong household.
+                (
+                    other_household_id,
+                    other_subject_id,
+                    other_household_memory,
+                    1,
+                    "delete",
+                    "pending",
+                    now,
+                    now + timedelta(seconds=40),
+                ),
+                # Closed proposal.
+                (
+                    principal.household_id,
+                    harness.child_id,
+                    memory_id,
+                    1,
+                    "delete",
+                    "approved",
+                    now - timedelta(seconds=1),
+                    now + timedelta(seconds=40),
+                ),
+                # Expiry equality is excluded.
+                (
+                    principal.household_id,
+                    harness.child_id,
+                    memory_id,
+                    1,
+                    "delete",
+                    "pending",
+                    now - timedelta(seconds=10),
+                    now,
+                ),
+            )
+            for case in cases:
+                _insert_memory_proposal(
+                    connection,
+                    proposal_id=uuid4(),
+                    household_id=case[0],
+                    subject_id=case[1],
+                    actor_id=principal.subject_id,
+                    target_memory_id=case[2],
+                    expected_memory_version=case[3],
+                    operation=case[4],
+                    status=case[5],
+                    created_at=case[6],
+                    expires_at=case[7],
+                )
+            _insert_memory_proposal(
+                connection,
+                proposal_id=uuid4(),
+                household_id=principal.household_id,
+                subject_id=harness.child_id,
+                actor_id=principal.subject_id,
+                target_memory_id=None,
+                expected_memory_version=None,
+                operation="create",
+                status="pending",
+                created_at=now,
+                expires_at=now + timedelta(seconds=40),
+            )
+            for offset in range(129):
+                _insert_memory_proposal(
+                    connection,
+                    proposal_id=UUID(int=600_000 + offset),
+                    household_id=principal.household_id,
+                    subject_id=harness.child_id,
+                    actor_id=principal.subject_id,
+                    target_memory_id=memory_id,
+                    expected_memory_version=1,
+                    operation="replace",
+                    status="pending",
+                    created_at=now + timedelta(seconds=15),
+                    expires_at=now + timedelta(seconds=50),
+                )
+
+        statements: list[str] = []
+
+        def observe(
+            connection: object,
+            cursor: object,
+            statement: str,
+            parameters: object,
+            context: object,
+            executemany: bool,
+        ) -> None:
+            del connection, cursor, parameters, context, executemany
+            statements.append(" ".join(statement.lower().split()))
+
+        sa.event.listen(harness.database.engine, "before_cursor_execute", observe)
+        async with harness.factory() as uow:
+            try:
+                metadata = await harness.actions.memory_queries.load_metadata_in_uow(uow, memory_id)
+                assert metadata is not None
+                pending = await _snapshots().load_memory_pending_facts_in_uow(
+                    uow,
+                    metadata,
+                    now=now,
+                    action_proposals=harness.actions.action_proposals,
+                )
+                await uow.rollback()
+            finally:
+                sa.event.remove(harness.database.engine, "before_cursor_execute", observe)
+        assert pending.pending_lifecycle_actions == 2
+        assert pending.pending_erasure is True
+        assert pending.next_change_at == now + timedelta(seconds=10)
+        proposal_batches = [
+            statement
+            for statement in statements
+            if statement.startswith("select proposal_id,household_id,subject_id,target_memory_id")
+        ]
+        assert len(proposal_batches) >= 2
+
+
+async def test_direct_delete_scan_has_no_raw_cap_and_fails_on_sixty_fifth_exact_item(
+    migrated_database: Any,
+) -> None:
+    async with _owner_memory_runtime(migrated_database) as harness:
+        intent, idempotency_key, prepared = await _prepare(harness)
+        grant = await _verify(harness, prepared, idempotency_key)
+        await harness.owner.mutations.execute(
+            harness.context,
+            intent,
+            idempotency_key,
+            grant.step_up_grant_id,
+        )
+        evidence = prepared.proposal.draft.child_decision_evidence
+        assert evidence is not None and type(evidence.result_memory_id) is UUID
+        memory_id = evidence.result_memory_id
+        stale_ids = tuple(UUID(int=100_000 + offset) for offset in range(129))
+        wrong_subject_id = UUID(int=200_000)
+        closed_id = UUID(int=200_001)
+        await _stage_direct_deletes(
+            harness,
+            memory_id,
+            proposal_ids=stale_ids,
+            expected_version=2,
+        )
+        await _stage_direct_deletes(
+            harness,
+            memory_id,
+            proposal_ids=(wrong_subject_id,),
+            target_subject_id=harness.context.principal.subject_id,
+        )
+        await _stage_direct_deletes(
+            harness,
+            memory_id,
+            proposal_ids=(closed_id,),
+        )
+        with harness.database.engine.begin() as connection:
+            connection.exec_driver_sql(
+                "UPDATE action_proposals SET status='expired' WHERE id=?",
+                (str(closed_id),),
+            )
+        first_qualifying_id = UUID(int=300_000)
+        await _stage_direct_deletes(
+            harness,
+            memory_id,
+            proposal_ids=(first_qualifying_id,),
+        )
+
+        async with harness.factory() as uow:
+            metadata = await harness.actions.memory_queries.load_metadata_in_uow(uow, memory_id)
+            assert metadata is not None
+            statements: list[str] = []
+
+            def observe(
+                connection: object,
+                cursor: object,
+                statement: str,
+                parameters: object,
+                context: object,
+                executemany: bool,
+            ) -> None:
+                del connection, cursor, parameters, context, executemany
+                statements.append(" ".join(statement.lower().split()))
+
+            sa.event.listen(harness.database.engine, "before_cursor_execute", observe)
+            try:
+                pending = await _snapshots().load_memory_pending_facts_in_uow(
+                    uow,
+                    metadata,
+                    now=harness.clock.now(),
+                    action_proposals=harness.actions.action_proposals,
+                )
+            finally:
+                sa.event.remove(harness.database.engine, "before_cursor_execute", observe)
+            await uow.rollback()
+        assert pending.pending_lifecycle_actions == 1
+        assert pending.pending_erasure is True
+        assert pending.next_change_at == harness.clock.now() + timedelta(minutes=5)
+        candidate_batches = [
+            statement
+            for statement in statements
+            if statement.startswith("select id from action_proposals")
+        ]
+        assert len(candidate_batches) >= 2
+
+        with harness.database.engine.begin() as connection:
+            connection.exec_driver_sql(
+                "UPDATE action_proposals SET status='expired' WHERE id>=? AND id<=?",
+                (str(stale_ids[0]), str(stale_ids[-1])),
+            )
+        qualifying_ids = tuple(UUID(int=300_001 + offset) for offset in range(63))
+        await _stage_direct_deletes(
+            harness,
+            memory_id,
+            proposal_ids=qualifying_ids,
+        )
+        async with harness.factory() as uow:
+            pending = await _snapshots().load_memory_pending_facts_in_uow(
+                uow,
+                metadata,
+                now=harness.clock.now(),
+                action_proposals=harness.actions.action_proposals,
+            )
+            await uow.rollback()
+        assert pending.pending_lifecycle_actions == 64
+        assert pending.pending_erasure is True
+
+        await _stage_direct_deletes(
+            harness,
+            memory_id,
+            proposal_ids=(UUID(int=400_000),),
+        )
+        async with harness.factory() as uow:
+            with pytest.raises(ValueError, match="pending.*64|64.*pending"):
+                await _snapshots().load_memory_pending_facts_in_uow(
+                    uow,
+                    metadata,
+                    now=harness.clock.now(),
+                    action_proposals=harness.actions.action_proposals,
+                )
+            await uow.rollback()
+
+
+async def test_direct_delete_future_start_and_index_envelope_contradiction(
+    migrated_database: Any,
+) -> None:
+    async with _owner_memory_runtime(migrated_database) as harness:
+        intent, idempotency_key, prepared = await _prepare(harness)
+        grant = await _verify(harness, prepared, idempotency_key)
+        await harness.owner.mutations.execute(
+            harness.context,
+            intent,
+            idempotency_key,
+            grant.step_up_grant_id,
+        )
+        evidence = prepared.proposal.draft.child_decision_evidence
+        assert evidence is not None and type(evidence.result_memory_id) is UUID
+        memory_id = evidence.result_memory_id
+        future_id, contradictory_id = UUID(int=500_000), UUID(int=500_001)
+        await _stage_direct_deletes(
+            harness,
+            memory_id,
+            proposal_ids=(future_id,),
+            expires_in=timedelta(seconds=20),
+        )
+        now = harness.clock.now()
+        with harness.database.engine.begin() as connection:
+            connection.exec_driver_sql(
+                "UPDATE action_proposals SET created_at=? WHERE id=?",
+                (utc_storage(now + timedelta(seconds=10)), str(future_id)),
+            )
+        async with harness.factory() as uow:
+            metadata = await harness.actions.memory_queries.load_metadata_in_uow(uow, memory_id)
+            assert metadata is not None
+            pending = await _snapshots().load_memory_pending_facts_in_uow(
+                uow,
+                metadata,
+                now=now,
+                action_proposals=harness.actions.action_proposals,
+            )
+            await uow.rollback()
+        assert pending.pending_lifecycle_actions == 0
+        assert pending.pending_erasure is False
+        assert pending.next_change_at == now + timedelta(seconds=10)
+
+        await _stage_direct_deletes(
+            harness,
+            memory_id,
+            proposal_ids=(contradictory_id,),
+        )
+        with harness.database.engine.begin() as connection:
+            connection.exec_driver_sql(
+                "UPDATE action_proposals SET policy_version='contradictory' WHERE id=?",
+                (str(contradictory_id),),
+            )
+        async with harness.factory() as uow:
+            with pytest.raises(PermissionError, match="action_(binding|proposal)"):
+                await _snapshots().load_memory_pending_facts_in_uow(
+                    uow,
+                    metadata,
+                    now=now,
+                    action_proposals=harness.actions.action_proposals,
+                )
+            await uow.rollback()
+
+
+async def test_snapshot_boundaries_reject_constructed_invalid_values(
+    migrated_database: Any,
+) -> None:
+    snapshots = _snapshots()
+    now = passkeys._NOW
+    exact = snapshots.MemoryPendingFacts(
+        pending_erasure=False,
+        pending_lifecycle_actions=0,
+        next_change_at=None,
+    )
+    assert type(exact) is snapshots.MemoryPendingFacts
+    with pytest.raises(FrozenInstanceError):
+        exact.pending_lifecycle_actions = 1
+    for values in (
+        {"pending_erasure": 0, "pending_lifecycle_actions": 0, "next_change_at": None},
+        {"pending_erasure": False, "pending_lifecycle_actions": True, "next_change_at": None},
+        {"pending_erasure": False, "pending_lifecycle_actions": -1, "next_change_at": None},
+        {"pending_erasure": False, "pending_lifecycle_actions": 65, "next_change_at": None},
+        {
+            "pending_erasure": False,
+            "pending_lifecycle_actions": 0,
+            "next_change_at": now.replace(tzinfo=None),
+        },
+    ):
+        with pytest.raises((TypeError, ValueError)):
+            snapshots.MemoryPendingFacts(**values)
+
+    private_key = ec.generate_private_key(ec.SECP256R1())
+    household_id, _subject_id = passkeys._seed_owner_and_passkey(
+        migrated_database.engine,
+        private_key,
+    )
+    async with AsyncUnitOfWorkFactory(migrated_database.engine)() as uow:
+        for invalid in (0, 129, True):
+            with pytest.raises((TypeError, ValueError)):
+                await uow.run_sync(
+                    lambda tx, invalid=invalid: snapshots.select_memory_candidate_rows(
+                        tx,
+                        household_id,
+                        MemoryFilter(),
+                        None,
+                        batch_size=invalid,
+                    )
+                )
+        await uow.rollback()

## tests/integration/actions/test_action_repository.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/integration/actions/test_action_repository.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/actions/test_action_repository.py
index 7d0b3f0..3db3edf 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-memory-readers-review-before/tests/integration/actions/test_action_repository.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/actions/test_action_repository.py
@@ -1,18 +1,20 @@
 from __future__ import annotations
 
+from dataclasses import replace
 from datetime import UTC, datetime, timedelta
 from types import SimpleNamespace
 from typing import cast
 from uuid import UUID, uuid4, uuid5
 
 import pytest
+import sqlalchemy as sa
 from sqlalchemy.exc import IntegrityError
 from tuntun_contracts.actions import (
     ActionBinding,
     ActionReceipt,
     TimerCreateActionDraft,
     ValidatedActionProposal,
 )
 from tuntun_contracts.audit import AuditDraft
 from tuntun_contracts.base import Commitment
 from tuntun_contracts.memory import ProposalContext
@@ -20,20 +22,23 @@ from tuntun_contracts.policy import (
     AssuranceLevel,
     AuthContext,
     AuthenticationRequest,
     AuthenticationResponse,
 )
 from tuntun_core.adapters.sqlcipher.action_claim_repositories import (
     action_claim_repository_facades,
 )
 from tuntun_core.adapters.sqlcipher.action_proposal_crypto import ActionProposalCrypto
 from tuntun_core.adapters.sqlcipher.action_repositories import (
+    SqlActionProposalRepository,
+    _pack_action_proposal_values,
+    _unpack_action_proposal_row,
     action_receipt_repository_facades,
     action_repository_facades,
 )
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
 from tuntun_core.adapters.sqlcipher.subject_revocation_effect_repository import (
     SubjectRevocationEffectRepository,
 )
 from tuntun_core.adapters.sqlcipher.subject_revocation_outbox_repository import (
     SubjectRevocationOutboxRepository,
 )
@@ -59,20 +64,72 @@ from tuntun_core.services.identity.subject_revocation_handlers import (
 )
 from tuntun_core.services.policy.action_registry import ActionRegistry
 from tuntun_core.services.storage_time import utc_storage
 from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWorkFactory
 
 from tests.identity_support import task1_test_identity_keys
 
 _NOW = datetime(2026, 9, 4, 20, 0, tzinfo=UTC)
 
 
+def test_action_proposal_row_scalar_codec_is_exact_and_closed() -> None:
+    packed = _pack_action_proposal_values(
+        {
+            "none": None,
+            "text": "value",
+            "integer": 7,
+            "bytes": b"bytes",
+            "bytearray": bytearray(b"bytearray"),
+            "memoryview": memoryview(b"memoryview"),
+        }
+    )
+    assert type(packed) is bytes
+    assert _unpack_action_proposal_row(packed) == {
+        "none": None,
+        "text": "value",
+        "integer": 7,
+        "bytes": b"bytes",
+        "bytearray": b"bytearray",
+        "memoryview": b"memoryview",
+    }
+
+    for row in (
+        {"bool": True},
+        {"object": object()},
+        cast(dict[str, object], {1: "non-string-key"}),
+    ):
+        with pytest.raises(ValueError, match="action proposal row"):
+            _pack_action_proposal_values(row)
+
+
+@pytest.mark.parametrize(
+    "packed",
+    (
+        b"",
+        b"{",
+        b"{}",
+        b'[["key","n"],["key","n"]]',
+        b'[["key","unknown","value"]]',
+        b'[["key","b","!"]]',
+        b'[["key","b","AB=="]]',
+        b'[["key","i",true]]',
+        b'[["key","s",7]]',
+        b'[["key","n",null]]',
+        b"[\xff]",
+        b"x" * 1_000_001,
+    ),
+)
+def test_action_proposal_row_scalar_codec_rejects_malformed_payloads(packed: bytes) -> None:
+    with pytest.raises(ValueError, match="packed action proposal row"):
+        _unpack_action_proposal_row(packed)
+
+
 class _Clock:
     def __init__(self, now: datetime = _NOW) -> None:
         self._now = now
 
     def now(self) -> datetime:
         return self._now
 
     def monotonic(self) -> float:
         return self._now.timestamp()
 
@@ -272,20 +329,96 @@ async def test_action_proposal_repository_round_trips_exact_encrypted_row(
         row = connection.exec_driver_sql(
             "SELECT draft_ciphertext,draft_nonce,wrapped_dek,"
             "parameter_commitment_hmac,draft_commitment_hmac,"
             "provenance_commitment_hmac FROM action_proposals WHERE id=?",
             (str(candidate.proposal_id),),
         ).one()
     assert b"chai" not in bytes(row[0])
     assert tuple(len(bytes(value)) for value in row[1:]) == (24, 48, 32, 32, 32)
 
 
+@pytest.mark.asyncio
+async def test_action_proposal_repository_lock_retains_missing_id_error(
+    migrated_sqlcipher_engine,
+) -> None:
+    engine = migrated_sqlcipher_engine.engine
+    missing_id = uuid4()
+    factory = AsyncUnitOfWorkFactory(engine, action_repository_facades())
+    try:
+        async with factory() as uow:
+            with pytest.raises(KeyError) as caught:
+                await uow.action_proposals.lock(missing_id)
+            assert caught.value.args == (missing_id,)
+            await uow.rollback()
+    finally:
+        await factory.aclose()
+
+
+@pytest.mark.asyncio
+async def test_action_proposal_repository_repeated_locks_use_registered_scalar_handoff(
+    migrated_sqlcipher_engine,
+) -> None:
+    engine = migrated_sqlcipher_engine.engine
+    household_id, subject_id, session_id = _seed_authority(engine)
+    candidates = tuple(_persisted(household_id, subject_id, session_id) for _index in range(130))
+    factory = AsyncUnitOfWorkFactory(engine, action_repository_facades())
+    try:
+        async with factory() as uow:
+            for candidate in candidates:
+                await uow.action_proposals.insert(candidate)
+            await uow.commit()
+
+        statements: list[str] = []
+
+        def observe(
+            connection: object,
+            cursor: object,
+            statement: str,
+            parameters: object,
+            context: object,
+            executemany: bool,
+        ) -> None:
+            del connection, cursor, parameters, context, executemany
+            statements.append(statement)
+
+        async with factory() as uow:
+            assert type(uow.action_proposals) is SqlActionProposalRepository
+            changed = await uow.run_sync(
+                lambda tx: (
+                    tx.exec_driver_sql(
+                        "UPDATE action_proposals SET policy_version=? WHERE id=?",
+                        ("phase1-v2", str(candidates[0].proposal_id)),
+                    ).rowcount
+                )
+            )
+            assert changed == 1
+            sa.event.listen(engine, "before_cursor_execute", observe)
+            try:
+                loaded_values = []
+                for candidate in candidates:
+                    loaded_values.append(await uow.action_proposals.lock(candidate.proposal_id))
+                loaded = tuple(loaded_values)
+            finally:
+                sa.event.remove(engine, "before_cursor_execute", observe)
+            await uow.rollback()
+        expected = (replace(candidates[0], policy_version="phase1-v2"), *candidates[1:])
+        assert loaded == expected
+        assert len(statements) == 130
+        assert all(statement.lstrip().upper().startswith("SELECT") for statement in statements)
+
+        async with factory() as uow:
+            assert await uow.action_proposals.lock(candidates[0].proposal_id) == candidates[0]
+            await uow.rollback()
+    finally:
+        await factory.aclose()
+
+
 @pytest.mark.asyncio
 async def test_action_proposal_repository_enforces_exact_scoped_idempotency(
     migrated_sqlcipher_engine,
 ) -> None:
     engine = migrated_sqlcipher_engine.engine
     household_id, subject_id, session_id = _seed_authority(engine)
     first = _persisted(household_id, subject_id, session_id)
     conflict = _persisted(
         household_id,
         subject_id,
@@ -359,20 +492,63 @@ async def test_action_proposal_repository_rejects_noncanonical_uuid_storage(
                 (str(candidate.turn_id).upper(), str(candidate.proposal_id)),
             )
         async with factory() as uow:
             with pytest.raises(ValueError, match="row UUID"):
                 await uow.action_proposals.lock(candidate.proposal_id)
             await uow.rollback()
     finally:
         await factory.aclose()
 
 
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    ("column", "value", "reason"),
+    (
+        ("draft_nonce", b"short", "row blob"),
+        ("policy_version", "", "row text"),
+    ),
+)
+async def test_action_proposal_repository_rejects_malformed_blob_or_text_storage(
+    migrated_sqlcipher_engine,
+    column: str,
+    value: object,
+    reason: str,
+) -> None:
+    engine = migrated_sqlcipher_engine.engine
+    household_id, subject_id, session_id = _seed_authority(engine)
+    candidate = _persisted(household_id, subject_id, session_id)
+    factory = AsyncUnitOfWorkFactory(engine, action_repository_facades())
+    try:
+        async with factory() as uow:
+            await uow.action_proposals.insert(candidate)
+            await uow.commit()
+        with engine.begin() as connection:
+            connection.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
+            if column == "draft_nonce":
+                connection.exec_driver_sql(
+                    "UPDATE action_proposals SET draft_nonce=? WHERE id=?",
+                    (value, str(candidate.proposal_id)),
+                )
+            else:
+                assert column == "policy_version"
+                connection.exec_driver_sql(
+                    "UPDATE action_proposals SET policy_version=? WHERE id=?",
+                    (value, str(candidate.proposal_id)),
+                )
+        async with factory() as uow:
+            with pytest.raises(ValueError, match=reason):
+                await uow.action_proposals.lock(candidate.proposal_id)
+            await uow.rollback()
+    finally:
+        await factory.aclose()
+
+
 def _receipt(
     candidate: PersistedActionProposal,
     *,
     reason_code: str = "timer_created",
     occurred_at: datetime = _NOW,
 ):
     return ActionReceipt(
         receipt_id=uuid4(),
         proposal_id=candidate.proposal_id,
         household_id=candidate.household_id,
