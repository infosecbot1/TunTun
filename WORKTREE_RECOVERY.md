# Worktree preservation checkpoint — 2026-09-25

This is a work-in-progress backup requested by the owner to free local disk space.
It is not a finished Phase 1 release, a merge approval, or evidence that the whole
test suite passes. Repair work stopped to create this checkpoint.

## Restore

Clone `https://github.com/infosecbot1/TunTun.git` and check out
`feat/live-cloud-production-composition`. Recreate Python/Node environments from
the checked-in project manifests and lockfiles. Do not copy installed credentials
or household databases into Git.

## Resume

Start with `.superpowers/sdd/progress.md`,
`.superpowers/sdd/owner-lockout-task4-current-boundary.md`, and
`.superpowers/sdd/recovery-handoff-at-space-checkpoint.md` (a copy of the outer
workspace handoff). Historical absolute paths and temporary paths in evidence
need to be mapped to the new checkout; hashes and commands remain historical.

Latest previously completed selected native regression: 9 passed; this was not
rerun for the backup. Phase 1 and physical home play readiness remain incomplete.
The missing-action-table singleton repair is NOT applied. Its revised proposal
and exact review are saved under `.superpowers/sdd/approval-final-boundaries-`
`missing-action-table-*`. The whole-exercise model passed 41 synthetic cases;
independent model review, source application, static checks, and native checks
are still pending. Current scratch sources are preserved at
`.superpowers/sdd/recovery-scratch/missing-table/`; their old absolute scratch
paths must be adjusted before reuse. See `approval-missing-action-table-plan.md`.
The five prior source-extracted concurrency models are also preserved in
`.superpowers/sdd/recovery-scratch/views/`.

The new positive composition inventory is
`.superpowers/sdd/approval-identity-positive-composition-inventory.md`.
No source edits followed the last selected native regression.

## Scope and limits

The backup includes current tracked changes, new non-ignored project files, and
explicitly staged `.superpowers/sdd` design/review/evidence/source records.
It excludes Python bytecode, dependency environments, ordinary ignored caches,
installed runtime data/credentials, and arbitrary files in `/private/tmp`.
Those excluded runtime items are not recoverable from this Git commit.
Other worktrees and local-only branches are NOT backed up by this branch push.
Do not delete the entire parent repository on the assumption that they are.
The configured GitHub destination is public. Remote publication requires the
owner's explicit informed confirmation; a local commit alone is not a remote backup.

Git write/push is explicitly authorized for this preservation checkpoint despite
older plan notes prohibiting Git writes during repair. No deletion is authorized
or performed by this checkpoint. No VPN, robot, provider, or installed system
actions were performed. Outstanding major design/readiness approvals remain open.
