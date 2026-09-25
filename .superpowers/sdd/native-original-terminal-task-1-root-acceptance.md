# Native original-terminal Task 1 — source/offline acceptance

Accepted by ROOT after bounded implementation, explicit runtime handback, fresh
verification and independent v2 source review. HEAD remains f779ee813929fdcf142d4adc681d2704c83f3a09;
no Git writes or commits. Exactly six source/test paths, with preserved originals.

ROOT final gate (existing environment, temporary synthetic SQLCipher):

`env TMPDIR=/private/tmp .venv/bin/python -m pytest -p no:cacheprovider -q tests/integration/storage/test_native_terminal_lifetime.py tests/integration/storage/test_transactions.py tests/integration/storage/test_transaction_outcomes.py tests/integration/storage/test_installation_ownership.py --tb=short`

Final terminal71ffdc/session6750 exit0: **92 passed, 1 inherited warning, 11.17s**.
Ruff6 check5484b5 andformatf90561 pass; strict source-aware mypy3 ce8416 passes.
The warning is LangChainPendingDeprecationWarning from installed langgraph/checkpoint/base/__init__.py:17,
also present in earlier accepted gates. Mypy retains the existing unused macOS
configuration-section note. Neither changes this task's code verdict.

Independent native-original-terminal-task-1-review.md v2: spec compliant / quality
approved. Important rejected-qualified false-terminal and Minor explicit-cause loss
are resolved. Their TDD evidence was RED3/PASS2 then GREEN5; original lifetime
regressions were RED2/PASS2. No outstanding Critical/Important source findings.

The actual qualified native and its original guard are captured before fallible
initialization. Wrapper return alone never proves release. Actual guard release,
reservation/registry/parent closure and wrapper completion are all required.
Wrapper-before-native retry and captured worker identity are preserved. Unsupported
uncaptured qualified originals remain rejected and are retained separately; no
unknown-worker close or valid-capture promotion occurs. Only their original owner's
completed cleanup can satisfy the guarded negative terminal check. Original cause,
error identity and opaque secondary-note behavior remain intact.

The existing real preopened-contender test now opens/captures/cleans the same
original on the factory worker; its real locked BEGIN and outcome assertions remain.
The existing scripted fixture gained only its concrete driver proxy.

Evidence: original brief plus ROOT regression supplement; fix brief; report with
raw RED/GREEN; beforeimage-relative initial/v2 diffs; root-v2-terminal.json; final
six SHA256 file. Foundation fifteen hashes were confirmed unchanged. Previous
root91 gate andv1hashes are historical, not final acceptance evidence.

This accepts only the standalone primitive and UnitOfWork connection-lifetime
repair. PublisherInvocation, restore/probe cleanup suppression, positive readback,
factory quarantine and connected installation/recovery consumers remain unfinished.
No installed/native-auth/Keychain/credentials/network/listener/robot/VPN or power-loss
qualification occurred. Full Phase1 and home playtesting remain incomplete.
