# Shared guest identity builder retirement review

## Verdict and application gate

Source audit supports deleting only `_build_sql_identity_container` and its external ingress import **after all fifteen planned external migrations are applied**. At this review's first source read, three external definitions had migrated and twelve calls still existed: exactly the seven definitions in `guest-external-ingress-delta.md` and the five in `guest-external-stop-delta.md`. Do not delete the helper before those remaining replacements land.

The source module was SHA-256 `f2102aa9cd05beff74afafc342720506f5976da03b93c54c1316b2c86f839e00`. External source changed concurrently through ROOT's disjoint migrations; the later read was `85dbaeb1b7f3e5b92d96f16deac2b2e890bfcbf1e09792d7491eb0d5dc098a5c`. This is a conditional retirement proposal, not a claim that all consumers have already disappeared or that final tests pass.

Fresh `rg` source searches for the exact helper name, the source module name, import aliases, and direct dynamic import/getattr references found:

- One definition at `tests/integration/identity/test_profile_consent_migration.py:243`; no call remaining in its defining module.
- One import binding and the twelve pending calls in `tests/integration/identity/test_guest_cloud_signed_event_ingress.py`.
- The only other Python imports of the defining module are `tests/fixtures/search_answer_path.py:61` and `tests/integration/search/test_search_durable_subject_binding.py:25`; both import only `_insert_household`, which must remain untouched.
- No other source import alias, star import, re-export, or dynamic name reference to this helper was found. Historical Markdown/proposal references are documentation, not runtime callers.

## Exact safe deletion hunks

Apply these only once a fresh source search shows the helper definition and external import as the only two Python occurrences of `_build_sql_identity_container`. Preserve all neighboring helpers, fixtures, tests, and production files.

```diff
*** Begin Patch
*** Update File: tests/integration/identity/test_profile_consent_migration.py
@@
-def _build_sql_identity_container(migrated_sqlcipher_engine, clock):
-    keys = task1_test_identity_keys()
-    uow_factory, uow_factory_budget_guard = build_test_task1_accounting_factory(
-        migrated_sqlcipher_engine.engine,
-        clock,
-        keys,
-    )
-    return (
-        keys,
-        uow_factory,
-        build_task1_identity_container(
-            uow_factory,
-            clock,
-            keys,
-            budget_guard=uow_factory_budget_guard,
-        ),
-    )
-
-
 class _PresentationSource:
*** Update File: tests/integration/identity/test_guest_cloud_signed_event_ingress.py
@@
     _REACHY_SIGNING_KEY_ID,
-    _build_sql_identity_container,
     _ChallengeResponder,
*** End Patch
```

## Only two newly unused dependency bindings

The helper is the sole use of `build_task1_identity_container` and `build_test_task1_accounting_factory` in its defining module. Deleting the helper without reconciling those two imports leaves unused imports. The following narrowly accompanying import cleanup is source-proven and removes no additional helper or behavior:

```diff
*** Begin Patch
*** Update File: tests/integration/identity/test_profile_consent_migration.py
@@
-from tuntun_core.bootstrap.container import (
-    build_task1_identity_container,
-    build_task1_sqlcipher_uow_factory,
-)
+from tuntun_core.bootstrap.container import build_task1_sqlcipher_uow_factory
@@
-from tests.identity_support import (
-    build_test_task1_accounting_factory,
-    task1_test_identity_keys,
-)
+from tests.identity_support import task1_test_identity_keys
*** End Patch
```

Keep all other imports. In particular:

- `_build_sql_uow_factory` remains necessary for ten existing unmigrated tests (current lines 1900, 2282, 2391, 2451, 2490, 2550, 2596, 2641, 2701, and 2784); do not delete, rewrite, or run those tests under this cleanup.
- `build_task1_sqlcipher_uow_factory` remains used by that helper and three direct presentation-repository tests (lines 533, 599, and 653).
- `task1_test_identity_keys` remains used by `_build_sql_uow_factory`, those three direct tests, and `_sql_consent_receipt`'s commitment key ID (line 2192).
- `_insert_household`, all guest SQL/signing/presentation helpers, `_PresentationSource`, and the remaining external imports retain live users. No surrounding cleanup is warranted by this audit.

## Counter and verification boundaries

Fresh source counting of `build_task1_identity_container(` under `tests` found **56 named expressions total**, including the one accepted `tests/owner_lockout_support.py:2033` composition expression. The existing “remaining full-builder” counter excludes that accepted expression and is therefore **55**. This retirement removes exactly the helper's one expression at line 253: **55 → 54 remaining**, or 56 → 55 total. It does not remove fifteen direct full-builder expressions; the fifteen external calls all shared this one helper. No service-only or production counter changes are implied.

ROOT's final checks should confirm zero Python references to `_build_sql_identity_container`, unchanged non-target helper/test bodies, and only this one direct expression removed. ROOT owns focused statics and the planned final 64-case accepted run, including real fixture teardown evidence. This agent performed only read-only shell source inspection and authored this Markdown; no Python, imports, tests, native runtime, Git, cleanup, or Python edits were performed. The full family goal remains active.
