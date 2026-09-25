# Commissioning certificate/rotation policy audit — 2026-09-23

Source-only; no execution, tests/statics, Python, Git, installed state, credentials,
network, or runtime-source edits. Only this report was written. The earlier
`mac-commissioning-durable-authority-design-input.md` remains an UNADOPTED proposal.
This report corrects its unresolved-overlap claim and all-private-keys-in-Keychain suggestion.

Aliases below: `S` = `docs/superpowers/specs/2026-08-27-tuntun-phase1-anchor-design.md`;
`M` = `docs/superpowers/plans/2026-08-27-tuntun-phase1-anchor.md`;
`R` = `docs/superpowers/plans/2026-08-27-tuntun-phase1-conversation-reachy-execution.md`;
`C/` = `apps/core/src/tuntun_core/`; `E/` = `apps/edge/src/tuntun_edge/`;
`P/` = `packages/contracts/src/tuntun_contracts/`.

## Resolved policy, and what is not resolved

| Input | Adopted requirement / source | Result for producer design |
| --- | --- | --- |
| Positive old/new control-key overlap | `M:1088`: at most **24 hours**; `M:1092` explicitly requires 24-hour-overlap tests | Maximum **86,400 seconds**, not a mandatory overlap or certificate lifetime |
| Recommission/revoke overlap | `R:16173`: atomically revoke old TLS/server-signing/device-signing/HMAC epochs and endpoint before accepting replacement; `M:1088`: immediate revocation | **Zero** old-tuple admission after replacement/revocation |
| CA certificate lifetime | `S:230`, `M:1094`, `R:15611` require household CA/issuance but specify no numeric interval | **Unresolved**; do not invent days/years |
| Mac server leaf lifetime | `S:231`, `M:1094` require short-lived/short validity, separate rotation | **Unresolved numeric maximum**; “short-lived” is not 1 or 30 days |
| Reachy client leaf lifetime | `R:15611` requires Mac-signed CSR and exact generation, without numeric lifetime | **Unresolved** |
| Certificate backdating allowance | No production commissioning issuer or adopted numeric allowance found | **Unresolved**; fixture `now−1 minute` is not authority |
| Issuance/reissue/renewal cadence | Physical recommissioning required for leaf/key/CA changes (`R:15613`) | No automatic-renewal interval or unattended renewal authority established |

`M:15` makes execution packets normative for exact implementation; `M:24` retains
master acceptance criteria. `R:16173` says overlap is bounded/repository-owned and
does not remove the master plan's 24-hour ceiling. This resolves that prior gap.
The ceiling applies to the overlap between replaced and replacement epochs, not to
the entire lifetime of an old key. Enforce it when the repository accepts a rotation,
for example old `accept_until <= replacement.active_from + 24h`, with exact tuple/direction.
No positive overlap needs to be added to the commissioning/recommissioning slice.

## Current runtime enforcement versus examples

- `C/adapters/reachy/pairing.py:158` validates aware ordered epoch bounds; `:574`
  accepts `active_from <= now <= accept_until`. `E/transport/pairing.py:435` and
  `P/reachy_control.py:341` use the same inclusive cutoff. These consumers do not
  themselves enforce a numeric 24-hour overlap ceiling. The missing durable rotation
  producer must enforce it; do not reinterpret an arbitrary caller epoch as policy.
- `tests/security/test_reachy_pairing.py:640` exercises a 30-second residual overlap.
  That is a synthetic cutoff case, not a replacement for the adopted 24-hour maximum.
- `tests/security/test_reachy_tls.py:521,553` make CA and leaves from `now−1 minute`
  through `now+1 day`; `tests/integration/reachy/test_wss_lifecycle.py:4876` does likewise.
  These are synthetic TLS fixtures, not production issuance defaults.
- `tests/security/test_reachy_endpoint_commissioning.py:556` issues a test client
  leaf through `now+5 minutes`; `tests/security/test_reachy_secure_time.py:99` supplies
  a fake verifier's `now+10 minutes` windows. Neither selects a real leaf lifetime.
- `scripts/run_release_ceremony.py:996` writes a **self-signed evidence-pending Core**
  certificate with DNS SAN `tuntun-evidence-pending.local`, valid from `now−1 minute`
  through `now+30 days` (`:1016`). It is not the household-CA, sole-numeric-SAN Reachy
  server/client chain and cannot supply its commissioning validity policy.
