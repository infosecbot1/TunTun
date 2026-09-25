# Task6 bounded historical timeout containment witness

AUTHORIZED test-only partition. Work in the existing authoritative worktree.
Own only NEW tests/integration/search/test_search_timeout_ownership.py and
.superpowers/sdd/global-privacy-task-6-timeout-report.md. Runtime/SQL connected
agents own their two privacy test modules. Do not edit their files or any existing
production/prerequisite source/test/support. Raise a genuine runtime defect to root.

Read .superpowers/sdd/global-privacy-historical-timing-qualification.md in full.
Implement its single proposed selector and exact assertion/cleanup contract,
using the existing actual receipt/LangGraph harness from
tests/integration/search/test_search_operation_engine_handoff.py (reuse/import
its fixture/helpers where sound; do not duplicate the harness). Retain exact
handles through forwarding instrumentation, not process/task discovery. Keep
the original1.0s coordinator deadline and real SQL operation/lock/commit/close.
Reach receipt and actual SQL gate with Events, retain the gate AFTER the real
timeout result, inspect live descendants/owned handles, and release/join all
exact owners in unconditional finally. No arbitrary sleeps as race evidence.
Do not assume ancestor remains pending after second cancellation: prove where
the actual still-live cleanup/SQL owner is retained. Verify admission/results
remain denied, coordinator accounting is not started, and no false successful
cited answer escapes. After release prove both required closes and cleanup;
use established valid recovery verifier only if needed, without changing runtime
recovery policy. Shutdown factory only after required path SQL finishes.

No Git/index/HEAD writes, staging/commit/PR; no installs/new dependencies/network,
listeners/browser/SSH/VPN/Reachy/provider/recording/installedDB/Keychain/credentials;
no OS process discovery/list/kill. Existing private synthetic SQLCipher/native
tests only. All edits apply_patch. Existing .venv only.

Use TDD honestly: this is new verification of unchanged behavior, so report a
first-run GREEN if correct; never manufacture RED or loosen safety expectations.
Run focused node during development, then new module plus existing search engine
handoff module once; root owns wider gates. Ruff check/format new file. No source
or default timeout changes authorized. Report any fixture obstacle instead of
broadening production ownership. The report must include actual commands/results,
warning/cleanup/handle status, exact source/test evidence, what the witness bounds
and does not prove, and final file hash. All handles terminal before freeze.

This does NOT declare historical natural failure fixed or acceptable. Original
cause/frequency/latency remain unknown; final root/reviewer decide qualification
against selected requirement to explain OR bound risk. FullPhase1 remains active.
