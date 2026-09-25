# Remaining enrollment metadata proposal — independent review

**Spec: ACCEPT. Quality: ACCEPT.** No concrete source/API blocker found for the six proposed replacements / thirteen original cases. This accepts the complete source proposal, not an applied patch or runtime result.

Reviewed complete proposal `metadata-enrollment-tail-proposal.md` at SHA-256 `afad243ad9fe040eb27b6b946cca845aaf27f94c10ff234226ce5a3e08f0ddc7` against current metadata source `7adddda7aee47e9206768d8d9cd540b05c3f02c5c376967555240c06dcb7c85a`. Independent text comparison confirms all six originals remain unchanged from the previously read `d5abcf60` source. The required `_accepted_enrollment` is now present; the proposal adds no helper/import, retires nothing and touches no production/shared fixture.

## Preservation and real API checks

| Original boundary | Review finding |
| --- | --- |
| Real template revocation (1) | The entire exercise is text-equivalent after indentation, local reader alias and `owner_original` substitution. Same child seed, read-before, actual `revoke_subject_modality(subject, "face", NOW +2 minutes)`, exactly-one returned record, explicit commit and completed original exit before read-after. All three final state/closed-time/suppressed-schedule assertions remain. |
| Foreign household (1) | Exact household insertion SQL/bytes/time and separate household/profile/enrollment commits retained. The intentionally foreign subject remains paired with the original receipt household/actor; it is not repaired. All three original read denials and empty in-scope adult page remain; the full measured exercise compares exact after the reader alias. |
| Malformed time/UUID matrix (8) | Original parameter decorator is byte-identical: all eight state/field/value tuples, null value, impossible date, exact time boundaries and malformed UUID retained. The dynamic column is still constrained to this finite literal matrix. Same conditional linked template, committed mutation and unavailable denial. |
| Extra backlink then early revocation (1) | Same second enrollment at offset one second. First backlink mutation commits and is read/denied before the second transaction. That transaction still atomically deletes the extra template and sets the original template revocation to `NOW`, followed by the separate second denial. No final-state collapse. |
| Payload decoder/read-only preservation (1) | Original eight-table list is byte-identical; both snapshots retain `SELECT *`, every row and `ORDER BY 1`. The same three class-level decoder traps and failure text surround both snapshots and the successful real read. Equality still covers every stored scalar, including accepted credential/session rows. |
| Adult expiry then late creation (1) | Adult profile with deliberate `child=True` expiry input preserved. The first denial occurs before mutation. Same single committed update removes expiry and moves template creation to `NOW +2 minutes`, after the one-minute approval, then the second exact denial. |

The actual repository in `identity_repositories.py` returns detached `BiometricTemplate` records from mapped row data and performs the real revocation/expiry update; it does not decrypt the intentionally synthetic payload. No direct SQL replacement or invented successful repository result appears in the proposal. The owned context propagates primary/cleanup failure and checks original release before permitting the next reader call.

The actual reader authorizes the same accepted current owner first, scopes enrollment through the subject household, validates expected/backlink template relationships and maps structural/time failures to `owner_metadata_unavailable`. Its real revoked-template branch suppresses the schedules; its adult-expiry, template-creation and close/expiry validators match the intended two-stage and finite-matrix failures. No denied read is replaced with a fake authority denial.

## Custody and data boundary

Both existing setup helpers invoke `_canonical_sql` only. Each setup call is awaited in its own outer tracked worker, then a separate worker performs the measured exercise. There is no nested canonical worker or raw engine/factory access. Original commit boundaries, SQL parameters, UUID linkages and absolute timestamps remain unchanged. Snapshot callbacks eagerly materialize nested builtin tuples inside `run_sync`; SQLAlchemy Rows/cursors and native handles do not escape. The existing result inspector accepts those builtin containers/scalars. Both snapshots explicitly roll back and exit through `_canonical_sql` before the next operation.

The sole accepted `identity_base` fixture supplies the real factory/clock/keys/current-authority service and retains final cleanup ownership. Its synthetic stored session and the original synthetic enrollment/receipt/template rows are correctly described as metadata/repository inputs, not genuine enrollment qualification, consent issuance or WebAuthn ceremony. All exercises return `None`; no owned original or live task is transferred out. The original eight-table observer remains a data-equality oracle, not a claim that no additional transaction was opened.

## Verification boundary

Source expansion is exactly `1 + 1 + 8 + 1 + 1 + 1 = 13`; one indirect phase value adds no cases. The coherent-application plan correctly avoids a manufactured missing-helper RED and leaves legacy helper/runtime retirement for a separate audit. Genuine accepted-route failures still require diagnosis and successful fixture terminal cleanup before a runtime acceptance.

This review used read-only source/API inspection and pure JavaScript text comparisons, plus this Markdown report. No Python/import/runtime/native/Git/network operation or source edit occurred. ROOT's first-36 final run was live when this review was requested; no outcome is inferred. Neither those historical/focused selections nor whole-module/suite, installed/home, controlled-search or broader Phase 1 readiness is claimed here.
