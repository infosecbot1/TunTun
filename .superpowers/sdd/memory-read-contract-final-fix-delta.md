# Final review v1 to v2 incremental package delta

Only the existing browser client test changed; production/generated/spec/plan hashes unchanged. Package heading/hunk positions also update below.

diff --git a/.superpowers/sdd/memory-read-contract-final-v1-diff.md b/.superpowers/sdd/memory-read-contract-final-v2-diff.md
index 8adb4c1..a546185 100644
--- a/.superpowers/sdd/memory-read-contract-final-v1-diff.md
+++ b/.superpowers/sdd/memory-read-contract-final-v2-diff.md
@@ -1,11 +1,11 @@
-# memory-read-contract incremental review final-v1
+# memory-read-contract incremental review final-v2
 
 Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
 Dirty files compared with captured baseline; clean files with HEAD; new files with empty.
 
 ## apps/admin/src/api/client.ts
 
 diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/apps/admin/src/api/client.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/client.ts
 index 417550c..9589535 100644
 --- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/apps/admin/src/api/client.ts
 +++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/client.ts
@@ -673,24 +673,57 @@ index 9bc1701..56b3c13 100644
              kind: "working";
              state_summary: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"]["$defs"]["SafeMemoryText2000"];
              /** Unresolved Intents */
              unresolved_intents: string[];
          };
          /** EpisodicContent */
 
 ## apps/admin/src/api/owner-console-client.test.ts
 
 diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/apps/admin/src/api/owner-console-client.test.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.test.ts
-index 4c1f458..c315182 100644
+index 4c1f458..72a1dd5 100644
 --- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/apps/admin/src/api/owner-console-client.test.ts
 +++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.test.ts
-@@ -35,20 +35,37 @@ function backupSummary(overrides: Record<string, unknown> = {}) {
+@@ -1,27 +1,32 @@
+ import {afterEach, describe, expect, it, vi} from "vitest";
+ 
+ import type {LoopbackProofInput} from "./client";
++import type {components} from "./generated/admin-v1";
+ import {
+   createAdminApiClient,
+   type FetchLike,
+   type LoopbackSessionView,
+ } from "./owner-console-client";
+ 
+ const token = "t".repeat(43);
+ const csrfToken = "c".repeat(43);
+ const initialNonce = "n".repeat(43);
+ const secondNonce = "o".repeat(43);
+ const thirdNonce = "p".repeat(43);
+ const fourthNonce = "q".repeat(43);
+ const fifthNonce = "r".repeat(43);
+ const backupCursor = `curh_v1_${"A".repeat(116)}`;
++type AuthorizedBodyMemoryView = Omit<
++  components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"],
++  "$defs"
++>;
+ 
+ function deferred<T>() {
+   let resolve!: (value: T | PromiseLike<T>) => void;
+   let reject!: (reason?: unknown) => void;
+   const promise = new Promise<T>((resolvePromise, rejectPromise) => {
+     resolve = resolvePromise;
+     reject = rejectPromise;
+   });
+   return {promise, reject, resolve};
+ }
+@@ -35,20 +40,60 @@ function backupSummary(overrides: Record<string, unknown> = {}) {
      created_at: "2026-09-20T09:00:00Z",
      expires_at: null,
      integrity_state: "not_verified",
      manifest_hash_hex: null,
      size_band: "small",
      state: "available",
      ...overrides,
    };
  }
  
@@ -703,32 +736,55 @@ index 4c1f458..c315182 100644
 +    kind: "semantic",
 +    memory_handle: "memh_v1_memory_0001",
 +    projection_kind: "opaque_admin",
 +    review_at: null,
 +    sensitivity_band: "personal",
 +    state: "active",
 +    storage_impact: {pending_erasure: false, storage_band: "low"},
 +    ...overrides,
 +  };
 +}
++
++function authorizedBodyMemory(): AuthorizedBodyMemoryView {
++  return {
++    audience: "subject_private",
++    consent_health: {next_review_at: null, state: "current"},
++    content: {
++      kind: "semantic",
++      object: "mangoes",
++      predicate: "likes",
++      subject: "speaker",
++    },
++    count_impact: {pending_lifecycle_actions: 0, related_count_band: "single"},
++    created_at: "2026-08-27T09:00:00Z",
++    expires_at: null,
++    kind: "semantic",
++    memory_handle: "memh_v1_memory_body_0001",
++    projection_kind: "authorized_body",
++    review_at: null,
++    sensitivity: "personal",
++    state: "active",
++    storage_impact: {pending_erasure: false, storage_band: "low"},
++  };
++}
 +
  function jsonResponse(status: number, value: unknown, nonce?: string): Response {
    return new Response(canonicalJson(value), {
      status,
      headers: {
        "Cache-Control": "no-store",
        "Content-Type": "application/json",
        ...(nonce === undefined ? {} : {"DPoP-Nonce": nonce}),
      },
    });
  }
