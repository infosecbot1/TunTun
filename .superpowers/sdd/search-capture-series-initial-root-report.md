# Initial SearchCaptureSeries ROOT report

Initial two-file capability checkpoint only, not full series/receipt activation.
Appended separate API to tests/fixtures/search_subject_capture.py; original552-line prefix unchanged (1967d519e3debb8a412ae5c59e55142ca0bfcb80ecccad491eb5eb7e6db9ec45).
New tests/integration/search/test_search_capture_series_fixture.py tests five actual capture/finish cycles sharing exact roots and sixth rejection before allocation/admission.

RED0bcd42/session34333:1failed,missing API. GREEN10ff29/session38529:1passed before formatting. Final lint7bfcb4 and formatchecka9b3e5 PASS. Final postformat compatibility75701e/session2889:104passed1dependencywarning107.38s, includes this test.
Frozen manifests/review patch: search-capture-series-initial-source.sha256 and search-capture-series-initial-review.patch.
Independent spec/quality PASS for INITIAL scope only: search-capture-series-initial-independent-review.md, fully read by ROOT.
Raw initial runs: search-capture-series-initial-terminal.json; final compatibility: search-shared-series-compat-terminal.json.

Unqualified: wrong/copied/finished turns and predecessor ordering; original/setup failures; task creation/timeout/cancellation/late completion sticky custody; dead real child owner/weak permit; complete retained-before-entry receipt plumbing and source-linked fault; eight real receipt cases. Do not activate receipt callers or equate manager finish with durable cleanup.
Approved custody correction search-capture-series-custody-correction.md remains unimplemented.
Ordering test author now owns only new test_search_capture_series_ordering.py and its report, no helper edits or runtime.
