# Four inherited local-grant compatibility selectors: runtime custody audit

2026-09-24. Source-only inspection. No Python, imports, tests, runtime, Git,
network or source edits. Only this report is authored. Inspected inherited
`tests/identity_support.py` SHA-256
`25188ec22ee00933bded5948a5e43dcdc91e073c6c75b38281b2325e86b30b97`.
The inspected local-auth test beforeimage is
`4e8786b87dcf29ca1c4cd27a3206a8243fdedfff73b5bef584b62e06a4720ae9`.
ROOT's concurrently staged private five-case helper is outside this audit.

## Recommendation

ROOT may run the **four unchanged inherited selectors** under the existing
180-second process-group wrapper, temporary-directory/no-installed-state bounds
and stop-on-timeout/unresolved-cleanup rule. No additional custody test or new
fixture gate is required for these four bodies. They are ordinary temporary
plain-SQLite compatibility tests, not qualified SQLCipher native-custody tests.
This is a source safety recommendation, not a claim that their assertions pass.

Exact selectors, all in `tests/integration/identity/test_local_authentication.py`:

- `test_local_passkey_grant_is_exact_expiring_and_single_use` (105).
- `test_consumed_grant_context_can_be_recovered_after_grant_expiry` (252).
- `test_local_auth_recovers_consumed_self_delete_context_after_exact_revocation` (554).
- `test_local_auth_self_delete_recovery_rejects_different_profile_delete` (639).

## Actual resource path

`tests/conftest.py` registers `tests.identity_support`. Its misleadingly named
`migrated_sqlcipher_engine` (3805) creates `tmp_path / "identity.sqlite3"` using
`sa.create_engine("sqlite+pysqlite:///...")`, applies FOUNDATION plus
0002/0003/0004/0014/0015/0016, and **returns** `AsyncEngineAdapter` without a
yield/finalizer. `AsyncEngineAdapter` merely exposes its real synchronous engine;
the four bodies use `.engine` directly. Its separate async connection adapter
is not their UoW implementation.

Each body seeds its own temporary rows under a real `engine.begin()` context,
constructs the real task1 accounting/identity `AsyncUnitOfWorkFactory` over that
same plain SQLite engine, uses the existing synthetic keys/secret and local
authentication service, and closes the factory in `finally`. Explicit UoWs use
actual `async with`, commits/rollbacks and same-task exit. The two self-delete
setups modify only their temporary subject rows under another `engine.begin()`.
The expiry test advances `FakeClock`; it does not change system time.

The factory implementation shuts down its executor after acquiring the writer
lock; active unresolved originals cannot be mistaken for a completed shutdown.
Its reused `UnitOfWork` attaches the actual SQLAlchemy wrapper, but a plain
pysqlite connection does not become a `QualifiedSQLCipherConnection` merely
because these classes reside in the sqlcipher package. No SQLCipher path guard,
native-capture qualification, ownership lease, Keychain or installed database is
created by these four paths. Standard SQLite still has real handles; this is not
a claim that there are no OS resources.

## Teardown and deletion distinction

The selected fixture has no `unlink`, recursive deletion or disposal finalizer.
The test module imports storage's `migrated_database`, whose separate finalizer
does unconditional DB/WAL/SHM cleanup, but none of these four selectors requests
that fixture and it is not autouse. Import alone does not enter it.

The inherited fixture does not dispose its SQLAlchemy engine/pool. Some ordinary
SQLite connections may consequently remain pooled until process exit. Bare
`finally: await factory.aclose()` can also replace an earlier exception if close
itself fails; it does not provide the new private helper's primary-preserving
diagnostics or exact-native release proof. These limitations are not a reason
to misclassify the fixture as qualified SQLCipher or invent a new fault matrix.
They also do not create an in-test deletion-under-held-original path.

The inspected installed pytest `tmpdir.py` defaults to retention policy `all`
with count 3; project pytest configuration does not override it. Its current-test
directory removal during fixture/session teardown is conditional on policy
`failed`, which the specified command does not request. Keep the existing command
configuration—no reused `--basetemp` or new aggressive retention override.
Do not manually delete temporary artifacts while the process is live/unresolved.
Normal process exit closes its remaining handles; timeout/interruption stays a
failed gate and ROOT must reconcile the existing process group before proceeding.
Those are the standing bounds, not a new execution mechanism.

## Existing schema prerequisite, separate from custody

Frozen main lines 320–329 already require the partial identity fixture to call
only `0026.upgrade_identity_retirement_columns()` after 0016, and its reverse
helper before downgrade. The inspected `identity_support.py` beforeimage has not
yet received that addition. ROOT must compose that already-approved dependency
when strict grant/proposal marker readers are present; otherwise a missing-column
failure would be a fixture-schema mismatch, not a local-auth compatibility
regression or unsafe native cleanup. Do not apply full 0026/search schema to this
partial fixture, alter the four bodies, or import the private five-case fixture
to manufacture compatibility coverage.

Use exactly the four-selector command already listed in the local-grant appendix
with the established wrapper and `-p no:cacheprovider`. No broad module run,
collection discovery, new tests or installed/native qualification is recommended.
