# Owner enrollment metadata read: implementable projection

2026-09-20. Source-only design input; no production source changes or execution.
Scope: enrollment detail, excluding profile encryption, pagination and owner-auth
composition. This refines the enrollment caveat in `owner-metadata-contract-check.md`.

## Selected interpretation

An enrollment's `state` and times describe its persisted workflow. An approved
child's schedule describes that approval's still-unrevoked exact template; it is
not the subject's current reminder and is not a claim of current recognition or
consent eligibility. A later enrollment must not change the earlier result.
Natural passage of a hard-expiry time does not rewrite persisted enrollment state.
Revocation suppresses both schedule fields because the stored expiry can have
been shortened and the original pair is no longer reliably available.

This interpretation fits the existing DTO: approved records explicitly accept
either two schedule values or two nulls, while other states require two nulls.
It preserves the existing repository's exclusion of revoked templates from hard
expiry, fixes its unpaired-reminder bug, and uses the approval service's exact
reminder formula. It does not introduce a new public DTO or state.

Inactive or revoked subjects remain explicitly unavailable in this implementation:
read the scoped subject status, then raise the private unavailable error when
`active != 1` or `revoked_at is not None`. Do not put these conditions in the SQL
WHERE clause or misreport these records as missing. This is temporary coverage
pending the unanswered visibility decision, not a final policy or scope removal.

## Exact private query

Use a single parameterized scoped snapshot under the existing authorized UoW.
Do not reuse `SqlEnrollmentRepository.require_for_update` or its selector, which
reads the subject's current reminder and loses revoked-template evidence.

```sql
SELECT
  e.id, e.subject_id, e.modality, e.state, e.consent_receipt_id,
  e.synthetic_template_id, e.reenrollment_days,
  e.created_at, e.expires_at, e.closed_at,
  s.household_id, s.profile_class, s.active AS subject_active,
  s.revoked_at AS subject_revoked_at,
  t.id AS template_id, t.created_at AS template_created_at,
  t.expires_at AS template_expires_at, t.revoked_at AS template_revoked_at,
  EXISTS (
    SELECT 1 FROM biometric_templates AS candidate
    WHERE candidate.id = e.synthetic_template_id
  ) AS expected_template_exists,
  EXISTS (
    SELECT 1 FROM biometric_templates AS candidate
    WHERE candidate.enrollment_session_id = e.id
      AND (e.synthetic_template_id IS NULL
        OR candidate.id != e.synthetic_template_id
        OR candidate.subject_id != e.subject_id
        OR candidate.modality != e.modality
        OR candidate.consent_receipt_id != e.consent_receipt_id)
  ) AS has_conflicting_template
FROM enrollment_sessions AS e
JOIN subjects AS s ON s.id = e.subject_id
LEFT JOIN biometric_templates AS t
  ON t.id = e.synthetic_template_id
 AND t.enrollment_session_id = e.id
 AND t.subject_id = e.subject_id
 AND t.modality = e.modality
 AND t.consent_receipt_id = e.consent_receipt_id
WHERE s.household_id = ? AND e.id = ?
```

Bind `(str(authenticated_household_id), str(requested_enrollment_id))`.
The exact template primary key makes the left join single-row; `MIN()` is neither
needed nor appropriate. There is no template household column; its subject match
supplies the already-scoped household binding. The EXISTS expressions return only
integrity flags, never data from mismatched templates. Do not filter by revocation
or observation time in the join. Do not select `e.*`, `s.*`, `t.*`, subject reminder,
display/persona fields, consent bodies, ciphertext, nonce, wrapped DEK or key IDs.

Validate and detach a private immutable metadata snapshot inside `run_sync`.
Canonical UUIDs, UTC storage timestamps, integer day range, exact 0/1 status and
known class/modality/state values must validate before projection. Validate requested
ID and household equality again. Missing scoped row raises unavailable through the
existing route contract; there is no new public 404 contract. A plain
`EnrollmentSession` alone is insufficient because it drops subject visibility and
template integrity/revocation evidence needed here.

## Projection algorithm

1. Require active, unrevoked scoped subject; apply the temporary availability rule
   above before exposing any DTO. Reject `has_conflicting_template`; also reject
   `expected_template_exists` with no exact `template_id`. Never convert a known
   wrong binding into a valid record with an omitted schedule.
2. Map `e.id -> enrollment_id`, `e.subject_id -> profile_id`, and modality, state,
   day count and all three enrollment timestamps directly. Start both schedule
   fields at `None`. Construct the final `EnrollmentView` normally, never with
   `model_construct` or unchecked `model_copy`.
3. For requested/capturing/calibrating/cancelled/expired, retain both nulls even if
   the subject has an old reminder. No exact template is required: staging may
   not yet exist and cancelled workflows may have none. A nullable legacy
   `synthetic_template_id` without any associated template can therefore be read
   in these states. Any existing template still must pass the binding checks.
