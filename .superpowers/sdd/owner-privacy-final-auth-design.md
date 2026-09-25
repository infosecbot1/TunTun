# Privacy GET: final owner and installed-household validation

Design only, 2026-09-21. Producer review remains pending; this does not authorize
reader implementation. Paths below are repository-relative and line numbers refer
to the inspected source. Scope is solely the final authorization/publication seam.

## Recommendation

Keep the ordinary route revalidation unchanged. Follow it with one reader-owned,
rollback-only transaction that reuses production owner/session authorization and
checks the sole eligible owner in the exact installed Core SQL factory. Fully exit
that transaction before consuming a synchronous, single-use native/source
finalizer. Do not add another credential validator or reuse an earlier household
query as proof of current exclusivity.

Small proposed internal interfaces (names illustrative, contracts normative):

```python
# Method on the existing ProductionOwnerPasskeyAuthService.
async def require_sole_current_owner_in_uow(
    self, uow, context: OwnerRequestContext, now: datetime
) -> OwnerRequestContext: ...

# Internal result of PrivacyReader.privacy(context), never a wire DTO.
OwnerPrivacyReadResult(
    revalidate: Callable[[], Awaitable[None]],
    finalize: Callable[[], PrivacyView],
)
```

The service method calls existing `require_current_in_uow` and checks its exact
returned context, then uses `uow.run_sync` to invoke existing
`_single_current_owner(tx, now)`. Compare all four returned authority fields with
the principal: household_id, subject_id, owner_generation, profile_version. The
reader separately requires principal.household_id == installed household_id.
Keep the SQL helper private; do not copy its query into the reader. This method
asserts composition suitability in addition to existing authentication; it does
not issue credentials or change the login/route auth contract.

The envelope holds captured context/source token and a one-shot state machine:
prepared -> validating -> authorized -> consumed. Claim validation before its
first await; a failed/cancelled validation is permanently unusable. Set authorized
only after successful UoW exit and post-exit clock/binding checks. Finalize claims
consumption before doing any validation, and rejects invocation before authorized
or any replay. No public caller supplies a replacement context to either callback.

## Exact sequence and binding

1. Reader preparation validates the exact context, installed household, clock and
   source bundle; authorizes using the same combined service assertion in a
   rollback-only transaction; captures the immutable producer/native token after
   exit. Return the pending envelope. If preparation adds any later authorization
   transaction, it must use that same combined assertion too.
2. The specialized Privacy route helper validates the exact envelope, then awaits
   `revalidate_owner_request_context(request, context)` outside its read-error
   mapping block, preserving ordinary route authentication errors.
3. Await pending.revalidate(). It first rechecks the sealed installed graph,
   acquires the exact factory UoW, samples UTC time after lock acquisition, invokes
   `require_sole_current_owner_in_uow`, requires the same exact context, and awaits
   rollback. Leave the `async with` completely. Check clock monotonicity/session
   expiry and exact binding again. Only then mark the envelope authorized.
4. Immediately call pending.finalize() without another await. Recheck exact source,
   native authority identity, process epoch/raw word/generation and producer
   snapshot identity/version, plus clock bounds. Reconstruct and strictly validate
   PrivacyView and every nested effect from exact fields. No SQL, async callback,
   provider operation or response-time timestamp fabrication belongs here.
5. Return the strictly reconstructed model in the same synchronous continuation.
   Any final reader authorization/composition/snapshot/cleanup failure maps to the
   existing `owner_read_unavailable`; cancellation propagates. An ordinary route
   auth rejection retains its existing unauthorized outcome.

Composition must establish identity, not equivalence: reader factory **is**
core.sqlcipher_uow_factory **is** production auth service._uow_factory, and the
source bundle retains that exact Core, owner API boundary, native authority and
producer store from the installed runtime. Reject a second factory over even the
same engine. Recheck the retained graph at final validation/publication. A narrow
internal service binding assertion is preferable to spreading private-field access
through routes; the current bootstrap already requires the exact production
service and identity across all auth ports. Merely adding a household scalar or
accepting any callable authority is insufficient for this new reader.

## Real guarantee and cleanup ordering

SQL uses BEGIN IMMEDIATE. The owner/session and sole-owner assertions in the final
UoW therefore observe one transaction state while conflicting database writes are
excluded. The factory's asyncio lock additionally serializes cooperating users of
that exact factory. A second eligible household committed during the earlier
route-auth await is visible to the later reader transaction and causes denial.

Rollback ends the SQL transaction before async UoW exit completes. Exit itself
awaits worker cleanup, then releases factory ownership and lock. Thus a finalizer
called **inside** the async-with body (including `return pending.finalize()`)
is too early: Python evaluates the return expression before awaiting __aexit__.
Native/source state can change during that cleanup. Finalize must be outside it.

