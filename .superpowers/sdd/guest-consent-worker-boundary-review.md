# Guest-consent worker result correction — independent source check

2026-09-25. Read-only source and saved terminal inspection; no Python/import/runtime/native/Git/quarantine operation performed. **The proposed tuple materialization is the narrow source-correct fix; all original test oracles remain unchanged.** Runtime verification of the correction remains ROOT's responsibility.

## Confirmed failure

Read the complete saved `.superpowers/sdd/guest-consent-first-terminal.json`: chunk `3fbcb4`, exit 1, two failed cases in 2.84 seconds. Both stack traces reach their final readback through `_canonical_await` → `_canonical_sql` → `AsyncUnitOfWork.run_sync` → `_reject_worker_result`, which rejects a non-closed synchronous result. Both report the existing strong-quarantine diagnostic. This is not a successful test selection and is not evidence of a guest-service assertion failure.

The original proposed `read_state` callbacks returned SQLAlchemy `Row` wrappers obtained from `.one()`, and in the roundtrip a list of `Row` wrappers from `.all()`. The source defect is mine: full fetch materializes values but does not turn `Row` into a permitted exact worker-result type. The original proposal's readback was therefore not source-valid for this boundary.

`AsyncUnitOfWork.run_sync` calls `_reject_worker_result(operation(sync), ...)` before the result leaves the worker. `_inspect_data_value` permits exact built-in tuple containers recursively and known scalar types; SQLAlchemy `Row` is not one of those accepted types. Wrapping only the outer result tuple is insufficient because the nested rows are inspected too.

## Exact correction

Inside the roundtrip callback, replace only its return with:

```python
return (
    tuple(challenge_state),
    tuple(tuple(row) for row in receipt_rows),
    tuple(audit_actions),
)
```

Inside the decline callback, replace only its return with:

```python
return tuple(challenge_state), receipt_count
```

The conversion runs inside the synchronous worker, while the ordinary row objects remain worker-local. Selected challenge/receipt fields are strings, integers or `None`; audit action values are strings; count is an integer. These are closed data, not open connections, cursors or deferred results. This follows the actual neighboring local-authority revocation migration's `return tuple(credential), tuple(challenge), tuple(grant), tuple(session)` pattern.

## Oracle and ownership preservation

No query, SQL predicate, ordering, cardinality, time, service call, exception type/match or assertion changes. `tuple(challenge_state)` preserves accepted/denied state and exact timestamp. Materializing each receipt row preserves the `ORDER BY issued_at,id` order and all selected values, so the original list-of-tuples assertion still requires precisely the original two rows. Audit membership checks are equivalent over the returned tuple. Decline still requires the exact challenge state and zero receipt count.

This is a test callback correction only. It does not weaken the result inspector, unwrap a rejected result after crossing the boundary, change canonical original ownership, replace cleanup, clear quarantine or authorize restarting a retained/terminated native handle. The complete proposal now includes the corrected returns and records this failure explicitly. No corrected execution success is claimed by this source review.
