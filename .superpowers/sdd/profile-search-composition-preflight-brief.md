# Profile cleanup composition preflight — source only

2026-09-23. Bounded read-only investigation for the next approved profile cleanup
stage. Accounting is still under implementation; no production or test edit is
released. Your previous prepared integrity tests remain frozen.

Inspect concrete calls to SqlProfileDataDestroyer and
build_sqlcipher_lifecycle_external_action_provider in:

- apps/core/src/tuntun_core/bootstrap/action_memory.py
- apps/core/src/tuntun_core/bootstrap/container.py
- tests/integration/data_lifecycle/test_export_delete.py
- tests/integration/test_owner_provider_budget_http.py
- tests/integration/storage/test_owner_profile_results.py
- tests/integration/storage/test_owner_profile_mutations.py
- tests/integration/storage/test_owner_read_runtime.py
- tests/integration/storage/test_owner_memory_mutations.py

The approved next stage requires the exact already-configured BudgetGuard shared
by identity/Core/facades to reach SqlProfileDataDestroyer. No second guard,
optional default, late-bound service locator or callback lacking evidence may
substitute in production. The future source-integrity adapter itself needs only
the existing factory and is composed internally. The required guard is a
separate dependency; do not confuse the two interfaces.

For every current call, map the factory, clock, key material, existing guard
variable/container field and the narrow required injection point. Identify any
actual direct destroyer fixture still creating only a base factory, especially
negative/absent-facade cases that must not be mechanically converted. Confirm
whether each genuine persisted accounting fixture uses compatible signing keys
and retained snapshot evidence; distinguish raw unsent fixture rows from real
settled accounting rather than claiming a row-only fixture is genuine.

Return a compact actionable exact-path/call-site map in
`.superpowers/sdd/profile-search-composition-preflight-report.md` using apply_patch.
No other writes, runtime/imports/Python/static/pytest/SQL/Node/Git/network/device/
installed-state operations or child agents. Read-only rg/sed/hash allowed.
Do not review the whole accounting patch or claim final acceptance from its
in-flight source. Raise a missing interface with concrete source evidence; do
not invent APIs. The purpose is to make the upcoming injection complete without
duplicating dependency discovery or overlooking a production caller.
