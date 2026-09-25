# Owner-private POC collector scaffold brief

Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`

Finish the existing uncommitted owner-private POC journal/report ingestion slice using TDD. Own only these files unless a directly covering existing test requires a narrowly scoped adjacent edit:

- `apps/core/src/tuntun_core/services/poc/phase1_hardware_harness.py`
- `apps/core/src/tuntun_core/adapters/poc/phase1_hardware_harness.py`
- `scripts/collect_phase1_poc_hardware_evidence.py`
- `tests/ci/test_phase1_poc_hardware_collector_script.py`

Required behavior:

1. Add a content-free, canonical journal/report ingestion path that can populate the existing hardware-observation structures.
2. Treat artifacts as explicitly owner-private but untrusted. The result must remain visibly `written-untrusted`; `--require-accepted` must still fail closed. Do not imply trusted provenance, accepted evidence, or a production emitter.
3. Require the complete artifact argument set and exact SHA-256 binding. Reject malformed/noncanonical/duplicate-key/oversized artifacts and forbidden raw/private content fields.
4. Require absolute, lexical owner-private paths. Reject symlinked final components and symlinked ancestor components; reject unsafe file or directory ownership/modes. Avoid TOCTOU where practical and normalize all read/open/close errors into content-free public errors.
5. Parent directory permissions/ownership are part of the boundary. Do not expose paths, artifact content, OS exception text, or private values through errors, causes, reprs, or tracebacks.
6. Keep pure contracts/assembly in `services`; keep environment/filesystem behavior in `adapters`.
7. This is only an explicitly untrusted ingestion scaffold. It does not replace the missing production telemetry emitter, independent provenance verification, or physical hardware qualification.
8. Preserve existing placeholder fail-closed behavior when artifact arguments are absent.

Verification:

- Prove RED then GREEN for each new behavior in the report.
- Test incomplete args, malformed/noncanonical/duplicate JSON, hash mismatch, file and ancestor symlinks, unsafe file/dir mode or owner, content-free error/traceback behavior, forbidden fields, valid untrusted output, and accepted-mode rejection.
- Run focused and directly adjacent POC collector/verifier tests.
- Run Ruff check/format and strict mypy on touched files.
- Inspect `git diff --check`.
- Stage and commit only the owned files with a focused commit.

Write the full report, including exact commands and outputs, to `.superpowers/sdd/poc-collector-report.md`. Return only DONE/DONE_WITH_CONCERNS/BLOCKED, commit SHA, one-line test summary, and concerns.
