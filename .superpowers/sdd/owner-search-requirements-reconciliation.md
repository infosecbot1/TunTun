# Owner Search requirements reconciliation

Date: 2026-09-22

Scope: Owner Search (`GET /api/v1/search`) only, not web-search status. This is a
read-only reconciliation of the current preflight against accepted Phase 1/UI
requirements and existing contracts. No implementation or new design approval is
proposed.

## Bottom line

The preflight correctly identifies missing production composition, but overstates
several small deterministic choices as product blockers and mischaracterizes the
capability flag. The accepted requirements already fix the outer corpus and privacy
boundary: authenticated global search is limited to **registered route names,
household device aliases, and owner-authorized record labels**, is filtered on the
server before labels are returned, and never searches private bodies or hidden
metadata (`docs/superpowers/specs/2026-08-27-tuntun-six-phase-ui-ux-design.md:177-190`;
`docs/superpowers/plans/2026-08-27-tuntun-six-phase-ui-execution.md:15-29`).

A conservative Phase 1 projection does not need a new user decision merely because
normalization, tie order, descriptions, or namespaced IDs are not specified. It may
search the already-authorized active profile labels and registered route labels,
while returning no device hits because Phase 1 has no household device aliases. It
must not substitute a device UUID, kind, certificate fact, Reachy status, memory
metadata, or another private record for the missing alias source.

## What is already fixed

### Corpus and visibility

- The three allowed classes are route names, device aliases, and owner-authorized
  records. Search is a safe navigation/configuration projection, not a general data
  search (`six-phase-ui-ux-design.md:177-190`; `six-phase-ui-execution.md:26-29`).
- Server authorization/filtering precedes label return. Owner status is not universal
  read authority, and authorization applies before listing, decrypting, projecting,
  searching, or counting bodies
  (`six-phase-ui-ux-design.md:263-278`).
- Raw transcripts, another subject's private memory, memory/search snippets or
  titles not otherwise authorized, face/person candidates, camera media/person
  search, document/audit bodies, secrets, and hidden feature metadata are excluded
  (`six-phase-ui-ux-design.md:187-190,265-278`;
  `six-phase-ui-execution.md:22,29`). This is a prohibition, not an open corpus
  option.
- Route hits must represent installed/registered navigation rather than hidden or
  absent features: signed feature registration controls route/navigation exposure
  (`six-phase-ui-execution.md:26`). The public target is already a closed twelve-ID
  union (`apps/core/src/tuntun_core/api/owner_admin_dtos.py:80-94`).
