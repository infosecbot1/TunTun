# Owner Search Task4 independent source review

## Spec compliance

**Verdict: PASS for the Task4 source scope.** No missing, extra, or misunderstood Task4 behavior found. This is a bounded task gate, not a whole-branch or browser acceptance.

- Production constructs the catalog once, after existing type, identity, authority, and source-binding checks, and passes the shared household/factory/clock/keys/service plus that catalog to the concrete reader: `apps/core/src/tuntun_core/bootstrap/owner_read_views.py:56`, `:96`. Only the search port changes; status and audit retain unavailable bindings at `:209`.
- Exact constructor dependency identities, provider-default identity, single catalog construction, bound method identity, distinct provider/search readers, and the two unavailable ports are asserted in `tests/unit/api/test_owner_read_composition.py:598`, `:606`, `:609`, `:645`. Split authority and malformed provider defaults are rejected before search construction at `:747` and `:801`.
- The five requested local strict fixture migrations contain the specified payload and retain their other sources: `tests/unit/api/test_owner_read_composition.py:143`, `tests/integration/storage/test_owner_read_runtime.py:63`, `tests/integration/storage/test_owner_profile_results.py:68`, `tests/integration/storage/test_owner_profile_mutations.py:71`, `tests/integration/storage/test_owner_memory_mutations.py:95`. These are fixture data, not duplicated behavioral logic requiring consolidation. Runtime verifies the concrete search binding and healthy empty result with rollback at `tests/integration/storage/test_owner_read_runtime.py:455` and `:591`; the packet does not remove the FACE-consent or Overview oracles.
- The original connected node remains at `tests/integration/test_owner_search_http.py:217`. All eight required added test names are present at `:238`, `:304`, `:311`, `:360`, `:377`, `:403`, `:435`, and `:471`, including all nine specified invalid-query/body cases.
- The four-source response asserts exact route/profile/provider/backup rows, current-context backup-handle decoding, raw UUID exclusion, null descriptions, no device, and decomposed profile-label codepoints/UTF-8/response bytes at `tests/integration/test_owner_search_http.py:238`. The empty query is exactly the decoded `" \u3000 "` at `:304`. Capability registration remains true across an actual corrupt-source 503 at `:311`. Corruption returns exact generic no-store failure with no partial response at `:377`.
- Persisted revocation/authority rotation and clock expiry reject before the reader at `tests/integration/test_owner_search_http.py:403`. The late-revocation test preserves both real reader authorizations, asserts the same UoW and released factory ownership, mutates the persisted session, and invokes the original final auth method at `:435`. Separate web-search status remains unavailable at `:471`.

## Strengths

- The production change is a narrow composition change using the already accepted reader and catalog interface (`apps/core/src/tuntun_core/bootstrap/owner_read_views.py:96`), with no additional public reader calls or new container input.
- The HTTP tests use the real app, passkey authentication, request-specific signed DPoP body hashes, rotating nonces, actual SQL rows, and in-process transport (`tests/integration/test_owner_search_http.py:53`, `:139`, `:154`). Successful projection and negative cases exercise the connected production path; spies are limited to observing boundaries or forbidding calls.
- The late-context and Unicode assertions target integration failures that isolated reader tests would not establish (`tests/integration/test_owner_search_http.py:238`, `:435`).

## Issues

### Critical

None.

### Important

None.

### Minor

- **M1 — Existing tool-output noise remains visible.** `.superpowers/sdd/owner-search-task4-implementation-report.md:119` records an unused `LocalAuthentication` mypy configuration section, and `:121` records `LangChainPendingDeprecationWarning` from `langgraph/checkpoint/base/__init__.py:17` in all pytest runs. These are preserved dependency/configuration notices, not evidence of a Task4 regression, and the brief explicitly requires preserving warnings. Track their cleanup in the owning dependency/configuration work; do not suppress them or expand this patch. This is nonblocking.

## Concrete integration checks outside the packet

