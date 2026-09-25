# Search revocation accounting final verification

Status: implementation and affected offline verification complete; no Python/SQL process
is live. The sole runtime lane is ready to return to root. This report is the terminal
supplement to the preserved original report (`9804ebfe...`), original review diff
(`c03051cc...`), and post-review delta/report (`b29526da...` / `5ac497f8...`).

Independent source re-review
`.superpowers/sdd/search-revocation-accounting-post-review-independent-review.md` was
reported at SHA-256
`e4e038f236978ccc4ef5f1140c2c938a0b34488a589233ac81ba60aaa4f8f264` with 0 Critical,
0 Important and 0 Minor findings. Root separately
reported exact comparison of all 29 unchanged original sections and all 10 post-review
sections to the current files.

## Final runtime gates

### Search/accounting/ordinary

Command:

```text
.venv/bin/python -m pytest tests/integration/search/test_search_revocation_accounting.py tests/integration/search/test_search_revocation_successful_replay.py tests/integration/search/test_search_receipts.py tests/integration/search/test_search_revocation.py tests/integration/search/test_search_route_persistence.py tests/unit/privacy/test_route_receipts.py -q -m 'not live_cloud and not reachy_hardware' --tb=short
```

Chunk `93f98a`, exit 0: **64 passed**, one known LangChain pending-deprecation warning,
20.87s. This explicitly includes route persistence; no broad search collection occurred.

### Identity and production composition

Command:

```text
.venv/bin/python -m pytest tests/integration/identity/test_subject_revocation_handlers.py tests/integration/identity/test_production_container_wiring.py -q -m 'not live_cloud and not reachy_hardware' --tb=short
```

Session `86125`, terminal chunk `6e96db`, exit 0: **89 passed**, one known warning,
31.61s.

### Budget writer and reconciliation

Command:

```text
.venv/bin/python -m pytest tests/unit/budget/test_settlement.py tests/integration/budget/test_expiry_reconciliation.py -q -m 'not live_cloud and not reachy_hardware' --tb=short
```

Chunk `edbfa9`, exit 0: **66 passed**, two known warnings, 23.51s. Warnings were the
LangChain pending-deprecation warning and a pytest already-imported fixture rewrite
warning.

### Release script lifetime

Command:

```text
.venv/bin/python -m pytest tests/integration/storage/test_release_partial_runtime_lifetime.py tests/integration/storage/test_release_evidence_async_lifetime.py -q -m 'not live_cloud and not reachy_hardware' --tb=short
```

Initial chunk `db982e`, exit 1: 4 failed and 9 passed because the partial-construction
test patched the removed full identity builder. After its exact dependency-only update,
chunk `fcbb93`, exit 0: **13 passed**, one known warning, 1.66s.

### Returned caller slice A

Command:

```text
.venv/bin/python -m pytest tests/integration/actions/test_action_repository.py tests/integration/actions/test_external_execution.py tests/integration/data_lifecycle/test_export_delete.py tests/integration/identity/test_enrollment_sql.py tests/integration/identity/test_local_authentication.py tests/integration/identity/test_profile_consent_migration.py tests/integration/memory/test_child_memory_proposal_authority.py tests/integration/storage/test_family_consent_release_runtime.py tests/integration/storage/test_enrolled_face_templates.py tests/integration/storage/test_owner_approval_evidence_producers.py tests/integration/storage/test_child_trial_consent.py -q -m 'not live_cloud and not reachy_hardware' --tb=short
```

Session `51792`, terminal chunk `46b8cf`, exit 0: **452 passed**, one known warning,
141.02s.

The earlier run, session `88348` / chunk `c00f49`, ended with 450 passed and two
fixture-drift failures: local-auth used a synthetic schema through 0016 for a full action
revocation path requiring `approval_evidence_format`, and enrolled-face hardcoded schema
head 0021 while the real migrated fixture was at 0022. The corrected tests use the
existing full-head fixture and compare the exact actual revision before/after. No schema
fallback or migration behavior changed.

### Returned caller slice B

Command:

```text
.venv/bin/python -m pytest tests/security/test_recovery.py tests/security/test_persisted_suppression_receipts.py tests/integration/storage/test_owner_metadata_views.py tests/integration/storage/test_owner_consent_views.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_recovery_runtime.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/storage/test_profile_persona_version_coherence.py tests/integration/storage/test_production_owner_passkeys.py tests/integration/storage/test_owner_profile_results.py tests/integration/test_owner_provider_budget_http.py -q -m 'not live_cloud and not reachy_hardware' --tb=short
```

Session `85163`, terminal chunk `ba0a00`, exit 0: **335 passed**, one known warning,
251.60s.

The earlier run, session `32301` / chunk `c52d76`, ended with 321 passed and all 14
failures confined to the persisted-suppression module's legacy synthetic schema. The
failed nodes were: exact-chain reopen; six caller-binding parameters (`candidate_version`,
`candidate_commit`, `finding_id`, `finding_fingerprint`, `issued_at`, `expires_at`); five
tampered/revoked-authority parameters (`receipt_hmac`, `claim_hmac`,
`grant_binding_hmac`, `proposal_ciphertext`, `owner_authority`); policy substitution; and
old-candidate replay. Selecting the existing full-head migrated fixture made all 14 pass;
assertions and security controls were unchanged.

