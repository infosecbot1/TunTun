# Commissioning public exchange: concrete design input

Source-only proposal, 2026-09-23; no implementation or qualification claim.
Read both authority-map and durable-authority-root-review inputs in full.
Five accepted DTOs in `packages/contracts/src/tuntun_contracts/reachy_commissioning.py`
remain unchanged. Paths below are repository-relative; new files are proposals.

## Production path and trust boundary

Add Mac `reachy commission` / `recommission` to existing
`apps/core/src/tuntun_core/cli/commands/reachy.py` (command group at :95 onward).
Its installed composition selects current owner/session and existing A0.5 target,
opens one pinned SSH exchange, collects Mac observations, then executes exact owner
approval/presence consumption and durable reservation through the existing UoW.
It remains running to service Edge-originated public issuer requests.

Physically invoked Edge CLI remains the sole fresh ceremony entrypoint:
`apps/edge/src/tuntun_edge/cli/reachy_commission.py:24,45` keeps SSH-environment and
stdin/stderr TTY rejection before prompting/composition. Add OS console-session,
controlling-terminal and login-origin verification in live collection: stripping
SSH environment and allocating a PTY must not turn remote execution into presence.
The helper never invokes this CLI, prompts for a code, or issues a physical proof.
`bootstrap/commissioning.py:75` must actually construct repository, generator,
live ceremony/proof consumer and exchange-backed issuer; do not leave it failing
closed while declaring a detached helper complete.

## Closed SSH mode

Add only `commissioning_exchange` to both closed verb sets
(`adapters/reachy/ssh_forced.py:126`, `scripts/reachy_a05_forced_dispatcher.py:188`).
Core paths abbreviated here are under `apps/core/src/tuntun_core/`.
Use `SshForcedCommandBridge.spawn` exact repository expectation/lease (:775),
existing pinned argv (:344,376), and dispatch envelope commissioning ID/state
generation. No shell command, arbitrary executable, address, path, or argv payload.
Dispatch payload has exact keys `{exchange_version:1, attempt_id:UUID,
session_id:UUID, mac_nonce:base64(32 bytes), operation:commission|recommission|revoke,
request_sha256:sha256|null, current_endpoint_sha256:sha256|null,
current_generation:uint|null, target_generation:uint, mode:new|resume}`.
Enforce operation-specific nulls and target arithmetic independently at each end.
Distinguish A0.5 deployment generation from WSS credential generation throughout.

Declare fixed module `tuntun_edge.transport.commissioning_exchange_helper` in a
new manifest `commissioning_exchange_entrypoint`. Extend bundle builder
`scripts/build_reachy_a05_bundle.py:149`, manifest validation (:1486 in dispatcher),
and `_prepare_active_entrypoint_handoff` (:942), including existing pinned
interpreter, executable FD, sealed import snapshot, manifest/runtime identity,
and launch acknowledgement. Old bundles lacking this entrypoint reject this verb.
Ready acknowledges actual child launch, not ceremony or hardware readiness.
Add duplex exemption at `ssh_forced.py:1033`; stdin remains open until terminal
acknowledgement. Keep ordinary dispatcher 4 KiB response bounds unchanged.
Retain spawn lease through SSH authentication; use revalidation at admission and
before authorization/mutation, not an unbounded repository lock during attendance.

## Framing and limits (proposed internal defaults)

New commissioning framing uses its own magic `TTCM`, version 1, big-endian fixed
prefix carrying kind, body length, directional uint32 sequence and session UUID;
reuse parser/guard techniques, not audio kinds, from
`packages/contracts/src/tuntun_contracts/poc/framing.py:19` onward.
Body is canonical strict JSON, closed discriminated schemas; reject duplicates,
unknown fields/kinds, direction/order violations, noncanonical identifiers,
oversize prefix lengths before allocation, sequence replay/wrap and trailing data.
Each message includes `attempt_id`, `binding_sha256`, `rpc_id`, and reply-to where
applicable. Binding commits full canonical request, operation, old endpoint/state
digests, target generation, both nonces, session, SSH target/principal/host pin,
A0.5 generation, bundle/manifest/runtime/helper and ceremony executable digests,
boot ID, and eventually the two-host observation transcript digest.
Evidence commitment replaces provisional binding once, before owner authorization;
no later mutation or request substitution is legal.

