# Owner Search Phase 1 corpus source map

Date: 2026-09-22

Scope: close the remaining Phase 1 `GET /api/v1/search` corpus ambiguity from
existing accepted owner-read sources. This is not a general owner-read inventory and
does not move the Phase 2 device-alias capability into Phase 1.

## Decision

The implementable Phase 1 corpus is exactly:

1. **currently rendered/registered owner-console route labels**;
2. **active household profile display labels**;
3. **visible provider configuration names** (`OpenAI` and, when configured and
   returned, `Qwen`); and
4. **backup confirmation labels whose already-authorized backup summary contains a
   non-null label**.

There are no Phase 1 `device` results. Device aliases are a Phase 2 capability, not an
empty Phase 1 repository; the earlier scope adjudication establishes that distinction
(`.superpowers/sdd/owner-search-phase1-scope-adjudication.md:11-72`). The Phase 1 UI
copy must therefore describe the installed corpus rather than claim that devices were
searched (`:122-137`).

This is not a profiles-only inference from fixtures. Profiles, provider names, and
backup confirmation labels are the only current Phase 1 owner-read values that are
both (a) already authorized for this owner and (b) genuine navigational or
configuration/record labels. The remaining DTO values are counts, state summaries,
identifiers, action copy, integrity/provenance, or private body content.

The outer privacy rule remains controlling: global search is limited to route names,
device aliases, and owner-authorized records, and authorization/filtering occurs
before labels are returned
(`docs/superpowers/specs/2026-08-27-tuntun-six-phase-ui-ux-design.md:177-190`). It is
a safe navigation/configuration projection, never a body or hidden-metadata search
(`docs/superpowers/plans/2026-08-27-tuntun-six-phase-ui-execution.md:15-29`).

## Included source bindings

| Source | Why it is already authorized label data | Phase 1 result binding |
|---|---|---|
| Owner-console routes | The public target is a closed twelve-value union (`apps/core/src/tuntun_core/api/owner_admin_dtos.py:80-102`). The current client renders the matching twelve-entry route catalogue (`apps/admin/src/app.tsx:168-181`) and owns reviewed English/Hindi labels (`apps/admin/src/i18n.ts:452-463,1006-1017`). These are navigation labels, not record contents. | One `kind="route"` result per currently registered/rendered route that matches. `result_id="route:<route-id>"`; `target_route=<route-id>`; `description=None`. Match both reviewed English and Hindi catalogue labels. Return the canonical English label from the server; the presenter may replace it from `target_route` with its selected-locale catalogue label. Do not add absent future routes merely because the target union can represent them. |
| Active profiles | `ProfileSummaryView` deliberately exposes `display_label` (`apps/core/src/tuntun_core/api/profile_consent_dtos.py:136-174`). The accepted reader authorizes first, scopes rows to the household, rejects `active=False`, rejects every inactive/revoked row, decrypts only the accepted label, and rolls back (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_views.py:129-145,167-213`). | One `kind="owner_record"` result per matching active profile. Exact returned/decrypted `display_label`; `result_id="owner_record:profile:<profile UUID>"`; `target_route="people-identity"`; `description=None`. Deduplicate and order using the internal profile UUID, not display text. |
| Provider configuration | The current owner provider response contains a closed provider discriminator, exactly OpenAI plus optional Qwen (`apps/core/src/tuntun_core/api/provider_budget_read_dtos.py:251-283,334-346`). The provider reader performs exact owner authorization around the current configuration snapshot before returning it (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_provider_budget_views.py:211-295`). “OpenAI” and “Qwen” are existing configuration names, not inferred model/body text. | One `kind="owner_record"` result for each provider present in the same authorized provider-list projection: labels `OpenAI`/`Qwen`; IDs `owner_record:provider:openai` / `owner_record:provider:qwen`; `target_route="ai-budget"`; `description=None`. Do not return a Qwen hit when it is absent from that projection. |
| Backup confirmation labels | `BackupSummaryView` explicitly exposes an optional bounded `confirmation_label` and opaque owner handle (`apps/core/src/tuntun_core/api/lifecycle_dtos.py:45-73,195-225`). The backup reader authorizes the owner, obtains the household snapshot, seals the owner/session-scoped handle, constructs the exact public summary, and rolls back (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_views.py:55-79,116-202`). A non-null label is therefore already-public record-label data, unlike its hash/integrity fields. | One `kind="owner_record"` result only when `confirmation_label` is non-null. Exact label; `result_id="owner_record:backup:<current backh_v1 handle>"`; `target_route="backups"`; `description=None`. The existing handle is already public and fits the 128-character result-ID bound (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_tokens.py:22-38,122-156`). Deduplicate/order by internal backup identity before sealing because handle ciphertext is randomized. |

