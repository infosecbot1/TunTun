# Concrete owner identity reads — accepted checkpoint

2026-09-20. Complete for the bounded internal slice, uncommitted at HEAD f779ee813929fdcf142d4adc681d2704c83f3a09. All4 task spec/quality gates and independent final integrated review approve with no Critical/Important findings. FullPhase1 goal remains active and incomplete.

## Delivered

- Existing owner mutation runtime retains real .reads using its exact production auth service, household, factory, keys and clock; no second authority or installed listener.
- Passkey reads require current session/credential binding before projection in the same UoW.
- Profile detail/list and enrollment metadata have authorized household-scoped, rollback-only SQL readers; no persona/consent/template payload decoding.
- Fixed-layout AEAD/HKDF profile cursor, exact stable context/filter binding, limit+1 keyset paging and max101-row primitive snapshot transport without shared async limit changes.
- Exact stored current-version Unicode labels survive Summary/detail/list Python/JSON/HTTP validation, supporting exact-label export/delete confirmation. Schemas unchanged.
- Enrollment schedule is approval-specific with exact template linkage; real later approvals and expiry/revocation paths tested.

## Fresh root evidence

510 passed,1 inherited LangGraph warning,291.07s, terminal exit0.12-file Ruff/format/compile pass;7-production-file strict mypy passes (existing unused LocalAuthentication note). All12 source/test hashes remain unchanged through final review.124/127 earlier dirty files byte-identical; only authorized owner_mutations.py,owner_passkeys.py,profile_consent_dtos.py overlaps changed.138 dirty paths=127prior+9newPython+2design/plan. HEAD/index unchanged.

Reports: owner-reads-root-verification.md, owner-reads-final-integration-review.md, owner-reads-task-1/2/3/4-report.md and corresponding review-v1.md. Exact backups /private/tmp/tuntun-owner-reads-before.YOpkUU. Plan docs/superpowers/plans/2026-09-20-owner-identity-reads.md. Do not repeat this, accepted persona-version coherence, or async repair.

## Remaining scope and decisions

- 15 owner sources still explicitly unavailable, not successful placeholders.
- Inactive/revoked visibility unanswered; encountered rows/active=False remain explicitly unavailable, not silently omitted. This is not final policy or fullGroup1 completion.
- Child365-day reminder/hard-expiry DTO conflict explicitly unavailable; no deadline clamping or invented policy.
- Historical broken ciphertext and revocation/tombstone handling not repaired.
- Installed owner/Edge transport/lifespan, remaining read groups, browser/CLI, active-face, public recovery, child-trial export, broader Phase1 reconciliation and physical acceptance remain.
- Minor accepted follow-ups: explicit subject-reminder-toNULL transition test; inherited LangGraph/mypy diagnostics. Arbitrary reminder and later real approvals already covered, query excludes current reminder.

This turn made concrete progress, not an unchanged-wait/blocked turn. User authorizes small design corrections and maximum safe parallelism, but major product changes still need approval. No staging/commit/merge/push, install/network, real DB/secrets/Keychain/providers/models/hardware/listener/activation or release occurred. Keep full goal active.

Next continue bounded remaining projections/installed-composition work from source map and remaining-delivery ledger, separating ordinary implementation decisions from actual unresolved policy. Do not claim full delivery from this510-test slice. No defensible calendar ETA; staged household trial alone takes4days once prerequisites are ready, with two8h soaks and further attended evidence also required.
