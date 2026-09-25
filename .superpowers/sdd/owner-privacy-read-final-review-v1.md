# Whole-increment independent review — Owner Privacy read v1

## Verdict and scope

**Specification alignment: Approved. Code quality: Approved. Ready to accept this increment: Yes.**

The current-process Owner Privacy GET/projection/auth/composition/UI increment matches the formal design and plan. This is not approval of all Phase 1 or the still-unfinished installed `create_owner_app` caller assembly, and does not authorize a merge or Git operation.

Reviewed against `docs/superpowers/specs/2026-09-21-owner-privacy-read-design.md` and `docs/superpowers/plans/2026-09-21-owner-privacy-read.md`, using the requesting-code-review reviewer template. Independently verified the supplied 7,046-line/35-path before-relative packet SHA256: `5d79984bc287eebbf75ba7432671f99bb239f5b7bb2629d8cd16f565239c07b9`. The original dirty beforecopies, not clean HEAD, are the comparison base. This review combines a fresh cross-component production/UI examination with the previously independently reviewed Task 3 fixture/HTTP packet and corrective packet; unchanged component findings and reviewed evidence are retained rather than rerunning suites.

## Strengths and cross-component checks

- **Exact installed graph, not coincidental value equality.** `apps/core/src/tuntun_core/bootstrap/owner_privacy_sources.py:54–227` seals and retains production/Core/factory/clock/boundary/runtime/native-word/store and consumer graph identities, delegates reconciliation graph validation, and rechecks snapshot identity/native state. The real accessor at `bootstrap/container.py:2246` feeds mandatory builder parameters (`bootstrap/owner_read_views.py:46–81`; `bootstrap/owner_mutations.py:85–143`). The same exact production auth service is shared across auth slots and checked against the factory. Disabled and consistently missing-observer graphs compose honestly but cannot provide a successful Privacy snapshot; partial mismatches fail.
- **Existing auth authority reused with explicit exclusivity.** `services/auth/owner_passkeys.py:363–387` invokes actual current-session/WebAuthn authorization and the existing private sole-current-owner SQL helper in the caller's UoW, then compares household, subject, generation and profile version. It adds no alternate authentication credential or copied eligibility query. Reader context checks retain exact model/value/time/household constraints (`adapters/sqlcipher/owner_privacy_views.py:65–109`).
- **Publication follows every final transaction await.** `adapters/sqlcipher/owner_privacy_views.py:111–177` samples time after lock acquisition, authorizes in a fresh rollback-only UoW, fully exits it, and then checks time/context/source before authorizing the one-shot result. Concurrent duplicate validation or early finalization poisons an in-flight attempt. Finalization consumes first, checks around projection and reconstructs synchronously. `api/owner_reads.py:292–328` retains ordinary route authentication outside reader error mapping, then directly finalizes/reconstructs without another await. Cancellation is not swallowed; no read commit is introduced. `api/routes/owner_reads.py:192` changes only the existing Privacy route helper.
- **Seven effects faithfully summarize nine ACK records.** `api/owner_privacy_projection.py:44–154` validates exact healthy retained evidence and canonical current-generation records before computing status. P1 acknowledgement requires all nine valid records; S and K are distinct maxima over their own complete sets. Missing evidence produces unverified/incomplete status, with K absent; six absent capabilities remain unverified. OPEN has an empty registry. Authority time is the retained global local-denial event, `updated_at` is retained producer time, and physical/deadline fields are not fabricated. Startup origin remains distinct from actor-neutral activation. Native-only positive-generation constraints do not alter the public generation-zero wire contract.
- **Bounded localized explanations do not become authority.** `apps/admin/src/privacy-effect-messages.ts:4–30` requires the exact effect/reason/message triple and returns a fixed neutral fallback; raw server codes never become translation keys. English/Hindi entries at `i18n.ts:295–326,803–834` match the formal copy, including already-sent provider work, independent home controls, recorder/exports, music, advanced-robot versus Phase 1 Reachy distinction, VPN/plugin retention and disconnected pixels. `app.tsx:2300–2344,2877–2957` retains labels/states, adds contextual copy, localizes top-level state and only exempts a genuinely empty inactive array from the malformed-registry fallback.
- **Baseline integration preserves safety activation eligibility.** `apps/admin/src/app.tsx:484–531` deduplicates Privacy into authenticated baseline reads while keeping initial-view, generation and abort guards. Failures clear the data to unavailable rather than invent OPEN. Known CLOSED disables activation through existing authority logic; unknown telemetry does not become a prerequisite for preemptive capability-authorized activation. Deactivation additionally requires known CLOSED at `app.tsx:2337`. No mutation port or backend authority changed.
- **Tests exercise actual boundaries and preserve existing branches.** `tests/integration/test_owner_privacy_http.py:228–805` joins real production composition, signed auth, private synthetic SQL and producer evidence. Corrected final-owner races assert actual authorization rejection; final worker-exit drift and a positively queued same-factory contender establish cleanup/publication ordering. `tests/owner_privacy_read_support.py:1–76` supplies honestly disabled structural fixtures without weakening production guards. Enabled offline/Reachy scenarios remain enabled, and the migrated cleanup is independently attempted with primary-error preservation.

