# Approval evidence pure component — independent review v1

## Spec Compliance

**Needs fixes.** The canonical envelope, cryptographic separation, full-memory-
draft commitment and rule digest are substantially aligned with the frozen Task2A
brief. Three exact-model invariants are not enforced, however: validated facts can
claim an assurance the real validator could not have produced; decision cause is
not bound to request namespace; and underlying replace/delete evidence can omit
the existing target-memory identifier.

I read the complete Task2A brief, complete author report, complete supplied
new-file diff, and both frozen source/test files. Inspection outside that packet
was limited to the actual `proposal_assurance`, `ActionValidator`,
`PrivateCommitmentService`, canonical input normalization, and
`MemoryProposalDraft` definitions needed for the named risk checks. No source,
test, schema, Git, dependency, network, database or live-system mutation was made.

## Strengths

- `apps/core/src/tuntun_core/services/actions/approval_evidence.py:420-463`
  authenticates before decoding, recomputes with the current exact commitment
  service, compares the canonical MAC with `hmac.compare_digest`, rejects duplicate
  keys through `object_pairs_hook`, applies closed field sets, and requires exact
  canonical re-encoding. The public error does not echo payload or secret material.
- `approval_evidence.py:416-431,483-493` uses four distinct purpose strings for
  request, decision, closure and memory-draft commitments. The existing commitment
  primitive derives a purpose-specific key and frames purpose and payload length;
  no private root is extracted by this component.
- `approval_evidence.py:483-493` commits the complete validated
  `MemoryProposalDraft.model_dump(mode="json")` under the exact frozen format and
  proposal version. Recursive reconstruction/type comparison prevents a copied
  Pydantic tree from smuggling normalized scalar subclasses. Only the bounded
  commitment enters request evidence.
- `approval_evidence.py:286-311` hashes every declared `ActionRule` field and
  explicitly sorts profile-class strings, so frozenset iteration cannot alter the
  digest. It performs no registry reread or risk inference.
- Request envelopes contain explicit nulls and canonical lowercase UUID/UTC
  representations; bool-as-int, non-UTC event/request times, noncanonical JSON,
  oversized payloads, unknown record kinds, wrong keys/purposes and altered MACs
  are rejected by implementation and exercised by the supplied tests.
- The module remains pure: no repository, SQL, staging, composition, endpoint,
  public DTO, mutation authority or legacy-verification adapter was introduced.

## Findings

### Critical

None found.

### Important

#### I1 — `ValidatedApprovalFacts` accepts assurance facts the actual validator cannot emit

Paths/lines:

- `apps/core/src/tuntun_core/services/actions/approval_evidence.py:314-338`
- `tests/unit/actions/test_approval_evidence.py:483-524`
- Actual rule: `apps/core/src/tuntun_core/services/actions/assurance.py:17-31`
- Actual caller: `apps/core/src/tuntun_core/services/actions/validator.py:74-78`

The wrapper checks model reconstruction, digest, action name, schema version and
policy version, but never relates `validated.required_assurance` to the immutable
rule and validated draft. The test fixture makes this more permissive than the
real source: it labels a `timer.create` proposal `passkey_verified` while its rule
is `confirmed`, then treats that arbitrary stronger value as valid. In production,
`ActionValidator` always assigns exactly `proposal_assurance(rule, draft)`: normally
the configured assurance, with one closed stronger floor only for the three child
memory decision actions carrying child-decision evidence.

A focused read-only construction probe passed `guest` with a `confirmed` timer
rule and printed `guest confirmed`; no exception was raised. Thus weaker values,
unrelated stronger values, and a false stronger-floor claim can all be frozen and
later signed as “validated” facts. This violates the brief's actual validated-result
requirement and its instruction to allow the existing stronger floor without
introducing a weaker/different policy rule.

Require exact equality with the existing `proposal_assurance(rule,
validated.draft)` result (or an equivalent closed check using that established
logic), and test the configured case, the real child-memory floor, a weaker value,
and an unrelated stronger value. Do not invent ordinal assurance semantics or a
new registry read.

