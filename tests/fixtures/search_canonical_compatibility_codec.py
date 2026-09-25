# ruff: noqa: E501
"""Closed historical codec and source gate for the legacy search oracle."""

from __future__ import annotations

import base64
import hashlib
import json
from collections.abc import Mapping
from dataclasses import fields, is_dataclass
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, cast
from uuid import UUID

from pydantic import BaseModel
from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    SearchActionDraft,
    TimerCreateActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.base import Commitment
from tuntun_contracts.memory import ProposalContext
from tuntun_contracts.policy import (
    AdminSessionPrincipal,
    AssuranceLevel,
    AuthContext,
    PolicyDecision,
    PolicyEffect,
)
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.services.actions.approval_evidence import (
    ApprovalDecisionEvidence,
    ApprovalRequestEvidence,
    ApprovalRequestKey,
    CommitmentValue,
    SealedApprovalEvidence,
)
from tuntun_core.services.actions.proposals import (
    EncryptedActionProposal,
    PersistedActionProposal,
)
from tuntun_core.services.actions.provenance import ActionProvenanceAttestation
from tuntun_core.services.actions.receipts import PersistedActionReceipt
from tuntun_core.services.auth.persistence import (
    EncryptedPreparedMutationDisplay,
    PreparedMutationRecord,
)

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
ORACLE_PATH = Path(__file__).resolve().parent / "synthetic/search-action-v1-legacy-evidence.json"
APPROVED_ORACLE_SHA256: str | None = (
    "750e20afcc959f2373e6dd068e441169a8be0cd82aa8aececf8b7842c073e14e"
)
ORACLE_FORMAT = "tuntun.synthetic.search-action-v1-legacy-evidence"
ORACLE_FORMAT_VERSION = 1

