# Task3 addition — canonical action row scalar handoff

Root verified the reproduced failure and independently reviewed both alternatives;
read owner-memory-action-handoff-design-check.md and the normative design addendum.
This is part of Task3, not a new product scope or separate authentication service.
Own only the two added paths action_repositories.py and its existing
tests/integration/actions/test_action_repository.py, plus original Task3 paths.
All other files, especially async_unit_of_work/repository_facade, remain read-only.

- [ ] Add a focused repository regression using the registered
  SqlActionProposalRepository and a real AsyncUnitOfWork. Repeatedly lock persisted
  valid rows at least130 times in one transaction; compare complete returned
  PersistedActionProposal values, expected same-transaction changes and no DML
  during reads. Restore Task3's canonical call to the original uow:

  ```python
  staged = await action_proposals.reload_validated_in_uow(
      cast(ActionProposalUnitOfWork, uow), action_id
  )
  ```

  Remove the diagnostic _ScalarActionProposalRepository/_ActionReloadUnitOfWork
  from owner_memory_snapshots.py. Before the repository correction, capture the
  specific captured-source-retention RED from the repository or authentic pending
  regression, not an import/fixture failure. Existing Task3 diagnostic already
  proves129 real encrypted stale actions before a qualifier; preserve its evidence.

- [ ] Move bounded strict pack/unpack beside existing _proposal_from_row, retaining
  the reviewed tagged JSON representation and1,000,000-byte maximum. Have only
  SqlActionProposalRepository.lock return bytes-or-None from its run_sync callback:

  ```python
  packed = await self._uow.run_sync(lambda tx: _pack_action_proposal_row(tx, proposal_id))
  if packed is None:
      raise KeyError(proposal_id)
  return _proposal_from_row(_unpack_action_proposal_row(packed))
  ```

  Preserve exact UUID input validation and SQL binding; all intermediate rows/maps
  stay in the worker. Codec validates exact types, unique string keys, closed tags,
  base64 and payload bounds. No pickle/object reconstruction or policy change.
  Do not change find_scope_locked, other repositories, registration, retention,
  allowlists, scope authentication, or transaction lifecycle.

- [ ] Add codec tests for exact null/text/int/bytes-like round trips and rejection
  of bool, unexpected objects, duplicate keys, unknown tags, invalid base64,
  malformed/truncated/empty/oversized payloads. Keep existing missing-ID error,
  malformed stored integer/UUID/blob/text rejection and full row round-trip tests.
  Assert actual registered repository identity in the long pending test; no shim.
  Distinguish repository structural fixtures from Task3's real authenticated
  encrypted-action fixtures; only the latter proves envelope/provenance checks.

- [ ] Finish both pending-source keyset scans in batches of128. Retain all exact
  subject/version and future-boundary semantics,65th qualifier failure, no cap or
  partial result. Confirm the authentic129-stale test finds its eventual qualifier,
  and a future-proposal run exceeds one memory-proposal batch without truncation.

- [ ] Run focused RED/GREEN while editing, then one full Task3 covering gate:

  ```text
  .venv/bin/pytest tests/integration/storage/test_owner_memory_snapshots.py tests/integration/storage/test_async_transactions.py tests/integration/actions/test_action_repository.py tests/security/test_action_proposal_boundary.py -q
  ```

  Run Ruff check/format on all four owned source/test paths and strict mypy on both
  production modules. Append exact commands/output, architecture correction,
  discarded experiment, regression evidence and four frozen hashes to the Task3
  report. Independent Task3 review must cover the added canonical source boundary.

No Git writes/install/download/network/live systems. Keep all prior dirty changes.
No full reader/runtime or home acceptance claim from this source task.
