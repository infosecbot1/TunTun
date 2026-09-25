from __future__ import annotations

from types import TracebackType
from typing import Literal
from uuid import UUID

from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.native_terminal import preserve
from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import (
    closed_owner_identity_projection_in_tx,
    closed_owner_projection_in_tx,
)
from tuntun_core.deploy.installation_ownership import (
    InstalledOwnershipContext,
    _PositiveLease,
    installed_ownership_context,
    require_intent_binding,
)
from tuntun_core.deploy.lifecycle import ReleaseLayout
from tuntun_core.deploy.ownership_store import (
    INTENT_DOMAIN,
    READY_DOMAIN,
    LockedOwnershipStore,
    verify_record,
)
from tuntun_core.services.auth.owner_lockout_records import (
    OwnerLockoutScope,
    scope_from_authenticated_installation,
)
from tuntun_core.services.identity.installation_ownership import (
    OwnershipFence,
    OwnershipIntent,
    OwnershipReady,
)


class _ClosedEnrollmentPositiveLease(_PositiveLease):
    def __init__(self, owner: _ClosedEnrollmentLease, layout: ReleaseLayout) -> None:
        super().__init__(layout.database)
        self._owner = owner


class _ClosedEnrollmentLease:
    def __init__(
        self,
        layout: ReleaseLayout,
        factory: AsyncUnitOfWorkFactory,
        provenance: Literal["installed_intact", "offline_fixture"],
    ) -> None:
        self._positive = _ClosedEnrollmentPositiveLease(self, layout)
        self._layout = layout
        self._factory = factory
        self._provenance = provenance
        self._store: LockedOwnershipStore | None = None
        self._original: AsyncUnitOfWork | None = None

    @property
    def quarantined(self) -> bool:
        return self._positive.quarantined

    @property
    def _denied(self) -> bool:
        return self._positive._denied

    @_denied.setter
    def _denied(self, value: bool) -> None:
        self._positive._denied = value

    def retain_unreleased(self, originals: tuple[object, ...]) -> None:
        self._positive.retain_unreleased(originals)

    def __enter__(self) -> _ClosedEnrollmentLease:
        self._store = self._positive.__enter__()
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        try:
            return self._positive.__exit__(kind, error, traceback)
        except BaseException as cleanup:
            if error is None:
                raise
            preserve(error, cleanup)
            raise error.with_traceback(error.__traceback__) from None

    def bind_original(self, original: AsyncUnitOfWork) -> None:
        if type(original) is not AsyncUnitOfWork:
            raise TypeError("owner_lockout_exact_original_required")
        if self._original is not None and not self._original.terminal_release_complete:
            raise RuntimeError("owner_lockout_original_cleanup_incomplete")
        if self._denied or self._store is None or self._factory.terminal_cleanup_quarantined:
            raise RuntimeError("owner_lockout_lease_unavailable")
        self._original = original

    async def require_current_scope_in_uow(
        self,
        uow: AsyncUnitOfWork,
        *,
        household_id: UUID,
        owner_subject_id: UUID,
    ) -> OwnerLockoutScope:
        if type(uow) is not AsyncUnitOfWork:
            raise TypeError("owner_lockout_exact_original_required")
        if any(
            type(identifier) is not UUID or identifier.int == 0
            for identifier in (household_id, owner_subject_id)
        ):
            raise TypeError("owner_lockout_exact_identity_required")
        if uow is not self._original or self._store is None or self._denied:
            raise PermissionError("owner_lockout_original_scope_required")
        # Resolve native account/key authority on the caller, never the SQL worker.
        context = installed_ownership_context(self._layout)
        intent, fence = read_closed_enrollment_records_locked(self._store, context)
        household = str(household_id)
        owner = str(owner_subject_id)
        generations = await uow.run_sync(
            lambda tx: closed_owner_identity_projection_in_tx(
                tx,
                self._layout.database,
                intent.canonical(),
                intent.digest(),
                fence.first_operation_id,
                household_id=household,
                owner_subject_id=owner,
            )
        )
        return scope_from_authenticated_installation(
            intent,
            enrollment_closure_id=fence.first_operation_id,
            household_id=household,
            owner_subject_id=owner,
            owner_generation=generations[0],
            profile_version=generations[1],
            subject_authority_generation=generations[2],
            execution_provenance=self._provenance,
        )

    async def require_scope_in_uow(
        self,
        uow: AsyncUnitOfWork,
        expected: OwnerLockoutScope,
    ) -> None:
        if uow is not self._original or self._store is None or self._denied:
            raise PermissionError("owner_lockout_original_scope_required")
        # Native account/key context is resolved on caller side, never inside SQL.
        context = installed_ownership_context(self._layout)
        intent, fence = read_closed_enrollment_records_locked(self._store, context)
        generations = await uow.run_sync(
            lambda tx: closed_owner_projection_in_tx(
                tx,
                self._layout.database,
                intent.canonical(),
                intent.digest(),
                fence.first_operation_id,
                expected,
            )
        )
        actual = scope_from_authenticated_installation(
            intent,
            enrollment_closure_id=fence.first_operation_id,
            household_id=expected.household_id,
            owner_subject_id=expected.owner_subject_id,
            owner_generation=generations[0],
            profile_version=generations[1],
            subject_authority_generation=generations[2],
            execution_provenance=self._provenance,
        )
        if actual != expected:
            raise PermissionError("owner_lockout_complete_scope_mismatch")

    async def close_original(
        self,
        original: AsyncUnitOfWork,
        primary: BaseException | None,
    ) -> BaseException | None:
        if original is not self._original:
            raise RuntimeError("owner_lockout_original_custody_mismatch")
        for _ in range(3):
            if original.terminal_release_complete:
                break
            try:
                await original.aclose()
            except BaseException as error:
                primary = preserve(primary, error)
        if not original.terminal_release_complete:
            # Strong ownership precedes validators/diagnostics and never releases
            # the registered _PositiveLease's filesystem lock on failure.
            self._denied = True
            self._factory._terminal_quarantine_original = original
            if primary is None:
                primary = RuntimeError("owner_lockout_original_cleanup_incomplete")
            try:
                self._factory.quarantine_original_uow(original)
            except BaseException as error:
                primary = preserve(primary, error)
        return primary


