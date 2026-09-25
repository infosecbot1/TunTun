# Owner approval Task5 selector feasibility

## Conclusion

The current Task5 interface is not sufficient to implement the promised complete
snapshot under all of its other constraints.

`load_approval_history_data(tx, household_id, observed_at)` has neither signing
keys nor a verified association input, yet it is expected to return the complete
candidate, evidence, and support graph in one primitive snapshot. Some exact
support selectors are available only after authenticating the request/decision
payload: the original accepted grant, an external claim/receipt reference, the
enrollment-create grant, and the enrollment-cancel target. Selecting support only
from mutable retained source columns can omit the signed reference precisely when
the two disagree, which is a conflict the verifier is required to see.

This cannot be repaired truthfully by parsing unauthenticated payload bytes for
locator values, loading all household support, using inner joins, or applying a
limit and silently omitting rows. A small interface adjudication is required
before Task5 source can satisfy the formal contract.

## Frozen contract tension

The frozen boundary says the reader receives primitive output from one authorized
`run_sync`, then reconstructs and verifies outside the worker while the same UoW
remains owned (`owner-approval-read-plan-draft.md:687-694`). Task5 fixes the
selector signature without keys or selection inputs at lines 818-832. At the same
time it requires:

- 4,096 candidate and 4,096 total-support limits with `limit + 1` completeness
  proof (`owner-approval-read-plan-draft.md:721-729`);
- rejection rather than omission for conflicting cross-household associations and
  dangling source/evidence joins (`owner-approval-read-plan-draft.md:843-848`);
- reconciliation of every present support row against authenticated signed IDs
  (`owner-approval-read-plan-draft.md:728-729`).

Those conditions cannot all hold in a keyless single selection pass because the
support association set is not fully represented in clear indexed source columns.

## What the actual schema can select before authentication

### Candidate sources and evidence

Action proposals have household, actor, action/resource scope, source receipt,
status, and execution receipt columns, but private draft columns occupy the same
table and must be excluded explicitly (`0004_authentication.py:158-190`). Memory
proposals have household, actor, target, operation, memory reference, status and
decision grant columns; their content and claim JSON are private/body fields and
must likewise be omitted (`0005_memory.py:98-123`).

Request evidence is FK-linked to its exact action request ID or memory
`(request_id, version)`, and event evidence is FK-linked to request evidence
(`0022_owner_approval_evidence.py:29-87`). Thus a household-scoped candidate query
can safely return the candidate scalar columns plus opaque bounded payload/key/MAC
rows. It must use separate/outer selection semantics so missing evidence is not
hidden. The evidence tables authenticate their payloads cryptographically; the
clear `request_id`, version, and record kind columns alone do not authenticate the
association facts inside the payload.

### Proposal-associated action support

The following support can be selected without event decoding by proposal ID:

- at most one prepared mutation, because `prepared_mutations.proposal_id` is
  unique (`0008_prepared_mutations.py:105-110`);
- at most one claim, because `action_execution_claims.proposal_id` is unique
  (`0004_authentication.py:287-340`);
- at most one receipt, because `action_receipts.proposal_id` is unique
  (`0004_authentication.py:246-284`).

Those proposal-based rows must be selected regardless of whether their internal
claim/grant/receipt IDs agree. Exact referenced IDs from the action source,
prepared row, and claim can be unioned into later receipt/grant queries. This
finds ordinary retained conflicts without N+1 queries.

It is not complete for signed-reference disagreement. If a signed decision names
grant/claim/receipt X while every mutable retained link now names Y, selecting only
Y omits X. The verifier cannot distinguish “X was purged” from “X exists but the
selector never loaded it.” The authenticated event payload is the only input that
can add X to the bounded selection set.

### Grants

`authentication_grants` contains ID, household, subject and consumed time
(`0004_authentication.py:105-144`). A selector can load grants referenced by the
source/prepared/claim rows, but the original accepted grant in signed decision
evidence may disagree with all of them. Loading all grants in the household is not
an equivalent completeness proof: unrelated authentication activity can exceed
the 4,096 support cap, and prefiltering household/actor would hide a referenced
foreign-scope conflict.

### Enrollments

