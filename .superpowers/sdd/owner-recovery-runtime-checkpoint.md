# Owner recovery runtime checkpoint — 2026-09-20

## Outcome

**Verified progress; the full “Finish the remaining work!” goal remains active.**
The bounded internal production recovery-composition task is accepted, uncommitted
at unchanged HEAD `f779ee813929fdcf142d4adc681d2704c83f3a09`.
Independent v2 review is **Spec Compliant / Task Quality Approved**, with no
remaining Critical, Important, or Minor findings.

The production identity bundle now exposes concrete local-presence and recovery
services. They share its exact authentication instance, UoW factory, runtime clock
and asynchronous audit ledger. Backups reuse the extracted pure presence builder
without changing when native observation occurs.

This does **not** add public recovery login/consume routes, replacement credentials,
admin sessions, an OS prompt ceremony, listener activation, browser/CLI recovery, or
a new secret/configuration. Recovery assurance remains exact-only, not passkey
authority.

## Changed production/test files

- `apps/core/src/tuntun_core/bootstrap/local_presence.py` — new shared pure builder.
- `apps/core/src/tuntun_core/bootstrap/action_memory.py` — delegates the existing presence wrapper.
- `apps/core/src/tuntun_core/bootstrap/container.py` — exact dependency composition.
- `apps/core/src/tuntun_core/services/identity/runtime.py` — required concrete bundle fields.
- `tests/integration/storage/test_owner_recovery_runtime.py` — real head-migrated SQLCipher integration.

The final tests prove exact dependency/key identity, construction without the named
native/secret-provider entry points, real PIN/recovery provisioning and verification,
atomic factor effects, ceremony/grant replay denial, binding preservation, persisted
audit events without plaintext test secrets, and passkey-only admin-session denial.

Review v1 identified two small issues: split persisted-state observation and an
`Any` audit cast. Both are fixed. The test now captures all effects through one
connection, and composition uses the existing recovery audit protocol type without
creating an adapter or changing the service contract.

## Final root verification

Final-source command:

```text
.venv/bin/python -m pytest tests/integration/storage/test_owner_recovery_runtime.py tests/security/test_recovery.py tests/security/test_local_presence.py tests/integration/identity/test_production_container_wiring.py tests/contract/test_owner_api_contract.py tests/contract/test_owner_api_openapi.py tests/integration/api/test_owner_app_composition.py tests/integration/data_lifecycle/test_backup_restore.py tests/security/test_backup_encryption.py tests/unit/policy/test_risk_matrix.py -q --tb=short
```

**270 passed, 1 warning in 46.01s**, exit 0. This was rerun after the review fixes.
The existing warning is LangChain's pending `allowed_objects` default change.
The frozen route/OpenAPI inventories and owner-app tests pass without modification.

Final root Ruff check and format check passed for all five files; strict mypy
passed for all four production files; byte-compilation passed for all five;
`git diff --check` passed. Mypy retains the existing unused
`LocalAuthentication` configuration note. Production typing is the agreed static
gate; the implementer's exploratory test-file mypy run and its fixture/identity
comparison diagnostics are recorded in its report rather than suppressed.

Root independently checked the real storage fixture upgrades Alembic to head and
uses `create_sqlcipher_engine`; repository registration includes identity and
owner-auth facades. Root checked exact shared ledger construction and transactional
audit append/commit sequencing. This resolves the review's source/evidence
limitations for the bounded software claim. Live platform/native behavior is not
claimed or required for this internal-composition slice.

## Preservation and final source hashes

Of 89 pre-existing dirty files, **87 remain byte-identical**. Only the explicitly
authorized already-dirty `action_memory.py` and `container.py` differ; their
task-only deltas were reviewed against immutable copies at
`/private/tmp/tuntun-recovery-runtime-before.PFfcpJ`.
Identity runtime.py was previously clean. The final worktree has 93 dirty files
including the new plan/source/test. Index is empty; HEAD is unchanged.
No staging, commits, installs, external network, real data/secrets, Keychain,
provider/model/camera/hardware access, deployment, or activation occurred.

All five hashes below were unchanged across final verification:

```text
d4352aecf310764d0bcc618cf77db3e05d8fa36811f4a9402ffeaf18824e9b07  apps/core/src/tuntun_core/bootstrap/local_presence.py
5c1ec4a47234426c5e62c7b1886ec8c65bba8d3615b1bfb00308ebbed588d34c  apps/core/src/tuntun_core/bootstrap/action_memory.py
f29298a6dec6b4e95b715a13ec8a8a9aa1572fea0295572d635640abb19d68d0  apps/core/src/tuntun_core/bootstrap/container.py
ebbd7501f21618c46acc19f39ca5d5ce864e906fe3b9ee83c2486b75c887bb8e  apps/core/src/tuntun_core/services/identity/runtime.py
ab7eac3ea12a852ad6b2073fdacacf8f615fe3ef3a00b7e2f92dab9b1cab97da  tests/integration/storage/test_owner_recovery_runtime.py
```

## Artifacts

- Plan: `docs/superpowers/plans/2026-09-20-owner-recovery-runtime.md`.
- Brief/report: `owner-recovery-runtime-brief.md`, `owner-recovery-runtime-report.md`.
- Review packets: `owner-recovery-runtime-review.diff`, `owner-recovery-runtime-review-v2.diff`.
- Reviews: `owner-recovery-runtime-review-report.md`, `owner-recovery-runtime-review-report-v2.md`.
- Before hashes: `owner-recovery-runtime-before.sha256`.
- All non-plan names above are under `.superpowers/sdd/`.

## Separate newly verified gap and next work

The read-only nineteen-reader mapping is `owner-read-source-map.md`; do not install
success-shaped empty readers. It correctly treats the earlier immutable
authenticated-session snapshots as accepted, with owner DTO state/timestamp mapping
still missing.

The apparent nine-purpose/eight-list limit is **not inherently a mismatch**:
profile-specific applicable sets fit eight. Do not raise that limit automatically.
See `owner-consent-surface-audit.md`.

A different, pre-existing consent drift is confirmed: domain/action/API accept
`private_beta_child_trial`, while durable SQL and an older exact enum assertion
still recognize eight. Root ran:

```text
.venv/bin/python -m pytest tests/contract/test_v1_types_and_ports.py::test_prepared_consent_action_schema_has_exact_durable_purposes -q --tb=short
```

**1 failed, 1 existing warning in 0.39s**, with exactly the ninth purpose reported as
the extra enum value. No expectation or production policy was changed. This failure
is outside the accepted 270-test recovery selection and prevents any whole-suite
green claim.

`child-trial-consent-repair-map.md` maps a separately scoped forward migration,
child/current-guardian service gates, immutable-history downgrade protection,
packaging/head consumers and real SQL/release evidence tests. It is an investigation
map, not an implemented or independently accepted design. Main must verify the
referenced current source before preparing its execution plan. Preserve historical
migrations, distinguish old-revision tests from current-head tests, and explicitly
handle nullable guardian-generation SQL checks. Do not invent a consent expiry.

Whether child-trial consent is owner-console-visible or ceremony/CLI-only remains a
separate product decision. Storage/authority required by the approved release
ceremony can proceed independently of that display choice.

Existing unanswered face-frame retention, matcher/camera contract, browser
same-session versus cross-login recovery, and public owner-recovery ceremony choices
remain pending. No automatic continuation is approval. Model/physical acceptance
and the broader owner listener/readers/browser/CLI/Phase 1 work remain unfinished.
All scoped agents and root verification processes have finished; do not redispatch
this accepted internal recovery task.
