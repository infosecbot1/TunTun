# Owner Approval Display Compatibility Implementation Plan

> For agentic workers: use superpowers:test-driven-development and
> superpowers:verification-before-completion; independent spec/quality review and
> root acceptance are required. Source authority comes from the root-issued brief.

**Goal:** coordinated Python/OpenAPI/TS/UI display compatibility for all five
approval kinds and adopted retained history, without changing mutation authority.
**Architecture:** exact DTO/client lifecycle parity and finite localized rendering
of existing fields; a reader-emitted summary code is only a presentation hint.
**Tech stack:** existing Pydantic, OpenAPI generator, TypeScript/React/Vitest.
**Authority:** `docs/superpowers/specs/2026-09-21-owner-approval-read-design.md`
and `.superpowers/sdd/owner-approval-read-plan-root-adjudication.md`.

## Global constraints

- One logical request/immutable version; no workflow row union or new request kind.
- Add `unavailable` only to ApprovalRisk, ApprovalSensitivityBand,
  ApprovalStorageImpact and ApprovalCountImpact; add state `closed`. No underlying
  policy/assurance/domain sensitivity enum change, DTO field, route or capability.
- Absent original review time is permitted for independently proved approved or
  rejected history. Display compatibility cannot validate corrupt backend evidence.
- UI controls require kind=memory, pending, exact guardian-review summary code,
  existing route capability and fresh authority. requires_step_up is not eligibility.
  All other rows are read-only. Backend resolver remains the actual authority.
- No body disclosure, raw backend text-as-localized-success, network/browser/live
  operations, Git, installs or source outside the exact manifest. No UI redesign.
- Overview is accepted; preserve its current files/assertions. Root holds twelve
  exact before-images in owner-approval-read-before. No implementation until brief.
- Generator/contract tests import core modules: root must freeze their transitive
  imports before runs, even if other tasks own disjoint files. Record hashes for
  DTO/YAML/generated TS and source import freeze before RED/GREEN and final gates.

## Exact ownership

1. `apps/core/src/tuntun_core/api/owner_admin_dtos.py`
2. `tests/contract/test_owner_admin_dtos.py`
3. `tests/contract/test_owner_api_lifecycle_dtos.py`
4. `tests/contract/test_owner_api_openapi.py`
5. `packages/contracts/openapi/admin-v1.yaml` (complete generated artifact)
6. `apps/admin/src/api/generated/admin-v1.ts` (complete generated artifact)
7. `apps/admin/src/api/owner-console-client.ts`
8. `apps/admin/src/api/owner-console-client.test.ts`
9. `apps/admin/src/app.tsx`
10. `apps/admin/src/app.test.tsx`
11. `apps/admin/src/i18n.ts`
12. `apps/admin/src/i18n.test.ts`

## Frozen finite summary vocabulary

These are exact values in the existing `summary` string, not new JSON fields.
Historical projection emits ordinary descriptions; only current reader preflight
may emit guardian_review. Unknown code uses the fixed fallback and is read-only.

| Code | English | Hindi |
| --- | --- | --- |
| approval.memory.create | Request to create a memory | स्मृति बनाने का अनुरोध |
| approval.memory.replace | Request to replace a memory | स्मृति बदलने का अनुरोध |
| approval.memory.delete | Request to delete a memory | स्मृति मिटाने का अनुरोध |
| approval.memory.action | Memory action request | स्मृति से जुड़ी कार्रवाई का अनुरोध |
| approval.memory.guardian_review | Child memory request for guardian review | अभिभावक की समीक्षा के लिए बच्चे की स्मृति का अनुरोध |
| approval.identity.enroll | Identity enrollment request | पहचान पंजीकरण का अनुरोध |
| approval.identity.cancel | Request to cancel identity enrollment | पहचान पंजीकरण रद्द करने का अनुरोध |
| approval.budget.change | Budget change request | बजट बदलने का अनुरोध |
| approval.provider.review | Provider review request | प्रदाता की समीक्षा का अनुरोध |
| approval.provider.configure | Provider configuration request | प्रदाता की सेटिंग बदलने का अनुरोध |
| approval.sensitive.change | Sensitive change request | संवेदनशील बदलाव का अनुरोध |
| approval.closed.invalidated | Request invalidated | अनुरोध अमान्य हो गया |
| approval.closed.unknown | Request closed; decision unavailable | अनुरोध बंद है; निर्णय उपलब्ध नहीं है |
| fallback (not a trusted server code) | Approval request details unavailable | अनुमोदन अनुरोध का विवरण उपलब्ध नहीं है |

Only use closed.invalidated/unknown copy with state=closed; mismatched combinations
use fallback. guardian_review combined with non-memory or non-pending also uses
fallback and no actions. Other summaries must match their kind; otherwise fallback.
Ordinary kind descriptions may appear in any valid lifecycle state.

