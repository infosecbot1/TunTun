# Exact production subject read: accepted offline

2026-09-24. Accepted only for the bounded intermediate task in
docs/superpowers/plans/2026-09-24-search-exact-subject-read-first.md.
Full Phase 1 remains active and unfinished. Connected acceptance remains HELD
at its previous seven passed/one failed deletion checkpoint.

## Verified change

The actual production `_subject_authority` reader now rejects noncanonical stored
authority types and any exact target profile.delete job, irrespective of its
state or expiration timestamp. Guest/non-search behavior, scope/class checks and
read-only transaction behavior are preserved. Only the existing method and one
new integration-test module changed; outside-method bytes were verified unchanged.

ROOT reviewed the complete final task-only diff5b906f, worker report14f4ef,
verbatim runtime objects from the worker terminal artifact, and independent
reviewdc3c4e. The reviewer did not author this patch: spec compliant, task quality
Approved, no Critical/Important findings. Existing LangChain warning and unused
LocalAuthentication mypy section are retained nonblocking observations, not
suppressed or represented as pristine output.

## Fresh final verification

- ROOT selected final formatted-code tests: 27 passed, one inherited warning;
  start65f61f, session2638, terminal140625. Exact selection contains the complete
  new module and four existing compatibility nodes from the plan.
- ROOT Ruff exact two paths: pass07fcd7.
- ROOT formatting exact two paths: pass753004, terminal2135df/session23204.
- ROOT strict production-path mypy: passb24390, session57515; existing unused
  configuration note retained.
- Final exact hashes and outside-method hash matcha6a355, before/after matching
  efc6ec/56a4a8. Full ROOT argument/result objects are saved in
  search-exact-subject-read-root-terminal.json.
- Worker behavioral RED190c1b is genuine: nine DID NOT RAISE failures, no setup
  errors, before the method replacement. GREEN11+8+8 and final statics were read;
  ROOT's fresh run additionally covers the final formatted test text.

All runtime handles are terminal. Temporary synthetic SQL fixtures completed
their scoped cleanup; no installed/user database was opened or removed. ROOT
owns ALL idle runtime. No Git, dependency, provider/network, native authentication,
installed credential/settings, robot or VPN operation occurred.

## Boundaries and next required work

This read transaction still ends before status admission. It does not fix
persona(A)/search(B), a start/delete race, durable pre-route attribution,
quiescence, restart authority or final deletion cleanup. No broader readiness
or delivery-time claim follows from 27 targeted checks.

Next source planner owns the full shared-context/atomic-start task. ROOT's
integration map records the actual separated composition points and preparation
cleanup gap before the existing decision-start flag. A single actual bridge-owned
private capture slot may preserve existing prepare/decide signatures, provided
original-context identity, producer-only one-shot binding, mandatory shared
production composition and exact original-transaction checks are enforced.

Owner-lockout planning continues independently; its incomplete internal SQL
adapter/fixture plan is not accepted or implemented by this checkpoint.
