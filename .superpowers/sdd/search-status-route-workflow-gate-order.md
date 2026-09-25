# Route-to-workflow integration gate ordering

2026-09-23. Clarifies root adjudication2afd3d87 execution order only; no source
contract, authority or required verification is weakened.

Five real source-aware mypy errors require the already adopted shared production
graph/workflow wiring. That wiring cannot be hidden behind optional dependencies,
ignores, throwaway bridges or fake owner fixtures. Requiring final route acceptance
before permitting that exact integration would create a circular prerequisite.

The executable sequence is therefore:
1. Current route writer completes genuine behavioral/source/persistence gates,
   freezes exact sources/reports, and returns all runtime handles terminal.
2. Independent route spec/quality review and root proportional fresh behavioral
   verification establish the route source contract. Missing-composition static
   errors remain FAILED and explicit; this is not final route acceptance.
3. Root may then explicitly release increment A on those exact frozen inputs:
   actual one-process graph, required wiring and owned start/decision/read seams.
   No release occurs merely from this note.
4. Rerun the combined source-aware static and affected behavioral/caller gates
   after real wiring. Only then can the outstanding route integration gate be
   closed. Full workflow still requires B/C/D and all original acceptance gates.

This supersedes only wording in the preparation map that would require final
route acceptance before fixing its mandatory integration dependency. It does not
turn a failed check green or allow unresolved unrelated findings. Any Critical/
Important route source finding must still be corrected and independently reviewed
before A. All existing sole-runtime, file-ownership, Git/external/installed/
credential/robot/VPN/cleanup/major-policy holds persist.

