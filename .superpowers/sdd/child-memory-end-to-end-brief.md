# Root integration proof — actual ceremony to protected recall

Own only tests/integration/memory/test_child_memory_end_to_end.py after the Task3
fixture and Task2 public query become stable. This is cross-task verification, not
an additional approval/consent engine or a replacement for either task's suite.

Reuse Task3's real fixture/setup/prepare/passkey-verification helpers once they
exist. For both K2 and N1, stage a real production claim, issue the authenticated
opaque handle, prepare the exact guardian decision, perform the ephemeral P256
WebAuthn assertion and execute the real prepared mutation. No memory-approval
grant or prepared-success row may be seeded in this positive path. Verify that
the production canonical query, with the same current guardian/owner as actor,
returns the exact approved record/content from the actual ceremony.

Then advance the fixture clock and replace the exact child's current memory
consent through the real ConsentService. Its credential prerequisite may remain
the explicit isolated boundary used by the fixture; do not replace the verifier
or hand-sign record approval. Run the same production query while observing SQL
only during the query. Assert no returned records and no SELECT of content_json.
The old immutable record/version authority must remain stored; no read-time
deletion or silent rebind to the newer receipt is allowed.

Use actual MemoryQuery/MemoryReadContext, not a fake provider or query port. This
proves the real ceremony-to-canonical-query handoff, not identified provider recall
or physical/home operation. Public provider recall remains unfinished separately.

Root may add this cross-component test after implementations, using their existing
RED/GREEN evidence; if it reveals a new behavior defect, preserve the failing test
and dispatch a bounded fix before re-review. No production edits during component
freeze without coordination. Private SQL/in-process/ephemeral authenticator only,
no Git writes/install/listener/network/installed systems. Record exact run and
coverage limits in final root verification.
