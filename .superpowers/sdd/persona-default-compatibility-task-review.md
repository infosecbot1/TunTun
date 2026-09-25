# Canonical persona default compatibility — independent task review

2026-09-24. SOURCE ONLY; no test, linter, import or production/test edit by this
reviewer. Scope: the two matrix entries, new two-case regression module and exact
prerequisite plan. No broader identity/search acceptance is implied.

## Spec compliance: compliant

`apps/core/src/tuntun_core/services/persona_builder.py:31,35` adds only owner/adult
`general/neutral/standard/none`. Filtering exactly those two added lines yields
SHA-256 `6476e3687658d3619c56b20cfef295bd809e4cee860e3487ec16c13decca1d11`, matching
ROOT's beforeimage hash. Existing brief compatibility, child/guest combinations,
safe-file reading, prompt-bundle hashing and output bounds are unchanged.

The tuples match the real defaults in `services/identity/profiles.py:40–51` and
the adopted identity plan at
`docs/superpowers/plans/2026-08-27-tuntun-phase1-identity-memory-execution.md:1333–1337`.
The actual projection path selects those defaults when personalization consent
is absent or custom traits are missing (`services/identity/profiles.py:295–324`).
This repairs producer/consumer compatibility without accepting arbitrary tuples,
changing profile authority, bypassing consent, or altering child/guest defaults.

## Strengths

- The two parameterized cases obtain their projections from the real
  `ProfileService` and then use real `ContextBuilder`/`PersonaBuilder`; they do not
  fabricate the projection under test (`tests/unit/persona/test_profile_default_context.py:12–28`).
  Existing in-memory fixtures are supplied through `tests/conftest.py:23` and
  `tests/identity_support.py:2511–2532`.
- Assertions check the exact default shape and expected standard-detail rule,
  while rejecting profile-name, subject-ID and household-ID leakage into the
  system message (`test_profile_default_context.py:20–33`). The unchanged prompt
  rule is present at `prompts/conversation/family-role-rules.yaml:19`.
- Context construction still enforces its existing byte bounds and delegates
  to the unchanged exact closed-matrix check (`services/context_builder.py:29–40`,
  `services/persona_builder.py:248–275,279–287`). Existing child/guest negative
  tests remain relevant compatibility coverage, not expanded permissions.

## Findings

- **Critical:** none.
- **Important:** none.
- **Minor:** none requiring a change in this bounded repair.

## Quality verdict: Approved

Source-approved for this exact prerequisite repair. ROOT owns RED/GREEN and final
static evidence; this reviewer did not rerun or independently verify those runtime
results. The new module demonstrates that the ordinary valid defaults pass through
existing bounds, not a new boundary-limit test. It does not establish shared
identity capture, search admission ordering, deletion completion or broader readiness.
