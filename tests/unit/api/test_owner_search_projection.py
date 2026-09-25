from __future__ import annotations

import inspect
from dataclasses import FrozenInstanceError, fields, replace
from typing import cast
from uuid import UUID

import pytest
from tuntun_core.api.owner_admin_dtos import (
    OwnerSearchFilter,
    OwnerSearchResultView,
    OwnerSearchView,
)
from tuntun_core.services.owner_search import (
    OwnerSearchBackupLabel,
    OwnerSearchCatalog,
    OwnerSearchProfileLabel,
    OwnerSearchProviderLabel,
    OwnerSearchRouteLabel,
    project_owner_search,
)

BACKUP_HANDLE = "backh_v1_J4X2Q7M5N3K6R2VTW7C5P2H6Y4D3S7LAF2N6U4R7K3M5Q2ZEV5B3X7J2T6P4D5NWQ3L7C2RY"


def _routes() -> tuple[OwnerSearchRouteLabel, ...]:
    return (
        OwnerSearchRouteLabel("home", "Home", "होम"),
        OwnerSearchRouteLabel("family", "Family + memory", "परिवार और स्मृति"),
        OwnerSearchRouteLabel("approvals", "Approvals", "अनुमोदन"),
        OwnerSearchRouteLabel("people-identity", "People & identity", "लोग और पहचान"),
        OwnerSearchRouteLabel("memory", "Memory", "स्मृति"),
        OwnerSearchRouteLabel("ai-budget", "AI & budget", "एआई और बजट"),
        OwnerSearchRouteLabel("reachy-offline", "Reachy & offline", "रीची और ऑफलाइन"),
        OwnerSearchRouteLabel("privacy", "Privacy", "गोपनीयता"),
        OwnerSearchRouteLabel("privacy-access", "Privacy & access", "गोपनीयता और पहुंच"),
        OwnerSearchRouteLabel("backups", "Backups", "बैकअप"),
        OwnerSearchRouteLabel("audit", "Audit", "ऑडिट"),
        OwnerSearchRouteLabel("system", "System", "सिस्टम"),
    )


def _catalog(*, include_qwen: bool = True) -> OwnerSearchCatalog:
    providers = (OwnerSearchProviderLabel("openai", "OpenAI"),)
    if include_qwen:
        providers = (*providers, OwnerSearchProviderLabel("qwen", "Qwen"))
    return OwnerSearchCatalog(routes=_routes(), providers=providers)


def _profile(identifier: int, label: str) -> OwnerSearchProfileLabel:
    return OwnerSearchProfileLabel(UUID(int=identifier), label)


def _backup(
    identifier: int,
    label: str,
    *,
    handle: str = BACKUP_HANDLE,
) -> OwnerSearchBackupLabel:
    return OwnerSearchBackupLabel(UUID(int=identifier), handle, label)


def _result(
    result_id: str,
    kind: str,
    label: str,
    target_route: str,
) -> OwnerSearchResultView:
    validated = OwnerSearchResultView.model_validate(
        {
            "result_id": result_id,
            "kind": kind,
            "label": label,
            "target_route": target_route,
            "description": None,
        },
        strict=True,
    )
    return validated.model_copy(update={"label": label})


def _view(
    query: str,
    *results: OwnerSearchResultView,
    truncated: bool = False,
) -> OwnerSearchView:
    return OwnerSearchView(query=query, results=results, truncated=truncated)


def _project(
    query: str,
    *,
    limit: int = 8,
    catalog: OwnerSearchCatalog | None = None,
    profiles: tuple[OwnerSearchProfileLabel, ...] = (),
    backups: tuple[OwnerSearchBackupLabel, ...] = (),
) -> OwnerSearchView:
    return project_owner_search(
        OwnerSearchFilter(query=query, limit=limit),
        catalog or _catalog(),
        profiles,
        backups,
    )


@pytest.mark.parametrize(
    "query",
    (
        "Privacy & access",
        "गोपनीयता और पहुंच",
        "privacy-access",
        "privacy access",
    ),
)
def test_english_hindi_and_route_id_terms_map_to_one_route_result(query: str) -> None:
    assert _project(query) == _view(
        query,
        _result("route:privacy-access", "route", "Privacy & access", "privacy-access"),
    )


