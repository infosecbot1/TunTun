# Explicit migration sequencing decision

ROOT, 2026-09-24. Fresh sourcec45948 confirms actual last migration
0024_installation_ownership/down0023. Neither reserved0025 nor0026 exists.

To remove the deletion repair's unnecessary dependency on the unfinished owner
lockout transaction, ROOT explicitly changes the unpublished reservations:

1. 0025_search_operation_subject_binding follows0024_installation_ownership.
2. 0026_owner_lockout_transaction follows0025_search_operation_subject_binding.

This supersedes the earlier lockout0025/search0026 reservation. It is an internal
sequencing choice under the user's approval for small design decisions, not a
change in identity/recovery/deletion authority or permission to run migrations.
No historical migration, installed database, package manifest or production source
is changed by this decision. One linear packaged head and exact forward/downward
test prerequisites must be updated with whichever implementation is dispatched.

Both source authors were notified explicitly. The search author owns its durable
binding plan/reconciliation; the lockout author may reconcile its main plan,
reconciliation and owner-lockout-migration-test-plan.md. Owner lockout Tasks1–3
remain indivisible. Actual implementations still require complete audited plans,
TDD, independent review and bounded ROOT-controlled offline verification.

Immediate engineering prerequisite is genuine acquired process-lease identity.
ROOT baselinea45384 produced two true behavioral failures using existing APIs:
an unlocked descriptor and a copy of a genuine lease both pass require_held.
No production code changed; no installed or real-user state was accessed. The
test owns/cleans its private scratch descriptors and original acquired lock.
Raw results: core-process-lease-root-baseline-terminal.json. Baseline test SHA
467fcaf4084faf4446c4658347a97006086e2562044faf567c3aef25488b3507;
lifecyclebefore60876c1737c1edf352ef1069a46f30af935277467aa0bb0954e55426892e8dfb.
ROOT owns idle runtime; all sessions terminal. Full Phase1 unfinished.
