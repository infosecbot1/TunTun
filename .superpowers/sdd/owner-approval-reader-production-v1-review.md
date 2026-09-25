# Task 6 reader production v1 — preliminary independent review

### Spec Compliance

- ❌ **Issues found.** The immutable three-production-path packet correctly builds
  the two-stage rollback-only reader and composes it with exact installed key and
  owner-auth dependencies, but five fail-closed requirements are incomplete: exact
  current-fact revalidation, monotonic time across every sample, live token expiry
  at final publication, corrupt-versus-stale captured-authority classification, and
  valid current profile-generation handling.
- ⚠️ **Cannot verify from this production-only packet.** The storage and HTTP
  matrices, all four mechanical direct-caller migrations, unchanged app-composition
  preservation, runtime cleanup/cancellation witnesses, SQL write traces, final
  static gates, and final report are outside this diff or still pending. Author
  storage session `8163` was live with reported partial failures; no runtime result
  is inferred from the earlier empty-source green.

### Strengths

- `apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_views.py:381-426`
  performs initial real owner admission, cursor authentication, authenticated
  stage-one selection, same-UoW support loading, full verification, and projection
  in the required order. It does not filter before authenticating the whole bounded
  source.
- `owner_approval_views.py:433-442,477-505` derives pending deadlines from the full
  projected set before cursor/filter/limit, then applies the authenticated cursor
  and exact filters and emits a cursor only when another eligible row exists.
- `owner_approval_views.py:470-512` explicitly rolls back and completes the real
  async context exit before constructing any public DTO or token. No commit, second
  UoW, response escape, or hidden write appears in the packet.
- `owner_approval_views.py:310-334` enforces exact concrete identity dependencies,
  calls the real authority/factory binding check, requires the history material to
  be the installed `keys.action_parameters` object, and creates a distinct token
  cipher from that exact slot.
- `apps/core/src/tuntun_core/bootstrap/owner_read_views.py:36-203` makes history
  keys mandatory, repeats their identity check before source construction, binds
  only the approval reader, and leaves owner search, status and audit unavailable.
  `apps/core/src/tuntun_core/bootstrap/owner_mutations.py:126-150` constructs the
  approved history material directly from the installed bundle while retaining a
  separately constructed locator cipher.
- `owner_approval_views.py:585-674` uses only body-free proposal/profile/consent and
  captured-authority accessors; it does not load/decrypt the private proposal body
  or claim that the UI hint replaces the real resolver.

### Issues

#### Critical (Must Fix)

None.

#### Important (Should Fix)

1. **The repeated current-state check compares only rendered presentation fields,
   not the exact current facts required by the brief.**
   `apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_views.py:427-456`
   computes `_Presentation` values twice and compares only `(summary,
   consent_health, requires_step_up, next_change_at)`; the type itself contains no
   proposal, child, guardian, receipt, or captured-authority identity
   (`owner_approval_views.py:82-89`). A proposal/profile/guardian/current-authority
   row can change while producing the same four public values, and the read then
   succeeds despite the mandated exact immutable fact equality. For example, a
   current generation or other captured binding can drift while both passes remain
   an ordinary summary, or a guardian fact irrelevant to the rendered label can
   change while both passes retain the same hint. Return an internal assessment
   containing the exact normalized facts used plus its presentation, compare that
   full immutable assessment on the second pass, and derive the public view only
   after equality succeeds.

2. **Later clock samples are compared only to the initial observation, allowing a
   backward step between successive samples.**
   `owner_approval_views.py:457-473` passes an unretained `self._now()` into second
   auth, then checks `issue_at` only against `observed_at`; similarly
   `owner_approval_views.py:507-512` checks `final_now` only against `observed_at`.
   Thus `observed=10, reauth=12, issue=11` or `issue=12, final=11` can still publish.
   This violates the explicit backward-clock/final monotonic-publication fence.
   Retain every sample and require each new value to be at least the immediately
   preceding one, while retaining the existing session and publication-boundary
   checks.

