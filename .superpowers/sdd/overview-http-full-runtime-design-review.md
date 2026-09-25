# Full-runtime overview HTTP custody — independent design review

## Verdict and scope

**Source-feasible bounded design, with one required proof amendment below; not implementation or native acceptance.** Retaining the actual full production graph on one issued-install owner/factory is a coherent way to preserve these original HTTP obligations. No inherent need for an alternate authority, a second owner, a borrowed production lease, production refactoring, or reduced read-source coverage was found.

The design is nevertheless a new shared-custody capability, not an already accepted fixture selection. Its explicit decision gate remains: ROOT must establish authorization for the named production-acquired lease/partial-build/finalizer responsibilities before an exact implementation is proposed. This review neither repeats a user approval request nor infers that permission from standing minor test migration approval.

## Required amendment: include offline ASR in never-started proof

Section 7's concrete lifecycle list omits the actual `production.offline_asr_lifecycle`. `ProductionContainer.__init__` creates it at `bootstrap/container.py:2558`. `OfflineAsrStatusLifecycle.start()` can independently create a task and retain an event loop/thread/signal (`offline/readiness.py:93–104`), without setting `production._start_claimed`; its probe may then use executor work. `bind()` changes generation and recognizer; `stop()` changes state and may clear a completed task. Thus the listed parent flags and final empty task checks alone do not cover this component.

The exact implementation must retain this real instance and its initial observation, require generation 0 / `not_configured`, recognizer/task/probe future/loop/signal/owner-thread absent and `_stopped is False`, and retain attempted unsupported `bind`/`start`/`stop` before effects through the same exact-instance-scoped restrictions already proposed. Do not call its stop method to manufacture this proof. Include this component in partial-container rooting and the existing finite unsupported-activity control; no additional native scenario or product policy is needed.

This is a finite completeness correction to the stated never-started contract, not evidence that the original twelve HTTP operations start ASR. An eventual implementation lacking it would not establish the advertised whole-graph proof.

## Ownership and chronology findings

- **Empty-factory selection is necessary and correctly placed.** The full builder installs the real base/accounting/identity/action/memory/timer/lifecycle composition. Existing composed accepted views cannot be reused as its input. The proposed one observed engine plus one exact uncomposed factory, before any original, avoids duplicate registration and preserves actual construction order.
- **Actual acquisition needs pre-return rooting.** `container.py:2803–2805` acquires the process lease before the builder's `try`. The real lease implementation creates/registers its receiver before descriptor acquisition can fail. The aggregate therefore must exist before build and observe this exact receiver/registration, including no-return failures; observing only the returned container is insufficient. The design correctly requires this without replacing acquisition.
- **Successful and failed build are genuinely different.** The real exception branch calls `lease.release_after_shutdown()` at `container.py:3219–3221`. Preserving that release and proving the pre-original/no-activity boundary is sound; suppressing it to mimic successful-build custody would alter production behavior. Failed release/acquisition proof remains retained rather than retried or replaced.
- **Successful-build finalization requires new, explicit integration.** Current `close_owner_custody` proves originals/native handles, closes the real factory and engines, then undoes its patch, unlinks files and releases only optional search custody (`tests/fixtures/owner_lockout_custody.py:489–534`). It does not presently prove or release a production-acquired lease. A new observer must remain effective through its real release; neither an early local undo nor the existing global undo may silently remove that proof. The design's held-through-unlink/release-afterward order is coherent, but still needs exact independently reviewed code.
- **No invented shutdown is needed or authorized.** The inline privacy word has no independent fd/thread destroy operation. Production `stop()` is operational lifecycle work, not a substitute for proving the graph never started. Retaining actual partial receivers and errors is appropriate; final boolean fields alone are not cleanup authority.
- **Request/body errors and custody errors must remain separate.** A normal failing assertion may still have a proved terminal owner; an unresolved worker, original, native registration, restore or release failure must block the physical tail even if test code catches it. The design states this distinction correctly.

## Account, identity and provenance boundary

The actual builder revalidates real application paths and requires their root/data/database to match `ReleaseLayout.for_home(owner_home())` (`container.py:2781–2801`). The existing issued fixture does not bind the container module's separately imported `owner_home`; the narrowly scoped exact issued-home binding is necessary. Preserve the real comparison rather than patching its result.

