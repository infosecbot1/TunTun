# Installed household assembly next audit — 2026-09-20

Status: FINAL, focused source-only audit. Loop/lifespan is ACCEPTED OFFLINE and was
not reassessed. Owner HTTP package approval remains pending. This report follows
the interim finding that the WSS supplier gap extends to its commissioning producer.

## Selection verdict

I did not find a complete installed household assembly that can simply be wired
now from existing concrete suppliers. The next substantial independent track is
the **Mac/Core commissioning producer and authenticated Edge exchange**, followed
by its generation-bound WSS readers. This implements already accepted architecture;
its size and absent code are not reasons to request another product approval.
However, the audited sources do not provide an already selected installed exchange
transport/receiver or a concrete binding of hardware observations to its one-use
owner request. A bounded implementation design must specify that real entrypoint
and authority flow before a supplier can be called implementation-ready. Do not
replace this task with an unused injectable reader or pretend the A0.5 SSH record
is a complete WSS commissioning record.

No genuinely new CA/key ownership or rotation policy is needed: the accepted plan
already fixes Mac-owned CA/server keys, independent HMAC derivation, exact endpoint
generations, bounded rotation and revocation. A proposal that changes those rules,
adds a new trust source or substitutes self-declared hardware assurance would be a
different design. Merely passing existing authorities is ordinary integration.

## Actual production chain and reusable authorities

- `deploy/lifecycle.py:1509` → `runtime_control.py:995` →
  `ProductionServiceRuntime._start` (`:469`) → `InstalledPhase1Runtime.application`
  (`:400`) → `bootstrap/container.py:3291`. The final factory ignores layout/settings
  and returns readiness routes. The supervisor still opens legacy HTTP on both
  owner and Edge endpoints (`runtime_control.py:477,515`).
- `ProductionContainer.build` (`container.py:2167`) needs one SQLCipher UoW,
  identity key provider, clock, budget evidence, catalog/defaults, fixed-prompt
  player and real safety/Reachy authority. It acquires the process lease and builds
  shared identity/action/timer/lifecycle services itself. `start/stop` (`:2922,2999`)
  already own their ordering. Do not manufacture parallel action/auth/storage stacks.
- `installed_live_cloud_production.py:231` provides a real fixed installed path,
  key/engine/UoW/clock assembly. Its existing POC caller (`:628`) passes those exact
  resources to `ProductionContainer.build`. Catalog/defaults/manifest packaging is
  concrete in `resources/live_cloud_bundle.py`; the POC deliberately supplies
  `_UnavailableFixedPromptSink` (`:486`) and no WSS inputs. It also uses the separate
  PTT safety authority. Promoting it unchanged would not create household WSS/audio.
- `owner_mutations.py:63` can reuse the same household, UoW, keys, clock,
  `container.action_memory` and identity authentication. It already builds auth,
  five real/fourteen unavailable reads, mutations and downloads together. An
  installed household selection/current-owner read is still needed; settings
  contain timezone, not household identity. This is integration work, not permission
  to select an arbitrary row or create a household. The accepted loopback WebAuthn
  origin exists (`services/auth/webauthn.py:38`); no new RP policy is required.

## Exact missing installed producers/inputs

| Required input | Existing concrete part | Missing installed connection |
| --- | --- | --- |
| Commissioned WSS endpoint and TLS artifacts | Strict endpoint/pairing DTOs; `reachy/tls.py:14` | Mac producer/read store for exact address, generations, CA/server/client leaf digests and private-key handles; not discovered LAN IP |
| Current device admission | Foundation `devices` row (`sqlcipher/foundation_0001.py:90`) | `require_current_client_certificate` implementation tying active household/device and leaf to current endpoint generation; the row alone lacks that full tuple |
| Current pairing/rotation keys | `PairingKeyResolver` (`reachy/pairing.py:366`) | Its `AsyncPairingRepository` (`:55`) and `PairingKeyVault` (`:77`), backed by the real Mac activation/revocation store |
| Signed Core time | `CoreTimeProofIssuer` (`reachy/time_issuer.py:65`) | Real synchronized/no-step health authority, durable sequence allocation and commissioned signer/endpoint; wall-clock availability alone is not synchronization evidence |
| Session state and handlers | `CoreDuplexState` (`reachy/duplex_state.py:42`) and existing session/gateway | Installed device identity plus concrete control/media dispatch and real prompt playback sink; no successful empty handlers |

