# Owner consent surface cardinality follow-up

2026-09-20. Read-only follow-up to
`.superpowers/sdd/owner-read-source-map.md`. No production/test code, runtime,
database, provider, Keychain, hardware, dependency, or network operation was used.

## Finding

The reported “nine purposes versus maximum eight” is **not by itself a list-contract
conflict**. Every one of the nine domain values is accepted as a `ConsentView.purpose`,
but the list is per profile, not a global purpose registry. Current/approved policy
makes `web_search` adult/owner-only and `child_durable_memory_v1` child-only. The
release-only addition `private_beta_child_trial` is used for a guardian-consented
child trial. The intended per-profile shapes therefore fit the existing bound:

| Profile surface | Applicable documented purposes | Maximum |
|---|---|---:|
| owner/adult | the six base purposes plus `web_search` | 7 |
| K2/N1 | the six base purposes plus `child_durable_memory_v1` and, when the private-beta trial is exposed, `private_beta_child_trial` | 8 |
| Guest | separate ephemeral STT/reasoning/TTS session receipts, not this stored profile list | 3 |

There is, however, **no approved explicit owner-console display rule** saying that
one fixed purpose is the globally excluded ninth. The safe interpretation is a
profile-class-specific applicable-purpose projection, not “pick eight globally.”
Whether the child-trial purpose appears in the owner console at all remains unstated.

## Exact current evidence

- `apps/core/src/tuntun_core/domain/profile.py:20-29` defines nine
  `ConsentPurpose` values.
- `apps/core/src/tuntun_core/api/profile_consent_dtos.py:144-155` types
  `ConsentView.purpose` as that complete enum and independently caps
  `ConsentListView.consents` at eight. Grant/receipt DTOs also reuse the same enum
  (`:65`, `:159`).
- Generated accepted wire artifacts preserve both facts:
  `packages/contracts/openapi/admin-v1.yaml:24847-24923` contains all nine item
  literals and `maxItems: 8`; the generated TypeScript repeats the nine-value item
  union at `apps/admin/src/api/generated/admin-v1.ts:13493-13516`.
- `packages/contracts/src/tuntun_contracts/actions.py:369-382` now accepts all nine
  values in `ConsentActionDraft`, and
  `tests/unit/identity/test_consent.py:68-92` proves the in-memory identity service
  can grant/current-check the child-trial purpose for a guardian and child.
- `apps/core/src/tuntun_core/services/identity/consent.py:382-391,510-538`
  enforces the mutually exclusive subject-class policies: web search is adult-only;
  durable child memory is child-only; adult consent is self-only and child consent
  is current-guardian-only. It does not yet contain a purpose-specific child-only
  check for `private_beta_child_trial`.
- Durable SQL has not caught up:
  `apps/core/migrations/versions/0002_profiles_consent_enrollment.py:96-115`
  permits only the original eight purposes, and
  `tests/integration/identity/test_profile_consent_migration.py:413-442` freezes
  that eight-purpose constraint. A real SQL-backed ninth receipt is therefore not
  currently supported even though the domain/action/API literals accept it.
- Another stale contract assertion remains at
  `tests/contract/test_v1_types_and_ports.py:2099-2110`: it expects the action-draft
  enum to contain only the original eight although the current action draft contains
  nine. No test was run in this read-only audit; this is a source-level contradiction.

## Approved-source chronology and intent

- The Phase 1 anchor names exactly the original eight durable purposes and their
  authority rules at
  `docs/superpowers/plans/2026-08-27-tuntun-phase1-anchor.md:1254-1256`.
  Its owner route/UI sections only say `ConsentListView` and “consent purposes”
  (`:1664-1666`, `:1773-1778`); they specify no display subset.
- The approved control-console plan likewise freezes the grant/revoke intent union
  to the original eight at
  `docs/superpowers/plans/2026-08-27-tuntun-phase1-control-console-execution.md:6986-6988`
  and says the UI consumes consent DTOs at `:9569`; it does not explicitly exclude
  a release purpose from reads.
- The later release plan requires a live guardian consent specifically scoped to
  `private_beta_child_trial` for the child stage
  (`docs/superpowers/plans/2026-08-27-tuntun-phase1-release-execution.md:7082-7091`)
  and exports those receipts through a release CLI ceremony (`:8364-8377`). It does
  not amend the owner-console display contract.
- History explains the mismatch: `ConsentListView(max_length=8)` was introduced by
  `acccf2c7` on 2026-09-05; commit `2a30292c` added the ninth domain/action purpose
  on 2026-09-11 for release acceptance without changing the list bound, SQL
  constraint, or the older exact-eight tests.

This evidence supports a per-profile maximum of eight, but not an intentional
global owner-console omission. It also exposes a separate unfinished persistence
and policy amendment for the release purpose.

## Smallest required decision

Before implementing the consent reader, one binary product decision is required:

> Is `private_beta_child_trial` visible/manageable on the K2/N1 owner consent
> surface, or is it deliberately release-ceremony/CLI-only?

No decision to raise the list maximum to nine is currently required. If it is
owner-visible, the child projection is eight items and the durable SQL/policy/tests
must be reconciled. If it is ceremony-only, the owner API must explicitly narrow
its accepted/displayed purpose contract rather than relying on `max_length=8` to
silently omit it. Until that decision and the SQL drift are resolved, the owner
consent reader should remain unavailable rather than return an incomplete successful
list.

This **refines** the prior source-map conclusion: replace “choose which eight of
nine globally” with “define a per-profile applicability/display matrix and decide
child-trial owner-console visibility.” The earlier conclusion that the reader lacks
a canonical display/state projection and must not use an empty success stub remains
unchanged.

## Root verification after the read-only audit

Root ran the existing focused contract assertion without changing any test:

```text
.venv/bin/python -m pytest tests/contract/test_v1_types_and_ports.py::test_prepared_consent_action_schema_has_exact_durable_purposes -q --tb=short
```

Result: **1 failed, 1 existing LangChain deprecation warning in 0.39s** (exit 1).
The reported extra enum item is exactly `private_beta_child_trial`. This is
confirmed pre-existing contract drift, not caused by the owner-recovery runtime
composition. No test expectation, SQL constraint, purpose policy, or public list
contract was changed in this turn. Storage support and child-only authority need
a separately scoped amendment; owner-console visibility remains a distinct choice.