1. **Risk: composition could feed an incompatible reader/catalog contract or accidentally tie provider membership to health.** Checked `apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py:75` through its constructor and `apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py:19`. The reader accepts precisely the supplied dependencies, checks authority factory identity, and copies validated catalog observations. The builder strictly reconstructs defaults and derives OpenAI/optional-Qwen membership from configuration alone. No Task2/Task3 changes requested or made.
2. **Risk: the late-revocation test could intercept the wrong boundary, or reader failures could bypass the generic HTTP error mapping.** Checked `apps/core/src/tuntun_core/api/routes/owner_reads.py:351`, `apps/core/src/tuntun_core/api/owner_reads.py:216`, `:503`, `:541`, `apps/core/src/tuntun_core/api/owner_auth.py:376`, and the concrete reader's authorization/return sequence at `apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py:151`. The route calls the observed port through the exact filtered-read wrapper; that wrapper maps reader exceptions to generic no-store 503 and invokes real session revalidation after the reader returns. Reader authorizations occur on either side of the SQL snapshot before rollback/exit. Final session rejection maps to 401. This supports the test's intended fence; it does not reopen the reader's full earlier acceptance gate.
3. **Risk: added fixture fields might fail the reused helper contracts or normalize the label before the HTTP assertion.** Checked only `tests/integration/storage/test_owner_metadata_views.py:94` and `tests/integration/storage/test_owner_backup_views.py:155`. Their required attributes match the expanded Runtime, the profile helper seals the supplied plaintext label with Runtime crypto, and the backup helper inserts the supplied confirmation label into an available backup row.
4. **Cut-off hunk context:** Read the complete relevant HTTP fixture span (`tests/integration/test_owner_search_http.py:88`) because the packet jumps between setup and its changed yield block, to verify real auth/transport and dependency wiring. Read the preceding composition guards (`apps/core/src/tuntun_core/bootstrap/owner_read_views.py:38`) because the packet omits the beginning of that function, to verify construction occurs after all existing checks. No unrelated source crawl occurred. A guessed `api/routes/owner_admin.py` path did not exist; the narrow follow-up located the actual `api/routes/owner_reads.py` handler.

## Evidence and limits

- Report SHA-256 independently checked: `966e96808f8a42f9a8f83147bc9683f299635004990ac22b3c15c9c032a6f7df`.
- Packet SHA-256 independently checked: `44323370bf1ec3a7a7aa6d337ef844754d21bae5207b25920b14ba30a744ed5d`.
- All seven current source/test SHA-256 values match the report's final manifest. The review uses the seven-path before-relative packet, not a whole-HEAD diff; reported HEAD is `f779ee813929fdcf142d4adc681d2704c83f3a09`.
- Read the packet once logically; tool output initially elided part of its middle, so retrieved only the affected middle ranges to complete that reading. Used the Superpowers `task-reviewer-prompt.md` spec/quality rubric.
- **Cannot independently verify from this source-only gate:** literal historical RED/GREEN results, exact runtime handle termination, 416-test aggregate, formatter/lint/type-check outcomes, and historical before-copy/frozen Task2/Task3 provenance. Those remain author evidence in `.superpowers/sdd/owner-search-task4-implementation-report.md:55` onward plus the controller's separate verification. No author tests were rerun.
- **Cannot establish from this task diff:** the complete unchanged Task2/Task3 SQL bounds, prohibited-column exclusion, exhaustive cancellation/secondary-cleanup behavior, full rendered-route corpus, or all session/clock edge cases. Their accepted frozen task gates remain prerequisites; focused interface checks above are not substitutes.
- No runtime, tests, network, listener, browser, installs, Git commands/mutations, or live systems were used. Only this review artifact was written.
- Browser/listener acceptance remains held and separate. No full Search, home, installed readiness, Phase1, or release completion claim.

## Quality assessment

**Verdict: APPROVED. C0 / I0 / M1 (nonblocking existing output noise).** The change is narrowly composed, preserves dependency identity, and adds substantive connected behavioral assertions for the requested matrix. Independent runtime verification belongs to the controller and browser acceptance remains outstanding.
