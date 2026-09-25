# SearchCaptureSeries first-node test report

ROOT source-review correction: two important assertion gaps were fixed before
the first RED run. Saved source/provider/manager objects are now checked by
identity across open, context preparation and finish. Sixth-turn refusal is
observed with scoped passive wrappers around the exact factory allocation and
manager admission methods; both invocation lists must remain empty. The wrappers
call the real methods if invoked and do not fabricate a result or exception.
The earlier source hash and allocation-observability concern below are historical.
The author follow-up failed with agent thread limit; ROOT applied these changes.

Added only
`tests/integration/search/test_search_capture_series_fixture.py` with the exact
node
`test_series_five_actual_capture_turns_share_roots_and_reject_sixth_before_sql`.

The node uses the existing scratch database and `FakeClock` fixtures, obtains the
absent API with `getattr` plus an explicit callable assertion, and qualifies five
actual open/prepare/finish cycles on stable roots. It checks persisted subject
generations, distinct captured objects, successful retained manager-finish tasks,
normal tracker retirement, empty status ownership, exact sixth-turn refusal before
new series custody, and unchanged full SQL. Successful `close` must remove series
custody while leaving the five successful finish tasks in database custody.

No tests, Python commands, linters, formatters, Git commands, network access, or
installed-state inspection were run. No pass claim is made; the absent API is the
intended behavioral RED.

Test file SHA-256:
`0db1c75dc405f42faebd5a95bca0bc226271394f79eda8a08a478693bb564c1c`.

Spec concern: “SQL generations” cannot mean five different numeric generation
values because section 1 creates each fresh adult at authority generation 1. The
node therefore verifies each captured generation against its exact persisted SQL
subject row. The factory exposes no allocation counter, so the sixth-turn
before-SQL proof combines unchanged per-turn original inventories and task/turn
counts, no active factory owner or tracker admission, and byte-for-byte equality
of the full database snapshot.
