# Installed loop task review gates

## Task 1

- v1: Needs fixes. Important: _fail discarded secondary cleanup failures. Inherited
  LangChain warning / unused mypy overrides recorded as nonblocking baseline noise.
- v2: Approved after bounded identity-deduplicated stage/type notes and regression.
- Root then reproduced independent partial Thread.start failure: target already running,
  caller settled _finished, later thread settlement raised InvalidStateError. Gate held.
- v3: Approved after retaining started-thread lifetime and draining/joining outside the
  lock. Three deterministic running/delayed-target cases and final49 unit tests pass.
- Current package installed-loop-task-1-v3-diff.md. No remaining Important/Critical issues.

## Task 2

- v1: Needs fixes. Important: nested secondary notes lost through repr-only aggregation;
  connection-close exception overwrote original transport failure.
- v2: Approved after shared nested-note attachment and first-error retention. Two new
  regressions; final30 integration plus3 approved existing tests pass.
- Current package installed-loop-task-2-v2-diff.md. No remaining findings.

## Cross-task resolution

Both reviewers deferred actual combined owner/runtime lifetime, state propagation,
status/startup ordering and finalization checks. Root's stable-source combined82-test
run and direct call-site/source inspection resolve those items; see
installed-loop-root-verification.md. Final integrated review is now Approved as below.

## Final integrated gate

- final-v1: Needs fixes. Reviewer reproduced admitted work returning200 after known
  lifespan failure and native bootstrap pending before ident falsely reported closed.
- One complete fix wave added current completion/emission authorization checks, owner
  and listener pending-thread coordination, and seven regression cases, preserving API.
- final-v2: Approved, no remaining Critical/Important/Minor findings. Reviewer checked
  all4 hashes, retained CPython3.12 source, emission linearization and blocked-I/O safety.
- Root final89 tests and all4 static/type checks passed; all191 previous dirty files
  remain unchanged. Scope excludes full project/owner transport/home hardware readiness.
