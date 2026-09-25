# Profile lifecycle browser Task 1 frozen report

Status: DONE_WITH_CONCERNS. Task 1 source/test paths are frozen for root independent review. No Git writes, installs, listeners, browser sessions, network, robot/provider/Keychain/database access occurred. Existing dirty source outside the six owned paths was preserved; root owns baseline-aware comparison against its 280-path capture.

## Delivered interfaces and behavior

- Generated-derived ProfileExportResult/ProfileDeleteResult and exact guards; only the two corresponding facade mutation branches run those guards.
- profilePage(cursor?: string | null), cursor-only continuation, exact captured concrete-client session fence, and read("profiles") first-page delegation. Omitted filters/default limit remain omitted. Profile DTO validation includes opaque Base64URL cursor, exact fields, max100 rows, canonical UUID, generated display-label bounds without normalization, and aware date-time.
- downloadOneTime(token, options?: {signal?: AbortSignal}) forwards the out-of-band third low-level argument. Generated wire options remain closed.
- Scoped controller created before queue admission; queued callers reject promptly without replacing the internal download queue tail. Actual dispatch and synchronous accepted-response/fresh-nonce ownership are separate. Pre-dispatch cancellation retains auth; ambiguous dispatched loopback cancellation clears it immediately; accepted headers preserve the fresh nonce and cancel only the owned stream.
- Preserved original response cleanup ownership, header/body deadlines, bounded buffering, generic512MiB cap and logout semantics. Caller listeners are removed on exit; private signal reasons are replaced with a fixed content-free error.
- Completed bytes are wiped at both the body-result and final caller handoff races when cancellation wins. Successful delivery remains backward compatible.
- Corrected existing profile dispatch fixtures to exact token/executed result and passkey assurance; exact-label byte/idempotency and nonce assertions retained.

## Test-first evidence

Commands below ran from apps/admin unless otherwise stated. RED output excerpts retain all failure classes and aggregate counts; long repeated default-reporter skipped/test listings were truncated by the tool output budget and are not represented as full raw logs.

1. Guard RED:
`node node_modules/vitest/vitest.mjs run src/api/profile-lifecycle-contract.test.ts`
Minimal pass-through typed guard skeletons intentionally exposed missing validation, avoiding missing-module/setup errors.
Output:46 tests;45 failed,1 passed. Rejection tests: "expected [Function] to throw an error". Included literal accepted-export, boolean-expiry and pending-delete examples; every missing/extra field, bad token/UUID, invalid expiry, null/array/primitive tested.
Same command GREEN:1 file passed;46 passed.

2. Facade result/paging RED:
`node node_modules/vitest/vitest.mjs run src/api/owner-console-client.test.ts -t 'profile|same-facade|invalid export|invalid delete'`
Output:41 tests;9 failed,4 passed,28 skipped. Both invalid mutation payloads resolved {state:'accepted'}; profilePage missing; read("profiles") published old-session data.
GREEN:
`node node_modules/vitest/vitest.mjs run src/api/owner-console-client.test.ts src/api/profile-lifecycle-contract.test.ts`
Output:2 files passed;87 tests passed (41+46).

3. Scoped cancellation RED:
`node node_modules/vitest/vitest.mjs run ../../tests/unit/admin/client.test.ts -t 'scoped download cancellation'`
Output:86 tests;11 failed,75 skipped. Already-aborted caller received artifact; queued/signing/dispatch/nonce/metadata/body cancellation stayed pending; no caller listener installed.
Same command initial GREEN:11 passed,75 skipped. Actual production transport, controlled promises and streams; no sleeps.
Coverage: already-aborted, queued download with third successor prevented from bypassing live first body, header behind control queue, pending proof signing, dispatched rejecting transport, dispatched late resolving transport, synchronous nonce acceptance, metadata handoff, pending error metadata, locked body, and completed successful delivery/listener removal.

