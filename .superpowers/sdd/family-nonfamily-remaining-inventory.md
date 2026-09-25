# Remaining identity-builder callers after non-family migrations

2026-09-25. Fresh source-only inventory after ROOT applied the remaining
child-trial consent, persona coherence and owner-consent-view migrations. Earlier
reports are unchanged and remain historical snapshots. No Python/import/runtime,
native operation, Git write, network, installed database/authentication or cleanup
was performed for this inventory.

Count recheck captured at **2026-09-24 17:04:56 UTC / 2026-09-25 01:04:56
Asia/Singapore**, before the separately proposed metadata-persona single-case
migration. Both metadata-view calls still existed at lines 594 and 646 at that
check. If that proposal removes one call, the contingent next counts become
57 test full calls/24 files including the accepted fixture, **56 remaining full
calls + 1 test services-only call**; repository-wide **56 + 3 = 59 remaining
expressions** across the same 25 files. That delta is not included below and is
not claimed applied or verified here.

## Current counts and counting boundary

The tests-only count is **58 direct full-builder call expressions across 24
files**, including **one already accepted fixture call**. Therefore **57 full
calls across 23 test files remain**, plus **one direct services-only test caller**
in a file already included in those 23.

The repository-wide check additionally found **two live services-only script
callers** that the older tests-only inventory did not include. Consequently the
current repository-wide remaining named-call obligations are **57 full-builder
calls + 3 services-only calls = 60 call expressions**, across **25 files**.
This is a source/composition count, not a test count, failure count or runtime
execution result.

| Source area | Full-builder calls | Services-only calls | Disposition |
| --- | ---: | ---: | --- |
| Tests, all direct calls | 58 | 1 | Includes one accepted full-builder fixture call. |
| Scripts | 0 | 2 | Both omit the now-required authority; see below. |
| Application bootstrap | 1 | 1 | Production full call and its internal services forwarding are already wired. |
| All named direct calls | 59 | 4 | 63 source call expressions, excluding definitions/imports. |
| Already accepted/wired | 2 | 1 | Accepted fixture, production full call, internal forwarding. |
| **Remaining** | **57** | **3** | **60 expressions; no assertion of 60 independent tests.** |

Method: `rg` over visible Python source for
`\bbuild_task1_identity_container\s*\(` and
`\bbuild_task1_identity_services_container\s*\(`, with a separate multiline
search confirming the same test counts. Imports, `def` statements and signature
inspection references are excluded. For example,
`tests/integration/storage/test_owner_lockout_family_builder.py:33` lists builder
objects for `inspect.signature`; it does not invoke them and is not a remaining
composition call. No AST/import/runtime interpretation was used.

### Already accepted/wired calls, not remaining work

- `tests/owner_lockout_support.py:1961`: existing genuine issued-install/custody
  fixture, exact `offline_fixture` authority supplied before first original.
- `apps/core/src/tuntun_core/bootstrap/container.py:2882`: production full builder
  receives the existing matched-layout `owner_lockout_authority`.
- `apps/core/src/tuntun_core/bootstrap/container.py:4705`: full builder forwards
  that required authority to the services-only builder.

### Three migrated files now have no named builder references

- `tests/integration/storage/test_child_trial_consent.py`
- `tests/integration/storage/test_profile_persona_version_coherence.py`
- `tests/integration/storage/test_owner_consent_views.py`

Relative to the immediately preceding 62-full-call/27-test-file snapshot, this
removes four calls and three files: the two remaining child-trial calls, one
persona helper, and one owner-consent helper. The first eight-purpose child test
was already absent from that 62-call baseline. Zero named calls does not by itself
establish that all schema/legacy-native tests in a file have an accepted lifetime
or that its whole test module passed.

## Every remaining full-builder test call

Paths are repository-relative and line numbers reflect this source snapshot.
The accepted `tests/owner_lockout_support.py` call is intentionally excluded.

