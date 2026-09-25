# Previous-release rollback — ROOT acceptance

Accepted source/offline on 2026-09-24, exact three-file uncommitted increment.
No full Phase 1, installed release, or home-playtest readiness claim.

ROOT read the complete plan, final report/raw worker evidence, current changed
functions/tests, and task-specific beforeimage diff. Frozen hashes match worker
085aa5 and ROOT fbac65. Independent Astra review is spec-compliant and approved;
no blocking findings. Its installed-readiness caveat remains outside this gate.

Fresh ROOT verification:

- Ownership/rollback selection: 35 passed, 41 deselected, inherited warning,
  15.48s; session30570 exit0, 4c948f.
- Core lifecycle selection: 7 passed, 86 deselected, inherited warning,
  3.09s; exit0, b7c18e.
- Ruff3 b09e17 and format3 28e4e3 passed.
- Explicit strict mypy1: session93054 exit0, 148578; inherited unused
  LocalAuthentication configuration note.

42 selected cases total, not full deployment/project suites. Raw commands/results
are previous-release-root-terminal.json; exact hashes previous-release-final.sha256.
All ROOT and worker handles terminal. Minor warning/configuration noise remains
tracked in the independent review for final whole-branch triage, not suppressed.

Accepted: permanent parent rollback fence before link/child effects; exact previous
release's packaged database head and parent-owned SQL closure before admission;
durable child success before fallible validity checks; historical success prevents
replay while latest status reflects current gates; True→False→True resume does not
repeat acknowledged effects. Missing verifier fails within cleanup-preserving gate.
Existing install helpers/intents/global recovery status semantics unchanged.

The child-success/pre-journal-crash window still has no operation-bound durable
receipt. This task adds no exactly-once claim, receipt protocol, or refusal policy.
Full fresh-Mac producer/startup reconciliation and later Phase 1 gates remain.
All external/installed/native-auth/credential/clock/settings/device/VPN, dependency,
and Git-write holds remain intact. ROOT owns runtime with no live jobs.
