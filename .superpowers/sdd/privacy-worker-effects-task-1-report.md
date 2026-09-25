# Privacy worker effects Task 1 report

Date: 2026-09-21

## Scope and result

Task 1 is implemented only in the four assigned files. The genuine audit adapter now
exposes `append_privacy_once(job, *, idempotency_key)`, rejects non-exact rows and
non-exact derived keys before opening a unit of work, and retains
`append_privacy_audit(exact_claim)` as a compatibility delegate. New records use the
`privacy.post_response.request_recorded` action and a v2 private commitment over the
immutable accepted-activation facts. Authority generation is committed as canonical
decimal text, so the new path supports native positive integers beyond the RFC 8785
safe-integer domain.

Replay first performs byte-exact constant-time comparison against the v2 body using
the stored receipt's original `occurred_at`. If that fails, and only if the generation
is v1-representable, it validates each current transport/budget flag and receipt-ID
pair and reconstructs at most four exact v1 bodies: each effect may be the original
`(False, None)` snapshot or the current `(True, exact-current-UUID)` snapshot. It does
not mutate the row, construct a claim, rewrite history, accept arbitrary bodies, or
create a second event for a valid legacy binding. Marker parsing, receipt-column
binding, ledger-body binding, marker insertion and ledger append retain the existing
transactional path.

The retention view allowlist now preserves the new action exactly while continuing to
return only the bounded public retention record and never the private commitment body.

## TDD evidence

The required changed-row regression was added before any production edit.

Command:

```text
.venv/bin/pytest tests/unit/audit/test_privacy_receipts.py::test_privacy_audit_adapter_replays_after_effect_flags_advance -q --tb=short
```

Exact RED result:

```text
F                                                                        [100%]
=================================== FAILURES ===================================
________ test_privacy_audit_adapter_replays_after_effect_flags_advance _________
tests/unit/audit/test_privacy_receipts.py:150: in test_privacy_audit_adapter_replays_after_effect_flags_advance
    replayed = await adapter.append_privacy_audit(advanced_claim)
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
apps/core/src/tuntun_core/services/audit/privacy_receipts.py:99: in append_privacy_audit
    self._require_audit_body_matches_claim(
apps/core/src/tuntun_core/services/audit/privacy_receipts.py:174: in _require_audit_body_matches_claim
    raise PermissionError("privacy_audit_receipt_binding")
E   PermissionError: privacy_audit_receipt_binding
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ============================
FAILED tests/unit/audit/test_privacy_receipts.py::test_privacy_audit_adapter_replays_after_effect_flags_advance
1 failed, 1 warning in 0.47s
```

The wished-for row API and retention action were then exercised before their
production implementations.

Command:

```text
.venv/bin/pytest tests/unit/audit/test_privacy_receipts.py::test_privacy_audit_adapter_appends_once_and_returns_effect_receipt tests/unit/audit/test_privacy_receipts.py::test_privacy_audit_row_api_writes_immutable_v2_request_record tests/integration/test_usage_view.py::test_audit_retention_preserves_privacy_request_record_without_private_payload -q --tb=short
```

Exact RED result:

```text
.FF                                                                      [100%]
=================================== FAILURES ===================================
________ test_privacy_audit_row_api_writes_immutable_v2_request_record _________
tests/unit/audit/test_privacy_receipts.py:236: in test_privacy_audit_row_api_writes_immutable_v2_request_record
    receipt = await adapter.append_privacy_once(
                    ^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   AttributeError: 'PrivacyAuditReceiptAdapter' object has no attribute 'append_privacy_once'. Did you mean: 'append_privacy_audit'?
_ test_audit_retention_preserves_privacy_request_record_without_private_payload _
tests/integration/test_usage_view.py:890: in test_audit_retention_preserves_privacy_request_record_without_private_payload
    assert view.status == "available"
E   AssertionError: assert 'degraded' == 'available'
E     
E     - available
E     + degraded
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ============================
FAILED tests/unit/audit/test_privacy_receipts.py::test_privacy_audit_row_api_writes_immutable_v2_request_record
FAILED tests/integration/test_usage_view.py::test_audit_retention_preserves_privacy_request_record_without_private_payload
2 failed, 1 passed, 1 warning in 0.63s
```

The new unit coverage uses real private SQLCipher and `AsyncAuditLedger`. It covers
the exact job/key boundary before I/O, v2 content and excluded mutable fields,
high-generation creation/replay, immutable-field denial, changed clock/lease/effect
metadata, independently seeded v1 snapshots for all four Boolean combinations,
forward-only legacy progress, reverse progress, substituted UUIDs, malformed
flag/ID pairs, corrupt markers, foreign markers, missing receipt rows and corrupt
ledger bodies.

## Fresh GREEN verification

Required Task 1 test command:

```text
.venv/bin/pytest tests/unit/audit/test_privacy_receipts.py tests/integration/test_usage_view.py -q --tb=short
```

Exact result:

```text
........................................................................ [ 91%]
.......                                                                  [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
79 passed, 1 warning in 10.01s
```

Root-owned genuine worker/repository integration, run without editing its file:

```text
.venv/bin/pytest tests/integration/privacy/test_post_response_audit_replay.py -q --tb=short
```

Exact result:

```text
....                                                                     [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
4 passed, 1 warning in 3.14s
```

