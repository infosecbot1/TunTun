# Profile-search integrity SQL tests — root source review

2026-09-23. SOURCE-PREPARED ONLY; no runtime or implementation acceptance.

Root read the initial 424-line source, the full updated trace version d4c728,
the strict classifier and revised report 4e415f, and its pure cases a8b8d0.
The actual provider_egress async_uow_factory aliases route_uow_factory, whose
engine is route_database.engine (883162/48e72a), so observation uses the actual
adapter database. The route fixture is empty before producer setup.

Frozen test: tests/integration/data_lifecycle/test_profile_search_integrity.py
SHA-256 aeeb3a73f22edf415ceaa94a3e77d86d58f565dbd97810c8838e24b4d33531b4

Frozen report: profile-search-integrity-sql-test-preparation-report.md
SHA-256 5abe31dccccadd36a77f5abe4ec533c7687290825328b72b84ec292edb87b0f4

Both hashes independently rechecked by root in 4e415f. Ten functions / sixteen
cases: thirteen adapter graph cases and three pure statement-prefix cases.
Fixtures use genuine reserve/consume/call/signed-usage/settle/receipt producers.
Mutation callbacks consume results and return None. Exact pending reasons and
whole-source snapshots remain. The listener surrounds only public validation,
removes itself in finally, requires observed SQL, permits SELECT/transaction
control and rejects unknown classes; direct/comment/CTE-prefixed writes are
covered. It intentionally does not parse arbitrary read-only CTE/comment SQL.
The mixed receipt is a combined ownership/turn counterexample, not three
independent axis proofs.

Required implementation remains absent: SqlProfileDeletionSourceIntegrity and
the shared active-destroy/pending graph validator. Shared canonical receipt
helpers are also a production prerequisite. Missing imports are not behavioral
RED. Later owner must run intended RED/GREEN after publishing dependencies;
these sources alone prove no database behavior, destruction or archive safety.
Do not collect this module in the current accounting gates. No production
path, installed database, runtime, Git state or external authority was changed.
