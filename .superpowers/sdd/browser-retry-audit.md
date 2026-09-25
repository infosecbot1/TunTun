# Browser mutation retry audit

Read-only inspection, 2026-09-20. No application edits, network, dependency installation, database access, or test execution. Only this requested report was written.

## Existing behavior

- `apps/admin/src/api/client.ts:1205` generates a new key on every `mutate` invocation. The canonical payload snapshot, materialized path, key, and later grant remain local variables. Lines 1228–1270 preserve the same key and payload across preparation, one 428, exact prepared-ID step-up callback, and one execution POST. There is no retained operation object, retry method, returned retry handle, or operation registry. Public mutation payloads cannot supply their own key/grant.
- A normal HTTP 503 with a fresh proof nonce leaves the client authenticated. `apps/core/src/tuntun_core/api/routes/profiles.py:173` returns `503 {"detail":{"code":"profile_mutation_external_pending"}}` for reconciliation-pending execution. However, `client.ts:2394` only reads a top-level string `status` into `TuntunHttpError.code`, so this response currently becomes status 503/code null. Other 503 responses cannot safely be treated as this particular pending state.
- `apps/admin/src/api/owner-console-client.ts:505,652` forwards each UI mutation to a fresh low-level `mutate` call. Its current route switch does not expose profile export/delete; the low-level client does register them. The named `requestPreparedStepUp` symbol is absent; the corresponding implementations are `completeStepUp` (owner-console-client.ts:392) and `requestStepUpGrant` (app.tsx:543).
- `apps/admin/src/app.tsx:508` invokes `adminClient.mutate`; success shows preparedAccepted, and any caught failure after the factor dialog closes shows preparedFailed. It neither inspects HTTP error classification nor keeps a retry handle. A repeated action starts a new mutation/key and a fresh factor ceremony.
- Lost transport responses differ materially from explicit pending HTTP responses. `client.ts:1333` clears authentication for transport rejection, invalid transport responses, and missing/reused loopback nonce; `:1146` clears it on deadline expiry. A lost response is therefore ambiguous and cannot be retried by the retained client. The wrapper's `isAuthenticated()` tests whether its client reference is non-null, so it can temporarily report true even after that underlying client's authentication was cleared.
- Backend resumption already exists. `apps/core/src/tuntun_core/api/mutations.py:363` looks up execution by original admin-session ID and key, validates intent commitment and principal epochs, and requires the original grant. An `external_pending` row resumes its stored claim (or finalizes its durable receipt), without a second domain execution/grant consumption; `executed` returns the exact stored receipt. `_require_record_scope` at :671 includes admin session, owner/profile/session generations, access mode, and LAN generation. Reauthentication creates a different session and is not an authorized transparent replay mechanism.
- Export replay has a separate lifetime boundary: integration coverage expects the same one-time download result before redemption, but mutation replay after download redemption returns 403. A retry UI must not promise a reusable download or silently restart export after consumption.

## Accepted design

- Execution plan C12, lines 6660–6691 and 7402, explicitly requires durable external-claim resumption without second grant/effect and exact-scope receipt replay after a lost final response. Lines 6890 and 7356–7402 specify server persistence and replay authority.
- C15, lines 9155–9229, expressly defines one key across null-grant preparation, 428, prepared-ID factor, and a **single unchanged-payload retry**. Its sample returns the request promise and defines no handle or recovery UI.
- Anchor design `docs/superpowers/specs/2026-08-27-tuntun-phase1-anchor-design.md:355–357` specifies exact action/session binding, same-key retry, and no browser-authored authority. It does not define durable browser recovery, cross-session replay, polling, or a mutation-status endpoint.
- C14 covers download authentication/lifetime and C15 requires credentials in memory only; neither supplies a browser lost-response recovery protocol. C17's “idempotent 428/step-up/retry dispositions” refers back to C15 rather than defining an additional operation handle.

## Smallest bounded approach

For explicit `external_pending` responses received while the original session remains valid, introduce an opaque in-memory operation handle owned by the client that retains the canonical request snapshot, key, materialized route, prepared ID, and granted ID. An explicit Retry control would resend the exact execution request through the normal fresh-proof/nonce queue, never create a new key or acquire a second grant. Expose only a bounded recognized pending error classification and a handle, not arbitrary caller-authorable envelope fields. Invalidate the handle on clear/logout/session replacement; reject handle use after authority/generation change and prevent overlapping retry sends. Clear completed or abandoned handles and do not store them in browser persistence.

This is a proposal beyond the exact C15 surface, not an already accepted API/UX contract. A narrow download-boundary fix need not include it.

Decisions requiring the main task's scope/design resolution:

1. Whether this increment adds explicit same-session pending retry, merely reports pending honestly, or defers recovery UX. The accepted plan does not select an API shape, user-facing copy, polling behavior, or retention policy for this feature.
2. Whether true lost-response recovery is in scope. Keeping an in-memory handle cannot repair a cleared proof session. Supporting recovery after reauthentication needs an explicitly designed authenticated reconciliation/status flow and new server authority semantics; weakening current session clearing or replay scope is not an incidental client fix.
3. Which registered mutations expose retryable pending states. Do not reinterpret every 503/timeout as safe same-session retry or silently retry one-time download redemption.

## Evidence and tests

Existing relevant tests (inspected, not run):

- `tests/unit/admin/client.test.ts:485`: one key and unchanged payload across prepared 428; :542 exact profile label bytes; :740 payload snapshot isolation; :1785 ambiguous failure clears session; :1824 onward hung signer/transport/body deadline behavior; :2043 malformed grant; repeated 428 fails closed around :2108.
- `tests/unit/api/test_owner_mutation_coordinator.py:900`: committed external claim resumes without domain reexecution; :959 exact executed receipt replay. These use the original context/key/grant.
- `tests/integration/storage/test_owner_profile_mutations.py:76` parametrized lifecycle test, assertions at :388–425: 503 pending stores external_pending with consumed grant and no receipt; same-body retry succeeds; exact replay matches; consumed export token cannot be reminted through replay.

If implementing the proposed bounded retry feature, add tests proving recognized nested pending-code parsing, retained exact key/payload/grant/path across explicit retry, fresh transport proof per send, no repeated factor prompt, distinct operations receiving distinct keys, edited intent not mutating a retained handle, one in-flight retry per handle, clearing/session replacement invalidation, no persistent browser storage, generic 503 rejection, and explicit UI pending/retry/success states. Preserve the existing ambiguous-response session-clearing tests. Cross-session recovery would require separate contract and integration tests; it is not covered by same-session retries.