Localize kind labels: Memory/स्मृति; Identity enrollment/पहचान पंजीकरण;
Sensitive change/संवेदनशील बदलाव; Budget/बजट; Provider/प्रदाता.
State labels: Pending/लंबित; Approved/स्वीकृत; Rejected/अस्वीकृत;
Expired/समय सीमा समाप्त; Closed/बंद.
Risk/sensitivity/storage common bands: Low/कम; Moderate/मध्यम; Medium/मध्यम;
High/उच्च; Critical/अति गंभीर; Restricted/प्रतिबंधित; None/कोई नहीं;
Unavailable/Not recorded/दर्ज नहीं है. Count: None/कोई नहीं; Single/एक;
Few/कुछ; Many/कई; Unavailable/दर्ज नहीं है. Use only applicable values per band.
Consent: ok=No review attention indicated/समीक्षा पर ध्यान देने की आवश्यकता नहीं;
needs_attention=Review attention needed/समीक्षा पर ध्यान देना आवश्यक है;
unavailable=Consent status unavailable/सहमति की स्थिति उपलब्ध नहीं है.
New labels: Direct targets/सीधे लक्ष्य; Review time/समीक्षा का समय;
Review time not recorded/समीक्षा का समय दर्ज नहीं है; Not reviewed/समीक्षा नहीं हुई;
Read-only request/केवल देखने के लिए अनुरोध.
Present review time: render the validated original RFC3339 string in a `<time
dateTime={reviewed_at}>` element (no fabricated locale/timezone conversion).
Null approved/rejected uses missing-review copy; other null states use Not reviewed.

## Steps and exact behavior

- [x] Write Python RED parameterization covering four unavailable bands, closed,
  approved/rejected null review and valid offset timestamps. Keep negative cases:
  pending/expired missing deadline, any closed review, expiry<=creation, review
  before creation or >=deadline, unknown enum/extra fields and invalid updated_at.
  Runnable test body for the existing lifecycle module:

```python
@pytest.mark.parametrize("state", ["approved", "rejected", "closed"])
def test_approval_history_without_recorded_review(state: str) -> None:
    value = ApprovalSummaryView.model_validate_json(json.dumps({
        "approval_id": "appr_r1_" + "A" * 106,
        "kind": "provider", "state": state, "risk": "unavailable",
        "sensitivity": "unavailable", "summary": "approval.provider.review",
        "created_at": "2026-09-21T09:00:00+08:00", "reviewed_at": None,
        "expires_at": "2026-09-21T02:00:00Z", "storage_impact": "unavailable",
        "count_impact": "unavailable", "consent_health": "unavailable",
        "requires_step_up": False,
    }), strict=True)
    assert value.state == state
    assert value.reviewed_at is None
```
Import json and ApprovalSummaryView from owner_admin_dtos; retain existing pytest
import. JSON validation is intentional: ContractModel is strict and Python-mode
validation would reject string dates independently of the new lifecycle behavior.
The 114-character token is a shape fixture, not a signed actionable token.

- [x] Expand only four display literals/state and the lifecycle validator. Its
  replacement branch after the common expiry check is:

```python
if self.state in {"pending", "expired"}:
    if self.reviewed_at is not None or self.expires_at is None:
        raise ValueError("undecided approvals require deadline and no review")
elif self.state == "closed":
    if self.reviewed_at is not None:
        raise ValueError("closed approvals cannot have reviewed_at")
elif self.state in {"approved", "rejected"} and self.reviewed_at is not None:
    if self.reviewed_at < self.created_at:
        raise ValueError("reviewed_at cannot be before created_at")
    if self.expires_at is not None and self.reviewed_at >= self.expires_at:
        raise ValueError("reviewed_at must precede approval expiry")
return self
```
Keep ApprovalView.updated_at checks unchanged; do not add a mandatory closed deadline.

- [x] Regenerate the complete YAML/TS under freeze. No hand-edited generated enum.
- [x] Replace the client's shape-only timestamp checks with existing
  `isAwareRfc3339Timestamp` and approval-scoped Python-equivalent comparisons.
  The shared `compareAwareRfc3339Timestamps` preserves every fractional digit,
  whereas Python truncates input beyond six digits; normalize comparison inputs
  to microseconds before reusing it. Preserve the original displayed strings,
  aware offsets and submillisecond precision. Do not change the shared helper or
  unrelated route behavior. Mirror each Python lifecycle branch exactly.
  Paired Python/client tests cover just-before/equal/after at digit-six collisions.
  Enforce handle regex `^appr_[A-Za-z0-9_-]{11,123}$`, exact keys, summary1..256
  and existing Python display-text no-control restrictions. Unknown summary code
  is structurally valid but rendered with neutral fallback, not rejected as schema.
  Normalize summary text to NFC for Python-equivalent Unicode code-point length;
  keep the current ASCII control range, not a newly widened restriction. For the
  approval list envelope, retain the existing maximum100 item check and require
  a null cursor or exact `[A-Za-z0-9_-]{16,512}`. Add this approval-specific guard
  without changing the generic predicate used by unrelated routes.
