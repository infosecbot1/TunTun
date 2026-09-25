# Required family qualification guard — ROOT verification

2026-09-25. Implemented required writer-facing port and real read-only guard.
It borrows the already-held exact active original/lease, discovers authenticated
current installation/owner scope, reads current authenticated qualification in
that original, then rereads signed scope and custody. No own factory call, lock
acquisition, commit, rollback, release, receipt fabrication, or fallback allow.

The exact supplied timestamp reaches the real reader unchanged. Trusted samples
reject future caller time and backward movement. Historical winning-session
expiry is not qualification expiry. Trusted constructor-fixed offline_fixture
and installed_intact remain separate; isolated positives are not installed proof.

| Check | Terminal chunk | Result |
| --- | --- | --- |
| Genuine fixture missing-module RED | 604b53 | Expected ModuleNotFoundError after actual recovery/login |
| Initial phase4 denial and phase5 positives | f8f93d | 3 passed,32.41s |
| Identity/signed-scope/epoch/time/dependency negatives | be7e43 | 9 passed,130.48s |
| Mutation/protocol/auth/security/dependency regression | dafa02 | 364 passed,9.32s |
| Strict mypy | ed5775 | 2 production files clean |
| Ruff | d2b207 | 3 files clean |
| Format | 64cca0 | 3 files formatted |
| Source hashes | 781809,ce3c08 | Matching3-file pins |
| Tracked diff check | 712966 | Clean; hashes cover untracked files |

Twelve new native cases +364 regression cases =376 distinct guard-slice passes.
Together with the preceding custody slice this turn has399 distinct passing
checks:22 new native +13 inherited native +364 unit/security/contracts.
Do not add387 custody +376 guard: their364 unit/regression cases overlap.
The guard cases compare full SQL snapshots inside and after scope release, exact
one-original allocation, genuine receipt equality and held lease across each
delegated real read. Two positives distinguish current versus expired original
winning session. Negative fixture changes are actual isolated signed-record or
epoch changes, not fabricated successful qualification.

All ROOT handles terminal:18199/99684/21195/31964/52230. Commands/results are
family_guard_*-launch/result.json. Existing venv, ROOT-only Python,180s bound,
512MiB floor,max2 concurrent groups, unique/private/tmp/tuntun-family-guard.1l4iP2,
no bytecode/pytest cache. No runtime timeout/native cleanup failure. Existing
LangChain/fixture-import warning classes and unused LocalAuthentication mypy
section remain. Latest disk036152 shows13GiB free.

Proposal review38c3f0 and applied review0a3f31 fully ROOT-read, no concrete blocker.
Production guard+port match reviewed blocks exactly; final hashes in
family-guard-final-pins.json supersede the overlapping custody ports hash.
No guard formatting changes were needed. Tests were already corrected in the
author's Markdown before ROOT extraction: nonexistent legacy fixture counters
were NOT present in the applied module. The attempted removal found no lines;
bd46a8 verified absence. RED is missing guard, not fixture-shape failure.

Test-first verification and independent source review kept protocol-only,
genuine isolated SQL/crypto, and installed/home acceptance claims distinct.
Both actual writer calls and production composition remain UNIMPLEMENTED:
ProfileService.create and EnrollmentService._request_in_active_uow. Next requires
required constructor injection, shared custody for identity+action_memory,
owner_lockout facade/authenticator installation and trusted authority composition,
plus final existing passkey/consent freshness rechecks before each insert.
Do not activate constructors alone and break all builders/fixtures.

Fresh grant proposal fully ROOT-read2fe675: actual replacement WebAuthn step-up
requires prepared actions; legacy retired local-secret helper is forbidden.
Fixture-only genuine staging can exercise real grant producer without inventing
public HTTP family routes. Staged enrollment must use actual action coordinator
and IdentityLocalActionProvider; direct entry intentionally denies staged actions.
This proposal is not implemented or runtime evidence.

Next sources fully ROOT-read: owner-lockout-family-builder-next-inventory.md
(2e58a4), complete512line owner-lockout-family-writers-delta.md (2e58a4/6a2fc6),
and fresh-grants-proposal.md (2fe675). All remain UNAPPLIED proposals. Required
builder activation affects107 full-builder test calls across29 files plus1direct
services-builder call; plan explicit genuine/fail-closed adaptations, no default
allow and no partial constructor activation. Writer proposal includes same-original
final consent reread, existing120secpasskey checks and final privacy check.

Separate onboarding receipts, recovery transport/API/CLI/client/UI, retired
approvals, installed HTTP/Edge choice and commissioning/home play remain.
No Git writes/install/network/listeners/installed DB/credentials/native auth,
VPN/robot changes/manual cleanup/quarantine clear. Full goal ACTIVE; meaningful
verified progress, not a blocked turn or Phase1/home-play completion.
