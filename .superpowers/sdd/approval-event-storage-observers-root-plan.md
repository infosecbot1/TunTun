# Event-storage observer implementation plan

Goal: migrate exactly two original observer definitions, three cases. Existing production/canonical/owner capability and actual custody engine; no new lifecycle policy.
ROOT fully read observer proposal9ef00e and independent acceptance081a13, source originals and accepted reads helper. Small design covered by user autonomy.

- [x] Source dependency applied at d56aab0b, static ac6f5b PASS.
- [x] Apply exact two proposal blocks only; preserve 12 assertions, one-call/thread/SQL-only oracles, real listener interval and remove-before-rollback order.
- [x] AST exact normalized originals/proposal; Ruff/format; independent applied review.
- [x] Integrate with reads and cancellation, run full149event+3controls152 once source and gates accepted; subsumes reads42 plan without redundant native batch.
- [x] Save results/pins and final review.

ROOT-only source/Python/static/native. Native alone180s/512MiB/no bytecode/cache/unique private scratch. No other source, authority, timeout, Git, installed DB, network, VPN, robot or dependency changes.

Closure: final module149+3controls152 passed78f98a/session51125 exit0,87.72s; all planned narrower selections are covered by that full gate, not asserted as separate runs. Independent complete execution/99-pin auditb9912c52 ACCEPT, ROOT fully read11a546. Goal remains ACTIVE/incomplete beyond this module.
