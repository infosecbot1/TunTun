from __future__ import annotations

from datetime import datetime
from types import TracebackType
from typing import TYPE_CHECKING, Literal, Protocol, Self
from uuid import UUID

from tuntun_contracts.actions import ActionBinding, ActionReceipt
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_core.services.auth.dpop import LoopbackDpopVerification
from tuntun_core.services.auth.owner_lockout_records import (
    OwnerLockoutLoginEvidenceV1,
    OwnerLockoutQualificationV1,
    OwnerLockoutRun,
    OwnerLockoutRunView,
    OwnerLockoutScope,
    RetirementReceipt,
    RetirementSelection,
    RetirementSnapshot,
)
from tuntun_core.services.auth.persistence import (
    WebAuthnChallengeRecord,
    WebAuthnChallengeRepositoryPort,
    WebAuthnCredentialRecord,
    WebAuthnCredentialRepositoryPort,
)
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
from tuntun_core.services.transactions.protocols import TransactionOutcome

if TYPE_CHECKING:
    from tuntun_core.services.actions.claims import ActionExecutionClaim


class OwnerLockoutClaimsPort(Protocol):
    async def get_by_proposal(self, proposal_id: UUID) -> ActionExecutionClaim | None: ...


class OwnerLockoutReceiptsPort(Protocol):
    async def get_by_proposal(self, proposal_id: UUID) -> ActionReceipt: ...


class OwnerLockoutRepositoryPort(Protocol):
    async def find_session_run_in_uow(self, admin_session_id: UUID) -> OwnerLockoutRun | None: ...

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
    ) -> OwnerLockoutLoginEvidenceV1 | None: ...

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
    ) -> OwnerLockoutQualificationV1: ...

    async def require_qualification_in_uow(
        self, run: OwnerLockoutRun
    ) -> OwnerLockoutQualificationV1: ...
    async def require_current_qualification_in_uow(
        self, scope: OwnerLockoutScope, *, now: datetime
    ) -> OwnerLockoutQualificationV1: ...

    async def find_replacement_credential_in_uow(
        self, credential_id: UUID
    ) -> OwnerLockoutRun | None: ...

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
    ) -> OwnerLockoutLoginEvidenceV1: ...

    async def require_reservation_scope_in_uow(self, scope: OwnerLockoutScope) -> int: ...

    async def find_reservation_request_in_uow(
        self,
        *,
        installation_epoch_id: UUID,
        idempotency_key: UUID,
    ) -> OwnerLockoutRun | None: ...

    async def require_reservation_bundle_in_uow(
        self, run: OwnerLockoutRun, *, now: datetime
    ) -> WebAuthnChallengeRecord: ...

    async def insert_reserved_in_uow(
        self,
        run: OwnerLockoutRun,
        snapshot: RetirementSnapshot,
        challenge: WebAuthnChallengeRecord,
        *,
        now: datetime,
    ) -> OwnerLockoutRun: ...
    async def stage_candidate_in_uow(
        self,
        observed_run: OwnerLockoutRun,
        staged_run: OwnerLockoutRun,
        *,
        now: datetime,
    ) -> OwnerLockoutRun: ...
    async def load_in_uow(self, run_id: UUID) -> OwnerLockoutRun: ...
    async def require_factor_target_in_uow(
        self,
        run_id: UUID,
        binding: ActionBinding,
        *,
        now: datetime,
    ) -> OwnerLockoutRun: ...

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
    ) -> OwnerLockoutRun: ...
    async def require_current_scope_in_uow(
        self, run: OwnerLockoutRun, *, committed: bool
    ) -> None: ...
    async def require_factors_and_challenge_in_uow(
        self, run: OwnerLockoutRun, *, now: datetime
    ) -> WebAuthnChallengeRecord: ...
    async def snapshot_prior_owner_authority_in_uow(
        self,
        scope: OwnerLockoutScope,
        *,
        run_id: UUID,
        recovery_generation: int,
    ) -> RetirementSnapshot: ...
    async def require_exact_prior_authority_in_uow(
        self, run: OwnerLockoutRun, *, now: datetime
    ) -> RetirementSelection: ...
    async def require_no_inflight_owner_claims_in_uow(self, scope: OwnerLockoutScope) -> None: ...
    async def retire_prior_owner_authority_in_uow(
        self,
        run: OwnerLockoutRun,
        selection: RetirementSelection,
        *,
        now: datetime,
        recovery_consumed_at: datetime,
    ) -> RetirementReceipt: ...
    async def advance_recovery_generation_in_uow(
        self, scope: OwnerLockoutScope, *, expected: int
    ) -> None: ...
    async def record_replacement_in_uow(
        self,
        run: OwnerLockoutRun,
        receipt: RetirementReceipt,
        audit_event_id: UUID,
        *,
        now: datetime,
    ) -> OwnerLockoutRunView: ...
    async def require_immediate_postconditions_in_uow(self, run: OwnerLockoutRun) -> None: ...
    async def require_committed_effects_in_uow(
        self, run: OwnerLockoutRun
    ) -> OwnerLockoutRunView: ...


class OwnerLockoutUnitOfWork(IdentityUnitOfWork, Protocol):
    webauthn_challenges: WebAuthnChallengeRepositoryPort
    webauthn_credentials: WebAuthnCredentialRepositoryPort
    owner_lockout: OwnerLockoutRepositoryPort
    action_execution_claims: OwnerLockoutClaimsPort
    action_receipts: OwnerLockoutReceiptsPort

    @property
    def transaction_outcome(self) -> TransactionOutcome | None: ...

    @property
    def terminal_release_complete(self) -> bool: ...

    async def aclose(self) -> None: ...


class OwnerLockoutUnitOfWorkFactory(Protocol):
    @property
    def terminal_cleanup_quarantined(self) -> bool: ...

    def __call__(self) -> OwnerLockoutUnitOfWork: ...


class ClosedEnrollmentLease(Protocol):
    @property
    def quarantined(self) -> bool: ...

    def retain_unreleased(self, originals: tuple[object, ...]) -> None: ...

    def __enter__(self) -> Self: ...
    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]: ...
    def bind_original(self, original: OwnerLockoutUnitOfWork) -> None: ...
    async def require_current_scope_in_uow(
        self,
        uow: OwnerLockoutUnitOfWork,
        *,
        household_id: UUID,
        owner_subject_id: UUID,
    ) -> OwnerLockoutScope: ...
    async def require_scope_in_uow(
        self,
        uow: OwnerLockoutUnitOfWork,
        expected: OwnerLockoutScope,
    ) -> None: ...
    async def close_original(
        self,
        original: OwnerLockoutUnitOfWork,
        primary: BaseException | None,
    ) -> BaseException | None: ...


class ClosedEnrollmentAuthority(Protocol):
    def require_uow_factory(self, factory: object) -> None: ...
    def acquire(self) -> ClosedEnrollmentLease: ...


class ActiveInstallationCustodyPort(Protocol):
    def require_uow_factory(self, factory: object) -> None: ...

    def require_lease_in_uow(self, uow: OwnerLockoutUnitOfWork) -> ClosedEnrollmentLease: ...


class OwnerLockoutFamilyQualificationPort(Protocol):
    def require_uow_factory(self, factory: object) -> None: ...

    async def require_lockout_recovery_qualified_in_uow(
        self,
        uow: IdentityUnitOfWork,
        *,
        household_id: UUID,
        owner_subject_id: UUID,
        now: datetime,
    ) -> OwnerLockoutQualificationV1: ...
