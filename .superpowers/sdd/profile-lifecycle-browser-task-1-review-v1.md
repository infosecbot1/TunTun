### Spec Compliance

- ❌ Issues found: the required executed-only deletion result type is missing. `apps/admin/src/api/profile-lifecycle-contract.ts:4` aliases the generated response without narrowing its state; `apps/admin/src/api/generated/admin-v1.ts:11162` permits `accepted`, `pending`, and `external_pending` as well as `executed`. The runtime guard correctly rejects those states, but its public return type does not express that guarantee.
- ✅ Verified task scope: only the two profile mutation branches add result guards (`apps/admin/src/api/owner-console-client.ts:782`, `:846`); profile paging captures/rechecks the concrete client and first-page reads delegate (`:434`, `:612`); the optional signal remains outside generated request options (`apps/admin/src/api/client.ts:1034`, `apps/admin/src/api/owner-console-client.ts:562`).
- ⚠️ Cannot verify from this increment: Task2/Task3 passkey ownership, UI/session invalidation, profile-specific artifact restrictions, Blob/URL lifetime, cache invalidation, and actual App-to-client lifecycle completion. The controller must resolve those through their separate reviews and integrated acceptance; these are not Task1 omissions.
- ⚠️ Whole-admin acceptance remains open: the implementer recorded TypeScript errors in `apps/admin/src/profile-download.ts:41` and `apps/admin/src/profile-lifecycle.test.tsx:8`, `:74`, `:220`. These paths are outside Task1 ownership. The recorded typecheck reported no owned-file errors, but the integrated build/typecheck must pass before final acceptance.

### Strengths

- `apps/admin/src/api/client.ts:1057` separates dispatch from accepted-response ownership. The pre-dispatch signal check at `:1569` prevents a cancelled proof-signing operation from dispatching; ambiguous loopback cancellation clears authority at `:1065`, while synchronous nonce update and cleanup ownership occur together at `:1618`–`:1620`.
- `apps/admin/src/api/client.ts:1073` keeps the queued operation as the internal serialized tail while the caller races cancellation. The queued-entry check prevents a cancelled download from starting later. The scoped suite at `tests/unit/admin/client.test.ts:220` exercises a live predecessor, cancelled queued entry, and third successor through the real client.
- `apps/admin/src/api/client.ts:1260` retains response cleanup ownership before awaited handoff; `:1284`, `:1288`, and the delivery/discard callbacks at `:1082` protect completed-byte cancellation races. The scoped suite at `tests/unit/admin/client.test.ts:220` exercises both final-delivery and body-result handoffs.
- `apps/admin/src/api/profile-lifecycle-contract.ts:6` and `:18` enforce exact runtime result keys and values without coercion. `apps/admin/src/api/profile-lifecycle-contract.test.ts:9` covers the specified literal rejection cases and boundary fixtures; `apps/admin/src/api/owner-console-client.test.ts:1493` verifies rejection through the real facade.
- `apps/admin/src/api/owner-console-client.ts:434` implements cursor-only paging and same-facade replacement fencing. `:1853` validates profile summaries without altering display labels; the new tests at `:1510` and `:1551` cover paging/currentness and decomposed, non-BMP, and space-preserving labels.
- `apps/admin/src/api/owner-console-client.test.ts:1873` exercises actual scoped download propagation followed by activation/logout using the fresh nonce. The generic 512 MiB bound remains covered at `:1911`.

### Issues

#### Critical (Must Fix)

- None found in the reviewed increment.

#### Important (Should Fix)

- `apps/admin/src/api/profile-lifecycle-contract.ts:4` — narrow `ProfileDeleteResult` to the generated response intersected with `{state: "executed"}` (or an equivalent generated-derived refinement). As written, code can assign `{operation_id: "…", state: "pending"}` to this supposedly validated result type, and consumers cannot use `requireProfileDeleteResult(value).state` as the literal `"executed"`. This misses the Task1 public-interface requirement despite correct runtime rejection. Add a compile-time assertion that the validator's returned state is exactly `"executed"` and that a non-executed state is rejected by the type system.

#### Minor (Nice to Have)

- `tests/unit/admin/client.test.ts:226` and `apps/admin/src/api/owner-console-client.test.ts:1896` — the new tests use fixed 50/60-microtask drains to reach intermediate states. They currently assert meaningful outcomes, but their timing depends on promise-chain depth. Prefer explicit deferred milestones from the synthetic transport/stream when those tests are next touched so harmless asynchronous refactoring does not make them flaky.

### Assessment

**Task quality:** Needs fixes.

**Reasoning:** The source and tests provide strong coverage of queue, dispatch, nonce, metadata, body, and cancellation-handoff behavior without changing wire options or the retry protocol. The deletion result's exported type must reflect the runtime executed-only guarantee before the Task1 interface is accepted.

### Review checks and limits

- Read the exact Task1 v1 incremental diff once; baseline and HEAD are both `f779ee813929fdcf142d4adc681d2704c83f3a09`, with dirty-baseline/HEAD/empty comparisons as described in the package. No Git commands or source mutations were performed.
- Reopened only cut-off changed-function context needed to judge cleanup and handoffs: `#downloadArtifactOnce`, `#downloadHeadersOnce`, `#rawOnceWithinDeadline`, and `waitForSignalAbort` in `apps/admin/src/api/client.ts`. Their diff hunks omit finalizers, nonce acceptance, or closing promise handlers.
- Named risk: cancellation could release a queue early or alter logout/authentication behavior. Inspected the adjacent `#enqueueOperation`, `#enqueueDownloadOperation`, `logout`, and `#clearAuthentication` implementations in `apps/admin/src/api/client.ts:1160`, `:1215`, `:1224`, `:1500`.
- Named risk: completed-body cancellation could lose a byte buffer or stream cleanup. Inspected `readBoundedBytes` and cancellation helpers in `apps/admin/src/api/client.ts:2758` and `:2818`.
- Named risk: generated-derived aliases might retain a broader success union. Inspected `OwnerMutationResponse` at `apps/admin/src/api/client.ts:747` and the generated response definitions at `apps/admin/src/api/generated/admin-v1.ts:11152`, `:11200`, `:17072`, and `:17243`; this established the Important finding without a test rerun.
- Named risk: stricter profile validation could diverge from page/label bounds. Inspected existing array/date helpers at `apps/admin/src/api/owner-console-client.ts:1571`, `:1682` and DTO declarations at `apps/core/src/tuntun_core/api/profile_consent_dtos.py:50`, `:58`, `:128`, `:180`.
- Ran only read-only SHA256 verification of the six owned source/test paths; every hash matches `profile-lifecycle-browser-task-1-v1-hashes.json` and the frozen implementer report. No recorded tests were rerun. The reported covering run is 180 passing tests with no warning output; scoped ESLint is reported clean. RED output is explicitly abridged in the implementer report, so original full RED transcripts are not independently verified here.
