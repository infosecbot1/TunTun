# Owner Search Task 1 staged RED — independent source review

2026-09-22. Reviewer `/root/owner_search_staged_red_review` was given only the
bounded staged draft, controlling brief, source fixtures and contract references.
No execution or file mutation was permitted. Draft remains outside tests/apps at
`owner-search-task1-staged-test.py`, SHA256
`7d49b84ba6d3cf3cf29f65f6a856ce5c4c1d3689722b1bd431518e604d3e8cfa`.

Verdict: no Critical/Important/Minor findings in the requested fixture/API/RED
validity scope. This is NOT a runtime RED, task acceptance or implementation release.

Reviewer confirmed:

- Draft81–171 follows the actual production composition/passkey login fixture in
  `tests/integration/test_owner_overview_http.py:99–180`, including shared factory,
  boundary, auth service and approval-key identity.
- Draft47–72 signs and sends the same query-bearing URL and updates the response
  nonce, matching `api/owner_auth.py:338–373` and `services/auth/dpop.py:63–98`.
- Draft200–215 asserts the expected200/Home response under the fixed search DTO.
- Current `bootstrap/owner_read_views.py:177–198` still binds search to unavailable;
  `api/owner_reads.py:503–545` converts that registered reader failure to truthful
  `503 owner_read_unavailable`.
- Function-scoped async fixture matches factory loop ownership, and cleanup tries
  lease release and factory close independently.

Root subsequently read the complete215-line draft and actual current unavailable
binding/HTTP failure mapping (34df02). No actual test file was created, no source
binding changed, and no test/import/collection was executed. Promotion still
requires current approval increment acceptance, a fresh baseline, and a real
connected behavioral503-to-200 RED before implementation.
