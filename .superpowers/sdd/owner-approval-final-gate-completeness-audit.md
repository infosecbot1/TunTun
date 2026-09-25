# Owner approval Task 7 — final-gate completeness audit

2026-09-22. Independent read-only path audit only. No import, collection, pytest,
SQL, Ruff, formatter, mypy, generator, Git, network, or product/source/test edit was
performed. The existing final-gate inventory was not modified.

## Verdict

**Incomplete by one test path, three scoped-static paths, and two strict-production
paths.** Preserve every one of the existing 61 test paths and add exactly the three
previously omitted approval-dependency paths described below. The resulting minimal
complete path counts are:

- Python test union: **62** paths (`61 + 1`).
- Python Ruff/format manifest: **87** paths (`84 + 3`).
- Strict production manifest: **36** paths (`34 + 2`).

No other path addition is supported by the original plan, the accepted component
manifests, or the current exact twelve-path reader release. This is a command/path
completeness verdict, not runtime acceptance.

## Required additions

| Path | Add to | Provenance |
|---|---|---|
| `tests/unit/privacy/test_reconciliation_boundary.py` | Test union and Ruff/format manifest | `approval-dependency-accepted.sha256:4`; accepted final hash `a11f1523521d2a1e0e1fbaf7a317854934990d56d0c6927fa699c903ae2ce38e`. |
| `apps/core/src/tuntun_core/services/auth/owner_passkeys.py` | Ruff/format manifest and strict mypy manifest | `approval-dependency-accepted.sha256:1`; accepted/current hash `d0daa6a195113263e0821f3d091086d9f769c3eedc7646d32be42ea52cd18563`. |
| `apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py` | Ruff/format manifest and strict mypy manifest | `approval-dependency-accepted.sha256:2`; accepted/current hash `18e10256d8ca585864354c7c47f791a2cd6deb7e8badba06a96df6aac3645243`. |

Minimal array additions, placed in their normal sorted locations, are therefore:

```zsh
# OWNER_APPROVAL_TEST_PATHS and OWNER_APPROVAL_STATIC_PATHS
tests/unit/privacy/test_reconciliation_boundary.py

# OWNER_APPROVAL_STATIC_PATHS and OWNER_APPROVAL_PRODUCTION_PATHS
apps/core/src/tuntun_core/services/auth/owner_passkeys.py
apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py
```

All three paths exist. Their current hashes match the accepted dependency manifest.

## Overlap and supersession handling

The other two entries in `approval-dependency-accepted.sha256` require no path
addition:

- `apps/core/src/tuntun_core/bootstrap/container.py` is already in both the static
  and strict manifests (`owner-approval-final-gate-inventory.md:130,223`). Its
  dependency-manifest bytes were subsequently superseded by the accepted
  action-event/closure composition bytes, so the older dependency hash must not be
  treated as the final-byte oracle.
- `tests/integration/storage/test_production_owner_passkeys.py` is already in both
  the test and static manifests (`owner-approval-final-gate-inventory.md:65,175`).
  Its dependency-manifest bytes were subsequently superseded by the accepted
  action-event version, so it likewise needs no duplicate entry or older-hash
  restoration.

This preserves the current 61-path test set verbatim and adds only its missing
accepted changed test. The broader unchanged modules in the dependency component's
historical seven-module covering gate are not added: they are not changed paths in
`approval-dependency-accepted.sha256`, are not explicit gates in the controlling
owner-approval plan, and adding them would expand this final-byte union beyond the
requested accepted-increment manifest basis.

## Completeness reconciliation

### Original plan

The controlling plan contains 33 unique `.py` paths in its literal pytest commands.
Every existing one is already in the 61-path union. The sole textual exception is
the never-created `tests/integration/storage/test_owner_approval_history.py`, whose
requirements were explicitly mapped to accepted distributed replacements and
adjudicated as superseded in `owner-approval-final-gate-inventory.md:292-327`.
Nothing in this audit reopens that adjudication or removes any replacement module.