4. For approved, require a non-null expected ID and an exact linked template,
   including adults. Missing/legacy-null binding is unavailable, not proof of a
   valid schedule-free approval. Parse template times and require its creation
   within this enrollment (`created_at <= template_created_at <= closed_at`).
   A non-null revocation must not precede template creation or approval, and must
   carry an expiry as the storage contract requires. Malformed metadata remains
   unavailable even if the schedule would otherwise be suppressed.
5. If the exact approved template is revoked, retain both nulls. Repository
   revocation uses `expires_at = min(existing expiry, revocation time)` and can
   destroy the original hard deadline; do not reconstruct it or pair the changed
   expiry with the old reminder. This applies to expiry-worker revocation too.
6. If unrevoked and the profile class is owner/adult, require null template expiry
   (the current approval service writes no adult schedule), then retain both nulls.
   An unexpected adult expiry is unavailable pending an actual supported writer.
7. If unrevoked and class is k2/n1, require persisted template expiry, derive only
   `reminder = e.closed_at + timedelta(days=e.reenrollment_days)`, and project the
   exact persisted template expiry. Require expiry to equal `closed_at + 365 days`,
   the existing service invariant, and require reminder strictly before it. Do not
   synthesize a missing expiry. Do not compare either value to the current subject
   reminder, which later approval, another modality or the expiry worker can alter.
   Past deadlines remain historical metadata until persisted revocation changes
   the template; the reader neither expires it nor claims it remains usable.
8. Let the DTO enforce enrollment expiry after creation, active/terminal close-time
   presence, approved/cancelled close by session expiry, expired close at/after
   expiry, and schedule ordering. Do not clamp, substitute observation time, update
   states, or repair corrupt data during a read. Validation exceptions map to the
   existing `503 owner_read_unavailable` handling.

Evidence: `api/identity_memory_dtos.py::EnrollmentView`;
`domain/profile.py::EnrollmentSession`;
`services/identity/enrollment.py::complete_in_uow`;
`adapters/sqlcipher/identity_repositories.py::_select_enrollment`, `_approve`,
`_link_approved_template`, `_revoke_subject_modality`, `expire_template`;
migrations `0002_profiles_consent_enrollment` and
`0003_biometric_template_enrollment_binding`. The schema has no original reminder
per enrollment, permits null legacy linkage, and does not enforce all DTO time
invariants, so explicit validation is necessary.

## Minimum real SQL tests

Use the existing migrated SQLCipher fixture, existing `.venv`, fixture keys and
`build_task1_sqlcipher_uow_factory`; no production database or dependencies.

- Read all six enrollment states for adult/child and both modalities. Include a
  requested child with an old subject reminder and no template. Assert exact DTO
  fields, persisted times, and null schedules outside approved. Include valid
  legacy-null linkage for a non-approved record and unavailable approved linkage.
- Real child approval followed by a later child approval that overwrites the
  subject reminder: earlier detail still gives earlier close+days and its exact
  template expiry; later detail gives its own values. Use distinct model versions
  or modalities as needed for the active-template unique index. Also prove an
  unrelated subject reminder change/null does not change the result.
- Read approved child before and after hard expiry without a worker: same historic
  pair. Run the real expiry/revocation path while the subject remains active:
  same approved state and enrollment times, now both schedule fields null. Cover
  early consent/template revocation where expiry is shortened. Adult approval has
  two nulls; unrevoked child missing expiry is unavailable.
- Mismatch each binding dimension separately (subject, modality, consent receipt,
  enrollment ID, expected template ID); include an extra conflicting backlink and
  a missing approved template. Assert unavailable, not schedule omission. Missing
  and another-household enrollment cannot return metadata.
- Inactive and revoked subjects explicitly raise the temporary unavailable reason
  after scoped lookup, including approved enrollment; do not classify as missing.
- Real SQL rows with legal storage shapes but invalid DTO times are unavailable:
  active close present, terminal close absent, expiry before creation, approval or
  cancellation after expiry, expired close before expiry. Include malformed
  binding UUID/date metadata and child days=365.
- Assert selected SQL excludes template payload/profile/consent-body columns;
  inject decode sentinels to establish zero crypto/template-reader calls. Verify
  read leaves enrollment, subject reminder, template, and audit state unchanged.

## Actual remaining contract conflict

`reenrollment_days=365` is accepted by the request/domain (30..365), but child
approval writes reminder and hard expiry at the same instant. `EnrollmentView`
requires reminder strictly before hard expiry. The current reader must reject
that unrevoked child row as unavailable; silently lowering days, dropping its
otherwise-present pair, or changing DTO validation would change the contract.
Full 365-day coverage requires an explicit future decision to adjust the accepted
range, deadline rule or DTO ordering rule, plus existing-row handling. Other
supported schedules can ship with this documented unavailable edge. The separate
inactive/revoked-subject visibility decision remains pending as stated above.
