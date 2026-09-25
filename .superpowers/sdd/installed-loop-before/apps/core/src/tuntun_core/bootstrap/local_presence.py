from __future__ import annotations

from typing import cast

from tuntun_contracts.ports import ClockPort
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.services.audit.ledger import AsyncAuditLedger
from tuntun_core.services.auth.local_presence import (
    LocalPresenceKeychainAuthority,
    LocalPresenceService,
)
from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWorkFactory


def build_local_presence_service(
    *,
    async_uow_factory: AsyncUnitOfWorkFactory,
    clock: ClockPort,
    keys: Task1IdentityKeyBundle,
    audit: AsyncAuditLedger,
) -> LocalPresenceService:
    return LocalPresenceService(
        cast(IdentityUnitOfWorkFactory, async_uow_factory),
        clock,
        LocalPresenceKeychainAuthority(keys.receipt.root_key, key_id=keys.receipt.key_id),
        audit,
        audit_root=keys.audit_payload.root_key,
        audit_key_id=keys.audit_payload.key_id,
    )
