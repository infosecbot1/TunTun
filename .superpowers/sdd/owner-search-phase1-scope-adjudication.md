# Owner Search Phase 1 scope adjudication

Date: 2026-09-22

Scope: one requirements question only—whether Phase 1 can truthfully ship Owner
Search without a device-alias capability, and which `owner_record` classes Phase 1
actually requires. This does not authorize implementation or a minimum projection.

## Determination

### Device-alias creation is explicitly Phase 2 work

The controlling Phase 1 anchor says smart-home control is intentionally deferred,
defines the initial scope as no Home Assistant/MOES/home control, and explicitly
excludes Home Assistant and the related device plane
(`docs/superpowers/specs/2026-08-27-tuntun-phase1-anchor-design.md:1-5,19-22,
80-101`). The Phase 1 control-console plan repeats that no smart-home, Reolink,
Home Assistant, multi-room, or NAS implementation enters Phase 1
(`docs/superpowers/plans/2026-08-27-tuntun-phase1-control-console-execution.md:
24-33`).

Phase 2 then explicitly introduces the canonical household inventory, includes
stable device aliases in its scope, adds alias-bearing Home inventory UI, and owns
the `home_aliases` migration with uniqueness/generation rules
(`docs/superpowers/specs/2026-08-27-tuntun-phase2-home-automation-design.md:43-55,
374-384`; `docs/superpowers/plans/2026-08-27-tuntun-phase2-home-automation-execution.md:
2569-2580,3803-3826`). The current Phase 1 `devices` table has no alias column
(`apps/core/src/tuntun_core/adapters/sqlcipher/foundation_0001.py:89-110`).

Therefore Phase 1 is not required—or permitted by inference—to create the later
household alias schema/mutation authority merely to complete Owner Search.

### Device-alias search is cross-phase and conditionally present, not a Phase 1 data source

The global UI specification requires a search whose *allowed* classes are route
names, device aliases, and owner-authorized records
(`docs/superpowers/specs/2026-08-27-tuntun-six-phase-ui-ux-design.md:177-190`).
That same specification says the Phase 1 console is the compact four-area mode and
later groups appear only when their owning phase is installed
(`:154-175`); its introduction likewise forbids advertising absent capabilities
(`:19-20`). The Phase 1 shell task includes filtered global search alongside
manifest-backed later navigation, but does not require a Phase 1 alias repository
(`docs/superpowers/plans/2026-08-27-tuntun-six-phase-ui-execution.md:756-806`).

The phrase “limited to” is an allowlist/privacy ceiling, not an explicit assertion
that all three classes have installed sources in every phase. The closed DTO kind
`device` is a cross-phase response possibility, not proof that Phase 1 owns alias
state (`apps/core/src/tuntun_core/api/owner_admin_dtos.py:80-102,145-168`).

Accordingly, the earlier audits were correct that Phase 1 must not substitute a
Reachy/device UUID, kind, health label, certificate fact, or endpoint name for a
household alias (`.superpowers/sdd/owner-search-sources-next-audit.md:79-89`). They
were too categorical when they treated the absence of a Phase 1 alias source as
proof that the entire cross-phase search contract cannot return successfully.

### “No aliases configured” and “alias capability absent” are different states

- **Capability installed, zero configured aliases:** the reader has an authoritative
  alias source, observes an empty authorized snapshot, and can honestly conclude
  there are no device-alias matches.
- **Capability absent in Phase 1:** there is no alias source to query. Returning no
  device hits can be truthful only as feature absence: the device-alias class is not
  part of the installed corpus. It must not be described or tested as a successful
  zero-row alias query.

The current `OwnerSearchView` has no per-class availability field, while current UI
copy says “owner records or devices” (`apps/admin/src/i18n.ts:506-510,1060-1064`).
Thus an always-empty `device` class is not self-explanatory in the response. A
Phase-1-only successful reader would need the installed-corpus rule and presentation
to remain truthful—for example, feature-aware copy that does not imply an installed
device-alias source. That is a bounded presentation/corpus decision, not authority
to invent aliases.

