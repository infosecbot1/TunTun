# Event-storage cancellation implementation plan

Goal: migrate original two kind cases preserving real insert, notification, actual cancel/native drain, operation-owned rollback and exact target-empty/unrelated-byte oracles. Existing tracked worker, owner_original and settlement capabilities only.

ROOT fully read accepted exact revision2 design67ae20, independent reviewf5d038, modelproposalbc1b65 and modelreview9dcd7df2. Both earlier error-retention findings resolved locally; user small-design autonomy applies, no shared lifecycle expansion.

- [x] Deterministic actual-controller model:16 cases PASS, ff3d58 exit0. Boundary model only, not native/real outer cancellation evidence. Initial scratch extraction error was fixed without changing model code.
- [x] Apply only one exact definition to frozen0fe5a111 cancellation-before.py.
- [x] AST exact design, unchanged real setup/pause/operation rollback and final two assertions; original matrix and all other nodes unchanged; Ruff/format.
- [x] Independent applied SPEC/QUALITY review.
- [x] Bounded real native cancellation2+controls3 gate, then fullmodule149+3controls152. No source edits or simultaneous Python/static/native while native live.
- [x] Save full results/final99pins/audit/update checkpoints. No whole-project or hardware completion claim.

ROOT-only source/Python/static/native; agents shell/JS reads and Markdown only. Existing linked worktree; native alone180s/512MiB/no bytecode/cache/private scratch. Preserve original10s budgets, one settle, at mostone done-only gather, diagnostic identity/retention. No authority/factory/cleanup task/retry/sharedsupport/Git/install/installedDB/credential/VPN/network/robot changes.

Closure: final module149+3controls152 passed78f98a/session51125 exit0,87.72s; all planned narrower selections are covered by that full gate, not asserted as separate runs. Independent complete execution/99-pin auditb9912c52 ACCEPT, ROOT fully read11a546. Goal remains ACTIVE/incomplete beyond this module.
