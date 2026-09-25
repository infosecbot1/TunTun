# Overview design adjudication — 2026-09-21

## Verdict

**Proceed to a corrected bounded design, not implementation of the delta verbatim. No unavoidable major user approval is demonstrated for this read-only overview.** The source now supports the facts, but field names and available service states do not themselves establish the proposed aggregation semantics. Root can settle narrow, explicitly documented presentation choices under delegated small-design authority; it must not present those choices as already normative contract requirements.

Read `owner-overview-read-current-delta.md` fully. Focused checks covered the existing DTO, canonical consent registry/assessment, prepared-mutation schema, existing metadata projection and controlling C13/C16/anchor requirements. No tests or source changes.

## 1. Profile counts: supported, with one correction

The two-count mapping is reasonable: household subject total versus active/non-revoked household subjects. `api/profile_consent_dtos.py:122–133` explicitly separates total and active counts and enforces active ≤ total. The existing owner-authorized profile-management surface supports household administrative aggregates; the memory/approval prohibition on unrelated-record existence signals in C13 (`phase1-control-console-execution.md:8916`) is not automatically a prohibition on counting managed inactive profiles.

Do not conflate an aggregate count with new inactive profile-detail/list access. Keep those readers unchanged and never decrypt labels for counting. Deleted rows no longer in `subjects` are not historical profiles to reconstruct. Enforce the existing cap rather than clamp; malformed/overflow source is unavailable.

The proposed `1 <= active <= total` is a **reader consistency check under an authenticated current owner**, not a new public DTO constraint. The wire contract permits zero, and its client decoder must continue accepting zero as the existing contract specifies. A same-snapshot current owner should normally imply at least one active subject; reject an inconsistent SQL/auth snapshot without tightening public schemas.

## 2. Consent health: reject “all applicable purposes must be granted”

`services/identity/consent.py:123–142` defines purposes that can apply, not purposes every person must enable. It includes face, voice, cloud processing, web search and private-beta child trial. `:590–647` distinguishes authenticated grant/revoke/expiry/missing/future/guardian-drift facts but supplies **no household-health reduction**. `api/profile_consent_dtos.py:30` supplies only three output labels. Existing profile metadata still says `unavailable` (`adapters/sqlcipher/owner_metadata_views.py:141`), not “every purpose granted”.

Therefore the proposed rule would call an intentional refusal, never-opted-in face feature, or absence of experimental child-trial permission unhealthy. Calling that conservative does not make it contract-derived. Do not make granting optional privacy-sensitive permissions the condition for a healthy dashboard.

**Recommended small presentation decision for root to adopt explicitly:** this field reports consent-record review attention, not enabled-feature completeness. For active profiles, canonical `granted`, deliberate `revoked`, `missing`, and a valid `not_yet_valid` future decision are not by themselves attention conditions. `expired` or `authority_changed` previously granted decisions may yield `needs_attention` as a nonblocking review advisory; they still authorize nothing. Any corrupt/unverifiable source fails the read, not a successful health result. Document the entire matrix and test optional refusals/no enrollment and future-effective decisions. If root prefers another review-attention matrix, state it as a selected minor display rule and justify each non-granted state—do not silently reuse all-granted.

This recommendation introduces no grant, revoke, retention change, enrollment or consent authority. It therefore does **not** inherently need major approval. A rule requiring people to consent to all features, or changing which purposes are obligatory, would be a real product/privacy change and is outside this overview.

Reuse exact same-UoW assessments, earliest transition boundaries and current authority; do not invent a permanent healthy placeholder or reimplement receipt/guardian logic. The summary must not become an authorization input. Do not change existing profile-level health semantics incidentally; record its separate unavailable state honestly.

## 3. Pending operations: implementable narrow meaning, not proven universal meaning

`0008_prepared_mutations.py:17–115` genuinely defines owner-console preparations with `open`, `external_pending`, `executed`, `expired`. The proposed coherent join and unexpired-open plus unresolved-external-pending count is a useful bounded snapshot. It is not evidence that **every** pending approval, memory proposal, reconciliation job or other workflow is an owner-console preparation. C13 explicitly treats approval projection separately; C16 does not define this scalar's SQL population.

Root may adopt **“pending owner-console prepared operations”** as a small presentation interpretation of the existing scalar, provided the formal design/API description and any user-facing copy make the limitation explicit. Keep the approval-list count separate; do not describe this number as “all things needing approval” or “all outstanding household work”. No public field or authority expansion is necessary. The current App uses Overview as a core-evidence read rather than rendering this scalar, so there is no need to invent a new UI indicator here.

Required technical refinements: validate joined household/admin origin/session/proposal/idempotency coherence rather than counting an arbitrary table; decide and document whether old-session unexpired preparations are included as retained operations, without implying they remain actionable; keep dispatched `external_pending` after preparation expiry until actual terminal reconciliation. Include the earliest counted **open preparation expiry** in terminal time-boundary validation, not only consent transition times. Malformed joins/overflow fail unavailable; no clamping or success-shaped zero. Final authorization and rollback-only behavior follow existing reader patterns.

If root instead intends the scalar as all owner-visible pending approvals/workflows, the proposed source is incomplete and must not ship under that meaning. That is a scope-definition decision, not automatically a major privacy decision; any body/record visibility expansion would be major and unnecessary for this aggregate.

## Decisive next step

Root should choose and write the two bounded semantic definitions above, then request a corrected complete overview spec/plan: household total/active counts; non-coercive consent-review summary; explicitly owner-console prepared-operation count; same-UoW actual auth and canonical consent; both consent and preparation time-boundary checks; strict unchanged DTO/client decoding; real SQL plus HTTP/browser contract tests.

Once those small decisions are explicit, this is a complete source integration candidate independent of the pending server-package approval. The delta's claim that every proposed semantic rule is already established by the contract should be removed; the earlier blanket claim that Overview cannot proceed without major user approval should also be removed. This adjudication authorizes neither source edits nor a change to accepted consent/mutation policies.