-@@ -537,20 +554,204 @@ describe("owner console browser client", () => {
+@@ -537,20 +582,226 @@ describe("owner console browser client", () => {
      vi.spyOn(globalThis, "fetch").mockImplementation(fetchImpl);
      const client = createAdminApiClient({
        baseOrigin: "http://127.0.0.1:4173",
        initialSession: session(),
        signProof: async () => "proof.signature",
      });
  
      await expect(client.read("profiles")).resolves.toEqual(profileList);
    });
  
@@ -751,28 +807,44 @@ index 4c1f458..c315182 100644
 +        next_review_at: "2026-08-27T08:00:00.000500Z",
 +        state: "current",
 +      },
 +      created_at: "2026-08-27T09:00:00.000500+01:00",
 +      review_at: "2026-08-27T08:00:00.000500Z",
 +    });
 +    const pendingDeleteWithAction = memorySummary({
 +      count_impact: {pending_lifecycle_actions: 1, related_count_band: "single"},
 +      state: "pending_delete",
 +    });
++    const maximumPendingActions = memorySummary({
++      count_impact: {pending_lifecycle_actions: 64, related_count_band: "single"},
++    });
 +    const validPages = [
 +      currentWithoutReview,
 +      unavailable,
 +      equivalentOffsetInstants,
 +      pendingDeleteWithAction,
++      maximumPendingActions,
 +    ].map((item) => ({items: [item], next_cursor: null}));
++    const responseRejectedItems = [
++      authorizedBodyMemory(),
++      memorySummary({
++        content: {
++          kind: "semantic",
++          object: "mangoes",
++          predicate: "likes",
++          subject: "speaker",
++        },
++      }),
++      memorySummary({audience: "subject_private"}),
++      memorySummary({sensitivity: "personal"}),
++    ];
 +    const malformedItems = [
-+      memorySummary({projection_kind: "authorized_body"}),
 +      memorySummary({memory_handle: "memh_v1_short"}),
 +      memorySummary({memory_handle: `memh_v1_${"a".repeat(121)}`}),
 +      memorySummary({memory_handle: "memh_v1_bad-handle"}),
 +      memorySummary({created_at: "2026-08-27T09:00:00"}),
 +      memorySummary({review_at: "not-a-date"}),
 +      memorySummary({expires_at: "2026-08-27"}),
 +      memorySummary({review_at: "2026-08-27T08:59:59Z"}),
 +      memorySummary({expires_at: "2026-08-27T08:59:59Z"}),
 +      memorySummary({
 +        expires_at: "2026-08-27T09:30:00Z",
@@ -838,20 +910,21 @@ index 4c1f458..c315182 100644
 +      memorySummary({
 +        consent_health: {
 +          next_review_at: null,
 +          private_value: "must-not-pass",
 +          state: "current",
 +        },
 +      }),
 +    ];
 +    const pages = [
 +      ...validPages,
++      ...responseRejectedItems.map((item) => ({items: [item], next_cursor: null})),
 +      ...malformedItems.map((item) => ({items: [item], next_cursor: null})),
 +    ];
 +    let responseIndex = 0;
 +    const fetchImpl: FetchLike = vi.fn(async () => {
 +      const index = responseIndex;
 +      responseIndex += 1;
 +      return jsonResponse(
 +        200,
 +        pages[index],
 +        `${String(index).padStart(2, "0")}${"z".repeat(41)}`,
@@ -860,20 +933,25 @@ index 4c1f458..c315182 100644
 +    vi.spyOn(globalThis, "fetch").mockImplementation(fetchImpl);
 +    const client = createAdminApiClient({
 +      baseOrigin: "http://127.0.0.1:4173",
 +      initialSession: session(),
 +      signProof: async () => "proof.signature",
 +    });
 +
 +    for (const page of validPages) {
 +      await expect(client.read("memories")).resolves.toEqual(page);
 +    }
++    for (let index = 0; index < responseRejectedItems.length; index += 1) {
++      await expect(client.read("memories")).rejects.toThrow(
++        "memories response is invalid",
++      );
++    }
 +    for (let index = 0; index < malformedItems.length; index += 1) {
 +      await expect(client.read("memories")).rejects.toThrow();
 +    }
 +  });
 +
 +  it("keeps approval impact bands narrower than memory-only unavailable bands", async () => {
 +    Object.defineProperty(window, "location", {
 +      configurable: true,
 +      value: new URL("http://127.0.0.1:4173/"),
 +    });

