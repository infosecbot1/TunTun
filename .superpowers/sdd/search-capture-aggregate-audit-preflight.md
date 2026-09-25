# Same-owner capture Slice 2 audit preflight

> **For agentic workers:** ROOT owns implementation and all Python/import/static/native execution. This is a finite source/evidence audit plan, not authorization for another run or a claim that a live run passed.

**Goal:** Close only the accepted five-file Slice 2 after fresh frozen-source pins, unchanged caller inventory, exact terminal selections and preserved old-file boundaries agree.

**Architecture:** Extend the existing 40-pin manifest with three genuinely new source files, allow exactly two existing-file deltas, and keep all 38 other inherited pins unchanged. Audit the bounded 40-unit plus 26-focused selection without adding overlapping preliminary runs.

**Tech stack:** Read-only source, SHA-256, JSON/JavaScript comparison, ROOT's existing evidence artifacts. No new owner, factory, native lifetime, product behavior or Git operation.

## Baselines and exact change budget

- Accepted complete proposal: `a05c5c7ebdd4bced145d143219dec79ac62f63b2789e240aade4cd9686420c21`.
- `.superpowers/sdd/search-seams-final-pins.json`: 40 entries; artifact SHA-256 `38b2fbca8ca002b49663ef4830ff539eff97cd19675c7e3d134b70d0c14cc828`.
- `.superpowers/sdd/search-seams-inventory.json`: 38 named full-builder expressions in 21 files, comprising one accepted fixture expression and 37 outstanding expressions in 20 files; artifact SHA-256 `a5367bc1b3c7a4490a1bc1711817fc73e9da801528fe883d05d5315ddd71ac0d`.
- `.superpowers/sdd/metadata-positive-final-launch.json`: exact ten-selector metadata20 baseline; artifact SHA-256 `3a8c1e20b053f36a253e9a04af6c049f07b1759b859d11c32e5a1b3738fefb1b`.

Exactly these existing files may change:

| Path | Baseline SHA-256 | Allowed change |
| --- | --- | --- |
| `tests/fixtures/owner_lockout_custody.py` | `8a268925bfef967a7727cdd7ecd91d3a16d27f44b39c19f38adb4e7e41993c24` | One conditional proof-only gate after the existing process check and before existing native observation/cleanup. |
| `tests/owner_lockout_support.py` | `36a20b9eafd9ed23ba1d3be7624cd6ed7e742bf94ee843c08ed39c405cbb9d6f` | Four reviewed integration hunks: opt-in registration before main engine; phase normalization; inclusion in existing identity-base branch; same-owner process/aggregate binding before yield. |

Exactly these three files are new:

```text
tests/fixtures/owner_search_capture.py
tests/unit/test_owner_search_capture_control.py
tests/integration/storage/test_owner_search_capture_accepted.py
```

The resulting inherited-plus-new scope manifest has **43 entries: 38 unchanged, two existing deltas, three new**. The applied helper `tests/fixtures/search_subject_capture.py`, both prior control modules, all prior production pins and every other inherited pin stay unchanged. No textual full-builder expression is added or removed by this slice.

One selected existing regression file is outside the inherited 40: `tests/integration/storage/test_owner_lockout_family_composition.py`. Its read-only preflight pin is `e84c0478e68963caa15cac9aee89b2dc268eb143d1949403e9475aa81739aa3f`. Record it as a supplemental **existing selection pin**, not a fourth new source file. A combined manifest would therefore have 44 entries; alternatively retain 43 scope entries plus this separate supplemental pin. Explicitly label whichever scheme ROOT uses.

## 1. Freeze and compare source

- [ ] Once source/static formatting is finished, reread all 43 scope paths and the supplemental existing path. Every old delta must be one of the exact two paths above; every inherited other pin must match. A formatter successor changes the current pin, not the permitted semantic change budget.
- [ ] Compare custody/support against the retained beforeimages in `/private/tmp/tuntun-search-aggregate.Q8yApw/owner_lockout_custody.before.py` and `owner_lockout_support.before.py`. Require exact reviewed-hunk reconstruction plus separately explained mechanical formatting. Pins alone do not prove hunk preservation.
- [ ] Preserve the original finalizer tail: same factory-close task, engine disposal, global observer undo, exact unlink while held, lease release and custody removal. Preserve every other fixture phase, process-only rejecting view and common error/finally handling. The independent applied-source review, not this pin check, must decide this semantic boundary.

