### Spec Compliance

- ✅ Spec compliant for the five-path change: both readers use the one shared sibling suffix and reject a `current` target that is the releases root, outside releases, or not a directory (`scripts/collect_target_runtime.py:37`, `scripts/collect_target_runtime.py:169-180`, `scripts/run_release_ceremony.py:268-283`). The installer writes the canonical observation beside the copied release rather than into it, and verification hashes the unexcluded release tree (`scripts/run_release_ceremony.py:1136-1149`, `scripts/run_release_ceremony.py:1082-1093`). No fallback, global runtime-root record, dual write, migration, trust-root change, or candidate-file exclusion appears in the diff.
- ⚠️ Cannot verify from the diff: preservation of the pre-existing record schema, qualification/commissioning checks, and evidence-hash semantics outside the displayed hunks; ROOT should retain its fresh selected-suite gate. The diff did not include `_tree_manifest` in full, so I made one focused source check because the changed verifier now depends on it: it delegates with an empty exclusion set and preserves the existing canonical file-record hash behavior (`scripts/run_release_ceremony.py:200-218`).

### Strengths

- The install regression parameterizes all required candidate-manifest combinations, asserts exact copied bytes and full-tree equality, then proves each candidate-owned manifest name participates in tamper detection (`tests/release/test_release_ceremony_production.py:584-591`, `tests/release/test_release_ceremony_production.py:609-655`, `tests/release/test_release_ceremony_production.py:673-681`).
- The new focused reader tests cover both consumers, candidate-local decoys, absent/symlink sibling records without fallback, current switches, and releases-root/file/outside link targets (`tests/unit/test_installed_release_record_location.py:46-122`).
- The shared synthetic fixture now models the same sibling layout as production (`tests/security/task5_evidence_support.py:499-510`).
- ROOT's fresh selection passed 92 tests, and Ruff check, format check, and whitespace check passed (`.superpowers/sdd/release-manifest-root-final-terminal.json:13-15`, `.superpowers/sdd/release-manifest-root-final-terminal.json:19-32`, `.superpowers/sdd/release-manifest-root-final-terminal.json:43-48`).

### Issues

#### Critical (Must Fix)

- None.

#### Important (Should Fix)

- None. Strict mypy remains nonzero, but the four diagnostics and configuration note are identical under ROOT's before-image shadow-file baseline (apart from the expected line shift), so this is pre-existing type-check debt rather than a task regression (`.superpowers/sdd/release-manifest-root-final-terminal.json:35-40`, `.superpowers/sdd/release-manifest-root-final-terminal.json:51-57`). It remains a project-level hold to track independently.

#### Minor (Nice to Have)

- The fresh selected pytest run is not warning-clean: it emits one `LangChainPendingDeprecationWarning` from `langgraph` (`.superpowers/sdd/release-manifest-root-final-terminal.json:13-15`). Establish a baseline or suppress/resolve it at the appropriate dependency boundary so future task test evidence is pristine; it is not attributable to this diff.

### Assessment

**Task quality:** Approved

**Reasoning:** The source change precisely separates the installed observation from candidate bytes while retaining the two reader paths and complete-tree verification. Fresh verification confirms behavioral coverage and no introduced mypy diagnostics; the independent warning and inherited strict-mypy debt remain recorded, not adjudicated away.