## Owner-record classes required by Phase 1

No accepted Phase 1 specification or plan enumerates them.

The normative phrase is only “owner-authorized records”
(`six-phase-ui-ux-design.md:187-190`). The Phase 1 shell task says “filtered global
search” without naming profile, approval, memory, backup, passkey, enrollment, or
audit record classes (`six-phase-ui-execution.md:756-806`). The API contract uses
one generic `owner_record` discriminator and carries no record subtype
(`owner_admin_dtos.py:94-102,145-168`).

An active profile is a concrete, safe candidate because the accepted profile reader
already authorizes, decrypts, and returns its display label while rejecting inactive
or revoked rows (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_views.py:
53-55,86-145,167-213`). Contract and app-composition fixtures also use a profile
result as an example (`tests/contract/test_owner_admin_dtos.py:344-393`;
`tests/integration/api/test_owner_app_composition.py:555-574`). Those fixtures prove
shape and delegation; they do not make profiles the complete or mandatory Phase 1
taxonomy.

Conversely, the presence of profile, approval, memory, backup, passkey, enrollment,
or audit DTOs does not make all of them searchable. The controlling visibility rule
requires authorization before searching and expressly forbids hidden/body-derived
or cross-profile discovery (`six-phase-ui-ux-design.md:263-278`; Phase 1 anchor
`2026-08-27-tuntun-phase1-anchor-design.md:389-391`).

Therefore the exact Phase 1 owner-record set remains unresolved. Source evidence
supports active profiles as one possible class; it does not establish either
“profiles only” or “every owner-readable DTO.”

## Reconciliation with the prior audits

- The warning against a **route-only** reader remains sound. Route-only silently
  omits the entire `owner-authorized records` class despite an existing safe record
  candidate; the audit correctly rejects that easier subset
  (`owner-search-sources-next-audit.md:108-115`).
- The warning not to fabricate a device label remains fully controlling
  (`:79-89`).
- The claim that a successful Owner Search necessarily requires a Phase 1
  device-alias source should be narrowed. Alias capability belongs to Phase 2; a
  Phase-1-only corpus may exclude that uninstalled class if this is explicit and
  truthfully presented.
- The current-delta statement that exact record classes/visibility require closure
  remains correct (`.superpowers/sdd/owner-search-read-current-delta.md:19-28`).
  Matching, tie order, truncation, and namespaced IDs remain downstream small design
  choices, as the earlier audit itself recognizes
  (`owner-search-sources-next-audit.md:94-106,192-199`).

## Explicit unresolved items before source release

1. **Closed Phase 1 `owner_record` taxonomy.** State exactly which already-authorized
   record labels are included. Current evidence does not select profiles only or all
   owner DTOs.
2. **Installed-corpus semantics.** Confirm that Phase 1 excludes the uninstalled
   `device` alias class and Phase 2 adds it when `home_aliases`/Home inventory is
   registered. This is different from querying an installed alias source with zero
   rows.
3. **Truthful Phase 1 presentation.** If Owner Search succeeds before Phase 2, the
   UI must not claim it searched device aliases when that capability is absent. The
   current generic empty/pending copy mentions devices.
4. **Per-class safe fields/targets.** For every approved owner-record class, bind the
   already-visible label, optional content-minimal description, closed target route,
   and existing visibility rule. Do not infer body/title/source fields merely because
   a separate owner read exists.

## Faithful bounded alternatives

- **Phase 1 corpus decision:** explicitly approve installed routes plus a named
  closed set of already-authorized owner-record labels (active profiles are one
  source-backed candidate), with device aliases absent until Phase 2 and matching UI
  copy. This requires corpus adjudication but no Phase 1 alias schema.
- **Defer successful Owner Search:** retain fail-closed `503` until the closed
  owner-record taxonomy is approved. This need not wait for Phase 2 if the first
  alternative is approved; it simply avoids presenting an unspecified corpus as
  complete.

Adding a new Phase 1 alias repository/mutation surface is not a small third
alternative. It would move Phase 2 topology authority into Phase 1 and requires an
explicit specification/scope change.
