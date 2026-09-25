# Release, recovery and export actionability — 2026-09-23

Scope: source-only audit of `live-cloud-production-composition`; read current
`progress.md` header and relevant prior audits, then checked current consumers.
No Python, tests, statics, installed data, credentials, network, device, Git writes,
or production edits. This file is the only authored artifact; test references below
are inspected coverage, not new execution results.

## Verdict

No independently safe, connected implementation increment was established in this
bounded lane. This is **not** evidence that only elapsed or signing gates remain:
public recovery/export workflows and installed release-evidence production still
have missing authority/integration contracts. Do not dispatch an uncalled sink,
another recovery factory, or historical qualification-command wrappers as delivery.

## Current source and precise dependencies

All `core/...` paths below mean `apps/core/src/tuntun_core/...`.

| Path | Current source evidence | Dependency preventing the complete increment |
| --- | --- | --- |
| Public owner recovery | `core/bootstrap/container.py:4225` builds presence, `:4231` constructs `RecoveryService`, `:4274` returns both; `core/services/identity/runtime.py:176` exposes recovery. `core/services/policy/assurance.py:14` keeps recovery exact-only; `config/policies/default.yaml:37` requires passkey for credential addition. `apps/admin/src/api/owner-console-client.ts:622` rejects browser recovery. | The old readiness audit's internal-factory recommendation is obsolete. The locked-out entry, exact repair outcome, authenticated handoff and credential/session revocations remain undefined. Existing recovery code consumption does not choose replacement-passkey authority. |
| Profile CLI export/delete | `core/cli/main.py:77–91` registers neither profile nor consent. `core/api/downloads.py:333` consumes an authenticated one-time result, then revalidates the owner context at `:342` and while streaming. The recorded browser/session handoff boundary is `.superpowers/sdd/profile-cli-next-audit.md:52–74`. | An authenticated terminal/browser result relay or separately specified CLI ceremony is required, with peer/session binding, expiry, cancellation and byte ownership. An output helper alone has no authorized real command consumer. Owner HTTP adoption remains pending. |
| External export recipients | `core/services/data_lifecycle/export.py:842–853` rejects any external recipient and returns only the local slot. | Recipient/key custody and the public workflow must be selected; removing the explicit rejection would change who can decrypt profile data. |
| Child-trial receipt export | Release plan `2026-08-27-tuntun-phase1-release-execution.md:8371` requires the absent consent command. `scripts/record_family_stage.py:1245–1274` demands canonical ≤64 KiB JSON, exact candidate identity and the entire ordered child list. | Choose the authoritative candidate, participating children/order and household reader authority. `scripts/release_ceremony_composition.py:728` supplies a current consent verifier, not a CLI selector or new reading authority; its runtime construction at `:1140` opens the configured database/keys. Copying observation-file children is not an established pre-trial selection contract. |

Accepted recovery coverage remains in
`tests/integration/storage/test_owner_recovery_runtime.py:218,264,361`.
Accepted consent verifier lifetime/authority coverage remains in
`tests/integration/storage/test_family_consent_release_runtime.py:270,305,421`.
Do not redispatch those repairs or the accepted child-trial purpose/storage repair.

## Additional installed-commit gap: real consumer, insufficient producer

The release plan at `:8388` and `:8392` explicitly consumes
`tuntunctl service status --field commit`; `core/cli/commands/service.py:21–83`
has only run/ready/probe/verify-protocol. `scripts/release_gate.py:317–336` requires
the supplied installed commit to equal the verified candidate; `:812` consumes it.
This is a real missing entrypoint, not a proposed utility without a consumer.

The signed manifest already carries `candidate_commit`
(`core/deploy/native_bootstrap.py:85–98`); its reader verifies the pinned signing
key and signature (`:935–946`) and validates commit shape (`:989–1002`). However,
`core/deploy/runtime_control.py:101–114` publishes no candidate identity, and live
protocol verification (`:299–313`) checks PID/protocol/listeners only.
`core/deploy/lifecycle.py:1241–1264` compares live executable/current paths for
readiness; it does not return a signed candidate binding. The managed current-link
reader (`:2514–2551`) protects a disk-path observation, not the provenance of the
running process after an upgrade/restart.

Therefore a bare CLI reading the current manifest cannot be presented as verified
running-release identity. A complete increment needs an explicit producer/consumer
design carrying the authenticated candidate through actual service startup and
status observation, rejecting stale process/current-link/candidate substitutions.
That is ordinary implementation once the exact installed identity/lifetime
contract is established, not inherently a new product-policy decision; this audit
did not establish that contract or a safely bounded implementation from current
source. No speculative fields, route or fallback reader should be dispatched.

## Remaining real release gates and stale-command correction

`Makefile:68,70` already invokes `scripts/run_release_ceremony.py qualify/verify`.
The parser at `:1787–1826` and `qualify_command` at `:1612` are real entrypoints;
older absent `qualification ...` wrappers are not evidence that this entry is missing.
The actual runner checks a clean frozen commit (`:801–809`), uses Keychain signing
and physical release gating (`:1436–1441`, `:1612–1624`), and installs exact evidence
bytes through `install_evidence_pending_exact_bytes` (`:1109`). Do not invoke them.

Soak/family commands consume configured observation and installed-state files
(`scripts/run_soak.py:447–494,697–715`; `scripts/record_family_stage.py:1102–1171`).
They are not proof that live observation producers or installed acceptance exist.
Release plan `:8346–8377` requires actual eight-hour runs and ordered 48h/48h trials;
`:8379–8402` additionally requires reviews, P1R0, installed candidate, signed tag,
and manual publication. `scripts/release_gate.py:783–823` consumes those authorities.
None can be manufactured by a synthetic helper or this audit, and all standing
installation/device/credential/signing/publication/Git holds remain unchanged.
