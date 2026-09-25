# Owner approval read plan — client/interface review

Date: 2026-09-21

## Verdict

The draft is directionally implementable under the adopted display adjudication, but it needs
four concrete interface corrections before promotion. Two are blocking mismatches (token shape
and real composition ownership); two are acceptance-precision gaps (UI actionability/copy and
exact client lifecycle validation). No provenance/retention conclusion is repeated here.

## I1 — the fixed token payload cannot encode the actual nullable target

The proposed 50-byte handle payload always allocates one target UUID. Actual action sources do
not: `ActionDraftBase.resource_id` and `ActionBinding.resource_id` are `UUID | None`
(`packages/contracts/src/tuntun_contracts/actions.py:92,792`), and action bindings also permit a
null subject (`:796`). `PersistedActionProposal` retains the same nullable source values
(`apps/core/src/tuntun_core/services/actions/proposals.py:142,150`). Zero UUID is expressly valid
in the draft, so it cannot be an absence sentinel.

Adopt the root-proposed one-byte flags field before the target bytes:

- bit 0: target present; when clear the 16 target bytes must be all zero, while a real zero UUID
  uses bit 0 set;
- bit 1: pending/actionable-at-issuance; a history token minted with it clear must never become
  mutation-admissible even if source state is later corrupted or reopened;
- all remaining bits must be zero/rejected.

This makes the plaintext 51 bytes, nonce+ciphertext+tag 79 bytes, unpadded base64url 106
characters, and `appr_r1_` handle 114 characters, still within the existing 128-character
`ApprovalHandle` bound (`owner_admin_dtos.py:58–61`). The plan must define which authenticated
source scalar is the logical target for each namespace/kind; it cannot conflate nullable action
resource, nullable subject, and actor. The memory resolver still treats the token target as the
exact child proposal subject.

Task 4 should also make the pre-load target check mechanically possible. Today `_load_current`
loads admission metadata internally and derives the child from `metadata["subject_id"]`
(`memory_approval_locators.py:206–227`). Merely opening a token cannot establish that its target
matches the source before calling this method. Change the private method contract to accept the
authenticated expected target and compare it to admission metadata before profile/body loading,
or split out a metadata validation helper; then retain all existing guardian, consent, current
state/version and signed child-authority checks. A post-load comparison alone does not meet the
draft's stated ordering.

## I2 — Task 4/6 name the wrong production composition seam

`SqlMemoryApprovalLocatorService` is constructed in
`apps/core/src/tuntun_core/bootstrap/owner_mutations.py:156–162`, not in
`bootstrap/container.py`. That same file calls `build_owner_read_ports` at `:131–144`. Task 4's
“composition injection in container” and Task 6's ownership list therefore cannot wire the new
token cipher/evidence dependency into the actual resolver and reader.

Revise ownership and serialization explicitly:

1. Task 4 owns the locator source/tests and defines the stable injected token-decoder contract,
   but does not claim production composition complete without the real call site.
2. Give exactly one later task (preferably Task 6) serial ownership of
   `apps/core/src/tuntun_core/bootstrap/owner_mutations.py` plus the affected construction tests.
   It must pass the accepted Task 2/3 evidence graph into `build_owner_read_ports` and pass an
   `OwnerApprovalTokenCipher` derived from `keys.action_parameters.root_key/key_id` to the locator.
3. `build_owner_read_ports` currently has no approval evidence/token input and binds approvals to
   `unavailable` (`owner_read_views.py:34–48,182`). Task 6 must name the exact accepted verifier/
   repository type in its signature instead of the ambiguous `evidence` parameter, validate its
   identity/binding, and construct or receive the matching token codec deterministically.

Separate codec instances derived from the same exact key slot/context are compatible, but the
plan must not obtain raw key material from `PrivateCommitmentService`: that service exposes only
`key_id` and `commit_private`; its root is private (`services/identity/runtime.py:137–143`). Use
the installed `Task1IdentityKeyBundle.action_parameters` directly at the composition boundary.

The resolver branch must dispatch on `appr_r1_` before the legacy `_digest`/DB lookup at
`memory_approval_locators.py:140–170`, return token expiry as
`CurrentMemoryApproval.locator_expires_at`, and recheck expiry/current admission. Old `appr_`
handles keep the existing digest/scope-HMAC branch. The current `OwnerRequestContext` is strictly
loopback with `lan_origin_generation: None` (`owner_auth.py:164–175`), so the codec should bind
`access_mode="loopback"` and exact `None`; it must not imply currently unsupported LAN issuance.
The field may remain in canonical AAD for forward shape compatibility.

## I3 — Task 1 must define UI actionability and the finite presentation table

The current UI renders backend `kind`, `summary`, `risk`, `state`, `sensitivity` and
`storage_impact` directly (`apps/admin/src/app.tsx:1598–1618`), does not display count impact or
review time, and enables approve/reject for every pending item whenever route capability and
freshness are present (`:1621–1663`). The actual mutation mapper is memory-specific and the Task 4
resolver deliberately rejects action namespace/history tokens. Once all five kinds are returned,
the current condition would present working decision controls for pending rows the unchanged
mutation authority cannot resolve.