def test_nfc_casefold_and_unicode_whitespace_match_without_rewriting_label() -> None:
    original_label = "Shalini e\u0301 🌻"
    query = "\u2003SHALINI\u00a0É\u2009"
    profile = _profile(11, original_label)

    observed = _project(query, profiles=(profile,))

    assert observed == _view(
        query,
        _result(
            f"owner_record:profile:{profile.profile_id}",
            "owner_record",
            original_label,
            "people-identity",
        ),
    )
    assert observed.results[0].label == "Shalini e\u0301 🌻"
    assert observed.results[0].label != "Shalini é 🌻"


def test_exact_prefix_token_prefix_and_substring_match_tiers_are_ordered() -> None:
    exact = _profile(21, "mem")
    token_prefix = _profile(22, "Family memory")
    substring = _backup(31, "backup-commemorative-copy")

    assert _project(
        "mem",
        profiles=(token_prefix, exact),
        backups=(substring,),
    ) == _view(
        "mem",
        _result(
            f"owner_record:profile:{exact.profile_id}",
            "owner_record",
            "mem",
            "people-identity",
        ),
        _result("route:family", "route", "Family + memory", "family"),
        _result("route:memory", "route", "Memory", "memory"),
        _result(
            f"owner_record:profile:{token_prefix.profile_id}",
            "owner_record",
            "Family memory",
            "people-identity",
        ),
        _result(
            f"owner_record:backup:{BACKUP_HANDLE}",
            "owner_record",
            "backup-commemorative-copy",
            "backups",
        ),
    )


def test_unknown_term_and_normalized_empty_query_return_empty_without_truncation() -> None:
    profile = _profile(41, "Household adult")
    backup = _backup(42, "backup-nightly-confirmation")
    populated_four_source_corpus = {
        "catalog": _catalog(),
        "profiles": (profile,),
        "backups": (backup,),
    }

    assert _project("zzzz-no-owner-result", **populated_four_source_corpus) == _view(
        "zzzz-no-owner-result"
    )

    whitespace_only = "\u2003\u00a0\u202f"
    assert _project(whitespace_only, **populated_four_source_corpus) == _view(whitespace_only)


def test_nonmatching_candidates_do_not_contribute_to_limit_or_truncated() -> None:
    match = _profile(51, "Needle")
    nonmatches = tuple(
        _backup(
            60 + index,
            f"backup-unrelated-confirmation-{index}",
            handle=BACKUP_HANDLE[:-1] + chr(65 + index),
        )
        for index in range(4)
    )

    assert _project(
        "Needle",
        limit=1,
        profiles=(match,),
        backups=nonmatches,
    ) == _view(
        "Needle",
        _result(
            f"owner_record:profile:{match.profile_id}",
            "owner_record",
            "Needle",
            "people-identity",
        ),
        truncated=False,
    )


def test_source_label_identity_order_and_duplicate_label_preservation_are_exact() -> None:
    first = _profile(71, "Home")
    second = _profile(72, "Home")
    home_backup = _backup(73, "backup-Home")

    assert _project(
        "Home",
        profiles=(second, first),
        backups=(home_backup,),
    ) == _view(
        "Home",
        _result("route:home", "route", "Home", "home"),
        _result(
            f"owner_record:profile:{first.profile_id}",
            "owner_record",
            "Home",
            "people-identity",
        ),
        _result(
            f"owner_record:profile:{second.profile_id}",
            "owner_record",
            "Home",
            "people-identity",
        ),
        _result(
            f"owner_record:backup:{BACKUP_HANDLE}",
            "owner_record",
            "backup-Home",
            "backups",
        ),
    )

    openai_profile = _profile(74, "OpenAI")
    openai_backup = _backup(75, "backup-OpenAI")
    assert _project(
        "OpenAI",
        profiles=(openai_profile,),
        backups=(openai_backup,),
    ) == _view(
        "OpenAI",
        _result(
            f"owner_record:profile:{openai_profile.profile_id}",
            "owner_record",
            "OpenAI",
            "people-identity",
        ),
        _result("owner_record:provider:openai", "owner_record", "OpenAI", "ai-budget"),
        _result(
            f"owner_record:backup:{BACKUP_HANDLE}",
            "owner_record",
            "backup-OpenAI",
            "backups",
        ),
    )