Maximum body 64 KiB; certificates/CSRs individually 16 KiB, evidence message 32 KiB;
256 total frames and 2 MiB each direction including heartbeats. One in-flight RPC,
no multiplexing/chunked uploads, no compression. Partial frame/read/write deadline
5 s; launch and authenticated local join deadline 30 s/120 s respectively.
Heartbeat every 5 s, loss after 15 s; RPC work deadline 30 s; whole attempt 15 min
monotonic hard cap. Bounded collection progress can heartbeat but cannot extend
hard deadlines. User approval occurs after qualification; its existing 60 s
receipt expires normally. Shutdown grace 2 s then terminate/reap helper/SSH.
EOF, timeout or cancellation stops authorization and new mutations; reconcile
already-started durable operations before reporting their outcome.

## Reachy-local rendezvous and precise limits of authentication

Use Linux AF_UNIX SOCK_STREAM at fixed `/run/tuntun/reachy-commissioning/exchange.sock`.
Installer provisions private directory 0700 to the configured non-root Reachy UID;
socket 0600, no TCP port, environment-selected root, discovery or arbitrary path.
Helper owns listener, directory-FD-relative lock and single-session slot. Reject a
second live listener/ceremony; remove stale socket only under exclusive lock after
validating type/UID/inode and absence of its owning process. Unlink exact owned
socket on exit; both participants stop on peer exit. Never use PID alone as liveness.

Each peer obtains SO_PEERCRED and pins UID/GID/PID plus pidfd/process start identity;
inspect `/proc` executable, command role, boot, controlling TTY/login session and
loaded generation binding against approved installed manifest. Python `/proc/exe`
identifies only interpreter: module argv/digest and sealed import provenance also
need binding; argv is not cryptographic process attestation. Helper must descend
from the validated forced-dispatch launch; ceremony must have local login provenance.
Use fresh Edge nonce plus Mac nonce challenge/response and exact session/binding
on local join; never accept a socket-file token or caller boolean as physical proof.
Reject unsupported peer/session inspection and unverifiable console origin.

These checks authenticate OS credentials and constrain accidental/other-UID callers.
They DO NOT defend against hostile arbitrary code already running as the trusted
Reachy UID: that UID owns the socket/state/keys and may impersonate processes, copy
tokens, or modify writable code. Python private markers are not a security boundary.
No claim of same-UID-resistant attestation follows from nonce, HMAC, SO_PEERCRED or
process inspection. Current owner-only stores already have this trust limitation
(`transport/commissioning_repository.py:160,360`; dispatcher owner directories).
Root/installer is also trusted, but app/helper never gains root or general sudo.
If policy requires isolation from malicious same-UID code, adopt a distinct service
UID and narrowly privileged OS broker for console/installer observations, with
root-owned immutable executable policy and protected signing capability. That is
a major deployment/trust-policy change; do not silently introduce or pretend it.

## Operations and consumers

`open`/`joined`: session nonces and immutable binding described above; only helper
reports observed peer provenance. `collect`: Mac sends its typed route/L2/topology
observations; Edge ceremony sends typed local account, SSH-policy/authentication,
privilege, runtime/import-closure, boot/capability, DHCP/topology and physical-code
consumption evidence. No raw code, key, private handle or arbitrary command crosses.
Evidence schemas must name collector/version, observation times and exact checked
values; static descriptor booleans are insufficient. Privileged unreadable SSH or
installer facts require a narrow authenticated observation source or fail closed.
`authorize`: Mac returns durable attempt identity/transcript commitment only after
exact owner/session/action/presence transaction; this is not hardware assurance.

