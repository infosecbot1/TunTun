# Snapshot implementation brief — independent review

Spec: **Compliant design** with adopted two-stage boundary. Quality: **Changes
Required in the authored test packet before its acceptance gate**, not a selector
architecture redesign. No Critical findings. No implementation exists/reviewed or
execution result claimed here.

## I1 — actual rollback required in destructive schema-rejection fixture

`tests/integration/storage/test_owner_approval_snapshots.py:609–624` deletes the
real signed request, then expects a CHECK-failing version2 INSERT to roll back
that delete through `engine.begin()`. Actual `connection.py:484–488` opens DBAPI
with isolation_level=None; `engine.py:14–29` installs no SQLAlchemy BEGIN hook.
The initialization BEGIN at connection.py:509 is immediately rolled back, not
an ongoing transaction. SQLAlchemy's logical transaction therefore does not
establish the real transaction this fixture assumes: the DELETE can autocommit,
leaving the positive post-context `_read` to fail for missing evidence.

Correction within already-owned tests: run destructive setup inside an actual
owned UoW with unconditional rollback, or explicit BEGIN IMMEDIATE/ROLLBACK on
the exact connection. Assert exact request bytes/source state after cleanup,
then repeat successful authenticated read. Likewise the observer control at
637–649 claims rollback but uses logical begin; give it a real transaction too
(its present status=status write is harmless but does not prove rollback).
Do not modify engine policy, weaken constraints, or classify this fixture failure
as selector behavioral RED. Brief230–233 already permits these bounded fixes.

## M1 — strengthen the keyset continuation acceptance witness

Brief188–228 correctly requires continuing over duplicate pages and probing at
zero remaining capacity. Authored cumulative test886+ supplies exact4096 support
and a receipt4097, with overlapping routes, but does not deliberately place an
unseen same-table row AFTER a full128-row duplicate page on a later association
route. Add that deterministic-ID case during implementation (and exact-capacity
duplicate-only positive), using real reachable associations. Otherwise a faulty
raw-LIMIT-then-dedup implementation can evade this specific continuation proof.
This is test precision, not a new capacity/retention rule.

## Approved design properties and checked evidence

- Brief147–161 preserves every household action/memory candidate, including legacy
  and terminal sources, with combined4096+1 detection; evidence selection by all
  candidate IDs does not inner-join away a missing envelope. Detached orphan
  limitation matches migration0022 request/event parent FKs and absent household
  fields (0022:38–111); no unsigned JSON or global inventory is proposed.
- Brief163–179 union order retains every prepared/claim/receipt/grant/result
  reference, including contradictory household/proposal associations. Enrollment
  signed-ID plus ALL create-grant matches and left subject join match adopted
  next-boundaries. Cancellation does not invent same-subject inventory semantics.
- Brief181–228 explicitly defines per-table physical identity, cumulative evidence
  plus support budget, bounded128 pages, monotonic keyset cursor and continued
  duplicate scanning. No raw duplicate consumes unseen-row allowance. Existing
  primary IDs/unique rows in migrations0004/0008 and0022 support that algorithm.
- Closed SELECT mappings match the inspected frozen normalizer schemas at
  owner_approval_history.py:159–261: claim_id alias, nullable references, memory
  actual version, raw sensitivity, unbounded positive actor generation, no receipt
  resource_type. Canonical UUID/time conversion matches storage_time.py:6–24;
  malformed reached rows fail rather than disappear.
- Tx.exec_driver_sql exists at protocols.py:20–24; actual async worker facade
  run_sync at async_unit_of_work.py:345–364 enforces owned transfer. Two pure
  authentication/reconstruction phases outside workers and one rollback-only UoW
  are preserved. Primitive tuples are compatible; no ORM/authority objects leave
  workers. Explicit SQL columns exclude private source bodies and binding blobs.

## Limits

Read brief, adopted boundaries, authored test/note and narrowly relevant actual
schemas/transaction/parser sources. No imports, tests, SQL, source/test changes
or plan edits for this review. Only the separate explicitly authorized one-file
action-history Ruff pass ran. C2 corrective freeze/acceptance and root heavy-lane
release remain prerequisites. Final source quality, runtime fixture validity,
same-UoW implementation and query observer evidence require later RED/GREEN,
code review and root gates; this review does not accept Task5/GET/Phase1 delivery.
