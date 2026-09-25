# Generic route subject authority: HELD regression preparation

2026-09-23. SOURCE ONLY. No import, collection, Python, SQL execution, tests,
statics, formatting, external/installed action, Git write or children. Only the
new held module and this new report were authored. Prior transferred tests,
reports, fixtures and production sources remain untouched by this preparation.
The implementation writer remains sole runtime owner. This is source-derived
test preparation, not RED/GREEN evidence or permission to release production.

## Ownership and accepted scope

Prepared under `.superpowers/sdd/generic-route-subject-authority-repair-brief.md`
SHA-256 `7b0bcacf25080f0c834eab597c2ee6e2b5f2efe5eb32653d9c7a7748020fac6e`.
The earlier prerequisite map remains frozen at SHA-256
`b050fbb2da1bb88580424c48084eedad23cce92f6413baf05ea6fcc77297ab74`.
TDD/testing-anti-patterns guidance informs the real-boundary assertions; the
source-only hold means no runtime RED/GREEN was attempted by this preparer.

New held module:
`tests/integration/providers/test_production_route_subject_authority.py`
SHA-256 `888a282f96ec0ae87bbb4169dee6e80ec4ba23e05ba7f4ca8ec06682791de446`.
Four parametrized groups give 14 proposed collected cases; that count is from
source, not collection. The module uses the CURRENT constructor, with no import
of a proposed class, compatibility shim, optional service fallback or dummy
subject verifier. Root review and explicit transfer must precede writer runtime.

## Genuine component recipe and precise limits

Reuse `tests/fixtures/search_answer_path.py:169` `answer_fixture` and the actual
migrated scratch SQLCipher database/clock fixtures in
`tests/integration/search/test_search_status_budget_writes.py:80`.
The shared fixture already installs the real identity repository facades and
Task1 identity services, exposes `identity_services` and `runtime_identities`,
and provides a real household. No additional exposure or fixture edits are
required. Its existing genuine adult consent/review setup is incidental here;
the new tests do not reuse grants as identity or execute its planned authority.

The new module supplies a fail-on-call provider leaf and an unused fail-on-build
orchestrator leaf solely to enter that shared fixture. Neither is an authority
validator. It never invokes workflow.decide, route authorization, a provider,
an identity decision, durable session speaker production or capability probing.

Within each real supplied native original transaction, the tests insert explicit
repository-fixture Profile values using the actual async `original.profiles.insert`
and real ProfileCrypto encrypted labels. A nontrivial generation 7 distinguishes
actual current row reads from a hard-coded generation 1. Child rows have genuine
persisted owner-guardian references, but no child consent or route is claimed.
Owner pointers use actual `CurrentOwnerAuthorityRepository.install_in_uow` from
`apps/core/src/tuntun_core/services/identity/current_owner.py:79`; no hand-built
SQL pointer row or permissive verifier. Inserts are read in the same original
transaction and rolled back after assertions; these are not bootstrap, full
recovery or authenticated current-turn fixtures.

The real `SqlRoutePrerequisites.require_current_subject_authority` at
`apps/core/src/tuntun_core/services/providers/route_authorization.py:688` wraps
the current production composition adapter. Its actual error sanitization is
asserted exactly. ProfileService observation delegates to the saved actual bound
`require_current_active_in_uow` method and returns its untouched Profile; owner
observation likewise delegates to the real native facade. No worker callback,
DTO allowlist or run_sync method is replaced. Result type assertions verify that
actual async reads return Profile/ProfileClass, rather than asking a worker to
return domain values. Exact supplied-original identity is asserted on every
observed service/facade read. A temporary guard records and rejects native factory
construction during the authority call; the post-call assertion is outside error
sanitization, so a swallowed nested-UoW error cannot count as a correct negative.

Coverage groups:

- OWNER/ADULT/K2/N1: actual generation 7 for absent and exact expected generation;
  two actual ProfileService calls in the supplied original; owner pointer read
  only for OWNER, never for adult/children.
- Same four classes: expected generation 8 rejects with sanitized error after
  actual ProfileService read.
- ADULT: wrong household, missing ID, inactive and revoked profile reject with
  sanitized error; no owner fallback. Revoked fixture is also inactive to respect
  the real schema's active/revoked invariant.
- OWNER: an active historical row after another owner pointer is installed, and
  current-owner pointer generation 8 versus subject generation 7, both reject
  after real active-profile and canonical-owner reads. These intentionally
  inconsistent repository fixtures do not claim complete recovery semantics.

Guest remains the existing outer None path. No persisted Guest is fabricated;
the actual Profile model forbids it. Valid profile schemas constrain generation
to positive exact ints; no invalid generation DTO or positive class is faked to
exercise an impossible persisted state. This does not waive writer regression
coverage of generic route/consent contracts or any existing malformed-input tests.

## Required RED and subsequent constructor staging

Before ANY production correction, from the worktree root, sole writer runs:

```sh
.venv/bin/pytest -q 'tests/integration/providers/test_production_route_subject_authority.py::test_actual_profile_service_reads_generation_in_supplied_original[adult]' --tb=short
```

Source-derived intended RED: the real active ADULT fixture reaches the current
owner-only repository check in
`apps/core/src/tuntun_core/bootstrap/container.py:1660`, which denies it; the real
generic prerequisite raises `route_invalidated:subject_authority` where the test
requires generation 7. A fixture/import/signature/native-guard error is NOT that
RED and must be resolved/reported as preparation error before implementation.

After that behavioral RED and root-authorized repair, the exact small test
constructor change in `_prerequisites` is to replace
`_SqlCurrentOwnerGuardianRouteSubjectAuthority(f.clock)` with
`_SqlCurrentOwnerGuardianRouteSubjectAuthority(f.clock, profiles=f.identity_services.profiles)`.
The intended dependency is mandatory `profiles: ProfileService`, keyword-only,
with no default/fallback. The production constructor must similarly receive
`task1_identity.identity_services.profiles`. If the writer chooses the permitted
private class rename, update the import/call directly as part of transfer;
do not add an alias or compatibility helper. Make the equivalent mandatory
dependency update in the already-transferred search component construction.

After repair, sole writer runs this whole new module:

```sh
.venv/bin/pytest -q tests/integration/providers/test_production_route_subject_authority.py --tb=short
```

The brief additionally requires the existing actual component6 updated to the
next genuinely reached privacy-receipt boundary with real unsent release and
zero I/O, relevant profile/generic route/consent regressions, changed-source
statics, independent review and root runtime. This preparer does not execute or
waive any of them. Positive second-pass metadata, durable identified speaker,
settled probe and final full positive/provider path obligations remain open.

## Freeze

The complete held module and report were read back as source before handback.
No runtime success is claimed. Both NEW files are frozen by this preparer for
root review/explicit transfer; no further edits will occur without a new bounded
instruction. The report's final hash is supplied separately at handback to avoid
a self-referential hash. All original external/Git/major-design and B2+C/D/Phase1
holds remain unchanged.
