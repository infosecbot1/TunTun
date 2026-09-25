# Search revocation accounting implementation report

Status: production/focused implementation frozen for independent source review; broader
affected-caller runtime gates are still in progress. This is not root acceptance and does
not claim completion of the later profile-deletion or Search Status stages.

## Result

- `BudgetGuard.settle_in_transaction` is the single authenticated no-commit settlement
  writer. Normal settlement and expiry reconciliation delegate to it.
- Revoked started/sent provider calls use that writer in the same UoW as call closure,
  reservation settlement, and the unique cost-ledger insert.
- Terminal replay verifies authentic settled or proven-released evidence and never
  backfills a historical ledger.
- Initial proven-unsent release now verifies the reservation/call request, provider,
  model and category binding, empty charge/settlement/reconciliation fields, empty usage
  evidence and zero ledger rows before changing either row.
- The weak `SqlBudgetReservationsRevocationPort` and handler fallback were removed.
  `ProviderRouteRevocationHandler` requires an explicit direct atomic provider-call
  authority before work. The direct adapter owns its UoW, rolls it back before invoking
  the detached real-guard quarantine transaction, while a bound facade only surfaces the
  exact quarantine request/reason to its outer UoW owner.
- Production creates one BudgetGuard before identity composition, registers one immutable
  guard-bound provider facade, and passes the same object to identity and Core.
- `Task1IdentityServicesContainer` provides the approved non-provider services-only
  composition for release/security scripts without claiming postcommit worker readiness.

## TDD evidence

- Independent primary RED: root session 32625 / terminal a05c8b, 2 failures because both
  terminal reservations had no cost-ledger row.
- Transaction seam RED: `test_settle_in_transaction_uses_authentic_writer_without_committing`
  initially raised `AttributeError` (chunk b4ac11), then passed (chunk f8c0f6).
- Released replay / finished-before-settlement RED: chunks 7ea7a4, dfa8d8 and 984ca2
  recorded the two genuine boundary failures and subsequent correction.
- First-release integrity RED: an authentic `claim_begun` case with a pre-existing
  reservation charge reached the release UPDATE and failed only at the database CHECK.
  The explicit proof now rejects it before DML. A separately injected request-ID binding
  corruption also fails closed without changing source/accounting rows.
- Exploratory identity runs 8112 and 38359 were deliberately terminated after concrete
  failures/stall diagnosis. 8112: exit 2, 10 passed, 1 failed, 1 setup error plus
  KeyboardInterrupt in 501.33s. 38359: exit 2, 12 passed plus KeyboardInterrupt in
  327.89s. The stall was the old fake bound fallback repeatedly reporting non-atomic
  settlement; the explicit direct-authority repair made its focused test and the complete
  identity module terminate normally.

## Verified gates so far

- `tests/integration/search/test_search_revocation_accounting.py`: 12 passed, one known
  LangChain pending-deprecation warning.
- `tests/integration/identity/test_subject_revocation_handlers.py`: 45 passed, one known
  warning.
- `tests/integration/identity/test_production_container_wiring.py`: 44 passed, one known
  warning.
- `tests/unit/budget/test_settlement.py` plus
  `tests/integration/budget/test_expiry_reconciliation.py`: 66 passed, two known warnings.
- Ruff format completed across all owned production/scripts/focused tests and returned
  A/B caller paths; Ruff check passes.
- Mypy passes for the five owned production files. A script-inclusive invocation also
  traversed unrelated existing script errors; the owned production errors found by that
  run were corrected before the clean five-file result.

## Composition and quarantine proof

- Full production wiring asserts the identity and Core containers share the exact guard,
  factory and immutable facade binding.
- Services-only construction proves authentication, policy, consent, enrollment,
  transactional cascade and outbox composition with no provider facade or postcommit
  worker claim.
- Authentic direct-adapter quarantine proves source/accounting rollback precedes a
  separate guard freeze.
- Authentic bound-facade quarantine proves the facade rolls back with its outer UoW,
  surfaces the exact request/reason, and the outer owner then invokes the detached guard
  freeze. No closed facade method or borrowed transaction is used after exit.

## Dirty baseline and review artifact

