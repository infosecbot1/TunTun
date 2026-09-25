# Provider native privacy admission

2026-09-21. Internal Phase 1 integration under the owner's preapproved small-change
authority. Full Phase 1 and the privacy-status projection remain unfinished.

## Evidence and intended outcome

The Phase 1 anchor section 13 requires synchronous native closure before the first
await, preventing new cloud authorizations independently of durable reconciliation.
`ProductionContainer.build` creates that authority when the privacy runtime is
enabled, but does not pass it to the generic route authorizer. The authorizer
checks SQL privacy receipts only. `ProviderGateway` also awaits claim/accounting
and network-start bookkeeping without rechecking native authority. Source trace:
`.superpowers/sdd/privacy-provider-dispatch-trace.md`.

This increment binds the generic cloud STT/reasoning/TTS route lifecycle to the
same exact native store already owned by the production privacy runtime. It does
not switch on a currently disabled runtime, commission any device, or claim that
all media admission, active transport cancellation or physical stop is integrated.

## Alternatives

1. Add a SQL privacy flag: rejected because persistence is asynchronous and cannot
   provide the required immediate closure or process epoch fencing.
2. Check only `require_open()` at route entry: rejected because awaits can cross
   closure and close/reopen can revive old work.
3. Bind epoch/generation/raw word at issuance, retain the binding durably, check it
   at consumption, and carry its process-local permit to gateway invocation:
   selected. This reuses existing authority and preserves the current SQL gates.

## Contract

- The public route DTO and HTTP API do not change. The private persisted route
  envelope gains optional `privacy_binding: RoutePrivacyBindingV1 | None`.
- `RoutePrivacyBindingV1` contains exact `process_epoch: UUID` and canonical ASCII
  decimal strings `generation` and `raw_word`. The generation is in
  `1..GENERATION_MAX` and the raw word in `0..2**64-1`; reject signs, whitespace,
  leading zeroes (except raw word "0"), exponents, non-ASCII digits and overflow.
  Native values are integers, but RFC 8785 safe JSON integers cannot represent
  the full native range. Decimal strings preserve that range without weakening
  the shared contract normalizer. The binding is immutable/strict; only an open
  exact native snapshot may mint a usable permit. Compare exact canonical strings
  with `str(snapshot.generation)` and `str(snapshot.raw_word)`.
- `RoutePrivacyPermit` is an immutable in-process pair of the exact
  `PrivacyAuthorityStore` and that binding. `require_current()` performs a fresh
  synchronous load and rejects closed state or any epoch/generation/raw-word
  mismatch with `PermissionError("route_invalidated:privacy")`. It performs no
  database/filesystem/network operation and never reopens authority.
- `RouteAuthorizationService(..., privacy_authority=None)` preserves the existing
  explicitly unbound composition. A non-None argument must be an exact native
  store. Production passes the actual store when privacy is enabled. No new store,
  inferred feature absence, success cache, or fallback authority is introduced.
- A bound authorizer rejects legacy/unbound persisted routes. An unbound authorizer
  rejects bound routes. A different process epoch or generation cannot consume a
  prior route even if the store is currently open.
- Authorization captures its permit before the first await, checks it in the
  final SQL writer before issuance, and after commit AND async context exit before
  returning the route. A closure during commit may leave a durable stale route,
  but no usable authorization is returned and consumption remains fenced.
- Consumption captures current authority before its first await, compares the
  stored binding, rechecks in the final SQL writer, and after commit AND context
  exit. It returns `RoutePrivacyPermit | None`; bound consumers receive the exact
  retained permit, not a fresh lease that could revive stale work.
- Gateway carries this return value through claim/accounting awaits and checks
  it immediately before and after `mark_network_invocation_starting`, before
  invoking the supplied send callback or entering the supplied stream context.
  Non-None values must be exact permits. No extra await lies between the final
  check and callback invocation. Preclaimed controlled-search behavior is preserved.
- If dispatch fencing fails after the provider call was claimed, existing durable
  conservative terminalization still runs. Do not invent never-sent proof, refund
  evidence or successful cleanup receipts from the privacy check.

This establishes the generic gateway invocation boundary, not atomicity with an
arbitrary callback's later socket write. Active transport registration/closure and
transport-internal awaits remain required subsequent privacy integration. No
claim of seven-domain coverage, complete Privacy Shield or home readiness follows.

## Verification and preservation

Use real native stores and private SQLCipher route fixtures; external providers,
keys and devices remain synthetic. Test open, closed, closure during awaited work,
close/reopen, cross-epoch, missing binding, final UoW exit, and both gateway send
and stream paths. Assert zero transport callbacks when fencing rejects, durable
one-use semantics, unchanged SQL receipt/consent/budget checks, and unchanged
explicitly unbound behavior. Prove actual production-store identity with a
container composition test. Observe RED before production edits, independently
review source and run covering integration/static gates before acceptance.

No Git writes, installation, downloads, new dependencies, live network/listeners,
browser, SSH, VPN, Reachy/provider operations, recording, installed DB, Keychain,
credentials or commissioning. Preserve all 359 pre-existing dirty paths except
scoped overlaps. Use `apply_patch`; use the unique privacy-provider-admission
baseline for review. All work remains uncommitted.

## Acceptance

- [x] Native route binding and gateway fencing independently reviewed.
- [x] Exact production store wired and authenticated production fixture verified.
- [x] Covering tests/statics and preservation audit accepted.
