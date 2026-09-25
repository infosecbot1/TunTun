# C2 author command ownership recovery

The author reported a combined test call whose outer functions invocation said
Script completed but whose nested exec exit code was undefined. The author had
not retained/printed its session_id, waited quietly and then ran focused tests.
That quiet interval was NOT terminal evidence. Root stopped further test starts
pending exact command recovery; no acceptance relies on that assumption.

Root located the existing execution journal belonging to the exact resident
agent `/root/owner_privacy_ui_implementation`, not an OS process inventory:

`/Users/smishra9/.codex/sessions/2026/09/21/rollout-2026-09-21T17-11-04-01a0c33b-b1da-7401-95ae-1c1d0251eb79.jsonl`

Fresh root read0bad07 found the actual CommandExecution completion record:

- ID `exec-880df7a5-4c83-414c-9de2-9c90a69fb583`
- Original process/session ID `63281`
- `item_completed`, `2026-09-21T15:20:03.232Z`
- status `completed`, exit_code `0`
- Exact command: `.venv/bin/pytest --noconftest tests/unit/actions/test_approval_evidence.py tests/unit/api/test_owner_approval_history_snapshot.py tests/unit/api/test_owner_approval_history_verifier.py -q --tb=short`
- Final output: `424 passed in 27.35s`.

Root then addressed that exact recovered handle with write_stdin. It returned
`Unknown process id 63281`, confirming the handle is no longer live. The journal
also contains terminal completed records for earlier combined92824 (421pass) and
later focused82159 (38pass) /17837 (39pass). No OS process discovery, signal,
termination, guessed handle, network or new test was used in recovery.

The author is released to run the final current-byte gates, preserving/printing
every complete exec response before processing output. The recovered424 run is
not the final gate: source/test edits followed it. It does not establish source
acceptance, SQL integration, installed readiness or Phase1 completion.