3. **The final publication fence does not ensure minted handles/cursors are still
   unexpired.**
   `owner_approval_views.py:493-505,523-538` seals cursor and request expiries from
   `issue_at`, including the five-minute cap, but the final check at `:507-512`
   checks only session and request/consent publication bounds. For historical rows,
   whose request deadline is deliberately not a boundary, a clock jump of more than
   five minutes during construction can return a 200 containing tokens already
   invalid at `final_now`. Track the earliest expiry of every minted handle/cursor
   and require `final_now < earliest_minted_expiry` before returning (with no token
   bound needed for a truly empty/tokenless result).

4. **All captured-authority mismatches are downgraded to an ordinary presentation,
   including contradictory mandatory identities.**
   `owner_approval_views.py:675-691` uses one Boolean for proposal ID/version,
   household, subject, operation, target ID/version, and genuine current-authority
   drift, then returns the ordinary presentation for every mismatch. The brief
   permits ordinary history for well-formed stale facts such as changed subject or
   guardian generation, current consent, or status, but requires structurally
   contradictory mandatory current rows to fail the whole page. A captured row
   selected for this proposal/version but claiming another household, subject,
   proposal identity, operation, or target is corruption, not merely an ineligible
   hint. Partition immutable identity/binding contradictions into a fail-closed
   error and reserve the ordinary-summary path for the explicitly permitted stale
   current-authority cases.

5. **`_profile_facts` rejects profile authority generations that the actual profile
   and SQL contracts allow.**
   `owner_approval_views.py:210-224` imposes `_MAX_INTEGER` (`2**53-1`) on
   `authority_generation`. The unchanged `Profile` contract requires only `>=1`
   (`apps/core/src/tuntun_core/domain/profile.py:188-221`), and the subjects schema
   likewise has only `authority_generation >= 1`
   (`apps/core/migrations/versions/0002_profiles_consent_enrollment.py:25,37`). A
   valid SQLite integer above `2**53-1` therefore makes the entire history page
   unavailable instead of remaining finite ordinary history with no eligible child
   hint. The focused dependency check also found that
   `ConsentService.assess_latest_in_uow` caps `guardian_generation`, but not
   `authority_generation` (`services/identity/consent.py:613-618`), so it does not
   justify this authority-generation ceiling. Validate the actual positive storage
   contract; if a generation cannot be represented by signed child-authority
   material, classify the hint as unsupported/stale rather than rejecting unrelated
   retained history.

#### Minor (Nice to Have)

None.

### Focused unchanged-interface checks

- `owner_approval_tokens.py:163-283` confirms token open requires `now < expiry`,
  making issue 3 a returned-unusable-token defect rather than cosmetic freshness.
- `services/auth/owner_passkeys.py:364-393` confirms the second owner admission
  accepts the caller-supplied time and does not itself establish ordering against
  the reader's earlier/later samples.
- `async_unit_of_work.py:405-443` confirms explicit rollback followed by
  `__aexit__` is the actual ownership-release path used by the packet; no cleanup
  issue was found in the successful path from source inspection.
- The subjects schema enforces only owner/adult/k2/n1 and the exact child/nonchild
  guardian shape (`0002_profiles_consent_enrollment.py:35,58-61`), so the reader's
  permissive literal `guest` branch is unreachable under intact schema and is not
  separately rated. The concrete generation finding above is limited to the
  authority upper bound actually absent from both domain and schema contracts.
- Production call-site search finds `build_owner_read_ports` called only by
  `build_owner_profile_mutation_runtime`; the packet updates that caller. The four
  explicitly released direct test callers remain outside this production review.

### Assessment

**Task quality:** Needs fixes.

**Reasoning:** The core two-stage rollback-only architecture and composition
identity boundaries are sound, but the five Important gaps can publish a stale or
immediately unusable result, downgrade mandatory corruption, or reject valid
retained history. Runtime matrix status remains separately unverified until the
author's live session terminates and final bytes/report are frozen.

Review basis: complete brief SHA `790931b7`, full release SHA `3c52d035`, and the
immutable 979-line production packet SHA
`d461535832d2b4cc2b238c93dea6c8f9172f423e5d0be1ffa1d56b86d933e2a8`.
Only this report was written; no test, import, SQL, Git, network, source, or test-file
mutation was performed.
