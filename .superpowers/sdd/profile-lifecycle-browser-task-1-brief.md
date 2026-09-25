### Task 1: Exact client results, profile paging and scoped download cancellation

**Files:**
- Modify: `apps/admin/src/api/client.ts`
- Modify: `apps/admin/src/api/owner-console-client.ts`
- Create: `apps/admin/src/api/profile-lifecycle-contract.ts`
- Modify: `tests/unit/admin/client.test.ts`
- Modify: `apps/admin/src/api/owner-console-client.test.ts`
- Create: `apps/admin/src/api/profile-lifecycle-contract.test.ts`

**Interfaces:** Produce the Task1 interfaces above for Task2. Keep all generated
wire options closed, generic client APIs backward compatible, and unrelated
mutation branches unchanged. Send root a brief interface-ready message as soon
as these signatures exist, without claiming completion before tests/review.

- [ ] Add exact-result RED tests before guards. Literal rejection fixtures include:

  ```ts
  expect(() => requireProfileExportResult({state: "accepted"})).toThrow();
  expect(() => requireProfileExportResult({one_time_token: "t".repeat(32), expires_in_seconds: true})).toThrow();
  expect(() => requireProfileDeleteResult({operation_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b", state: "pending"})).toThrow();
  ```

  Cover every missing/extra field, invalid token/UUID, noninteger/out-of-range expiry,
  array/null/incorrect primitive. Successful values are exact generated-derived
  types with token32..512 Base64URL/expiry1..60 and deletion state only executed.
  Run from `apps/admin`: `node node_modules/vitest/vitest.mjs run src/api/profile-lifecycle-contract.test.ts`.
  Record the intended missing validation, not an unrelated setup error.

- [ ] Implement the two exact guards, and await/use them in only the corresponding
  `runC15Mutation` branches. Correct the existing profile fixtures to actual token/
  executed responses and passkey challenge. Keep exact-label and idempotency/nonce
  assertions. Test the real high-level client rejects invalid response payloads,
  not merely the standalone validators.

- [ ] Add `profilePage` RED using real facade with synthetic fetch/nonce sequence:
  cursor-only request, opaque Base64URL cursor, page validation, same-facade session
  replacement while awaiting response, and `read("profiles")` first-page delegation.
  Implement from the existing exact concrete-client capture/recheck pattern in
  `readBackupPage`; preserve default limit/omitted filters and no fallback data.

- [ ] Add scoped-cancellation RED cases to the existing real low-level client tests.
  Use controlled promises/streams rather than sleeps: already aborted; queued
  download; queued header behind another control; proof signing before dispatch;
  dispatched pending header with rejecting transport; dispatched pending header
  with a late resolving response; synchronous raw acceptance/handoff; pending
  metadata; body read; completion/abort boundary. Assert actual I/O, stream cancel,
  exact auth/nonce outcome, prompt caller rejection and retained internal queue order.

- [ ] Add out-of-band signal support. Propagate only to this download's owned
  controller, track actual transport dispatch separately from synchronous accepted
  response/fresh nonce, and remove listeners on every exit. Before dispatch, abort
  sends no GET and preserves auth. After dispatch with no accepted fresh nonce,
  clear uncertain loopback authority. After accepted headers, abort only this stream.
  Keep original response cleanup ownership, body/header deadlines, serialized lane,
  bounded buffers and logout behavior. Do not replace the internal queue tail with
  an early-abort Promise.race result. No signal in generated runtime options.

- [ ] Exercise scoped signal through real `downloadOneTime`, including no duplicate
  redemption, preserved byte/media/name metadata, generic512MiB bound unchanged,
  and activation/logout concurrency after known nonce. Cover rejected/wrong signal
  shapes only to the extent required by the public TypeScript/runtime boundary;
  no logging signal reasons or private sentinels.

- [ ] Run covering command from `apps/admin`:
  `node node_modules/vitest/vitest.mjs run ../../tests/unit/admin/client.test.ts src/api/owner-console-client.test.ts src/api/profile-lifecycle-contract.test.ts`.
  Run TypeScript and scoped ESLint. Report full commands/RED/GREEN/covering output,
  changed paths/hashes and any shared in-progress typing caveat; never fix another
  owner's files. Freeze for independent task review.

