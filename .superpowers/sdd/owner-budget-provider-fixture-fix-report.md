# Owner provider/budget fixture migration report

## Root cause and change

`_Reads.providers` and `_Reads.budget` returned the legacy mutation DTOs
`ProviderListView` and `BudgetView`. The GET routes now require the exact
GET-only `OwnerProviderListView` and `OwnerBudgetView`, so both successful
owner-context cases failed closed with HTTP 503.

The fixture now supplies validated GET-only values: the frozen three-route
OpenAI matrix, independent current FX evidence, complete nullable metadata,
truthful current source states, recorded accounting, a `none` freeze, and the
required `updated_at=None`. The test retains the legacy DTO imports solely for
new explicit coverage that both legacy result types still fail closed.

## Verification

- RED: `uv run pytest tests/integration/api/test_owner_app_composition.py -k test_owner_read_routes_delegate_exact_verified_context`
  - 2 failed (providers and budget), 6 passed, 112 deselected; each failure
    was the expected 503-versus-200 mismatch.
- GREEN: `uv run pytest tests/integration/api/test_owner_app_composition.py -k 'test_owner_read_routes_delegate_exact_verified_context or test_owner_provider_budget_reads_reject_legacy_mutation_dtos'`
  - 10 passed, 112 deselected.
- Full target: `uv run pytest tests/integration/api/test_owner_app_composition.py`
  - 122 passed.
- Static checks:
  - `uv run ruff check tests/integration/api/test_owner_app_composition.py` — passed.
  - `uv run ruff format --check tests/integration/api/test_owner_app_composition.py` — 1 file already formatted.
  - `git diff --check -- tests/integration/api/test_owner_app_composition.py` — passed.

## Integrity and concerns

- SHA-256 before this report was written:
  `524f5dd9d4258f3486129394243b50cf9142fe2cd1bb6a9bb18324ae44e80d38`
  for `tests/integration/api/test_owner_app_composition.py`.
- The target test file was already dirty at assignment; its current scoped
  unstaged stat is 503 additions and 11 deletions. This report makes no claim
  that the entire shared-file diff belongs to this fixture migration.
- Pytest emitted one inherited LangChain pending-deprecation warning. No
  production DTO, route, client, dependency, Git, or live-system change was
  made.
