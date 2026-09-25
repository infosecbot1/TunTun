# Commissioning authority and transport map — 2026-09-23

Source-only bounded review of the installed Mac/Core commissioning exchange.
No code, installed state, credentials, network, hardware, runtime, tests, static
checks, packages, or Git were touched. Only this audit artifact was written.

## Conclusion

A Mac-local attended owner command can service the existing Edge public issuer
requests over a Mac-initiated pinned SSH session without introducing a new trust
source. It must reuse the current household/owner and action authorities, consume
an exact local-presence receipt, and retain the existing Reachy-local physical
ceremony as an independent gate. This is implementation of the accepted split
Reachy agent/Mac issuer architecture, not a reason to seek general policy approval.

The existing Edge command cannot itself run over that SSH session. It rejects SSH
and non-TTY invocation. A separate, closed exchange helper must transport requests
from the locally invoked Edge ceremony; the helper must not stand in for that
ceremony or mint hardware assurance. Replacing Edge-local initiation with only
Mac-local presence would relax an explicit existing rule and is the precise
alternative that would need an approved design change.

## Existing reusable authority

- `apps/core/src/tuntun_core/bootstrap/local_presence.py:16` constructs the presence
  service from the shared SQLCipher UoW, clock, identity receipt key, and audit
  authority. No new signing root is necessary.
- `services/auth/local_presence.py:164` derives console identity, graphical/login
  state, screen-lock/remote/SSH state, and fresh macOS user presence from adapters.
  `:423` issues a receipt for an exact `ActionBinding`; `:417` fixes its lifetime
  at 60 seconds; `:497` verifies binding and signature; `:541` consumes it inside
  a caller-owned UoW. `:866` checks persisted exact bytes and a conditional
  one-use update. Reuse these, not descriptor booleans or environment opt-ins.
- Presence does **not** establish current-owner authorization: `:932` admits
  current owner **or adult** subjects. The issuer must also revalidate the current
  owner generation/profile/session. `services/auth/local.py:625` creates a
  loopback owner session only after an exact passkey grant and current-owner
  lookup; `:1983` joins `current_owner_authority`; `:2010` checks exact generations
  and loopback mode. `:467`/`:516` show exact prepared-action/session binding;
  `:684` provides atomic exact-grant consumption.
- `packages/contracts/src/tuntun_contracts/actions.py:883` defines `ActionBinding`
  with `action_name: str`. It does **not** reject a commissioning name itself.
  Presence's binding precondition at `local_presence.py:749` only requires the
  exact type and a subject. The full proposal route is closed, however:
  `actions.py:44` has no commission/recommission entry, and
  `services/policy/action_registry.py:38` and `:74` require exact draft/resource/
  policy coverage. A real commissioning action must extend these together with
  parameter mapping/provider wiring; inventing a binding alone is insufficient.
- `services/actions/parameter_binding.py:196` supports a private HMAC commitment
  to exact parameters; `:233` compares all binding fields. Commit the request,
  target/generation, operation, session nonce, and evidence transcript, not just
  a generic action name. The existing owner-only passkey policy for access and
  credential changes (`_policy_assets/default.yaml:34` and `:37`) supplies the
  consistent model for this sensitive owner action.

The bare `services/...` paths above are under `apps/core/src/tuntun_core/`.

## Existing transport and entrypoint constraints

- `adapters/reachy/commissioning.py:444` is A0.5 SSH/deployment state, not WSS
  commissioning state. Its target, SSH key/host pin, dispatcher, boot/capability,
  and runtime commitments are useful transport provenance. Its contents do not
  supply CA/server/client/pairing state or current live hardware observations.
- `adapters/reachy/ssh_forced.py:775` acquires an exact repository spawn lease.
  `adapters/reachy/commissioning.py:2679` keeps immutable SSH artifact snapshots
  and the repository lock through authentication. `ssh_forced.py:434` projects
  the exact target from that authority. This is the appropriate reuse seam where
  a valid installed A0.5 record exists; missing/obsolete records must fail closed,
  not be fabricated or discovered into authority.
- `ssh_forced.py:344` fixes key-only auth, strict pinned host checking, no proxy,
  no forwarding, no agent, and no TTY; `:376` emits no arbitrary remote command.
  `:126` has a closed dispatcher verb set without commissioning. `:1033` closes
  stdin except for the already supported duplex modes. A commissioning session
  needs an explicit new bounded mode on both ends, with no early half-close.
- `scripts/reachy_a05_forced_dispatcher.py:188` similarly has no commissioning
  verb. `:578` accepts no argv and dispatches framed stdin. Existing executable
  handoff validation at `:942` binds the active generation, runtime, manifest,
  and executable identity. Extend this closed machinery deliberately; do not
  smuggle a command into a generic payload or loosen the SSH options.
- `apps/edge/src/tuntun_edge/cli/reachy_commission.py:24` rejects SSH environment
  and non-TTY input/stderr. `:45` checks this before code prompting and production
  composition. `bootstrap/commissioning.py:75` currently fails closed.
