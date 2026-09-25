from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Final, Literal
from uuid import UUID

from pydantic import TypeAdapter
from tuntun_core.api.lifecycle_dtos import BackupConfirmationLabel
from tuntun_core.api.owner_admin_dtos import (
    OwnerConsoleRouteId,
    OwnerSearchFilter,
    OwnerSearchResultView,
    OwnerSearchView,
)
from tuntun_core.api.profile_consent_dtos import DisplayLabel

CANONICAL_OWNER_SEARCH_ROUTE_LABELS: Final[tuple[tuple[OwnerConsoleRouteId, str, str], ...]] = (
    ("home", "Home", "होम"),
    ("family", "Family + memory", "परिवार और स्मृति"),
    ("approvals", "Approvals", "अनुमोदन"),
    ("people-identity", "People & identity", "लोग और पहचान"),
    ("memory", "Memory", "स्मृति"),
    ("ai-budget", "AI & budget", "एआई और बजट"),
    ("reachy-offline", "Reachy & offline", "रीची और ऑफलाइन"),
    ("privacy", "Privacy", "गोपनीयता"),
    ("privacy-access", "Privacy & access", "गोपनीयता और पहुंच"),
    ("backups", "Backups", "बैकअप"),
    ("audit", "Audit", "ऑडिट"),
    ("system", "System", "सिस्टम"),
)

_ROUTE_IDS: Final = frozenset(route_id for route_id, _, _ in CANONICAL_OWNER_SEARCH_ROUTE_LABELS)
_DISPLAY_LABEL: Final[TypeAdapter[str]] = TypeAdapter(DisplayLabel)
_BACKUP_LABEL: Final[TypeAdapter[str]] = TypeAdapter(BackupConfirmationLabel)
_BACKUP_HANDLE = re.compile(r"^backh_v1_[A-Z2-7]{72}$", re.ASCII)


def _exact_text(value: object, field_name: str, *, maximum: int = 256) -> str:
    if type(value) is not str:
        raise TypeError(f"{field_name} must be an exact string")
    text = value
    if not 1 <= len(text) <= maximum or any(
        ord(character) < 32 or ord(character) == 127 for character in text
    ):
        raise ValueError(f"{field_name} is invalid")
    return text


@dataclass(frozen=True, slots=True)
class OwnerSearchRouteLabel:
    route_id: OwnerConsoleRouteId
    english_label: str
    hindi_label: str

    def __post_init__(self) -> None:
        if type(self.route_id) is not str:
            raise TypeError("owner search route id must be an exact string")
        if self.route_id not in _ROUTE_IDS:
            raise ValueError("owner search route id is invalid")
        _exact_text(self.english_label, "owner search English route label")
        _exact_text(self.hindi_label, "owner search Hindi route label")


@dataclass(frozen=True, slots=True)
class OwnerSearchProviderLabel:
    provider: Literal["openai", "qwen"]
    label: str

    def __post_init__(self) -> None:
        if type(self.provider) is not str:
            raise TypeError("owner search provider must be an exact string")
        if self.provider not in {"openai", "qwen"}:
            raise ValueError("owner search provider is invalid")
        _exact_text(self.label, "owner search provider label")


@dataclass(frozen=True, slots=True)
class OwnerSearchCatalog:
    routes: tuple[OwnerSearchRouteLabel, ...]
    providers: tuple[OwnerSearchProviderLabel, ...]

    def __post_init__(self) -> None:
        if type(self.routes) is not tuple or any(
            type(route) is not OwnerSearchRouteLabel for route in self.routes
        ):
            raise TypeError("owner search routes must be an exact route-label tuple")
        if type(self.providers) is not tuple or any(
            type(provider) is not OwnerSearchProviderLabel for provider in self.providers
        ):
            raise TypeError("owner search providers must be an exact provider-label tuple")
        expected_routes = tuple(
            OwnerSearchRouteLabel(route_id, english, hindi)
            for route_id, english, hindi in CANONICAL_OWNER_SEARCH_ROUTE_LABELS
        )
        if self.routes != expected_routes:
            raise ValueError("owner search routes must match the canonical catalog")
        expected_provider_sets = (
            (OwnerSearchProviderLabel("openai", "OpenAI"),),
            (
                OwnerSearchProviderLabel("openai", "OpenAI"),
                OwnerSearchProviderLabel("qwen", "Qwen"),
            ),
        )
        if self.providers not in expected_provider_sets:
            raise ValueError("owner search providers must match the canonical catalog")


@dataclass(frozen=True, slots=True)
class OwnerSearchProfileLabel:
    profile_id: UUID
    label: str

    def __post_init__(self) -> None:
        if type(self.profile_id) is not UUID:
            raise TypeError("owner search profile id must be an exact UUID")
        if type(self.label) is not str:
            raise TypeError("owner search profile label must be an exact string")
        _DISPLAY_LABEL.validate_python(self.label, strict=True)


@dataclass(frozen=True, slots=True)
class OwnerSearchBackupLabel:
    backup_id: UUID
    backup_handle: str
    label: str

    def __post_init__(self) -> None:
        if type(self.backup_id) is not UUID:
            raise TypeError("owner search backup id must be an exact UUID")
        if type(self.backup_handle) is not str:
            raise TypeError("owner search backup handle must be an exact string")
        if _BACKUP_HANDLE.fullmatch(self.backup_handle) is None:
            raise ValueError("owner search backup handle is invalid")
        if type(self.label) is not str:
            raise TypeError("owner search backup label must be an exact string")
        _BACKUP_LABEL.validate_python(self.label, strict=True)


