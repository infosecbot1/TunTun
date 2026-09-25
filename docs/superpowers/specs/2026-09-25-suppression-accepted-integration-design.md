# Accepted persisted-suppression integration design

2026-09-25. Previous goal turn classified PROGRESS: two script constructor gaps repaired with309focused checks. This is the next real consumer integration, not a replacement of the full delivery goal.

## Requirements and choice

Preserve all five existing async definitions/fourteen cases in tests/security/test_persisted_suppression_receipts.py: one positive owner-local-passkey chain; six caller binding substitutions; five stored tamper/current-owner negatives; policy substitution including constructor mismatch; current-candidate replay. No new matrix. CLI-owned close/reopen lifetimes remain unchanged/excluded.

Options: (1) migrate the shared async setup and all14cases together onto existing accepted action_evidence (chosen; same native owner, actual implementations and complete existing assertions); (2) migrate only the positive first (useful but repeats setup/review for thirteen remaining cases); (3) construct a new production-script native owner (not needed for these async consumers, outside current accepted lifecycle and would require separate direction). User permits small internal design changes without another approval; no major public/design choice is made here. No visual question arises.

Use exact case.factory/evidence/authentication/keys/clock/current household+owner. Seed only diagnostic device/session records in observed owned originals. Actual local source audit, proposal crypto, offline local passkey bootstrap/start/verify/consume, signed claim/receipt transitions and persisted verifier remain real. Offline local-factor semantics do not claim WebAuthn, family qualification or robot/provider execution.

Run every async helper/read/mutation through existing _canonical_await and owner_original. The fixture remains sole owner of worker settlement, factory/native/engine/path cleanup. No engine.begin, direct separate factories, fakeclose, manual cleanup, or lifecycle transfer. Keep both CLI helper and all CLI tests byte-identical; select only reviewed async nodes and optional pure constructor node, never whole mixed module.

Use case current time and actual action-parameter keys everywhere, with original two timestamp substitutions translated by exact offsets from old _NOW. Preserve finding/draft/receipt values and all positive assurance/source/action/policy and negative exception predicates. Prove valid chain before destructive negative setup and snapshot preservation across verifier calls, so errors are not preexisting invalid fixture artifacts. Existing owner-authority deletion is scoped to the accepted household and must retain its missing-current-owner predicate; no relaxed expected denial if storage constraints object.

## Process constraints

ROOT alone edits Python or runs ANY Python/import/pytest/mypy/ruff/native. Agents source-only shell+Markdown proposals/reviews; reuse existing agents (no close tool) with bounded task instructions. Existing linked feat/live-cloud-production-composition worktree verified859d81, preserve dirty state, no Git writes/newworktree/install/network/listeners/installedDB/credentials/nativeauth/VPN/robot/manualcleanup/quarantineclear.

Runtime:existingvenv,180second process-group supervisor,512MiB floor,max2groups,nativealone,no bytecode/pytestcache,unique scratch/private/tmp/tuntun-suppression-accepted.hgIgF4. Currentdisk10GiB. No stale handle polling/restart. Missing jsonschema imported-stub diagnostic from prior scope remains separate.

No production change is planned; these existing tests are migrated, not new feature implementation. Do not execute their unsafe old fixture just to obtain RED. A real newly exposed production defect would require a minimal accepted reproducer before any production repair. Agent complete patch and independent review plus exact source preservation precede ROOT application and focused checks. All requirements have concrete code/selection mappings; no placeholder or new trust boundary remains.