- The accepted metadata reader provides one concrete safe Phase 1 `owner_record`
  source: household-scoped active, non-revoked profile labels, decrypted only after
  exact owner authorization and returned from a rollback-only UoW
  (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_views.py:53-55,
  86-145,167-213`). Reusing that visibility is narrower and safer than inventing a
  new search-specific visibility rule.
- The Phase 1 `devices` table has identity, kind, pairing/revocation, and sequence
  facts but no alias (`apps/core/src/tuntun_core/adapters/sqlcipher/foundation_0001.py:
  89-110`). Device aliases are explicitly household configuration in the later home
  and device design (`six-phase-ui-ux-design.md:280-288`). Therefore “no configured
  alias, no device search result” is faithful; a raw device fact is not an alias.

### Public request/result contract

- Query is non-empty, control-free, and at most 64 characters. Limit is 1..20,
  default 8 (`owner_admin_dtos.py:21-28,94-102,145-147`).
- Result kind is exactly `owner_record|device|route`; every result has a bounded
  result ID, display label, one closed target route, and optional description.
  Responses contain at most 20 results, unique result IDs, the exact echoed query,
  and a required `truncated` boolean (`owner_admin_dtos.py:80-102,150-168`).
- The route canonicalizes the exact filter, rejects extra/non-canonical query shape,
  requires the exact response/item types, and terminally revalidates owner context
  (`apps/core/src/tuntun_core/api/owner_reads.py:248-298`;
  `apps/core/src/tuntun_core/api/routes/owner_reads.py:351-365`).
- The UI trims the input, calls the server with limit 8, rejects a mismatched echoed
  query, renders only returned label/description, and navigates only to the returned
  closed route (`apps/admin/src/app.tsx:559-590,1123-1201`). It does not locally
  search private management payloads.

### Labels and localization boundary

- Owner-console display supports English and Hindi; user-entered labels/search may
  be Hinglish, while technical identifiers remain invariant
  (`six-phase-ui-ux-design.md:30-43,574-581`).
- The current client already owns the twelve route IDs and reviewed English/Hindi
  route labels (`apps/admin/src/app.tsx:168-181`;
  `apps/admin/src/i18n.ts:452-463,1006-1017`). The backend has no locale field in
  `OwnerSearchFilter`; that is a presentation-plumbing gap, not an unresolved
  authority or corpus decision.

### Capability meaning

`owner_search_available` is contractually the registration flag for
`/api/v1/search`, not a live data-source health probe. The DTO requires it to agree
with membership in `read_paths` (`owner_admin_dtos.py:171-188`), and the route is
registered and included in `_COMPOSED_READ_PATHS`
(`routes/owner_reads.py:101-122,144-160,504-510`). The UI separately maps a failed
search call to its unavailable state (`apps/admin/src/app.tsx:347-351,559-586,
1141-1151`). Static `true` plus a fail-closed `503` is therefore coherent. The
preflight's claim that capability advertising is “ahead” of production source
readiness (`owner-remaining-three-read-source-preflight.md:21-27,51-57`) should not
drive a capability change.

## Ordinary delegated choices, not user blockers

These choices must be documented and tested, but they do not widen authority:

| Area | Faithful bounded choice |
|---|---|
| Match normalization | Deterministic Unicode normalization, whitespace normalization, and locale-independent case folding over approved labels/aliases only. Supporting both reviewed English/Hindi route aliases and user-entered Hinglish labels is compatible with the language requirement. |
| Match/rank | A simple documented prefix-before-substring (or token-prefix) rule, then deterministic kind/source and stable-ID tie-break. No relevance model or body-derived score is required. |
| Ordering/deduplication | Total deterministic order and deduplication by the logical source identity. Exact kind priority is presentation policy, not a privacy expansion. |
| Truncation | Bounded `limit + 1` selection after filtering/deduplication; return at most `limit` and set `truncated` iff another authorized match exists. This follows directly from the fixed limit/boolean shape. |
| Result IDs | Deterministic namespaced IDs from already-public source identities, such as `route:<route_id>` and `owner_record:profile:<profile_uuid>`. The contract requires bounded uniqueness, not a new opaque-token/key lifecycle (`owner_admin_dtos.py:99-102,158-168`). |
| Descriptions | `None` or short content-minimal copy derived from the approved source class. The optional field does not require a new product decision. |
| Route-label localization | Use one versioned/parity-checked catalogue and either pass the selected display locale to the server or localize route hits from the returned closed route ID in the presenter. Choosing between those small mechanisms is implementation/presentation work; duplicating drifting free-form labels is not. |
| Phase 1 record minimum | Active profile display labels are a defensible first `owner_record` class because that exact label and visibility are already owner-readable. The specification does not require every possible owner DTO to become globally searchable in the first projection. |
| Empty device class | Until a real household alias source exists, return no `device` hits. This does not change the accepted corpus; it truthfully reflects that the allowed datum is absent. |

This classification is consistent with the prior audit's own observation that most
normalization/ranking/truncation choices are small once visibility is fixed
(`owner-search-sources-next-audit.md:94-106,192-199`) and with the critical-path
instruction not to elevate every order/codec detail into a user decision
(`phase1-next-critical-path.md:21-32`).

## Genuine user/product choices only if scope is expanded

1. **Additional owner-record classes or fields.** Making approvals, backups,
   passkeys, enrollments, memories, audit entries, or other records globally
   discoverable requires an explicit per-class safe label/description and visibility
   decision. Body/title/source/provenance/audience-derived search is already forbidden;
   it cannot be inferred from the existence of another owner read.
2. **Inactive/revoked/tombstone discovery.** Current accepted profile reads reject
   inactive/revoked rows. Surfacing them in global search would intentionally widen
   visibility and requires an explicit lifecycle/admin-search decision. The safe
   default is to mirror current active-only visibility.
3. **A Phase 1 device-alias authority.** Adding alias storage, mutation authority,
   generation/retention rules, or mapping current device IDs/kinds to invented labels
   is new product/schema authority. The two faithful alternatives are: keep device
   results empty until the later alias authority exists, or explicitly authorize a
   bounded Phase 1 alias feature. Raw identifiers are not a third alternative.
4. **New persistent opaque search identities.** Ordinary namespaced IDs need no
   approval. A new rotating/keyed opaque identifier scheme with durability or
   correlation semantics would introduce a separate key/privacy contract and should
   be approved only if such opacity is actually required.

Changing forbidden-body rules, exposing unregistered routes/hidden features, or
weakening server-side authorization is not an available “alternative”; it would
require amending the controlling specification.

## Corrected readiness statement

Owner Search is not blocked on tie-breaking, label prose, result-ID syntax, or live
capability signaling. Its safe minimum is already bounded by accepted requirements:
registered route labels plus active owner-authorized profile labels, no device result
without an actual household alias, server filtering before label release, bounded
deterministic matching/order/truncation, and the existing exact owner-authority and
terminal-revalidation boundary.

A user decision is needed only if the intended Phase 1 result set must go beyond
that minimum—especially to add device-alias state, inactive/tombstone discovery, or
new globally discoverable record classes/fields. The preflight remains correct that
no production adapter/source bundle is currently bound; building that adapter is a
separate implementation task, not part of this reconciliation.
