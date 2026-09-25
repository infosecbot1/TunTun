# Child memory proposal authority unit report

## Scope

Added focused persistence-integrity contract coverage for
`MemoryChildAuthorityCommitments` only. No production source, integration fixture,
live system, credential, dependency, network, or Git state was changed.

The production helper already existed when this assignment began, so these tests
characterize the fresh implementation. This report does not claim a TDD red phase.

## Cases

- Signed round trip for both `k2` and `n1` snapshots using the real
  `PrivateCommitmentService` and synthetic nonconstant 32-byte key material.
- Deterministic fixed capture and independent equality with the canonical payload
  committed under exact purpose `memory.child.proposal.authority.v1`.
- Draft binding for every independently mutable field: proposal, valid operation
  shape, household, subject, session, turn, idempotency key, typed content,
  audience, replacement target/version, sensitivity, confidence, reason, claim
  commitment, source receipt order, source receipt identity, and expiry. The sole
  schema-version value is also present in the independently reconstructed canonical
  payload; it has no second valid typed value to use as a mutation.
- Binding for all `ProposalContext` fields: household, subject, session, turn, and
  actor.
- Binding for all child-authority snapshot fields: proposal ID/version, household,
  subject, child class, subject generation, guardian ID/generation, consent receipt,
  operation, audience, target/version, and capture timestamp.
- Rejection of a commitment from a different root key even when its key ID matches,
  a commitment made under a different purpose, and a canonical-base64-valid HMAC
  value tamper.

All changed values are reconstructed through strict Pydantic validation before
verification; target/version checks use an otherwise valid replacement draft.

## Commands and results

1. `.venv/bin/pytest -q tests/unit/memory/test_child_authority.py`
   - `43 passed, 1 warning in 0.23s`
   - The warning is an existing third-party `LangChainPendingDeprecationWarning`
     emitted while importing `langgraph`; it is unrelated to these tests.
2. `.venv/bin/ruff format tests/unit/memory/test_child_authority.py`
   - `1 file left unchanged`
3. `.venv/bin/ruff check tests/unit/memory/test_child_authority.py`
   - `All checks passed!`

## Concerns and boundaries

- No concrete defect was found in the fresh helper: all integrity contract tests
  passed on their first focused execution.
- These tests intentionally do not treat the HMAC as provider provenance, guardian
  approval, or policy authorization. They assert persistence integrity only.
- Production staging, repository persistence, rollback, retry behavior, and child
  policy matrices remain owned by the integration suite and are not duplicated
  here.
