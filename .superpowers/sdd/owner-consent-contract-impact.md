# Owner consent projection contract impact

Date: 2026-09-21  
Scope: generated schema/client/frontend impact only, using the retained consent
reader audit as context. This is design input, not approval or implementation.

## Exact contract propagation

`apps/core/src/tuntun_core/api/profile_consent_dtos.py` is authoritative.
`ConsentView` is both a registered supporting DTO and an inline `$defs` member of
`ConsentListView`; `ConsentListView` is the GET
`/api/v1/profiles/{profile_id}/consents` response. Consequently a change to
`ConsentView.state` or `updated_at` appears twice in generated output:

- `packages/contracts/openapi/admin-v1.yaml`: standalone `ConsentView` and nested
  `ConsentListView/$defs/ConsentView`, plus the GET response reference.
- `apps/admin/src/api/generated/admin-v1.ts`: the same standalone/nested types and
  operation `owner_get_profiles_by_profile_id_consents`.

The low-level browser client already derives the route and response type from that
generated file. `apps/admin/src/api/client.ts` allowlists the GET, materializes the
profile UUID path and returns the generated type, but only performs bounded JSON /
media checks, not a `ConsentListView` runtime shape check.

There is no higher-level or visual consumer today. `adminReadPaths` and
`AdminApiClient` in `apps/admin/src/api/owner-console-client.ts` expose profile
pages only, not per-profile consents. `PeopleIdentityView` in
`apps/admin/src/app.tsx` displays `ProfileSummaryView.consent_health` as a raw pill;
it never calls the consent-list route and never displays `ConsentView.display_text`,
state, or timestamps. The approval and memory pages' similarly named consent
health fields are different contracts and are not consumers of `ConsentView`.

One coupling must be avoided: the current module-wide `ConsentState` alias is also
used by mutation response `ConsentReceiptView`. Blindly adding
`not_yet_valid|authority_changed` to that alias widens the generated grant/revoke
receipt schema even though its validator permits only granted/revoked decisions.
Use a projection-specific state type for `ConsentView` (or otherwise keep the
receipt wire type unchanged); the two new values are read-only explanations and
must never appear to grant mutation authority.

## Candidate projection contract

- Adult/owner order (exactly 7): `face`, `voice`, `personalization`, `cloud_stt`,
  `cloud_reasoning`, `cloud_tts`, `web_search`.
- K2/N1 order (exactly 8): `face`, `voice`, `personalization`, `cloud_stt`,
  `cloud_reasoning`, `cloud_tts`, `child_durable_memory_v1`,
  `private_beta_child_trial`.
- Projection states: `granted`, `revoked`, `expired`, `missing`,
  `not_yet_valid`, `authority_changed`. The last two are explicitly
  nonauthorizing. Corrupt HMAC/scope/type/order remains whole-read failure, not a
  seventh display state or partial list.
- `updated_at` becomes `AwareDatetime | None`, with `None` permitted only for a
  proven never-recorded applicable purpose (`missing`). Every receipt-backed state
  uses the authenticated latest receipt's `created_at`; expiry does not rewrite the
  decision time. Enforce the conditional in DTO validation and tests. The simple
  generated TypeScript type will necessarily be `string | null` for every state,
  so the state/null invariant remains a documented and tested semantic unless the
  DTO is redesigned as a discriminated union.
- Freeze one safe, purpose-specific copy string for all states and return it
  verbatim; do not derive it from receipt policy/disclosure data or persisted
  profile content. The current request has no locale parameter and `display_text`
  has no language tag, while the console switches English/Hindi. Therefore this
  slice can honestly promise canonical static copy, not localized server copy;
  localization would require a separate copy-key/locale contract decision.

## Compatibility treatment

The repository norm says public contracts use SemVer and a breaking field or
semantic change creates a new version
(`docs/superpowers/specs/2026-08-27-tuntun-program-architecture-a-h.md`, public
contract compatibility rules). Adding closed-enum values breaks strict old clients,
and changing required `updated_at: string` to nullable breaks their assumptions.

