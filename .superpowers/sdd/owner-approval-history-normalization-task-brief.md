# Task3C1 — exact pure history normalization component

SOURCE AUTHORIZED to owner_privacy_read_spec_plan for the two paths below only.
This implements the adopted pure primitive-transfer reconstruction boundary from
Task3, not signed-history verification, projection or an accepted read endpoint.
Root checked claims.py's transitive actions/proposals interface; Task2C is now
accepted/frozen. This NEW module is not imported by the ongoing privacy gate.

## Read first / exact ownership

Read the authoring brief and updated formal pure-history boundary in
docs/superpowers/plans/2026-09-21-owner-approval-read.md (section headed Frozen pure
history boundary through Task4 heading). Root has main-read that full section.
Those exact names, fields, fixed typed UUID/time grammar and bounds control.

Create ONLY apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py
Modify ONLY new tests/unit/api/test_owner_approval_history_snapshot.py (authored
baseline51c1dae1a9a15b779ee73490476fa5f78c4aeacd6d64e6eecabf2bc88bd44175).
Write report .superpowers/sdd/owner-approval-history-normalization-task-report.md.
No other source/test/init/plan edits. All existing request/token/locator/privacy/
bootstrap/claims/contracts source is frozen. No SQL/database fixture or factory.
No Git/install/download/network/listeners/browser/realDB/credentials/Keychain/
native/provider/VPN/Reachy/process discovery. apply_patch edits, existingvenv only.

## Implement only this planned callable/type surface

- HistoryScalar, HistoryFields and ApprovalHistoryData exact aliases from plan.
- Frozen/slotted ApprovalSourceRow and ApprovalHistorySnapshot exact fields.
- approval_history_snapshot_from_data(data) -> ApprovalHistorySnapshot.

Do not add verify_approval_history as a success placeholder, signing keys,
VerifiedDecisionFacts, VerifiedApprovalHistory or uncalled SQL/event adapters.
Those are the subsequent full verifier/writer component, not abandoned scope.
No current authorization/context/clock/callback accepted; no private data field.
Never label reconstructed rows authenticated/verified or decide what to display.

Every input layer is exact tuple/exact primitive; close each of all nine field
sets; reject duplicates/missing/extra fields and duplicate row identities even
if bytes match. Output is fresh immutable snapshots/rows/field tuples, not caller
mutable dictionaries. Caller UUID/time fields are already exact primitives; no
string coercion. Date fields must be aware exact datetime with zero UTC offset.
Evidence bytes stay opaque bounded1..8192 until later MAC-first authentication;
validate key/MAC envelope via accepted CommitmentValue/SealedApprovalEvidence
where useful, not duplicated or invented signature success.

Closed source scalar types/enums/nullability follow actual declared source. Exact
int excludes bool. Request versions are1 and markers0/1; current actor generation
is positive exactint with NO invented JS-safe cap; optional underlying memory
expected version retains its actual positive-integer domain distinct from request
version1. Do not derive policy/assurance/target/cause from absence or similar IDs.
Retain source-local PersistedActionProposal's express actor/generation, status/
receipt and created/deadline relationships without requiring its private draft.
Reuse actual ActionExecutionClaim for its six-state scalar/timestamp coherence
OUTSIDE worker; do not duplicate its validator. Snapshot fields remain primitives,
not returned ActionExecutionClaim objects. Other history/support chronology and
cross-row decision integrity stay the subsequent verifier. Do not infer that
terminal memory must have a human grant when actual invalidation can expire it.

Count action+memory candidate rows together <=4096; all other support rows
together <=4096. Reject overflow before a partial snapshot can return. Validate
the entire supplied bounded set, not only a later displayed first page. Preserve
declared metadata with no SQL/decryption/IO or unbounded iterable consumption.
No row ordering requirement invented; duplicate evidence identity includes
namespace/request/version and, for events, record_kind.

## Tests-first / shared resource coordination

Existing authored tests are NOT test evidence yet. Establish importable declared
types + callable raising NotImplementedError, then run ONE empty-snapshot positive
case to observe unimplemented behavior before actual logic; missing import or
collection failure is not behavioral RED. Command uses --noconftest to avoid
unrelated bootstrap fixtures, exactly as other pure component gates did:
```sh
.venv/bin/pytest --noconftest tests/unit/api/test_owner_approval_history_snapshot.py::test_empty_snapshot_is_a_valid_normalization_input -q --tb=short
```
Then implement full required normalizer with the already authored closed grammar
cases; repair genuine fixture errors only, not requirements to fit code. Root
read all authored tests and fixed positive memory actor/target fixture coherence.
Keep malformed exceptions content-free TypeError/ValueError; public text is not
fixed. No tests or implementation of guessed history identity/support lineage.

Current privacy SQL regression32492 runs ALONE. After tiny pure RED you may author
source, but HOLD full tests/statics until root releases that resource window;
notify when source is ready. No database tests or broad conftest collection.
After release final gates are full --noconftest newunitmodule, Ruff/check-format
the two paths, strict mypy only new production module with dedicated cache
/private/tmp/tuntun-approval-history-normalization-mypy. Do not modify existing
dependencies or suppress baseline notes. Report exact commands/results/warnings,
hashes and all terminal handles; independent review/root acceptance required.

Workdir /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition
