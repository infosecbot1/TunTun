### Spec Compliance

- ✅ Spec compliant. `ProfileSummaryView` preserves raw `display_label` Unicode while normalizing every other input through the inherited contract validator, and `ProfileView` inherits that behavior (`apps/core/src/tuntun_core/api/profile_consent_dtos.py:128-177`). `ProfileListView` preserves the nested profile subtree across the parent normalizer and, for JSON input, revalidates it with the rebuilt `profiles` annotation and strict `TypeAdapter.validate_json` rather than unchecked construction (`apps/core/src/tuntun_core/api/profile_consent_dtos.py:180-219`).
- ✅ Exact-label coverage includes decomposed combining characters, emoji/ZWJ and legal spaces across constructors, strict Python/JSON validation, raw nested mappings, prebuilt models, and Python/JSON roundtrips (`tests/contract/test_owner_profile_read_label_fidelity.py:54-123`). Export/delete reuse is exercised (`tests/contract/test_owner_profile_read_label_fidelity.py:126-143`), and type/control/empty/length/surrogate/invalid-UTF-8/extra/nested strictness plus the unchanged field-schema constraints are covered (`tests/contract/test_owner_profile_read_label_fidelity.py:146-227`).
- ✅ Focused outside-diff check — inherited-normalization risk: the parent recursively NFC-normalizes mappings and, in JSON mode, strictly validates every rebuilt field annotation (`packages/contracts/src/tuntun_contracts/base.py:47-110`). The two overrides preserve that path for every non-exempt field and delegate exempt nested fields back through their declared annotations; no global normalization behavior changed.
- ✅ Focused outside-diff check — mutation-semantic parity risk: the existing exact-label mutation DTO uses the same strip/normalize/restore pattern and explicit UTF-8-encodability guard (`apps/core/src/tuntun_core/api/dtos.py:32-68`). The read DTO implementation matches that behavior without changing DTO field declarations or schemas.
- ✅ Immutable-input check: both `HEAD` and the required base resolved to `f779ee813929fdcf142d4adc681d2704c83f3a09`. SHA-256 verification matched all three frozen hashes reported for the pre-task backup, owned production source, and new test file.

### Strengths

- The production change is narrowly scoped: it exempts only `display_label` and the list's `profiles` subtree, delegates all remaining normalization to `super()`, and adds a direct UTF-8 guard (`apps/core/src/tuntun_core/api/profile_consent_dtos.py:136-166`, `apps/core/src/tuntun_core/api/profile_consent_dtos.py:184-219`).
- The list JSON path deliberately validates through the existing annotated field instead of constructing models unchecked, preserving tuple bounds, nested strictness, extras rejection, and child-model validation (`apps/core/src/tuntun_core/api/profile_consent_dtos.py:204-219`).
- Tests exercise behavior rather than mocks and include the important parent/child interaction that caused the original normalization loss (`tests/contract/test_owner_profile_read_label_fidelity.py:68-123`). Negative cases cover both Python and JSON nested inputs (`tests/contract/test_owner_profile_read_label_fidelity.py:146-214`).

### Issues

#### Critical (Must Fix)

- None.

#### Important (Should Fix)

- None.

#### Minor (Nice to Have)

- `.superpowers/sdd/owner-reads-task-4-report.md:30,64` — the reported test output contains one `LangChainPendingDeprecationWarning`, so it is not pristine. The report identifies the same warning in the RED and GREEN runs, making it inherited test-environment noise rather than a new Task 4 defect. Track it at the owning dependency/test boundary and remove it through the relevant migration or a narrowly scoped warning treatment; do not broadly suppress warnings in these DTO tests.

### Assessment

**Task quality:** Approved

**Reasoning:** The isolated implementation satisfies the exact-Unicode fidelity requirement without relaxing validation, changing schemas, or altering global normalization. The only finding is an inherited, non-blocking deprecation warning unrelated to the owned source or tests.
