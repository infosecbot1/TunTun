# Owner Search design and plan — independent review

Date: 2026-09-22

Reviewed immutable inputs:

- `.superpowers/sdd/owner-search-design-draft.md`, SHA-256
  `90ac7ee2f495cbb9fdd72418f84c26dfc041402fb5b3c4761b2c398dc42da659`;
- `.superpowers/sdd/owner-search-plan-draft.md`, SHA-256
  `eddbb31cd3910090de0cc8a0a8997bf8c90745d00e56f8b50c84ea279781613f`.

This is a static design/plan review, not source or runtime acceptance. The adopted
four-source corpus and its 16-profile/256-backup bounds were treated as controlling
choices rather than reopened.

## Verdict

- **Spec/design: Needs two bounded fixes.** The authority, storage, crypto, source
  scope, result identities, registration-versus-health, and lifecycle choreography
  are implementation-ready. The match-selection text currently includes nonmatches,
  contradicting the connected example, and the UI test plan does not prove all twelve
  bilingual route mappings.
- **Plan quality: Needs the same two fixes.** The implementation sequence, connected
  RED, genuine lower-level RED, caller migrations, final offline gates, and separately
  held browser gate are otherwise concrete and executable.
- **Recommendation: Do not release implementation until I1 and I2 are incorporated
  into both drafts.** They are small internal precision/test changes; no new privacy,
  corpus, API-shape, schema, or retention decision is required.

## Findings

### Critical (Must Fix)

None.

### Important (Should Fix)

1. **The ranking algorithm currently returns candidates that do not match the query,
   and a normalized-empty query can therefore expose the front of the whole corpus.**
   The design assigns tier 3 to “no match” and then says to sort the complete corpus
   and take `limit + 1` without first excluding tier 3
   (`owner-search-design-draft.md:267-289`). The plan repeats that omission in the
   projector steps and even names a test that orders a “nonmatch” tier
   (`owner-search-plan-draft.md:217-225,272-280`). That behavior contradicts the
   connected `query=Home` oracle, which requires exactly `route:home` and
   `truncated=False` despite other authorized catalog/profile candidates
   (`owner-search-plan-draft.md:148-169`), and it makes the advertised empty state
   unreachable for any nonempty corpus. The existing public filter accepts any
   non-control string of length 1–64, including whitespace-only text
   (`apps/core/src/tuntun_core/api/owner_admin_dtos.py:95-98,145-147`); after the
   specified trim/collapse normalization, an empty normalized query would
   `startswith`/substring-match every label unless explicitly handled. Define the
   eligible set as tiers 0–2 only, discard tier 3 before deduplication, limiting, and
   `truncated`, and add pure cases proving an unknown term returns empty/false and
   unmatched rows do not make a matched page truncated. Also define and test
   normalized-empty behavior. The least expansive choice consistent with the
   read-only DTO/no-contract-change boundary is a successful empty result; choosing
   HTTP 422 instead would require an explicit validation-scope amendment.

2. **The presenter matrix proves only one of the twelve target-to-locale mappings.**
   The design requires every route result to ignore the server English label and use
   the current locale label selected by `target_route`
   (`owner-search-design-draft.md:321-327`). The implementation adds a new total
   lookup (`owner-search-plan-draft.md:635-641`), but the unit RED exercises only
   `people-identity` in Hindi (`owner-search-plan-draft.md:614-622`) and the E2E
   exercises only `privacy-access` in Hindi (`owner-search-plan-draft.md:656-664`).
   Static catalog parity proves that the route array and translation files contain
   the right values; it does not prove the new presenter lookup maps each closed route
   ID to its correct key. A swapped lookup for any of the other ten routes could pass
   all named gates. Prefer deriving the presenter key from the existing `routes`
   catalogue rather than duplicating a mapping, and parameterize the presenter test
   across all twelve IDs in English and Hindi while also asserting the server label
   is ignored for route rows. Keep the existing exact-record-label and navigation
   assertions.

### Minor (Nice to Have)

None.

## Source-interface and fallout reconciliation

No concrete interface mismatch was found in the named implementation path:

- `ProfileSnapshotData` is already an immutable scalar tuple, and
  `_profile_snapshot` performs exact envelope, UUID, class, integer, timestamp,
  household, and chronology validation
  (`owner_metadata_snapshots.py:95-135`). The proposed active-only sentinel helper
  can reuse it without returning SQL rows.