These are missing implementation and producer wiring, not proof that installed
secrets are absent: this audit did not open installed state or Keychain.

The strongest source evidence for the producer gap is
`apps/edge/src/tuntun_edge/bootstrap/commissioning.py:75`:
`build_production_commissioning()` intentionally raises before constructing the
ceremony. Its issuer contract is `transport/commissioning.py:826`; no Core issuer
implementation was found in `apps/core/src`. The accepted repair explains why:
`.superpowers/sdd/task-08-report.md:199` requires a real authenticated Edge-to-Mac
exchange, Mac-held private state, one-use owner request authority for live hardware
evidence, and durable operator projection/activation reconciliation. The approved
repair review at `task-08-repair-independent-review-7d97ccb.md:152` explicitly leaves
this production completion outstanding. Do not restore the rejected Edge-side Core
issuer. A0.5 state (`reachy/commissioning.py:444`) and `ReachyOperatorReader` supply
SSH/capability provenance, not the missing WSS tuple.

The accepted conversation/Reachy plan already gives the semantic constraints:
`:14658` fixes signed time's synchronized/no-rollback/no-excessive-step condition;
`:16173` fixes complete pairing tuples, repository-owned bounded overlap and atomic
recommission revocation. Implementing these rules needs no fresh policy vote. The
exact native time-health observation and its quantitative acceptance bounds must
be specified rather than inferred from `datetime.now()`.

## Bounded next plan requirements

1. Specify the actual Mac-owned commissioning entrypoint and authenticated public
   exchange used by the existing Edge command, including reuse of existing owner
   request/local-presence authority, one-use evidence binding and no private Core
   material on Edge. Keep shared public DTOs out of cross-application imports.
   If the authority mapping reveals a genuinely new trust choice, name that exact
   choice; do not ask approval merely because an adapter/schema is absent.
2. Implement that producer's durable staged/current/revoked generation store and
   idempotent activation/operator-projection transaction. Wire the real production
   producer to it in the same slice. Then expose the required certificate, pairing
   and time-sequence readers from that authority. Existing libraries suffice for
   the crypto/storage work; no HTTP server adoption is intrinsic to these adapters.
3. Complete concrete control/media/prompt composition and specified native time
   health. Connect one installed factory/lifespan to one `ProductionContainer`,
   transfer 7443 solely to `ProductionReachyLifecycle`, and derive readiness and
   listener inventory from actual owned resources. That lifecycle already starts
   WSS and waits for an authenticated session (`bootstrap/lifecycle.py:730`).
4. Owner HTTP adoption remains separate. Preserve `OwnerApiApplication`'s facade;
   `_register_service_protocol_routes` (`runtime_control.py:804`) currently requires
   mutable FastAPI and needs a closed health-route composition boundary. Activating
   sensitive owner routes on the legacy listener is not an interim solution.
5. Offline proof must drive the actual production factory/producer path with private
   synthetic records and injected OS/transport boundaries, verify exact authority
   identity, activation/restart/revoke races, stale tuple rejection, partial cleanup,
   single WSS ownership and no owner-middleware bypass. Fake dependency construction
   alone does not prove a real supplier exists. No test commands were run here.

Scope: only this audit artifact was written. No code, dependencies, tests, installed
state, credentials, network, listener, application subprocess, hardware, SSH/VPN,
provider, recording, staging or commits were touched.