| Exact path | Calls | Lines |
| --- | ---: | --- |
| `tests/fixtures/search_answer_path.py` | 1 | 216 |
| `tests/identity_support.py` | 2 | 4913, 4930 |
| `tests/integration/actions/test_external_execution.py` | 1 | 535 |
| `tests/integration/data_lifecycle/test_export_delete.py` | 10 | 1833, 2239, 3091, 3170, 5765, 6275, 6457, 6591, 6690, 6805 |
| `tests/integration/data_lifecycle/test_profile_search_transaction.py` | 1 | 210 |
| `tests/integration/faults/state_boundary_support.py` | 1 | 819 |
| `tests/integration/identity/test_enrollment_sql.py` | 11 | 288, 364, 420, 473, 522, 572, 623, 689, 755, 806, 861 |
| `tests/integration/identity/test_local_authentication.py` | 1 | 3621 |
| `tests/integration/identity/test_profile_consent_migration.py` | 1 | 249 |
| `tests/integration/identity/test_subject_revocation_handlers.py` | 8 | 968, 1476, 1600, 1620, 1653, 1695, 1752, 2160 |
| `tests/integration/memory/test_child_memory_proposal_authority.py` | 1 | 188 |
| `tests/integration/storage/test_enrolled_face_templates.py` | 4 | 84, 787, 849, 906 |
| `tests/integration/storage/test_family_consent_release_runtime.py` | 3 | 131, 169, 206 |
| `tests/integration/storage/test_owner_approval_evidence_producers.py` | 1 | 83 |
| `tests/integration/storage/test_owner_memory_mutations.py` | 1 | 164 |
| `tests/integration/storage/test_owner_metadata_views.py` | 2 | 594, 646 |
| `tests/integration/storage/test_owner_profile_mutations.py` | 1 | 168 |
| `tests/integration/storage/test_owner_profile_results.py` | 1 | 157 |
| `tests/integration/storage/test_owner_read_runtime.py` | 1 | 344 |
| `tests/integration/storage/test_owner_recovery_runtime.py` | 2 | 212, 245 |
| `tests/integration/storage/test_production_owner_passkeys.py` | 1 | 963 |
| `tests/integration/test_owner_provider_budget_http.py` | 1 | 177 |
| `tests/security/test_persisted_suppression_receipts.py` | 1 | 147 |
| **Total** | **57** | **23 files** |

## Every remaining services-only caller

| Exact path and line | Real entry point | Current obligation |
| --- | --- | --- |
| `tests/integration/identity/test_subject_revocation_handlers.py:1672` | `test_task1_identity_services_container_composes_without_provider_workers` | Preserve its real services/cascade/handlers assertions, absence of `provider_calls`, and absence of `revocation_worker`. A full accounting-enabled `identity_base` result cannot substitute for the services-only construction predicate. |
| `scripts/security_gate.py:1110` | `_ProductionSuppressionAuthority.__aenter__` | Builds an exact SQLCipher factory, calls the services-only builder without `owner_lockout_authority`, then composes action memory. Its input is a configured database path plus secret provider/current candidate, not an existing trusted layout authority. |
| `scripts/release_ceremony_composition.py:1172` | `ReleaseCeremonyComposition._build_release_runtime` | Builds a configured SQLite or SQLCipher engine/factory, calls the services-only builder without `owner_lockout_authority`, then composes action memory. It supplies shared release-action/family-consent runtime state with explicit partial-runtime and Runner ownership. |

Both script calls are a real construction gap: the current services-only
signature (`bootstrap/container.py:4584`) requires a keyword-only exact closed
authority and verifies its raw factory. They cannot reach their former composed
runtime successfully with the shown arguments. This is source evidence of the
missing argument, not a newly executed failure. Neither script currently imports
or resolves `ClosedEnrollmentAuthority`, `ReleaseLayout`, `owner_home`, or an
equivalent exact installation-scope authority in these files.

