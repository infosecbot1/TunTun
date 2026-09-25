# No-claim original-grant history amendment: independent source review

2026-09-24. Read the complete 269-line amendment
`.superpowers/sdd/owner-lockout-no-claim-history-amendment.md`, SHA-256
`4f8ce7deef2511a31f03cbbd02639b59149c8f35588f3169146cf1255f72c718`,
the relevant live-guards audit, main 479–495, actual approval-history/evidence
and executor paths, and the existing unit helpers/tests it modifies.
Production beforeimages match approval history `1e131023` and executor
`5bab7a72` stated by the amendment. No Python, imports, runtime, tests, Git,
network or production/test edits. Only this report is authored.

## Verdict

Accept this bounded source amendment. No actionable P1/P2 found. It supplies the
missing internal discriminator required by the original completed-no-claim
rule, without a new authority policy or a broader history bypass. ROOT still
owns implementation, actual-source review and finite runtime evidence; this
review does not claim GREEN or full Task 2/Tasks 1–3 acceptance.

## Verified boundaries

- **Return only after authentication and linkage.** The new return is after
  the existing exact staged/request checks, exact decision-type and
  `__post_init__` validation, decision/request/actor/workflow/time relationships,
  request commitment comparison and final workflow check. `ApprovalDecisionEvidence`
  already requires an exact UUID grant and an approved accepted-action decision
  with exactly one claim/receipt locator. The amendment does not return directly
  from an unchecked SQL row or merely from receipt existence.
- **The storage contract supports the distinction.** Actual SQL
  `_existing_decision` calls `_checked_events`; `_checked` distinguishes checked
  format-zero legacy absence from required format-one evidence, and
  `_checked_events` authenticates sealed decisions and their request binding.
  A request without its required decision is an error. The existing optional
  `grant_id` filter remains a validator, not a permissive selection predicate.
  No adapter schema, HMAC, producer or stored authority change is required.
- **Exactly the original grant uses history.** At executor entry, supplied
  `grant_id` is already an exact UUID. The first real history call deliberately
  omits the filter, obtaining the authenticated original grant. Equality takes
  the existing `require_durable_acceptance_in_uow` branch with no claim/provider;
  that real method rereads exact proposal/receipt/no-claim state and revalidates
  history with the supplied grant. `None` cannot equal the supplied UUID.
  Checked legacy absence and a genuinely different authenticated grant therefore
  retain the existing live consume plus exact auth-context check. Corruption
  propagates: there is no broad exception catch or live fallback after denial.
- **Compatibility is narrow.** Both protocol and concrete method annotations
  change to `UUID | None`; the existing no-pair return is explicit `None`.
  The eight production call sites are all in the executor and only this
  no-claim branch consumes the value. The three scripted history doubles may
  keep their `None` returns; those are compatible narrower return types and
  cannot create positive grant authority. Adjacent claim-bound and pending
  changes remain separate named hunks, not whole-file replacements.
- **The real durable method is not stubbed.** The original-grant coordinator
  case requires its actual second proposal/receipt/no-claim reads and second
  production history check. The added `_Receipts.get_by_proposal` supplies the
  existing required-read interface; it does not replace durable acceptance.
  Event ordering and consumption counts distinguish original/different/legacy/
  corrupt branches, while counters require no executor preparation, audit,
  receipt/proposal write or commit. The corrupt decision remains shape-valid
  but names another receipt, reaching the exact semantic mismatch before
  consumption. Original decision identity and prior writes remain unchanged.
- **Unit evidence is classified honestly.** The test obtains its decision from
  the real semantic producer and uses the real history checker and commitment
  service. Storage, authentication, receipt checking, proposal service and UoW
  remain existing scripted unit collaborators. Thus these assertions prove
  coordinator/history composition and call ordering, not fresh grant issuance,
  SQL MAC authentication, native custody or a complete retired-grant integration
  run. The appendix explicitly preserves the existing SQL integration boundary
  rather than claiming scripted data supplies it.

## Finite verification accounting

The five selected names expand to the stated twelve cases: one legacy replay
return; two original-return cases (`external=False/True`); one replay storage
failure; four existing semantic rejections (`actor/workflow/enrollment/cause`);
and four coordinator branches. Before the change, the two UUID-return assertions
and original-grant coordinator branch have genuine behavioral reasons to fail;
setup/import failure is correctly excluded from that RED claim. No additional
matrix is needed for this amendment. Keep the listed broader existing scripted
regressions and qualified SQL compatibility selectors under ROOT's own gates;
this source-only acceptance authorizes no unqualified native execution.