## Prior finding disposition

- Task 1 v1: approved; no unresolved blocking findings carried forward.
- Task 2 v1/v2: one-shot/auth/route approved; clock-fault test task-ownership cleanup corrected. Existing warning qualification retained.
- Task 4 v1/v2: malformed inactive registry fallback, diagnostic disclosure and known-CLOSED deactivation corrections retained in final bytes and tests. Approved.
- Task 3 v1 I1/I2/I3: closed by the v2 real final-owner, exact final worker-exit/queued-contender and actual enabled constructor-fault witnesses (`test_owner_privacy_http.py:541,607,634,691,767`). M1 fixture cleanup closed (`test_owner_offline_http.py:255,516`; `test_owner_reachy_access_http.py:169`). M2 warning qualification remains nonblocking.

## Issues

### Critical

- None found within the reviewed increment.

### Important

- None remaining within the reviewed increment.

### Minor / qualifications

- Validation is not universally warning-free: the final Python gate retains the existing LangGraph `allowed_objects` pending-deprecation warning; strict mypy retains the existing unused `LocalAuthentication` configuration-section note. The retained isolated Vite build emitted its expected external-outDir-not-emptied warning. Earlier combined fixture runs also emitted pytest assertion-rewrite warnings. No warning suppression or unrelated dependency/configuration changes are needed for this acceptance.
- Formal plan completion checkboxes and final acceptance bookkeeping remain root-owned. Update them from the final gate and this review; do not infer installed application or whole-project completion from this increment.

## Verification evidence and limitations

- Root reported terminal final exact 19-module gate: session `84127`, chunk `40b791`, exit 0, **475 passed / 1 existing warning in 176.09s**, with `owner-privacy-read-root-final-v2.xml`. This supersedes the pre-final 472-pass run and resolves the formerly pending combined-gate qualification.
- Root's final 26-file Ruff/check-format/diff-check passed (`c4e1d5`). Ten-production-source strict check passed (`4548f3`), with production unchanged afterward. Retained unchanged UI evidence is **474 tests / 17 files**, TypeScript and lint passing, isolated Vite build passing. Read the root Task 1, Task 2 v1/v2, Task 4 v2 and pre-final evidence reports; corrective Task 3 reports were fully read during v2 review. No suites rerun by this reviewer.
- Root's fresh preservation audit reports all 35 final packet hashes, 18 accepted component hashes and 10 validation hashes matching; 466 baseline paths consist of 445 unchanged and 21 authorized changes, with no missing/unassigned paths. HEAD and index remain unchanged according to that audit. This is recorded root evidence, not a new Git command by the reviewer.
- No live service/provider/hardware, browser or visual-layout verification was performed or authorized. Installed owner-app caller assembly, commissioning and other Phase 1 work remain explicitly open. Same-event-loop/factory continuation ordering is verified; arbitrary native-thread/external-database writes after rollback and HTTP delivery atomicity are not claimed.

## Named bounded outside-packet checks

- **Auth-helper semantics:** inspected unchanged `services/auth/owner_passkeys.py:389–411,1817–1840` to confirm that the new combined helper uses actual session/WebAuthn checks and the existing global sole eligible owner query, preserving future/inactive/revoked eligibility behavior.
- **UI baseline/control integration:** inspected the surrounding existing `app.tsx:358–368,484–531,2862–2868` logic where diff context cut off the read-effect and control flow. Confirmed authentication gate, stale-result guards, unavailable data clearing and known-CLOSED predicate; diagnostic messages are not used to authorize actions.
- **Queued lock witness (Task 3 corrective review):** checked unchanged `adapters/sqlcipher/async_unit_of_work.py:302–328`; first entry await is the transaction-lock acquisition, so the contender's no-await signal-to-entry path establishes actual waiting during final cleanup.

## Recommendation and assessment

Accept the Owner Privacy read increment and record its exact evidence and warning qualifications. Continue installed application assembly and remaining project work as separate scoped tasks.

**Ready to accept this increment: Yes.** The production seams preserve exact identity, existing authentication authority, rollback-only reader SQL and post-exit synchronous publication; connected tests now target the required boundaries, and localized UI diagnostics remain truthful without granting authority.
