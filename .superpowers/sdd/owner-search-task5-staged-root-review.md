# Task5 staged unit-test patch — root source review

2026-09-22. Reviewed complete299-line patcha05519a5 and report2af1942e,
source-only. Actual frontend inputs remain unchanged. No Node/test/DOM execution.

## Important fixture/oracle corrections before promotion

1. The repeated-label identity test changes the search query from first to second
   and expects the old button nodes to survive. App's effect at app.tsx559–590
   clears data and changes state to loading for every new query (line571), while
   SearchResults replaces the list with a status paragraph (1150–1164). Thus the
   old list unmounts even with the correct result_id keys; DOM-node preservation
   across that boundary is not the stated product contract. Replace this with a
   faithful bounded witness that rejects colliding repeated-label keys without
   requiring data retention through loading, e.g. a scoped duplicate-key console
   error observation plus exact two-result rendering. Do not change production
   loading behavior to satisfy this draft. Keep unrelated errors visible.

2. Pending/empty tests use screen.getByRole("status"), but App always renders a
   connection-status paragraph with that role at app.tsx850, in addition to the
   search status. The query is guaranteed ambiguous once search is loading/empty.
   Scope the assertion to the searchbox's aria-controls target, verify its role,
   then assert exact pending/empty copy. Do not remove the connection status or
   broadly select the first matching status.

Other inspected oracles: the literal24-row route/locale matrix matches all twelve
current labels; poisoned route labels and exact mixed-script record-label checks
are concrete. This is not a complete independent acceptance or runtime verdict.
Author must correct the two issues in artifact-only scope and update report/hashes.
