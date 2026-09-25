# Search revocation accounting — root acceptance

2026-09-23. ACCEPTED for the bounded SOURCE/OFFLINE accounting repair.
Uncommitted and undeployed. This is not full Phase 1, profile destruction,
Search Status, installed commissioning or home readiness acceptance.

## Authoritative evidence

- Requirements: search-revocation-accounting-implementation-brief.md,
  e0a24759977eb5c3b6fd49583fd8a76609540c3d8b3ab843534f461a48f8362e.
- Original review diff c03051ccf36a2796c6f56747f1b2e350e5a0e35481c75a12acf74e24b7ceb6ea;
  cumulative correction diff b29526da3da985bccfcb6098017ddc33a602cbb09888bca537c0e2d27a8e9d25.
- Final implementer report 8174dde57e3af6580cb8197b4d8c66b90f484deb3f531f632dab7793523006b4,
  fully root-read again at ced290. Author reports caller slices A 452 and B 335
  passed after concrete fixture corrections; these counts are author evidence,
  not extra root cases or a whole-project coverage total.
- Independent correction review e4e038f236978ccc4ef5f1140c2c938a0b34488a589233ac81ba60aaa4f8f264:
  Spec Approved SOURCE; Quality Approved SOURCE; zero Critical/Important/Minor.
  Full review read by root; prior two Important findings resolved and exercised.
- Root audit compared all 10 corrected diff sections against their explicit
  references/current source, then all 29 unchanged original sections against
  the frozen original diff. All matched. See post-review-diff-audit.md and
  frozen-diff-audit.md under the search-revocation-accounting prefix.
- All 41 final source/test hashes refreshed in b7a121 and preserved verbatim in
  search-revocation-accounting-accepted.sha256. Frozen report/diff/review hashes
  refreshed fddca9. HEAD remains f779ee813929fdcf142d4adc681d2704c83f3a09;
  index empty (abcbd2). Existing isolated worktree retained; no Git mutation.

## Independent runtime and static verification

The author explicitly returned its sole Python/SQL lane with no live handles.
Root ran the following combined selection once; resumed its exact session 92351
until terminal, never restarted on silence:

```text
.venv/bin/python -m pytest tests/integration/search/test_search_revocation_accounting.py tests/integration/search/test_search_revocation_successful_replay.py tests/integration/search/test_search_receipts.py tests/integration/search/test_search_revocation.py tests/integration/search/test_search_route_persistence.py tests/unit/privacy/test_route_receipts.py tests/integration/identity/test_subject_revocation_handlers.py tests/integration/identity/test_production_container_wiring.py tests/unit/budget/test_settlement.py tests/integration/budget/test_expiry_reconciliation.py tests/integration/storage/test_release_partial_runtime_lifetime.py tests/integration/storage/test_release_evidence_async_lifetime.py tests/integration/identity/test_local_authentication.py::test_subject_revocation_closes_local_auth_authorities tests/integration/storage/test_enrolled_face_templates.py::test_reader_scope_filters_and_operations_do_not_write tests/security/test_persisted_suppression_receipts.py -q -m 'not live_cloud and not reachy_hardware' --tb=short
```

Initial 29fc10; terminal 72a1d6: exit 0, **253 passed, 1 warning in 64.12s**.
The warning is the retained LangChain pending-deprecation warning. This includes
actual accounting, successful exact/conservative replay, ordinary search,
identity/composition, budget/reconciliation, release lifetime and corrected
caller cases. Prepared future profile/status modules were not collected.

Root Ruff format f522fb: 41 files already formatted, exit 0. Root Ruff c46534:
all checks passed, exit 0. Both commands enumerate exactly the 41 manifest paths.
Root core mypy ab9304: exit 0, no issues in the five changed core production
files; unused LocalAuthentication config note disclosed.

```text
.venv/bin/mypy apps/core/src/tuntun_core/services/budget/guard.py apps/core/src/tuntun_core/services/budget/reconciler.py apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/services/identity/subject_revocation_handlers.py
```

Root script-inclusive diagnostic appended scripts/release_ceremony_composition.py
and scripts/security_gate.py to that command. Session 80578 terminal 417b6d:
exit 1, 19 errors in five files (seven requested source files). Exact debt:

- scripts/record_family_stage.py:1133 argument type; :1326 tuple assignment;
  :1336 and :1381 review verifier argument types (4).
- scripts/run_acceptance.py:16 missing jsonschema stubs; :1645 redundant bytes
  cast (2). No dependency installation is authorized or attempted.
- scripts/release_ceremony_composition.py:1579,1581,1582 request typed object
  lacks expires_at/candidate_version/candidate_commit (3).
- scripts/approve_family_review.py:140,155,171 object attributes; :380,381
  binding context/approval service argument types (5).
- scripts/approve_p1r0.py:125,134,150 object attributes; :345,346 binding
  context/approval service argument types (5).

This corrects the author's prose split of four/six in the last two modules;
the actual split is five/five. Total remains 19. Root diff fddca9 confirms the
release-composition change touches only imports and the services-only builder
call, not those three diagnostics. The other four files are outside this
accounting edit scope. No errors named security_gate or the five core files.
These remain real full-project typing debt, not waived, fixed, or a green
script-wide gate. Their repair is a separate remaining implementation task.

## Requirement-by-requirement acceptance

| Required accounting invariant | Source and runtime evidence | Disposition |
|---|---|---|
| One authenticated no-commit settlement writer, also used by normal guard and reconciler | Reviewed guard/reconciler diff; root budget/expiry and both transport-phase accounting cases | Proven within scoped offline tests |
| Preserve route ownership until full call/reservation binding and authentic ledger commit | Reviewed shared finalizer; initial binding-corruption rejection, real conservative ledger, ledger-insert rollback tests | Proven |
| Both direct and bound ports use the authentic dependency; no weak SQL fallback | Reviewed adapters/handler; direct and bound tests plus production composition | Proven |
| Exact read-only terminal settled/released replay with authentic proof and no backfill | Successful exact/conservative/released replay, missing/tampered ledger and altered signed receipt tests; source verifier inspection | Proven for covered cases |
| Rollback and exit original UoW before detached quarantine; bound owner keeps transaction responsibility | Pricing quarantine full-snapshot tests and bound-owner tests, including claim_begun | Proven |
| One configured guard/factory/clock through identity, facades and Core; explicit services-only script composition | Identity/composition tests, release lifetime tests, all changed callers' final author gates | Proven for scoped composition |

Historical-cap regression changes unrelated totals without crossing a cap.
It alone does not prove every cap boundary; reviewed replay source reads the
stored historical flag and does not recalculate current totals. No claim of
exhaustive live-provider/cap behavior is made.

## Provenance limits and next ownership

The identity_support and release-partial-lifetime immediate dirty-before files
were not captured. Their explicit older references permit source review but
not exact immediate task attribution; the independent review documents both.
Reconstructed ordinary-test baselines match their accepted hashes exactly.
No missing provenance is silently upgraded to exact captured provenance.

Accounting sources are frozen prerequisites. Profile cleanup may next receive
only the explicit six production paths and named tests from its own brief;
its container dependency edit must preserve this accepted guard. Root currently
owns Python/SQL, with all returned handles terminal; transfer must be explicit.
Full Phase 1 remains active and all external/Git/installed/major-policy holds
remain. Prior ETA/status turn counts as PROGRESS because it obtained the actual
253-case terminal result, not because it restated an estimate.
