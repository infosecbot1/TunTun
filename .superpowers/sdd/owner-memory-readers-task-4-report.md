# Owner memory readers Task 4 implementation and verification

Current status: **DONE — implementation frozen for independent acceptance.** The
required four-suite gate passed **243 tests**; Ruff, formatting and strict mypy pass.
Root Tasks 1–3 acceptance and FULL TASK4 PRODUCTION GO preceded implementation.
The completion section at the end is the current record. Historical PREPARED_RED
checkpoints below retain their original evidence; their production restrictions
have since been lifted by root. This is not a root or installed-runtime acceptance.

## Historical early preparation and initial missing-module RED

Owned new tests prepared:

- `tests/integration/storage/test_owner_memory_views.py`: reusable real owner/P256
  child-writer fixture, independent canonical setup proof, metadata-only list and
  exact detail fidelity, safe fields/no guessed counts, opaque legacy proof,
  safe metadata filters and strict time comparisons, equal-created-at keyset
  pages, inactive target hiding, no writes/session refresh and phase rollback
  assertions. Reader import is deferred to each test, so absent implementation
  cannot mask setup proof.
- `tests/integration/storage/test_owner_memory_read_races.py`: committed
  session/owner/subject/version/deletion changes after detail phase 1 or 2,
  final list reselection of a previously hidden target, and within-final-scan
  future NONE / currently nonmatching lifecycle expiry time boundaries.
  Hooks wrap real UoW exit and real canonical authorizations; none supplies a
  mocked successful authority/body or hand-signed child binding.

The fixture reuses read-only `_owner_memory_runtime`, `_prepare`, `_verify` and
actual owner mutation execution. SQL observers forbid content_json/wildcard
memory_records or memory_proposals body projections. As root clarified, an
authenticated action_proposals envelope read for an exact pending delete is a
distinct legitimate source and is not classified as memory body access.

Independent setup command:

```text
.venv/bin/pytest tests/integration/storage/test_owner_memory_views.py -q -k fixture
```

Result: **2 passed, 5 deselected, 1 warning in 2.38s**. Both K2/N1 fixtures prove
real current owner session equality, a P256-approved real child record, current
exact consent and owner generation, a successful canonical body with value brief,
one body SELECT, one rollback, no DML, and unchanged relevant tables after reads.

Initial intended RED command:

```text
.venv/bin/pytest tests/integration/storage/test_owner_memory_views.py -q -k 'not fixture' --maxfail=1
```

Result: **1 failed, 2 deselected, 1 warning in 1.12s**. Failure is at `_reader(h)`:
`ModuleNotFoundError: No module named 'tuntun_core.adapters.sqlcipher.owner_memory_views'`.
The prepared fixture already completed real approval successfully. This is the
missing production reader boundary, not a broken fixture or missing dependency.
The remaining reader/race scenarios cannot execute past that absent boundary;
no passing implementation claim is made.

After the priority Task 1 v2 corrections were frozen and its complete covering
gate passed, resumed this authorized test-only preparation and ran all prepared
tests:

```text
.venv/bin/pytest tests/integration/storage/test_owner_memory_views.py tests/integration/storage/test_owner_memory_read_races.py -q
```

Result: **18 failed, 2 passed, 1 warning in 28.50s**, exit code 1 as expected.
Both real fixture proofs passed. All 18 reader/race cases reached `_reader(h)`
and failed with the absent `owner_memory_views` module. This also proves setup for
the equal-time two-real-approval case and the synthetic ordinary adult temporal
rows. Assertions beyond the missing reader entry point remain intended RED
requirements until production implementation is authorized.

Quality at the pause checkpoint:

```text
.venv/bin/ruff check tests/integration/storage/test_owner_memory_views.py tests/integration/storage/test_owner_memory_read_races.py
.venv/bin/ruff format --check tests/integration/storage/test_owner_memory_views.py tests/integration/storage/test_owner_memory_read_races.py
```

Results: **All checks passed!** and **2 files already formatted**.
Only the existing LangChain pending deprecation appears in executed pytest runs.

Frozen SHA-256 at early checkpoint:

```text
38b65643f2daa4c7e9bc74d4f942850567a355e94b2e5df0bd6e7dcf99bad4ae  tests/integration/storage/test_owner_memory_views.py
b0602a8154f05cd403ac53dc4009590cbdfcc6de7eddf64b69ba0793dfa87d5e  tests/integration/storage/test_owner_memory_read_races.py
```