This exact read-only JavaScript recipe can be used through `functions.exec` after freeze; it emits the proposed manifest instead of writing a file. ROOT persists its actual output through the normal artifact workflow.

```javascript
const workdir = "/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition";
const run = async cmd => {
  const r = await tools.exec_command({cmd, workdir, max_output_tokens: 16000});
  if (r.exit_code !== 0) throw new Error(r.output);
  return r.output;
};
const before = JSON.parse(await run("cat .superpowers/sdd/search-seams-final-pins.json"));
const changed = new Set([
  "tests/fixtures/owner_lockout_custody.py",
  "tests/owner_lockout_support.py",
]);
const added = [
  "tests/fixtures/owner_search_capture.py",
  "tests/unit/test_owner_search_capture_control.py",
  "tests/integration/storage/test_owner_search_capture_accepted.py",
];
const supplemental = "tests/integration/storage/test_owner_lockout_family_composition.py";
if (Object.keys(before).length !== 40 || added.some(p => p in before)) {
  throw new Error("unexpected_baseline_manifest");
}
const paths = [...Object.keys(before), ...added, supplemental];
const hashes = {};
for (const line of (await run("shasum -a 256 " + paths.map(p => "'" + p + "'").join(" "))).trim().split("\n")) {
  const match = line.match(/^([0-9a-f]{64})  (.+)$/);
  if (!match || match[2] in hashes) throw new Error("invalid_hash_output");
  hashes[match[2]] = match[1];
}
if (Object.keys(hashes).length !== 44 || paths.some(p => !(p in hashes))) {
  throw new Error("incomplete_manifest");
}
const actualDeltas = Object.keys(before).filter(p => before[p] !== hashes[p]);
if (actualDeltas.length !== 2 || actualDeltas.some(p => !changed.has(p))) {
  throw new Error("unexpected_old_file_delta:" + JSON.stringify(actualDeltas));
}
if (hashes[supplemental] !== "e84c0478e68963caa15cac9aee89b2dc268eb143d1949403e9475aa81739aa3f") {
  throw new Error("supplemental_selected_source_changed");
}
text({scopeCount: 43, unchangedInherited: 38, changedExisting: actualDeltas,
  newSourceFiles: added, supplementalExisting: supplemental, combinedCount: 44, hashes});
```

## 2. Preserve the precise caller inventory

- [ ] Read `rg -n 'build_task1_identity_container\(' tests --glob '*.py'` and compare its lines with `search-seams-inventory.json.lines`, sorting both and removing **only** the decimal line-number field. Require the complete normalized arrays to match, not only their lengths.
- [ ] Require 38 expressions/21 unique paths; exactly one line from `tests/owner_lockout_support.py`; after removing that one line, 37 expressions/20 paths. The accepted fixture line shifted from 2038 to 2045 in the application snapshot; further formatter line shifts are harmless only if normalized content is identical.
- [ ] Do not relabel these numbers as test counts, distinct defects, all async callers, alias-complete static analysis or percentage completion. This slice does not migrate an outstanding caller and earns no inventory reduction.

Read-only preflight already obtained exact normalized equality: 38/21, accepted1, zero added/removed expressions. Repeat after source freeze; this observation is not final-source evidence.

## 3. Exact finite regression manifest

The unit group is exactly these complete no-native modules: new16 + prior Slice1 ten + prior process fourteen = **40 cases**, three selectors.

```text
tests/unit/test_owner_search_capture_control.py
tests/unit/test_search_existing_capture_seams.py
tests/unit/test_search_process_custody_control.py
```

The focused group starts with the one new witness:

```text
tests/integration/storage/test_owner_search_capture_accepted.py::test_owner_search_capture_uses_one_custody_and_drains_real_session
```

ROOT's exact five existing phase representatives are source-confirmed singletons:

```text
tests/integration/storage/test_search_process_inputs_accepted.py::test_search_process_inputs_bind_the_existing_owned_original
tests/integration/identity/test_profile_consent_migration.py::test_signed_reachy_guest_disclosure_presentation_persists_and_issues_challenge[guest_identity_base]
tests/integration/actions/test_action_evidence_accepted.py::test_narrow_action_evidence_real_signed_round_trip
tests/integration/identity/test_subject_revocation_handlers.py::test_task1_identity_services_container_composes_without_provider_workers
tests/integration/storage/test_owner_lockout_family_composition.py::test_identity_builder_shares_real_custody_and_required_guard
```

