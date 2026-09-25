# Persisted suppression fixture correction

Status: **SOURCE-CORRECTED ONLY** on 2026-09-23. Runtime ownership returns to
the main accounting owner. No Python, imports, pytest, Ruff, mypy, SQL, Node,
network, Git, device, or installed-data action was executed for this correction;
there is no PASS claim.

## Ownership and hashes

- Transferred existing source:
  `tests/security/test_persisted_suppression_receipts.py`
  - initial SHA-256:
    `bc9ff5b2d18138c0f9b43df3d2444fe9e8f4bc815cbb5fb3f9c9deb42465133c`
  - corrected SHA-256:
    `bd59435ee350c8f6f100848cf2592f70a5741103d8f10be8d62ca83cad86f3a8`
- New report:
  `.superpowers/sdd/search-revocation-suppression-fixture-correction-report.md`

No other file was changed for this correction. Earlier prepared replay/profile
sources and reports remain frozen.

## Failure evidence and bounded reason

The supplied B-gate terminal result was `c52d76`: exit 1, 14 failed, 321
passed, 1 warning in 252.99 seconds. All 14 failures came from the five
`_executed_suppression` integration-test functions (two are parametrized) and
reported missing `action_proposals.approval_evidence_format`.

Read-only source tracing confirms the boundary mismatch:

- `tests/identity_support.py::migrated_sqlcipher_engine` calls
  `_apply_identity_migration`, whose hand-applied sequence stops at migration
  0016.
- `apps/core/migrations/versions/0022_owner_approval_evidence.py` adds
  `action_proposals.approval_evidence_format`.
- `tests/integration/storage/conftest.py::migrated_database` creates a real
  SQLCipher database and executes Alembic `upgrade(..., "head")`.
- The separate CLI helper in this module already independently creates a real
  SQLCipher database and upgrades it to head; it was left unchanged.

The correction therefore changes only the integration fixture supplying the
five `_executed_suppression` test functions. It does not weaken the production
approval path or patch around the missing column.

## Exact bounded diff

1. Added the explicit fixture import required by the transfer contract:
   `from tests.integration.storage.conftest import migrated_database as migrated_database`.
2. Renamed exactly five test fixture parameters from
   `migrated_sqlcipher_engine` to `migrated_database`.
3. Replaced exactly six engine references with `migrated_database.engine` (one
   test retains its local `engine` alias for the existing tampering branches).
4. Kept `_executed_suppression`, the production verifier/API route, all setup,
   every assertion, every parametrization, every tampering/control branch, the
   global legacy identity fixture, the CLI tests/helper, schema, and production
   source unchanged.

Mechanical footprint: one added import plus eleven name/reference
substitutions; no assertion or behavior-policy edits.

## Case inventory returned to runtime owner

The full-head fixture now supplies these unchanged logical cases:

1. Exact owner-passkey execution-chain reopening: 1 case.
2. Caller-binding substitutions (`candidate_version`, `candidate_commit`,
   `finding_id`, `finding_fingerprint`, `issued_at`, `expires_at`): 6 cases.
3. Tampered/revoked authority (`receipt_hmac`, `claim_hmac`,
   `grant_binding_hmac`, `proposal_ciphertext`, `owner_authority`): 5 cases.
4. Policy substitution: 1 case.
5. Old release-candidate replay: 1 case.

Total returned integration cases: 14. The main owner must rerun the affected
module/B gate and establish actual PASS evidence; this source-only correction
does not do so.