Edge issuer RPC mapping consumes existing port at `transport/commissioning.py:673`:
- `begin {request:ReachyCommissioningRequestV1,generation}` -> CorePublic DTO.
- `complete {prepared:CorePublic DTO,reachy_material:GeneratedReachy DTO}` -> Issued DTO.
- `activate {generation,endpoint:ReachyCoreEndpointV1,publication_receipt}` -> exact ack.
- `abort {generation,staged_material_digest}` -> durable terminal ack, only unpublished stage.
- `prepare_revoke {endpoint}` / `revoke {endpoint,publication_receipt}` -> exact ack.
- `status {attempt_id,expected_stage_digest}` -> closed durable stage/result, no new issuance.
- `publication_challenge {nonce:32 bytes,expected_endpoint_sha256,generation}` -> receipt.
- `close`/`ack`, `cancel`, `heartbeat`, `error {closed_code}`; no free-form stderr evidence.

Remote `commissioning_assurance` RPC is forbidden. Exchange-backed Edge adapter's
existing method returns a local capability only from completed live ceremony proof
consumer bound to this exact attempt. Replace synthetic producer at
`transport/reachy_local_ceremony.py:444,670` for production; preserve local
one-use proof consumption (`transport/commissioning.py:150`) and hardware constructor
gate (:576). Network authorization alone cannot invoke that constructor.

## Publication and reconnect

Existing service stages, installs client certificate, publishes then activates
(`transport/commissioning.py:1332` onward); repository writes state and assurance
separately under lock (`commissioning_repository.py:217`). Add a locked readback
method returning exact persisted state/assurance digests and public endpoint,
validating both and local artifact correspondence without exporting private handles.
Helper handles Mac publication challenge by invoking that fixed repository reader,
not forwarding an endpoint supplied by the ceremony. Receipt includes fresh nonce,
attempt/original authorization digest, endpoint/full-state/assurance digests, boot,
generation and current authenticated session binding. SSH authenticates receipt
origin; it is not independent hardware attestation. Mac activation compares stored
stage/material tuple and this readback before its atomic durable activation.
Endpoint-only `activate_staged_generation` port (:688) is adapted by collecting this
extra transport receipt internally; do not infer publication from existing arguments.

Reconnect uses fresh SSH lease/session/nonces and `mode:resume`, same immutable
attempt and stage digests, with freshly authenticated local-console composition.
It queries durable status and reads persisted publication; never regenerates keys,
spends the consumed grant twice or changes target. Exact retry returns stored result;
conflicting retries reject. If stage absent before authority reservation, start a
new ceremony; if outcome uncertain, reconcile original transaction terminal state.
Already published activation recovery can finish exact prior authority without new
physical-code consumption; cannot start another generation. Changed boot/runtime/
deployment requires explicit recovery policy validation and fails closed by default.
Do not auto-abort on transport loss: a publication may already have committed.

## Owned source map and unresolved integration seams

Contracts: add `reachy_commissioning_exchange.py` schemas/framing, reuse five DTOs.
Core: existing CLI -> new `bootstrap/reachy_commissioning.py` -> new
`adapters/reachy/commissioning_exchange.py` supervisor -> existing SSH bridge;
durable issuer and owner-action transaction supplied by the durable-authority slice.
Edge: existing CLI/bootstrap -> new `transport/commissioning_exchange.py` issuer;
new fixed helper module -> rendezvous/readback; existing local ceremony and repository
own live proof and locked publication, respectively. Bundle builder/dispatcher own
installed helper inclusion and constrained launch. No detached optional injection.
Remaining gates: implement genuine console/physical-code/live privileged collectors;
decide first-owner bootstrap coverage; provide durable stage recovery and observation
schema fixtures; confirm installed account/login facilities support peer inspection.
No missing collector may be replaced with saved descriptor assertions. Mac-only
ceremony and hostile-same-UID resistance are genuine policy changes; framing, socket
placement, defaults above and closed adapter decomposition are internal choices.
