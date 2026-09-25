# Release-script type-check diagnosis

2026-09-23. No production or test changes. This is new verification evidence,
not an installed-wheel typing claim or full Phase 1 acceptance.

## Cause and proof

The prior direct command resolved Core as an installed distribution without a
py.typed marker, skipped its annotations, and emitted three import-untyped
diagnostics. That also made validate_secret_value appear to return Any, causing
the fourth diagnostic at scripts/evidence.py:634. Its actual implementation in
apps/core/src/tuntun_core/services/secrets.py:51 returns bytes, re-exported by
adapters/keychain/provider.py. Source full reads8a0aa0/c50d4e establish this chain.

The workspace's existing isolated mypy runner already explicitly selects local
source roots (scripts/run_isolated_module.py:16-46, root-readb92099). No package
install, metadata change, error suppression, cast or dependency update is needed
to check these workspace scripts against their actual Core source.

Root ran strict checking against all THREE affected source files, including the
helper, with explicit workspace MYPYPATH and normal import following. First
run49ecdb/0401e7 passed. Independent source audit6b7d73 corroborates the diagnosis;
root fully read it. A second no-incremental/no-cache run1f91ff/65eb29 also exits0:
Success: no issues found in3sourcefiles. Exact commands/full outputs retained in
release-typing-source-aware-terminal.json and release-typing-no-cache-terminal.json.
The unused native-module override note remains; it is not a type error.

All five accepted release-repair source hashes remain unchanged e511a4. The old
direct command still has its recorded diagnostics; preserve those raw outputs,
but do not describe them as four unresolved release-source defects. They were an
ad-hoc invocation resolution issue, not a defect requiring production changes.
The corrected source-aware command is now recorded in the repair plan.

## Limits and next action

Installed Core wheel typing is a separate, unproven package capability. No marker
was added and no wheel was built/installed. The inherited LangChain warning was
not changed. No test re-run is needed for unchanged source; prior92run remains
scoped behavioral evidence and all five source hashes match that run.

Previous goal turn: PROGRESS (accepted real installer repair). This continuation:
PROGRESS (established and verified the proper type-check gate, eliminating the
misclassified follow-up defects). All runtime terminal; ROOT owns source/runtime.
First-owner choice remains unanswered; all other major choices and external/
installed/Git restrictions remain. No authority is inferred from automatic goal
continuation. Full Phase1 remains active and incomplete.
