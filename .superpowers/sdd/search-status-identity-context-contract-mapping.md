# Explicit-profile/current-turn identity contract map

2026-09-23. SOURCE ONLY. Only this report was created. No runtime, imports,
collection, tests, statics, SQL execution, external/device access, Git writes,
or other edits. `core/` means `apps/core/src/tuntun_core/`; `plan` means
`docs/superpowers/plans/2026-08-27-tuntun-phase1-identity-memory-execution.md`;
`anchor` means `docs/superpowers/specs/2026-08-27-tuntun-phase1-anchor-design.md`.
Observed versions below are not a freeze; the answer-path writer owns concurrent
production work. This report adopts no new design.

## Finding

Explicit non-biometric selection is already mandatory, not a newly requested
feature: anchor:542,547,570,611. Section 9 is actually at anchor:320–350 in
this checkout. Automatic biometrics may remain absent; explicit selection and
Guest cannot. However, those requirements do **not** supply a complete accepted
evidence/lifetime protocol for converting a choice into current identified
authority. No genuine explicit-selection/current-turn producer exists in the
inspected production sources.

This is more than an identity-reader wiring gap. Actual provider route validation
requires the durable session's speaker to equal the identified subject, while
the live-session producer owns exclusively Guest rows. Both seams must close.

## Existing authority and precise source map

* **Policy:** anchor:324–338 permits identified personalization, requires Guest
  for ambiguous/conflicting/uncertain/non-consenting interactions, and separates
  explicit non-biometric choice from failed biometric liveness. Anchor:343–350
  independently requires per-action confirmation, typed PIN/passkey, and fresh
  passkey according to risk. Anchor:253–254 preserves purpose-specific consent,
  immediate revocation and monotonic subject-authority generations.
* **Planned biometric producer, not implemented explicit selection:**
  plan:3608,3654–3685,3795–3837 defines `IdentityFusionService.resolve` and
  `CurrentIdentityState.require_current`: current scoped profile, modality
  consent, template/model acceptance, quality/liveness/conflict filtering;
  VERIFIED expiry is the minimum evidence expiry. Plan:3237 and 3723–3751 use
  ten-second biometric windows. Plan:7590 says explicit selection is a separate
  personalization-only path; it defines no selector, selection receipt or TTL.
  Plan:7283 and 7376 require session-current identity revalidation for memory,
  but are consumers, not implementations of that identity authority.
* **DTO is not provenance:**
  `packages/contracts/src/tuntun_contracts/identity.py:20–63` restricts evidence
  modalities to face/voice; IdentityRequest binds household/session, without
  turn; IdentityDecision contains only status/subject/reason/expiry. Its validator
  checks subject shape, not origin. A fabricated VERIFIED object passes shape.
  `ports.py:167` exposes fusion's protocol; no implemented fusion service or
  explicit selection producer was found under `apps/core/src`.
* **Real current admission producer:** `core/services/sessions/manager.py:141–231`
  provides an exact active turn's household/context-session lease and privacy-
  admitted SessionAdmission; it rejects wrong/ending/ended contexts and cancelled
  results. Session-end callbacks exist at :132–139,355–371,571–591. These establish
  admission/lifecycle, not who is speaking or a selection expiry.
* **Real profile/current-state producers:** `core/services/identity/profiles.py:
  234–324` reads scoped current profiles, returns Guest for invalid/revoked
  subjects, and gates custom persona traits on PERSONALIZATION consent. Missing
  that consent gives canonical class defaults, not custom traits. `get_projection`
  explicitly sets `may_retrieve_private_memory=False`. CurrentOwnerAuthority
  (`core/services/identity/current_owner.py:31–77`) verifies household owner state,
  not conversation speaker evidence.
* **Actual authentication is reusable only within its binding:**
  `core/services/auth/local.py:261–268,691–724` consumes an exact action-bound
  grant once, checks current subject and expiry, and produces AuthContext.
  `core/api/owner_auth.py:338–397` verifies a one-use, request/body-bound loopback
  proof and revalidates AdminSessionPrincipal. That is genuine admin authority,
  not a current-turn speaker assertion or authority to impersonate every profile.
  Neither a spent `consent.grant` grant nor login alone produces selection.
* **No selection ingress:** `core/api/routes/profiles.py:47–101` exposes
  export/delete; `core/api/routes/session.py:34–100` exposes simulated Guest
  turn/end. Owner profile UI target selection is an administrative target, not
  identity evidence. Focused case-insensitive explicit/profile/identity-selection
  searches across `apps`/`packages` found no conversation-selection producer.
* **Consumers/composition:** `core/services/personalized_turn_context.py:91–92,
  164–192,204–214` relies on the injected reader for origin/current-turn binding;
  it only checks exact DTO, VERIFIED, expiry and UUID. Search authority at
  `core/bootstrap/container.py:2104–2178` likewise adds real profile/consent/privacy
  checks downstream. Installed composition supplies `_GuestOnlyIdentity`
  (`core/bootstrap/installed_live_cloud_production.py:419–424,780`).
* **Durable speaker seam:** `core/services/providers/route_authorization.py:
  470–495` requires `sessions.speaker_subject_id = route.subject_id` for identified
  routes. `core/bootstrap/live_voice.py:288–350,363–393` inserts NULL and checks
  NULL on touch/close. Production searches for `speaker_subject_id` found no
  non-NULL writer. `SqlSessionIdentityRepository` (:1732–1783 in
  `core/adapters/sqlcipher/identity_repositories.py`) only checks Guest-session
  activity/expiry or clears a subject; it is not an identity producer.
