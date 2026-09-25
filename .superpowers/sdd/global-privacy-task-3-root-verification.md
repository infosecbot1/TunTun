# Global privacy Task 3 — root component acceptance

2026-09-21. Accepted as source/offline accounting component, uncommitted. This
does not grant connected/global, historical-search, home or Phase 1 acceptance.

## Review and correction

Root fully read reviews v1/v2, the report and selected-row identity preflight,
and inspected the corrected transaction boundary and causal regression. V2 is
Spec Compliant / Quality Approved, with no remaining Critical/Important finding.
I1 is closed: the full proof is checked immediately after actual awaited UoW
entry and before submitting reservation SQL. Native-only callback checks remain
separate; actual commit and exit still receive full on-loop checks.

The new actual-writer-lock test has reported genuine RED/GREEN and zero
reservation SELECTs after Guard-binding drift with unchanged native observation.
Root fresh covering verification also exercises this regression.

## Fresh root evidence

Command:
`.venv/bin/pytest -q tests/integration/budget/test_privacy_all_open_reconciliation.py tests/integration/budget/test_expiry_reconciliation.py tests/unit/budget/test_privacy_reconciliation.py --junitxml=.superpowers/sdd/global-privacy-task-3-root-v3.xml`

Session 61326 terminal exit 0, chunk e3b245: **58 passed, 1 warning, 13.71s**.
Earlier v2 root evidence is retained, not overwritten. Root session 31185 terminal
exit 0, chunk e224ef: combined Tasks3/4/5 15-file Ruff/format checks, strict mypy
of five production modules and full `git diff --check` pass. Unused
LocalAuthentication configuration note remains.

Root chunk 752570 matched all five final Task3 hashes to the frozen report and
v2 packet. HEAD remains f779ee813929fdcf142d4adc681d2704c83f3a09; index empty.

## Cross-task qualifications

- Task1 exact issuance/provenance is separately accepted in its root verification.
  This accounting component consumes that unchanged implementation.
- Shared expiry/restart evidence dispatch and Guard freeze ownership are
  preserved. Root reviewed canonical selected id/attempt versus request mapping
  qualification: only representable exact identities can freeze their actual row
  month. The new and unchanged expiry/restart tests are in the covering command.
  No new Guard/HMAC/ledger implementation or schema change is claimed.
- Current baseline mismatches are checked separately at root and belong to the
  authorized session, worker, composition and plan overlaps; final expanded
  preservation remains a whole-increment gate.
- Native-disabled production and exact runtime graph are Task5 evidence;
  connected producer/SQL race claims remain Task6, not this component acceptance.
- The historical natural search cancellation timeout remains unresolved and
  neither this fresh pass nor component review closes that gate.

## Minor findings retained for final review

M1: inherited LangGraph/LangChain pending-deprecation warning, no suppression.
M2: the proof-drift test protects exercised body/timeout paths, but can extend
cleanup protection around setup/proof creation and observer/blocker acquisition.
No leak was observed in these root runs; this resilience suggestion is not erased.

All commands associated with this acceptance are terminal. Task3 files frozen.