`enrollment_sessions` stores the generated enrollment ID, target subject and
`auth_receipt_id`, but no household and no uniqueness/FK on `auth_receipt_id`
(`0002_profiles_consent_enrollment.py:224-247`). Household must be derived through
the subject relation without an inner household filter that hides a wrong or
dangling subject association.

For enrollment create, the only precise query is “all enrollments whose
`auth_receipt_id` equals the authenticated accepted grant.” For enrollment cancel,
the precise query uses the authenticated request resource ID as the enrollment
ID. Both selector keys come from signed evidence, not from an independent clear
candidate relation. Loading all enrollments for the target or household is neither
complete nor conflict-specific: multiple legitimate enrollment workflows exist,
and unrelated rows can exhaust the support bound.

There remains a narrower data-model limit already identified in
`owner-approval-history-support-associations.md:30-32`: the signed create result
does not contain the newly generated enrollment ID. If an enrollment row is
detached by changing its grant association, current retained data cannot prove
which detached row was the result while also permitting independently purged
support. Task5 must not claim detection of that case.

## Required normalized-row correction independent of selection strategy

The frozen prepared row transfer currently lists ID, proposal, grant, claim,
receipt, state, admin session and times (`owner-approval-read-plan-draft.md:707-708`).
It omits two clear columns needed for the already-required retained-source checks:

- `provider_name`, required to verify external claim/provider pairing and the
  prepared-state nullable shape;
- `idempotency_key`, required to compare the prepared mutation to the signed
  request without incorrectly equating action `session_id` to `admin_session_id`.

Both columns exist in `prepared_mutations` (`0008_prepared_mutations.py:31,54`).
Whichever selector alternative is adopted, the exact prepared `HistoryFields`
schema must add nullable `provider_name` and exact `idempotency_key`. This is a
primitive transfer correction, not a new authority fact.

## Realizable alternative A: two-stage primitive selection in the same UoW

This preserves key use outside the SQL worker and avoids unauthenticated payload
decoding, but changes “one `run_sync` / one selector call” to two bounded selection
stages while the same owned transaction remains open.

Required interface shape (names illustrative; root must adjudicate exact names):

```python
type ApprovalEvidenceData = tuple[
    UUID, datetime, tuple[tuple[str, HistoryFields], ...]
]

type ApprovalSupportSelectionData = tuple[
    tuple[UUID, ...],  # candidate proposal/request IDs
    tuple[UUID, ...],  # exact authenticated grant IDs
    tuple[UUID, ...],  # exact authenticated claim IDs
    tuple[UUID, ...],  # exact authenticated receipt IDs
    tuple[UUID, ...],  # exact enrollment cancel targets
    tuple[UUID, ...],  # authenticated enrollment-create grant IDs
]

def load_approval_evidence_data(
    tx: UnitOfWorkProtocol, household_id: UUID, observed_at: datetime
) -> ApprovalEvidenceData: ...

def verified_approval_support_selection(
    data: ApprovalEvidenceData, *, keys: ApprovalHistoryVerificationKeys
) -> ApprovalSupportSelectionData: ...

def load_approval_support_data(
    tx: UnitOfWorkProtocol,
    household_id: UUID,
    observed_at: datetime,
    selection: ApprovalSupportSelectionData,
) -> tuple[tuple[str, HistoryFields], ...]: ...
```

The reader would:

1. call `uow.run_sync(load_approval_evidence_data)`;
2. synchronously authenticate the opaque request/event payloads and derive the
   exact bounded primitive selection while still owning the same UoW;
3. call `uow.run_sync(load_approval_support_data)` on that same UoW;
4. assemble `ApprovalHistoryData`, reconstruct it, and run the full frozen
   `verify_approval_history` before rollback.

The new intermediate verifier must be an actual key-bound pure operation, not a
callback or a parser that trusts unsigned fields. It must authenticate all
candidate evidence needed to derive associations and fail whole-page before the
support query on any malformed/MAC/key/duplicate/overflow condition. The final
verifier must still authenticate and reconcile the assembled snapshot; the
intermediate result is a selection capability, not public verified history.

This alternative requires changing formal lines 690-692 and Task5 lines 818-832
from one `run_sync` to two same-UoW `run_sync` stages. It also requires a frozen
primitive `ApprovalSupportSelectionData` boundary and a pure authenticated
evidence-to-selection function in the history component. It does not require a
repository object or key material to cross into SQL worker code.

## Realizable alternative B: explicit authenticated selector dependency