Before implementation, the plan must provide a finite presentation/actionability table:

- exact trusted server summary codes/strings and their EN/HI mappings, including distinct proved
  invalidation versus ambiguous closed copy;
- fixed neutral fallback for every unknown summary (never render it as trusted/localized success);
- localized rendering for all four `unavailable` bands; count impact must be displayed if its
  “Not recorded” mapping is an acceptance requirement;
- a review-time row that renders the adopted absent-review copy and a defined present timestamp
  presentation; and
- an explicit decision-control predicate tied to a currently resolver-admissible child-memory
  request, not merely `state === "pending"`, route capability, or `requires_step_up`.

If the existing public fields cannot distinguish an actionable child-memory request from other
pending memory/action rows, the projection must define a truthful existing-field encoding before
Task 1, or the plan must acknowledge a coordinated public capability field. Do not overload
`requires_step_up` to grant authority: the adopted adjudication expressly says it cannot make
closed/history actionable. Tests need pending non-action namespaces, non-child/otherwise
non-resolvable memory rows, closed/history rows, and the existing current guardian request.

## I4 — make the exact decoder and Task 1 ownership/generator boundary concrete

The client currently validates only string/null shape for approval handles, summaries and
timestamps (`owner-console-client.ts:1879–1910`). It does not enforce aware RFC3339, lifecycle
ordering, the handle regex/bounds, or summary control/length bounds. Task 1 should explicitly use
the existing `isAwareRfc3339Timestamp` and exact comparison helper (which support offsets and
fractional precision) and mirror Python's lifecycle branches:

- pending: deadline present, review absent;
- expired: deadline present, review absent;
- closed: review absent, deadline optional but after creation when present;
- approved/rejected: review optional; when present it is not before creation and is strictly
  before any deadline;
- `ApprovalView.updated_at` remains not before creation or a present review time.

Also validate `ApprovalHandle` against `^appr_[A-Za-z0-9_-]{11,123}$`, bounded no-control summary,
all required exact keys, and the four expanded finite sets. Keep aware non-UTC offsets valid, as
Pydantic `AwareDatetime` does; compare instants exactly rather than lexicographic strings.

Replace Task 1's abbreviated ownership entries with exact paths:

- `tests/contract/test_owner_admin_dtos.py`
- `tests/contract/test_owner_api_lifecycle_dtos.py`
- `tests/contract/test_owner_api_openapi.py`
- `apps/admin/src/api/generated/admin-v1.ts`
- `apps/admin/src/api/owner-console-client.ts`
- `apps/admin/src/api/owner-console-client.test.ts`
- `apps/admin/src/app.tsx`
- `apps/admin/src/app.test.tsx`
- `apps/admin/src/i18n.ts`
- `apps/admin/src/i18n.test.ts`

The listed commands resolve in the current tree: the OpenAPI CLI and ESLint live under
`apps/admin/node_modules`, while TypeScript is at root `node_modules`. Clarify that
`scripts/generate_openapi.py --write` regenerates the single complete
`packages/contracts/openapi/admin-v1.yaml` artifact, not an approval-only fragment, and the TS CLI
regenerates the complete `admin-v1.ts`. The client imports its approval types from that generated
file (`owner-console-client.ts:17–34`), so generation, client compilation/tests and review must use
one frozen DTO/YAML/generated-TS byte set. Disjoint file ownership is insufficient: no generator
or client test may run while another task edits any registered public DTO/route registry or the
generated artifacts. Record a source-freeze/hash handshake before RED/GREEN generation and again
before final TypeScript/Vitest gates.

For clarity, write the Python ownership list with full paths too; the current `test_...` shorthand
is easy to misread as repository-root files. The existing command paths themselves are valid.

## Task 6 interface acceptance additions

Task 6 should add these connected assertions to its existing gate without changing the route
envelope:

- the `approval_list_reader` is the concrete reader rather than the `unavailable` closure, while
  Overview/Privacy/offline/Reachy and all other bindings retain their exact identities;
- the production reader and mutation locator use the same action-parameter key identity and
  household scope, and old database locators remain readable;
- a new pending actionable memory handle resolves through the real mapper, whereas action-
  namespace, history-at-issuance, closed/decided/expired, target-mismatch and stale-version tokens
  all fail before mutation authority is broadened;
- GET never calls `SqlMemoryApprovalLocatorService.issue` and creates no locator rows; and
- HTTP/client fixtures use the new 114-character handle shape where they mean a new read token,
  while legacy fixtures retain the old `appr_` shape deliberately.

## Scope and evidence

This was a read-only plan/source review. No tests, generators, schema/source edits, Git actions,
or live operations were performed. Only this review file was written. Body-free provenance and
retention evidence were intentionally not re-audited.