# This concrete production-local import closure was enumerated by a source-only
# stdlib AST walk rooted at the capture fixture, codec, and test module. Package
# initializers are included because they execute during those imports. It is not
# a manifest of third-party or pytest-runner internals. Lock/runtime identifiers
# and the selected policy asset are explicit; producer hashes are external.
PRE_EXTENSION_SOURCE_SHA256: Mapping[str, str] = {
    ".python-version": "7b55f8e67b5623c4bef3fa691288da9437d79d3aba156de48d481db32ac7d16d",
    "apps/core/src/tuntun_core/__init__.py": "0dbee68ed7a25d397736ca12934ecb9183037055720582509fd589a73ae83dde",
    "apps/core/src/tuntun_core/_policy_assets/default.yaml": "34936a4c00f0a67624dcfdf8f0c496f60b052b9596f548d6b65c844b19103207",
    "apps/core/src/tuntun_core/adapters/sqlcipher/action_proposal_crypto.py": "fd239956b267c2a3160adf550e66c9da51e2bd3a5053c72cb45a61ae397095b1",
    "apps/core/src/tuntun_core/adapters/sqlcipher/crypto.py": "ff43da965efaa27d53979d0c738b8d56ddca974062f339938e90dbecfceaf048",
    "apps/core/src/tuntun_core/adapters/sqlcipher/prepared_display_crypto.py": "90d62b04952e617937f93960cbc31ffd9c59958fd6b95bfd93ddd6dfe6dcd564",
    "apps/core/src/tuntun_core/api/auth_dtos.py": "a8705cf255d6720307c7e2da91aedfcd05eb35dc11a4ce3e4dad850d6e684f81",
    "apps/core/src/tuntun_core/api/dtos.py": "1c238b8914fa3bdccb75df0345d9b0b5ed582a9d4f712a1e1417b7dee5f48566",
    "apps/core/src/tuntun_core/api/memory_review.py": "46e767f491da6d06c31bd73ab9654389be7e914b1db75611b03c4b9901da269e",
    "apps/core/src/tuntun_core/api/mutations.py": "d9d9d4dbb9aefd7a2232d372b3a783c9e2f4c35dc1acdfba406fd8044f596144",
    "apps/core/src/tuntun_core/api/owner_admin_dtos.py": "4a3c758b0c3529b12dc5ac1d7664ec9c0f36642124b5b4f2b64a43a45c512cd6",
    "apps/core/src/tuntun_core/api/owner_auth.py": "b8d68c7bc8a5956fa21355d6a9170713d0602d51d98f075505beaf557eade726",
    "apps/core/src/tuntun_core/api/profile_consent_dtos.py": "1d61ab6490bd8be5fd900a5191bf8a36bac4a24998096ecad8cb328885320cb6",
    "apps/core/src/tuntun_core/config/loader.py": "292be08b5b3e792031abae05eb9eb8dd0e1b222fca33948117af397b49501753",
    "apps/core/src/tuntun_core/config/secure_paths.py": "8f2c8c1e8b36566a32b960871c68860dd3b6f7d18a5525005eda8ac75ce8f7d1",
    "apps/core/src/tuntun_core/config/settings.py": "3fdd66302785954215bd6c194b64ed75e525f5108e228a5f3a9c257df22441be",
    "apps/core/src/tuntun_core/domain/profile.py": "bdb31f330737d98e1c783c30ac15e335eee35a792a05d26e5838683d0820b18d",
    "apps/core/src/tuntun_core/domain/timer.py": "b19dee0acf92abf9e6388f47f3687fa086e0cd6636dfdb4dcc6b7cc7e11c9193",
    "apps/core/src/tuntun_core/release_identity.py": "364e3ff004fb9896063c177df41845482cda706a3a9d3e5590040d5ac38242ea",
    "apps/core/src/tuntun_core/services/actions/approval_closure_port.py": "813b4ed9528719bd4b4fd67a5007ff8f88337582ede8f1a1a87d6458b14af4ab",
    "apps/core/src/tuntun_core/services/actions/approval_evidence.py": "7e37c810a9c2cea80465055087a5e10942af82e59dfd86cc58ff8462c902d6fa",
    "apps/core/src/tuntun_core/services/actions/approval_evidence_port.py": "559b43055c89ca490847981d5d23da25688f36e5519f766f8aa3127b61f6e911",
    "apps/core/src/tuntun_core/services/actions/approval_history.py": "1e131023159abe6c30dd9287b161418b24b1b41632ad88b9f14ecfddaf9c1475",
    "apps/core/src/tuntun_core/services/actions/assurance.py": "47a68e944a59ad45a35023f41099ba66c11cb9552b4135ef07546540ed225ad4",
    "apps/core/src/tuntun_core/services/actions/claims.py": "79ff6f24278e809dd1f00f4b5f825176b764dbaecdcd2cd20bb4c8e0877af634",
    "apps/core/src/tuntun_core/services/actions/completion.py": "2d6458309a1d6995691315abe2af10c165fd243402209242f082c52abc32c1d0",
    "apps/core/src/tuntun_core/services/actions/executor.py": "5bab7a72fe5b39bde9bc06e5b630cfad8757780fe7fe89ebfe81f75a5cd7c36b",
    "apps/core/src/tuntun_core/services/actions/local_execution.py": "ae4f4c3c264f020a689a152e73f704ac7f19a3b99ee79416d43dc2fe47765bdc",
    "apps/core/src/tuntun_core/services/actions/parameter_binding.py": "f7bb4249bbed7732cb32bd5ba9e95e5a8ceef4ef63ad08cbb1dac343fdb4439b",
    "apps/core/src/tuntun_core/services/actions/policy_requests.py": "7456a511d1238ae75c30a40163d45781ef5e3c92335210877cd2c99d7b370c67",
    "apps/core/src/tuntun_core/services/actions/proposals.py": "8dcc5079e2b53fa053ca3bf905bce77e8aa885aa16e9c6ffff682118a77a9f8c",
    "apps/core/src/tuntun_core/services/actions/provenance.py": "386558abfdaa4368e0c882370289265fd17b1ab3630878ce271f83624131dd62",
    "apps/core/src/tuntun_core/services/actions/provider_registry.py": "c2eb4e45c07370e2784ef6a13b0e6738a70bb3f122ff6f1f2ea3a8d81e348521",
    "apps/core/src/tuntun_core/services/actions/providers/timer.py": "6c46d7fc5cc0e4135f9a52ea89e4555eda8e6a61d20363074b98dcdcbf7ca063",
    "apps/core/src/tuntun_core/services/actions/receipts.py": "b0da25afb1f997cd10f4222371934a4c8670d0c6f5942fd72be46d1c402b9c01",
    "apps/core/src/tuntun_core/services/actions/validator.py": "d22941b17b80649ddc0d73ec5c627e4daca76e66c7e602f516ce20b464c1969c",
    "apps/core/src/tuntun_core/services/audit/ledger.py": "93bafaeae4052d9948db6d09d8d51c2e84f94bf3fb953ec34ac693af13687dbc",
    "apps/core/src/tuntun_core/services/audit/verifier.py": "c08cfd9bfdb023be2ed6953e72b09efe4b89ab1962a90fee0fe394fdefb3b892",
    "apps/core/src/tuntun_core/services/auth/__init__.py": "1af64051bebc62498f6972cd612939adb54660477fa1a28e7e9daf03db2e046a",
    "apps/core/src/tuntun_core/services/auth/dpop.py": "63b8f5e735a044677f24910193ccd93b21f2eb11ad1a6816012d42a330262398",
    "apps/core/src/tuntun_core/services/auth/local.py": "3824d724b6e515b90769018d41d580faf015903f54c5d9f88adb9f7bf10bac04",
    "apps/core/src/tuntun_core/services/auth/local_presence.py": "52c4c93d6802d0588ee97a547d9018495b63a71598e8b986f847770337076b0d",
    "apps/core/src/tuntun_core/services/auth/owner_passkeys.py": "d0daa6a195113263e0821f3d091086d9f769c3eedc7646d32be42ea52cd18563",
    "apps/core/src/tuntun_core/services/auth/persistence.py": "c01ab3baf180e4b809c019d748216240a8f7a545a7181aa7457e0914e0569442",
    "apps/core/src/tuntun_core/services/auth/recovery.py": "1e6da9fa2934e015695898d8661003fb64e58f59e508182aae57f357439c9ce3",
    "apps/core/src/tuntun_core/services/auth/webauthn.py": "58fe4c8afafbeb61ab9f6170bd1be0a53e18622a2bc608f04e933a6e568f7fdd",
    "apps/core/src/tuntun_core/services/budget/catalog.py": "7b3c743bdb9936c9ee8ffade73e9019d84bbfd73fe798320541a4f5aa045e724",
    "apps/core/src/tuntun_core/services/budget/evidence.py": "cc0883df876d446298c5aaab8494e47b455575be4af236d2a5145324a320dcae",
    "apps/core/src/tuntun_core/services/budget/pricing.py": "74cb38199d44ff9c377b7d0ee8a0be8a071df615e013c914845283fb8b1f1b1b",
    "apps/core/src/tuntun_core/services/data_lifecycle/__init__.py": "0c0b6bf356b6510f0273d1e4359890bc37905e36e7bb8112ba6f6e25a39bd2e3",
    "apps/core/src/tuntun_core/services/data_lifecycle/backup.py": "cdc4d07d1e1865113142615923427ebc4c8db061f4c4fa5665b933bee8c41fd3",
    "apps/core/src/tuntun_core/services/data_lifecycle/backup_format.py": "e11457a9ee30b9c04c8da60e8e90dacada8a0eb225c62c469cbdbcf5eb193c7a",
    "apps/core/src/tuntun_core/services/data_lifecycle/deletion.py": "6c663a358785a753fb0f320b039579520a81b8f158044c872b9eadd1257f4b48",
    "apps/core/src/tuntun_core/services/data_lifecycle/export.py": "486f544b632e3b39a683bef7459d605be86fe08e4fdb6606956495a6f63a7396",
    "apps/core/src/tuntun_core/services/data_lifecycle/recovery.py": "0a8c7a6a04c67c609a08d75da635a046868604ef1d5c8f217ea192e9020c40e8",
    "apps/core/src/tuntun_core/services/data_lifecycle/retention.py": "c71f90778da8079434eff6d35cfb0b5fd7a6ee9956a3fcf4fc1f98aa36ced554",
    "apps/core/src/tuntun_core/services/identity/consent.py": "253910309db7b3caf22471219865b04dc5bf3efc671671d3d6eedab121dcfc17",
    "apps/core/src/tuntun_core/services/identity/enrollment.py": "36921f277f26dee51d03474c43e4022bbbc8b97418ac4a7c14ee0ac327fc241c",
    "apps/core/src/tuntun_core/services/identity/face_enrollment.py": "227030a671f2e0f9e13a25c09c1fd9b54966ef1445447a4598e53163b98b16f1",
    "apps/core/src/tuntun_core/services/identity/guest_cloud_consent.py": "50123b4d667e5d620a272e75aa66c8a074c0049c6aaa10a2eaf636e42a291243",
    "apps/core/src/tuntun_core/services/identity/profiles.py": "0b26af23b20827b869e14854e1dde78e16735a640bd3e19d6df8ae1042923ff9",
    "apps/core/src/tuntun_core/services/identity/revocation_handlers.py": "9d661750f81d99b3d3dd50f409c4cc8f0e27dc555ab5a639ff7d77b6ab000659",
    "apps/core/src/tuntun_core/services/identity/runtime.py": "6f25300bcbc40aa83e9fab84151aa5287c967d2a37437524880a2e83c75cc296",
    "apps/core/src/tuntun_core/services/identity/subject_revocation.py": "0808f2e0cae35c3ae6284fc32729b2f9f9e3a81e904032bd35cafbffd92dcc01",
    "apps/core/src/tuntun_core/services/policy/__init__.py": "a5e6f271e9b2f3e19f6667587df78ff317412911182afc327ce4cb01e900e7c9",
    "apps/core/src/tuntun_core/services/policy/action_registry.py": "fedb0d7b63e070df80f7c54c54459949f0a62f5a854acad93c69f5bf6e804d14",
    "apps/core/src/tuntun_core/services/policy/assurance.py": "3250d63c44be386910c0228215879651f22a2d9c53287f18160e2cf00addf7b7",
    "apps/core/src/tuntun_core/services/policy/engine.py": "b99085ab328f72aa642ed4c7ed542907bdbe6ce03aa4e4612be7ff2213e1359a",
    "apps/core/src/tuntun_core/services/policy/risk_classifier.py": "5a8f937c80fef8005acaf64e83f75b4da1b1a7d61145445e915a6b1982555e75",
    "apps/core/src/tuntun_core/services/privacy/__init__.py": "26f12684b4a9dd6f21e06c48a8aad99db6249bc5789d20a32930135fb96f00db",
    "apps/core/src/tuntun_core/services/privacy/authority_store.py": "d0ee84b9dec8bd23b6b808eb9d99f9af619733a9b6f83c2622e02cd2f48ec935",
    "apps/core/src/tuntun_core/services/privacy/component_reconciliation.py": "1d9f709e3694a8908353c0a3246a2bbafb85030a5a7869bc37f794683a3fce19",
    "apps/core/src/tuntun_core/services/privacy/observations.py": "3afb40c067608445a9062475252e2eab78086a33ec00a6941fbbe1ab6b6cba83",
    "apps/core/src/tuntun_core/services/privacy/route_receipts.py": "5ed57b0f24dcba0ae2c96317b74ce0056c8c43b959f102f782a5140c9dfa4d5e",
    "apps/core/src/tuntun_core/services/providers/consent_guard.py": "e70704651c1e45cddcdaecef7937cbc1dff5f055fea66d8b65206b686670538a",
    "apps/core/src/tuntun_core/services/providers/output_validator.py": "f04c531d5d51d3cec049dc0a4e0144484a9bb844aef850fd464c87782705f1ec",
    "apps/core/src/tuntun_core/services/providers/privacy_admission.py": "ff66603ff4214a26ce3a0ab320361b249f6dcab29bf6757f59548d020c6ebd9f",
    "apps/core/src/tuntun_core/services/providers/redaction_repository.py": "9eb4238a2adba93a7784592a80ba3225cd83190b1e629219fa09ee88d16a8f19",
    "apps/core/src/tuntun_core/services/providers/response_receipts.py": "72b81f4c02080f29080d71ecd5af003f6b9e8325d02fb0657042e3ccf4853f1e",
    "apps/core/src/tuntun_core/services/providers/review.py": "ffb65ab7b38beb7ddcfa2fe06cb06532bea770d7332841dc372df18e023385e6",
    "apps/core/src/tuntun_core/services/providers/route_authorization.py": "e335d940c1ccec9ac23f176ea080b742743deb621aa5265824bcbf13ee0bb7f3",
    "apps/core/src/tuntun_core/services/providers/route_verifier.py": "5bf36259fa4f41b46a75af3083dc99e58579a390c6114c59ea4fea1834c29ebe",
    "apps/core/src/tuntun_core/services/search/__init__.py": "328271c1e914764412a96e58b6c3f83327e0d3008c6d8baed3766c08b2b39cc5",
    "apps/core/src/tuntun_core/services/search/route_authorization.py": "6ae3a65c514e43729bcff82c063f9a15b789e0c6c7e63660c4b05822aa9f5254",
    "apps/core/src/tuntun_core/services/secrets.py": "6e610f5a700a2d49d315d21b471f7c5ee1a2b0c0a4866bc0e6ae304b02cf0b9b",
    "apps/core/src/tuntun_core/services/storage_time.py": "9f3e6f26048358281fd56dcbf646acd9d47f83b3174f0479aaadaf69cf1c19cd",
    "apps/core/src/tuntun_core/services/transactions/identity_uow.py": "38ab3030edc3da2159b3ec37dbddc48d023c23c4f5c374ab1eb2231d6d6bf088",
    "apps/core/src/tuntun_core/services/transactions/mutation_scope.py": "48384cb2ceda21f626edd479bb97353b1a66eef024c5eecd37f82acc04a3b838",
    "apps/core/src/tuntun_core/services/transactions/protocols.py": "4dd0c2102ae7330f5f3be5b109c554f4e24a7f400f294eda05b808b00e665db3",
    "packages/contracts/src/tuntun_contracts/__init__.py": "b7a6884dc1f680df68269fef589e3496fc17d412c8810f215c8d7fb540e7fe38",
    "packages/contracts/src/tuntun_contracts/actions.py": "192ef0e8cb1a60eda69aab00903c8ba38eee62bf16ad25b706a54f88f39f1e1f",
    "packages/contracts/src/tuntun_contracts/audit.py": "acbd4f430b1e033755fb974efffddbea93b2640c7d312a5a8c1e244eeb53d65a",
    "packages/contracts/src/tuntun_contracts/base.py": "312f687974cf11f13fd0cd2e7a225a300fb37b2207141961f5a4e21f8efeba1b",
    "packages/contracts/src/tuntun_contracts/bootstrap_authorization.py": "8acaee03b7b64a031433703a31cca5fe590daf58c5002a3fc7c88d4a22455961",
    "packages/contracts/src/tuntun_contracts/budget.py": "0b5fb1e8a702e3f4f39f477912b164a8a8f5765582be39389477cacd77aa1937",
    "packages/contracts/src/tuntun_contracts/commitments.py": "812bc39bffbad7a0a18cad04fb5b3de29ccc9c93f2025ac05af9fff2ee7f19e6",
    "packages/contracts/src/tuntun_contracts/events.py": "a9bae0d67199d4d2ea9c32d873b74b19d8d893914f29656470d4bfe7f1f2e7db",
    "packages/contracts/src/tuntun_contracts/host_approval.py": "bcb08bd535d60c0f661ae6a907cff25df1f484cddac0058e0784d20c81082bff",
    "packages/contracts/src/tuntun_contracts/identity.py": "c64533613a97f1ff511aaf24f18259893d3e0de7a8dfcb570b94b9e30cfe748f",
    "packages/contracts/src/tuntun_contracts/memory.py": "8b544e568c20fd2b343f2b86deb0778226f92222ab16682081d0e623945024af",
    "packages/contracts/src/tuntun_contracts/policy.py": "a622eb30050ba5e049cba23225268e4264b5c096e602e0e897794b550f98be91",
    "packages/contracts/src/tuntun_contracts/ports.py": "029cc385ef7b3c79d21ae139f0173291f0492ba9b74383c3b513a1d34237a8cf",
    "packages/contracts/src/tuntun_contracts/preflight_runtime.py": "345fdff32122c824d6dd2ff531d000c1081efa0fbc4302c601d16d9f51d0f8a9",
    "packages/contracts/src/tuntun_contracts/privacy.py": "f7ba4c03d3c04ec446c63840d5e0201f55a190705ee56e4d19a05ea24f2e1d6d",
    "packages/contracts/src/tuntun_contracts/provider.py": "73c2e3c8a6fcf1e4ca7443baad05f34a9c50928a8358b71c295e744c69391296",
    "packages/contracts/src/tuntun_contracts/qwen.py": "b488cbd2d8716c7d65f085429b6988d5b880a7f1c75f0355ac2fa9385a2a69b8",
    "packages/contracts/src/tuntun_contracts/reachy.py": "8592e01f3e27ba24001b3590efc3c69ed56d51fe9086f74b699973d77a24ee31",
    "packages/contracts/src/tuntun_contracts/reachy_assistant_qualification.py": "ed389ded120a9e1bfcc73209e31b06a8e520253067566eb951605ec5be78ee51",
    "packages/contracts/src/tuntun_contracts/reachy_operator.py": "f60b57f19b96902871a9134dc36fadb97625b11dbf7a68f7cfb96cb5bcf51544",
    "packages/contracts/src/tuntun_contracts/reachy_time.py": "be8b5bfc11faa0ecccab6530644e18ea563d134d3dc0c4780e44eba689d2b27c",
    "packages/contracts/src/tuntun_contracts/search.py": "c66b38267b75db9e6cd5a40f55337022e80db5269c1db786f401c3d2f95f1883",
    "packages/contracts/src/tuntun_contracts/speech.py": "633c8e434057455693ff9be6e898c627ddf7c3318316d2584eccbecc653380a6",
    "pyproject.toml": "f6253c82f2f893e6542b7e14d8bf832fe2b859bd466c4e9aac6e2b2c29f4cb24",
    "uv.lock": "76477052e42d251b97a4f06db8099a3b35ac40fc48f85c80242a81d441584d10",
}

