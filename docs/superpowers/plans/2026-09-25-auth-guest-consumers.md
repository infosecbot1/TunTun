# Auth revocation and guest consent accepted consumer implementation plan

> **For agentic workers:** Use superpowers:subagent-driven-development. ROOT alone edits Python and runs any Python/import/pytest/mypy/ruff/native; agents provide source-only Markdown proposals and reviews.

**Goal:** Restore accepted execution of three original integration cases with every existing semantic assertion retained.

**Architecture:** Existing identity_base owns one real full identity graph and native lifetime. Tests reuse it; actual services perform existing behavior. No production, fixture, new-case or cleanup-policy changes.

**Tech Stack:** Existing pytest-asyncio, SQLCipher, real local authentication and guest consent services, existing custody observer.

## Global constraints

Use existing linked worktree; no Git writes/new worktree/install/network/listeners/installedDB/credentials/nativeauth/VPN/robot/manualcleanup/quarantineclear. Runtime:existingvenv,180-second process-group supervisor,512MiB floor,max2groups,nativealone,no bytecode/pytestcache,unique scratch from auth-guest-baseline-launch.json. Prior turn and baseline are progress; preserve unrelated dirty files and tests. No whole legacy modules.

## Task 1: Local authority revocation

Modify only tests/integration/identity/test_local_authentication.py imports/plugin and test_subject_revocation_closes_local_auth_authorities. Complete exact implementation is the patch in .superpowers/sdd/auth-revocation-accepted-delta.md (fully ROOT-readac11eb); it is incorporated into this task, not left for invention. ROOT design is docs/superpowers/specs/2026-09-25-auth-guest-consumers-design.md. Preserve all exact action parameters, grant/challenge/session real flows, four close-row predicates and same consumed-grant denial.

- [x] Inspect original, required authority omission and compatible real handler/fixture; baseline19225d passes.
- [ ] Read completed independent review, then apply exact patch with apply_patch.
- [ ] Run only tests/integration/identity/test_local_authentication.py::test_subject_revocation_closes_local_auth_authorities under supervisor/no cache/bytecode, basetemp unique /auth-first. Expect one case passing including actual cleanup; do not execute old unaccepted owner for RED. No new production code, so not a new-feature TDD claim.
- [ ] Verify all unrelated function bodies and _binding/_bootstrap bytes unchanged, fresh full-builder expression count drops by1, no test-local close/newfactory in target. Independent applied review plus Ruff/format.

## Task 2: Guest consent accept/revoke and decline

Modify only tests/integration/identity/test_profile_consent_migration.py imports/plugin, a bounded owned-context helper if needed and exactly the two original named guest tests. Complete code is the independently authored .superpowers/sdd/guest-consent-accepted-delta.md; ROOT must fully read and approve its finished patch plus independent review before application. Existing helper's ten other consumers and its full-builder expression stay unchanged.

- [x] Inspect original context, all exact state/receipt/audit assertions and real GuestSessionConsentService flow.
- [ ] Complete patch/review reading then ROOT apply_patch; preserve original device/context fields except omission of duplicate household INSERT on existing household. No real ingress/WebAuthn/attended provenance claim.
- Complete guest patch ROOT-read54f553 and independent reviewf32edd accepted. Apply whole migration: optional missing-helper NameError split is not needed to establish unchanged production behavior; no old-owner RED or production-code TDD claim. Existing semantic tests and owned helper are validated together.
- [ ] Exact nodes only: tests/integration/identity/test_profile_consent_migration.py::test_sql_guest_consent_roundtrip_revokes_current_receipt_and_records_guest_audits and ::test_sql_guest_challenge_decline_consumes_challenge_without_minting_receipt, in /guest-first. Expect2cases and real cleanup. Actual failures must be investigated, not weakened or hidden.
- [ ] Compare unaffected original source and all old assertions; final applied independent review.

## Final regression and handoff

- [ ] Final post-format exact migrated3 plus accepted controls from preceding consumer-final-launch.json. No whole mixed module, no new matrix.
- [ ] ROOT-run Ruff/format on2changed files, git diff --check, final hashes; verify previous3consumer and12script-capability unaffected pins unchanged. No new mypy claim for unchanged production.
- [ ] Record distinct counts, original/source preservation and baseline overlaps; update checkpoints and next-call inventory, keeping fullgoalACTIVE unless all project requirements independently achieved (not expected from this slice).

Self-review: two disjoint test modules, no shared-fixture mutation; exact interfaces exist; current plan makes no broader runtime or installed claim. New helper code must be fully present in finished proposal before ROOT application. Source-only parallel authors do not violate ROOT-only implementation/runtime rule. Reusing resident agents is required by available slots/no close API.
