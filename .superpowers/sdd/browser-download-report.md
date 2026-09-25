# Browser download transport repair report

Status: implementation complete locally; no staging or commits performed.

## Scope and constraints

Implemented only the bounded browser download transport contract in:

- `apps/admin/src/api/client.ts`
- `tests/unit/admin/client.test.ts`
- `tests/unit/admin/client-types.ts`

Preserved the pre-existing dirty profile exact-label/export validation in the owned files. Did not edit retry protocol, profile UI, `owner-console-client.ts`, installed services, CLI, generated contracts, or server code. No dependencies were installed and no network, service, database, Keychain, or hardware actions were used.

## RED evidence

Baseline before repair:

```text
$ cd apps/admin && node_modules/.bin/vitest run ../../tests/unit/admin/client.test.ts
Test Files  1 passed (1)
Tests       48 passed (48)
```

The first two contract regressions were added before production changes:

```text
$ cd apps/admin && node_modules/.bin/vitest run ../../tests/unit/admin/client.test.ts \
    -t 'accepts a streamed 2 MiB|uses an independent download deadline'
Test Files  1 failed (1)
Tests       2 failed | 48 skipped (50)

FAIL accepts a streamed 2 MiB profile archive within the C14 download bound
TuntunClientProtocolError: download exceeds the fixed byte limit

FAIL uses an independent download deadline after successful headers
promise rejected "TuntunClientProtocolError: request timed out; session is cleared"
```

Subsequent focused RED runs established the missing lifecycle behavior before each fix:

- unsafe/absent `Content-Disposition` rejected without cancelling the body;
- observed overflow left the reader locked;
- stale nonce rejection did not cancel its body;
- `clear()` left active body, signer, transport, and queued header work pending;
- a late response after clear was not cancelled promptly;
- a long body held the nonce queue and blocked Privacy Shield activation;
- logout waited behind the long body and allowed queued downloads ahead of it;
- a second download queued behind an aborted late transport remained pending;
- `isAuthenticated()` was absent.

Each was reproduced with a focused Vitest command and failed for the expected missing behavior, not a fixture or syntax error.

## Implementation

- Raised only the download byte ceiling to `512 * 1024 * 1024`; JSON response and proof bounds remain 1 MiB.
- Added `OwnerDownloadArtifact` and `downloadArtifact()`. The compatibility `download()` wrapper delegates to it and returns the same request's bytes.
- Added exact safe `Content-Disposition` validation for `attachment; filename="NAME"`, with the required 1-127 character ASCII filename grammar. Missing, duplicate/extra parameters, escapes, traversal/separators, percent encodings, non-ASCII, and overlong names fail before body reads.
- Returns only validated bytes, filename, and the closed declared media type (`application/json` or `application/octet-stream`); no token, URL, or sniffed type is exposed.
- Added independently validated `downloadTimeoutMs` (100-600000 ms, default 600000 ms). The existing request deadline continues through signing, transport headers, nonce rotation, status/error parsing, media validation, and filename validation. Only a successful validated download switches to the fixed body deadline.
- Kept one `AbortSignal` connected across download signing, transport, validation, and body reading.
- Split serialization into an auth/header nonce lane and a single-download admission/body lane. A long body cannot block authenticated JSON/Privacy Shield/logout operations after the fresh nonce is known, while another one-time download remains queued.
- `clear()` aborts active download work, and generation plus signal checks prevent publication after clear/logout races.
- Logout cancels a body-phase download, rejects queued downloads, and sends logout with the known fresh nonce. Logout during an unresolved header transport fails closed and does not send a second ambiguous request.
- Added prompt abort races for injected signers/transports that ignore signals. Late responses are cancelled and cannot rotate auth or publish data.
- Added `isAuthenticated()` as a boolean-only view of the in-memory auth state.
- Reader cancellation is fire-and-forget, primary errors are preserved, listeners/timers are removed, and reader locks are released on success and rejection. Never-settling cancellation promises do not block callers or queues.

## GREEN evidence

Focused repair suite after implementation:

```text
$ cd apps/admin && node_modules/.bin/vitest run ../../tests/unit/admin/client.test.ts
Test Files  1 passed (1)
Tests       66 passed (66)
```

The suite was subsequently extended with queued-clear and logout publication-race coverage; final verification commands and results are recorded below after the final run.

Coverage includes:

