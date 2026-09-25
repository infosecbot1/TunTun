# Task3C1 normalization independent review

Spec verdict: **SpecCompliant** for the bounded normalization component.
Quality verdict: **QualityApproved**. No Critical, Important or Minor findings.

## Scope and evidence

Read the complete task brief/report, formal plan's Frozen pure history boundary through Task4, and the complete two-new-file packet. Fresh read-only hash check confirms packet `6428562caab4ecbb30ccb25bd7f02738dd48b0c91f8e53534c30fb8c40bf8fbf`, source `5415806a160efa0564f08dc41114bf0656091033d57caa4f12ec036aab3dcf19`, and test `9825995b41ce03f9143ed71e043d77a06b870ede55a660c8312b7a52daaa78c8`. No HEAD comparison, source/test edits or test execution.

Named unchanged-source checks, rather than a broad inventory:

- `services/actions/proposals.py:213–300`: express persisted action scalar lengths/enums, optional actor/generation pairing, positive generation, deadline and executed-receipt relationships. The normalizer retains these without constructing or loading the encrypted draft.
- `services/actions/claims.py:54–115`: actual nine-field ActionExecutionClaim, provider grammar, six-state receipt/time shape and chronology. The implementation constructs this exact validator transiently; output remains primitive tuples.
- `services/actions/approval_evidence.py:73–89,283–289`: actual commitment key/MAC grammar and opaque payload envelope bound. Reuse validates envelope only and does not assert a valid signature.
- `contracts/memory.py:107–161` and `contracts/actions.py:826–837`: actual memory operation/positive underlying-version domain and receipt scalar contract. No receipt resource_type is invented. Memory draft-dependent and historical/cross-row validation is intentionally not reproduced here.
- Narrow memory writer scalar inspection confirms separate actor metadata and nullable decision columns are retained, not inferred as human authorization.

## Assessment

Source lines17–41 implement the requested aliases and frozen/slotted values only. Lines107–213 close all nine field sets, keeping exact UUID/datetime primitives, exact integers excluding bool, request version1, markers0/1, and unbounded positive generation/underlying-memory versions. No public DTO domain is changed.

Lines216–250 retain required action-local invariants and delegate claim/envelope validation to the real existing types. Other support chronology and cross-row history integrity remain subsequent verifier responsibilities, as explicitly required by this brief; their absence is not a component defect.

Lines253–293 enforce duplicate identities (including namespace/version/event kind), exact tuples at every layer, closed distinct field names, independent inclusive4096 candidate/support totals and8192 early total bound. Every supplied row is validated before return; no first-page subset succeeds. New row/field tuples prevent caller dictionary mutation. Exact immutable scalar values are retained without coercion. No arbitrary iterable is consumed, SQL performed, body loaded, current authorization accepted or decision fabricated.

Tests cover all nine closed schemas, typed/null/enumerated domains, primitive/tuple subclass rejection, action generation above the JS-safe boundary, all six real claim states and malformed state chronology, duplicate equal/conflicting identities, evidence namespace/kind distinction, opaque payload bounds, combined caps and fresh immutable output. The recorded empty-input NotImplementedError RED is behavioral, not import failure.

## Verification limits / later obligations

Author's final report records201 tests passing without warnings, two-file Ruff/format success and strict one-source success (inherited unused LocalAuthentication configuration note). These are author terminal evidence, not a duplicated reviewer run. Root's fresh pure gate remains separate acceptance evidence.

This review does not authenticate reconstructed data. Signed history verification, source selection/canonical storage parsing, format0 whole-page rejection, full signed request/event reconciliation, writers and eventual authenticated GET remain later components. No endpoint availability, complete Task3 or installed/live acceptance is claimed. Failed path-discovery probes for prepared/migration source locations produced no evidence and were not used to infer source facts; their schemas were checked against the exact adopted field contract in this component's formal plan.
