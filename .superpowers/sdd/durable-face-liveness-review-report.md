# Durable face-liveness independent task review — 2026-09-20

Reviewer: `/root/durable_face_liveness_review` (fresh gpt-6-astra/high).
Package: `durable-face-liveness-review-v1.diff`.

## Spec Compliance

Spec Compliant for the scoped durable face-liveness prerequisite.

- Required constructor and public service operations are preserved; trusted time
  is sampled after UoW entry, classification occurs outside SQL, and authenticated
  early mismatch closes the read transaction before failure consumption:
  `services/identity/face_liveness.py:184`, `:194`, `:208`, `:283`.
- Binding commitments include the complete canonical binding; steps use distinct
  purpose-separated derivation with bounded rejection; row authentication validates
  canonical identifiers, times, state, current key, and MAC before binding comparison:
  `adapters/sqlcipher/face_liveness_crypto.py:95`, `:117`, `:183`, `:236`.
- Exact-operation reads, complete-old-row CAS, metadata-only failure consumption,
  half-open success validity, and same-UoW auditing match the brief:
  `adapters/sqlcipher/face_liveness.py:224`, `:261`, `:322`, `:344`.
- Internal composition registers the facade on the supplied factory without invoking
  clock, classifier, or storage operations: `bootstrap/face_liveness.py:22`.
- Cannot independently verify historical RED-before-implementation ordering,
  reported command results, or preservation of files outside the supplied package.
  Those remain controller checks; the report records RED at
  `durable-face-liveness-report.md:50`.

## Strengths

- Authentication, persistence, orchestration, and composition have separate
  responsibilities. Persisted rows contain no raw binding or observations;
  reconstruction uses the supplied binding only after authentication:
  `adapters/sqlcipher/face_liveness.py:200`, `:388`.
- Real SQLCipher tests cover restart, replay denial, binding-before-expiry priority,
  expiry boundaries, concurrent consumption, key rotation, and audit-failure rollback:
  `tests/integration/storage/test_durable_face_liveness.py:141`, `:209`, `:246`,
  `:277`, `:381`, `:459`.
- Accepted non-nested transaction regression remains and asserts transaction commit
  order and no inference on early denial: `tests/unit/identity/test_face_liveness.py:286`.
- Retention/schema assertions accompany explicit blocked activation documentation:
  `tests/integration/storage/test_durable_face_liveness.py:585`;
  `docs/privacy/biometric-model-governance.md:23`.

## Issues

- Critical: none found.
- Important: none found.
- Minor: reported validation contains a pre-existing LangChain pending-deprecation
  warning (`durable-face-liveness-report.md:89`). Track cleanup separately rather
  than expanding this prerequisite's scope.

## Focused outside-diff checks

- Canonicalization: `services/storage_time.py:12` and
  `packages/contracts/src/tuntun_contracts/base.py:320`; exact canonical UTC storage
  and UTC-normalized commitment serialization.
- Transactions/composition: `adapters/sqlcipher/async_unit_of_work.py:302`, `:478`,
  `:390`; shared lock, registration rejection, cancellation propagation.
  `services/audit/ledger.py:276`; same-UoW delegation.
- Dependencies: `services/identity/runtime.py:70`; key-bundle validation.
- No tests rerun, network used, or checkout state modified by reviewer.

## Assessment

Task Quality Approved. No blocking correctness or maintainability defect found.
Paths starting `services/`, `adapters/` or `bootstrap/` are beneath
`apps/core/src/tuntun_core/`.

## Controller resolution

Root received the initial missing-factory RED while implementation was active,
then inspected the final scoped delta against pre-task snapshots. Root independently
ran the final 647-test selection plus static/compile/diff checks; all completed
successfully, and scoped hashes were unchanged across verification. The worktree
was already isolated, scope ownership was restricted to the seven named files,
and final status retains the pre-existing dirty paths with no staging or HEAD change.
No broader historical test claim is inferred from the review. The existing warning
is retained as a Minor follow-up in the progress ledger, not silently suppressed.
