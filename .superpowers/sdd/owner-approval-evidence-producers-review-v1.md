# Approval request producers — independent review v1

## Verdict

- **Spec: Compliant.** The Task2C packet installs mandatory service-owned request
  evidence dependencies, calls them in the existing caller-owned transactions,
  transfers primitive SQL snapshots across async worker boundaries, and preserves
  original authenticated evidence on retries without backfill.
- **Quality: Approved with an external gate qualification.** No Critical,
  Important or Minor finding was identified in the eleven reviewed paths. The
  required covering command is not globally green because the unchanged
  dependency-direction test still detects two pre-existing adapter imports. That
  is a real whole-increment blocker, but packet inspection confirms this change
  does not add a service-to-adapter dependency or suppress the detector.
- This verdict covers request production only. It does not accept decision or
  closure writers, invalidation hooks, the read projection, resolver, endpoint or
  installed composition.

## Findings

### Critical

None.

### Important

None.

### Minor

None.

## Spec evidence

- `apps/core/src/tuntun_core/services/actions/approval_evidence_port.py:1-26`
  defines the exact service-layer protocol. Both producer constructors require
  that port and the pure `ApprovalEvidenceCommitments`; neither has an optional
  successful/no-op default or imports the SQL adapter.
- `apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py:59-98`
  loads only primitive parent dictionaries and `(bytes, str, str)` sealed tuples.
  The async integrity path at `:229-233` performs its one `run_sync` first and
  authenticates/reconstructs outside the worker through `_checked`; no evidence
  dataclass is returned by a worker callback.
- Repository checks at `approval_evidence.py:100-222` require exact parent/key/
  household/version, canonical UUID/time/scalar metadata, a closed marker, and
  marker/evidence coherence. Format 1 requires one current-key authenticated
  request and exact retained parent agreement. Format 0 is accepted only with no
  evidence and returns `None`; evidence-with-zero, missing format-1 evidence,
  malformed MAC and source disagreement fail closed.
- `approval_evidence.py:235-269` verifies the newly inserted parent before signing,
  inserts the sealed request, then changes marker 0 to 1 in the same supplied
  transaction. It owns no factory, commit or rollback. Identical format-1 retries
  are verified and returned without a write; conflicting signed values fail.
- `apps/core/src/tuntun_core/services/actions/validator.py:35-86` moves the existing
  validation algorithm behind `validate_with_approval_facts`, retains one
  `ActionRegistry.get`, and returns the exact frozen selected rule/digest together
  with the established `proposal_assurance` result. Existing `validate` delegates
  and returns only `.validated` as specified.
- `apps/core/src/tuntun_core/services/actions/proposals.py:388-449` preserves
  provenance, source, current-subject generation, captured clock and expiry checks.
  New requests are written only after the actual parent insert and before audit/
  return in the same UoW. The existing branch calls the read-only integrity method,
  never `put`, and reconstructs expected evidence using the original authenticated
  risk and policy digest rather than the current registry facts.
- The closed action mapping at `proposals.py:43-96` exactly covers the current
  Phase-1 proposal set and raises at import if the registry partition changes.
  `_approval_request` at `:451-556` separates actor from target using the five
  actual subject-bearing draft classes, keeps resource identity separate, encodes
  all memory reference/intended-stage forms, and signs the full nested memory draft
  only after exact household/subject scope agreement. Unknown sensitivity/storage
  facts remain unavailable.
- `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:217-303` keeps the
  existing draft/context/child-authority checks. The new-row path writes parent,
  optional child authority, evidence and marker within the original single
  `stage_in_tx` callback. The expired no-insert branch remains before those writes.
  Its retry path uses stored creation time and read-only verification; marker-0
  legacy rows are returned without signing.
- `local_memory.py:305-345` maps the exact underlying memory source: self-keyed
  proposal, actor/target, source IDs and times, operation and target resource,
  closed sensitivity band, unavailable risk/storage, count one and full-draft
  commitment. It does not claim action assurance or policy facts.
- `apps/core/src/tuntun_core/bootstrap/action_memory.py:563-628,671-680` creates one
  pure signer and one SQL repository from the exact existing
  `keys.action_parameters` service, injects both mandatory dependencies into both
  producers, and retains the same factory and transaction owners. No new auth
  service, key extraction or container mutation appears.

## Test and quality evidence

The new integration packet exercises all five display kinds, actor/target
separation, actorless and nullable-resource actions, all memory source operations,
all reference links and intended-stage agreement, actual high generation, exact
signer/factory composition, immutable retries, legacy no-backfill, contradictory
markers, bad MAC/source mismatch, poison insert/marker rollback, caller rollback,
cancellation after a real write, child-authority atomicity, one rule lookup and the
real child assurance floor. The async worker witness observes a primitive snapshot
and confirms opening on the caller thread.

Author evidence reports the final producer module at **48 passed**, the corrected
compatibility group at **112 passed / one inherited warning**, clean Ruff/format
for all eleven paths, and strict mypy success for six production modules. The
larger required gate reported **287 passed / 1 failed** solely at the unchanged
dependency-direction detector. Root independently reproduced the same two
pre-existing offenders; no allowlist or suppression was introduced.

Per instruction I did not run or import tests while the separate dependency
repair may edit shared container code. I read the complete 2,746-line exact
beforecopy-relative packet to EOF. Concrete unchanged-source checks were limited
to two named risks:

1. `packages/contracts/.../actions.py` confirms the subject-bearing proposal
   drafts are exactly Memory, Profile, Consent, Identity and Search, matching the
   closed target extraction rather than omitting another typed target.
2. `services/actions/provider_registry.py` confirms the compared Phase-1 proposal
   partition is the actual authoritative set. The runtime equality guard therefore
   detects future mapping drift.

No other source, test, schema or live state was mutated or executed. The frozen
manifest hashes are those recorded in the author report and root-verified review
packet.

## Cannot verify / component boundary

- Task3 must implement and prove decision/closure event insertion, first-event
  immutability, owning-request commitment checks and exact invalidation hooks.
- Later readers must verify cross-event chronology and expose no private proposal
  body. This producer component does not provide a GET or historical backfill.
- Task4B resolver/current guardian admission, Task5 reduction, Task6 endpoint/
  cursor/token behavior and installed HTTP composition are outside this packet.
- The reported inherited dependency-direction failure prevents whole-increment
  green status until separately resolved and rerun. This review does not waive it.
- Synthetic SQLCipher integration proves local transaction behavior, not a real
  deployed database, provider, native device or release environment.

## Assessment

- **Spec compliance:** Approved.
- **Task quality:** Approved, with the inherited required-gate blocker explicitly
  retained.
- **Reviewed component:** Called request producers and storage only.
