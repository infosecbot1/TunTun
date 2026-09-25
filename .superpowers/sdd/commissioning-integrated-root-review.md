# Integrated commissioning source review — 2026-09-23

Design inputs only; full producer is NOT implemented or adopted. Root read all
165lines of transaction-integration input bb36fa and165lines of collector input
08e09f, plus checked the actual owner auth/coordinator/executor/presence seams
2f89ed/37e1ac and clean-install normative requirements4df16e/9d47f9.

## Required corrections to older unadopted producer inputs

1. Current-owner admission must call ProductionOwnerPasskeyAuthService's complete
   require_current_in_uow, including credential/RP authority; admin-session row
   validation alone omits it. Existing owner mutation authority already delegates
   correctly. Reuse it instead of introducing a weaker commissioning-only path.
2. Presence verification happens before the writer UoW because denial auditing can
   open a UoW and Keychain calls are external. Only exact verified-receipt consumption
   joins the action/claim/request reservation transaction. Register all facades before
   the FIRST factory call, not after preliminary household lookup.
3. Post-commit provider receives proposal/auth, not claim ID. It reloads and validates
   the exact already-reserved request/claim/grant/provider tuple before any I/O.
   Keep owner coordinator's exact-grant replay guard; generic completed action replay
   may consume a different grant and cannot be commissioning recovery semantics.
4. First-owner enrollment is missing. Current registration requires existing owner
   session+grant, and current-owner installation has no production caller. Test seeds
   and deployment CTAP2 authority are not first household ownership. Source-backed
   decision proposal: docs/superpowers/specs/2026-09-23-first-owner-admission-proposal.md.
   No production authority exception adopted or implemented. First-pair bootstrap
   needs distinct installation/request-bound physical evidence, not forged owner
   ActionBinding or LocalPresenceReceipt whose insertion requires an owner/adult.
5. There is real runtime/daemon observation, but full probe and production ceremony
   entrypoints still reject; media/safety/SSH/topology/RTC facts remain UNKNOWN.
   network=False on the compatibility collector still reads loopback HTTP; it is
   NOT authorized under the current zero-network execution hold.
6. SSH dispatcher strips remote environment variables. Their absence cannot prove
   local console origin. Preserve independent verified local launcher/TTY/login
   provenance, not a remotely launched ceremony disguised as local.
7. Existing RouteEvidence accepts Linux tools yet requires Core-Mac-origin route;
   real exchange needs OS-specific observations rather than fabricating ip output.
   Exact DHCP/cable/secondary-listener claims need router/installation/remote-vantage
   evidence, not inference from one current route or saved Literal[True] values.
8. Old fixed dispatcher cannot accept a new verb or manifest simply through a new
   bundle. Its attended upgrade/binding must be explicit; stage cannot be turned into
   unrestricted self-installation. Real physical-code issuance/display and supported
   Reachy local-console facility must be qualified, not invented from source.

## Native clock source check

Root read local SDK sntp.1, timed.8 and clock_gettime.3 completely (39f109), without
executing native APIs or reading daemon/settings state. sntp is a network client,
not a documented no-network timed status command; -S/-s can change system time.
It is not an allowed observation workaround. clock_gettime documents sleep-aware
CLOCK_MONOTONIC and non-sleep-aware CLOCK_UPTIME_RAW, plus return/error semantics;
these are interval API facts, not evidence of synchronization with a reference.
No local public documentation found that qualifies ntp_gettime's correlation with
timed or its last-reference freshness. Existing native-clock design limits remain.

## Delivery boundary

Last goal turn made actual progress by accepting the async repair; its2hashes and
shared3hashes still match9be22d. This turn supplies new source evidence changing
producer design/authority decisions, not implementation or a calendar ETA.
Root has all runtime ownership and NO live handles. No Python/tests/native calls,
network/install/credentials/installed DB/Git mutation/Reachy/VPN was executed.
The complete producer still requires the real factory/CLI/exchange/collectors and
durable issuer/readers together; standalone facades do not close it. FullPhase1
remains ACTIVE, with older major decisions and all external holds unchanged.
