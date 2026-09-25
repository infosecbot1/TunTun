# Reservation retry amendment — bounded source-contract review

2026-09-23. Source only. Reviewed amendment `70521809`, implementation brief
`eb3a3702`, diagnosis `6f3a1a38`, the four authorized source files, and the original
async UoW's outcome/exit methods. No runtime, imports, collection, database,
network, Git mutation, production edits, or child agents. Repository mutation
execution retains sole runtime. This is neither whole-branch nor production approval.

## Verdicts

- **Contract consistency: CONDITIONAL PASS.** Sealed input, same-task rollback
  continuation, and committed read recovery fit the existing single-owner slot
  and original-UoW rules. No inherent phase or outcome contradiction was found.
  One important callable-contract omission remains below.
- **Implementation readiness: HOLD for I1 clarification.** Specify the committed
  read/result seam and its captured-input comparison before dispatch. This is a
  narrow interface completion, not a second owner or a retry-policy decision.
  Implementation/runtime acceptance and the required sole-runtime handoff remain
  separate, unperformed gates.

Severity: C = critical contradiction; I = important missing contract requirement;
M = minor clarification. **C: 0; I: 1; M: 0.**

## I1 — Complete the service-to-guard committed read/result contract

Amendment lines 106–112 require `SearchBudgetService._resume_reservation` to use
the exact source/status verifier and reconstruct `BudgetReservation`. But the
specified port additions are preparation, encode/decode and `_reserve_search`
(amendment 63–68; implementation brief 77–87, 107–116). The service currently owns
only `self._budget` (`consent_budget.py:29–31`); the proposed additions give it
the worker facet and status repository, neither of which supplies an async read
UoW. The existing factory and finance evidence belong to `BudgetGuard`
(`guard.py:227–232`). The prescribed repository verifier takes a caller-supplied
UoW and returns `None` (implementation brief 123–124). There is therefore no
specified callable that both executes the committed read and supplies the
ordinary result through `BudgetReservePort`.

This also leaves the exact location of comparison with the sealed baseline
unstated on the read path. The verifier's current proposed arguments contain
key/revision/UUID/creation time, but no retained request/attempt/expiry/signed
pricing input. Independently authentic finance plus the same UUID is not itself
equality to the original invocation, the problem this amendment addresses.
`guard.py:378–389` shows the result fields that must come from the verified source;
`guard.py:294–318` shows why a frozen denial can legitimately have no persisted
pricing commitment even when preparation contained a successful quote.

Minimal resolution: name one private async guard read method in the port, taking
the retained prepared data, real handoff/record and authentic permit plus status
repository, and returning `BudgetReservation`. It must require the actual
committed lookup, use the guard's existing UoW factory for one read-only callback,
invoke `verify_bound_reservation_in_uow`, compare the canonical source's represented
input fields to the sealed baseline, and rebuild the ordinary result in that same
read transaction. Recheck the same current committed permit/record after complete
read exit. It must not claim/bind/acknowledge the read as a status mutation, call
the financial reservation kernel, regenerate input, or reevaluate current finance
policy to change the original result. The callback must not capture handoff/record.
An equivalently explicit existing-factory read design is sufficient; no extra
owner, service-held record, transaction broker or new public authority is needed.

## Bounded compatibility evidence and implementation obligations

**Allowed versus denied phases.** `_Record.phase` starts as `DECIDING`
(`operation_handoff.py:105–114`) and changes on plan publication/answer
(`265–295`), not when `_ack` installs a status cursor (`status_writes.py:658–668`).
The reservation candidate already allows both `deciding` and `reserved`
(`376–389`). Thus the lookup's uppercase record-phase check is compatible with
both results. Do not reuse issuance's empty-reservation/deciding-cursor test for
committed recovery: use r+1, matching reservation-only source tuple, v=false and
cleanup=false, with either permitted result phase. Rollback instead retains r
and the pre-bind deciding/empty-source cursor (`257–263`, `695–716`). Authentic
source verification establishes allowed/reserved versus denied/deciding.