Practical treatment: because this GET is still production-unavailable and no
frontend consumes a successful payload, make the change only as one atomic
pre-availability/pre-release v1 contract correction, regenerate server schema and
client together, and record that no successful old payload was supported. Do not
ship mixed old/new artifacts. If any independently released consumer is already
entitled to Owner API 1.0.0 compatibility, this exception is unavailable: publish a
new major DTO/route (v2) and retain v1 for the documented migration window. A minor
version or silent in-place widening is not SemVer-compatible. The present OpenAPI
identity is `1.0.0` even though the product package is beta, so the design must
explicitly choose and document the pre-release exception rather than infer it.

## Minimal owned change sets

1. **Projection contract and authority**
   - `apps/core/src/tuntun_core/api/profile_consent_dtos.py`: projection-only six
     state type, nullable/validated `updated_at`; do not widen mutation receipts.
   - `apps/core/src/tuntun_core/services/identity/consent.py`: add an authenticated
     latest-decision assessment/result while preserving existing
     `require_current*` and `assess_current*` APIs.
   - New `apps/core/src/tuntun_core/adapters/sqlcipher/owner_consent_views.py`: one
     same-UoW reader owning the two ordered purpose tuples, safe-copy registry and
     DTO projection; it consumes the existing production `ConsentService` rather
     than duplicating verification.
   - `apps/core/src/tuntun_core/bootstrap/owner_read_views.py` and
     `apps/core/src/tuntun_core/bootstrap/owner_mutations.py`: inject the existing
     `action_memory.child_memory_consents` service and replace only the consent
     reader's unavailable binding. No new runtime service is needed.
   - Focused DTO/service/reader/composition/real-runtime tests, including all six
     states, exact order/count/copy, missing-null invariant, corrupt-row whole-read
     denial, preserved current-assessment behavior, and no writes.

2. **Generated public artifacts**
   - No generator logic change is expected. Update the DTO/tests first, then run:
     `.venv/bin/python scripts/generate_openapi.py --write`
     and `pnpm --filter @tuntun/admin generate:openapi`.
   - Check with `.venv/bin/python scripts/generate_openapi.py --check` and
     `sh scripts/generate_openapi_client.sh` (the latter regenerates the TS client
     and fails on drift). Review both duplicate ConsentView schema locations.
   - Contract ownership: `tests/contract/test_owner_profile_consent_dtos.py`,
     `tests/contract/test_owner_api_openapi.py`, and generated-artifact determinism
     coverage in `tests/contract/test_contract_generators.py` only if identity or
     version metadata is intentionally changed.

3. **Typed facade and small read-only People/Identity disclosure**
   - `apps/admin/src/api/owner-console-client.ts`: export the generated consent
     list type, add `consentList(profileId)`, exact runtime validation (including
     ordered max-eight rows, closed purposes/states, nullable timestamp invariant),
     and session-change protection matching `profilePage`.
   - `apps/admin/src/app.tsx`: People/Identity may request and disclose one
     profile's rows; render server safe copy, state and nullable timestamps. Add no
     grant/revoke controls in this slice.
   - `apps/admin/src/i18n.ts` owns only surrounding headings/status/fallback labels;
     `apps/admin/src/styles/global.css` owns the disclosure styling. Cover facade,
     component, accessibility/localization and generated type assertions in
     `apps/admin/src/api/owner-console-client.test.ts`, `apps/admin/src/app.test.tsx`,
     `tests/unit/admin/owner-console-client-types.ts`, and the focused e2e/a11y test.

Concrete concerns: shared `ConsentState` would accidentally widen mutation
receipts; flat OpenAPI cannot express missing-only nullability; server copy is not
localized under the current route; and an in-place v1 change is defensible only as
an explicit never-available pre-release correction.