### Accepted component manifests

A set comparison of every Python entry in
`approval-dependency-accepted.sha256` plus all
`owner-approval-*-accepted.sha256` manifests against the inventory found exactly:

- accepted tests absent from the test union: only
  `tests/unit/privacy/test_reconciliation_boundary.py`;
- accepted Python paths absent from the static manifest: only the same test plus
  `owner_passkeys.py` and `reconciliation_boundary.py`;
- accepted production paths absent from the strict manifest: only
  `owner_passkeys.py` and `reconciliation_boundary.py`.

Thus the additions above close the entire accepted-manifest path delta, not merely
a hand-selected portion of the dependency repair.

### Current reader release

The reader release names twelve audit paths at
`owner-approval-reader-full-release.md:13-31`: three production modules and nine
test modules, including the read/run-only app-composition compatibility test. All
twelve are already present in the appropriate inventory surfaces:

- all nine tests are in the 61-path test union and the Ruff/format manifest;
- `owner_approval_views.py`, `owner_read_views.py`, and `owner_mutations.py` are in
  both the Ruff/format and strict-production manifests.

All twelve currently exist on disk. This existence/inventory check does not infer
reader hash stability, test success, or component acceptance while its owner retains
the mutable execution lane. The old inventory prose at
`owner-approval-final-gate-inventory.md:277-282` (reader source absent/not yet
implemented) is therefore stale as a filesystem preflight, but its command arrays
already contain the correct reader paths and need no reader-path expansion.

## Final recommendation

Root should retain the existing commands and arrays, add the three paths exactly as
shown, update the counts to 62/87/36, and run gates only after the reader owner has
frozen final bytes and released the sole execution lane. The existing OpenAPI check
and separately recorded frontend provenance remain unchanged. No unrelated
whole-project test or static scope should be appended.

## Correction — accepted dependency covering gate controls the test union

The earlier test-union conclusion above is superseded after reconciling the exact
accepted component gate, not only its changed-file manifest. The inventory's own
controlling rule at `owner-approval-final-gate-inventory.md:9-13` includes every
explicit Python gate in accepted component refinements. The dependency repair is
such a refinement:

- `approval-dependency-task-brief.md:76-82` requires one exact seven-module final
  covering gate on frozen source.
- `approval-dependency-root-final.md:6-18` accepts the repair only after that full,
  unchanged seven-module command terminated with 176 passes; it expressly treats
  that gate as the condition closing independent review.

Therefore the historical seven-module command is controlling affected-dependency
coverage for the final-byte union. Two of its paths are already in the current 61
(`tests/contract/test_dependency_direction.py` and
`tests/integration/storage/test_production_owner_passkeys.py`). The missing changed
unit test identified above remains required, and these four unchanged covering
modules must also be added:

```zsh
tests/integration/privacy/test_global_reconciliation_runtime.py
tests/integration/privacy/test_global_reconciliation_sql_lifetime.py
tests/integration/storage/test_owner_privacy_views.py
tests/unit/api/test_owner_privacy_read.py
```

All four exist and are absent from the current 61-path array. They are not unrelated
whole-project expansion: they are literal members of the accepted dependency
repair's mandatory final covering command. The earlier paragraph excluding broader
unchanged dependency-gate modules is withdrawn.

### Corrected minimal counts and recommendation

- Python test union: **66** paths (`61 + 1 changed dependency test + 4 unchanged
  dependency covering tests`). Preserve all current 61 paths.
- Python Ruff/format manifest: **87** paths, unchanged from the initial audit.
- Strict production manifest: **36** paths, unchanged from the initial audit.

The static/strict rationale remains correct because those surfaces are defined by
the changed Python manifests: add only `test_reconciliation_boundary.py` to static,
and add `owner_passkeys.py` plus `reconciliation_boundary.py` to static and strict.
The four additional unchanged covering modules belong only to the pytest union.
Original-plan supersession, reader-release completeness, OpenAPI, and frontend
conclusions above remain unchanged. No gate was executed to make this correction.
