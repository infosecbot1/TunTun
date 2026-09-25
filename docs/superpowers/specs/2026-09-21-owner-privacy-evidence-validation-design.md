# Owner Privacy evidence validation design

Date: 2026-09-21. Scope: a required consumer/contract increment within the
unfinished owner Privacy view, not completion of that view or Phase 1.

## Evidence and purpose

The existing PrivacyEffectStatusView checks only that some positive-state times
exist. Root reproduced acceptance of a reversed acknowledgement, an
authority_revoked row carrying later ACK evidence, and a deadline preceding
revocation. The browser accepts timestamp strings without parsing and does not
enforce canonical missing ACKs or shield/edge flag consistency.

The already-selected UI execution contract defines chronological event evidence,
exact positive-state presence and deadline >= revocation
(docs/superpowers/plans/2026-08-27-tuntun-six-phase-ui-execution.md:256-290).
The current backend PrivacyView defines shield/ACK consistency. This change
implements those existing requirements; it does not choose new product policy.

## Approaches considered

1. Recommended: enforce the existing timeline invariant in the backend and its
   corresponding browser decoder, reusing existing precise timestamp utilities.
   Both sides reject contradictory evidence; public fields/states stay unchanged.
2. Browser-only validation: smaller but leaves the backend able to emit an invalid
   timeline. Rejected because the authoritative contract also needs enforcement.
3. New public unknown/absent states or a replacement schema: potentially useful
   for a later runtime projection but unnecessary for this validation defect.
   Rejected here because it broadens the decision and compatibility surface.

## Selected design and authority

Small internal validation repair under the user's standing authorization.
No schema fields, enum values, route registrations, authority grants, side effects,
dependencies, deployment or Git changes. No UI redesign or automatic capability
installation. Existing generation range 0..9007199254740991 is preserved.

A PrivacyEffectStatusView's non-null transition times must be chronological in
the order authority_revoked_at, stop_requested_at, acknowledged_at,
physically_verified_at. Compare absolute UTC instants, including daylight-saving
folds when fields share the same timezone object; preserve the original aware
field values. Preserve valid aware dates at years 0001 and 9999 even when their
absolute instant lies outside Python's UTC datetime construction range; use
fixed-offset comparison copies, not overflowing astimezone(UTC) conversion.
Equality is allowed. Positive states require exactly
these optional-time presence patterns:
- authority_revoked: false, false, false
- stop_requested: true, false, false
- acknowledged: true, true, false
- physically_verified: true, true, true

Unverified can retain any observed subset, including a later stage with an
earlier stage unknown; only chronological order of present values is required.
Do not promote unverified or synthesize missing evidence. deadline_at, if
present, must be at or after authority_revoked_at. It is not a success claim
and may precede a late real acknowledgement.

The browser also enforces all existing Python PrivacyView relationships:
canonical unique ordered subset of nine ACK names; inactive/failed require
false closed/edge flags and empty ACK/effect arrays; active requires closed,
edge true, no missing ACKs and the full ordered seven effects; degraded requires
closed, at least one missing ACK, the full registry, and edge equals the
absence of reachy in the missing set. Preserve exact object-key checking.

All wire times, including updated_at and optional effect times, must be real
aware RFC3339 timestamps. Use the existing aware timestamp validator and
fraction-preserving comparator, not Date.parse-only ordering. Different offsets
denoting the same instant are equal. Reject impossible dates and naive dates.
updated_at is validated syntactically only: its producer semantics remain a
separate design question and it is not treated as a transition timestamp.

Effect controller/reason/message text must match current Python DisplayText:
1..256 Unicode code points, no leading/trailing whitespace, no Unicode category
C, and no whitespace except ordinary internal spaces. Do not broaden this
change to unrelated DTO strings or timestamp helpers.

## Boundaries and testing

Backend changes are confined to operational_dtos.py and focused contract tests.
Browser changes are confined to owner-console-client.ts and a dedicated test
module exercising real API read and activation decoders (synthetic fetch only).
Use direct canonical-registry validation to cover every effect and timeline
shape and actual read/activation calls to cover public rejection behavior.

Tests must cover all positive presence combinations, all meaningful present
unverified subsets, ordered/equal/reversed transitions, deadlines, offset
equivalence, microsecond reversals, malformed timestamps, canonical ACK order,
unknown/duplicate ACKs, flag contradictions, generation range/type, exact keys,
and bounded Unicode-safe display text. Include positive inactive, failed,
active and both Reachy-present/missing degraded cases.

Existing valid fixtures and full admin tests must remain green. Verify backend
contract modules, Ruff/format, production mypy, admin typecheck/lint, generated
artifact consistency and an offline build using existing installed tools.
No live browser, server, network, installed DB, hardware, keys or providers.

## Remaining full-view work (not substituted by this increment)

The process-local runtime evidence producer, current/household provenance,
rollback-only authenticated reader, post-auth native revalidation, production
composition, and complete owner Privacy display still need implementation.
All seven diagnostic rows are intentional even in Phase 1; absent capability
does not itself prohibit a global diagnostic row. Never derive physical
verification or historic wall time from current flags, job creation time,
budget success or missing data.

## Self-review

This is one contract/decoder correction with two disjoint implementation owners.
Every new constraint above comes from the cited timeline contract or current
backend invariants. No generation tightening, updated_at chronology assumption,
new effect aggregation policy, physical proof or availability claim is included.