Do not silently extend the scripts' configured database paths into installation
authority. A layout from an unrelated fixture, an inferred parent directory, a
default allow guard or a no-op authority would not satisfy the adopted contract.
The main application bootstrap's already matched production authority is not
automatically available to a separately owned script runtime.

## Remaining work by actual dependency

The 57 full-builder test calls group as follows, consistent with the earlier
source classification but updated for the migrated files:

- **17 family enrollment/related-reader calls:** enrollment SQL 11, enrolled-face
  templates 4, metadata views 2. Preserve the actual initial positive enrollment
  using current qualification and a genuine fresh grant, then each downstream
  capture/template/expiry/metadata predicate. No seeded grant replaces the guard.
- **10 builder/revocation calls:** shared `identity_support` fixtures 2 and subject
  revocation handlers 8; add the separately counted services-only test. Some are
  genuine construction-negative/absence tests requiring a pre-composition view.
- **1 remaining local-auth subject-revocation call:** the other 40 auth-only calls
  in that file have already lost their unnecessary full-builder dependency.
- **1 guest composition helper:** profile-consent migration; preserve guest-only
  behavior without imposing family eligibility.
- **3 release-consent helper calls:** current consent is non-family, but the
  surrounding test module has a second production verifier/Runner lifetime and
  explicit runtime-close predicates, so this is not a trivial service accessor.
- **25 action/owner/lifecycle composition calls:** includes shared action-memory,
  search, suppression, production owner/recovery, and restart/crash contexts.
  The existing `identity_base` omits action facades and has already used its
  factory; late action-memory registration would not be an equivalent migration.

Direct in-memory `ProfileService`/`EnrollmentService` positive consumers are
outside these named-builder counts and remain a distinct obligation. So do old
native harnesses whose unnecessary builder calls were removed but whose engine
ownership was not migrated.

## Shortest next delivery-critical track

The previous notes correctly separate accepted pre-composition, action-memory,
real family-entry and sequential-reopen lifetimes. Current source adds an
important priority correction: **address the two live script composition gaps
explicitly before treating test-call reduction as delivery completion.** This is
existing required-constructor propagation, not a new product feature.

The smallest useful next source slice is a joint read-only design of those two
script entry points' actual dependencies and trusted installation inputs, paired
with the already-planned accepted **services-only/pre-composition** fixture seam.
That seam can preserve the no-provider-worker test and genuine constructor
negative predicates without rebuilding over a used factory. It also supplies a
bounded way to verify any subsequent coherent script composition adaptation.

The design must choose only from source-supported composition: pass a genuine
closed authority bound to the exact runtime factory when the existing trusted
installation binding is available, or remove an unnecessary whole-identity
dependency where the actual existing operation demonstrably needs only narrower
real services. Do not assume the latter is valid for the entire shared release
runtime: both script paths presently also construct real action memory, and the
release runtime serves action flows as well as consent reads. No implementation
choice, new config policy or broader permission is authorized by this inventory.

Why not simply migrate the three release-consent helpers next? Their current
`_grant_trial_receipts` seeds **two households**, later helpers recreate factories,
and tests deliberately exercise a separate synchronous verifier Runner, reuse,
explicit close, owner-loop closure and active-loop denial. Replacing all of that
with the one existing base service would delete the lifetime and cross-household
predicates. Their underlying production services-only call also currently lacks
the required authority. The three expressions are small numerically, not a
small independent accepted-base migration.

After that coherent composition boundary, the existing delivery order remains
sound: genuine family-positive enrollment seam, action-memory base composition
before first original, then specialized sequential reopen/crash/search lifetimes.
Already-owned `installed_intact` progress does not depend on inventing an
onboarding receipt; genuine onboarding provenance, public recovery transport/UI,
installed exposure choice and home commissioning remain separately unfinished.

No count in this report supersedes ROOT's runtime evidence or grants native
execution permission. It updates current source obligations only.
The next-track assessment likewise authorizes no script changes or new ownership
seams; ROOT must separately scope and approve such work before implementation.