- [x] Change the existing client test at ~1290 that rejects unavailable storage/
  count to accept adopted valid pages. Preserve malformed-neighbor rejections.
  Add risk/sensitivity unavailable, explicit risk filter, closed/null lifecycle,
  offset-boundary, submillisecond ordering, old/new handle lengths and controls.
  Use its real `session()`, `jsonResponse`, global fetch spy and `client.read`.
  Concrete expectation replacing the obsolete rejection:
  `await expect(client.read("approvals")).resolves.toMatchObject({items: [
  {storage_impact: "unavailable"}], next_cursor: null});`
  For query coverage use existing low-level TuntunClient.read("/api/v1/approvals",
  {query: {risk: "unavailable", state: "closed"}}) in this owned test module,
  with its real signed synthetic transport, and assert the exact requested URL.
  The high-level AdminApiClient.read accepts only a read key: do not invent a
  filter overload or new filtering UI in this display unit. Python ApprovalFilter
  and generated query types must also accept the new finite values. Actual
  server filtering/deduplication is covered in the subsequent projection task.
- [x] Add finite typed translation-key maps in app.tsx using the vocabulary above;
  no raw summary/kind/risk/state/sensitivity/storage/count rendering. Add count and
  review rows. Reuse existing card/layout classes. Unknown or mismatched summary
  selects fallback, never a success description.
- [x] Inside each approval-card render compute presentation eligibility:

```ts
const guardianReview = approval.kind === "memory"
  && approval.state === "pending"
  && approval.summary === "approval.memory.guardian_review";
const canApprove = guardianReview && actionAuthorityFresh && approveAvailable;
const canReject = guardianReview && actionAuthorityFresh && rejectAvailable;
```
Only guardianReview rows show decision controls; buttons disabled unless their
respective predicate holds. Noneligible rows show Read-only request. Existing
mutation path/payload and confirmation flow remain unchanged. Do not use
requires_step_up, token prefix or display risk to establish eligibility.
- [x] UI tests: all five kinds, all states, all four unavailable bands, count and
  review rows, EN/HI, malicious/unknown summary fallback, mismatched code/state,
  pending independent memory action, non-child memory, no capability, stale authority,
  exact guardian-review enablement and unchanged mutation payload. Update only
  formerly actionable fixtures that genuinely represent the guardian-review path;
  do not blanket-label every pending fixture actionable. Stale backend hint denial
  is a later connected resolver test, not a promise that this UI grants authority.

## Commands, review and handoff

Root pre-edit evidence:68 contract and177 focused admin tests passed; this is not
new-code acceptance. Run focused RED then GREEN using the same exact commands:
```sh
.venv/bin/pytest tests/contract/test_owner_admin_dtos.py tests/contract/test_owner_api_lifecycle_dtos.py tests/contract/test_owner_api_openapi.py -q --tb=short
.venv/bin/python scripts/generate_openapi.py --write
node apps/admin/node_modules/openapi-typescript/bin/cli.js packages/contracts/openapi/admin-v1.yaml -o apps/admin/src/api/generated/admin-v1.ts
.venv/bin/python scripts/generate_openapi.py --check
node node_modules/typescript/bin/tsc --noEmit -p apps/admin/tsconfig.json
node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src apps/admin/vite.config.ts tests/unit/admin tests/e2e tests/ui --max-warnings 0
.venv/bin/ruff check apps/core/src/tuntun_core/api/owner_admin_dtos.py tests/contract/test_owner_admin_dtos.py tests/contract/test_owner_api_lifecycle_dtos.py tests/contract/test_owner_api_openapi.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/api/owner_admin_dtos.py tests/contract/test_owner_admin_dtos.py tests/contract/test_owner_api_lifecycle_dtos.py tests/contract/test_owner_api_openapi.py
```
From apps/admin: `node ../../node_modules/vitest/vitest.mjs run src/api/owner-console-client.test.ts src/app.test.tsx src/i18n.test.ts`.
Final covering gate additionally runs contract test_owner_api_contract.py and
test_owner_api_dto_registry.py with full paths, and full Vitest under final freeze.
Report exact commands/results/warnings and all twelve final hashes; no live handles.
Independent reviewer checks spec and quality against finite maps, Python/TS parity,
generated provenance and unchanged action authority. Root separately accepts.
Backend approval binding remains unavailable until later tasks; this unit alone
does not claim approvals endpoint, installed owner app or Phase1 completion.
