# Shared closing repair ROOT report

Scope: only the three budget closing cases described in search-shared-closing-capture-repair-plan.md. Actual sticky cleanup failure is contained in exact normally-exiting child processes; no production/helper safety semantics relaxed.

Evidence:
- Original three selectors RED: dab8db/session88077, exit1,3failed+3teardownerrors,2.23s. The stored raw has an explicitly labelled terminal summary for this one result, not a fabricated full transcript.
- Targeted repaired9: eea1b1/session73602,exit0,9passed,11.54s.
- Ruff a7a40e PASS; formatted source hashes are in search-shared-closing-capture-source.sha256.
- Independent spec/quality review PASS: search-shared-closing-capture-independent-review.md, fully read by ROOT.
- Final postformat compatibility batch75701e/session2889,exit0:104passed,1 existing dependency warning,107.38s. Exact8module command and output: search-shared-series-compat-terminal.json. Includes complete budget module, shared child cases, workflow child faults, standalone/existing-adult capture and first series test.
- Broader attempted gate a77d8a/session24529:129passed then1failure+1teardownerror in route read-exit closing. It did NOT pass the later route/start selections. This is separately tracked in search-route-closing-capture-repair-plan.md.

Accepted: bounded three-case budget repair plus stated compatibility coverage. NOT full shared caller suite, full series activation, Phase1 or home play readiness.
Source paths: tests/integration/search/test_search_status_budget_writes.py; tests/fixtures/search_shared_closing_capture_probe.py; tests/integration/search/test_search_shared_closing_capture_faults.py.
Raw: search-shared-closing-capture-terminal.json and search-shared-series-compat-terminal.json.
Standing Git/dependency/installed/network/robot/VPN holds remain.