4. Final caller handoff RED:
`node node_modules/vitest/vitest.mjs run ../../tests/unit/admin/client.test.ts -t 'final caller handoff|generated request options closed'`
Output:88 tests;1 failed,1 passed,86 skipped. Rejection succeeded but discarded completed bytes remained [1,2,3] instead of [0,0,0].
Same scoped command GREEN after discard callback:13 passed,75 skipped. Generated wire options reject misplaced signal; invalid scoped signal shapes reject without I/O.

5. Facade propagation regression RED (removed only forwarding argument temporarily):
`node node_modules/vitest/vitest.mjs run src/api/owner-console-client.test.ts -t 'propagates scoped download'`
Output:44 tests;2 failed,42 skipped. Actual fetch signal remained un-aborted (expected false to be true) for activation/logout variants.
Restored forwarding; covering GREEN:178 passed. Real facade consumes one download only, preserves metadata/bytes, enforces unchanged512MiB maximum, cancels stream, and uses fresh nonce for activation/logout. Synthetic activation intentionally returns failed_local_authority and makes no physical protection claim.

6. Generated profile bounds RED:
`node node_modules/vitest/vitest.mjs run src/api/owner-console-client.test.ts -t 'generated profile summary bounds'`
Output:45 tests;1 failed,44 skipped. Facade accepted profile_id:"invalid". Existing max100 guard already rejected101 rows.
Same command GREEN:1 passed,44 skipped. Valid decomposed Cafe label,128 non-BMP code points and spaces retained exactly.

7. Body-result handoff RED:
`node node_modules/vitest/vitest.mjs run ../../tests/unit/admin/client.test.ts -t 'body-result handoff'`
Output:89 tests;1 failed,88 skipped. Discarded completed bytes remained [1,2,3] instead of [0,0,0].
Scoped GREEN:14 passed,75 skipped.

## Final covering output

Command:
`node node_modules/vitest/vitest.mjs run ../../tests/unit/admin/client.test.ts src/api/owner-console-client.test.ts src/api/profile-lifecycle-contract.test.ts`

Exit:0
```text
RUN  v3.2.4 /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin

 ✓ src/api/profile-lifecycle-contract.test.ts (46 tests) 8ms
 ✓ ../../tests/unit/admin/client.test.ts (89 tests) 435ms
 ✓ src/api/owner-console-client.test.ts (45 tests) 403ms

 Test Files  3 passed (3)
      Tests  180 passed (180)
   Start at  00:00:34
   Duration  2.24s (transform 295ms, setup 596ms, collect 672ms, tests 846ms, environment 2.20s, prepare 386ms)
```

## TypeScript

Command from apps/admin: `node node_modules/typescript/bin/tsc --noEmit`

Exit:2. Full output:
```text
src/profile-download.ts(41,26): error TS2322: Type 'Uint8Array<ArrayBufferLike>' is not assignable to type 'BlobPart'.
  Type 'Uint8Array<ArrayBufferLike>' is not assignable to type 'ArrayBufferView<ArrayBuffer>'.
    Types of property 'buffer' are incompatible.
      Type 'ArrayBufferLike' is not assignable to type 'ArrayBuffer'.
        Type 'SharedArrayBuffer' is not assignable to type 'ArrayBuffer'.
          Types of property '[Symbol.toStringTag]' are incompatible.
            Type '"SharedArrayBuffer"' is not assignable to type '"ArrayBuffer"'.
src/profile-lifecycle.test.tsx(8,8): error TS2307: Cannot find module './profile-lifecycle' or its corresponding type declarations.
src/profile-lifecycle.test.tsx(74,33): error TS7006: Parameter 'listener' implicitly has an 'any' type.
src/profile-lifecycle.test.tsx(220,34): error TS2322: Type '"confirmed"' is not assignable to type '"passkey_verified"'.
```

These are shared in-progress Task2 paths; no owned-file typing errors reported. Root was informed. No unauthorized edits to fix other owners' files.

## Scoped ESLint

