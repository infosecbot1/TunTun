# Signed history metadata completeness — exact correction task

SOURCE RELEASED to owner_privacy_read_spec_plan. Task4B v2 review is Approved;
root171full and corrected27module/statics terminalpass, no live shared graph gate.
Eight exact beforecopies and manifest freshly verified f171e4; preserve them.
Read the design's Internal metadata completeness
correction and this entire brief. User delegates small internal design corrections;
no mutation authority, public DTO, retention, key or installed schema change.

## Exact eight-path ownership

1. apps/core/src/tuntun_core/services/actions/approval_evidence.py
2. apps/core/src/tuntun_core/services/actions/proposals.py
3. apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
4. apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py
5. apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py
6. tests/unit/actions/test_approval_evidence.py
7. tests/integration/storage/test_owner_approval_evidence_producers.py
8. tests/unit/api/test_owner_approval_history_snapshot.py

Root preserved exact8current files under
.superpowers/sdd/owner-approval-history-metadata-before/<path>.
No other source/test/plan edits, event writer/verifier placeholder/GET/composition.
apply_patch, existing dependencies/private synthetic SQLCipher only. No Git writes,
installs/downloads/network/listeners/browser/credentials/realDB/Keychain/native/
providers/VPN/Reachy/process discovery. Workdir is live-cloud-production-composition.

## Concrete model and actual producer changes

Add mandatory fields after ApprovalRequestEvidence.memory_draft_commitment:
```python
memory_target_version: int | None
memory_source_sensitivity: Literal[
    "public", "household", "personal", "sensitive", "restricted"
] | None
```
Actions require both None; proposals' real producer passes None explicitly.
Underlying memory's real producer passes:
```python
memory_target_version=draft.expected_version,
memory_source_sensitivity=draft.sensitivity.value,
```
Memory create requires targetversionNone; replace/delete requires an exact integer
in1..2**53-1, never bool. This is the EXISTING effective MemoryProposalDraft domain:
ContractModel's before-validator rejects unsafe integers before field ge1 is run.
Root source-verified packages/contracts/base.py43-55,94-103 and memory.py107-161
(1b1a4b). It is not the unbounded dataclass actor-generation domain. Raw SQL
normalization retains its separate positive-int grammar; it does not authenticate
or widen the actual producer contract. Exact raw sensitivity must agree
with existing band mapping. Both are required canonical payload members, not
optional compatibility defaults. Repository _MEMORY_COLUMNS includes
expected_memory_version, parent checking closes operation/nullability/positive-int
shape, and _match compares exact raw sensitivity and target version to signed facts.
Keep all previous source/evidence/legacy0/retry/rollback behavior.

Keep actor_authority_generation's existing named decimal-string extension EXACTLY
unchanged. New memory_target_version is a safe JSON integer only; reuse existing
_integer(value,1) after required None-shape checks. No decimal-string form or new
codec branch for this field. Reject unsafe numbers, strings, floats, bool and
nonexact ints. Restore/retain commit_memory_draft's accepted implementation byte-
for-byte: its actual model revalidation already rejects forged unsafe expected
versions, and the proposed post-validation large-version transform was unreachable.
Do not modify the shared contracts, bypass validation or add dead serialization
code to satisfy an invalid fixture. Whole request bytes change with new required
metadata; full-draft commitment bytes remain unchanged on every valid source draft.

Add mandatory ApprovalDecisionEvidence.grant_consumed_at: datetime immediately
after reviewed_at. Update its only existing test constructor explicitly. Both
timestamps exact awareUTC, grant_consumed_at<=reviewed_at; accepted_action equality,
memory_decision may differ. Add grant_consumed_at to exact time decoder.
No production decision writer exists yet; do not fabricate one in this correction.

Normalizer action field set adds parameter_commitment_key_id exactstr and
parameter_commitment_hmac exactbytes length32. In action _source_shape reuse real
CommitmentValue with canonical base64 pair validation, not signature verification.
Only valid action test fixtures gain well-shaped synthetic pair. Other nine-table
schemas, fresh immutable output, actual claims,4096+4096 bounds remain unchanged.

## Tests-first implementation steps

- [ ] Before production changes, add actual producer regressions. Stage real
  underlying memory through existing production fixture, change only source raw
  sensitivity personal->household in actual caller UoW, and expect
  require_existing_request_in_uow to raise. Both map to moderate, so current
  repository wrongly accepts: observe that behavioral RED. Add replace/delete
  target-version change using real valid target. Roll back and close factories;
  no constraint bypass, fake signature or fixture/import failure counted RED.
- [ ] Record expected RED terminal output, then implement exact8path correction.
- [ ] Pure tests: mandatory fields in authenticated roundtrip; action None;
  create/replace/delete target-version shape; all5raw sensitivities and band
  agreement; actual target-version boundaries1 and2**53-1, rejection at2**53 and
  above in both evidence and genuine contract construction/revalidation; previous
  generation behavior; malformed scalar/numeric grammar; missing/extra payload
  fields; MAC-before-parse/wrongkey/wrongpurpose; memory transition time distinct
  from original grant time and action equality. No old signed payload default.
- [ ] Producer tests assert actual captured target version/raw sensitivity,
  absence of private body in metadata, retry original bytes/time, same-transaction
  rollback/cancellation. Deliberate same-band/raw-version drift must reject.
- [ ] Normalizer tests reject missing/extra/wrong key/MAC shapes, accept a real
  exact32byte pair, preserve original201case coverage and all non-action fields.
- [ ] Focused GREEN; notify source freeze, then final gates/statics below.

## Final gates and report

One heavy SQL lane, only after shared graph freeze:
```sh
.venv/bin/pytest --noconftest tests/unit/actions/test_approval_evidence.py tests/unit/api/test_owner_approval_history_snapshot.py -q --tb=short
.venv/bin/pytest tests/integration/storage/test_owner_approval_evidence_producers.py tests/integration/actions/test_action_repository.py tests/integration/actions/test_external_execution.py tests/integration/memory/test_sql_memory.py tests/integration/memory/test_child_memory_proposal_authority.py tests/unit/providers/test_proposal_staging.py tests/security/test_action_proposal_boundary.py tests/security/test_action_proposal_crypto.py -q --tb=short
```
Ruff/check-format exact8files; strict mypy exact5production using dedicated cache
/private/tmp/tuntun-approval-history-metadata-mypy. Report inherited notes honestly.
No dependency edits or test/authority weakening for unrelated failures. Root also
requires final Task4B compatibility on revised shared source.

Write .superpowers/sdd/owner-approval-history-metadata-correction-report.md:
exact RED/GREEN/final commands/results/warnings, all terminal/live handles,
before/final hashes and self-review. Root generates before-relative review packet,
independent spec/quality review and fresh validation before revised-byte acceptance.
Earlier pure/producer/C1 manifests are baseline, not acceptance of revised bytes.
No complete Task3/approval endpoint/install/home claim. Retained support-association
questions and direct nonchild provenance remain open, not silently weakened.

## Root domain correction during TDD

Author initial pure gate82653->c24b47 had377passes/4fixtureerrors: large target-
version drafts fail actual ContractModel validation before the method under test.
These were not production regressions or behavioral RED. Root inspected the real
base validator1b1a4b and corrected the plan above. The real source-drift RED/GREEN
is unaffected (three actual SQL cases). Prior bounded design review's large-version
claim is superseded by this explicit effective-domain evidence. Preserve original
actor-generation widening (dataclass/source domain), which is a different field.
