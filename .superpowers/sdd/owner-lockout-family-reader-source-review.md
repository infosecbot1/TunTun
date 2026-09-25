# Current recovery qualification reader — independent source review

2026-09-24. Reviewed the actual workspace source, including the two additional
finite negative cases, against `owner-lockout-family-reader-plan.md` and
`owner-lockout-family-current-design.md`. This is a source-only review: no Python,
imports, tests, native runtime, network, installed state, or Git writes were used.
Only this Markdown report was written. Reported runtime results are not evidence
for the conclusions below.

## Result

No blocking correctness findings in this bounded reader change. No additional
Python changes or test-matrix expansion are requested by this review.

## Source evidence

Paths below are relative to this worktree. Production module references beginning
with `adapters/` or `services/` are under `apps/core/src/tuntun_core/`.

- `services/auth/owner_lockout_ports.py:73` exposes the exact scope plus observation
  time and returns the authenticated qualification. It does not introduce a
  caller-selected run ID or session selector.
- `adapters/sqlcipher/owner_lockout_repositories.py:929` reads the current owner
  generation/profile/authority tuple, checks one actual recovery epoch, and
  independently selects the committed run and qualification at that epoch.
  Each discovery query is capped at two rows; missing or ambiguous evidence
  denies. The upper bound includes `MAX_GENERATION`, so a historical read does not
  require capacity to reserve a subsequent recovery.
- `adapters/sqlcipher/owner_lockout_repositories.py:1752` rejects non-exact scope
  types, strictly revalidates the input, authenticates the discovered complete run
  projection, compares its entire scope, and requires verified phase/revision 5
  plus the actual current recovery generation. The separately discovered
  qualification row must equal the by-run row before it is accepted. Therefore
  SQL discovery is not itself treated as authentication or as a valid link.
- That method calls `load_in_uow`, `require_committed_effects_in_uow`, and
  `require_qualification_in_uow` through the same repository original.
  `load_in_uow` at `:2183` authenticates the run, retirement snapshot/receipt,
  qualification, linked login evidence, and qualification audit.
  `require_committed_effects_in_uow` at `:3274` delegates to `_require_effects`
  at `:3196`, which verifies actual retirement/history effects, replacement
  credential material, the closed ownership projection and derived scope, and
  the replacement audit. `require_qualification_in_uow` at `:1732` authenticates
  the complete qualification/login records and their exact audit again.
- The record authentication and cross-links are real checks:
  `services/auth/owner_lockout_records.py:882`, `:1105`, and `:1151` authenticate
  complete run/login/qualification projections and bind scope, generation,
  credential, retirement receipt, factors, proof key, and times. The audit
  reader at `adapters/sqlcipher/owner_lockout_repositories.py:3135` reconstructs
  the expected qualification draft; `:618` checks its canonical body, exact
  fields, chain values and HMAC against the actual SQL audit row.
- After awaited authentication, the method rejects a qualification later than
  `now`, rechecks current authority/epoch, and rereads the complete bounded
  discovery tuple (`:1783`). The stale epoch test retains the old receipt but
  advances the actual SQL epoch, exercising the intended fail-closed lookup.
- The reader and the invoked read path issue reads through `self._uow`; there is
  no factory call, new original, evidence insert, epoch initialization, commit,
  or rollback in this path. `_row` and `_authority_row` at `:2164` and `:2174`
  use that same original. Historical qualification does not invoke the live
  session/proof verifier and does not compare historical session expiry to `now`.

## Tests inspected, without executing

`tests/integration/storage/test_owner_lockout_current_qualification.py:28` checks
full user-table SQL images before and after the reader **inside** the caller
original, before the explicit owner rollback. It also checks active transaction
and unreleased custody during reading, one exact original's release, and the
post-close image. This prevents the final rollback from masking reader writes.
The snapshot implementation is at
`tests/integration/search/test_search_status_budget_writes.py:284`.

The five inspected cases cover genuine ordinary login before DPoP (`:74`), genuine
qualification retained after both winning-session deadlines (`:90`), actual epoch
advance with the prior receipt retained (`:110`), a changed installation identity
commitment in an otherwise identical exact scope (`:156`), and `now` one microsecond
before the actual qualification (`:195`). Their positive setup uses the existing
replacement/login/real signed-proof producer chain from
`tests/integration/storage/test_owner_lockout_dpop.py:170` and `:201`; the new module
does not fabricate or insert a qualification.

## Scope and remaining gaps

This review approves the internal current-scope reader only. It does not establish
runtime success, a complete family writer fence, installed composition, or attended
onboarding provenance. The scope still fixes `original_setup_request_id` to null
and permits only `installed_intact`/`offline_fixture`
(`services/auth/owner_lockout_records.py:75`). The caller must supply its already
authenticated exact scope and retain the required original/installation custody;
this repository method does not acquire or replace that custody. Both actual
family writer integrations and the genuine original setup/attended provenance
source remain the separate requirements identified by the design. These are
explicit component boundaries, not blockers to this reader's stated contract.