* **Revocation foundation:** `core/services/identity/subject_revocation.py:
  251–266,487–533` invalidates durable session identity in the same transaction
  as all required authority families, then enqueues downstream cancellation.
  An ephemeral identity cache must also reject generation drift; clearing the
  SQL speaker alone cannot authenticate or invalidate a cached DTO by itself.

## Minimum implementation seam, after the missing contract is fixed

Add a local explicit-selection producer plus ephemeral current-turn identity
store/reader; do not fabricate biometric evidence. Its acceptance operation needs
an actual accepted selection event, independently verified actor/source and
target, exact admitted household/context-session/turn, current subject generation,
issuance/deadline, privacy generation, and conflict state. Maintain these server-
side even if the public IdentityDecision DTO remains unchanged. The read must
lease the same SessionManager context and revalidate binding, deadline, privacy,
profile state/generation and conflict before returning a decision. Clear on
turn/context end, cancellation/privacy transition, revocation and replacement;
never resurrect an old selection after privacy reopens.

The durable live-session owner must establish and maintain the corresponding
speaker binding under the single writer, including identified touch/close and
revoke-versus-use ordering. An isolated `UPDATE speaker_subject_id` would break
existing Guest-only ownership checks. Compose the same reader for persona,
offline and search consumers. Preserve real profile, consent, private-memory,
action, search-child/Guest, provider and immediate-I/O gates.

## Truly missing policy choices versus implementation choices

1. **Who can select whom, through which accepted evidence?** The baseline does
   not specify voice self-assertion versus authenticated self-selection versus
   owner/guardian-assisted selection, nor authorization to select a different
   adult/child. This matters because VERIFIED selects search eligibility and
   potentially private-memory namespaces. An unrestricted profile picker could
   elevate a child/Guest to adult. Existing admin/auth services are candidate
   foundations, not policy granting that transition.
2. **Selection persistence/revalidation:** no maximum selection age, carryover
   across turns, renewal event, or fresh-selection/reset rule after conflict is
   specified. Ten-second biometric evidence and two-minute action passkeys cannot
   silently become explicit-selection TTLs. Exact binding, immediate invalidation
   and Guest on conflict are already required; choosing cache layout/callback
   implementation is ordinary engineering. A turn-only finite lifetime is a
   conservative proposal, not an observed approved contract.

## Tests supported now; genuine positive proof prerequisites

Use actual admission/privacy/profile/consent/revocation producers with synthetic
external input only. Cover wrong household/session/turn; absent/forged/stale/future
selection; closed context and concurrent cancel/end; expiry boundary; privacy
close/reopen; generation/revocation race; conflicting/ambiguous identity; child
cannot choose adult authority; canonical child/Guest no-search; no private memory
or action assurance from selection alone; separate per-purpose consent; and
cross-turn reuse rejection per the adopted lifetime contract. Verify durable
speaker consistency, identified cleanup, and immediate-I/O revoke-before-consume
denial. Real positive tests must invoke the new accepted selection ceremony and
its producer, not directly insert a speaker row or return a VERIFIED fixture.
These are proposed cases, not executed results. B2+C bounded fixtures remain
useful but cannot claim this missing provenance.

## Observed SHA-256

Paths use the aliases above. Hashes read after source inspection.

| Source | SHA-256 |
| --- | --- |
| Preparation report read first (`search-status-production-answer-context-preparation-report.md`) | 262469df4dbf293cdc26684a9c2717bc93ee27a783202926583d5f98353be28d |
| anchor | 99b76bfce30f82ce32462def71902beabe917f7f9ef4bb5db026d9fcb3672084 |
| plan | b7cda0a2743edb83b7c8dd7e0f73add3ba9232fe4e4ed066480703d9b6c85628 |
| packages/contracts/src/tuntun_contracts/identity.py | c64533613a97f1ff511aaf24f18259893d3e0de7a8dfcb570b94b9e30cfe748f |
| core/services/personalized_turn_context.py | 3e10a824fd105e0cfcc06e13baf45b037550144d60b5c24c3a864ed81115ce30 |
| core/services/sessions/manager.py | 948947986f587554d976ecf250d420eefb868cf59962375586a3244fb57d088d |
| core/services/identity/profiles.py | 0b26af23b20827b869e14854e1dde78e16735a640bd3e19d6df8ae1042923ff9 |
| core/services/auth/local.py | 3824d724b6e515b90769018d41d580faf015903f54c5d9f88adb9f7bf10bac04 |
| core/adapters/sqlcipher/identity_repositories.py | e9bc99be0288b532cc5d96931cd2ba6584e60140db9cd1a58c8f8d3195ca3251 |
| core/services/identity/subject_revocation.py | 0808f2e0cae35c3ae6284fc32729b2f9f9e3a81e904032bd35cafbffd92dcc01 |
| core/bootstrap/installed_live_cloud_production.py | 4728c122079186ab0b44ca1b29b899541206c4c123786f150d9f4ca1f79b99f4 |
| core/bootstrap/container.py | 5b68329a4939efba9d4e7469822f1913c3d35b3d5be7901acaab8968bfad0930 |
| core/api/routes/profiles.py | 99f142d5aca0edd468b76433ed07957479ca84c7b5ac86022e9adfd8c8e1987f |
| core/api/routes/session.py | 432226c6955a282679da35f1215102f56d9b9beb2bd986886ed564f05071303a |
| core/api/owner_auth.py | b8d68c7bc8a5956fa21355d6a9170713d0602d51d98f075505beaf557eade726 |
| core/services/providers/route_authorization.py | e335d940c1ccec9ac23f176ea080b742743deb621aa5265824bcbf13ee0bb7f3 |
| core/bootstrap/live_voice.py | 7c1bd1ca6f88a2bcc0c6da87151b2e2466d6b7f6694fead56d0ed7a0e3849426 |
