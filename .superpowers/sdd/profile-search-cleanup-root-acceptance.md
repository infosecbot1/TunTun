# Profile-search cleanup — root bounded source/offline acceptance

2026-09-23. ACCEPTED for the released profile-search cleanup scope only.
This is not full Phase1, SearchStatus, installed/home readiness or release approval.

## Requirements and source review

Controlling brief9d38ad11, blueprint45b0257b Tasks2/3/interface gap and preflight
e47cb19e require authentic accounting before source loss, exact source deletion,
independent receipt/marker/global graph validation, shared in-UoW validation,
read-only pending guard before all effects, pending/open replay semantics,
and actual archive source/accounting proof. Same exact production BudgetGuard
factory/clock and all four cascade/replay branches are required.

Original complete20-section package cf161b74 was independently reviewed0844da3a:
one Important classification gap, no critical/minor findings. Root verified
and adopted it in adjudication3e536b47. Root independently found/required
marker-independent current-call validation within that same contract; real RED
also exposed false completion for an unrelated call whose marker/receipt were
missing. Same author corrected four named paths without changing accounting.

Frozen correction v2 delta74457293, final20manifest003aa2f5 and author report
b60c763b were fully root-reviewed across1e27a3/f71fe9/efb710. Original reviewer
could not resume under collaboration slot limit; replacement independent
reviewer had not authored profile code and reviewed the original finding,
governing adjudication, production and v2 tests. Its report5a03c2ca, fully read
and authenticated96517e, closes the finding: Spec COMPLIANT, Quality APPROVED,
C0/I0/M0. It did not execute or infer root runtime success.

## Concrete delivered obligations

- Same configured guard injected/validated through production and callers;
  no fallback guard or nested adapter transaction.
- Authentic finalizer first, exact receipt/marker/route destruction second,
  shared complete graph verification third in existing destroy UoW.
- Only the exact generic provider metadata RuntimeError receives a read-only
  search graph diagnosis. Healthy graph preserves original exception; genuine
  non-search/accounting/quarantine failures retain their separate behavior.
- Complete current-route call validation independent of surviving receipt/
  marker prevents the reproduced blind spot. Missing/malformed/mixed/orphan
  sources remain pending under approved codes. Valid unrelated/unconsumed
  sources survive unchanged; target retained evidence blocks.
- Exact DELETE row counts, canonical ownership/binding, accounting/audit
  retention, no historical ownership invention/expiry purge/backfill.
- Pending reconciliation's real SQL integrity adapter precedes downstream
  session/action/backup/WAL/archive/job effects. Open jobs retain authenticated
  replay requirement. Separate session precommit is explicitly acknowledged.
- Full-service active/replay/cascade paths, genuine accounting, rollback,
  upgrade-pending jobs, fresh/adopted archive contents and process-kill recovery
  are exercised by the actual tests, not just catalog metadata.

## Root actual verification

Existing .venv and synthetic scratch SQLCipher only. Root acquired sole runtime
after explicit author return, started34842/8c015f and re-polled the SAME handle.
Terminal237339 exit0: **416 passed,6 warnings in149.30s**.

Exact final-source command:
```text
.venv/bin/python -m pytest tests/unit/data_lifecycle/test_profile_deletion_source_integrity.py tests/integration/data_lifecycle/test_export_delete.py tests/integration/data_lifecycle/test_profile_search_integrity.py tests/integration/data_lifecycle/test_profile_search_transaction.py tests/integration/data_lifecycle/test_profile_search_pending_reconciliation.py tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py tests/e2e/test_privacy_interrupt.py tests/security/test_deletion_completeness.py tests/integration/search/test_search_revocation_accounting.py tests/integration/search/test_search_revocation_successful_replay.py tests/integration/search/test_search_receipts.py tests/integration/search/test_search_revocation.py tests/integration/search/test_search_route_persistence.py tests/unit/privacy/test_route_receipts.py tests/integration/identity/test_subject_revocation_handlers.py tests/integration/identity/test_production_container_wiring.py tests/unit/budget/test_settlement.py tests/integration/budget/test_expiry_reconciliation.py -q -m 'not live_cloud and not reachy_hardware' --tb=short
```

Root Ruff check and format --check on all20 exact manifest paths63621e: exit0,
all checks passed,20 already formatted. Root mypy on six manifest production
paths75304→f0b137 exit0: no issues in6 files; existing unused LocalAuthentication
config-section note. All20 hashes independently verifiedefb710 before these
non-writing gates; accepted manifest below preserves exact final source.

Author original614/108passes, correction RED26fail/2controls, GREEN28, pre-v2
413pass/1expected-contract failure, final46pass remain honest historical/
supporting results. The root416 all-pass result is final-v2 combined evidence;
the earlier failing aggregate is not relabeled green.

Warnings remain: one LangChain pending deprecation, one already-imported
provider_routes pytest rewrite warning, four existing multiprocessing fork-from-
multithreaded-process warnings in named deliberate process-kill archive tests.
All four process-kill cases passed; warnings are not claimed eliminated.
No unrun cancellation-specific SQL-adapter case is claimed as independent proof.

## Provenance and retained scope

Root regenerated all18 original implementation delta sections from exact dirty
before/frozen images: all matched; audit109973c9. Full prepared modules/archive
were separately included in complete packagecf161b74. Root regenerated all4
cumulative correction-v2 sections from correction-before/current files: all
matched. Frozen guard/reconciler/identity/handler/support hashes independently
unchanged29d0e6/4a9fb0. HEADf779ee8, empty index, no Git writes.

Accepted source inventory:
.superpowers/sdd/profile-search-cleanup-accepted.sha256
It is identical to final20manifest003aa2f5. Original/v1 reports/diffs/manifests
remain immutable; no source is staged/committed or deployed.

Root still owns Python/SQL; profile verification/mypy handles are terminal.
Next: release-script runtime/static gates (source-only review already clean),
then controlled SearchStatus schema/repository/producer work. Held jsonschema
stubs, GateB major audit policy, browser/installed/live/device/commissioning and
all remaining fullPhase1 obligations remain open. No scope reduction or waiver.