def project_owner_search(
    filters: OwnerSearchFilter,
    catalog: OwnerSearchCatalog,
    profiles: tuple[OwnerSearchProfileLabel, ...],
    backups: tuple[OwnerSearchBackupLabel, ...],
) -> OwnerSearchView:
    if type(filters) is not OwnerSearchFilter:
        raise TypeError("owner search filters must have the exact public type")
    validated_filters = OwnerSearchFilter.model_validate(
        filters.model_dump(mode="python"),
        strict=True,
    )
    if type(catalog) is not OwnerSearchCatalog:
        raise TypeError("owner search catalog must have the exact type")
    if type(profiles) is not tuple or any(
        type(profile) is not OwnerSearchProfileLabel for profile in profiles
    ):
        raise TypeError("owner search profiles must be an exact profile-label tuple")
    if type(backups) is not tuple or any(
        type(backup) is not OwnerSearchBackupLabel for backup in backups
    ):
        raise TypeError("owner search backups must be an exact backup-label tuple")
    if len(profiles) > 16 or len({profile.profile_id for profile in profiles}) != len(profiles):
        raise ValueError("owner search profile corpus is invalid")
    if len(backups) > 256 or len({backup.backup_id for backup in backups}) != len(backups):
        raise ValueError("owner search backup corpus is invalid")

    normalized_query = _normalized(validated_filters.query)
    if not normalized_query:
        return OwnerSearchView(query=validated_filters.query, results=(), truncated=False)

    candidates: list[_OwnerSearchCandidate] = []
    for route in catalog.routes:
        route_id = str(route.route_id)
        terms = (
            route.english_label,
            route.hindi_label,
            route_id,
            route_id.replace("-", " "),
        )
        tier = min(_match_tier(normalized_query, _normalized(term)) for term in terms)
        if tier < 3:
            candidates.append(
                _OwnerSearchCandidate(
                    tier=tier,
                    source_priority=0,
                    normalized_label=_normalized(route.english_label),
                    logical_identity=route_id,
                    result_id=f"route:{route_id}",
                    kind="route",
                    label=route.english_label,
                    target_route=route.route_id,
                )
            )
    for profile in profiles:
        tier = _match_tier(normalized_query, _normalized(profile.label))
        if tier < 3:
            candidates.append(
                _OwnerSearchCandidate(
                    tier=tier,
                    source_priority=1,
                    normalized_label=_normalized(profile.label),
                    logical_identity=str(profile.profile_id),
                    result_id=f"owner_record:profile:{profile.profile_id}",
                    kind="owner_record",
                    label=profile.label,
                    target_route="people-identity",
                )
            )
    for provider in catalog.providers:
        tier = _match_tier(normalized_query, _normalized(provider.label))
        if tier < 3:
            candidates.append(
                _OwnerSearchCandidate(
                    tier=tier,
                    source_priority=2,
                    normalized_label=_normalized(provider.label),
                    logical_identity=provider.provider,
                    result_id=f"owner_record:provider:{provider.provider}",
                    kind="owner_record",
                    label=provider.label,
                    target_route="ai-budget",
                )
            )
    for backup in backups:
        tier = _match_tier(normalized_query, _normalized(backup.label))
        if tier < 3:
            candidates.append(
                _OwnerSearchCandidate(
                    tier=tier,
                    source_priority=3,
                    normalized_label=_normalized(backup.label),
                    logical_identity=str(backup.backup_id),
                    result_id=f"owner_record:backup:{backup.backup_handle}",
                    kind="owner_record",
                    label=backup.label,
                    target_route="backups",
                )
            )

    unique_candidates: dict[tuple[int, str], _OwnerSearchCandidate] = {}
    for candidate in candidates:
        unique_candidates.setdefault(
            (candidate.source_priority, candidate.logical_identity),
            candidate,
        )
    eligible = sorted(
        unique_candidates.values(),
        key=lambda candidate: (
            candidate.tier,
            candidate.source_priority,
            candidate.normalized_label,
            candidate.logical_identity,
        ),
    )[: validated_filters.limit + 1]
    results = tuple(candidate.to_result() for candidate in eligible[: validated_filters.limit])
    return OwnerSearchView(
        query=validated_filters.query,
        results=results,
        truncated=len(eligible) > validated_filters.limit,
    )


def _normalized(value: str) -> str:
    return " ".join(unicodedata.normalize("NFC", value).split()).casefold()


def _match_tier(query: str, term: str) -> int:
    if term == query:
        return 0
    if term.startswith(query) or any(token.startswith(query) for token in term.split()):
        return 1
    if query in term:
        return 2
    return 3


@dataclass(frozen=True, slots=True)
class _OwnerSearchCandidate:
    tier: int
    source_priority: int
    normalized_label: str
    logical_identity: str
    result_id: str
    kind: Literal["owner_record", "route"]
    label: str
    target_route: OwnerConsoleRouteId

    def to_result(self) -> OwnerSearchResultView:
        validated = OwnerSearchResultView.model_validate(
            {
                "result_id": self.result_id,
                "kind": self.kind,
                "label": self.label,
                "target_route": self.target_route,
                "description": None,
            },
            strict=True,
        )
        return validated.model_copy(update={"label": self.label})
