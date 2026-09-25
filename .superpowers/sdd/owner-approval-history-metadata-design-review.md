# Internal history metadata correction — bounded design review

Verdict: **Approved as a bounded internal design; no concrete blocker found.** This is not source acceptance, full verifier approval or support-association acceptance.

Read the entire correction brief and design's Internal metadata completeness correction section. Inspected only named producer, envelope/codec, repository and scalar-source contracts; no imports, execution, tests, SQL or source edits.

## Three gaps and proposed closure

1. **Exact underlying-memory source equality.** Actual `adapters/sqlcipher/local_memory.py:308–345` builds request evidence from the real draft, but currently retains only a sensitivity band and full-draft commitment. `adapters/sqlcipher/approval_evidence.py:30–34,186–204` omits expected_memory_version and collapses household/personal to moderate. Mandatory raw sensitivity and target version from the same draft, then exact parent-column matching, close these demonstrable equalities without reading private content. Action producers must explicitly supply None, preserving distinct action reference/intention versus underlying-memory semantics. No new target or authority is inferred.

2. **Original grant time versus memory transition time.** `contracts/policy.py:125–138` already supplies AuthContext.consumed_at. `adapters/sqlcipher/child_memory_decisions.py:184–194` independently samples current time and validates the real consumed grant, so transition and consumption are not interchangeable. Mandatory signed grant_consumed_at preserves both facts and permits exact retained-grant comparison after deciding-action support is gone. Accepted-action equality and memory <= ordering are coherent with the adopted first-acceptance contract. Future writers must use actual verified AuthContext; this correction correctly introduces no pretend writer. Exact constructor search found only the unit decision constructor, matching the stated update scope.

3. **Action commitment snapshot omission.** Existing request repository already selects and checks parameter_commitment_key_id/HMAC (`adapters/sqlcipher/approval_evidence.py:24–29,138–145,180–183`), while C1 action normalization omits them. Adding exact string/32-byte scalar fields and reusing CommitmentValue envelope validation exposes the same existing comparison to the future pure verifier; it does not disclose parameters or claim MAC validity merely from normalization.

## Integer/call compatibility

Existing `services/actions/approval_evidence.py:372–434` has a named actor-generation canonical extension. Extending only that named field set to memory_target_version retains exact positive integers without imposing a JS-safe cap. Canonical re-encoding must continue to reject unsafe numeric wire values and alternate strings; explicit malformed-form tests in the brief are appropriate.

Existing commit_memory_draft at511–521 validates/reconstructs the actual full draft, dumps JSON and commits all fields. Applying the specified expected_version-only transform to a dumped COPY preserves safe-version bytes, retains all other HMAC inputs and supports large source versions. It must remain after existing exact-model validation; do not replace that validation with serialization. Existing payload8192 and SQL representability bounds are not promises that arbitrarily huge integer values fit storage; no new numeric domain cap is introduced.

Exact request constructor search found the two specified production producers (`services/actions/proposals.py:522`, `adapters/sqlcipher/local_memory.py:308`) and unit helper (`tests/unit/actions/test_approval_evidence.py:65`). Those are within the manifest. Dataclass required-field changes and exact decoder field closure intentionally reject older synthetic signed payloads rather than defaulting new facts. This is coherent only under the explicitly stated undeployed/unreleased evidence baseline; it is not a migration strategy for installed records.

## Scope and remaining obligations

All additions are existing metadata or existing commitments; no content/body disclosure, public field, mutation authority, signer purpose/key, retention dependency or schema change is proposed. Three concrete information gaps are addressed, but future producer/verifier tests must demonstrate actual values and exact comparisons; this design review does not certify implementation bytes.

The separate retained-support association note remains OPEN, including enrollment create's missing authenticated generated result ID and prepared/provider/idempotency comparison limits. Direct nonchild decision provenance, event writers, signature/closure reconciliation and final selector completeness remain later work. The correction must not imply that normalization authenticates rows or that these remaining obligations are resolved.