Command from worktree root:
`node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src/api/client.ts apps/admin/src/api/owner-console-client.ts apps/admin/src/api/profile-lifecycle-contract.ts apps/admin/src/api/owner-console-client.test.ts apps/admin/src/api/profile-lifecycle-contract.test.ts tests/unit/admin/client.test.ts --max-warnings 0`

Exit0; stdout/stderr empty.

## Frozen source/test SHA256

```text
263bec703a43f85d2ea8c5ba41963f5f9462970b21669a701adcbb90ca6b9ceb  apps/admin/src/api/client.ts
03e590110a9a5fd64d7ae4543db2de7d7770b62a8f9b8feef81934397862f8ed  apps/admin/src/api/owner-console-client.ts
daa99863b69dc89e2907d3fb82618790520592533a14281520b4bc4b20ae98ff  apps/admin/src/api/profile-lifecycle-contract.ts
2c4d74c76ff4f01e6f2eb5c3c88de498afdf21acc6d317cdf8dacd7d1072abab  tests/unit/admin/client.test.ts
683cd694d6e2f60e47f6d9fcec735e657331493c272e7dae7c3cfda98d8d78d1  apps/admin/src/api/owner-console-client.test.ts
287dbaacc6ce3c59ac800cb32bc701cd187a13a512767adcd994ab931ea4a862  apps/admin/src/api/profile-lifecycle-contract.test.ts
```

Only those six source/test paths and this report were edited by Task1. Source/test hashes are final; report excluded from self-hash.

## Self-review and limits

Checked queue-tail ownership against early caller rejection, signing-before-dispatch fencing, auth-clearing timing for late resolving transports, synchronous accepted-response cleanup ownership, nonce use after scoped body cancellation, caller listener cleanup and both completed-byte handoffs. Generic mutation branches and generated runtime option validation remain unchanged. Existing75 low-level tests cover unchanged deadline, auth, logout, metadata, framing and bounds mechanisms alongside14 new scoped tests.

No unresolved Task1 functional finding. Whole-admin typecheck and broad UI/build gates remain root responsibilities while Task2 is in progress. This is offline synthetic transport evidence, not browser/installed/physical acceptance. RED output is abridged as explicitly noted above.

## Task 1 v2 review correction — frozen 2026-09-21

Status: DONE_WITH_CONCERNS (remaining Minor test-maintenance observation only). Supersedes v1 hashes and earlier in-progress TypeScript caveat; whole-admin TypeScript now passes.

Read the full Task1 review-v1 report and verified the generated AcceptedOperationView.state union at generated/admin-v1.ts11162. The Important finding was valid: the runtime guard guaranteed executed but its public alias retained accepted|pending|external_pending|executed. ProfileDeleteResult now refines the generated response with & {state: "executed"}; generated-derived operation_id and all runtime behavior remain unchanged.

Added an actual TypeScript regression test: expectTypeOf(result.state).toEqualTypeOf<"executed">(), a direct literal assignment, and a @ts-expect-error pending-state assignment. These checks fail under tsc against v1 and pass after the refinement. The type assertion also remains exercised by the ordinary Vitest selection; Vitest alone is not represented as compile-time evidence.

### Compile-time RED: full command/output

From apps/admin:
`node node_modules/typescript/bin/tsc --noEmit`

Exit2:
```text
src/api/profile-lifecycle-contract.test.ts(11,46): error TS2344: Type '"executed"' does not satisfy the constraint '"Expected: literal string: executed, Actual: literal string: pending" | "Expected: literal string: executed, Actual: literal string: accepted" | "Expected: literal string: executed, Actual: literal string: external_pending"'.
src/api/profile-lifecycle-contract.test.ts(12,11): error TS2322: Type '"executed" | "pending" | "accepted" | "external_pending"' is not assignable to type '"executed"'.
  Type '"pending"' is not assignable to type '"executed"'.
src/api/profile-lifecycle-contract.test.ts(13,5): error TS2578: Unused '@ts-expect-error' directive.
```

