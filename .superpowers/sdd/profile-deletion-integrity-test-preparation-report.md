# Profile deletion integrity boundary test preparation

Date: 2026-09-23

## Frozen source

- Test source: `tests/unit/data_lifecycle/test_profile_deletion_source_integrity.py`
- SHA-256: `60181cebf9e0e997cdbabf9718fdbae268e0ee0f80bff3bf8ed92a464d7b02f6`
- The test source is frozen at handoff. Any edit requires a new hash and an explicit ownership transfer.

## Test inventory

The file contains eight test functions representing thirteen parameterized cases:

1. Required constructor keyword: omitting `source_integrity` is rejected.
2. Constructor shape: an object with a missing or noncallable method is rejected (three cases).
3. Constructor positive control: a correctly shaped asynchronous fake is accepted.
4. Startup pending reconciliation: each accepted integrity reason propagates unchanged and leaves the exact target job pending before downstream effects (four cases).
5. Authenticated pending replay: genuine `ProfileDeletionCommand`, `AuthContext`, commitment, and existing binding verifier patterns cross the guard without re-destruction.
6. Positive pending startup control: the ordered log proves guard, session replay, action-result cleanup, backup deletion, WAL checkpoint, archive creation/adoption of one deterministic archive identity, and completion with exact IDs.
7. Fresh authorized deletion: session clearing and destruction precede the pending transition and guard; failed integrity remains pending, and authenticated retry rechecks integrity without a second destruction before completing.
8. Suspended guard: explicit `asyncio.Event` coordination races guard entry against early reconciliation completion with a bounded diagnostic timeout, proves all downstream effects remain absent until release without sleeps, propagates early task failure, and releases/drains both owned tasks in `finally`.

The deterministic integrity fakes represent only the service port result. They are not evidence of SQL ownership resolution, orphan detection, destruction completeness, provider accounting, or archive contents.

## Source-only status

- Created only the owned test source and this report.
- No production source was changed.
- No Python import, pytest collection/execution, static analysis, SQL, Node, network, provider, device, credential, installed-state, or Git operation was performed.
- No RED, GREEN, passing-test, acceptance, destruction, archive, or release claim is made.
- The later runtime owner must first add the required constructor support and distinguish those constructor failures from the intended ordering assertions, then perform the real TDD cycle and full affected verification.

## Interface questions

No unresolved interface question remains inside this bounded service contract. The accepted keyword, callable name, pending reasons, public entry points, and ordering are explicit. Historical SQL ownership/orphan repair and archive/destruction proof remain outside this slice and require their separately authorized tests.
