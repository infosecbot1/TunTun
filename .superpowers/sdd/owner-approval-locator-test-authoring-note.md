# Task4B locator compatibility — test-authoring hold note

Status: TESTS AUTHORED, NOT EXECUTED OR IMPORTED. Production remains unchanged and
no behavioral RED is claimed yet. The shared Task2C graph was still changing, so
the brief's execution hold was observed.

Created only
`tests/integration/storage/test_owner_approval_locator_compatibility.py` plus this
note. The module reuses the frozen real `_owner_memory_runtime`, accepted token
cipher, private synthetic SQLCipher fixture, real authority/consent/staging and
actual owner mutation builder. It specifies:

- pending memory-token approve/reject preparation and legacy issued-handle
  compatibility;
- exact token identity/generation/key/namespace/target/history binding;
- wrong-target rejection before profile, guardian or private proposal-body load,
  with a positive control that reaches all three stages;
- terminal/expired source, captured-authority loss, real consent revocation,
  guardian change, session revocation, non-guardian owner and other-adult denial;
- real legacy insertion versus zero legacy-locator SQL/issue calls on stateless
  resolution, plus malformed-prefix no-fallback behavior; and
- deterministic expiry crossing during an actual awaited profile load, requiring
  the post-load fresh-clock fence.

No source, existing test, schema, Git, dependency, network, live service, real
database, provider, robot or credential operation was performed. No test command,
collection, import, Ruff or mypy was run because all would import the held shared
graph. Expected first behavioral RED after root release is the valid new token
being routed through the frozen legacy digest lookup.

One interface fact is called out for root adjudication: current
`memory_proposals` has `proposal_version = 1` as a database CHECK and
`ApprovalRequestKey` also admits only exact version 1. The test therefore covers
loss/replacement of the captured authority row rather than inventing a legitimate
version-2 source transition or bypassing schema/token validation. The accepted
token unit suite separately authenticates and rejects a version-2 payload. If a
different privileged replacement fixture is required, it must be specified before
RED execution.