@pytest.mark.parametrize("limit", (1, 8, 20))
def test_limits_one_eight_twenty_and_truncated_use_complete_authorized_corpus(
    limit: int,
) -> None:
    profiles = tuple(_profile(100 + index, f"Needle profile {index:02d}") for index in range(16))
    backups = tuple(
        _backup(
            200 + index,
            f"backup-needle-{index:02d}",
            handle=BACKUP_HANDLE[:-1] + chr(65 + index),
        )
        for index in range(8)
    )
    full_results = tuple(
        _result(
            f"owner_record:profile:{profile.profile_id}",
            "owner_record",
            profile.label,
            "people-identity",
        )
        for profile in profiles
    ) + tuple(
        _result(
            f"owner_record:backup:{backup.backup_handle}",
            "owner_record",
            backup.label,
            "backups",
        )
        for backup in backups
    )

    observed = _project(
        "Needle",
        limit=limit,
        profiles=tuple(reversed(profiles)),
        backups=tuple(reversed(backups)),
    )

    assert observed == _view("Needle", *full_results[:limit], truncated=True)


@pytest.mark.parametrize("query", ("no-match", " \u3000 "))
def test_profile_corpus_overflow_fails_before_query_filtering(query: str) -> None:
    profiles = tuple(_profile(1_000 + index, f"Profile {index:02d}") for index in range(17))

    with pytest.raises(ValueError, match="owner search profile corpus is invalid"):
        _project(query, profiles=profiles)