The existing provider-identity context restores its three class/path aliases in `finally` (`packages/testing/src/tuntun_testing/openai_runtime_identity.py:200–221`) but resets the synthetic keychain dictionary on entry and does not restore its previous contents. The design accurately records this and forbids nested/concurrent use. The separate account/fault hooks must restore before the sole owner finalizer, using their own scopes; shared monkeypatch teardown is too late. The mismatched inert backup-provider secret versus issued database open key is an explicit limitation, not an invitation to reopen or exercise backup.

The independent installed-provenance review `738f97bb` is decisive: original normal login, signed reads, profile preparation and direct consume/claim/pending transitions do **not** invoke the closed-enrollment scope verifier. The unchanged raw credential seed leaves ownership eligible without an enrolled fence; reconciliation would produce inconsistent, not enrolled. Actual full graph construction of `ClosedEnrollmentAuthority(..., installed_intact)` is therefore composition coverage only. Keep the design's no-start/no-family/no-installed-positive limits explicit. No new genuine closure producer is required merely to preserve these twelve normal HTTP cases; one would be required for a later installed-scope/startup/family claim.

## Original coverage checked

The unchanged source contains eight definitions / twelve parameterized cases:

| Obligation | Cases | Required preservation |
| --- | ---: | --- |
| Signed overview | 1 | Real login/DPoP, exact generated time, profile/consent/pending fields and no-store. |
| Missing authentication | 1 | Original actual fixture/login setup followed by unsigned request, exact 401. |
| Signed consent health | 2 | Revoked/expired inputs, exact health outcomes. |
| Local active/total and foreign scope | 1 | Exact counts and label-decode trap. |
| Source corruption/overflow/future time | 3 | Exact generic 503, no leaked profile count. |
| Post-reader authentication revocation | 1 | Both actual in-original authorizations; mutation only after reader owner release; exact 401 and one revocation. |
| Nonce commits versus reader rollback | 1 | Exact collaborator identities, same reader original, real rollback/no reader commit, authentication nonce writes and second request. |
| Preparation and external-pending expiry | 2 | Real full mutation runtime, preparation, bound passkey/sign-count, same-original consume/claim/pending commit, preparation expiry while session remains valid. |

Section 8 preserves these semantics. The three stale `_receipt` call sites really do require awaiting the current helper outside another canonical worker; that is a concrete API adaptation, not authorization to seed a fake receipt, drop a commit window or replace the real reader. Every request/child must be tracked and settled before local fault hooks and the client context leave their scopes.

## Recommendation

Amend the exact graph proof for offline ASR, retain the explicit approval gate, then review a finite code proposal before any real full-build witness. The proposed no-native controls correctly distinguish observer logic from native success; the first approved native witness should remain full build + genuine login + one signed overview + actual terminal owner/lease evidence. Expand only afterward to the original twelve cases. If implementation cannot observe a pre-return lease/partial graph or prove terminal state, retain the frontier rather than create a permissive fallback.

No further production redesign or installed authority producer is justified by this source review. Startup, activation/session/search, external dispatch, backup/restore, home/attended deployment and the larger delivery goal remain outside this slice.

## Evidence and method

Fully read the design, prerequisites, original HTTP module and the independent installed-provenance report; inspected actual full construction, process lease, source issuers/auth/mutation composition, account context, privacy/session/coordinator initial/terminal predicates and existing custody tail. Read-only shell/source/hash inspection only; no Python, imports, statics, tests, native acquisition, Git or source changes.

- Design: `9b2397d4ddad1a9f4ee731266b00be58ea421f17a9fed8d4ea595c33a7cd8fda`.
- Prerequisites: `9d57b4e1966ff455892959d54ab9e4ce56ca63d0739c7bb3b10da114dd04511b`.
- Installed-provenance review: `738f97bb21472a1f12fed095637f28e1f91dcefe2a610a302632c31cfdc78aca`.
- Original HTTP source: `fdb0b7cf6b1521c01068bb04607f51c84826131f47a7f584dc09e61a575ac622`.
- Production container: `820dd62834bb628d76ebec809a959cc70f97622a7a79c9ab26e0cfcf302d0752`.
- Real lease implementation: `90d6056f0dc81b211fadad3b019da38eddfc10e9268851a3bb5dee6e8f811eb7`.
- Existing owner custody: `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97`.

No HTTP/native pass, cleanup acceptance, installed-intact positive or completed goal is claimed.