Outstanding at that historical checkpoint: all production reader code; complete six-durable-
kind/adult-working conversion fidelity, incompatible-content failures, all owner
audience cases, retained expiry, full exact pending-work/filter/paging matrix,
long denied runs/lookahead races, and the remaining consent/guardian/session/
record/pending/time races from the full Task 4 brief. The tests prepared here are
an initial bounded set, not a reduction of full Task 4 acceptance requirements.

No changes to shared helpers, Task 1–3 source/tests, Task 5 tests, Git state,
dependencies, network or live systems during this preparation.

## Historical expanded content and audience preparation after Task 1 acceptance

Status at this historical checkpoint was **PREPARED_RED**, not DONE/full Task 4. The following test-only
extension is now frozen for the Tasks 1–3 prerequisite gate. Production remains
absent and unauthorized; no Task 1 source or tests were reopened.

Extended `test_owner_memory_views.py` with three reusable synthetic runtimes:

- `_content_runtime`: eight real P256-approved child records (all six durable
  variants plus distinct policy False and integer 0), and one actual adult
  working record created through `SqlMemoryRepository`. Both K2 and N1 cases
  prove current canonical authority and exact body equality independently of the
  absent reader. Full maximum-length fields, all 32 ordered procedural steps,
  all 16 ordered episodic participants, eight ordered working intents, and
  opaque participant/profile references have exact expected DTO assertions.
- `_incompatible_runtime`: five real approved child bodies (empty semantic
  subject, control-bearing preference text, over-limit policy text, empty
  episodic summary, control-bearing relational note), plus two legitimate adult
  working records (duplicate intents, empty summary). Each canonical body is
  independently proven valid while its complete DTO projection is rejected by
  the existing strict `MemoryContentView` adapter. Reader tests require uniform
  unavailable after a body read, never opaque fallback, truncation, or dropping
  values; metadata-only lists remain eligible and opaque.
- `_audience_runtime`: three real writer-produced child records, followed by
  synthetic successor-owner/session setup with an ephemeral P256 credential.
  The original adult guardian and exact signed child authority/consent remain
  unchanged. Actual `require_current_in_uow` proves the new credential-bound
  generation-2 owner context. Both K2/N1 canonical proofs cover non-guardian
  private child OPAQUE/current, shared child BODY/current, child policy
  BODY/current, owner-self private BODY/unavailable, other-adult private
  OPAQUE/unavailable, and other-adult adults/all BODY/unavailable. Intended reader
  tests assert the same detail matrix, all-opaque list, no body reads for OPAQUE,
  exact rollback counts, no DML, and unchanged relevant tables.

Child drafts retain real provider-source receipts from the base fixture and are
staged through the production proposal service, then approved through real
prepare, WebAuthn verify, and mutation execution. No child binding is hand-signed
and no successful authority/body result is mocked. The extended fixture initially
hit the real WebAuthn ten-request/minute gate; it now advances only its injected
clock by 61 seconds between four two-request ceremonies, preserving the real rate
gate. The successor setup initially attempted to insert a second active owner
before demoting the first; the schema correctly rejected it. Reordering those two
fixture writes inside the same synthetic transaction respects the single-owner
constraint. Neither setup failure was counted as an intended reader RED.

Exact setup commands/results:

```text
.venv/bin/pytest tests/integration/storage/test_owner_memory_views.py -q -k fixture_proves_full_content
2 passed, 9 deselected, 1 warning in 19.22s

.venv/bin/pytest tests/integration/storage/test_owner_memory_views.py -q -k 'fixture_proves_full_content or fixture_proves_dto'
3 passed, 10 deselected, 1 warning in 29.29s

.venv/bin/pytest tests/integration/storage/test_owner_memory_views.py -q -k fixture_proves_current_successor --tb=short
2 passed, 15 deselected, 1 warning in 26.77s
```

One bounded intended RED command (no repeated broad absent-module runs):

```text
.venv/bin/pytest tests/integration/storage/test_owner_memory_views.py -q -k 'all_content_is_complete or incompatible_full_content or actual_non_guardian_owner' --maxfail=1 --tb=short
1 failed, 12 deselected, 1 warning in 18.74s
```

The all-kind K2 setup completed; `_reader(h)` then raised exactly
`ModuleNotFoundError: No module named 'tuntun_core.adapters.sqlcipher.owner_memory_views'`.
This is the intended missing-implementation boundary. Reader assertions remain
unexecuted beyond it; no passing reader claim is made.

Final quality commands/results:

```text
.venv/bin/ruff check tests/integration/storage/test_owner_memory_views.py tests/integration/storage/test_owner_memory_read_races.py
All checks passed!
.venv/bin/ruff format --check tests/integration/storage/test_owner_memory_views.py tests/integration/storage/test_owner_memory_read_races.py
2 files already formatted
```

Only the known LangChain pending deprecation appeared. No production typing run
is applicable to this test-only increment. Exact new frozen SHA-256:

```text
f0ede7b16e837e366fbead784c30d7a269285698c9b20a0ea1b875903858f88b  tests/integration/storage/test_owner_memory_views.py
b0602a8154f05cd403ac53dc4009590cbdfcc6de7eddf64b69ba0793dfa87d5e  tests/integration/storage/test_owner_memory_read_races.py
```

Self-review: this increment changes only the owned views test and this report;
the race file hash is unchanged. It preserves deferred import and independently
verifiable actual authority/body setup, distinguishes signed child writers from
ordinary adult repository creation, and never weakens body SQL observation.
Still outstanding after root gate: all production code and execution of intended
reader assertions, retained expiry/full hidden-target/corruption matrix, invalid
stored UUID/type/value rejection, complete pending/filter/long-scan/lookahead
coverage, complete temporal/authority/pending race matrix, and full Task 4
covering/typing/review gates. This prepared matrix does not reduce those gates.

## Historical expanded paging, filters, pending facts, and reselection preparation

Status at this historical checkpoint: **PREPARED_RED**, test-only checkpoint frozen. Root authorized this
bounded subset while Task 3's narrow correction/review runs; production remains
unauthorized and absent. All earlier content/audience cases are preserved.

New owned-test coverage:

- Bulk fixture creates 265 real ordinary adult records through the repository,
  using a synthetic creation clock one day before the current read clock. All
  share a creation timestamp and deterministically ordered UUIDs. The first 129
  have future updated-at and canonical NONE; the next 129 are active and fail
  the expired-state filter; three expired-at-equality rows qualify; four final
  future-updated NONE rows form a denied tail. Independent canonical proof
  traverses exact 128/128/9 candidate batches, checks all 265 decisions, and
  observes zero body queries or DML. Intended list tests require complete first
  page and last page, cursor boundary exactly at the last returned eligible row,
  null final cursor despite the denied tail, and no token minting for NONE,
  nonmatching rows, or eligible lookahead.
- A 19-case projected filter matrix covers empty tuples, OR within fields/AND
  across kind/state/sensitivity/consent, all five stored sensitivities mapped to
  three bands, current-unavailable adult consent, active/expired-at-equality,
  strict creation and expiry inequalities, null-expiry exclusion, valid empty
  review/suspended filters, and unknown profiles. Additional tests bind cursors
  to the exact filter, including changed limit, states, and kinds.
- Real direct deletes use the read-only Task 3 helper's actual local source
  issuance, provenance attachment, parameter commitment, action staging, and
  authenticated reload. The fixture includes old-version and wrong-subject
  deletes that must not count. Independent proof confirms 64 exact deletes,
  pending erasure, exact five-minute transition, and rejection of the 65th.
  No memory/proposal body projection is allowed; authenticated action_proposals
  envelopes remain correctly distinct. Intended detail/list tests exercise
  counts 1/64/65, pending_delete state and active-filter exclusion, unavailable
  overflow even with a nonmatching active-state filter, and no read-side writes.
- New committed-change races cover the eligible lookahead's version, deletion,
  and pending state between selections; detail pending creation/count/erasure
  changes after phase 1 or 2; and list pending creation/count/erasure changes.
  Count changes retain pending_erasure=true (2→1), proving full safe facts rather
  than a visibility-only comparison is required. Proposal envelopes are actually
  staged before their lifecycle status is changed in the race transaction.

Exact independent setup evidence:

```text
.venv/bin/pytest tests/integration/storage/test_owner_memory_views.py -q -k 'fixture_proves_bulk or fixture_proves_authenticated_current' --tb=short
2 passed, 21 deselected, 1 warning in 35.06s
```

Bounded intended RED, with no broad absent-module rerun:

```text
.venv/bin/pytest tests/integration/storage/test_owner_memory_views.py -q -k pending_delete_exact_counts --maxfail=1 --tb=short
1 failed, 24 deselected, 1 warning in 7.00s
```

The actual P256 child approval and authenticated pending fixture completed;
`_reader(h)` raised the expected absent owner_memory_views module. Remaining new
reader/race assertions beyond that boundary are prepared requirements, not
executed passing evidence. Only the known LangChain warning appeared.