- a real 2 MiB profile archive;
- declared and observed 512 MiB overflow plus content-length mismatch;
- exact metadata acceptance/rejection and cancellation;
- short header/error deadline versus a body lasting over 10 seconds;
- hanging and trickling body timeout without deadline renewal;
- timeout configuration bounds and auth clearing;
- success/rejection lock release and non-blocking cancellation;
- clear during body, proof signing, transport, and queued header phases;
- late completion cancellation with no auth restoration;
- Privacy Shield request progress during body consumption;
- logout body preemption, queued-download suppression, header ambiguity fail-closed behavior, and final publication race;
- compile-time artifact/media/read-only metadata coverage.

## Final verification

Fresh verification against the final files:

```text
$ cd apps/admin && node_modules/.bin/vitest run
Test Files  9 passed (9)
Tests       142 passed (142)

$ apps/admin/node_modules/.bin/tsc --noEmit -p apps/admin/tsconfig.json
exit 0

$ apps/admin/node_modules/.bin/eslint --config apps/admin/eslint.config.js \
    apps/admin/src/api/client.ts tests/unit/admin/client.test.ts \
    tests/unit/admin/client-types.ts --max-warnings 0
exit 0, no warnings
```

The final focused client count within the full run was 68/68. The previously frozen higher-level owner-console client suite also passed 21/21 as part of the same full run.

## Limitations

- The API intentionally returns a `Uint8Array`, so a successful artifact is buffered in memory up to the accepted 512 MiB contract ceiling; this task did not introduce persistence or a streaming-to-disk/UI surface.
- Timing and cancellation behavior is verified with deterministic fake timers and synthetic Web Streams. No real one-time token was consumed and no live transport or service was contacted.
- Pending-operation retry and profile UI remain explicitly out of scope.

## Independent review repair cycle

The same independent concurrency review identified two Important lifecycle gaps. Both were reproduced before changing production code.

### Review RED evidence

```text
$ cd apps/admin && node_modules/.bin/vitest run ../../tests/unit/admin/client.test.ts \
    -t 'fresh nonce for logout|metadata handoff microtask'
Test Files  1 failed (1)
Tests       2 failed | 68 skipped (70)

FAIL uses a fresh nonce for logout while a non-success download body is pending
promise rejected "TuntunClientProtocolError: owner session is cleared"

FAIL cancels a response when clear wins the metadata handoff microtask
expected cancel spy to be called once, but got 0 times
```

The first regression used a synthetic `503 application/json` response with a valid fresh `DPoP-Nonce` and a body that never completed. The response had already rotated auth, but logout treated the still-running error-body parse as unknown transport state, cleared auth, and never sent the remote logout POST.

The second regression scheduled `clear()` from the valid response's `Content-Disposition` getter. The download rejected without publishing an artifact, but the late metadata result marked the inner handoff accepted; neither the inner nor outer owner then cancelled the untouched body.

### Review fixes

- Authenticated-response certainty is now published synchronously inside `#rawOnceWithinDeadline`, immediately after response/signal/generation/nonce acceptance and nonce rotation, before the raw response promise resolves. Logout can therefore distinguish a known fresh nonce from a genuinely unresolved transport even while status/error-body parsing remains in progress.
- Pending signer/transport and invalid/stale nonce paths never publish that certainty, preserving the existing fail-closed logout behavior for ambiguous outcomes.
- Header-operation cleanup ownership now spans the asynchronous handoff. The inner owner checks abort before accepting metadata, while a continuation on the queued header operation cancels any response that resolves after the outer abort waiter has already rejected.
- Cleanup remains fire-and-forget and primary errors are preserved. The metadata microtask regression asserts exactly one underlying source cancellation, an unlocked body, no artifact, cleared auth, and zero timers.
- No public API, retry behavior, download admission bound, or higher-level frozen file changed.

### Review GREEN and final verification

```text
$ cd apps/admin && node_modules/.bin/vitest run ../../tests/unit/admin/client.test.ts \
    -t 'fresh nonce for logout|metadata handoff microtask'
Test Files  1 passed (1)
Tests       2 passed | 68 skipped (70)

$ cd apps/admin && node_modules/.bin/vitest run ../../tests/unit/admin/client.test.ts
Test Files  1 passed (1)
Tests       70 passed (70)

$ cd apps/admin && node_modules/.bin/vitest run
Test Files  9 passed (9)
Tests       144 passed (144)

$ apps/admin/node_modules/.bin/tsc --noEmit -p apps/admin/tsconfig.json
exit 0

$ apps/admin/node_modules/.bin/eslint --config apps/admin/eslint.config.js \
    apps/admin/src/api/client.ts tests/unit/admin/client.test.ts \
    tests/unit/admin/client-types.ts --max-warnings 0
exit 0, no warnings
```

