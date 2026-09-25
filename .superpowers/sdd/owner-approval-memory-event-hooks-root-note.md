# Task3 memory hooks — root source review and remaining decision

Root MAINREAD the complete memory-event preflight and follow-up reachability
section (f9834d/e880a7), then inspected actual direct decide, elevated-memory auth,
pure decision record, consumed-context API, exported port and actual provider
(4c15d4/27ea7d/68a9b1). This is source-backed planning evidence, not Task3 source
authorization or completion.

The actual installed owner/provider path passes a distinct validated deciding
action into decide_in_uow and the child decision service verifies real consumed
grant/current request/guardian/consent. Its callback and all mapped real closure
hooks have concrete same-transaction insertion points. The root action timing
adjudication remains controlling; memory decided_at uses its actual transition
time, not arbitrary substitution of grant time.

The retained direct non-child decide method is different: binding.proposal_id
is the underlying memory request and the current method does not perform
consumed-grant verification. Root follow-up6d4909 confirms properly validated
elevated AuthContext values DO require nonnull grant/subject; optional grant in the
overall model is not evidence that a valid elevated context lacks one. A supplied
identifier still is not proof of an actual consumed grant or distinct deciding
action. No production caller was found,
but the concrete runtime and exported MemoryProposalServicePort retain this API.
Do not call it dead code, delete it, relabel its request ID as an independently
observed deciding action, fabricate a grant, or sign unchecked context claims.

This gap remains OPEN before accepting the complete Task3 writer/history slice.
It does not justify silently omitting affected requests or weakening whole-page
integrity. A direct-path terminal source without verifiable decision evidence must
not become a guessed human decision, closure, or successful partial page. Preserve
existing admission until an exact integration choice is source-checked; any
authority/contract change must be explicit. Continue the already specified real
child/action/closure implementation once its dependency gates are accepted; do
not mislabel that bounded progress as full memory-history support.

Additional concrete fixture/composition requirements from preflight are adopted:
profile destroyer is constructed before the current shared evidence repository,
so initialize that existing same-key stateless dependency earlier; identity
builders must not depend on later action-memory composition. All four actual
profile inventory helper calls need mandatory writer injection. Actual profile
soft-closure/rollback/retained request+decision preservation remains schema M1,
not satisfied by parent DELETE cascade tests.