_MODEL_TYPES: Mapping[str, type[BaseModel]] = {
    cls.__name__: cls
    for cls in (
        Commitment,
        ProposalContext,
        AdminSessionPrincipal,
        AuthContext,
        ActionBinding,
        ActionReceipt,
        SearchActionDraft,
        TimerCreateActionDraft,
        ValidatedActionProposal,
        ActionProvenanceAttestation,
        PolicyDecision,
    )
}
_DATACLASS_TYPES: Mapping[str, type[object]] = {
    cls.__name__: cls
    for cls in (
        EncryptedActionProposal,
        PersistedActionProposal,
        EncryptedPreparedMutationDisplay,
        PreparedMutationRecord,
        PersistedActionReceipt,
        ApprovalRequestKey,
        CommitmentValue,
        ApprovalRequestEvidence,
        ApprovalDecisionEvidence,
        SealedApprovalEvidence,
        OwnerRequestContext,
    )
}
_ENUM_TYPES: Mapping[str, type[Enum]] = {
    cls.__name__: cls for cls in (AssuranceLevel, PolicyEffect)
}
_HISTORICAL_SEARCH_FIELDS = (
    "proposal_id",
    "schema_version",
    "action_name",
    "resource_type",
    "resource_id",
    "parameters_commitment",
    "uncertainty_micros",
    "expires_at",
    "idempotency_key",
    "subject_id",
    "expected_profile_version",
    "mode",
    "expected_web_consent_receipt_id",
    "provider_review_version",
    "pricing_version",
    "privacy_generation",
    "feature_generation",
    "activation_issued_at",
    "activation_expires_at",
    "max_passes",
    "max_sources",
    "max_duration_seconds",
    "no_memory",
    "no_authenticated_sites",
    "no_files",
    "no_tools",
)