- `BackupSnapshot` and `_snapshot` expose the full existing lifecycle/manifest/label
  validation needed by the proposed complete enumeration
  (`owner_backup_snapshots.py:49-73,101-185`). Adding the selected household scalar
  outside `_snapshot` is necessary and is correctly called out by the design.
- The production backup reader derives `BackupTokenCipher` from
  `keys.profile.root_key/key_id` (`owner_backup_views.py:55-79`), matching the draft's
  proposed search token construction; no invented key slot appears.
- The actual production authority exposes both exact-factory binding and same-UoW
  sole-owner admission (`owner_passkeys.py:360-384`), matching the proposed
  constructor and two-admission sequence.
- `build_owner_read_ports` already receives the exact provider source bundle and
  currently binds only search/status/audit to the unavailable closure
  (`owner_read_views.py:36-71,177-201`). The catalog can therefore use
  `provider_budget_read_sources.provider_defaults` without adding a container
  argument or calling the provider reader.
- The current filtered-read route rejects bodies, duplicate/noncanonical scalars,
  and unknown fields before dispatch, maps ordinary reader exceptions to the
  existing no-store 503, then performs final owner-context revalidation
  (`api/owner_reads.py:264-298,503-545`). The HTTP negative matrix is aligned with
  that real wrapper.

The caller inventory is also complete for the currently visible graph. Direct
`build_owner_read_ports` callers are the four named overview/offline/privacy/Reachy
HTTP fixtures plus its production parent and composition tests. Parent-runtime
consumers affected through `build_owner_profile_mutation_runtime` are covered by the
profile results/mutations, memory mutations, approval HTTP, overview HTTP, provider
budget HTTP, owner profile composition, owner read composition, and runtime gates in
the plan. The five fieldless `ProviderDefaultsDocumentV1.model_construct()` values
named for migration are exactly the five real-composition fixtures; the separate
provider-source unit helper does not invoke reader composition and need not be
changed.

## Requirement coverage that is otherwise strong

- The source boundary is exactly routes, active non-revoked profile labels,
  configured OpenAI/optional-Qwen names, and valid non-null backup confirmation
  labels. The pure interface has no device/body/summary/provenance input, and the
  HTTP/UI matrices explicitly exclude Phase 1 device claims.
- Profiles and backups are fully bounded with 17/257 sentinels, parsed through
  existing validators, and loaded together in one `run_sync` callback. The plan
  separately attributes mandatory authority SQL from the two search-source queries
  and includes malformed non-result rows and after-page-100 evidence.
- The reader sequence specifies exact context/filter fingerprints, first and terminal
  real sole-owner admissions, immediate-predecessor UTC/session clock fences,
  explicit rollback, actual async exit, post-exit token issuance, and a final
  no-await publication fence. Cancellation and primary/secondary cleanup failure
  witnesses are named.
- Opaque backup identity uses the actual current-context codec, decoded logical
  identity rather than randomized ciphertext, tamper/session/household negatives,
  and raw-UUID non-disclosure.
- Composition distinguishes route registration from live source health and leaves
  web-search status/audit unavailable. The provider catalog is an immutable
  observation of the exact loaded defaults, not readiness or evidence.
- Gates cover a genuine connected 503-to-200 transition, pure/contract tests,
  real storage/auth/crypto tests, all known composition and reused-helper fallout,
  final Python aggregation, Ruff/strict mypy, OpenAPI drift, Vitest/TypeScript/ESLint,
  a fresh external Vite output, exact hashes, and an explicitly held Playwright
  browser/listener gate. The plan does not misreport that held gate as completed.

## Major-choice disposition and unverified scope

No unresolved major privacy or architecture choice was found. I1 can be resolved by
making the already-implied search eligibility rule explicit; I2 is test/duplication
hardening for an already-adopted twelve-route locale contract. A decision to turn a
normalized-empty query into HTTP 422, rather than a 200 empty result, would be the
only option here that expands the read-only public validation surface and therefore
would need root adjudication.

No implementation exists in this review, so collection, SQL behavior, crypto,
cancellation cleanup, frontend rendering, OpenAPI stability, and browser/a11y remain
unverified until their named gates run. No project import, collection, test, SQL,
mypy, Git, network, browser, install, or source/draft edit was performed. One generic
`python3 -c` text-read attempt was inadvertently invoked while inspecting a named
test file; it returned exit 0 with no output and did not import or execute project
code. All substantive inspection used read-only shell text searches.
