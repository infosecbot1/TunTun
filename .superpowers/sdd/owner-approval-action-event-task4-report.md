# Task4 — actor revocation action-approval closure report

## Status and scope

The eight released source/test paths are implemented and frozen at the hashes
below. No Git write, install, network, live database, Keychain, provider, device,
listener, or schema change was performed. Accepted Tasks1–3 were not reopened.

The implementation installs a mandatory `ActionApprovalClosurePort` dependency
on `ActionAuthoritySubjectRevocationHandler`, runs existing authority revocation
before signed-request closure in the same `run_sync` callback/transaction, and
uses an independently composed SQL writer with the exact
`keys.action_parameters` material. The service import is `TYPE_CHECKING`-only.

The SQL writer validates exact UUIDs, exact positive Python integers (including
values above SQLite's signed-integer bind range), and UTC datetimes before SQL.
It selects only pending format-1 requests for the exact household/actor and
eligible generation, authenticates every selected request through the accepted
repository, verifies selected identities/generation against signed evidence,
derives the request commitment, and preserves source status plus first event
slots. It does not read private bodies, cap rows, commit, start a transaction,
backfill format 0, change current-authority admission, or fabricate success.

## TDD evidence

- Adapter callable RED, terminal exec session `98802`: 10 failures, one inherited
  LangChain warning. Every case completed real fixture setup and reached the
  raising `close_pending_actor_requests_in_tx`; there were no import, constructor,
  schema, or fixture errors.
- Adapter input-validation RED, terminal session `98501`: 8 failures at the
  callable scaffold, proving invalid-input expectations existed before validation.
- Adapter GREEN, terminal session `44697`: 18 passed, one inherited warning.
- Handler callable RED after the permitted mandatory-constructor scaffold,
  terminal session `67434`: 2 intended failures (closure not called; closure
  failure not propagated).
- Handler focused GREEN, terminal session `72391`: 10 passed, one inherited
  warning. This covers one worker callback, same transaction, revoke-before-close
  order, huge threshold forwarding, invalid-input denial before worker/mutation,
  and failure propagation.

## Behavioral verification

- Unit plus standalone SQL closure modules, terminal session `23459`: **44 passed**,
  one inherited warning. The standalone module includes exact selection,
  actorless/other scope/format-0/newer/executed/expired exclusions, `2**63` and
  `2**80` thresholds, five authenticated corruption cases, elapsed pending
  selection, first decision/closure preservation, adapter pre-SQL validation,
  and production-builder/key interoperability. Its exact current-generation
  regression is `test_exact_scope_generation_and_status_selection_without_backfill`,
  which verifies the retained pending proposal remains denied after its actor
  generation becomes stale.
- Actual passkey module, terminal session `16555`: **70 passed**, one inherited
  warning. The extended real fixture has nonempty active WebAuthn and local
  credentials, registration/login and genuinely OPEN local challenges, an
  unconsumed grant, admin session, WebAuthn session authority, and loopback proof.
  A real staged format-1 request is deleted inside the owned UoW; real authority
  writes are observed before the real evidence repository rejects closure. Exact
  whole-row snapshots for all auth/proof/action-evidence tables match after
  rollback. The restored request then succeeds and commits closure while source
  status remains pending.
- Shared producer module after the narrowly released fixture exposure, terminal
  session `68018`: **51 passed**, one inherited warning.
- Focused production-container type gate plus dependency-direction gate, terminal
  session `14993`: **1 passed** then **2 passed**, each with the inherited warning.
- Exact eight-path Ruff format/check/final format check: `8 files left unchanged`;
  `All checks passed!`; `8 files already formatted`.
- Strict new adapter + local auth + container, terminal session `38496`:
  `Success: no issues found in 3 source files`. Inherited note:
  `pyproject.toml: note: unused section(s): module = ['LocalAuthentication']`.
- Constructor inventory is exactly one production mapping, one unit helper, and
  one passkey fixture, all with explicit closure injection. The only
  `approval_history` import in `auth.local` is under `TYPE_CHECKING`.

All listed exec sessions were polled on their original session identifier through
terminal completion. No handles are live at this freeze.

## Partial-schema compatibility diagnosis and correction

Root requested one unchanged partial-migration compatibility diagnostic. Terminal
session `8564` failed **1 test** with the inherited warning:

`tests/integration/identity/test_subject_revocation_handlers.py::test_subject_revocation_cancels_matching_live_controlled_search_after_commit`

The exact initial failure was `sqlite3.OperationalError: no such column:
approval_evidence_format` at the closure selector. The external helper applies
identity migrations 0002/0003/0004/0014/0015/0016 but not approval migration
0022 (nor the intervening memory chain). No schema-absence bypass or no-op was
added because that would weaken the mandatory closure contract.

Root released only the exact controlled-search production-composition test to
use the existing full-head SQLCipher fixture. Its first full-head run, terminal
session `57964`, exposed a second fixture gap: the old test never persisted its
subject, while the head outbox correctly enforces a subject FK. Following root's
narrow release, the test now asserts `PRAGMA foreign_keys=1`, seeds a legal
household, and persists its already-built revoked `Profile` through the actual
`uow.profiles.insert` before the unchanged cascade call. No FK was disabled and no
oracle or production behavior was weakened.

- Corrected exact test, terminal session `81594`: **1 passed**, one inherited
  warning.
- Full subject-revocation handlers module, terminal session `64788`: **44 passed**,
  one inherited warning.
- Final combined Task4 consuming gate across the unit, standalone SQL, actual
  passkey, shared producer, and subject-revocation handler modules, terminal
  session `25831`: **209 passed**, one inherited warning, in 110.81 seconds.

The remaining full four-task integrated gate is root-owned after independent
Task4 review; there is no unresolved Task4 implementation concern in this report.

## Frozen hashes

```text
e9d6c309e79f3e35eabcf53c04201c6be14dbf79029256770b3d92b3759c0527  apps/core/src/tuntun_core/adapters/sqlcipher/approval_action_history.py
3824d724b6e515b90769018d41d580faf015903f54c5d9f88adb9f7bf10bac04  apps/core/src/tuntun_core/services/auth/local.py
2bd6d95e8c9480c6e111730240d839e04e4e9b327ea4064ad7881d8140b5852a  apps/core/src/tuntun_core/bootstrap/container.py
3a59fbe1aeb273f0e6f4cd32362771072f72aa204d3d6466f989aa96767fb5d0  tests/unit/identity/test_subject_revocation.py
0e53f573adbb0e2bb15d5afd56fbf1162473f8cb0daf8c394a456639f6b963ff  tests/integration/storage/test_production_owner_passkeys.py
e026e9347a3ecb4fbb62f64c629bac7258908ffbe00611d12b2ddd7dbf6e6dd3  tests/integration/storage/test_action_approval_revocation_history.py
f47a4e9405c00439dfddab19cac5047a7ece92d89de1b71da83c3cf63c259c95  tests/integration/storage/test_owner_approval_evidence_producers.py
98d64c92bce6c39616b255e57209a75c7a9b7bb02bdc0123d5c0ffe5ed4a080b  tests/integration/identity/test_subject_revocation_handlers.py
```

Warning accounting: every pytest warning above is the same pre-existing
`LangChainPendingDeprecationWarning` from
`langgraph/checkpoint/base/__init__.py:17`.
