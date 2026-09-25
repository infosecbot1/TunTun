# Approval evidence pure component — corrective review v2

## Spec Compliance

**Approved.** The four v1 findings are closed. This rereview is limited to the
corrective production regions, affected tests, appended author report, and supplied
v2 packet. The original v1 review remains applicable to the unchanged canonical
envelope, commitment, rule-digest and full-memory-draft implementation.

- **I1 closed — exact actual assurance.**
  `apps/core/src/tuntun_core/services/actions/approval_evidence.py:317-343` now
  requires `validated.required_assurance` to equal the existing
  `proposal_assurance(rule, validated.draft).value`. This uses the same established
  helper as `ActionValidator`, so it accepts the configured assurance and the one
  real child-memory decision floor without inventing ordinal or alternative policy
  logic. `tests/unit/actions/test_approval_evidence.py:614-618,665-716` rejects
  weaker and arbitrary stronger timer facts and exercises a real exact
  `MemoryActionDraft`/`ChildMemoryDecisionEvidence`: passkey succeeds while
  confirmed and recovery fail. The prior fabricated passkey timer fixture is now
  correctly configured as confirmed.
- **I2 closed — decision namespace/cause.**
  `approval_evidence.py:241-251` binds `accepted_action` exactly to the action
  namespace and, by the closed two-value sets, `memory_decision` exactly to memory.
  `test_approval_evidence.py:621-631,658-662` covers both contradictory constructor
  and authenticated-open paths plus the valid memory path; the existing action
  roundtrip remains covered.
- **I3 closed — underlying operation/target shape.**
  `approval_evidence.py:163-185` requires `resource_id` absent exactly for
  `memory.create` and present for replace/delete. Tests at `:634-655` cover every
  contradictory and positive operation shape. The proposal self-key remains
  distinct from the target-memory ID.
- **M1 closed — canonical key-ID prefix.**
  `approval_evidence.py:78-89` now matches the production material rule: one
  leading alphanumeric followed by the bounded existing character set. Tests at
  `:643-646` reject all four previously admitted leading punctuation characters.

## Quality verdict

**Approved.** The corrections are narrow and reuse facts already present in the
models. Constructor validation automatically protects both sealing and authenticated
opening, and the assurance fix preserves the existing service-layer direction
without a registry reread or validator dependency. The new cases include positive
real-source witnesses as well as malformed negatives; no original regression was
removed.

No Critical, Important or Minor finding remains in this bounded corrective review.

## Evidence and qualifications

- The appended report records a 12-failure all-findings RED, a separate genuine
  child-floor RED with two missing rejections, and final **115 passed** with the
  inherited LangGraph `allowed_objects` pending-deprecation warning. It also records
  clean Ruff/format and strict mypy with the unchanged unused `LocalAuthentication`
  configuration note. These are author-reported results, not independently rerun
  claims; root's fresh 115-case and strict gates were still pending when this review
  was assigned.
- Frozen hashes reported for the reviewed files are
  `ccccfd136ffb4e5d0f9d8f97ecb819d0d0416ab544eb8225082a36099831d0ce`
  for `approval_evidence.py` and
  `354f49f1083e741c87e795438ac1166eafbd1c2079b4df4c2abac1189fc4f337`
  for its test. Root reported both matched before review.
- I read the complete appended report and supplied v2 packet, then reread the four
  corrected source regions and their affected tests with line numbers. Per the
  bounded-review instruction, I did not rerun tests or perform source edits,
  broad codebase inspection, Git, dependency, network, database or live operations.

## Component boundary / cannot verify

- This verdict covers the pure frozen models, canonical sealing/opening, purpose
  separation, rule facts/digest and full-draft commitment only.
- It does not establish repository or migration correctness, marker/evidence
  atomicity, immutable event slots, producer mappings/calls, idempotent staging,
  rollback, cross-event owning-request checks, reference resolution, history
  reduction, token/cursor integrity, composition, authentication, HTTP installation
  or endpoint availability. Those remain later task and integration gates.
- Authenticated evidence remains metadata only and grants no mutation authority.

## Assessment

- **Spec compliance:** Approved.
- **Task quality:** Approved.
- **Findings disposition:** I1 closed; I2 closed; I3 closed; M1 closed.
