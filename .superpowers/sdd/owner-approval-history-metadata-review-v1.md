# Signed-history metadata correction — independent review v1

Spec verdict: **Spec Compliant**, conditional on pending final gates/root verification.
Quality verdict: **Quality Approved**, with the same verification condition.
No Critical, Important or Minor findings in this bounded eight-path correction.

## Review basis

Read the complete current brief including Root domain correction, current author report, and entire beforecopy-relative eight-path packet. Independently confirmed packet SHA256 `fec8806cbb605487bba6388d62b62253e300f1d3a5499f8bdfb631606facf3eb`. No HEAD-based comparison, source/test changes, imports, tests, SQL, formatter or live operation.

The prior design review's large-memory-version conclusion is explicitly superseded. Named primary check `packages/contracts/src/tuntun_contracts/base.py:43–55,94–103` confirms inherited rejection of unsafe integer input. This differs from the actual actor-generation dataclass domain. No shared contract was changed to accommodate an impossible fixture.

## Spec and implementation assessment

- `services/actions/approval_evidence.py:134–138,168–204`: mandatory request fields have no defaults. Raw sensitivity is an exact closed string, checked against the existing band mapping. Create requires no target version; replace/delete pass the existing exact-int1..2**53-1 validator. Actions require both fields None, preserving underlying requests versus action references/intentions. Existing action generation encoding/decoding has no diff.
- Decision `grant_consumed_at` is mandatory immediately after reviewed_at, uses the existing exact aware-UTC validator, cannot follow reviewed_at, and must equal it for accepted_action. Memory decision permits genuinely distinct ordered times. Exact time decoding includes the new name; exact dataclass field-set decoding continues to reject missing/extra payload members before any success. No compatibility default, inferred consumption time or production event writer was introduced.
- `services/actions/proposals.py:554–555` supplies explicit action None values. `adapters/sqlcipher/local_memory.py:345–346` captures the real draft expected_version and sensitivity.value. Named unchanged call-flow checks at proposals.py:389–455 and local_memory.py:225–296 confirm these helpers remain called by actual staging/retry under the existing caller transaction; original evidence/time handling and commit ownership were not rewritten.
- `adapters/sqlcipher/approval_evidence.py:30–34,157–162,198–199` selects expected_memory_version, checks raw operation/null/positive-int shape and compares exact version/raw sensitivity to authenticated metadata. Same-band personal→household drift no longer passes. Raw SQL positive-int normalization is not confused with safe-int authenticated producer facts: unsafe format1 values cannot match a valid signed request. Legacy0 handling remains unchanged apart from the required source shape check.
- The exact pure-source diff contains no change to commit_memory_draft or actor-generation serialization. Thus valid draft commitment bytes are preserved; unsafe forged drafts remain rejected by the existing actual model revalidation. Whole request bytes intentionally change due to new mandatory signed members, under the explicitly unreleased baseline.
- `adapters/sqlcipher/owner_approval_history.py:139–140,221–227` adds only the missing action commitment key/MAC scalars. Exact bytes and32-byte length plus existing CommitmentValue validate envelope shape, not signature authenticity. No parameter body, new authority, SQL, verifier success placeholder, bound relaxation or other source schema is added.

## Test quality and preservation

Actual producer regression at `tests/integration/storage/test_owner_approval_evidence_producers.py:309–352` stages valid create/replace/delete requests (with actual replacement/deletion targets), changes only retained raw sensitivity or target version inside the real caller UoW, and requires repository rejection. Explicit finally rollback and existing factory fixture cleanup are retained. The recorded three DID NOT RAISE failures before correction followed by three passing cases provide meaningful behavioral RED/GREEN; initial impossible large-version fixture failures are correctly disclosed separately.

Pure tests cover all five raw bands, action null requirements, create/replace/delete shape, actual safe target boundaries, genuine contract and forged-model rejection above the boundary, malformed authenticated target wire values, mandatory new members and separate/equal consumption-time semantics. Safe-version full-draft commitments are compared with the existing full dump commitment, and the original draft is checked unchanged. Prior actor-generation, crypto-ordering and exact-payload tests remain present.

Normalizer tests update valid action fixtures and reject wrong key types/grammar, short/long/nonbytes MACs and omitted fields. Existing generic exact-field, duplicate, immutable, real-claim and4096+4096 tests are preserved. Production serialization witness excludes private draft fields; no GET-body permission was introduced.

## Verification status and limits

Author final pure gate14555/d5b485:383 passed/no warnings. Author strict32107/36020a:five source files pass, inherited LocalAuthentication configuration note; scoped Ruff/format73b9ac pass. At inspected report checkpoint, author SQL28104 remained running. Root final gates, revised-source Task4B compatibility and preservation verification remain acceptance prerequisites; this review does not infer their completion.

This approves only the requested metadata correction. Event writers, full historical verification, retained support-association limitations, direct nonchild provenance, selector completeness and authenticated approval GET remain separate work. No complete endpoint, Phase1, installed or live acceptance is claimed.
