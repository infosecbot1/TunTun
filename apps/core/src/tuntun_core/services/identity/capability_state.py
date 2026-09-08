from __future__ import annotations

from collections.abc import Iterable

SEARCH_FEATURE_HEAD = "search_0001_experimental_search"
SEARCH_VERSION_TABLE = "alembic_version_experimental_search"

CAPABILITY_OWNER_REVISIONS = {
    "search_capabilities": SEARCH_FEATURE_HEAD,
    "action_authorities": "0004_authentication",
    "memory_authorities": "0005_memory",
}
CAPABILITY_FACADE_NAMES = {
    "search_capabilities": ("search_capabilities", "experimental_search_attempts"),
    "action_authorities": (
        "action_proposals",
        "action_execution_claims",
        "action_receipts",
    ),
    "memory_authorities": (),
}
CAPABILITY_SCHEMA_NAMES = {
    "search_capabilities": (
        SEARCH_VERSION_TABLE,
        "search_capabilities",
        "experimental_search_attempts",
    ),
    "action_authorities": (
        "action_proposals",
        "action_execution_claims",
        "action_receipts",
    ),
    "memory_authorities": ("memory_authorities", "memory_proposals"),
}
CAPABILITY_SCHEMA_PREFIXES = {
    "search_capabilities": (
        SEARCH_VERSION_TABLE,
        "experimental_search_",
        "search_capabilities",
    ),
}
PRECREATED_CAPABILITY_SCHEMA_FAMILIES = frozenset({"action_authorities"})


def capability_schema_names(family: str) -> frozenset[str]:
    return frozenset(CAPABILITY_SCHEMA_NAMES[family])


def capability_schema_inventory(
    family: str,
    installed_schema_names: Iterable[str],
) -> frozenset[str]:
    exact_names = capability_schema_names(family)
    prefixes = CAPABILITY_SCHEMA_PREFIXES.get(family, ())
    return frozenset(
        schema_name
        for schema_name in installed_schema_names
        if schema_name in exact_names or schema_name.startswith(prefixes)
    )


def require_capability_schema_and_facade_absent(
    family: str,
    owning_revision: str,
    *,
    installed_revisions: frozenset[str] = frozenset(),
    installed_facades: frozenset[str] = frozenset(),
    installed_schema_names: frozenset[str] = frozenset(),
) -> None:
    if CAPABILITY_OWNER_REVISIONS.get(family) != owning_revision:
        raise RuntimeError("capability_owning_revision_mismatch")
    revision_installed = owning_revision in installed_revisions
    schema_installed = bool(capability_schema_inventory(family, installed_schema_names))
    if family in PRECREATED_CAPABILITY_SCHEMA_FAMILIES:
        revision_installed = False
        schema_installed = False
    if (
        revision_installed
        or installed_facades.intersection(CAPABILITY_FACADE_NAMES[family])
        or schema_installed
    ):
        raise RuntimeError("not_installed_authority_handler_stale")
