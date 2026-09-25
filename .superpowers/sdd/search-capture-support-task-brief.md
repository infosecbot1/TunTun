# Search capture support implementation task

2026-09-24. ROOT authorizes this required test-support implementation, not full
durable binding activation. Previous goal turn made progress: actual production
missing-linkage regression248f71. Storage now1256816KiB; no broad runtime released.

## Requirements and exact implementation

Read the complete concrete helper module and custody contract in
docs/superpowers/plans/2026-09-24-search-subject-capture-fixture.md,
SHA8dd014420576a83cef84c3a56934a3d419401f5e7b4f70400edcbf0a6db8b206.
Its Task1 helper implementation and preceding concrete interface/global constraints
are incorporated here verbatim by reference. ROOT has read the entire artifact.
Its source-only restriction is lifted ONLY for creating this helper; do not adapt
existing shared/local owners or any callsites in this support task. Those remain
part of complete durable integration. This task is a required building block,
not a substitute end state or durable-binding acceptance.

Create only tests/fixtures/search_subject_capture.py. Preserve existing process
guard/factory/lease/epoch and shared database cleanup task/error custody. Never
manufacture subject snapshots, cleanup receipts, context copies, cloud consent or
private authority resets. Retain setup and operation originals separately. Retain
the actual session finish task before its first wait and preserve primary errors.
Declared synthetic identity, neutral persona and unrelated teardown ports remain
explicit test inputs, not real recognition, cloud or robot qualification.

ROOT separately owns new test module
tests/integration/search/test_search_subject_capture_fixture.py. It will exercise
the helper on actual private SQLCipher with both one-turn/context sessions and
None/real privacy roots, exact handoff context transfer and primary-error cleanup.
The mandatory durable regression remains intentionally RED until full production
integration. No migration/production edits are authorized by this support task.

## Ownership and gates

- Implementer owns only new helper and its report below; ROOT owns tests/runtime.
- First hand back source and exact SHA for review; no execution/imports/statics
  before ROOT releases a finite selection. ROOT uses existing .venv only, a
  180second process-group bound, TMPDIR=/private/tmp and no bytecode/cache writes.
- ROOT will run the new focused module, existing three-case process baseline and
  six relevant subject-capture regressions selected from the actual existing file.
  Per-group df must be >=512MiB; stop on ENOSPC. No deletion to make room.
- Ruff check/format check on the two new files; strict production typing unchanged.
- Independent source review plus ROOT fresh verification required before support
  acceptance. No broad Phase1 or full durable acceptance from this task.
- All existing dirty files are preserved. No Git writes/commit/PR, dependencies,
  installs/downloads, network/listeners/browser/provider/native credentials,
  installed databases, robot or VPN actions. Use apply_patch for edits.

Report full implementation, exact hashes, source concerns and honest unrun/runtime
status in .superpowers/sdd/search-capture-support-task-report.md; return concise
status. Ask ROOT about technical gaps rather than weakening existing authority.
