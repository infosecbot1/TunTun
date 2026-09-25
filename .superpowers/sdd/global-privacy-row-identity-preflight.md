# Selected reservation identity and existing quarantine

2026-09-21. Read-only source preflight, apart from this report. No source/test
changes, test execution, Git access, dependency/network/live-system operations,
process discovery or subagents. No live handles remain.

## Answer

The representable quarantine key is exactly the selected row's **canonical stored
`id` plus canonical stored `attempt_id`**. `request_id` is mandatory validation
evidence but is not part of `BudgetSettlementRequest` or the freeze lookup.

| Selected row / mapping condition | Existing typed quarantine can freeze the actual row's month? |
| --- | --- |
| Canonical text `id` and `attempt_id`; missing, non-text, malformed, oversized, noncanonical or schema-invalid mapping | Yes. Construct the request from the selected row's validated pair; rollback/exit, then existing Guard freeze with `reservation_turn_binding_corrupt`. |
| Canonical text `id` and `attempt_id`; canonical mapping with a different request or attempt UUID | Yes. Use the selected row's attempt, never the mapping's attempt. |
| Canonical text `id` and `attempt_id`; malformed/non-text/noncanonical selected `request_id` | Yes, the exact row remains representable. Reject its mandatory request validation and use the same rollback-then-freeze binding-corruption path; do not normalize/accept it or dispatch accounting. The malformed request field need not, and cannot, enter the two-field settlement request. |
| Non-text, unparseable or noncanonical selected `id` or `attempt_id`, including parseable uppercase/unhyphenated/braced text | No. Reject before mapping/accounting dispatch and roll back, with no completion. A UUID object cannot preserve this stored key spelling/storage shape for the existing lookup. Do not call freeze with a normalized surrogate and claim the row was frozen. |

If several fields are malformed, an invalid `id` or `attempt_id` takes precedence:
even a corrupt mapping does not grant a representable key. Do not recover identity
from that mapping, invent raw-string fields or add another accounting owner.

Canonical checking must establish `type(value) is str`, successful `UUID(value)`,
and `str(parsed_uuid) == value`; successful UUID parsing alone is insufficient.
Validate the selected reservation/attempt pair before creating its quarantine
request. Keep request-id/mapping validation before any accounting dispatch for the
page. None of these rejected cases may produce all-open completion or a receipt.

## Exact source basis

- `packages/contracts/src/tuntun_contracts/budget.py:134`: the settlement request
  has only `reservation_id: UUID` and `attempt_id: UUID`.
  `packages/contracts/src/tuntun_contracts/base.py:85` enables strict contracts.
- `apps/core/src/tuntun_core/services/budget/guard.py:411`: freeze opens its own
  UoW and selects `month_key WHERE id=? AND attempt_id=?` using
  `str(request.reservation_id), str(request.attempt_id)`. It does not use request_id,
  mapping contents, a caller-supplied month or the clock's current month. If no row
  matches, it commits without recording a freeze. Therefore a successful return
  with normalized malformed keys would not prove that the selected row was frozen.
- `guard.py:424` passes the matched row's actual month to `_record_freeze`.
  `guard.py:365` onward writes the existing month freeze and reservation owner
  alert; it is not a release or settlement.
- `apps/core/src/tuntun_core/services/budget/reconciler.py:114` catches
  `ReconciliationEvidenceQuarantined` outside the selecting UoW context and only
  then calls Guard freeze. Preserve this rollback/exit-before-freeze sequencing.
- `guard.py:60`: `BudgetTurnBindingV1` has household/turn/request/attempt UUIDs.
  `base.py:246` performs bounded JSON parsing, strict contract validation and,
  when requested, exact canonical byte comparison. `base.py:327` serializes UUIDs
  with `str(value)`. Thus canonical mapping parsing also rejects alternative UUID
  spellings, independent of selected-row text validation.
- `apps/core/src/tuntun_core/adapters/sqlcipher/foundation_0001.py:50,345` declares
  these identity columns as String(36), with primary/unique/non-null constraints;
  the reservation constraints through line 494 do not enforce canonical UUID
  text. Actual Guard insertion at `guard.py:176` uses `str(UUID)` for all three.
  Canonical selected-row validation remains necessary despite the ordinary writer.

## Formal-spec consistency

The selected formal spec, reservation algorithm step 3 at
`docs/superpowers/specs/2026-09-21-global-privacy-reconciliation-design.md:240`,
requires canonical UUID text and says missing/corrupt/mismatched **mapping** rolls
back then freezes using that row's reservation/attempt. It does not explicitly
promise freezing an unrepresentable malformed stored reservation/attempt key.
The task preflight explicitly distinguishes stored UUID corruption from mapping
payload corruption. On that reading there is no contradiction: reject malformed
lookup identities; quarantine corrupt bindings whose exact row can be addressed.

A broader interpretation requiring every malformed selected identity to freeze
would contradict the existing typed request and exact SQL lookup, and would need
root clarification rather than implementation by normalization or an alternate
owner. Conversely, claiming malformed `request_id` prevents a typed quarantine is
incorrect: the valid selected `id`/`attempt_id` pair is sufficient. The formal spec
does not separately name the error category for malformed selected request text;
using `reservation_turn_binding_corrupt` is consistent with its failed binding
validation and preserves mandatory canonical rejection.