class ClosedEnrollmentAuthority:
    def __init__(
        self,
        layout: ReleaseLayout,
        factory: AsyncUnitOfWorkFactory,
        *,
        execution_provenance: Literal["installed_intact", "offline_fixture"],
    ) -> None:
        if type(factory) is not AsyncUnitOfWorkFactory or type(layout) is not ReleaseLayout:
            raise TypeError("owner_lockout_exact_composition_required")
        if execution_provenance not in {"installed_intact", "offline_fixture"}:
            raise ValueError("owner_lockout_provenance_invalid")
        self._layout, self._factory, self._provenance = layout, factory, execution_provenance

    def require_uow_factory(self, factory: object) -> None:
        if factory is not self._factory:
            raise TypeError("owner_lockout_scope_factory_mismatch")

    def acquire(self) -> _ClosedEnrollmentLease:
        if self._factory.terminal_cleanup_quarantined:
            raise RuntimeError("sqlcipher_terminal_cleanup_quarantined")
        return _ClosedEnrollmentLease(self._layout, self._factory, self._provenance)


def read_closed_enrollment_records_locked(
    store: LockedOwnershipStore, context: InstalledOwnershipContext
) -> tuple[OwnershipIntent, OwnershipFence]:
    raw_intent = store.read("intent.json")
    raw_ready = store.read("ready.json")
    if raw_intent is None or raw_ready is None:
        raise PermissionError("owner_lockout_installation_records_required")
    intent_payload = verify_record(raw_intent, INTENT_DOMAIN, context.public_der)
    intent = OwnershipIntent.model_validate_json(intent_payload)
    if intent.canonical() != intent_payload:
        raise PermissionError("ownership_intent_invalid")
    require_intent_binding(intent, context)
    ready_payload = verify_record(raw_ready, READY_DOMAIN, context.public_der)
    ready = OwnershipReady.model_validate_json(ready_payload)
    expected = OwnershipReady(
        schema_version="tuntun.installation-ownership.ready.v1",
        intent_sha256=intent.digest(),
        installation_epoch=intent.installation_epoch,
        database_genesis_id=intent.database_genesis_id,
    )
    if ready != expected or ready.canonical() != ready_payload:
        raise PermissionError("ownership_ready_invalid")
    fence = store.require_fenced()
    if fence.reason != "enrolled":
        raise PermissionError("owner_lockout_intact_installation_required")
    return intent, fence
