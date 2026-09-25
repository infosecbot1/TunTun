# Search Status accounting verifier — independent source review

2026-09-23. SOURCE-ONLY review of the frozen accounting/receipt prerequisite.

## Verdict

Source/spec review: PASS. Critical: 0. Important: 0. Minor: 0.
No actionable defect was established in the reviewed delta. This prerequisite
is ready for root's independent affected runtime gate; this report does not
grant runtime acceptance, full Task 3 acceptance, or permission to merge.

The reviewed implementation meets the accepted blueprint sections 3–4 as
concretized by the implementation brief and current-source map. The explicit
root-approved method-free frozen/slotted DTO adjustment is compatible with
that scope: source validation occurs at the verifier boundary. No facade or
transaction capability was weakened in this patch.

## Review method and exact scope

Worktree:
`/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
Base and current HEAD both resolve to
`f779ee813929fdcf142d4adc681d2704c83f3a09`.

Read the requesting-code-review skill and its code-reviewer template; the full
implementation brief, implementation report and current-source map; blueprint
sections 3–4; all scoped changes, relevant before-image code, and supporting
producer/contract/pricing/time source. The existing receipt regression module
and the complete new verifier test module were inspected as source.

The review compares the captured dirty before-images with current files, not
HEAD with the entire dirty checkout. Reconstructing the unified diff using the
patch's exact before/after labels and piping it to `cmp` against
`search-status-accounting-verifier-scoped.patch` exited 0 with no differences.
That comparison includes precisely receipts.py, evidence.py, guard.py and the
new test_search_accounting_verification.py. A separate `cmp` of the captured
test_search_receipts.py before-image with the current module also exited 0.
The supplied implementation-report and scoped-patch hashes matched exactly.

Only source reads, searches, hashes, read-only Git HEAD inspection and the
single authorized report write were performed. No Python/Node/SQL execution,
imports, test collection, tests, lint/type checking, installation, external
access, Git writes, commits, new worktrees or child agents were used.

## Strengths and specification checks

Paths beginning `services/` below are relative to
`apps/core/src/tuntun_core/`.

- **Closed, caller-UoW interface:** services/search/receipts.py:80, :96, :112,
  :132 and :159 define the five-reason content-free error boundary and the
  two method-free frozen/slotted result records. Returned accounting fields
  are explicitly validated exact IDs, canonical UTC source times, bounded
  amounts and closed states; the receipt value has exactly the required eight
  fields and contains no cost/content/commitment/row/callback. The observer
  paths execute SELECTs through the supplied UoW and do not commit, roll back,
  create a UoW, mutate state, publish lifecycle events or obtain a permit.
- **Retained source identity:** services/search/receipts.py:278–369 verifies
  exact non-nil input/reservation/request/attempt IDs, the real canonical
  budget.turn contract, household/turn equality, source month, one-call search
  ceiling and full persisted route equality at its canonical key. The closed
  controlled-pass shape and trusted-now bounds are explicit. Call selection
  at :370–390 uses authorization OR reservation OR attempt before equality
  checks, while every reservation-bound ledger is collected. This rejects an
  extra wrong-attempt call without rejecting a different genuine attempt for
  the same request. Call identity, purpose, redaction-null shape, commitments,
  phase and started/finished/observed times are checked at :564–650.
- **Complete financial proof:** services/search/receipts.py:391–468 and
  :488–547 combine exact primitive/state checks with authenticated pricing
  and usage. Settled proof additionally validates ledger identity, bounded
  amounts, exact recorded flag shapes and source-time ordering before calling
  the shared terminal reader. services/budget/guard.py:67–207 retains the prior
  reader's price/FX/policy/month/reserved/charge/usage/HMAC comparisons,
  reconciliation equality, conservative policy and overrun semantics. It
  reads the recorded hard-cap flag; it does not recalculate old limits.
- **Every genuine state remains distinct:** services/search/receipts.py:420
  handles the real zero-reserved denial shapes; :519 handles released zero-call
  and cancelled-call histories without manufacturing call identity or charge;
  :530 keeps consistent reserved/sent and finished-but-unsettled work
  outstanding. Failed/cancelled/ambiguous settlements use the separate
  conservative branch in services/budget/guard.py:178–200: authentic original
  pricing, full original reservation charge, literal null usage and absent
  provider receipt/accounting-basis fields. Success remains authentic money
  even when no SearchReceipt exists.
- **Narrow denied-pricing seam:** services/budget/evidence.py:151–254 extracts
  common authenticated parsing/binding and adds an explicitly named verifier
  for denied/deny_hard_limit/zero-reserved rows. It separately checks the signed
  positive quote's exact int type, bound and recomputed ceiling price. Normal
  `require_pricing_snapshot` keeps its amount equality and quarantine behavior;
  there is no fake mapping or generic bypass switch. Unknown-price and frozen
  denials require the complete intentionally null pricing group.
- **Faithful guard extraction:** the dirty-baseline diff moves only the former
  `require_settlement_in_transaction` read proof to the explicit-evidence
  helper, delegates the original signature at services/budget/guard.py:858,
  and uses the same static Pricing amount calculation. Mutating guard methods
  and the call-owner released reader are unchanged. Stronger search-specific
  shape/coverage checks happen before the shared helper, so its original
  attempt-filtered reader cannot hide an extra implicated call at this boundary.
- **Success-only receipt proof:** services/search/receipts.py:159–227 reopens
  authentic settled success before treating an exact-key missing receipt as
  None. Present invalid/unsupported receipts raise a typed failure. It checks
  canonical parsing, deterministic receipt ID, single route/reservation/ledger
  tuples, turn/request commitment/provider/recorded review/charge/time equality,
  controlled pass count and the two allowed outcome/count relations. The writer
  wrapper at :917–949 now shares this accounting proof while retaining succeeded
  as mandatory and the existing fixed terminal-settlement error. Historical
  reads do not reopen current consent/review or query today's catalog/limits.

## Test quality assessment

The new module's source_case fixture at
tests/integration/search/test_search_accounting_verification.py:121 uses real
synthetic reserve, route persistence/consumption, send/network, usage attestation,
finish, settle and release writers. The denied cases use the real guard denial
paths. Successful controls are not fabricated settled SQL rows. The TEMP copies
at :281 allow negative corruption of genuine output without pretending that
those damaged copies are a valid positive lifecycle.

The state matrix at :289 exercises all required open, finished-but-unsettled,
conservative settled, zero/one-call released and denial branches. Source/amount/
HMAC/time corruption, implicated extras, route/turn binding and present invalid
receipt tests at :379–539 assert typed failure and unchanged snapshots. Later
tests cover historical reopening, no-accepted-source outcome, explicit multipass
rejection, exact boundary primitives, a different attempt for the same request,
normal pricing quarantine, contradictory non-success states, authenticated but
invalid denied quote amounts, and acceptance of an immutable recorded hard-cap
flag without recomputation. Non-success receipt creation and reopening are
explicitly rejected at :363. Exact receipt field/type/frozen assertions run
inside the original synchronous callback, respecting the async data-only facade.

The unchanged ordinary receipt module still covers real settlement creation,
idempotent retry/conflict, both receipt outcomes surviving ordinary turn close,
unknown/forged/unsettled routes, missing or forged usage proof, bounded transient
sources and absence of a caller-supplied settlement/cost seam. These tests give
relevant regression coverage for the stricter shared writer wrapper.

The implementer's reported 1029 passing tests, Ruff and mypy results are scoped
reported evidence only. I did not execute or independently validate them.
Root's separate affected gate remains the runtime acceptance authority.

## Findings and limitations

Critical: none. Important: none. Minor: none. No fixes are requested by this
source review.

Exact-key reading does not prove exhaustive alias/prefix/orphan inventory.
The later repository/installer owns that obligation, legitimacy of missing
route sources, pending context-session binding and source-error translation.
Receipt content HMAC payloads are unavailable and are not recomputed; citations
are not refetched. Those are explicit limits of this accepted verifier, not
claims of stronger evidence. No repository/installer, private producer,
ownership permit, audit Gate B, bootstrap recovery, installed/home environment
or full Phase 1 coverage is accepted here. The prepared status-persistence
suite was not read, collected or run.

## Exact SHA-256 review inputs

Paths below are worktree-relative; supporting files were read only in the
relevant ranges. The four frozen production/test outputs and unchanged receipt
module were checked against the implementation report's final values.

```text
8a4acaef52038cca0c770b7783f25497162ba3f4ee884fc026ab81a19e622c9f  .superpowers/sdd/search-status-accounting-verifier-implementation-brief.md
19200690e82f9fe8750ad1393a53ddffaa8938f9ed24984eaa3b17c91d507ae1  .superpowers/sdd/search-status-accounting-verifier-implementation-report.md
b88b844b2006d4c3ed602a649daeb5a2c3c164d632fb8c91df849dff68c86038  .superpowers/sdd/search-status-accounting-verifier-scoped.patch
b5f415f9fedf9ba5ef679c3960484ee139447a752b7049b3f287a01d85bece10  .superpowers/sdd/search-status-task3-repository-blueprint.md
c38fbe6cb6b5c440fd233c70647ec7ec536ddc40d433addc563c8c743b8b629b  .superpowers/sdd/search-status-accounting-current-source-map.md
f28f84476691bf6532d0ceb8d93d184770e83e19adab3c9984b8c5303d058a81  .superpowers/sdd/search-status-accounting-verifier-before-receipts.py
cc0883df876d446298c5aaab8494e47b455575be4af236d2a5145324a320dcae  .superpowers/sdd/search-status-accounting-verifier-before-evidence.py
0e7e5e9701a73365f1241e33c285c79fc87f5405a75d63474fe4fed2bcdd48b5  .superpowers/sdd/search-status-accounting-verifier-before-guard.py
3ae4766f24a28c10115d76a497c608c4e868c490755a48c6482201ca67a2ddc0  .superpowers/sdd/search-status-accounting-verifier-before-test-search-receipts.py
68c16335e9f9aa1e4afdf6b3e1915a5370beb278300eca3fdedad2bdce2983a5  apps/core/src/tuntun_core/services/search/receipts.py
8012e9d10d1a68a0752cc6b3adbe63eb1d9e7d0133d7b8dd98cf4a0982b67273  apps/core/src/tuntun_core/services/budget/evidence.py
d08e8cea8b24042764380007d7dfeb7ee72dadd841b73c9a1b719ce9e4bfd558  apps/core/src/tuntun_core/services/budget/guard.py
ee9eb656824fce4967cc7ae01e0d9e11550e8194b4684f90d39826d5a2abd28e  tests/integration/search/test_search_accounting_verification.py
3ae4766f24a28c10115d76a497c608c4e868c490755a48c6482201ca67a2ddc0  tests/integration/search/test_search_receipts.py
1168fa5bb17b0a49d98074677dfe14b683719a8ea078784ace7c9fbffe8a9526  apps/core/src/tuntun_core/services/search/route_authorization.py
74cb38199d44ff9c377b7d0ee8a0be8a071df615e013c914845283fb8b1f1b1b  apps/core/src/tuntun_core/services/budget/pricing.py
7b3c743bdb9936c9ee8ffade73e9019d84bbfd73fe798320541a4f5aa045e724  apps/core/src/tuntun_core/services/budget/catalog.py
a1275b26547cf52b7bf7509b63facc6e0efe28b9eeafc22e665bdfac32053a2d  apps/core/src/tuntun_core/services/providers/call_repository.py
72b81f4c02080f29080d71ecd5af003f6b9e8325d02fb0657042e3ccf4853f1e  apps/core/src/tuntun_core/services/providers/response_receipts.py
9f3e6f26048358281fd56dcbf646acd9d47f83b3174f0479aaadaf69cf1c19cd  apps/core/src/tuntun_core/services/storage_time.py
312f687974cf11f13fd0cd2e7a225a300fb37b2207141961f5a4e21f8efeba1b  packages/contracts/src/tuntun_contracts/base.py
9ede8a9a785d6b736bd18dcc53f657fb70c7d8876071192face52ef0bae8bd07  packages/contracts/src/tuntun_contracts/search.py
890f3b2c41cc8b81d8fa044c303aaac6c571fd86dc938b3005c9123174e5458a  tests/fixtures/provider_egress.py
4339993134a0a6875ac8b2bb364ef743f30ee1eed51c740f68e7162cc1558756  tests/fixtures/provider_routes.py
2c394e5fa979d07cb40a02cb077436acddacc48e406f2a4706f20953fb5b73b2  tests/fixtures/budget.py
```