#### I2 — decision cause is not bound to the request namespace

Path/lines: `apps/core/src/tuntun_core/services/actions/approval_evidence.py:225-248`.

`ApprovalDecisionEvidence.__post_init__` validates the two literals independently.
It accepts `cause="accepted_action"` for a `memory` key and
`cause="memory_decision"` for an `action` key. A focused constructor probe admitted
both combinations. This relationship needs no owning-request lookup: both the
namespace and cause are present in the standalone signed event, and the brief
requires invalid namespace combinations and contradictory descriptive facts to
fail closed. Leaving it open allows a canonical, authenticated event to describe
the wrong producer class even when Task2B correctly verifies the owning key and
commitment.

Enforce `accepted_action` with the action namespace and `memory_decision` with the
memory namespace, with paired constructor/opening tests. This does not add an
event chronology or source lookup.

#### I3 — underlying memory replace/delete evidence permits an absent target resource

Path/lines: `apps/core/src/tuntun_core/services/actions/approval_evidence.py:162-183`.

The memory namespace branch restricts actions to create/replace/delete but does
not bind the optional `resource_id` to that operation. A focused constructor probe
accepted `action="memory.replace", resource_id=None`; delete behaves the same.
The frozen source contract says this field is the actual
`MemoryProposalDraft.target_memory_id`. The real draft model requires it for
replace/delete and forbids it for create, so the evidence type currently admits a
descriptive absence no validated underlying draft can produce.

Require create to have no resource ID and replace/delete to have one. Exercise all
three positive shapes and both contradictory directions. The request's self-key
continues to identify the proposal; this correction does not conflate it with the
target memory.

### Minor

#### M1 — commitment key IDs use a looser canonical pattern than the production key material

Paths/lines:

- `apps/core/src/tuntun_core/services/actions/approval_evidence.py:77-88`
- Production bound: `apps/core/src/tuntun_core/services/identity/runtime.py:42,155-158`

`CommitmentValue` allows `[A-Za-z0-9_.:-]` in the first position, while the exact
production material requires the first character to be alphanumeric. A focused
probe successfully constructed a canonical-looking commitment with `.bad-key`.
Envelope opening still requires the current real key and therefore prevents this
from bypassing outer-envelope integrity, but malformed nested parameter/draft
commitment identifiers can be signed into otherwise valid evidence. Reuse the
production-compatible first-character constraint and add leading punctuation
cases; no key rotation or historical-key behavior is needed here.

## Quality verdict

**Needs fixes.** The implementation is compact, readable and deliberately closed,
and the authenticated canonical-decoding path is well structured. The three
Important findings undermine the stated purpose of the frozen types as exact
validated source facts, rather than the cryptographic primitive itself. M1 is a
small canonical-bound mismatch.

The author reports 96 passing unit cases, clean Ruff/format, and strict mypy with
one unused `LocalAuthentication` configuration note. Every reported pytest run
also carries the inherited LangGraph `allowed_objects` pending-deprecation warning.
Those are reported results, not independently rerun claims. Per review instruction,
I did not rerun the suite; only two focused read-only constructor probes were used
to confirm the findings. They exited zero and printed:

```text
guest confirmed .bad-key
accepted_action
action
memory.replace
```

## Cannot verify / component boundary

- This component has no repository or called producer. The review does not verify
  SQL constraints, marker/evidence atomicity, immutable event slots, idempotent
  retries, rollback, producer mappings, current-rule capture, or composition.
- It does not verify cross-event owning-request household/key/commitment/chronology,
  intended-stage collapse, reference resolution, reader reduction, cursor/token
  integrity, HTTP installation, authentication or endpoint availability. Those
  remain Task2B/Task2C/later integration responsibilities.
- A valid pure envelope is authenticated metadata only; it confers no mutation
  authority and is not evidence that any staging or decision path called it.

## Assessment

- **Spec compliance:** Needs fixes.
- **Task quality:** Needs fixes.
- **Scope qualification:** No SQL, staging, producer, projection or endpoint
  acceptance is expected or claimed for Task2A.
