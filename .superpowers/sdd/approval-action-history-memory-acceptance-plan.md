# Action-history memory acceptance — implementation plan

Scope: one existing offline receipt-bound memory acceptance case. Minor test-only
ownership adaptation; no production/lifecycle/authority changes. ROOT executes;
agents perform source-only independent review. No Git or installed/home actions.

Accepted exact design: proposal `bf43ae6d…`, independent review `98a9129b…`.
Review's documentation correction is accepted: final observation does not itself
prove Core release or final fixture shutdown. Fixture teardown retains that role.

- [x] Freeze original source `90a48efb…` and expanded 104-file baseline.
- [x] Structural RED proves legacy unowned fixture remains (`ce582c`, expected exit 1).
- [x] Independently review exact helper reuse, original six assertions and public
  prepare/WebAuthn/execute path. Registration precedes originals; pure owner
  construction follows genuine consent and precedes the target operations.
- [x] Apply only target replacement, three reviewed imports, plugin declaration
  and removal of the two now-unused fixture/runtime aliases.
- [x] Verify exact proposal AST, original six assertion semantics, SQL and bind,
  independent rollback reads, all other top-level ASTs/imports unchanged; Ruff.
- [x] Independent applied source review (`b0646f77`, ROOT read `666801`).
- [x] ROOT native target singleton, alone under existing 180-second process-group
  supervisor, 512 MiB free-space preflight, unique private scratch, no bytecode.
- [x] ROOT seven-case regression: target 1 + views child-decision 2 + four existing
  accepted custody controls. No full legacy action-history module run or claim.
- [x] Verify terminal exits, actual fixture release proof, fresh 104-file manifest
  (only target changed), independent evidence review; update four checkpoints.

Commands use the existing `.venv`; tests disable cache and bytecode. No source
edit/Python/static run overlaps a native process. Failed/interrupted process is
kill/reaped by the existing supervisor. All original source changes are preserved.

Completion here means this singleton is accepted, not all action-history tests,
all Phase 1, installed deployment, or physical home readiness.

Applied source `78f78279…`; exact structural preservation and Ruff GREEN818f65.
Focused singleton e9e1a7 exit0: 1 passed, 2 known warnings in2.51s.
Seven-case summary3f1ebb and terminalbf7991 exit0: 7 passed, 2 known warnings
in8.96s. Singleton overlaps seven and is not added. All ROOT processes terminal.
Artifacts native1d8967387/native7015bbd82/final104ebf6cf90/staticd56eeb3f.
Fresh manifest: sole target delta, 103 unchanged. Final independent audit c680b89d
accepted; ROOT read6e1582. All four continuation checkpoints updated.
