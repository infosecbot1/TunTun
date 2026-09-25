# Identity absence review v2 — accepted

Reviewer: /root/identity_absence_review. Spec Compliant / Task Quality Approved.
No Critical or Important findings. All three previous Important findings resolved.

- Actual consumed `_REGISTERED_INTENTS`, all four partition positive controls and
  inclusion checks, and actual `no_match` are covered at test lines83–110.
- Guest receipt and consent-draft schemas have distinct positive controls at
  lines113–138.
- Symmetric slash/hyphen/underscore/dot normalization, candidate and reencounter
  exclusion are at lines44–62; eight helper regressions are at lines65–80.
- Composed routes including non-OpenAPI registration, generated OpenAPI, complete
  route contract and authenticated capabilities are still inspected at lines151–181.
- Real head-migrated SQLCipher, encrypted engine, full sqlite_master and known-table
  controls remain at lines184–204.

Cannot verify (explicitly outside this test-only subtask): full active-face
coordinator, physical capture integration, release certification, or contents of
the intentionally unavailable feature manifest.

Minor: existing LangChain pending-deprecation warning remains tracked separately.
No new warning was introduced or suppressed.

Controller fresh final-source evidence:

```text
.venv/bin/python -m pytest tests/security/test_identity_negative_reachability.py tests/unit/config/test_settings.py tests/unit/policy/test_risk_matrix.py tests/contract/test_owner_api_contract.py -q --tb=short
145 passed, 1 warning in 1.23s; exit0.
.venv/bin/ruff check tests/security/test_identity_negative_reachability.py
All checks passed; exit0.
.venv/bin/ruff format --check tests/security/test_identity_negative_reachability.py
1 file already formatted; exit0.
.venv/bin/python -m compileall -q tests/security/test_identity_negative_reachability.py
No output; exit0.
```

Accepted scope is only the available-surface test contract. No production behavior,
activation, schema, public surface, staging or commit changed. Full Task4 and the
whole user goal remain unfinished.