Ruff check:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/services/audit/privacy_receipts.py apps/core/src/tuntun_core/services/audit/retention_view.py tests/unit/audit/test_privacy_receipts.py tests/integration/test_usage_view.py
All checks passed!
```

Ruff format check:

```text
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/audit/privacy_receipts.py apps/core/src/tuntun_core/services/audit/retention_view.py tests/unit/audit/test_privacy_receipts.py tests/integration/test_usage_view.py
4 files already formatted
```

Strict source mypy:

```text
.venv/bin/mypy --strict apps/core/src/tuntun_core/services/audit/privacy_receipts.py apps/core/src/tuntun_core/services/audit/retention_view.py
pyproject.toml: note: unused section(s): module = ['LocalAuthentication', 'Quartz', 'Security']
Success: no issues found in 2 source files
```

The LangGraph warning and mypy unused-section note are inherited dependency/project
configuration output. They were reported and not suppressed.

## Preservation and current hashes

The baseline manifest contains 366 prior dirty paths. A byte-for-byte SHA-256
comparison of every record after the implementation reported:

```text
baseline_records=366 mismatches=0
```

Current SHA-256 values of all four owned files:

```text
09bae273e4ee7ddb118b7d07fb71c33bf6e438396c53bd94e0d7f47d3d4831c2  apps/core/src/tuntun_core/services/audit/privacy_receipts.py
bb9f4f4a86d912f262952c77842a8c0be44267b3b8c156aeab15316d1d474215  apps/core/src/tuntun_core/services/audit/retention_view.py
fc7d630ee68c23be17848b8353da452bb99f045324db3530fa2b8f5b29a34a0f  tests/unit/audit/test_privacy_receipts.py
a0f1b6813a234df61f3344a5785ed7a63d56b9d5f6b7f334aa69ec06ddc0f7d2  tests/integration/test_usage_view.py
```

No Git write, commit, stage, install, download, network/listener, browser, SSH/VPN,
hardware/provider, installed-database, Keychain or credential operation was performed.

## Self-review

- Exact boundary checks occur before the UoW factory call.
- Compatibility delegates with the derived audit key and performs no lease/job mutation.
- The v2 commitment includes every specified immutable fact, including `created_at`,
  and excludes state, attempts, lease/fence times, effect flags/IDs, audit progress,
  completion and errors.
- Replay keeps the persisted receipt timestamp, compares complete canonical drafts,
  and retains the marker-to-ledger receipt-column checks.
- Legacy code is narrowly named and retains the original v1 schema, purpose, action
  and payload field set. Candidate count is bounded to one, two or four.
- A current false effect cannot admit a historical true effect; a current true effect
  admits only false/none or its exact current UUID. Malformed pairs fail closed.
- Generations outside the v1 safe domain skip legacy reconstruction while remaining
  supported by v2 decimal text.
- The retention change is an exact allowlist addition and does not broaden action
  projection or expose private payload data.
- No worker, budget, container, enablement or global validator file was changed.

## Limitations and remaining scope

The original v1 contract did not contain `created_at`, so legacy verification cannot
retroactively bind that timestamp; all fields that v1 did contain remain exact. A
missing marker cannot be reconstructed from an unbound ledger row; genuine writes
avoid that state because marker and ledger append share one transaction. Legacy v1
cannot represent generations outside RFC 8785's safe-integer domain and is therefore
intentionally skipped for those jobs.

This prerequisite does not establish real transport drain/quiescence, all-open budget
reconciliation, global recovery, production enablement, response-path persistence or
installed commissioning. Synthetic integration ports prove orchestration/replay only;
they are not evidence of physical stop or production budget completion. Full Phase 1
remains active as recorded in the design and privacy-quiescence owner trace.

The four owned files are frozen for review after the hashes above.

## Test-only review follow-up

The approved bounded follow-up added an independently seeded v1 immutable-fact
mutation matrix. It covers activation receipt ID, safe authority generation,
activation source, activation turn ID, receipt state, local-close fact, edge fact,
missing acknowledgements and recovery state. Every mismatch rejects with
`privacy_audit_receipt_binding`, and each case asserts that the exact original
receipt ID/body remains unchanged with one ledger row. A positive test changes only
`created_at` and proves replay returns the original receipt, documenting the original
v1 contract limitation rather than retroactively broadening it. No production or
retention file changed in this follow-up.

Fresh unit command:

```text
.venv/bin/pytest tests/unit/audit/test_privacy_receipts.py -q --tb=short
```

Exact output:

```text
............................................                             [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
44 passed, 1 warning in 9.31s
```

Fresh Ruff check:

```text
.venv/bin/ruff check tests/unit/audit/test_privacy_receipts.py
All checks passed!
```

Fresh Ruff format check:

```text
.venv/bin/ruff format --check tests/unit/audit/test_privacy_receipts.py
1 file already formatted
```

Post-follow-up hashes (these supersede the earlier unit-test hash; both source hashes
and the unchanged retention test hash are identical to the prior freeze):

```text
09bae273e4ee7ddb118b7d07fb71c33bf6e438396c53bd94e0d7f47d3d4831c2  apps/core/src/tuntun_core/services/audit/privacy_receipts.py
bb9f4f4a86d912f262952c77842a8c0be44267b3b8c156aeab15316d1d474215  apps/core/src/tuntun_core/services/audit/retention_view.py
2f6c791cf6239736604ef9816df74c67efb26eda3daff471914b4031df4c9b84  tests/unit/audit/test_privacy_receipts.py
a0f1b6813a234df61f3344a5785ed7a63d56b9d5f6b7f334aa69ec06ddc0f7d2  tests/integration/test_usage_view.py
```

The owned unit test and report are frozen after this follow-up; no Git write was
performed.
