# Lifecycle owner refinement — source-only bounded task

Read first: requirements for a concrete internal design, not implementation.
Work in the existing live-cloud-production-composition worktree. Root and the
workflow-start writer coordinate ownership; the writer alone runs Python/SQL.

## Scope

Resolve the open identity/batch/removed-candidate mechanics in sections 3, 4
and 7 of search-status-route-lifecycle-preparation-report.md. That report is
proposed, not adopted. Read it completely; read actual status_writes.py and the
relevant operation_handoff.py, route_authorization.py, repository code. Read
private-bridge-execution-contract sections 2–6 and 8, repository-blueprint
sections 4, 6 and 10, plus their cited root adjudications when necessary.

Give precise private types, issuer authority, task/original affinity, bounded
retained state, bind/claim/candidate/ack signatures, and cleanup ownership
transfer for ordinary current-new and legacy removal, including multiple exact
routes within one consent original. Compare a per-original batch versus
per-target owner handling and recommend the smallest design compatible with
existing constraints. Do not create a new global registry, alternate bridge,
second cleanup task/lease, fake current/start/ack, public ID-only issuer, or
optional writer. Explain how the same worker facet resolves a legacy attempt
with no active current slot without accepting copied public DTOs as authority.

Cover rollback, unknown, commit lost delivery, partial entry, later direct close
versus replacement, no-target genuine close, and all-or-nothing batch acknowledgment
after full original exit. A deleted legacy projection has no successor revision.
Current removal advances the exact retained current revision once and cannot
refresh a stale producer token. Preserve immediate close/drain before entry.

No auth-policy invention: identify which narrow outer preflight result you
consume; the separate auth-source investigation owns that proposal. Do not
invent Gate B/no_web/terminal/completion/restart source decisions. Identify any
actual irreconcilable design conflict instead of hiding it with scaffolding.

## Output and holds

Write only .superpowers/sdd/search-status-lifecycle-owner-refinement-report.md
using apply_patch. No production/test edits, import, collection, Python/SQL,
statics, Git writes, installed access, network, credentials, robot, VPN, process
discovery or cleanup. Source reads only. No child agent. Do not claim implemented
or verified behavior. Report proposed APIs, actual source anchors, targeted
test requirements and unresolved choices; concise summary to root on completion.
