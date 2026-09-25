# Direct storage restore — ROOT acceptance

Accepted source/offline only on 2026-09-24. Exact five-path delta is uncommitted.
No previous-release, fresh-Mac, startup, installed or Phase 1 readiness claim.

ROOT read the complete brief/corrections, source audit, final report/raw worker
outputs, current production/new test bodies and exact beforeimage delta. All five
current hashes match the worker manifest (6fb446). Independent source review:
spec compliant, code quality approved, no actionable finding.

Fresh ROOT evidence:

- Direct8 + native/probe3 + managed-default4 + diagnostic3: 18 passed, one inherited
  warning, 5.55s; session63969 terminal exit0, d13604.
- Legacy file mechanics: 11 passed, 3 unrelated nodes deselected, one inherited
  warning, 0.50s; session71130 terminal exit0, c5d3e5. No help subprocess run.
- Ruff check5 passed a7a638; format5 passed 44ad68.
- Explicit strict mypy3 passed 843cd5, with inherited unused LocalAuthentication
  config note; session71773 terminal exit0.

The total is 29 selected passing cases across two commands, not a whole-project
test result. Actual raw commands/outputs are in direct-restore-root-terminal.json;
exact five-file hashes are in direct-restore-final.sha256. Worker behavioral RED
and same-node GREEN are preserved in its task-terminal.json.

Accepted behavior: permanent fence before direct file publication; real source and
staging probes use the issued worker-owned native scope; a pending exact native
suppresses destructive pathname cleanup; successful return requires committed
owned SQL closure and local factory/engine cleanup before lease retirement.
Shared managed callers remain unchanged. Accepted capture/prebind/quarantine and
nonthrowing diagnostic guards are preserved. Tests clean only fixture resources on
the original creator worker/task and do not add reset authority.

Previous-release rollback plan and preparatory runtime audit are ready, not yet
implemented. Its no-replay guarantee is limited to journal-acknowledged restores;
the child-success/pre-journal-crash receipt/policy decision is explicitly separate.
All standing external/installed/native-auth/credentials/clock/settings/device/VPN,
install/dependency and Git-write holds remain. All ROOT runtime handles terminal.
