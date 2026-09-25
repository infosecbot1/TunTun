# Direct-memory pure stage — independent spec and quality review

### Spec Compliance

- ✅ **Spec compliant.** The writer validates the exact key and memory namespace,
  UUID scalars, exact decision value, exact aware zero-offset datetimes, and
  `grant_consumed_at <= reviewed_at` before its first evidence access
  (`apps/core/src/tuntun_core/services/memory/direct_approval_history.py:58-81`).
  It treats canonical legacy `None` as a no-op, revalidates the exact returned
  request, binds key/household, requires the direct actor to equal the request
  target, and enforces `created_at <= reviewed_at < expires_at`
  (`apps/core/src/tuntun_core/services/memory/direct_approval_history.py:82-92`).
  The emitted evidence has fixed cause `direct_memory_decision`, preserves the
  supplied grant facts, and fixes all four support IDs to `None`
  (`apps/core/src/tuntun_core/services/memory/direct_approval_history.py:94-111`).
- ✅ The tests are truthful for this isolated scope: they use the actual evidence
  signer/model while describing `_Storage` as only an interaction witness. The
  wrong returned key, household, and target cases exercise service-side checks;
  the scripted slot is used only to witness identical-versus-conflicting replay.
- ⚠️ **Cannot verify from this two-file diff:** authentic consumed-grant/current-
  authority validation; same-UoW orchestration across the authentication await;
  production constructor wiring; SQL persistence, transaction rollback,
  cancellation, and repository-enforced immutable replay; actual format-0/format-1
  storage classification; elapsed-expiry and terminal direct-retry behavior. These
  belong to the unreleased four-file source/SQL/integration stage and must not be
  inferred from these scripted pure tests.
- ⚠️ The author-reported RED/GREEN, Ruff, format, mypy, and hashes were not rerun,
  per the review instruction; root still owns the fresh acceptance gate.

### Strengths

- The port is narrow and synchronous, and the writer has one responsibility
  (`apps/core/src/tuntun_core/services/memory/direct_approval_history.py:19-44`).
- Validation is intentionally ordered ahead of the evidence read, while returned
  evidence is independently revalidated before commitment construction
  (`apps/core/src/tuntun_core/services/memory/direct_approval_history.py:58-92`).
- The chronology correctly allows consumption before request creation and at the
  review instant, without inventing a lower bound against request creation
  (`apps/core/src/tuntun_core/services/memory/direct_approval_history.py:74-75,91-92`).
- Focused related-source check for the named risk “manual `__post_init__` might not
  enforce the frozen request/key invariants”: the existing public key validator
  enforces literal namespace, exact UUID, and version 1
  (`apps/core/src/tuntun_core/services/actions/approval_evidence.py:98-102`), and
  the request validator enforces the memory-request shape and actor/target relation
  (`apps/core/src/tuntun_core/services/actions/approval_evidence.py:139-196`). The
  writer also validates the supplied key and requires returned-key equality, so
  this risk does not produce a finding.

### Issues

#### Critical (Must Fix)

- None.

#### Important (Should Fix)

- None.

#### Minor (Nice to Have)

- `.superpowers/sdd/owner-approval-direct-memory-event-report.md:84-85` — the
  reported strict-mypy run emitted an unused-configuration-section note. It is not
  a type failure and does not undermine this implementation, but the review rubric
  treats gate noise as a finding. Remove or correctly scope the stale
  `LocalAuthentication` mypy override when that configuration is next in an
  authorized edit set so the quality-gate output is pristine.

### Assessment

**Task quality: Approved**

**Reasoning:** The isolated pure writer implements the released semantic contract
cleanly and the tests cover the required value, time, identity, legacy, failure,
and scripted replay boundaries without overstating storage or authentication
proof. There are no blocking findings; the sole minor item is disclosed tooling
configuration noise outside this two-file implementation.
