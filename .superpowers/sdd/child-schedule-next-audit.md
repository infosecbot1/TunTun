# Child 365-day owner enrollment schedule audit

2026-09-20. Read-only bounded audit of the one remaining child-365 owner-read
representation gap. Existing workspace sources only; no production/test source
changes, execution, installs, network, app/listener, secrets, database, hardware,
provider or git operations.

## Verdict

**Genuine accepted-contract conflict; no narrow reader/representation fix is
authorized without a product-policy choice.** The system accepts and persists a
child `reenrollment_days=365`, then writes the reminder and hard expiry at the
same instant. The public `EnrollmentView` requires a present reminder to be
strictly earlier than hard expiry. The accepted owner-read design, plan, mapper
and integration test deliberately fail this exact row closed as unavailable.

This is not missing source data: the reader has both approval time/day count and
the exact linked template expiry. Changing only the mapper would have to (a)
return an invalid DTO, (b) erase a known persisted schedule as paired nulls, or
(c) invent a different day/deadline. All three contradict accepted contracts.

## Exact evidence

- Public mutation and domain inputs accept `30..365`:
  `apps/core/src/tuntun_core/api/identity_memory_dtos.py:87-90` and
  `apps/core/src/tuntun_core/domain/profile.py:143-149`. The persisted session
  model also accepts 365 at `domain/profile.py:158-172`; the SQL constraint is
  `BETWEEN 30 AND 365` at
  `apps/core/migrations/versions/0002_profiles_consent_enrollment.py:223-246`.
- The authoritative approval writer has a fixed 365-day child hard expiry
  (`apps/core/src/tuntun_core/services/identity/enrollment.py:32-35`) and writes
  `reminder = now + reenrollment_days` plus `hard expiry = now + 365 days`
  (`enrollment.py:232-243`). Therefore child days=365 produces equality by
  construction, not corrupt storage.
- The public read DTO accepts paired schedule values only for an approved record
  and rejects `reminder >= hard expiry`:
  `apps/core/src/tuntun_core/api/identity_memory_dtos.py:97-107,121-155`.
  Its focused contract tests preserve paired/null semantics and reject reversed
  ordering at `tests/contract/test_owner_api_identity_memory_dtos.py:546-620`.
- Profile detail/list are not an alternative schedule representation:
  `ProfileSummaryView`/`ProfileView` expose identity/status/consent/timestamps but
  no reminder or hard-expiry fields at
  `apps/core/src/tuntun_core/api/profile_consent_dtos.py:128-182`. Under current
  public DTOs, the enrollment detail is the only owner-read surface for this pair.
- The current owner mapper derives the enrollment-specific historical reminder,
  verifies the exact persisted `closed_at + 365 days` template expiry, and rejects
  equality as unsupported at
  `apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_views.py:236-263`.
  Its caller converts that to the accepted unavailable result at lines 215-233.
- The real SQL integration suite names `days365` among corrupt/unrepresentable
  approved cases and asserts unavailable:
  `tests/integration/storage/test_owner_metadata_views.py:466-541`. Supported
  child schedules and exact `+180/+365` projection are proved at lines 418-445;
  later approval/history behavior is proved at lines 650-736.
- The accepted source design calls this the "Actual remaining contract conflict"
  and forbids lowering days, dropping the pair, or changing DTO validation without
  a decision: `.superpowers/sdd/owner-enrollment-read-design-input.md:170-180`.
  The accepted design and execution plan repeat that disposition at
  `docs/superpowers/specs/2026-09-20-owner-identity-reads-design.md:23` and
  `docs/superpowers/plans/2026-09-20-owner-identity-reads.md:85-86,124`.
  The accepted checkpoint still lists it as open at
  `.superpowers/sdd/owner-reads-checkpoint.md:20-25`.
- Higher-level policy says only that children are re-enrolled on an
  owner-controlled schedule; it does not decide equality versus advance notice:
  `docs/superpowers/specs/2026-08-27-tuntun-phase1-anchor-design.md:332-339`.
- Configuration is not a tie-breaker. It permits equality (`<`, not `<=`) while
  saying hard expiry must "follow" the reminder:
  `apps/core/src/tuntun_core/config/settings.py:102-118`. The approval writer uses
  its own fixed constant rather than these settings, so this is additional
  ambiguity, not an accepted resolution.

## Exact decision required

Choose one policy, including treatment of already-persisted approved child-365
rows:

1. **Advance notice is mandatory.** Reject new child schedules above 364 days
   (preferably when the scoped child request is authorized), keep the strict DTO
   and 365-day hard expiry, and decide whether existing child-365 rows remain
   explicitly unavailable or require an owner-driven replacement/re-enrollment.
2. **Same-instant notice is valid.** Define a reminder at hard expiry as
   representable; relax the DTO and mapper ordering from `>=` rejection to `>`.
   State explicitly that this is expiry-time notification, not advance notice.
   Existing correctly bound child-365 rows then become readable without data
   migration.
3. **365 days of advance notice remains valid.** Extend child hard expiry beyond
   365 days and reconcile the writer, settings limits, persisted-template
   invariant and existing-row behavior. This is the broadest policy/schema
   change.

Paired nulls are not a fourth option unless policy explicitly declares a valid,
unrevoked approved child schedule owner-invisible; that would discard known
metadata and conflict with the accepted historical-schedule projection.

## Minimum implementation and test scope after the decision

- Option 1: add a child-specific request/service rejection before enrollment
  persistence (and align any public/domain limit if the restriction is intended
  globally); test API/domain boundary, parameter binding, real SQL no-write denial,
  adult-365 behavior, child 364 approval/read, and the chosen existing-row rule.
- Option 2: change only the public DTO ordering check and the private mapper
  ordering check; add contract equality accept/reversed reject, real service
  child-365 approval followed by owner detail success with two equal timestamps,
  and retain mismatch/revocation/history tests. Regenerate/check the public schema
  only if its emitted constraints change.
- Option 3: inject/use one authoritative expiry policy in the writer and align
  settings/domain constraints; test default and maximum ordering, template
  persistence/expiry worker behavior, owner read projection, configuration
  rejection, and the chosen existing-row compatibility/migration path.

Until that decision is made, the current fail-closed mapper and `days365`
unavailable regression are correct and should not be weakened. This audit does
not reopen the accepted async, persona, backup, or owner-read implementation.
