# ROOT partial prepared-history source review

2026-09-24; SOURCE ONLY, not implementation acceptance or runtime authority.

While the process-start guard is implemented by the sole runtime owner, ROOT read the lockout prepared fixture extension at plan4705–4860 and planned cases5645–5865 (5ca718/558ae9), plus the actual MutationCoordinator execution branches346–462 (a8d1c1).

The prepared fixture uses real owner authority/profile mapper/closed mutation coordinator, encrypted display, preparation, consumed grant, pending claim and authenticated durable receipt pipeline. Its explicit synthetic canonical login history and no-I/O endpoint are isolated fixture inputs, not actual WebAuthn/login/DPoP, export or hardware qualification. All preparation/optional completion occurs before the frozen lockout reservation.

The five planned parameter cases preserve the intended distinction:

- Retired open and pending authority cannot prepare or send again; whole DB remains unchanged on denial.
- A receipt completed before retirement may reconcile only prepared metadata after expiry, retaining retirement marker and exact claim/grant/receipt authentication.
- Wrong receipt MAC or different supplied grant rejects without metadata writes or repeated endpoint calls.
- Exact replay and the lockout effect reader must agree with that narrowly permitted metadata movement.

The existing coordinator source independently confirms completed/external-pending receipt branches authenticate durable acceptance before returning/marking metadata, and the no-receipt branch requires live current owner authority. This is a partial source assessment, not an assertion that the proposed new markers/schema/full6000+line plan are implemented, all reviewed or passing.

Remaining lockout plan work includes canonical null-subject challenge scope, actual qualification/current-session boundaries, child-memory and unrelated-row preservation, full parser/MAC/capacity/rollback custody matrix and production exposure choices. Schema remains unimplemented0026 after unimplemented durable search0025. All standing holds apply.
