# Required family qualification guard implementation plan

2026-09-25. ROOT-only Python and runtime; agents provide Markdown proposals/reviews. Existing linked worktree and all runtime/native safety constraints retained. User already authorizes this adopted internal behavior, no new major design choice.

Goal: implement the mandatory writer-facing qualification port and real borrow-only guard, composing current custody, current-scope discovery, and current authenticated qualification in the exact same original. This slice does not claim writer/builder adoption.

Design/source: complete owner-lockout-family-guard-delta.md, ROOT read dc2411; independent proposal review38c3f0 finds no blocker. Preserve caller supplied now, trusted clock monotonic checks and complete trusted composition provenance. No new qualification expiry; existing action/consent final freshness belongs in later writers.

- [x] ROOT read complete initial genuine test module; apply before production; run missing-guard RED using accepted fixture.
- [x] Apply required protocol and complete real guard; run initial positive/read-only and phase4 denial checks.
- [x] Apply finite custody/time/current-evidence denials without fake allow or alternate native handles; independent source/oracle review.
- [x] Strict mypy, Ruff/format and affected regressions under 180sec/512MiB/max2 process-group constraints, unique scratch, no bytecode/cache.
- [x] Record exact verified boundary, source pins and next required two-writer/composition/fresh-grant work. No installed/VPN/robot/exposure operation.
