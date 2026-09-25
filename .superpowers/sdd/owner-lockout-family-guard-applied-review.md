# Applied family guard and genuine test review

2026-09-25. Independent source-only review of the complete applied
`owner_lockout_family.py`, appended `OwnerLockoutFamilyQualificationPort`, all
342 lines of `test_owner_lockout_family_guard.py`, and the complete corrected
434-line test proposal. Inspected actual fixture return shapes and relevant
delegating observation helpers. No Python/imports, native/runtime execution,
Git, network, or production/test edits.

No concrete blocker found. Read-only extraction/diff confirms that the production
guard and appended port each match their approved proposal block byte-for-byte.
The test module likewise matches the corrected test proposal. The earlier guard
proposal review therefore applies unchanged to the implementation.

- The module-level parametrization selects the actual `reservation_inputs`
  namespace. Its fixture defines every attribute used directly by this module:
  `factory`, `clock`, `scope`, `snapshot`, and `make_owner_login`; the existing
  producer helpers consume their established additional fixture attributes.
  Neither `factor_validation_calls` nor `replacement_insert_calls` appears in
  the applied tests or corrected proposal. No Python correction was needed for
  those already-removed accesses.
- The three patched read paths save and await the real discovery, current
  qualification, and final scope methods. Observations require the exact active
  original, factory, bound lease, positive registration, and unfinished active
  transaction at every phase. No wrapper manufactures successful scope,
  qualification, native release, or authorization evidence.
- Each guard exercise compares the complete SQL snapshot before and after the
  call inside its original, then again after genuine scope rollback/release.
  Allocation observation proves exactly one returned original in the exercise.
  `require_owner_observation` retains the existing actual native/guard/registry
  release checks. Removal of nonexistent fixture counters does not weaken these
  read-only and ownership oracles.
- Phase-4 denial follows the actual replacement/login producer before DPoP.
  Both phase-5 positives use the genuine `_prove` producer and compare the exact
  returned authenticated receipt with `offline_fixture` provenance. The expired
  winner case advances the fixture clock past both session deadlines and keeps
  that same receipt, consistent with the adopted historical-evidence contract.
- Different identities and real signed-ready/closure conflicts deny in discovery
  before qualification. The epoch case commits the existing isolated-fixture
  generation change using the canonical same-owner SQL helper, then requires
  denial when current qualification is selected. These are negative state
  mutations, not fabricated positive receipts or relaxed verification.
- Time cases preserve the exact supplied datetime object through the repository
  call. Future supplied time expects no read; time before qualification expects
  the real reader denial. The regression case offsets only the fixture clock
  after the delegated real qualification read, still performs the real final
  scope check, and requires final guard denial. No system clock is involved.
- Required-dependency constructor checks use the real factory and custody scope.
  The foreign callable raises if invoked, and the fixture allocation slice must
  remain empty. All twelve parametrized cases have source-valid expected paths.

This review does not independently establish ROOT's runtime or mypy results.
Required dual-writer injection, production composition, and existing freshness
rechecks remain subsequent work; these standalone tests do not claim them.