They cover, respectively, `search_identity_inputs`, `guest_identity_base`, `action_evidence`, `identity_services_only_inputs`, and `reservation_inputs`. They all use the existing accepted custody. The services-only singleton is a synchronous test with a real database-backed fixture and checks no original/provider worker was introduced; it is **not** a no-native control. The family composition singleton checks genuine custody/current-scope wiring and deliberate unqualified denial, not successful recovery qualification or a family write. None starts an owned search handoff or a second native lifetime. The action selector excludes its separate tamper definition. The guest selector explicitly selects its one accepted parameter.

Append exactly the prior metadata20 manifest, not either whole legacy module:

```text
tests/integration/storage/test_owner_metadata_views.py::test_detail_exact_unicode_times_and_no_writes
tests/integration/storage/test_owner_metadata_views.py::test_every_stored_class
tests/integration/storage/test_owner_metadata_views.py::test_exact_decomposed_unicode_label_is_preserved
tests/integration/storage/test_owner_metadata_views.py::test_reader_feature_exists
tests/integration/storage/test_owner_metadata_views.py::test_unreadable_detail_is_unavailable
tests/integration/storage/test_owner_metadata_views.py::test_genuine_persona_replace_and_clear_preserve_current_version_label
tests/integration/storage/test_owner_metadata_views.py::test_real_child_approvals_keep_independent_schedules_then_real_expiry
tests/integration/storage/test_owner_read_runtime.py::test_direct_passkey_read_returns_current_credential_metadata
tests/integration/storage/test_owner_read_runtime.py::test_direct_passkey_read_rejects_changed_revoked_or_expired_authority
tests/integration/storage/test_owner_read_runtime.py::test_direct_passkey_read_rejects_authority_before_credential_projection
```

In that order their case counts are **1, 4, 1, 1, 5, 1, 1, 1, 4, 1 = 20**. Twelve database cases use `identity_base`; the genuine child-schedule singleton uses `reservation_inputs`/the already accepted qualification helper; five direct-reader database cases use `guest_identity_base`. The feature-existence and projection-precedence singletons are the two no-native cases. Existing helper-based canonical workers and sole fixture finalizers remain selected; no legacy `runtime` fixture or whole-module run is added.

Thus the focused group has **16 distinct selectors / 26 cases = 24 database-backed + 2 no-native**. Together with the unit group: **19 selectors / 66 distinct cases = 24 database-backed + 42 no-native**. The metadata coverage also exercises ordinary `identity_base`; the five additional phase representatives are not redundant claims of five new phases. ROOT's existing native-alone and serial-group constraints remain in force.

## 4. Evidence closure, not count inflation

- [ ] Save exact ordered selectors, expected expansion, command, actual launch handle and terminal output for every final group. Both final groups must be terminal with exit 0, expected observed counts, and no unexpected skip/xfail/collection loss. Body success alone does not prove accepted fixture teardown.
- [ ] Distinguish test-first missing-module/API RED reached inside the control test body from any collection failure. Neither is a production failure or native-cleanup claim. Record actual observed failures; do not retrofit expected counts over output.
- [ ] New-control GREEN, prior-control GREEN and the witness-alone run overlap the final 66 and are **not additive**. Historical Slice1 final24, metadata final20 and reader127 are also not added. A final26 without fresh unit40 supports only that final26, not a fresh66 claim.
- [ ] Recheck the frozen manifest after all terminal groups; record static/preservation results at those same final hashes. If formatting changed a touched file, retain the predecessor/successor and its independent source review. If source changes after a terminal group, make the evidence/source relationship explicit instead of silently presenting the old run as fresh.
- [ ] Keep full goal ACTIVE. This slice can establish normal capture-only session drainage through the same owner's real budget/session/original path, with synthetic fixture identity/Reachy limitations. The original interrupted singleton, actual interruption producer, unresolved Gate B decisions, installed/home acceptance and full Phase 1 remain outstanding.

## Preflight status

Source-only checks found no selection or inventory blocker. At the first application snapshot, all 38 protected prior pins matched, exactly the two expected old paths differed, and the native witness had not yet been written; a subsequent read confirmed all three new files exist. Those in-progress hashes are deliberately not promoted to final pins. ROOT is applying/running independently. This artifact neither reports a new test result nor substitutes for independent applied-source or final execution review.

Only read-only shell/JavaScript inspection and this Markdown write were performed by the author; no Python/import/runtime/native/Git/source edit or cleanup.