Exact pre-accounting baselines exist for the five production files, two scripts, five
focused tests, and all 24 returned A/B caller files. Their exact unified diffs are in
`search-revocation-accounting-review.diff`.

Baseline → current SHA-256 for principal files:

- guard: `6c99a82e57151f59dce1a28e149005b84112fffde7dd20501f1d5002f5797f42`
  → `5c701d1b28fdde94ded6f0c91f5bfd3e2c1e5a5070138acbde2b88eedc1854be`
- reconciler: `9997900feedf77c41898295897b5eb5fda169b3423ff29bd1b1cb3e822924f2d`
  → `6b5af4d03205cd6bd875905e9a76f8740c39b59b1b7b14bc2b0d21b59b415cc1`
- identity repositories: `bedebc06c89d88396fd1fded9a3e2b7cc5a90c357ba9ee9138aa205f8f66bcee`
  → `70166931ec91971406d1e05585ef359bd17feae51f84245ad4090a31577d8166`
- container: `404ba9f40c25121887112965e95efcff99c321d7e5af1ea955750a53361f5178`
  → `a5a5dfc4af5c2dbb2c69d1c6149030f3556f34b0ed5192e9e8794b0562267213`
- subject handlers: `949bc34b4cd7690e0851b825dcd348249b1de1759c949203490e838e4873cabb`
  → `b2354df57b916958c42a295f0a4f5135ae519dbc303586626253fc26e513bca7`
- release script: `d123d249bb0c9b28e1a867b9add099488dd576301e482a07152d0e2ed5cbbc49`
  → `93a53e17d1e27fd79fd9ed434b9552204480a8e7473474cc05f863faabe5f6c1`
- security script: `3bc6f0a660cafe19a87daea6aa67ae609a2a3d225e9f28fed33a8e781bdec74a`
  → `e157419dd3b1936d55c7d63e5ec9c124b28f36a7e05b481d2048f72d5c46b817`
- search accounting test: `c2a970e24f666f72906e3fd18f310adc018ca5f40e1e97ce9684ef413b90a5ef`
  → `d0e963dd6885aa525e9ade6b74165d05678130ac29661abb7ed23f8a135e0059`
- identity handler test: `98d64c92bce6c39616b255e57209a75c7a9b7bb02bdc0123d5c0ffe5ed4a080b`
  → `eed1e32c327bf1b4bb4e40441918b5bf78990d3f70e0320d6dfbe5a750c23fc0`
- production wiring test: `0aca3abb122fb57350aeb2b20e28709c3dea63c2368aad173ff897623d774fa3`
  → `e9bd745e3030611e634e1a437e4aded7e25e21bfa953067ec6d2c39340a4fffa`
- settlement test: `2e575fe74a6bdf8a64926f57ef53d05d0e2d8e57468080c0dd7af2f38f1191cb`
  → `c986eef78c99765a09b50f0237a726bd6114164ea20b27fc8f3d453e4086c136`
- expiry reconciliation is unchanged at
  `87cec2145026e7842fc336b6edd04ac2d263857eb42039fad4a367ce5ad55710`.

Process limitation: `tests/identity_support.py` was authorized after initial baseline
capture, but no exact pre-accounting dirty copy was captured before its helper/fixture
edits. Its current SHA-256 is
`25188ec22ee00933bded5948a5e43dcdc91e073c6c75b38281b2325e86b30b97`.
The review artifact labels its final section as a current-vs-older-task reference only,
not an exact task diff. Accounting edits in this file are limited to imports, the
synthetic real guard/catalog builder, the two full-container fixtures, and the fake
provider runtime's explicit atomic/direct authority wiring. No historical baseline was
modified or relabeled.

Current review artifact SHA-256:
`c03051ccf36a2796c6f56747f1b2e350e5a0e35481c75a12acf74e24b7ceb6ea`.

## Remaining before final runtime return

- Run the accepted ordinary four-module gate and explicit returned A/B caller modules;
  exclude intentionally future-red Search Status and profile-integrity/archive modules.
- Rerun focused gates only if formatting/static changes touched their executable source.
- Refresh final hashes/report/diff if any correction is required, then freeze every owned
  path and return the sole Python/SQL runtime lane to root.

