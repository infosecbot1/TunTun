# Projection correction — bounded preflight

**Scope verdict: Approved; no concrete specification/fidelity blocker identified.**
This is not review/acceptance of the author's changing four files. Final review
must use their frozen before-relative packet and terminal evidence.

Read complete corrective brief and projection review-v1; checked preserved C2
and projection beforecopies rather than treating live edits as final. Named
unchanged checks: frozen evidence domain/real commitment service, actual producer
commit_memory_draft call sites and finite action mapping. No imports/tests/SQL.

## Source-grounded conclusions

1. CommitmentValue at evidence.py:73–89 validates exact algorithm, bounded canonical
   key syntax and canonical32-byte base64, but deliberately cannot know a configured
   key. Actual ApprovalEvidenceCommitments._open at518–557 authenticates the complete
   outer envelope and decodes/revalidates nested metadata; it does not independently
   recompute nested draft MACs. Thus a real signed request with a well-shaped unknown
   nested key is a genuine regression input, unlike an unsupported algorithm which
   the existing signer/domain rejects during setup.
2. Preserved C2 beforecopy: both full verify352–355 and authenticated selection394–397
   call _authenticate503+, whose request loop537–544 opens every request. Inserting
   the configured nested-key requirement immediately after opening there covers
   standalone memory, standalone intention and paired requests, before support IDs
   escape. An equality check only in _candidate_relationships697–720 would miss the
   standalone cohorts. Require both entry points in tests as the brief specifies.
3. Domain commit_memory_draft568–578 commits the canonical full draft under the fixed
   owner.approval.memory-draft.identity.v1 purpose using the same service/key as
   outer evidence. Real producers call it at proposals.py:500 and local_memory.py:344.
   PrivateCommitmentService runtime.py:137–143 exposes configured key_id legitimately;
   no private-root extraction, new key API or body lookup is needed. Comparing to
   keys.request_decision_material.key_id is consistent with the actual producer.
4. The brief correctly narrows original review's “purpose-aware” language: no purpose
   tag/preimage is carried in CommitmentValue. Known-key + constant-time equality
   after authenticated outer opening proves the adopted metadata relationship,
   not independent correctness of an arbitrary private-draft preimage or purpose.
   Accepted producer commitment remains that premise; keep this qualification.
5. Event request_commitment equality in preserved C2:556/565 and intended-stage
   equality720 can use the same small complete algorithm/key/compare_digest helper.
   Projection remains keyless and independently revalidates exact request values;
   its helper can compare them but must not claim configured-key authentication.
   Delegating spies must distinguish linkage calls from outer-envelope MAC checks.
6. I2's accepted/elapsed support positives must still pass real C2 first, with unequal
   lifetimes and underlying state explicitly asserted. They are synthetic signed
   histories, not proof a semantic writer can produce every chosen combination.
   M1 parity can inspect frozen _APPROVAL_KINDS at proposals.py:43–96 in tests only;
   no current-policy import belongs in historical projection production.

## Integration limits

Selectors and their fixtures stay unchanged. Their memory request fixtures use
actual staging and the real commit_memory_draft helper; signed capacity clones
preserve original nested commitments, not unknown keys. The correction therefore
does not require changing selector mappings or weakening fixtures. Prior82 SQL
passes cover C2 baseline781ddfaa only; root's fresh SQL must cover corrected bytes.
Any newly exposed fixture mismatch must be diagnosed, not silently rewritten as
accepted history. Author freeze + exact packet + both verification/selection tests
and root final integration remain required before a final Spec/Quality verdict.
