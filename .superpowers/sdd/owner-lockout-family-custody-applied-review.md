# Applied installation mutation custody review

2026-09-25. Independent source-only review. Read the complete applied
`services/transactions/installation_mutation_scope.py`, the changed
`services/auth/owner_lockout_ports.py` protocol region, and all 238 lines of the
initial `tests/integration/storage/test_installation_mutation_scope.py`.
Inspected only the fixture/observer helper paths needed to establish the new
test oracles. No Python/imports, runtime/native checks, Git, or network used.

## Assessment

No blocking source or initial-test-oracle issue found. A read-only extraction
and `diff` confirmed that the complete new scope module is byte-for-byte equal
to the code block in the reviewed custody delta. The protocol properties and
read-only borrow port match that delta. The lifecycle assessment in
`owner-lockout-family-custody-proposal-review.md` therefore applies unchanged.

The initial tests contain two lifecycle parameter cases and one genuine
phase-5 borrowing case. Their assertions support the claimed initial coverage;
they do not claim to complete the pending fault-boundary work, family guards,
or production builder integration. This source review does not establish that
ROOT's currently running tests or mypy checks passed.

## Initial oracle review

- The lifecycle observer captures the currently installed factory `__call__`
  and forwards every call to it. That preserves the fixture's existing genuine
  allocation observer, which in turn delegates to the real raw factory. The
  test never replaces `case.factory` with a callable wrapper or creates a second
  original around the scope.
- Every patched lifecycle method delegates to its captured real operation:
  lease enter, factory allocation, bind, async entry, close, and lease exit.
  The wrappers add observations/assertions only. They do not manufacture
  transaction outcomes, physical release flags, lease state, or native handles.
- Pre-entry binding is asserted at the actual delegation boundary, not merely
  inferred from a final event list. At lines 69–79 the original has no outcome
  before real bind; after bind, the lease's `_original` is that exact object.
  At lines 81–93 the exact binding, event prefix, and owner task are checked
  before awaiting the saved real `AsyncUnitOfWork.__aenter__`. The real entry
  result must be the same original with an active transaction outcome.
- Close observation asserts the original/task/positive-lease identities and
  absence of active mutation/custody before real close. It checks positive
  terminal release and completed transaction exit after close while the
  positive lease remains registered. Only then may real lease exit remove the
  positive registration. The final event sequence enforces that ordering.
- Commit versus rollback is genuine: the commit parameter calls the original's
  actual `commit`, whereas the rollback parameter performs no explicit terminal
  action in the body. `_released` subsequently requires the original's observed
  state to be respectively `committed` or `rolled_back`, with `exit_complete`
  and `terminal_release_complete`. The commit case also checks that custody
  borrowing is denied immediately after commit.
- The no-authorization-on-entry oracle patches installed-context resolution,
  both lease scope-authentication methods, and the current qualification reader
  to raise if called. The scope can still enter, lend its live lease, read a
  snapshot, and terminate. Source inspection confirms that scope entry itself
  contains none of these authorization reads. The fixture snapshot before and
  after proves no persisted mutation by this ownership-only exercise.
- The phase-5 test uses the existing `_prepared_login` and `_prove` producer
  paths. Those helpers delegate to the actual replacement/login/verifier/
  qualification operations; the new test neither inserts qualification nor
  rewrites authenticated receipt/scope fields. Within the new scope it borrows
  the exact bound lease, reconstructs current scope, and reads the current
  qualification on the same original. Equality to the genuine producer's
  receipt, `offline_fixture` provenance, absent setup request, active outcome,
  one recorded original, and completed rollback are asserted explicitly.
- `require_owner_observation` adds real native-release evidence: it checks
  original release, path-guard and reservation release, SQLAlchemy connection
  closure, and absence of the native registry entry. These are real object
  observations, not release flags assigned by the new test.

No additional matrix is requested by this review. The separately assigned
boundary work remains the appropriate place for activation/reset/allocation/
close faults and pending-registry retention/removal checks. Full family writer
authorization and installed builder wiring remain outstanding beyond this slice.
