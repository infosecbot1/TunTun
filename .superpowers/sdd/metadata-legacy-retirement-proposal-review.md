# Legacy metadata enrollment helper retirement — independent review

**Spec: ACCEPT. Quality: ACCEPT, limited to the exact single-helper deletion.** No source caller or fixture-resolution blocker was found for removing `_enrollment`; removing or redirecting the shared legacy fixture remains unsupported.

Reviewed the complete `metadata-legacy-retirement-proposal.md`, SHA-256 `d657552f9831275458f7a0a82fe609c37425710b3d5c873b429a049e10e25941`, against frozen metadata `090e2de800bfd33e4abb93ddab0960277e24ff66549316c4458575a0284203f1` and the actual importing modules/conftest configuration. The tail13 prerequisite now has saved terminal success, and the independent final89 execution audit is separately recorded. Neither is evidence for an unexecuted deletion successor.

## Exact hunk and continuing callers

Independent text extraction of the proposed hunk matches one unique current source span: the complete **73-line `_enrollment` function plus its two separating blank lines**, with no added line. Removing that span in memory eliminates the sole exact-token `_enrollment` occurrence. It leaves the adjacent `_accepted_enrollment`, every other helper/test/import, the whole legacy fixture/finalizer and `def _metadata_sql(rt: Runtime) -> list[str]` unchanged. No annotation adjustment, replacement wrapper or import cleanup is necessary.

Repository Python-source search for the module found the same five importing files, all at the proposal's pinned bytes:

- `test_owner_overview_views.py`: legacy `metadata_runtime = metadata_support.runtime`; three external `_profile` call expressions.
- `test_owner_overview_snapshots.py`: legacy `metadata_runtime = support.runtime`; six `_profile` call expressions.
- `test_owner_overview_http.py`: one direct `Clock()` construction; five `_profile` call expressions.
- `test_owner_search_http.py`: one direct `Clock()` construction; one `_profile` call expression.
- `test_owner_search_views.py`: seven `_profile` call expressions.

Thus the proposal correctly preserves five consumers, two fixture aliases, two direct Clock constructions and 22 profile-call expressions. No importing file accesses `_enrollment`; searches of the observed aliases and dynamic-access/import expressions found no hidden use of this helper. No direct/wildcard import from this module appears elsewhere in repository Python source. This is bounded repository source evidence, not a guarantee about arbitrary out-of-repository dynamic callers.

## Fixture and import preservation

The actual `runtime` is a decorated async fixture requesting `migrated_database`; the latter remains defined in `tests/integration/storage/conftest.py`. The root conftest registers `tests.identity_support`, and no conftest redirects these `metadata_runtime` aliases. `pyproject.toml` includes `tests` in normal discovery. Therefore the aliases are active fixture dependencies, not unused annotations, even though this module's own tests no longer request `runtime`.

Keeping `Clock`, `Runtime`, `runtime`, `_profile` and **all existing imports** is correct. The legacy runtime still constructs the clock/dataclass/factory, seeds real credential/session fixture data, installs its observer and owns its old finalizer; external modules still depend on those exact interfaces. Existing accepted tests also retain independent key, dataclass replacement, canonical helper and genuine approval usages. The accepted `persona_metadata_runtime` alias is a distinct fixture and must not silently replace the external legacy aliases.

The deletion hunk cannot alter any current test predicate, native owner, transaction or SQL outcome because no current caller invokes it. It also does not eliminate any full-builder expression or prove the remaining cross-module native lifetimes safe. The proposal appropriately leaves those migrations separate, avoids manufactured missing-helper RED and requires a fresh source comparison plus ROOT's accepted regression after deletion.

Source verdict applies only to the exact reviewed hunk. No source edit, import, Python/static/test/native execution, Git or network operation was performed here. The broader subject-only next-selection suggestion is preparatory inventory, not approval to change fixture aliases or implement those migrations.