@pytest.mark.parametrize("query", ("no-match", " \u3000 "))
def test_backup_corpus_overflow_fails_before_query_filtering(query: str) -> None:
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"
    backups = tuple(
        _backup(
            2_000 + index,
            f"backup-boundary-{index:03d}",
            handle=BACKUP_HANDLE[:-2] + alphabet[index // 32] + alphabet[index % 32],
        )
        for index in range(257)
    )

    with pytest.raises(ValueError, match="owner search backup corpus is invalid"):
        _project(query, backups=backups)


def test_provider_membership_is_openai_plus_optional_qwen_only() -> None:
    assert _project("OpenAI", catalog=_catalog(include_qwen=False)) == _view(
        "OpenAI",
        _result("owner_record:provider:openai", "owner_record", "OpenAI", "ai-budget"),
    )
    assert _project("Qwen", catalog=_catalog(include_qwen=False)) == _view("Qwen")
    assert _project("Qwen", catalog=_catalog(include_qwen=True)) == _view(
        "Qwen",
        _result("owner_record:provider:qwen", "owner_record", "Qwen", "ai-budget"),
    )


def test_result_ids_targets_and_null_descriptions_are_exact() -> None:
    profile = _profile(301, "AI")
    backup = _backup(302, "backup-AI")

    observed = _project("AI", profiles=(profile,), backups=(backup,))

    assert observed == _view(
        "AI",
        _result(
            f"owner_record:profile:{profile.profile_id}",
            "owner_record",
            "AI",
            "people-identity",
        ),
        _result("route:ai-budget", "route", "AI & budget", "ai-budget"),
        _result("owner_record:provider:openai", "owner_record", "OpenAI", "ai-budget"),
        _result(
            f"owner_record:backup:{BACKUP_HANDLE}",
            "owner_record",
            "backup-AI",
            "backups",
        ),
    )
    assert tuple(result.description for result in observed.results) == (None, None, None, None)
    assert str(backup.backup_id) not in observed.results[3].result_id
    assert observed.results[3].result_id == f"owner_record:backup:{BACKUP_HANDLE}"
    assert len(observed.results[3].result_id) == 101


def test_duplicate_logical_identity_or_invalid_catalog_fails_closed() -> None:
    profile = _profile(401, "Owner alpha")
    duplicate_profile = _profile(401, "Owner beta")
    backup = _backup(
        402,
        "backup-Owner-alpha",
        handle=BACKUP_HANDLE[:-1] + "A",
    )
    duplicate_backup = _backup(
        402,
        "backup-Owner-beta",
        handle=BACKUP_HANDLE[:-1] + "B",
    )

    with pytest.raises(ValueError):
        _project("Owner", profiles=(profile, duplicate_profile))
    with pytest.raises(ValueError):
        _project("Owner", backups=(backup, duplicate_backup))
    with pytest.raises(ValueError):
        OwnerSearchCatalog(
            routes=tuple(reversed(_routes())),
            providers=(OwnerSearchProviderLabel("openai", "OpenAI"),),
        )
    with pytest.raises(ValueError):
        OwnerSearchCatalog(
            routes=_routes(),
            providers=(
                OwnerSearchProviderLabel("openai", "OpenAI"),
                OwnerSearchProviderLabel("openai", "OpenAI"),
            ),
        )

    routes = _routes()
    with pytest.raises(ValueError):
        OwnerSearchCatalog(
            routes=(replace(routes[0], english_label="Start"), *routes[1:]),
            providers=(OwnerSearchProviderLabel("openai", "OpenAI"),),
        )
    with pytest.raises(ValueError):
        OwnerSearchCatalog(
            routes=(replace(routes[0], hindi_label="आरंभ"), *routes[1:]),
            providers=(OwnerSearchProviderLabel("openai", "OpenAI"),),
        )
    with pytest.raises(ValueError):
        OwnerSearchCatalog(
            routes=routes,
            providers=(OwnerSearchProviderLabel("openai", "Open AI"),),
        )
    with pytest.raises(ValueError):
        OwnerSearchCatalog(
            routes=routes,
            providers=(
                OwnerSearchProviderLabel("openai", "OpenAI"),
                OwnerSearchProviderLabel("qwen", "QWEN"),
            ),
        )


def test_projection_interface_has_no_body_summary_provenance_or_device_input() -> None:
    assert tuple(inspect.signature(project_owner_search).parameters) == (
        "filters",
        "catalog",
        "profiles",
        "backups",
    )
    assert tuple(field.name for field in fields(OwnerSearchRouteLabel)) == (
        "route_id",
        "english_label",
        "hindi_label",
    )
    assert tuple(field.name for field in fields(OwnerSearchProviderLabel)) == (
        "provider",
        "label",
    )
    assert tuple(field.name for field in fields(OwnerSearchCatalog)) == ("routes", "providers")
    assert tuple(field.name for field in fields(OwnerSearchProfileLabel)) == (
        "profile_id",
        "label",
    )
    assert tuple(field.name for field in fields(OwnerSearchBackupLabel)) == (
        "backup_id",
        "backup_handle",
        "label",
    )
    forbidden = {"body", "summary", "provenance", "device", "devices"}
    all_record_fields = {
        field.name
        for record in (
            OwnerSearchRouteLabel,
            OwnerSearchProviderLabel,
            OwnerSearchCatalog,
            OwnerSearchProfileLabel,
            OwnerSearchBackupLabel,
        )
        for field in fields(record)
    }
    assert forbidden.isdisjoint(all_record_fields)

    route = _routes()[0]
    assert not hasattr(route, "__dict__")
    with pytest.raises(FrozenInstanceError):
        route.english_label = "Changed"

    filters = OwnerSearchFilter(query="Owner", limit=8)
    with pytest.raises(TypeError):
        project_owner_search(filters, _catalog(), cast(tuple[OwnerSearchProfileLabel, ...], []), ())
    with pytest.raises(TypeError):
        OwnerSearchProfileLabel(cast(UUID, "not-a-uuid"), "Owner")
    with pytest.raises(TypeError):
        OwnerSearchProfileLabel(UUID(int=501), cast(str, b"Owner"))
    with pytest.raises(TypeError):
        OwnerSearchRouteLabel(cast(str, b"home"), "Home", "होम")
    with pytest.raises(TypeError):
        OwnerSearchBackupLabel(UUID(int=502), cast(str, b"backh_v1_invalid"), "backup-Owner")
    with pytest.raises(TypeError):
        OwnerSearchCatalog(
            routes=cast(tuple[OwnerSearchRouteLabel, ...], list(_routes())),
            providers=(OwnerSearchProviderLabel("openai", "OpenAI"),),
        )
    with pytest.raises(TypeError):
        project_owner_search(cast(OwnerSearchFilter, object()), _catalog(), (), ())
    with pytest.raises(TypeError):
        project_owner_search(
            filters,
            _catalog(),
            (),
            (),
            devices=(),
        )