def _declared_model_fields(model: type[BaseModel]) -> tuple[str, ...]:
    if model is SearchActionDraft:
        return _HISTORICAL_SEARCH_FIELDS
    return tuple(model.model_fields)


def _require_exact_historical_search(value: SearchActionDraft) -> None:
    expected = set(_HISTORICAL_SEARCH_FIELDS)
    if (
        set(type(value).model_fields) != expected
        or set(vars(value)) != expected
        or value.__pydantic_extra__ not in (None, {})
    ):
        raise ValueError("legacy oracle search draft is not exact historical shape")


def encode_lossless(value: object) -> object:
    if value is None or type(value) in {bool, int, str}:
        return value
    if type(value) is bytes:
        return {"$bytes": base64.b64encode(value).decode("ascii")}
    if type(value) is UUID:
        return {"$uuid": str(value)}
    if type(value) is datetime:
        if value.tzinfo is None or value.utcoffset() != timedelta(0):
            raise ValueError("legacy oracle datetime must be UTC")
        return {"$datetime": value.isoformat().replace("+00:00", "Z")}
    if isinstance(value, Enum):
        if _ENUM_TYPES.get(type(value).__name__) is not type(value):
            raise TypeError(f"undeclared legacy oracle enum: {type(value).__name__}")
        return {"$enum": type(value).__name__, "name": value.name}
    if isinstance(value, BaseModel):
        name = type(value).__name__
        if _MODEL_TYPES.get(name) is not type(value):
            raise TypeError(f"undeclared legacy oracle model: {name}")
        if type(value) is SearchActionDraft:
            _require_exact_historical_search(value)
        return {
            "$model": name,
            "fields": {
                field: encode_lossless(getattr(value, field))
                for field in _declared_model_fields(type(value))
            },
        }
    if is_dataclass(value) and not isinstance(value, type):
        name = type(value).__name__
        if _DATACLASS_TYPES.get(name) is not type(value):
            raise TypeError(f"undeclared legacy oracle dataclass: {name}")
        return {
            "$dataclass": name,
            "fields": {
                field.name: encode_lossless(getattr(value, field.name)) for field in fields(value)
            },
        }
    if type(value) is tuple:
        return {"$tuple": [encode_lossless(item) for item in value]}
    if type(value) is list:
        return [encode_lossless(item) for item in value]
    if type(value) is dict:
        if any(type(key) is not str for key in value):
            raise TypeError("legacy oracle mappings require text keys")
        return {key: encode_lossless(item) for key, item in value.items()}
    raise TypeError(f"undeclared legacy oracle value: {type(value).__name__}")