This retains one `run_sync`, but changes the selector from a keyless function to
an exact production-key-bound selector. For example:

```python
def load_approval_history_data(
    tx: UnitOfWorkProtocol,
    household_id: UUID,
    observed_at: datetime,
    *,
    keys: ApprovalHistoryVerificationKeys,
) -> ApprovalHistoryData: ...
```

or an exact `SqlOwnerApprovalSnapshotSelector(keys=...)` with a synchronous
`load(tx, household_id, observed_at)` method.

Within the worker it would select bounded candidates/evidence, authenticate the
evidence with the exact installed material, derive primitive association sets,
and execute the support queries. Only primitives cross `run_sync`; the complete
snapshot is then reconstructed and fully verified again outside the worker.

This alternative requires:

- changing Task5's selector signature and Task6 composition to supply the exact
  installed `ApprovalHistoryVerificationKeys` (no arbitrary verifier callback);
- an explicit internal authenticated evidence-to-association operation. Reusing
  the final verifier directly is insufficient because an evidence-only partial
  snapshot intentionally lacks mandatory source/support rows;
- relaxing the current statement that all history verification happens outside
  the worker, while retaining the primitive return boundary and the final
  outside-worker verification.

It is implementable but increases key/crypto work inside the transaction worker
and couples the SQL adapter to the history authenticator. That tradeoff needs root
adjudication; this report does not select it.

## Support query shape after authenticated associations exist

Either viable alternative can avoid N+1 and unrelated inventory scans:

1. select household-scoped action/memory candidate scalars and their request/event
   evidence with candidate limit `4097`;
2. select every prepared/claim/receipt row by candidate proposal IDs, plus receipts
   by the union of exact authenticated and retained referenced IDs;
3. select grants by the union of authenticated decision grants and every reached
   prepared/claim/memory-decision grant ID, without prefiltering household/actor;
4. select enrollments where `auth_receipt_id` is any authenticated create grant OR
   `id` is any authenticated cancel target, using a left subject association to
   transfer derived household and expose wrong/dangling scope;
5. enforce a cumulative support count with the 4,097th row as overflow, exact
   identity deduplication, and deterministic ordering before primitive transfer.

Large association sets should use a fixed number of bounded batches or a single
parameterized table-valued input supported by the actual SQLite build; they must
not interpolate values, issue one query per candidate, or silently truncate at a
driver variable limit. Existing owner memory selection demonstrates bounded
ordered scalar batches and exact parsing rather than private-body selection
(`owner_memory_snapshots.py:229-299,302-330`). Existing overview reconstruction
demonstrates strict primitive tuple validation outside the worker
(`owner_overview_snapshots.py:301-329`). Neither existing pattern solves the
authenticated-association discovery gap by itself.

## Non-solutions

- **Decode JSON/BLOB before MAC verification:** even if used “only as a locator,”
  attacker-controlled IDs determine which rows are loaded and which real rows are
  omitted. It also violates the question's explicit boundary.
- **All household grants/enrollments/support:** unrelated legitimate activity can
  exceed the support limit, and foreign/dangling associations are hidden by scope
  filters. A limit cannot convert that inventory into a completeness proof.
- **Only exact inner joins:** a changed grant/claim/receipt/enrollment association
  disappears instead of reaching verification as a conflict.
- **One joined mega-query:** one-to-many evidence and support rows multiply each
  other, making the 4,096 bound measure join products rather than unique support;
  it still cannot discover signed-only IDs before authentication.
- **Treat missing support as matching:** the formal boundary permits absence but
  requires every reached row to be checked; absence cannot justify omitting an
  existing row that was never selected.

## Root decision required

Choose either:

1. amend the frozen workflow to the two-stage same-UoW primitive selector and add
   an authenticated pure evidence-to-selection boundary; or
2. make the selector an explicit exact-key-bound production dependency and permit
   authenticated association derivation inside the worker.

Also amend prepared `HistoryFields` with `provider_name` and `idempotency_key`.
Without one of the two association mechanisms, Task5 cannot truthfully implement
complete bounded support selection under the adopted no-unauthenticated-decode,
no-household-wide-overflow, no-silent-omission requirements.

This preflight did not inspect the metadata author's changing paths and made no
source, test, schema, import, SQL, Git, network, or live-system changes.