For cooperating tasks confined to the same event loop and exact factory, there is
no event-loop scheduling point between successful exit, synchronous finalization
and model return; waiting factory users cannot resume in that continuation. This
is not a distributed atomic response guarantee. After rollback, another connection
or process may write; native threads may change their state even without awaits.
The finalizer establishes agreement with the captured native/producer observations
at its checks, not immutable future state. There is no claim that database authority
remains current through arbitrary middleware/serialization/socket awaits. Adding
more rollback transactions cannot eliminate that last gap. If the desired contract
is DB/native/HTTP atomicity or exclusivity against arbitrary external writers until
delivery, that is a major locking/architecture decision for the owner, not solved
or required by this proposal.

## Evidence and alternatives

- `api/owner_reads.py:296-330` provides the offline terminal synchronous finalizer
  and strict nested reconstruction. Generic reads at :333-346 simply return their
  earlier model after auth; Privacy currently selects that path in
  `api/routes/owner_reads.py:191-197` (all under apps/core/src/tuntun_core).
- `api/owner_auth.py:376-395` revalidates the exact presented loopback principal and
  maps PermissionError to unauthorized. It does not check sole-household state.
- `services/auth/owner_passkeys.py:345-382` shows the committing route wrapper and
  reusable in-UoW principal plus WebAuthn session authority check. :1788-1810
  defines sole eligibility, including active/unrevoked owner subject and
  changed_at <= now, and returns the four fields above. It counts eligible current
  owners, not all household rows; future-dated/ineligible rows are not ambiguity.
- `adapters/sqlcipher/owner_offline_views.py:109-117` authorizes rollback-only and
  checks the clock after exit; :153-194 captures immutable observations and checks
  them again in a single-use finalizer. Reuse its pattern, leave offline unchanged.
- `adapters/sqlcipher/unit_of_work.py:57-78,131-136` establishes BEGIN IMMEDIATE and
  transaction-ending rollback. `async_unit_of_work.py:258-300,302-327,405-408,433-445`
  establishes lock ownership, awaited rollback/cleanup and eventual lock release.
- `bootstrap/owner_read_views.py:67-72` binds exact production auth port identity;
  :119-144 composes offline and leaves Privacy unavailable. It does not itself prove
  auth factory identity. `services/privacy/reconciliation_boundary.py:184-215`
  demonstrates the existing installed Core/authority/factory graph checks.

Reusing only the generic route auth is insufficient: it never checks exclusivity.
Changing generic auth to impose single-household policy everywhere broadens auth
semantics unnecessarily. Adding a Privacy-specific callback to its live transaction
could save the extra transaction, but changes a shared auth boundary and still
requires finalization after committing/exit awaits. The additional small rollback
transaction preserves existing route authority and avoids that coupling. Avoid
calling `_load_single_current_owner`: its separately managed transaction would
separate the two assertions (and nested factory ownership is inappropriate).

## Deterministic tests for the authorized implementation phase

Add `tests/integration/storage/test_owner_privacy_views.py` and
`tests/integration/test_owner_privacy_http.py`, plus binding cases in existing
`tests/unit/api/test_owner_read_composition.py`. Follow the production-auth,
synthetic-SQLCipher fixtures and explicit terminal hooks in
`tests/integration/test_owner_offline_http.py:323-394`; do not replace production
authorization with an always-success stub.

- During route final auth, commit a second eligible household before allowing the
  final reader transaction to acquire the factory: ordinary auth may pass, Privacy
  returns unavailable, finalizer is never consumed for success. Also cover zero,
  foreign-only and changed principal generation/profile, and ineligible/future
  rows to preserve exact helper semantics.
- Revoke owner/session or credential authority before the extra transaction:
  combined service assertion denies. Revoke before ordinary route revalidation:
  preserve 401 (offline precedent :357-369). No custom credential query needed.
- Change native epoch, reopen/reclose generation, or producer version with an
  unchanged native token during route auth, final authorization, rollback and
  __aexit__ worker cleanup. Use event barriers/hooks, never timing sleeps. Every
  captured-token drift yields unavailable with no partial DTO. Include graph and
  factory rebinding at the same seams.
- Queue another same-factory task during final UoW cleanup and record ordering:
  native finalization occurs only after exit and before that queued task resumes,
  with no active SQL transaction. This tests the stated scheduling guarantee, not
  impossible cross-process atomicity. Separate post-rollback external-write
  characterization, if included, must not assert guaranteed rejection.
- Expiry/backward/invalid clocks during lock wait, rollback and exit deny; failure,
  duplicate validation, early finalization and finalizer replay never succeed.
  Cancellation/rollback/close faults produce no publication; cancellation remains
  cancellation. Offline storage precedents are :178-215 and :351-403.
- Reject wrong Core/source/authority/factory identity even for matching household
  and engine. Assert reader transactions never commit/write or decrypt profiles.
  Scope DB no-change checks to reader work: existing request proof/nonce auth writes
  and route-auth commit are intentionally retained (`owner_passkeys.py:342,357`).

No new major decision is needed for this bounded transaction-observation contract.
No implementation or tests were run as part of this analysis.
