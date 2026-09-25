from __future__ import annotations

import math
from datetime import datetime, timedelta
from typing import cast

from tuntun_contracts.actions import ActionReceipt, ProfileActionDraft
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.adapters.sqlcipher.data_lifecycle import SqlOneTimeActionResultStore
from tuntun_core.api.downloads import (
    DownloadArtifact,
    DownloadMediaType,
    _action_result_download_payload,
    _single_download_chunk,
)
from tuntun_core.api.dtos import OneTimeDownloadView
from tuntun_core.api.mutations import (
    MutationCoordinator,
    _AuthorityPort,
    _ClockPort,
    _OwnerMutationUow,
    _ProposalPort,
    _require_context,
    _require_now,
    _UowFactoryPort,
)
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.services.actions.receipts import ActionReceiptValidator
from tuntun_core.services.auth.local import LocalAuthenticationService
from tuntun_core.services.data_lifecycle.export import ActionResult, ActionResultMetadata
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork


class OwnerProfileExportResults:
    """Resolve durable result authority inside one locked owner-session transaction."""

    def __init__(
        self,
        *,
        uow_factory: _UowFactoryPort,
        authority: _AuthorityPort,
        proposals: _ProposalPort,
        authentication: LocalAuthenticationService,
        store: SqlOneTimeActionResultStore,
        clock: _ClockPort,
    ) -> None:
        if (
            type(authentication) is not LocalAuthenticationService
            or type(store) is not SqlOneTimeActionResultStore
        ):
            raise TypeError("owner profile result dependencies must be exact")
        self._uow_factory = uow_factory
        self._authority = authority
        self._proposals = proposals
        self._authentication = authentication
        self._store = store
        self._clock = clock
        self._receipts = ActionReceiptValidator()

    async def view_for_receipt(
        self,
        context: OwnerRequestContext,
        receipt: ActionReceipt,
    ) -> OneTimeDownloadView:
        try:
            result, remaining = await self._resolve(
                context, receipt=receipt, token=None, max_age_seconds=60
            )
            if result.token is None:
                raise PermissionError("owner_profile_result_unavailable")
            return OneTimeDownloadView(one_time_token=result.token, expires_in_seconds=remaining)
        except (KeyError, ValueError, TypeError) as exc:
            raise PermissionError("owner_profile_result_unavailable") from exc

    async def consume_once(
        self,
        token: str,
        context: OwnerRequestContext,
        max_age_seconds: int,
    ) -> DownloadArtifact:
        try:
            result, _ = await self._resolve(
                context,
                receipt=None,
                token=token,
                max_age_seconds=max_age_seconds,
            )
            payload = _action_result_download_payload(result)
            return DownloadArtifact(
                safe_ascii_name=result.filename,
                media_type=cast(DownloadMediaType, result.media_type),
                content_length=len(payload),
                chunks=_single_download_chunk(payload),
                revalidate_authority=lambda: self._store.require_target_live_for_result(result),
            )
        except (KeyError, ValueError, TypeError) as exc:
            raise PermissionError("owner_profile_result_unavailable") from exc

    async def _resolve(
        self,
        context: OwnerRequestContext,
        *,
        receipt: ActionReceipt | None,
        token: str | None,
        max_age_seconds: int,
    ) -> tuple[ActionResult, int]:
        _require_context(context)
        if type(max_age_seconds) is not int or max_age_seconds < 1:
            raise PermissionError("owner_profile_result_unavailable")
        if token is None and type(receipt) is not ActionReceipt:
            raise PermissionError("owner_profile_result_unavailable")
        async with self._uow_factory.open() as uow:
            now = _require_now(self._clock.now())
            await self._require_current(uow, context, now)
            metadata = (
                await self._store.metadata_for_token_in_uow(uow, token)
                if token is not None
                else await self._store.metadata_for_receipt_in_uow(
                    uow, cast(ActionReceipt, receipt)
                )
            )
            self._remaining(metadata, now, max_age_seconds)
            durable_receipt, auth = await self._authorize(uow, context, metadata, now)
            if receipt is not None and receipt != durable_receipt:
                raise PermissionError("owner_profile_result_unavailable")
            result = (
                await self._store.recover_token_for_receipt_in_uow(uow, durable_receipt, auth)
                if token is None
                else await self._store.consume_authenticated_once_in_uow(
                    uow,
                    token,
                    auth,
                    receipt=durable_receipt,
                )
            )
            if result is not None:
                # These fences authorize release. A terminal denial releases no data
                # and must not undo deletion cleanup when the release deadline passes.
                final_now = _require_now(self._clock.now())
                if final_now < now:
                    raise PermissionError("owner_profile_result_unavailable")
                self._remaining(metadata, final_now, max_age_seconds)
                await self._require_current(uow, context, final_now)
                authorized_at = _require_now(self._clock.now())
                if authorized_at < final_now:
                    raise PermissionError("owner_profile_result_unavailable")
                remaining = self._remaining(metadata, authorized_at, max_age_seconds)
                if token is None:
                    await self._store.record_recovery_observation_in_uow(
                        uow,
                        metadata,
                        observed_at=authorized_at,
                    )
                    # Persist the completed authority observation once. This later
                    # sample only fences release after the awaited persistence;
                    # it does not trigger an unbounded sample/write loop.
                    release_at = _require_now(self._clock.now())
                    if release_at < authorized_at:
                        raise PermissionError("owner_profile_result_unavailable")
                    remaining = self._remaining(metadata, release_at, max_age_seconds)
            await uow.commit()
        # A deleted target is terminalized by the store; commit its clearing before denial.
        if result is None:
            raise PermissionError("owner_profile_result_unavailable")
        return result, remaining

    async def _require_current(
        self,
        uow: object,
        context: OwnerRequestContext,
        now: datetime,
    ) -> None:
        current = await self._authority.require_current_in_uow(uow, context, now)
        if type(current) is not OwnerRequestContext or current != context:
            raise PermissionError("owner_profile_result_unavailable")

    @staticmethod
    def _remaining(metadata: ActionResultMetadata, now: datetime, max_age_seconds: int) -> int:
        if type(metadata) is not ActionResultMetadata:
            raise PermissionError("owner_profile_result_unavailable")
        deadline = min(
            metadata.expires_at, metadata.created_at + timedelta(seconds=min(max_age_seconds, 60))
        )
        if not metadata.created_at <= metadata.last_seen_at <= now < deadline:
            raise PermissionError("owner_profile_result_unavailable")
        return min(60, math.ceil((deadline - now).total_seconds()))

    async def _authorize(
        self,
        uow: _OwnerMutationUow,
        context: OwnerRequestContext,
        metadata: ActionResultMetadata,
        now: datetime,
    ) -> tuple[ActionReceipt, AuthContext]:
        principal = context.principal
        stored = await uow.prepared_mutations.lock_for_execution_by_scope(
            principal.admin_session_id,
            metadata.idempotency_key,
            now=now,
        )
        MutationCoordinator._require_record_scope(stored, context, metadata.idempotency_key)
        if (
            stored.state != "executed"
            or stored.proposal_id != metadata.proposal_id
            or stored.grant_id != metadata.grant_id
            or stored.receipt_id != metadata.receipt_id
        ):
            raise PermissionError("owner_profile_result_unavailable")
        staged = await self._proposals.reload_validated_in_uow(uow, stored.proposal_id)
        MutationCoordinator._require_persisted_proposal(staged, stored)
        proposal, binding = staged.validated, staged.validated.binding
        draft = proposal.draft
        if (
            staged.status != "executed"
            or staged.execution_receipt_id != metadata.receipt_id
            or type(draft) is not ProfileActionDraft
            or draft.action_name != "profile.export"
            or draft.proposal_id != metadata.proposal_id
            or draft.idempotency_key != metadata.idempotency_key
            or draft.subject_id != metadata.profile_id
            or draft.resource_id != metadata.profile_id
            or proposal.required_assurance != "passkey_verified"
            or binding.action_name != "profile.export"
            or binding.proposal_id != metadata.proposal_id
            or binding.household_id != principal.household_id
            or binding.subject_id != principal.subject_id
            or binding.session_id != principal.admin_session_id
            or binding.idempotency_key != metadata.idempotency_key
            or binding.resource_id != metadata.profile_id
            or metadata.household_id != principal.household_id
            or metadata.subject_id != principal.subject_id
            or metadata.action_name != "profile.export"
            or metadata.resource_id != metadata.profile_id
            or proposal.resource_scope != f"profile:{metadata.profile_id}"
            or metadata.resource_scope != proposal.resource_scope
        ):
            raise PermissionError("owner_profile_result_unavailable")
        receipt = self._receipts.require_exact(
            await uow.action_receipts.get_by_proposal(metadata.proposal_id),
            proposal_id=metadata.proposal_id,
            household_id=principal.household_id,
            action_name="profile.export",
            resource_scope=proposal.resource_scope,
            resource_id=metadata.profile_id,
            idempotency_key=metadata.idempotency_key,
        )
        if (
            receipt.receipt_id != metadata.receipt_id
            or receipt.outcome != "executed"
            or stored.executed_at != receipt.occurred_at
            or not stored.created_at <= receipt.occurred_at < stored.expires_at
            or receipt.occurred_at > now
        ):
            raise PermissionError("owner_profile_result_unavailable")
        auth = await self._authentication.require_consumed_context_in_uow(
            cast(IdentityUnitOfWork, uow),
            metadata.grant_id,
            binding,
        )
        if type(auth) is not AuthContext or (
            auth.subject_id != principal.subject_id
            or auth.grant_id != metadata.grant_id
            or auth.binding != binding
            or auth.assurance is not AssuranceLevel.PASSKEY_VERIFIED
            or auth.assurance_source != "passkey"
            or auth.consumed_at > now
            or auth.consumed_at > receipt.occurred_at
        ):
            raise PermissionError("owner_profile_result_unavailable")
        return receipt, auth