Self-review confirmed that certainty cannot be observed between nonce rotation and publication because both occur synchronously in the same raw-response acceptance stack, and that every late successful header handoff either reaches the body owner or is cancelled by the handoff continuation. Existing known-body logout, ambiguous-header logout, clear, timeout, queue, late-response, and primary-error tests remain green.

## Durable response ownership repair after v2 review

The v2 review disproved the previous paragraph's cleanup conclusion: a successful-result continuation still leaves a cancellation window before its abort waiter receives the response, and the earlier raw-response abort waiter can discard the response before the header operation receives it. The known-fresh-nonce logout repair remains valid.

### New RED evidence

Added two deterministic regressions before changing production code:

- **Nonce acceptance:** the real response's `DPoP-Nonce` getter queues `clear()`. Raw acceptance and nonce rotation finish synchronously, but clear wins before the inner abort waiter assigns the response.
- **Final header handoff:** a test-local wrapper around native `Promise.prototype.then` runs the real continuation and queues clear immediately after it returns the exact header result. It filters by this response identity and an unchanged returned result, excluding promise adoption and queue-tail callbacks. The wrapper is restored in `finally`, including assertion failures; the header getter spy is restored by the suite's existing `afterEach`.

Both assert rejection without advancing a deadline, no artifact, an untouched/unlocked body at cancellation, an aborted transport signal, cleared auth, zero timers, an unlocked final body, and exactly one underlying stream source cancellation. Browser `AbortSignal` does not expose a listener-count API in this jsdom suite; no production listener behavior was changed.

```text
$ cd apps/admin && node_modules/.bin/vitest run ../../tests/unit/admin/client.test.ts \
    -t 'retains response cleanup ownership'
Test Files  1 failed (1)
Tests       2 failed | 70 skipped (72)

FAIL retains response cleanup ownership when clear wins nonce acceptance
FAIL retains response cleanup ownership when clear wins final header handoff
AssertionError: expected "spy" to be called once, but got 0 times
```

### Durable invariant and implementation

The outer `#downloadArtifactOnce` operation now records the actual response synchronously through the existing private raw-response acceptance callback, in the same stack that publishes known-header certainty after nonce rotation. The outer operation retains that cleanup reference across **every** subsequent await until successful artifact completion. Its `finally` can therefore cancel a response even when either abort waiter discards the promise value.

The raw boundary still cancels responses rejected before acceptance (late transport, already-aborted signal, generation mismatch, or invalid nonce). The accepted response has one outer cleanup owner. Removed the header method's local accepted flag/cleanup and the late-result continuation's body cancellation; existing abort guards still prevent unnecessary subsequent work but are no longer responsible for discovering or owning the response. Body readers continue their own lock/cancellation cleanup. Cancellation remains fire-and-forget and preserves the primary error.

Production changes are confined to `apps/admin/src/api/client.ts`; regressions are in `tests/unit/admin/client.test.ts`. No change to public types, high-level client, protocol, limits/deadlines, admission/nonce lanes, logout policy, or prior dirty profile validation. No staging, commits, installs, network, service, database, or key access.

### New GREEN and final verification

```text
$ cd apps/admin && node_modules/.bin/vitest run ../../tests/unit/admin/client.test.ts \
    -t 'retains response cleanup ownership|fresh nonce for logout|metadata handoff microtask'
Test Files  1 passed (1)
Tests       4 passed | 68 skipped (72)

$ cd apps/admin && node_modules/.bin/vitest run ../../tests/unit/admin/client.test.ts
Test Files  1 passed (1)
Tests       72 passed (72)

$ cd apps/admin && node_modules/.bin/vitest run
Test Files  9 passed (9)
Tests       146 passed (146)

$ apps/admin/node_modules/.bin/tsc --noEmit -p apps/admin/tsconfig.json
exit 0, no output

$ apps/admin/node_modules/.bin/eslint --config apps/admin/eslint.config.js \
    apps/admin/src/api/client.ts tests/unit/admin/client.test.ts \
    tests/unit/admin/client-types.ts --max-warnings 0
exit 0, no output

$ git diff --check
exit 0, no output
```

The final full suite includes the unchanged 21-test high-level owner-console suite. The focused 72 tests preserve the original metadata-getter, pending-error-body known-nonce logout, late transport, unknown-outcome logout, queue, fixed deadline, and Privacy Shield coverage. This local repair is ready for the parent's independent v3 re-review; the earlier review acceptance claim is superseded by this evidence and remains subject to that review.
