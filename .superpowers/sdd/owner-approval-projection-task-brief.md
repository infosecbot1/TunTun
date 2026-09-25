# Task5B — pure verified approval projection

Exact source/test task released to owner_privacy_read_spec_plan under already
adopted formal Task5 and delegated small internal design authority. Root main-read
Task5/6 interfaces5bb8c3, complete display pland3bafe, canonical identity/lifecycle
design997c04/518ca1/df628d, and current C2 typesd804b9. This is a disjoint pure
component while projection_binding implements the SQL selector. No shared source
edit/import race: C2 production781ddfaa/domain7e37 and public DTOs are frozen.

## Exact ownership

- NEW apps/core/src/tuntun_core/api/owner_approval_projection.py
- NEW tests/unit/api/test_owner_approval_projection.py
- NEW .superpowers/sdd/owner-approval-projection-task-report.md

No existing module/test/fixture edit, SQL, generator, bootstrap, public contract,
new dependency, network/browser/listener, credentials, installed DB, robot/VPN,
Git operation or other live system. apply_patch for edits, scoped Ruff allowed.
Existing isolated worktree only; no new checkout. Author owns tests and source.
Report any genuinely necessary scope expansion before editing outside these.

Read complete formal Task5, frozen pure boundary, adopted design canonical
identity/lifecycle and display vocabulary. Use TDD: real callable RED before
implementation, then independent review and fresh root verification. Temporary
NotImplementedError is allowed solely for RED; import/fixture failure is not RED.

## Adopted public-internal interface

```python
@dataclass(frozen=True, slots=True)
class ProjectedApprovalRequest:
    request: ApprovalRequestEvidence
    state: ApprovalState
    reviewed_at: datetime | None
    summary: str

def project_approval_requests(
    history: VerifiedApprovalHistory, *, now: datetime
) -> tuple[ProjectedApprovalRequest, ...]:
    raise NotImplementedError  # temporary callable RED only
```

Use actual C2 history/request/fact types and ApprovalState from owner_admin_dtos.
No raw snapshot, SQL/UoW, verifier callback, keys, clock object, current authority,
private-body loader or registry lookup. now is an exact aware UTC datetime supplied
by the later caller. Keep private structural metadata internal; do not mint DTOs,
handles/cursors, invoke guardian eligibility, or claim current execution authority.

## Required transformation

1. Require exact frozen input types/tuple shapes, unique request identities and
   decision keys matching retained requests. Revalidate request domain fields and
   decision structural/time coherence so a bypassed/mutated dataclass cannot
   produce an inconsistent public lifecycle. Do not pretend projection can
   independently authenticate without keys: successful production input must
   originate from the real verify_approval_history boundary. Reject invalid whole
   input before filtering/folding; no successful prefix or invented missing fact.
2. Project approved/rejected from verified human decisions using original
   reviewed_at. They outrank later expiry; never derive rejection from workflow
   failure or scalar expiry. Keep valid unknown original review nullable if the
   verified type permits it; do not substitute now or completion time.
3. Without human decision, first verified closure strictly before request expiry
   yields closed with reviewed_at=None; closure at/after expiry yields expired.
   No closure and now>=request.expires_at yields expired; otherwise pending.
   Request creation/known review/known closure must not lie after now. Preserve
   exact boundary equality. A pending SQL row may be logically closed by signed
   actor invalidation; no source-status lookup belongs here.
4. Fold memory.approve/edit_approve/reject/expire supporting actions into their
   exact signed underlying memory key/version. Missing/mismatched required
   relationship fails. Fold memory.propose ONLY if an independently verified
   underlying request matches exact household/target/key/full-draft commitment.
   Intended staging without underlying remains its own read-only action. Do not
   infer causal execution, join by subject/time, or apply prefix-based dedup.
   Underlying memory's own verified state wins; supporting action approval/expire
   cannot invent or override it. Several support actions produce one canonical row.
5. Independent memory.delete/export against a record remain independent. Preserve
   separate identity.enroll and identity.enrollment.cancel action identities.
   Workflow sessions/claims/receipts are not inputs or synthetic approval rows.
6. Keep every canonical request after folding, deterministically sorted ascending
   (created_at, namespace ASCII, request UUID.bytes, version), regardless of input
   order. No filter/limit/cursor operation in this function; later reader owns
   those over the complete deduplicated tuple per formal Task6. This does not
   waive later unavailable-risk filtering, limit1/100 or cursor acceptance tests.
7. Finite summaries ONLY: underlying memory create/replace/delete ->
   approval.memory.create/replace/delete; independent memory actions ->
   approval.memory.action; identity.enroll/cancel -> approval.identity.enroll/
   approval.identity.cancel; budget.change -> approval.budget.change;
   provider.review/configure -> approval.provider.review/configure; other signed
   sensitive_change -> approval.sensitive.change. Closed facts use
   approval.closed.invalidated or approval.closed.unknown by verified cause.
   Never emit approval.memory.guardian_review here. Do not reconstruct signed
   risk/sensitivity/impact/target metadata from today's registry or private data.
   Unknown/mismatched kind/action relationships need a concrete report, not new
   strings/private text or a hidden fallback that claims a supported cohort.

## Regression matrix and genuine RED

Author tests first using real signed requests and actual C2 verification for
successful history fixtures; do not import helpers from concurrently authored
snapshot/action-history tests. Pure fixture metadata is synthetic, not actual
event-writer integration proof. Negative malformed/bypassed-history cases can
mutate exact returned values to exercise boundary checks explicitly.

- Empty history reaches callable NotImplementedError, not missing import.
- All five kinds, all states, original grant/review vs completion, actor!=target,
  approval after deadline, closure just-before/equal/after, observation exact expiry.
- Multiple exact memory decision/expiry actions fold; intended-stage matching
  and mismatch; intention without underlying; independent record delete/export;
  missing mandatory relationship and cross-version/target/household fail whole.
- Distinct enrollment creation and cancellation survive; no workflow overwrite.
- Deterministic equal-time namespace/UUID/version ordering, input permutations,
  unknown historical risk preserved from request, and no guardian hint/private text.
- Forged containers, duplicate identities/facts, dangling decisions, malformed
  lifecycle, future observations/facts and contradictory folded relation deny.

After minimal real callable scaffold, execute empty positive to RED; implement
complete transformation, then same test GREEN and full matrix. Freeze source and
tests before final gates:

```sh
.venv/bin/pytest --noconftest tests/unit/api/test_owner_approval_projection.py tests/unit/actions/test_approval_evidence.py tests/unit/api/test_owner_approval_history_snapshot.py tests/unit/api/test_owner_approval_history_verifier.py -q --tb=short
.venv/bin/ruff check apps/core/src/tuntun_core/api/owner_approval_projection.py tests/unit/api/test_owner_approval_projection.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/api/owner_approval_projection.py tests/unit/api/test_owner_approval_projection.py
.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-approval-projection-mypy apps/core/src/tuntun_core/api/owner_approval_projection.py
```

These isolated pure commands may overlap the sole heavy SQL selector lane; no
SQL/whole-project collection. Preserve every complete exec response/nested handle,
poll same handle until terminal, no OS process discovery or quiet-time assumptions.
Report exact RED/GREEN/gates/hashes/limits and freeze for separate review. This
component does not deliver actual event writers, full Task5/GET, installed or home
readiness. The full Phase1 objective remains unchanged.
