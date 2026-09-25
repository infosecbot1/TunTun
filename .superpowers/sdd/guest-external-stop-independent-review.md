# External stop five/seven — independent source review

2026-09-25. Read all 456 lines of `guest-external-stop-delta.md` and all five original definitions, plus the existing receive/signing/event/stop helpers and real session, ingress, sequence store and queue implementations. **No blocking source finding.** This covers five definitions/seven original cases only; no Python/import/runtime/native/Git execution or runtime pass claim by this reviewer.

## Original oracles and ordering retained

- No-sink case still verifies wake sequence 1 then stop sequence 2 and requires `unsupported_verified_reachy_event` for both. Its global receipt count and device sequence remain zero. The two-event loop is one pytest case; unchanged generic-state/handler tripwires still prohibit alternate handling.
- Wake-with-sink still uses the actual stop port, rejects wake, and checks no queued signal, no receipt and no sequence advance.
- Positive stop still verifies and persists the signed event, receives the actual signal, compares the full `StopSignal(event ID, physical_input, now)`, checks zero generic control calls, sequence 1 and the exact STOP_REQUESTED event type.
- Replay still drains the first actual signal before retrying the same event, requires the same sequence error, and checks no pending duplicate, sequence 1 and exactly one receipt.
- The unchanged `malformed`, `bad_signature`, `wrong_inner_device` parameters retain their original payload transformations and signed outer frame. Each requires the original `(PermissionError, ValueError)` rejection, then proves no signal/receipt/sequence **before** retry. The actual valid retry at sequence 1 remains and its received signal ID must equal the retry event ID. No successful signal is injected.

All original SQL selections and assertion predicates survive; embedded scalar SQL assertions are extracted into named scalar values without changing their meaning. Added phase/factory/service identity checks do not replace any original behavioral assertion. Cardinality is exactly 1+1+1+1+3=7.

## Actual verification, persistence and queue

The unchanged `_persist_verified_event_via_core_session` signs the nested event and outer control frame, then invokes the scripted real session receive loop. Production ingress verifies the cryptographic envelope and bindings, awaits the real `PersistentSequenceStore.accept(event)`, and only after that succeeds calls the real stop input's publisher. The store keeps its atomic conditional device UPDATE/receipt INSERT and commit. A sequence error therefore prevents duplicate publication. Unsupported wake events do not enter the store even when a stop sink exists.

`_new_reachy_stop_input` returns the real queue-backed `ReachySignedStopInputPort`. Its queue is not seeded, replaced or patched. `_receive_stop_signal` retains actual `receive()`, its one-second bound and exact `StopSignal` type assertion; `_pending_stop_signal_count` retains the real queue count/type assertion. The bounded queue receive task performs no SQL and introduces no native owner. `physical_input` is an original signed test field, not evidence of physical robot interaction.

Each case has one `_canonical_await(..., exercise())`. Original seed writes use canonical committed SQL; every read uses the existing rollback/read path and returns only exact tuples of integer/string scalars. Setup and exercise return `None`. No SQLAlchemy Row, cursor, generator, handler, port or signal is returned through `run_sync`. Real ingress-owned originals execute sequentially under the same tracked exercise. There is no encompassing transaction that could change commit order, no new factory/engine/reopen, and no per-test closer. The accepted fixture remains sole resource owner.

## Time and provenance limits

`now` derives from `case.clock.now()`, but the unchanged session helper uses its original `_Clock(now)` snapshot. These five cases never advance time. The proposal correctly preserves equal sampled time without claiming session-clock object identity. No replacement clock or helper signature is introduced.

Actual signing/verifiers/store/queue execute against synthetic generated keys, seeded device context, explicit test TLS digest/key resolver and scripted socket. This is not installed pairing, live TLS, attended input or robot execution, and it establishes no family grant or qualification.

ROOT still owns application, preserving helper/unrelated bytes, selected seven-case runtime evidence, custody cleanup, final source pins and statics. The device-case RED result reported separately is not evidence that this stop slice passes.
