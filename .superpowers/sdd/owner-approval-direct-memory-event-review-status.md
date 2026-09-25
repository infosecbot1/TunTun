# Direct full integration — controller review status supplement

2026-09-22. This supplements, not replaces, the author report while companion
gates run. Author reports six files frozen; root snapshot5f83a6 produced the packet:
owner-approval-direct-memory-event-review.diff
SHA256 34fc3fc61f31caa4eb4902dc1d2de3a89823b8091006a34fb9c647b0aac45887.

Current author-confirmed terminal results (full report append requested):

- Connected2 genuine RED77315/a8af8a: nonexistent persisted grant accepted; valid
  consumed grant approved but signed event absent. Two failures, 1 warning,1.60s.
- Connected2 GREEN35691/0360d6: two pass, 1 warning,1.31s.
- Expiry integrity RED7875/8ab9d8: all3missing/bad-MAC/existing-closure cases
  incorrectly committed expiry. GREENd598f3: three pass after approved existing
  Event-port initial request read, no frozen API extension.
- Focused full direct + existing memory gate53215/556b6b:100pass,2warnings,52.76s.
  Full warning text/disposition still requested from author; do not assume pristine.
- Remaining pure/companion/static results pending. Root consuming gate not run.

Review code against the complete implementation brief including ROOT INTEGRITY
CORRECTION and current full-source release note. The old author-only/pure-only
sections in the report are historical, not current scope or final test evidence.
Author may append complete live/terminal/static details while review is in progress.
Do not rerun tests/import/SQL. If code changes become necessary, root will provide
a fresh bounded packet and covering results; no silent packet advancement.

No direct full acceptance, installed/home qualification or Phase1 completion follows
from these partial gate results. Root needs the actual final report, clean review,
fresh consuming checks and exact preservation before accepting this increment.
