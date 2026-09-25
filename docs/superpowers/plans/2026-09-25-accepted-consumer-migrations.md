# Accepted consumer migrations implementation plan

ROOT-only Python/runtime; source-only parallel review. User's standing approval covers these small internal test-harness adaptations, not a new native owner or public design. Existing linked worktree is reused; no Git writes or installs.

## Suppression integration

Execute the complete implementation plan and exact patch in `.superpowers/sdd/suppression-accepted-migration-delta.md`, fully read by ROOT in 7d6c26/a0a258/0c3bc9. Independent review f822b0 has no source blocker. Design: `docs/superpowers/specs/2026-09-25-suppression-accepted-integration-design.md`.

1. Apply only imports, shared async helper, five async definitions (14 cases).
2. Compare untouched CLI helper and entire CLI/test tail against saved source; preserve all original predicates.
3. Run the exact positive node first, then the other four nodes (13 cases), native-alone under existing 180-second process-group supervisor, 512MiB floor, no cache/bytecode, unique scratch. Do not execute the old unsafe fixture to manufacture RED; this is migration of existing tests with no production change.
4. Run source review and focused statics; record actual outcomes, not assumed success. Re-run final selection if harness/source changes require it.

## Services-only constructor integration

Execute the exact fixture+single-test patch in `.superpowers/sdd/revocation-services-only-migration-next.md` (fully ROOT-read f234dc) after independent review. The real builder call and all eight existing assertions remain. The new explicit precomposition branch chooses the sole observed base factory before accounting/full-worker composition, with exact closed authority; same issued-install/custody/finally owner.

1. Apply only the migrated target test/import/plugin first; run that exact selected node expecting missing-phase fixture validation. No legacy standalone engine/factory is exercised.
2. Apply the explicit `identity_services_only_inputs` fixture branch; run the same node to establish GREEN.
3. Re-run accepted action-evidence and identity-base/default controls plus the migrated suppression selection after shared-fixture change. Inspect exact nodes before launch; no whole mixed legacy modules.
4. Review final source and run Ruff/format/diff checks; pin final bytes and record limits.

No new matrices, production behavior, closed-authority policy, no-op close, installation/robot/VPN work, native authenticator, manual cleanup or quarantine clear. Fixture remains sole resource owner. Accepted offline local-secret evidence is not WebAuthn/home qualification. Constructor test is native accepted-custody composition evidence, not mutation/lease proof. Textual services-only call remains but becomes covered only on successful verification.