Quality after the final test edit:

```text
.venv/bin/ruff check tests/integration/storage/test_owner_memory_views.py tests/integration/storage/test_owner_memory_read_races.py
All checks passed!
.venv/bin/ruff format --check tests/integration/storage/test_owner_memory_views.py tests/integration/storage/test_owner_memory_read_races.py
2 files already formatted
```

Frozen test hashes:

```text
73ccf20e3294fe2f498415822e4265619247b6413b058c3da249f7490524224e  tests/integration/storage/test_owner_memory_views.py
a0a4b05add78d95e3fa6735b30526e71ebebed4c1ec15dd08aadea9d412bfb70  tests/integration/storage/test_owner_memory_read_races.py
```

Self-review: only these two owned test files and this report changed. Shared
Task 3 helpers are read-only, canonical authority/body results are never mocked,
and child claims are never hand-signed. Bulk NONE is a real temporal canonical
denial, not an SQL prefilter exclusion. Ordinary adult repository creation is
kept distinct from actual P256-approved child creation. Two full selections
must restart from the original cursor and compare eligible lookahead as well as
returned rows; no arbitrary scan cap can satisfy the bulk fixture.

Remaining full Task 4 gates are unchanged: production implementation; strict
scalar UUID/time reconstruction outside run_sync; pending reads only following
BODY/OPAQUE; all NONE/nonmatching next_change_at consumption; complete current
and malformed context/filter checks; retained expiry and complete hidden-target/
corruption cases; invalid stored UUID/type/value rejection; exact receipt,
guardian, subject class/generation changes without visibility change; final
detail session/time checks; idle/absolute expiry; signed metadata corruption;
remaining pending expiry/future activation/temporal races; complete covering,
strict production typing, independent review, and root acceptance. The prepared
tests do not substitute for those requirements or authorize production work.

## Completion after resuming the interrupted implementation

Root explicitly authorized completion of the existing implementation and preservation
of Tasks 1–3. The resumed worker inspected current source/tests and the authoritative
design/Global Constraints before acting. It did not restart the implementation,
claim the interrupted unrecorded broad run passed, or change the public interface
already consumed by Task 5. Production source required no changes during this
completion pass. The inherited missing-module RED evidence above remains historical;
new tests in this pass verify already implemented behavior, not newly written code.

Implementation verified by source review:

- Exact constructor/context/principal/filter reconstruction, bounded positive
  generations, configured household/loopback-only authority, UTC clock/session
  bounds and normalized aware filter instants. Every phase calls the injected
  actual session authority; the returned context and post-await clock are checked.
- Detail captures exact canonical metadata/complete decision/pending facts, opens
  BODY in a second authorized transaction, converts the closed content variant,
  and compares the final snapshot in a fresh third transaction. OPAQUE uses two
  phases and never reads a body. Full decision comparison excludes only checked_at.
- List performs two complete selections from the original cursor boundary, scans
  128-row batches through denied/nonmatching prefixes to true eligible lookahead,
  retains at most one candidate batch plus limit+1 safe snapshots, compares every
  returned/lookahead fingerprint, and mints handles only for final returned rows.
- Captured consent, metadata, lifecycle and pending temporal boundaries guard
  both selections and final detail, including NONE/filtered rows. Conversion,
  integrity, overflow, hidden/stale handles and interruption all fail uniformly;
  no partial page, body fallback, private query access or second consent authority.
- Full explicit Working/Episodic/Semantic/Preference/Procedural/Relational/Policy
  conversion preserves order and strict values. Related UUIDs become bound opaque
  references; no label lookup, content trimming/coercion or raw-model wire dump.
  Lifecycle/pending precedence and unavailable summary/storage/count fields follow
  the design exactly. Every successful phase rolls back; failure UoWs also close
  with rollback and no session refresh.

Current coverage includes real P256-approved K2/N1 child bodies for all six durable
variants, policy string/bool/int distinction, maximum ordered text/steps/participants,
adult working, owner self/other adult/guardian/non-guardian matrix, blocked legacy,
retained 180-day expiry under a fresh actual session, incompatible bodies, malformed
stored UUID/types, no body SELECT on opaque/list/hidden paths, complete filters and
timezone-equivalent cursor use, equal-time and >128-row scanning, exact 1/64/65
pending counts, eligible lookahead and exact final-page cursor semantics.