def _decode_base64(value: object) -> bytes:
    if type(value) is not str:
        raise ValueError("legacy oracle base64 must be text")
    try:
        decoded = base64.b64decode(value, validate=True)
    except (ValueError, UnicodeError) as exc:
        raise ValueError("legacy oracle base64 is invalid") from exc
    if base64.b64encode(decoded).decode("ascii") != value:
        raise ValueError("legacy oracle base64 is noncanonical")
    return decoded


def decode_lossless(value: object) -> object:
    if value is None or type(value) in {bool, int, str}:
        return value
    if type(value) is list:
        return [decode_lossless(item) for item in value]
    if type(value) is not dict or any(type(key) is not str for key in value):
        raise ValueError("legacy oracle value is not closed")
    document = cast(dict[str, object], value)
    tags = [key for key in document if key.startswith("$")]
    if not tags:
        return {key: decode_lossless(item) for key, item in document.items()}
    if len(tags) != 1:
        raise ValueError("legacy oracle tag is not exact")
    tag = tags[0]
    if tag == "$bytes" and set(document) == {"$bytes"}:
        return _decode_base64(document[tag])
    if tag == "$uuid" and set(document) == {"$uuid"}:
        raw = document[tag]
        if type(raw) is not str:
            raise ValueError("legacy oracle UUID is invalid")
        try:
            parsed = UUID(raw)
        except (AttributeError, TypeError, ValueError) as exc:
            raise ValueError("legacy oracle UUID is invalid") from exc
        if str(parsed) != raw:
            raise ValueError("legacy oracle UUID is noncanonical")
        return parsed
    if tag == "$datetime" and set(document) == {"$datetime"}:
        raw = document[tag]
        if type(raw) is not str or not raw.endswith("Z"):
            raise ValueError("legacy oracle datetime is invalid")
        try:
            parsed = datetime.fromisoformat(raw[:-1] + "+00:00")
        except ValueError as exc:
            raise ValueError("legacy oracle datetime is invalid") from exc
        if parsed.tzinfo is None or parsed.utcoffset() != timedelta(0):
            raise ValueError("legacy oracle datetime is not UTC")
        if parsed.isoformat().replace("+00:00", "Z") != raw:
            raise ValueError("legacy oracle datetime is noncanonical")
        return parsed
    if tag == "$enum" and set(document) == {"$enum", "name"}:
        enum_name = document[tag]
        name = document["name"]
        if type(enum_name) is not str:
            raise ValueError("legacy oracle enum is invalid")
        enum_type = _ENUM_TYPES.get(enum_name)
        if enum_type is None or type(name) is not str or name not in enum_type.__members__:
            raise ValueError("legacy oracle enum is invalid")
        return enum_type.__members__[name]
    if tag == "$tuple" and set(document) == {"$tuple"}:
        values = document[tag]
        if type(values) is not list:
            raise ValueError("legacy oracle tuple is invalid")
        return tuple(decode_lossless(item) for item in values)
    if tag in {"$model", "$dataclass"} and set(document) == {tag, "fields"}:
        name = document[tag]
        raw_fields = document["fields"]
        if type(name) is not str or type(raw_fields) is not dict:
            raise ValueError("legacy oracle record is invalid")
        cls: type[object] | None = (
            _MODEL_TYPES.get(name) if tag == "$model" else _DATACLASS_TYPES.get(name)
        )
        if cls is None:
            raise ValueError("legacy oracle record type is not declared")
        expected = (
            set(_declared_model_fields(cast(type[BaseModel], cls)))
            if tag == "$model"
            else {field.name for field in fields(cast(Any, cls))}
        )
        legacy_retirement_shape = (
            tag == "$dataclass"
            and cls in (PersistedActionProposal, PreparedMutationRecord)
            and "authority_retired_at" in expected
            and set(raw_fields) == expected - {"authority_retired_at"}
        )
        if set(raw_fields) != expected and not legacy_retirement_shape:
            raise ValueError("legacy oracle record fields are not exact")
        decoded = {
            key: decode_lossless(item) for key, item in cast(dict[str, object], raw_fields).items()
        }
        if legacy_retirement_shape:
            # The frozen evidence predates retirement markers. Normalize only
            # that exact historical shape; never discard supplied authority.
            decoded["authority_retired_at"] = None
        try:
            if tag == "$model":
                return cast(type[BaseModel], cls).model_validate(decoded, strict=True)
            return cls(**decoded)
        except (TypeError, ValueError) as exc:
            raise ValueError("legacy oracle record is invalid") from exc
    raise ValueError("legacy oracle tag is invalid")


