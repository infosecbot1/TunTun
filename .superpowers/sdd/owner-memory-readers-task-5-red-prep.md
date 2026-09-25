# Owner memory readers Task5 — independent real route RED preparation

This is an early substep of task5, not completed composition. Read task-5-brief.md
under the owner-memory-readers prefix and the full authoritative design. Task1
authority and Task2 tokens run independently; do not edit their files or import
unfinished APIs. Existing production memory ports still return unavailable.

Own only new tests/integration/storage/test_owner_memory_read_runtime.py and
.superpowers/sdd/owner-memory-readers-task-5-report.md for this preparation. Do NOT
change production composition, the existing owner read runtime test, or unit
composition test yet. They belong to the later task5 stage after reader API.

Build the real in-process positive acceptance test first, using existing read-only
_owner_memory_runtime/_prepare/_verify from test_owner_memory_mutations.py and the
actual owner ASGI/P256 login/loopback proof pattern in test_owner_read_runtime.py.
Writer-approved child data must come through real ephemeral P256 preparation and
execution, not seeded signed authority/grant or successful reader mocks. Obtain a
handle from actual authenticated list route, then same-session detail, preserving
full expected reviewed content and opaque metadata-only list semantics.

Observe real memory/proposal body SQL for list (zero), and keep login/writer setup
writes separate from read-phase rollback/no-DML checks. Keep harnesses local and
focused; existing fixtures read-only. No listener/browser/service subprocess.

Demonstrate intended RED at the memory route returning owner_read_unavailable
where successful metadata is required, after proving authentication, session and
writer setup succeed. Setup/import/authentication failures do not count as RED.
Run only this new focused file while iterating; the required full covering suite
will be run after task5 implementation. Ruff/format, self-review and freeze hash.

Stop after reporting PREPARED_RED to root with exact command/output and ownership;
do not modify production to make it pass yet. Root will reuse this task owner when
Task4 public interface is ready, and full task5 scope/tests remain required.
Report limitations, test boundaries and any integration assumption explicitly.
No Git writes/install/network/live systems; existing .venv/bin only.
