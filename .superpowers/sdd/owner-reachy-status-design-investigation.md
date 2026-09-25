# Owner Reachy status GET: source investigation

Date: 2026-09-21. Scope: remaining read-only owner Reachy projection. This is an
investigation report, not an implementation or an approved final design. The
accepted current-session snapshot/revalidation contract is unchanged. No runtime,
tests, dependencies, listeners, hardware, or external services were exercised.

## Settled source facts

1. The production container owns the supervisor and current-session channel as
   exact process-lifetime object references. It rejects partial installation of
   its nine Reachy components; either the complete set exists or none exists.
   See [container assignment](../../apps/core/src/tuntun_core/bootstrap/container.py#L2103)
   and [complete-set validation](../../apps/core/src/tuntun_core/bootstrap/container.py#L2141).
   The build branch creates the supervisor/channel only for owned transport;
   its fallback `reachy` object is not evidence of authenticated owned transport:
   [construction and absence](../../apps/core/src/tuntun_core/bootstrap/container.py#L2368).
2. Supervisor `ready` means only that disconnect failure codes and the restart
   latch are clear. It has neither authenticated-session evidence nor a state
   timestamp. Its supported latch only accumulates failures:
   [supervisor](../../apps/core/src/tuntun_core/adapters/reachy/session.py#L186).
3. `snapshot()` observes the channel-owned token under its lock; `revalidate()`
   checks exact token identity and rejects withdrawal/drain. A token does not
   expose expiry, health, device capability, or last-transition wall time:
   [snapshot type](../../apps/core/src/tuntun_core/adapters/reachy/current_session.py#L12),
   [snapshot/revalidate](../../apps/core/src/tuntun_core/adapters/reachy/current_session.py#L161).
   In particular, the channel supplies no heartbeat-age or credential-expiry
   measurement for this GET; do not invent one or inspect the session internals.
4. Clear, publication-generation reopening, authority withdrawal, drain, and
   withdrawal followed by republishing invalidate old tokens. Republishing the
   same device/session after withdrawal creates a new token:
   [channel transitions](../../apps/core/src/tuntun_core/adapters/reachy/current_session.py#L82),
   [republish](../../apps/core/src/tuntun_core/adapters/reachy/current_session.py#L111),
   [existing transition coverage](../../tests/integration/reachy/test_production_composition.py#L802).
5. Privacy is optional in production composition. When installed, the existing
   `privacy_post_response.authority` is the same authority created and passed
   into other production subsystems; absence is not proof that privacy is open:
   [runtime ownership](../../apps/core/src/tuntun_core/bootstrap/container.py#L1331),
   [construction](../../apps/core/src/tuntun_core/bootstrap/container.py#L2255).
   `state_snapshot()` atomically observes `process_epoch`, `closed`, `generation`,
   and `raw_word`; it supplies no wall-clock transition timestamp or Reachy
   acknowledgement: [authority snapshot](../../apps/core/src/tuntun_core/services/privacy/authority_store.py#L94),
   [atomic observation](../../apps/core/src/tuntun_core/services/privacy/authority_store.py#L162).
6. Privacy re-open changes the closed bit but does not increment generation;
   close increments generation until exhaustion. Therefore compare epoch and
   raw word, not generation alone, when bracketing a read:
   [native close](../../packages/privacy_atomic/src/tuntun_privacy_atomic/_native.c#L96),
   [native reopen](../../packages/privacy_atomic/src/tuntun_privacy_atomic/_native.c#L158).
7. The current reader builder receives no Reachy/privacy sources and installs
   the unavailable reader: [builder inputs](../../apps/core/src/tuntun_core/bootstrap/owner_read_views.py#L27),
   [unavailable port](../../apps/core/src/tuntun_core/bootstrap/owner_read_views.py#L105).
   Its caller already owns one shared passkey authority:
   [owner composition](../../apps/core/src/tuntun_core/bootstrap/owner_mutations.py#L100).

## Proposed small GET-only DTO choice

Introduce `OwnerReachyStatusView` for GET `/reachy`; leave `ReachyView`,
`GestureTestRequest`, gesture mutation behavior, and mutation result DTOs intact.
The existing `ReachyView` demands a real `updated_at` and mutually exclusive
`ready`/`privacy_blocked` flags. Consequently it cannot represent unknown privacy
or degraded transport alongside closed privacy without losing facts:
[legacy shape](../../apps/core/src/tuntun_core/api/operational_dtos.py#L108).

Minimal useful GET fields:

| Field | Proposed closed shape and meaning |
| --- | --- |
| `transport_configured` | `bool`; complete installed owned transport versus confirmed absence |
| `transport_ready` | `bool \| null`; actual supervisor latch; null when absent or unreadable |
| `authenticated_session_available` | `bool \| null`; true only for a revalidated channel-owned token, false only for a directly observed unavailable channel, null for absent source or an indeterminate observation |
| `privacy_closed` | `bool \| null`; actual authority observation; null for absent/unreadable/unstable authority |
| `state` | Existing five literals, derived exclusively by the table below |
| `observed_at` | Strict aware UTC observation-completion timestamp; explicitly not an update/transition time |
| `gesture_tests` | Existing closed presentation registry, if preserving current GET presentation is desired |

`ready` is redundant with `state == "ready"`; omit it from the new minimal shape.
If compatibility requires it, derive it and validate it, never accept an
independent claim. Avoid naming the independent privacy fact `privacy_blocked`:
closure is not proof that Reachy acknowledged a stop or that closure is the only
obstacle. There is no need for `updated_at: null`, device IDs, session objects,
generation/epoch/raw-word exposure, diagnostic strings, or new health calls.
The static [gesture registry](../../apps/core/src/tuntun_core/api/operational_dtos.py#L297)
does not establish availability or authorize gesture execution.

GET response type changes must follow the existing route/port/schema generation
seams: [reader type](../../apps/core/src/tuntun_core/api/owner_reads.py#L78),
[GET route](../../apps/core/src/tuntun_core/api/routes/owner_reads.py#L168),
[route contract](../../apps/core/src/tuntun_core/api/route_contract.py#L188).
The adjacent gesture POST contract already has separate request/response DTOs.

## Proposed exhaustive state table

Apply first matching row. `?` means unknown/null; `any` includes unknown. Every
row retains all independently observed fields, including `privacy_closed=true`
when the summary state is degraded/unavailable/not configured.

| Complete transport installed | Supervisor ready | Session available | Privacy closed | Summary |
| --- | --- | --- | --- | --- |
| no | null | null | any | `not_configured` |
| yes | false | any | any | `degraded` |
| yes | true or ? | false or ? | any | `unavailable` |
| yes | ? | true | any | `unavailable` |
| yes | true | true | ? | `unavailable` |
| yes | true | true | true | `privacy_blocked` |
| yes | true | true | false | `ready` |

Thus privacy does not hide a known transport failure or a missing session, and
an unknown privacy authority never permits `ready`. A closed privacy fact can be
shown even when no transport is configured. `not_configured` describes this
process's installed owned transport, not physical robot existence, pairing state,
or network reachability. `degraded` is reserved here for the positively observed
failed supervisor latch; source-read errors remain unknown/unavailable.

Partial source composition is an invalid bundle, not a successful
`not_configured` response. Validate it at construction and fail closed if it is
somehow encountered later. This follows the existing container invariant rather
than adding a new configuration authority. A frozen source bundle should retain
the exact supervisor/channel/privacy references supplied from that container;
the existing [provider source bundle](../../apps/core/src/tuntun_core/bootstrap/owner_provider_budget_sources.py#L15)
is a suitable composition pattern. Do not infer presence from health probes or
default-construct a new authority.

## Observation, authority, clocks, and races

Reuse the already composed `ProductionOwnerPasskeyAuthService` and injected
`ClockPort`. For a directly callable reader, enforce exact owner context and
household before source access, perform current-authority checks through
`require_current_in_uow`, and rollback read transactions. These checks cover
owner/profile/session generations, revocation, loopback mode, and expiry:
[passkey authority](../../apps/core/src/tuntun_core/services/auth/owner_passkeys.py#L360),
[session repository](../../apps/core/src/tuntun_core/adapters/sqlcipher/owner_auth_repositories.py#L1438).
Do not hold a SQL transaction while awaiting the channel lock.

The best nearby clock/publication pattern is the provider/budget reader's
strict UTC `_utc`, rejecting backwards `_later`, exact authority/context check,
and final expiry boundary:
[clock checks](../../apps/core/src/tuntun_core/adapters/sqlcipher/owner_provider_budget_views.py#L117),
[authorization](../../apps/core/src/tuntun_core/adapters/sqlcipher/owner_provider_budget_views.py#L180),
[publication expiry](../../apps/core/src/tuntun_core/adapters/sqlcipher/owner_provider_budget_views.py#L341).
Only the generic time/expiry principles apply; Reachy has no provider month,
price, FX, or review expiry boundary. Do not clamp a backwards clock, substitute
authentication time for observation time, or use privacy monotonic time as UTC.

A bounded read sequence can authorize, capture privacy/supervisor observations
around the channel snapshot, reauthorize after awaited work, then revalidate a
positive session token and take final synchronous privacy/supervisor/UTC checks.
Compare both brackets; retry the complete source observation at most once on a
changed token or changed privacy/supervisor bracket. This retry count is a small
implementation choice, not a new authority. After repeated change, report the
affected fact as unknown and derive the conservative summary, or fail the read
if a coherent set of remaining facts cannot be established. Never combine a
stale positive token with a newer privacy observation and claim ready.

Specific boundary cases that the final design should cover:

- **Session replacement:** `revalidate(old)` failure does not prove no session.
  A different authenticated session may already be current. Re-snapshot and
  validate it, or use null; only the exact unavailable result of `snapshot()`
  establishes false at that observation. Do not inspect private channel fields.
- **Initially absent session:** there is no absence token in the accepted API.
  A false observation is valid as of the snapshot attempt, but is not a lease
  preventing immediate publication. Re-sample after awaited authorization if
  claiming final reader observation. This does not require changing the channel.
- **Privacy transitions:** bracket with `state_snapshot()` observations including
  epoch/raw word. A closed-to-open transition can keep generation unchanged;
  comparing only closed booleans can miss an intervening close/reopen cycle.
  Re-read instead of using `require_open()`, which would discard the closed fact.
- **Cancellation:** propagate `asyncio.CancelledError`; never convert it to a
  normal unavailable/unknown response. Channel reads only await their existing
  lock. They need no task creation, executor, shielding, listener, or network
  probe. The route helper already catches `Exception`, not `BaseException`:
  [exact-model helper](../../apps/core/src/tuntun_core/api/owner_reads.py#L285).
- **Expiry during await/rollback:** read the clock after terminal awaited work
  and require `authenticated_at <= now < min(idle, absolute expiry)`, as the
  nearby reader does. Check backwards/invalid UTC on every sampled boundary;
  source failure does not authorize bypassing owner checks.
- **Post-reader route await:** the exact-model helper awaits owner-principal
  revalidation after the adapter returns. Therefore `observed_at` means an
  observation made before that await, not a guarantee that Reachy/privacy still
  has the same state when bytes are sent. Existing principal revalidation also
  samples time before its awaited UoW work:
  [route ordering](../../apps/core/src/tuntun_core/api/owner_reads.py#L285),
  [principal revalidation](../../apps/core/src/tuntun_core/services/auth/owner_passkeys.py#L345).
  If strict expiry-at-route-return is required, a synchronous final clock/expiry
  check after that await is a targeted route-boundary refinement. Preserve the
  actual authority revalidation; timestamp checking cannot replace it. No finite
  status GET can promise continued future transport availability.

## Decisions versus authority changes

Routine proposed choices are the dedicated GET DTO/name, nullable independent
facts, precedence table, observation timestamp, bounded retry policy, and exact
source-bundle plumbing. They are read-only projection choices within the stated
preapproved small-change scope; no additional authority approval is implied.

No new authority is needed for this observed-state GET. A persisted
last-transition history, Reachy-specific privacy acknowledgement/physical-stop
proof, a guarantee spanning independently mutable components through HTTP
publication, or readiness proven by a live robot/credential/heartbeat probe would
require broader ownership or protocol work. None is required by the proposal.

The remaining uncertainty is a product wording/contract choice: whether clients
want the single summary plus independent facts proposed here, or only independent
facts. The source and accepted channel API already suffice for either as an
explicitly timestamped observation. Root owns the final design and plan.