- `apps/edge/src/tuntun_edge/transport/commissioning.py:826` already defines
  begin/complete/activate/abort/prepare-revoke/revoke, exchanging the public DTOs
  at `:703` and `:749`. Shared wire contracts should move into the contracts
  package rather than create Core imports of Edge implementation modules.
- `transport/reachy_local_ceremony.py:444` still constructs a synthetic proof
  issuer; `:670` turns static descriptor matches into synthetic evidence.
  Its descriptor (`:415`) and one-time-code ledger are not live hardware proof.
  `transport/commissioning.py:632` intentionally prohibits ordinary construction
  of hardware assurance. An authenticated channel alone must not bypass this.

The live collectors still need to prove the actual local non-root Reachy account,
matching key-only SSH principal/host pin and rejected password/default-password
login, bounded installer/app privileges, exact interpreter/ABI/tags/dependency and
scratch-venv import closure, current boot and accepted capability, physical code,
DHCP commitments, and both hosts' exact route/L2/topology. Mac presence cannot
substitute for Reachy TTY evidence. These are implementation requirements from the
accepted plan at `:15609`, not assertions supplied by the saved descriptor.

The bare `adapters/...` paths above are under `apps/core/src/tuntun_core/`; the
bare `transport/...` paths are under `apps/edge/src/tuntun_edge/`.

## Recommended concrete path

1. Add the attended command to the existing Core Reachy command group, backed by
   the installed shared identity/action/UoW authorities. It selects an already
   current household and owner and creates one exact commissioning request.
   It opens the pinned Mac-to-Reachy exchange helper as a bounded session.
2. Preserve the existing physically invoked Edge `reachy commission` or
   `recommission` command. Its production composition connects to that exact
   session through a fixed owner-only local rendezvous. The new helper transports
   public messages only; it does not run the Edge local-console command under SSH
   and cannot claim local-console or physical-code success. The rendezvous must
   authenticate its local process/endpoint, bind the fresh session nonce, close on
   either participant's exit, and reject ambient callers and competing sessions.
3. The actual Edge-local ceremony collects live local evidence and physical-code
   proof; the Mac collects its own topology/route/console observations. Both
   observations bind the nonce, exact SSH target/host pin and executable identity,
   current and target generations, request digest, and operation. A schema field
   saying `hardware=true`, an owner-file descriptor, or a bridge-supplied boolean
   is never the evidence source. A same-session response without the required
   live collector checks is also insufficient.
4. After the transcript is complete and exact, obtain the fresh Mac owner action
   approval/local-presence receipt and atomically consume them while creating the
   Mac's one-use durable request/staged-generation authority. The request binds
   the evidence transcript, so unrelated valid presence or hardware observations
   cannot be transplanted. Do not begin the 60-second receipt before lengthy
   runtime qualification and then silently extend its lifetime.
5. Service the public issuer methods on that exact capability and session. Core
   CA/server/X25519/private HMAC/operator state remains on Mac; Reachy private
   TLS/signing/agreement/HMAC state remains on Reachy. Continue the existing
   stage → complete → Edge atomic publication → idempotent Core activation flow
   (`transport/commissioning.py:1478`), with durable exact-generation recovery.
   Recovery may finish an already-authorized exact stage; it must not issue a
   second new generation from a consumed request or reclassify evidence.
6. Wire both real production entrypoints, the helper, transport adapter, live
   collectors, and Mac durable issuer in one slice. A detached injectable issuer
   or reader does not close the production factory gap. Hardware qualification
   remains an explicit later attended operation; this audit does not authorize
   executing it.

This path is a design recommendation, not a claim those pieces already exist.
The specific IPC/framing/time bounds and schema migration are normal internal
implementation decisions. They require focused review and eventual offline
verification, not a new trust-policy vote merely because source is missing.

## Why the Edge-local gate must remain

The accepted conversation/Reachy plan
`docs/superpowers/plans/2026-08-27-tuntun-phase1-conversation-reachy-execution.md:14107`
specifies the local-physical service and sole Edge console dispatcher. `:15609`
explicitly splits the Reachy agent and Mac issuer. `:15611` explicitly rejects
SSH/remote/non-TTY invocation of the ceremony. The repair report
`.superpowers/sdd/task-08-report.md:203` requires an authenticated Edge-to-Mac
exchange, live local evidence, and one-use owner-side authority. Mac-initiated
SSH can carry Edge-to-Mac application requests bidirectionally without changing
those trust rules.

No new major choice is needed for the recommended path. If product intent instead
requires a single Mac-only ceremony with no Reachy-local invocation, the exact
decision is whether to replace the accepted Reachy-local console gate with
Mac-local presence plus a physically displayed Reachy code and authenticated
remote observations. That replacement is not implied by reusing existing SSH or
LocalPresenceService and should be approved explicitly before implementation.

The selected first source step can safely extract the five existing public DTOs
(request, endpoint, generated public material, Core public material, issued client
material) to shared contracts, preserving their wire behavior and exact type
identity through Edge reexports. This removes the Core-to-Edge import obstacle and
keeps the existing Edge generator/service on the shared definitions. Private
artifact/proof/state/issuer machinery stays Edge-local. This is a prerequisite
with a current consumer, not completion of the producer/exchange or hardware gate.