def canonical_transport_bytes(document: Mapping[str, object]) -> bytes:
    return (json.dumps(document, ensure_ascii=True, sort_keys=True, indent=2) + "\n").encode(
        "utf-8"
    )


def require_pre_extension_sources() -> None:
    for relative, expected in PRE_EXTENSION_SOURCE_SHA256.items():
        path = REPOSITORY_ROOT / relative
        if not path.is_file() or path.is_symlink():
            raise RuntimeError(f"pre-extension source path invalid: {relative}")
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise RuntimeError(f"pre-extension source drift: {relative}")
    if set(SearchActionDraft.model_fields) & {
        "scope",
        "target_context_session_id",
        "expected_context_revision",
    }:
        raise RuntimeError("search action contract is no longer pre-extension")


def _closed_json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    document: dict[str, object] = {}
    for key, value in pairs:
        if key in document:
            raise ValueError("frozen legacy search oracle contains duplicate JSON keys")
        document[key] = value
    return document


def _reject_json_constant(value: str) -> object:
    raise ValueError(f"frozen legacy search oracle contains invalid constant: {value}")


def decode_canonical_transport(raw: bytes) -> dict[str, object]:
    try:
        parsed = json.loads(
            raw,
            object_pairs_hook=_closed_json_object,
            parse_constant=_reject_json_constant,
        )
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        raise ValueError("frozen legacy search oracle is invalid JSON") from exc
    if type(parsed) is not dict or canonical_transport_bytes(parsed) != raw:
        raise ValueError("frozen legacy search oracle is not canonical transport JSON")
    return cast(dict[str, object], parsed)


def load_frozen_oracle() -> dict[str, object]:
    if ORACLE_PATH.is_symlink() or not ORACLE_PATH.is_file():
        raise RuntimeError("frozen legacy search oracle is missing")
    raw = ORACLE_PATH.read_bytes()
    if APPROVED_ORACLE_SHA256 is None:
        raise RuntimeError("frozen legacy search oracle digest is not approved")
    if hashlib.sha256(raw).hexdigest() != APPROVED_ORACLE_SHA256:
        raise RuntimeError("frozen legacy search oracle digest mismatch")
    return decode_canonical_transport(raw)