No future Search Status, profile integrity, archive or profile-transaction preparation
module was collected.

## Final formatting and static checks

The explicit owned inventory contains these 41 paths:

```text
apps/core/src/tuntun_core/services/budget/guard.py
apps/core/src/tuntun_core/services/budget/reconciler.py
apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py
apps/core/src/tuntun_core/bootstrap/container.py
apps/core/src/tuntun_core/services/identity/subject_revocation_handlers.py
scripts/release_ceremony_composition.py
scripts/security_gate.py
tests/identity_support.py
tests/integration/search/test_search_revocation_accounting.py
tests/integration/search/test_search_revocation_successful_replay.py
tests/integration/search/test_search_receipts.py
tests/integration/search/test_search_revocation.py
tests/integration/identity/test_subject_revocation_handlers.py
tests/integration/identity/test_production_container_wiring.py
tests/unit/budget/test_settlement.py
tests/integration/budget/test_expiry_reconciliation.py
tests/integration/storage/test_release_partial_runtime_lifetime.py
tests/integration/actions/test_action_repository.py
tests/integration/actions/test_external_execution.py
tests/integration/data_lifecycle/test_export_delete.py
tests/integration/identity/test_enrollment_sql.py
tests/integration/identity/test_local_authentication.py
tests/integration/identity/test_profile_consent_migration.py
tests/integration/memory/test_child_memory_proposal_authority.py
tests/integration/faults/state_boundary_support.py
tests/integration/storage/test_family_consent_release_runtime.py
tests/integration/storage/test_enrolled_face_templates.py
tests/integration/storage/test_owner_approval_evidence_producers.py
tests/integration/storage/test_child_trial_consent.py
tests/security/test_recovery.py
tests/security/test_persisted_suppression_receipts.py
tests/integration/storage/test_owner_metadata_views.py
tests/integration/storage/test_owner_consent_views.py
tests/integration/storage/test_owner_profile_mutations.py
tests/integration/storage/test_owner_read_runtime.py
tests/integration/storage/test_owner_recovery_runtime.py
tests/integration/storage/test_owner_memory_mutations.py
tests/integration/storage/test_profile_persona_version_coherence.py
tests/integration/storage/test_production_owner_passkeys.py
tests/integration/storage/test_owner_profile_results.py
tests/integration/test_owner_provider_budget_http.py
```

`.venv/bin/ruff format --check <the 41 explicit paths above>` ended at chunk `b949cc`,
exit 0: **41 files already formatted**. `.venv/bin/ruff check <the same 41 explicit
paths>` ended at chunk `a6bdcf`, exit 0: **All checks passed**.

Command:

```text
.venv/bin/mypy apps/core/src/tuntun_core/services/budget/guard.py apps/core/src/tuntun_core/services/budget/reconciler.py apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/services/identity/subject_revocation_handlers.py
```

Chunk `dfe0f7`, exit 0: **Success: no issues found in 5 source files**.

The diagnostic script-inclusive command appended
`scripts/release_ceremony_composition.py scripts/security_gate.py` to those five paths.
Chunk `121e36`, exit 1, reported 19 existing/transitive errors in five script files:
four in `record_family_stage.py`, two in `run_acceptance.py`, three in unchanged lines
1579-1582 of `release_ceremony_composition.py`, four in `approve_family_review.py`, and
six in `approve_p1r0.py`. It checked seven requested sources but followed their script
imports. The release-composition dirty-baseline diff changes only its import and builder
call near lines 37 and 1162; the three reported request-object errors are outside the
changed hunks. No error was reported in `security_gate.py` or any of the five production
files. This diagnostic is disclosed rather than represented as a green script-wide gate.

## Final evidence and lane state

- Frozen original review diff: `c03051ccf36a2796c6f56747f1b2e350e5a0e35481c75a12acf74e24b7ceb6ea`.
- Frozen original implementation report: `9804ebfe10c794c4c91c3c4efdd2abe209b70475b9df06e27917cf6a7434c784`.
- Frozen cumulative post-review diff: `b29526da3da985bccfcb6098017ddc33a602cbb09888bca537c0e2d27a8e9d25`.
- Frozen post-review report: `5ac497f854e9a9895ac301a1d1a9edcabcc57deceeacc7b07be20f66a6fbc0fa`.
- `tests/identity_support.py` remained at
  `25188ec22ee00933bded5948a5e43dcdc91e073c6c75b38281b2325e86b30b97`;
  its documented older-reference provenance limitation remains unchanged.
- The unchanged expiry regression remained at
  `87cec2145026e7842fc336b6edd04ac2d263857eb42039fad4a367ce5ad55710`.

No Python/SQL process is live. No network, Git mutation, installed database, credentials,
real ceremony, device or external operation was used. All owned paths are frozen and the
sole Python/SQL runtime lane is returned to root for independent verification.
