# Joined provider-stream closure and accounting

## Scope and evidence

Internal repair under the user's approval for small design changes. Preserve the
full Phase 1 goal. This prerequisite makes actual stream ownership truthful before
adding operation-lifetime tracking; it does not itself provide global quiescence.

The actual OutputPipeline/AttemptRunner diagnostic retained original generators,
consumed one payload and closed the outer generator. It observed outer closed,
runner/provider still open, one reservation, zero terminal accounting/completions.
Explicit inner cleanup subsequently completed accounting. AttemptRunner inspection
also found missing close on read/validation/lookahead errors and iterator acquisition.
Its current close helper rethrows caller cancellation after joining, so a following
accounting statement can be skipped. Final-marker settlement currently precedes
explicit provider close.

Chosen approach: joined lexical ownership at both existing boundaries. Pipeline
explicitly closes its acquired runner; runner closes all acquired provider handles
before one accounting/completion/breaker sequence. A plain finally around only
close leaves cancellation between close and accounting. A detached controller or
GC cleanup cannot prove completion at owner return and is not introduced.

No Git writes, dependencies, network/listeners/browser/SSH/VPN/provider/Reachy,
installed database, real credentials or commissioning. Existing offline tools and
private synthetic fixtures only; preserve the captured384 prior dirty paths.

## Owner-local join utility

Add private providers/_stream_cleanup.py with generic join_cleanup(coroutine) and
close_streams(*sources). The join creates one child for a finite lexical cleanup,
retains it locally, repeatedly shields it to actual terminal state, retrieves its
result, then propagates the first deferred caller cancellation. A cleanup failure
takes precedence over deferred caller cancellation, preserving existing behavior.
No child escapes a successful/ordinary-cancelled join. Rejecting a coroutine before
scheduling must explicitly close it; surface failure, not success. No inline
fallback claims cancellation resistance. The tested task-factory fault rejects
before creating work; create-then-throw is not an observable supported contract.

close_streams joins available aclose hooks in supplied order, deduplicating by
identity without hashing objects. No aclose is legal under the unchanged iterator
protocol. A present hook must return an awaitable; synchronous/async hook failure
or non-awaitable return is a real failure. Attempt every distinct acquired handle
even if an earlier close fails; preserve the first failure and chain later failure
without embedding data. This function runs inside a joined cleanup owner. Directly
await a returned Future/awaitable: do not invent a second task or dispose live work.

## Runner boundary

Keep AsyncIterator[SpeechChunk] public signatures and existing retry ceilings,
authorization/budget/route rules and backpressure. Retain returned source before
calling __aiter__, and retain the actual iterator. Preserve existing permissive
distinct-iterator consumption but own both identities: iterator first, source
second. __aiter__ failure still closes the acquired source. Do not repeatedly
acquire iterators or inspect private provider fields.

One per-attempt exit sequence covers acquisition, every read, validation, payload
yield exceptions, terminal lookahead and retry. Successful ordered completion is:
provider close -> existing budget release/settlement -> actual turn reservation
completion -> breaker outcome -> final marker/exception/retry. Join this entire
sequence under caller cancellation, not individual adjacent awaits alone.

Normal final validation still requires prior nonempty payload, empty final marker,
correct request/sequence and exhausted lookahead. A final marker now proves close
as well as accounting/completion. Once terminalized, closing/resuming that final
yield must not run cleanup/accounting twice. No second segment/attempt can start
before the prior owned sequence finishes. Preserve no-prefetch backpressure.

Preserve typed not-sent cause and scope-mismatch rules, transient disposition and
release-denied behavior. Retry only before the first payload, for existing allowed
never-sent transient status, after successful release and available attempts.
Lookahead failures and ordinary exceptions injected at yields follow the same
classification as reads; no retry after payload. Preserve stable validation error
messages. Cancellation/GeneratorExit aborts; unrelated failures are non-transient.

If provider close fails, termination is unproven: surface failure with the original
body error retained as context; do not account/mark the reservation complete, emit
final, retry or record success. Keep unresolved reservation visible for existing
recovery. Release breaker probe via aborted outcome when possible without hiding
the close failure. Budget/completion failures similarly cannot become success.
No hidden-background-work guarantee is made for a non-closeable custom iterator;
the current port contract does not offer one. Future lifetime coverage must retain
or fault unresolved work, not infer success from this exceptional owner return.

Reuse the join utility in existing _shield_terminal so a pre-scheduling rejection
does not leak its coroutine. Do not change run's classification/retry policy. Remove
obsolete scattered close logic only after the complete stream boundary replaces it.

## Pipeline boundary

Retain the actual per-segment AttemptRunner generator in a local variable. Forward
inside try/finally and await join_cleanup(close_streams(stream)) on every exit.
Preserve all consent, DLP, response scope, segment and route binding checks. Closing
an unstarted outer generator must acquire nothing. No wrapper substitutes for the
actual runner or source in production or regression assertions.

## Verification

- [x] Actual outer early-close regression fails before implementation, then proves
  inner/provider close and accounting before return with strong references, no GC.
- [x] Runner covers reads, acquisition, validation, lookahead, injected yield error,
  normal final and early close; actual provider close precedes terminal accounting.
- [x] Repeated cancellation during both close and settlement cannot skip either or
  release the caller early; first cancellation propagates after owned completion.
- [x] Missing hook, distinct iterator/source, hook failure/invalid result and
  pre-scheduling factory failure preserve explicit ownership/failure semantics.
- [x] Existing retry/budget/typed-cause/terminal-barrier/backpressure tests pass.
- [x] Integrated provider/PTT/session regressions, statics, independent task/final
  reviews, hashes and prior-work preservation pass before source/offline acceptance.

No installed/home/global privacy acceptance is implied. Full operation tracker,
PTT/search producer attachment and genuine global budget/audit composition remain.
