# Owner memory route successful-result validation check

## Result

**Gap confirmed.** The current wrappers reject several important structural substitutions, but they do not guarantee that an exact-class `OpaqueAdminMemoryView`, `MemoryBodyView`, or `MemoryListView` is still a valid complete DTO before publication. A bypass-constructed or otherwise internally altered exact instance can pass the wrapper's type-only checks without rerunning nested field validators or the memory lifecycle/content model validators. Consequently, Task5 cannot yet claim that every malformed successful memory result becomes the uniform `503 owner_read_unavailable` response with no malformed body emission.

## Source evidence

- Detail checks only the exact top-level variant and exact requested handle, then returns the same instance (`apps/core/src/tuntun_core/api/owner_reads.py:325-340`). It does not revalidate `storage_impact`, `count_impact`, `consent_health`, body `content`, timestamps, or cross-field consistency.
- List checks only exact `MemoryListView`, that `items` is a tuple, and that each item has exact `OpaqueAdminMemoryView` type (`owner_reads.py:343-368`). It does not revalidate the list cursor, item fields, nested DTOs, or item lifecycle consistency.
- The DTO validators contain material invariants that those wrappers therefore may skip: ordered lifecycle times, pending-delete/count consistency, consent-state/review consistency, and body content-kind equality (`apps/core/src/tuntun_core/api/identity_memory_dtos.py:355-445`). `MemoryListView` also owns its 100-item bound and cursor grammar (`identity_memory_dtos.py:454-456`).
- `ContractModel` is strict, frozen, extra-forbidden, and assignment-validating, but does not set `revalidate_instances` (`packages/contracts/src/tuntun_contracts/base.py:85-92`). In the installed Pydantic, the default is explicitly `revalidate_instances='never'`, and the documentation states that existing models/dataclasses are not revalidated and that this setting does not propagate to referenced models (`.venv/lib/python3.12/site-packages/pydantic/_internal/_config.py:285-294`; `.venv/lib/python3.12/site-packages/pydantic/config.py:495-529`). Thus strict/frozen construction is valuable but is not proof about an instance made with `model_construct` or bypass alteration.
- FastAPI response processing calls a `TypeAdapter.validate_python` and then serializes the returned value (`.venv/lib/python3.12/site-packages/fastapi/_compat/v2.py:173-205`; `.venv/lib/python3.12/site-packages/fastapi/routing.py:301-338`). With the model's default no-instance-revalidation behavior, the declared `response_model` is not a reliable substitute for explicit reconstruction here. If downstream validation/serialization does fail, `OwnerApiApplication` registers only a `RequestValidationError` handler, not a `ResponseValidationError` mapping to the owner-read 503 contract (`apps/core/src/tuntun_core/api/owner_app.py:65-105`); an unhandled response failure therefore also would not guarantee the required uniform 503.

## What is already covered

- A bad top-level result type is rejected by the exact type guards in both wrappers.
- A detail subclass is rejected and tested (`tests/integration/api/test_owner_app_composition.py:1395-1419`).
- A body projection smuggled into a list is rejected by the exact item-type check and tested without leakage (`test_owner_app_composition.py:1159-1179`).
- A detail result bound to another handle is rejected and tested (`test_owner_app_composition.py:1422-1487`).
- An invalid request-path handle is a different boundary: `OpaqueMemoryHandlePath` rejects it before the reader and the registered request-validation handler returns 422; the focused test confirms the reader is not called (`apps/core/src/tuntun_core/api/routes/owner_reads.py:268-280`; `test_owner_app_composition.py:1288-1310`).
- A valid authorized body remains intentionally accepted and tested (`test_owner_app_composition.py:1182-1205`).

None of these cases exercises an exact allowed top-level class containing invalid nested values or violated model-level invariants.

## Minimal memory-scoped remediation

Add one private, memory-only reconstruction helper in `api/owner_reads.py`, without changing global `ContractModel`, other routes, schema, or wire types:

1. Keep the existing exact top-level and list-item structural checks first, so a list body/subclass is rejected before any reconstruction.
2. Dump the allowed exact instance to Python values with serializer warnings treated as errors, then reconstruct with its exact expected memory model using `model_validate(..., strict=True)`. Catch any dump/validation exception and raise `owner_read_unavailable()`.
3. Require the reconstructed value to have the exact expected class and to equal the supplied instance, preventing normalization or silent repair of a bypass-constructed value.
4. Recheck the requested detail handle or list item tuple/types on the reconstructed value, perform the existing final owner-context revalidation, and return the reconstructed value.

For detail, the expected model is selected only after the current exact allowlist (`OpaqueAdminMemoryView` or `MemoryBodyView`). For list, it is fixed to `MemoryListView`. This is a small internal defensive boundary; it needs an explicit Task5 ownership addition for `api/owner_reads.py` and its focused composition tests, but no user-level product decision or wire-contract change.

Do not solve this by globally setting `revalidate_instances="always"`: that broadens behavior across every contract model, and Pydantic documents that the setting does not automatically propagate to referenced nested model classes.

## Minimal focused tests

Add memory-route cases in `tests/integration/api/test_owner_app_composition.py`:

1. **Detail semantic bypass:** return an exact `MemoryBodyView` made with `model_construct` whose exact nested content is individually valid but whose content kind contradicts the outer memory kind. Include a private sentinel and assert exact 503 body, `no-store`, nonce, and no sentinel leakage.
2. **List nested-type bypass:** return an exact `MemoryListView` containing an exact `OpaqueAdminMemoryView` whose exact nested impact DTO was bypass-constructed with an invalid scalar or whose lifecycle fields are inconsistent. Assert the same uniform 503/no-leakage behavior.
3. Retain the existing valid opaque/body/list 200 cases and existing subclass, body-in-list, wrong-handle, and invalid-path cases.

These two new negative cases prove both nested strict-field validation and outer model-validator execution. No broad suite was run for this source-only check.
