# Read-only unsent-budget proof

Adopted 2026-09-23 under the user's delegated small internal design authority.
This is a prerequisite of ordinary owned route removal, not completion of that
repair or of Phase 1. No schema, consent, identity, signing or public API changes.

## Problem and choice

The existing release helper validates budget binding, consume markers and calls,
then immediately mutates the call/reservation. Owned removal needs to capture the
same authoritative classification before sealing its exact transaction target.
Calling the release helper during capture would write before ownership claim.

Options considered: duplicate its checks in the status repository (two sources of
truth); release during capture (breaks read-before-claim); extract a private shared
read-only proof (selected). Keep the existing release helper's signature, error
codes, clock-validation ordering, SQL predicates and row-count checks unchanged.

## Contract

Add `_prove_unsent_search_route_budget_in_transaction(db, route)` in
`apps/core/src/tuntun_core/services/search/route_authorization.py`, returning:
`tuple[_SearchRouteConsumptionClass, UUID | None, str, bool]` in the order
classification, exact provider-call ID, budget phase, already-released flag.
It performs only the existing reads and validation. It returns the exact call ID
for a consumed released route too. It raises the existing errors for sent,
unbound or inconsistent states; absence is not proof of zero cost.

This value is an observation inside the caller's transaction, not a transferable
write permit. It neither authenticates the entire status graph nor licenses later
deletion without ownership, revalidation and same-original transaction checks.
UUIDs stay inside the worker; an async capture must explicitly encode primitives.

The existing release helper validates its time first, calls this proof, returns
without writes for an already-released proof, otherwise performs its unchanged
guarded call close and reservation release. No optional precomputed proof input.
The bulk deletion helper and its current behavior are unchanged in this task.

## Verification

Use real migrated SQLCipher and the signed, admitted `_real_route` fixture. Prove
read-only behavior with SQL observation plus complete database snapshots. Cover
consumed/unconsumed reserved and genuinely released routes, actual marked-sent
rejection, missing marker/crossed call/budget binding corruption, unchanged real
release effects, actual zero-row-count trigger rollback, and invalid timestamp
rejection before SQL. Test no fake native outcome or manufactured positive row.

Both known lifecycle index failures must stay visible. This extraction does not
delete an index, advance a status cursor, acknowledge causes, authorize historical
cleanup, solve pending Gate B, or permit real robot/provider operations.

## Workflow constraints

Use the existing isolated worktree and venv. Preserve dirty work. Only one named
runtime owner. No Git writes, install/sync/download, network, installed state,
Keychain, provider, native capture, VPN or Reachy actions. Source/offline only.
Independent spec/quality review and fresh root verification precede acceptance.
