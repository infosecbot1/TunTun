# Task 1 independent review contract

This is a task-scoped source review, not whole-branch or Phase 1 acceptance.
Read the skill's task-reviewer-prompt.md, then these task artifacts:

- `.superpowers/sdd/installation-ownership-task-1-brief.md`
- `.superpowers/sdd/installation-ownership-task-1-report.md`
- `.superpowers/sdd/installation-ownership-task-1-review.diff`

Review the beforeimage-relative diff once. HEAD is unchanged f779ee813929fdcf142d4adc681d2704c83f3a09;
there are no commits for this task. The dirty worktree contains extensive earlier
work, so a HEAD diff is not the task diff. New files compare to /dev/null; changed
files compare to preserved pre-dispatch copies. Scope includes the ROOT historical
owner_action_sessions test supplement in the brief.

Binding constraints copied from the adopted plan:

- “Only the verified, consumed fresh-install operation may prepare positive installation genesis.”
- “Generic migrations, CLI path arguments, missing databases, latest lifecycle records and row counts cannot authorize genesis.”
- “Acquisition order is installation process-shared lock before SQL writer/exclusive admission, consistently across CLI and async service processes.”
- “No native prompt, external signer operation or network I/O belongs inside the SQL writer.”
- “Unknown commits wait for original terminal release, then reconcile the exact original request; timeout/exception is not rollback evidence.”
- “No Git writes/installs/downloads/network/listeners/browser/native execution/installed DB/Keychain/credentials/clock/settings/robot/VPN.”
- Files are immutable. The first positive intent wins. `closed.json` is never removed, overwritten or weakened; every later operation can only observe its permanent denial. A malformed or unsafe named `closed.json` also denies eligibility, but cannot satisfy a successful durable-fence acknowledgement.
- SQL states are `unavailable`, `eligible`, `closed_enrolled`, `closed_restore`, and `closed_failed`. Migration creates one `unavailable` row. No runtime count or missing row can promote it. All closed states are terminal.
- `close_ownership_in_tx` remains strict: missing schema raises, including `closed_restore` calls. The restore-only qualified legacy wrapper belongs to Task 3 and cannot weaken the canonical credential writer.

Evaluate spec compliance and quality independently. Do not trust the report's
claims or rationale. Read changed source separately only if a needed function is
truncated in a hunk, and note that. Inspect outside code only for a named concrete
risk, with one focused check per risk. No codebase-wide audit.

You are SOURCE-ONLY: no Python/Node/tests/linters/application imports/runtime,
Git writes, production edits, or installs. The implementer and ROOT own runtime.
Recommend any focused missing reproduction instead of executing it.

Return spec verdict, strengths, Critical/Important/Minor findings with file:line,
and quality verdict (Approved or Needs fixes). Flag plan-mandated defects rather
than silently accepting them. Mark cross-task evidence that cannot be established
from this foundation diff as Cannot verify, with exact follow-up. Write the review
to `.superpowers/sdd/installation-ownership-task-1-review.md` via apply_patch; that
is your only allowed edit. Return a concise verdict and artifact path.
