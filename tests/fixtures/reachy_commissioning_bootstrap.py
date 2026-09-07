from __future__ import annotations

import os
from pathlib import Path

from tuntun_edge.bootstrap import commissioning as production_bootstrap
from tuntun_edge.transport.commissioning import (
    CommissioningStateV1,
    ReachyCommissioningService,
    SyntheticReachyPrivateMaterialGenerator,
    _commissioning_state_storage_sha256,
)
from tuntun_edge.transport.commissioning_repository import (
    CommissioningRepository,
    OwnerOnlyArtifactStore,
    ReachyOperatorStateRepository,
)
from tuntun_edge.transport.reachy_local_ceremony import (
    ReachyLocalCeremony,
    ReachyLocalProofAuthority,
    ReachyOneTimeCodeReceiptRepository,
    load_reachy_local_ceremony,
)

from tests.fixtures.reachy_synthetic_core_issuer import SyntheticCoreCommissioningIssuer

ReachyCommissioningRoots = production_bootstrap.ReachyCommissioningRoots
PRODUCTION_ROOTS = production_bootstrap.PRODUCTION_ROOTS
explicit_test_roots = production_bootstrap.explicit_test_roots
_validated_roots = production_bootstrap._validated_roots
_operator_state_repository_root = production_bootstrap._operator_state_repository_root


class _MissingOperatorProjectionOkPublisher:
    def __init__(self, repository: ReachyOperatorStateRepository) -> None:
        self._repository = repository

    def clear_before_recommission(self, state: CommissioningStateV1) -> None:
        self._clear(state)

    def clear_before_revoke(self, state: CommissioningStateV1) -> None:
        self._clear(state)

    def _clear(self, state: CommissioningStateV1) -> None:
        try:
            self._repository.clear_accepted_capability(
                commissioning_generation=state.endpoint.generation,
                commissioning_state_sha256=_commissioning_state_storage_sha256(state),
            )
        except FileNotFoundError:
            return


class ReachyCommissioningComposition:
    def __init__(self, *, roots: ReachyCommissioningRoots, expected_input_owner_uid: int) -> None:
        self.roots = _validated_roots(roots)
        self._expected_input_owner_uid = expected_input_owner_uid
        self._proof_authority = ReachyLocalProofAuthority()
        self.one_time_code_receipts = ReachyOneTimeCodeReceiptRepository(
            self.roots.one_time_code_receipt_root,
            expected_owner_uid=expected_input_owner_uid,
        )
        self.repository = CommissioningRepository(self.roots.state_root)
        self.key_store = OwnerOnlyArtifactStore(self.roots.private_material_root)
        self.certificate_store = OwnerOnlyArtifactStore(self.roots.certificate_root)
        self.issuer_state_store = OwnerOnlyArtifactStore(self.roots.issuer_state_root)
        self.operator_state_repository = ReachyOperatorStateRepository(
            _operator_state_repository_root(self.roots)
        )
        self.generator = SyntheticReachyPrivateMaterialGenerator(
            key_store=self.key_store,
            certificate_store=self.certificate_store,
        )
        self.issuer = SyntheticCoreCommissioningIssuer(state_store=self.issuer_state_store)
        self.acceptance_publisher = _MissingOperatorProjectionOkPublisher(
            self.operator_state_repository
        )
        self.ceremony = self._load_ceremony()
        self.service = self._service_for_ceremony(self.ceremony)

    def reopen(self) -> ReachyCommissioningComposition:
        return type(self)(roots=self.roots, expected_input_owner_uid=self._expected_input_owner_uid)

    def resume_current_activation(self) -> CommissioningStateV1:
        return self.service.resume_current_activation()

    def commission(self, one_time_code: str) -> CommissioningStateV1:
        ceremony = self._refresh_ceremony()
        request = ceremony.current_rfc1918_request()
        proof = ceremony.issue_proof(
            operation="commission",
            request=request,
            current=None,
            one_time_code=one_time_code,
        )
        return self.service.commission_local(proof, request)

    def recommission(self, one_time_code: str) -> CommissioningStateV1:
        current = self.repository.require_current()
        ceremony = self._refresh_ceremony()
        request = ceremony.current_rfc1918_request()
        proof = ceremony.issue_proof(
            operation="recommission",
            request=request,
            current=current,
            one_time_code=one_time_code,
        )
        return self.service.recommission_local(proof, request)

    def revoke(self, one_time_code: str) -> CommissioningStateV1:
        current = self.repository.require_current()
        ceremony = self._refresh_ceremony()
        proof = ceremony.issue_proof(
            operation="revoke",
            request=None,
            current=current,
            one_time_code=one_time_code,
        )
        return self.service.revoke_local(proof)

    def _refresh_ceremony(self) -> ReachyLocalCeremony:
        self.ceremony = self._load_ceremony()
        self.service = self._service_for_ceremony(self.ceremony)
        return self.ceremony

    def _load_ceremony(self) -> ReachyLocalCeremony:
        return load_reachy_local_ceremony(
            self.roots.input_paths(),
            expected_owner_uid=self._expected_input_owner_uid,
            one_time_code_receipts=self.one_time_code_receipts,
            proof_authority=self._proof_authority,
        )

    def _service_for_ceremony(self, ceremony: ReachyLocalCeremony) -> ReachyCommissioningService:
        return ReachyCommissioningService(
            repository=self.repository,
            generator=self.generator,
            issuer=self.issuer,
            acceptance_publisher=self.acceptance_publisher,
            request_factory=ceremony,
            local_proof_verifier=ceremony.proof_verifier,
        )


def build_commissioning_for_test_roots(root: Path) -> ReachyCommissioningComposition:
    return ReachyCommissioningComposition(
        roots=explicit_test_roots(root),
        expected_input_owner_uid=os.geteuid(),
    )