**One slot, authentic identity, and retirement.** The slot already has one attempt
and one retained acknowledgment (`status_writes.py:125–140`). Bind and worker claim
use permit identity and original transaction identity (`549–566`, `587–609`),
resolved acknowledgment releases the original/candidate (`676–681`), and rollback
retry reuses the authentic permit (`695–716`). Input bytes can reside on that
permit without another owner. However new issuance currently leaves the previous
`acknowledged` reference intact (`493–509`), and unsuccessful release only drops
the body task (`804–819`). The amendment's supersession/retained-reference rules
therefore require explicit narrow lifecycle edits and tests, not an assumption
that today's slot already clears everything. Drop superseded resolved reservation
references; preserve any pending original needed to keep unresolved outcomes
fenced. Successful final retirement already clears acknowledged references
(`682–687`). Plan and close fencing must continue to reject recovery even if an
external token remains reachable.

**Original-task failure recovery.** `_ack` only settles rollback or claimed,
candidate-backed commit after the original reports complete exit
(`status_writes.py:636–648`); incomplete/unknown remains pending. The handoff allows
the original body to acknowledge after close (`operation_handoff.py:167–197`),
while `failed()` suspends and removes body ownership (`326–334`). Consequently
the write shell must finish any permitted original-object `aclose()` and then
acknowledge before surrendering body ownership. Async UoW `aclose()` requires the
original task (`async_unit_of_work.py:428–449`); outcome remains exit-incomplete
through resource release (`268–292`). This matches implementation brief 167–178.
The new resolved-attempt lookup cannot serve as pending-exit recovery. Preserve
the original cancellation/failure even if exit/ack/recovery also raises.

**Canonical input and finance.** The existing reserve captures request, generated
UUID, creation/expiry, quote and signed snapshot (`guard.py:237–256`), persists
request/usage/financial/time fields (`319–352`) and canonical turn identity
(`356–366`). The amendment includes all those categories. Encode/decode must be
lossless for all admitted field values and preserve exact signed snapshot bytes
and quote-failure state; canonical round-trip equality and strict closed-schema,
primitive-type and size checks remain implementation requirements. Finance
verification must independently bind the decoded quote primitives to the signed
snapshot. Current review/freeze/commitment reads (`259–290`) belong to an actual
new write attempt; committed recovery reconstructs the historical committed
result. No specific codec implementation exists here to validate yet.

**Pure verifier selection.** Most-recent resolved authentic ack and cursor checks
can select committed recovery without SQL-derived authority; `_ack` retains that
proof (`status_writes.py:616–623`, `676–679`). Pending attempts and later mutations
must fence it. The post-read recheck should repeat the narrow committed lookup,
not merely `handoff.check`: `check` validates body/lease/close (`256–263`), but does
not itself validate record phase, latest permit or captured revision. No new
outcome flag or public observation capability is needed.

## Unverified requirements

No genuine prepared-input codec, finance extraction, source bind, read recovery,
or production continuation is implemented by this review. Their callable wiring,
canonical round trips, fresh validly signed substitution rejection, actual owner
continuation, cancellation/exit recovery, supersession/reference clearing and
read-only result reconstruction require the genuine-UoW tests in the amendment.
Prior test counts are historical. No Task3/Phase1 readiness claim is made.

## Reviewed hashes

```text
705218092a86ac6fb97a2316ad79ab65ee0308e3d39a61afb88f95d318a571cc  search-status-budget-retry-root-amendment.md
eb3a3702a4827ff3a65241b4e5dac19a975843acce9ea16aafdd1c886d59313d  search-status-budget-writer-implementation-brief.md
6f3a1a38c4b7ebeff61036dc81ef5aa549a5d9d8e0135f68429dfe9a5072d694  search-status-budget-retry-contract-diagnosis.md
21962398937721b8b32e90f87baa2bff7cebc6bb3615f36889fa934caf7b494b  status_writes.py
571bc988679e13287d9df67076d5e3e41befff1f342ba647275d1226bdecbc20  operation_handoff.py
4d9e924d7c7dc3ce9842bf5d67c263594631ffbaa3dab9ae5ffbd6abfcd0be2c  consent_budget.py
d08e8cea8b24042764380007d7dfeb7ee72dadd841b73c9a1b719ce9e4bfd558  guard.py
abd65d2e5e3f08169923e4fe3d96ff1193abf6a59490a037e6240d69795d0968  async_unit_of_work.py
```