- `C/cli/commands/authority.py:117` `household-ca-init` only ensures a seed slot
  `tuntun.household-ca/root-v1`; it does not build or date an X.509 certificate.
  `C/services/secrets.py:21` separately names `tuntun.edge.ca/signing-v1`. Their
  producer mapping must be explicit; two names do not authorize a second trust root.

## Trusted time and expiry: keep the scopes distinct

- Adopted Core requirement: `R:14658` permits signed time only while Mac authority
  reports synchronized, no rollback, and no excessive forward step. The time route
  authenticates the commissioned client certificate using the Mac's trusted clock.
  `C/adapters/reachy/time_issuer.py:102` calls `require_synchronized_no_step()`, reserves
  a durable sequence, then samples UTC (`:118`). Only that authority Protocol/call
  exists in runtime source; no concrete native Mac health observation/threshold was found.
- `C/adapters/reachy/tls.py:14` and `E/transport/tls.py:14` construct normal TLS 1.3
  `CERT_REQUIRED` contexts, with client hostname checking. They load existing PEMs;
  they neither issue certificates nor establish trust in the operating-system clock.
  `R:14658` requires full validity checks on a fresh strict-mTLS connection after
  isolated bootstrap; this is not permission to disable normal validity checks.
- Current Edge boot bounds: **2.0 seconds** total monotonic deadline
  (`E/transport/secure_time.py:37,685`); accepted RTC requires unplugged cold boot
  and **at most 5 seconds drift over 30 days** (`R:14491,15620`, `E/reachy/probe.py:882`).
  Otherwise the nonce-bound signed-Core path is required. Both paths check current
  time against both commissioned leaves (`E/transport/secure_time.py:429,518`).
- Current persisted-proof checks are **zero rollback tolerance**, **at most 31 days**
  forward from the previous proof, and **at most +1** authority-health generation
  (`E/transport/secure_time.py:81,1169`). Equality at the forward bound is allowed;
  sequence must strictly increase. First proof has no previous-proof bound and is
  instead constrained by signature/pins and both leaf windows. These are Edge
  acceptance checks, not a 31-day leaf lifetime or Mac synchronization threshold.
- `R:14620`'s illustrative gate still allows two seconds rollback; current code uses
  zero. Preserve current stricter behavior; do not copy the stale code block.
  The release plan's `signed_ntp_v1` uncertainty **<=2 seconds**
  (`2026-08-27-tuntun-phase1-release-execution.md:6505`, same plans directory) governs
  remote release-evidence receipts, not operational Mac certificate issuance health.
- No adopted certificate-issuance time source/health freshness/backdating scalar or
  live-connection expiry recheck interval was found. `S:655` requires immediate
  owner-visible key/certificate-expiry alerts, but supplies no numeric polling interval.

## Correct the unadopted storage proposal before producer design

`S:231` and `M:1094` explicitly keep the **CA signing key in macOS Keychain**, but the
**Mac leaf TLS key as owner-only 0600 PEM in the runtime identity directory under
FileVault**, short-lived/separately rotatable, excluded from family-data backups,
with exposure/reboot behavior tested and documented. `S:649` fails production
preflight when FileVault is off. The prior report's blanket Keychain recommendation
must not replace this accepted split. Mac remains sole private-key owner.

The durable design therefore needs a separate leaf-file effect, not merely a Keychain
effect: persist an intent binding request/attempt/generation, exact internal path,
expected public-key/certificate digests, owner/mode, and phase before file publication.
Create unique owner-only/no-follow temporary PEM outside the SQL writer transaction;
fsync, atomically publish, fsync its directory, reopen/revalidate path/inode/permissions
and derive the key's public digest against the staged leaf before acknowledging in SQL.
`S:359` forbids filesystem/unbounded I/O while holding the database writer lock.
The earlier operator-reader proposal must also snapshot files outside that lock,
then exact-compare their digest/generation against durable authority before admission.
After write/fsync/commit uncertainty, reconcile the exact intended file and attempt;
never infer absence from an exception, overwrite current bytes, regenerate an already
returned identity, or delete a key referenced by current/visible staged state.
Journal cleanup only for proven unreferenced files. CA Keychain writes retain their
separate create-if-absent/readback journal; neither external resource is atomic with SQL.

Remaining precise policy selections are CA/server/client validity intervals and
backdating, plus the native Mac trusted-time health/freshness/step rules needed for
issuance/expiry. They are not settled by test lifetimes or another phase's policy.
No fresh choice is needed for the 24-hour overlap ceiling, immediate revocation,
FileVault/0600 leaf storage, public-only exchange, or the dual-local ceremony.
