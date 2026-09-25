# Post-approval-views next repair inventory

Source-only inventory, 2026-09-25. No Python/import, collection, static checker,
native/runtime execution, Git operation, network/installed-state access or Python
source edit was performed.

## Result

After the queued contender is accepted, the approval-views lane has no further
non-HTTP definition to migrate: its 31 definitions / 57 source-expanded cases are
either accepted-custody cases or the two unchanged pure controls. The old
`approval-producer-external-consumers-next.md` ordering is historical: direct
composition, snapshots, event storage, revocation history, passkey revocation and
approval views have since been migrated. Its only still-live approval consumer in
that list is `tests/integration/test_owner_approval_http.py`, which is expressly
outside this task's HTTP-major boundary.

Therefore **no further Python patch is demonstrably source-authorized merely by
completion of approval views**. The smallest safe next work under the present
source-only authority is the one-case proposal below; ROOT should not release its
implementation until that exact proposal proves the accepted-custody composition.

## Live native SQL debt (dead aliases excluded)

`_owner_memory_runtime` is still a real owner, not a compatibility alias. Its
definition in `tests/integration/storage/test_owner_memory_mutations.py:133`
seeds through raw engine connections, creates an accounting factory, builds the
full identity/action-memory/lifecycle/owner-mutation graph, inserts the provider
receipt with a deliberate foreign-key-off connection, yields the harness and
closes its factory locally. Current source references it in **11 files total**:
the defining module plus these ten live consumer modules:

- `tests/integration/actions/test_owner_approval_action_history.py` — one direct
  runtime case.
- `tests/integration/actions/test_owner_approval_final_boundaries.py` — eight
  direct runtime definitions (ten source cases).
- `tests/integration/actions/test_owner_approval_identity_history.py` — three
  direct runtime definitions.
- `tests/integration/memory/test_child_memory_end_to_end.py` — one definition,
  two profile-class cases.
- `tests/integration/storage/test_owner_approval_locator_compatibility.py` — ten
  direct runtime definitions with their existing parameter matrices.
- `tests/integration/storage/test_owner_memory_read_races.py` — two direct
  runtime definitions; its other tests consume the reader fixture built from the
  same runtime.
- `tests/integration/storage/test_owner_memory_read_runtime.py` — two direct
  runtime entries, including its shared actual-route runtime.
- `tests/integration/storage/test_owner_memory_snapshots.py` — five direct
  runtime definitions.
- `tests/integration/storage/test_owner_memory_views.py` — nine direct/shared
  runtime entry helpers feeding the module's reader/content/paging cases.
- `tests/integration/test_owner_approval_http.py` — the live `_child_runtime`;
  this module also retains three `_attach` calls and is excluded here.

The first nine non-HTTP entries are genuine follow-up inventory, not one
mechanical batch. They depend on different public mutation, history, reader,
route, snapshot, cancellation and transaction predicates. A broad replacement of
`_owner_memory_runtime` would recreate the already-rejected shared-lifecycle
expansion in `approval-views-custody-design-review.md`.

Also exclude dead-source noise: the legacy `runtime`, `Runtime`, `Clock` and
raw-engine `_profile` at the head of
`tests/integration/storage/test_owner_metadata_views.py` have no remaining test
consumer. Their retirement may be a later cleanup, but it is not a live async SQL
repair and must not be used to claim another migrated case. Pure signer helpers
and already accepted precomposition helpers likewise remain intentional.

## Smallest independent follow-up

Prepare an exact proposal for only:

`tests/integration/actions/test_owner_approval_action_history.py::test_actual_local_memory_action_records_receipt_bound_acceptance`

This is **one definition / one case**, the smallest current non-HTTP direct user
of `_owner_memory_runtime`. Preserve its actual `_prepare` and `_verify`, public
`owner.mutations.execute`, real receipt-bound decision reconstruction, exact
proposal/receipt/grant identities, persisted grant-consumption time, and the
literal live decision assertions through consumed time. It must remain a real SQL
acceptance-history witness, not a lower-writer or constructed-event substitute.

Correction: an earlier inventory draft referred to three scripted-audit controls.
Those controls belong to an older unit-test amendment/code context and are not in
the current integration definition at lines 395–410. No such controls may be
invented in this migration.

### Prerequisite before any source application

The proposal must show all facade/signal registration and genuine authority
binding before the first service-owned original, on the sole accepted factory,
and the real owner mutation graph ready before target prepare/verify/execute with
the original provider-receipt/staged-memory provenance. The pure owner-runtime
constructor need not precede the genuine consent original because it performs no
factory registration. Existing
`lockout_case[child_memory_consumer]` is useful evidence but **not a drop-in**: it
uses a local audit source, exposes a pending child memory/action plus consumed
grant, and does not expose the original public owner-mutation execution graph.
Likewise, importing the private approval-views producer helper would create an
unreviewed cross-test API. Reuse its proven composition pattern only through a
bounded test-local or deliberately reviewed support seam.

The exact proposal must also preserve factory/engine closure ownership, the
foreign-key-off receipt window and restoration, closed scalar SQL observations,
and rollback/commit order. It may add no fake success collaborator, second
factory, new lifecycle authority, cleanup suppression or timeout. Until this is
written and independently reviewed, this item is **source-only follow-up, not an
implementation-ready patch**.

The larger memory-view/read/snapshot groups should follow only after this
one-case composition proves a reusable boundary without widening authority. The
enrollment-SQL family is not a smaller alternative: `post-adult-enrollment-source-
inventory.md` records a genuine qualification prerequisite for every positive
request, with the factory-reopen case separately requiring a new lifecycle
design.

## Phase 1 versus first home play

This proposed singleton is Phase 1 offline test-custody work: private synthetic
SQLCipher, existing production services, no network/provider/installed state and
no new product authority. It can proceed as proposal/review work under the
current internal engineering boundary.

First home play is a different gate. `first-home-playtest-readiness.md` and
`ptt-first-play-checkpoint.md` still require fresh installed-state, provider,
resource-currentness, Reachy commissioning and attended hardware authority. They
identify no proven missing production seam. Do not redirect this inventory into
home/VPN/Keychain/provider/robot checks or claim that another offline fixture
migration advances physical readiness.

## Evidence pins

```text
b286d4431a8d1639c5ca0c1cb8ba8d2bf6fa381e14d9805d76e49fd80c286d1a  tests/integration/storage/test_owner_approval_views.py
04ade1f547c6a957055479aae97c1b5c3ec57e9b925340599b30e85d2a73a081  tests/integration/test_owner_approval_http.py
9e01c23028f2983c57786ed9d627ec76c4f3091cb83f4059e45666eabd891a7b  tests/integration/storage/test_owner_memory_mutations.py
90a48efb957e95309594196fae67f8dfa59209db48ae50c0ab83f4c3a0234f41  tests/integration/actions/test_owner_approval_action_history.py
fe18ba228af537b0a492e7321c0af6c230fcbae0b3e0cc3306f13b72917e2ba5  tests/integration/storage/test_owner_memory_views.py
17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc  tests/owner_lockout_support.py
```

Inventory bases: `approval-producer-external-consumers-next.md`,
`approval-remaining-consumers-inventory.md`, `consumer-next-caller-inventory.md`,
`post-adult-enrollment-source-inventory.md`, `first-home-playtest-readiness.md`
and `ptt-first-play-checkpoint.md`. Historical counts were not carried forward
when current source contradicted them.