Race coverage includes session revoke/version/idle/absolute expiry; actual owner
handover and owner generation changes; subject deactivate/revoke/generation;
guardian/generation and child-to-adult changes; receipt replacement/revocation;
future authenticated receipt activation and expiry; exact row version/deletion and
signed corruption; pending creation/count/erasure/expiry/future activation;
future metadata creation/update; and expiry of previously nonmatching state rows.
These cover detail phase 1→2/2→3/final await, list first→second selection, and final
scan. OPAQUE→OPAQUE exact authority changes are proven with the real canonical
service. K2↔N1 with unchanged current authority remains accepted compatibility.

The completion pass added list variants to the committed authority/row races,
actual owner handover, future updated-at eligibility, explicit rollback counts,
actual consent revocation and future granted-receipt activation. Existing immutable
child proof remains writer-produced. The future-receipt case reuses the read-only
Task 1 authenticated receipt fixture to change receipt timestamps; it does not
hand-sign child authority or fake a successful query/body.

The first complete covering run exposed only fixture defects: revocation had omitted
active=0; advancing creation alone violated updated_at>=created_at; immutable signed
authority corruption was blocked by its trigger; malformed UUID/time damage was
blocked by schema checks; the cross-household ApprovedMemory fixture had no source
receipt ID; and a future revoked receipt was incorrectly expected to remain current.
Those setup defects were corrected. Private damaged-storage tests explicitly remove
the immutable-update trigger for that isolated database or temporarily disable CHECK
constraints around the single deliberate corruption (restoring them immediately).
Ordinary fixture writes retain schema enforcement. These setup failures are not
counted as production RED or hidden by weaker assertions.

Actual commands/results during the completion pass (overlapping test counts):

```text
.venv/bin/pytest tests/integration/storage/test_owner_memory_views.py tests/integration/storage/test_owner_memory_read_races.py tests/integration/storage/test_owner_memory_snapshots.py tests/integration/memory/test_owner_memory_projection.py -q --tb=short
Initial run: 13 failed, 213 passed, 1 warning in 404.87s; all failures classified above.
Final frozen run (exec session 98309, exit 0): 243 passed, 1 warning in 1559.89s (0:25:59).

.venv/bin/pytest tests/integration/storage/test_owner_memory_views.py tests/integration/storage/test_owner_memory_read_races.py -q -k 'subject_revoked or signed_corruption or scalar_metadata or corrupt_child_evidence or hidden_child_cases or owner_handover' --tb=short
20 passed, 1 failed, 158 deselected in 39.15s; remaining failure was the then-unfixed future-created fixture.

.venv/bin/pytest tests/integration/storage/test_owner_memory_views.py tests/integration/storage/test_owner_memory_read_races.py -q -k 'future_created or cross_household_profile or owner_handover or exact_consent_time_boundary' --tb=short
9 passed, 170 deselected, 1 warning in 16.06s.

.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_views.py tests/integration/storage/test_owner_memory_views.py tests/integration/storage/test_owner_memory_read_races.py
All checks passed!
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_views.py tests/integration/storage/test_owner_memory_views.py tests/integration/storage/test_owner_memory_read_races.py
3 files already formatted.
.venv/bin/mypy apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_views.py
Success: no issues found in 1 source file.
```

Known tooling messages: pytest emits the existing LangChainPendingDeprecationWarning
about future allowed_objects defaults; mypy notes the existing unused LocalAuthentication
configuration section. Neither warning is suppressed or fixed in unrelated files.

Frozen implementation/test SHA-256 for the final gate:

```text
d0a388131005f330b2faaed1d8afe34f9295c5b529b3f8313e7ba5629f75a42b  apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_views.py
fe18ba228af537b0a492e7321c0af6c230fcbae0b3e0cc3306f13b72917e2ba5  tests/integration/storage/test_owner_memory_views.py
d0f602e350f167ee5f0fac4719864ecddae2ddbe9adfe7038f8285d38d1cec05  tests/integration/storage/test_owner_memory_read_races.py
```

Only the owned two tests and this report changed during the resumed completion.
Tasks 1–3, shared helper files, Task 5 and root checkpoints were not edited. No Git
writes, installs/downloads, listeners, browser/network/VPN/robot/provider activity,
installed databases or Keychain access occurred. The two exact scans and conservative
time-boundary retries are the accepted performance/consistency tradeoff. This task
does not claim independent review, root acceptance, route/home/installed acceptance,
historical inactive administration, approval discovery or full Phase 1 completion.