### Compile-time GREEN

From apps/admin:
`node node_modules/typescript/bin/tsc --noEmit`

Exit0; stdout/stderr empty. Unlike v1, no shared-path diagnostics remain at this verification snapshot.

### Minor timing improvement and remaining observation

Replaced the facade activation/logout tests' fixed60-microtask loops with a deferred stream-pull milestone, using highWaterMark0 so the milestone occurs only when the actual download reader requests bytes. Cancellation completion is awaited directly before signal/auth/next-control assertions.

The low-level cancellation tests retain the reviewed fixed50-microtask drains. They explicitly assert the transport/stream/nonce/queue boundary after each drain and have genuine RED evidence. Rewriting the suite's final promise-handoff instrumentation and prompt-settlement probes is broader than the executed-type correction; retaining those reviewed tests avoids changing the established race scenarios in this small correction wave. This is an acknowledged remaining Minor maintenance issue, not a claimed resolution or a production timing dependency. No production sleeps/drains were introduced.

### Covering GREEN: full command/output

From apps/admin:
`node node_modules/vitest/vitest.mjs run ../../tests/unit/admin/client.test.ts src/api/owner-console-client.test.ts src/api/profile-lifecycle-contract.test.ts`

Exit0:
```text
RUN  v3.2.4 /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin

 ✓ src/api/profile-lifecycle-contract.test.ts (47 tests) 7ms
 ✓ src/api/owner-console-client.test.ts (45 tests) 378ms
 ✓ ../../tests/unit/admin/client.test.ts (89 tests) 471ms

 Test Files  3 passed (3)
      Tests  181 passed (181)
   Start at  00:06:33
   Duration  4.00s (transform 362ms, setup 1.26s, collect 668ms, tests 856ms, environment 5.15s, prepare 1.15s)
```

### Scoped ESLint GREEN

From worktree root:
`node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src/api/client.ts apps/admin/src/api/owner-console-client.ts apps/admin/src/api/profile-lifecycle-contract.ts apps/admin/src/api/owner-console-client.test.ts apps/admin/src/api/profile-lifecycle-contract.test.ts tests/unit/admin/client.test.ts --max-warnings 0`

Exit0; stdout/stderr empty.

### Frozen v2 hashes: full command/output

From worktree root:
`shasum -a 256 apps/admin/src/api/client.ts apps/admin/src/api/owner-console-client.ts apps/admin/src/api/profile-lifecycle-contract.ts tests/unit/admin/client.test.ts apps/admin/src/api/owner-console-client.test.ts apps/admin/src/api/profile-lifecycle-contract.test.ts`

Exit0:
```text
263bec703a43f85d2ea8c5ba41963f5f9462970b21669a701adcbb90ca6b9ceb  apps/admin/src/api/client.ts
03e590110a9a5fd64d7ae4543db2de7d7770b62a8f9b8feef81934397862f8ed  apps/admin/src/api/owner-console-client.ts
422532f329f6d76d22658312882d7f30869c9cc5c472059cbcc4ebf6b357c2d9  apps/admin/src/api/profile-lifecycle-contract.ts
2c4d74c76ff4f01e6f2eb5c3c88de498afdf21acc6d317cdf8dacd7d1072abab  tests/unit/admin/client.test.ts
d10e3fdf5e467e0b566e3e7fc6146ba16e0d57d657d7fb44618841e8d3367708  apps/admin/src/api/owner-console-client.test.ts
9137925808e84150332a867b8482d474f7fd8fedda4e3e8892df7a9b5ee8084f  apps/admin/src/api/profile-lifecycle-contract.test.ts
```

v2 changed only profile-lifecycle-contract.ts, profile-lifecycle-contract.test.ts, owner-console-client.test.ts, and this appended report. The other three owned source/test hashes remain byte-identical to v1. No other-owner edits or Git/install operations. Source/test files frozen for root independent rereview.