All four sources must be read only after exact current-owner authorization and inside
the same rollback-only read boundary used by the final search projection. Search must
not call the existing public readers one after another and combine differently timed
snapshots. Source corruption, identity mismatch, or authority loss fails the whole
projection; it is not converted into a partial corpus.

## Exhaustive Phase 1 owner-read disposition

The registered Phase 1 read surface is enumerated at
`apps/core/src/tuntun_core/api/routes/owner_reads.py:101-122,125-383`. The table below
accounts for every source that could superficially look like label material.

| Owner-read DTO/source | Candidate value | Disposition and safe target |
|---|---|---|
| `OverviewView` | Counts and consent health | **Exclude.** These are aggregate status facts, not record labels (`apps/core/src/tuntun_core/api/profile_consent_dtos.py:122-133`). Route label `home` supplies navigation. |
| `OwnerProviderListView` | Provider discriminator; route model/purpose/category/model; review, price, FX, activation evidence | **Include provider name only**, targeted to `ai-budget`, as bound above. **Exclude** model names and all evidence/status fields: they are configuration details/provenance, not labels (`apps/core/src/tuntun_core/api/provider_budget_read_dtos.py:217-311,334-352`). |
| `OwnerBudgetView` | Currency, amounts, bands, freeze/status values | **Exclude.** No record label exists; use the `ai-budget` route label. |
| `OwnerReachyStatusView` / `OwnerOfflineStatusView` | Gesture and prompt `display_text`; state | **Exclude as records.** The text is fixed test/action or consent-prompt copy, not an inventory record label (`apps/core/src/tuntun_core/api/operational_dtos.py:106-120,144-163,325-382`; `apps/core/src/tuntun_core/api/operational_read_dtos.py:30-62,71-92`). Reviewed terms may be route-match aliases for `reachy-offline`, but must not produce separate rows or descriptions. |
| `PrivacyView` | Shield/effect/acknowledgement state | **Exclude.** Operational status has no record label (`apps/core/src/tuntun_core/api/operational_dtos.py:241-292`). Use the `privacy` route label. |
| `OwnerAccessStatusView` | Access mode | **Exclude.** Configuration state, not a named record (`apps/core/src/tuntun_core/api/operational_read_dtos.py:65-68`). Use `privacy-access`. |
| `PasskeyListView` | Credential UUID, capability, factor | **Exclude.** No passkey label exists (`apps/core/src/tuntun_core/api/auth_dtos.py:173-182`); do not turn credential IDs into search labels. Use `privacy-access`. |
| `ProfileView` / `ProfileListView` | `display_label` | **Include active, non-revoked summaries only**, targeted to `people-identity`, as bound above. Inactive/revoked records remain invisible. |
| `ConsentListView` | Purpose name plus dynamic state sentence in `display_text` | **Exclude.** The current reader constructs a status sentence, not a stable record label (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_consent_views.py:29-47,154-199`). “Consent” may be an ordinary route-match alias for `people-identity`; do not index state sentences or create one row per purpose/profile. |
| `EnrollmentView` | Enrollment UUID, modality, state | **Exclude.** The DTO has no label (`apps/core/src/tuntun_core/api/identity_memory_dtos.py:103-140`); do not expose an identifier or state as one. Use `people-identity`. |
| `MemoryListView` / `MemoryView` | Opaque metadata; state/event summaries, semantic subject/object, preference key/value, procedure name/tool label, relation note, policy key/value | **Exclude all memory records.** The list intentionally has no label and only opaque administrative metadata (`apps/core/src/tuntun_core/api/identity_memory_dtos.py:390-415,454-456`). Every apparent label in the detail union is private/body-derived content (`:259-350,417-450`), expressly barred from search and from title/source/provenance inference (`six-phase-ui-ux-design.md:258-278`). Use the `memory` route label only. |
| `BackupListView` | `confirmation_label`; handle; state, size/count bands, integrity/hash | **Include only non-null confirmation labels**, targeted to `backups`, as bound above. Exclude handle as display text and exclude every lifecycle/integrity/hash fact. |
| `ApprovalListView` | `summary`; kind/risk/state/impact | **Exclude.** `summary` is an approval presentation/status summary rather than a stable record name (`apps/core/src/tuntun_core/api/owner_admin_dtos.py:203-216`; `apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_views.py:514-553`). Use the `approvals` route label. |
| `AuditListView` | Reason code, category/outcome, public hash | **Exclude.** These are audit body/provenance/integrity facts, not a label (`apps/core/src/tuntun_core/api/lifecycle_dtos.py:132-149`), and audit-body search is expressly prohibited. Use the `audit` route label. |
| `OwnerConsoleCapabilitiesView` | API paths/capability flags | **Exclude.** Registration controls whether navigation/search exists; paths and hidden feature metadata are not result labels (`apps/core/src/tuntun_core/api/owner_admin_dtos.py:171-191`). |

`/api/v1/search/status` concerns the separate web-search/status stream and is not an
Owner Search corpus source. Its copy, citations, providers, and result bodies must not
enter this index.

## Closed matching, ordering, and identity policy

These are ordinary implementation/presentation decisions. They do not change the
corpus or authority:

- Normalize the query and approved candidate labels with NFC, trimmed/collapsed
  whitespace, and locale-independent case folding. Preserve the exact validated query
  in `OwnerSearchView.query`.
- Rank exact normalized match before token-prefix, then substring. Use a deterministic
  source priority (`route`, `profile`, `provider`, `backup`) and source identity as the
  final tie-break. Do not rank on body text, evidence, state, timestamps, or randomized
  ciphertext.
- Deduplicate by logical source identity, collect authorized results through
  `limit + 1`, return at most `limit`, and set `truncated` exactly when another
  authorized match exists.
- Route aliases may include the reviewed English/Hindi catalogue terms and narrowly
  documented task synonyms such as “consent” or “passkey.” An alias changes matching
  only: the result remains the one route row with its closed target, not a synthetic
  owner record.
- Keep every description `None` in Phase 1. The optional field does not justify new
  status copy or private snippets.
- The public result contract already requires a bounded unique ID, label, closed
  target, exact echoed query, at most twenty results, and a truncation bit
  (`apps/core/src/tuntun_core/api/owner_admin_dtos.py:94-102,145-168`). No new public
  subtype, deep link, or identifier scheme is necessary.

Route-label localization is presentation plumbing, not a corpus blocker. The backend
filter has no locale, while the client already has both reviewed catalogues
(`apps/admin/src/app.tsx:168-181`; `apps/admin/src/i18n.ts:452-463,1006-1017`). Matching
both catalogues and presenting the label from the returned closed route ID avoids a
new API locale or drifting free-form server copy.

## Boundary between delegated choices and approval-requiring expansion

The closed corpus, normalization, tier order, source priority, namespaced IDs,
`description=None`, route aliases, and presenter-side route localization are small
implementation/presentation choices within the accepted search requirement. They do
not expose a field that the same authorized owner could not already read.

The following are not needed for Phase 1 and require an explicit corpus/product
decision before later addition, although their current values may already appear on
another owner page: approval summaries, consent state sentences, Reachy gesture or
prompt copy, provider model/evidence fields, backup lifecycle/integrity metadata,
passkey or enrollment identifiers, and audit reason/category/hash fields. Their DTO
presence alone does not turn them into record labels or search terms.

The following are genuine privacy/authority or cross-phase expansions and require
major approval rather than delegated implementation judgment:

- creating/searching device aliases before the Phase 2 alias authority is installed;
- exposing inactive, revoked, deleted, tombstoned, cross-household, or otherwise
  policy-hidden profile/record labels;
- searching or returning any memory body, summary/title, source wording, semantic or
  preference/procedural content, audience-derived snippet, or private provenance;
- searching audit/document bodies, secrets, hidden feature metadata, biometric/person
  candidates, camera media, or raw device facts;
- adding a new deep-link target, public subtype, or persistent opaque identifier/key
  lifecycle merely for search.

No irreducible major choice remains for the recommended Phase 1 corpus. Any later
addition should be reviewed as a named source/label/visibility/target tuple rather
than inferred from a DTO's existence.
