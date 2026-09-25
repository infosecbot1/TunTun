# owner-reachy-access incremental review final-v3

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/admin/src/api/generated/admin-v1.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/api/generated/admin-v1.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/generated/admin-v1.ts
index 58a191e..b22893a 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/api/generated/admin-v1.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/generated/admin-v1.ts
@@ -12548,20 +12548,64 @@ export interface components {
                 ReachyGestureId: "nod";
                 /** ReachyGestureOptionView */
                 ReachyGestureOptionView: {
                     gesture: components["schemas"]["tuntun_core.api.operational_dtos.ReachyView"]["$defs"]["ReachyGestureId"];
                     display_text: components["schemas"]["tuntun_core.api.operational_dtos.ReachyView"]["$defs"]["DisplayText"];
                 };
                 /** @enum {string} */
                 ReachyState: "not_configured" | "ready" | "privacy_blocked" | "unavailable" | "degraded";
             };
         };
+        /** OwnerAccessStatusView */
+        "tuntun_core.api.operational_read_dtos.OwnerAccessStatusView": {
+            /**
+             * Access Mode
+             * @constant
+             */
+            access_mode: "loopback";
+            /** Lan Https */
+            lan_https: null;
+            observed_at: components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerAccessStatusView"]["$defs"]["UtcDatetime"];
+            $defs: {
+                /** Format: date-time */
+                UtcDatetime: string;
+            };
+        };
+        /** OwnerReachyStatusView */
+        "tuntun_core.api.operational_read_dtos.OwnerReachyStatusView": {
+            state: components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerReachyStatusView"]["$defs"]["ReachyState"];
+            /** Transport Configured */
+            transport_configured: boolean;
+            /** Transport Ready */
+            transport_ready: boolean | null;
+            /** Authenticated Session Available */
+            authenticated_session_available: boolean | null;
+            /** Privacy Closed */
+            privacy_closed: boolean | null;
+            /** Gesture Tests */
+            gesture_tests: components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerReachyStatusView"]["$defs"]["ReachyGestureOptionView"][];
+            observed_at: components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerReachyStatusView"]["$defs"]["UtcDatetime"];
+            $defs: {
+                DisplayText: string;
+                /** @constant */
+                ReachyGestureId: "nod";
+                /** ReachyGestureOptionView */
+                ReachyGestureOptionView: {
+                    gesture: components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerReachyStatusView"]["$defs"]["ReachyGestureId"];
+                    display_text: components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerReachyStatusView"]["$defs"]["DisplayText"];
+                };
+                /** @enum {string} */
+                ReachyState: "not_configured" | "ready" | "privacy_blocked" | "unavailable" | "degraded";
+                /** Format: date-time */
+                UtcDatetime: string;
+            };
+        };
         /** ApprovalDecisionFields */
         "tuntun_core.api.owner_admin_dtos.ApprovalDecisionFields": {
             /**
              * Confirmed
              * @constant
              */
             confirmed: true;
         };
         /** ApprovalDecisionRequest */
         "tuntun_core.api.owner_admin_dtos.ApprovalDecisionRequest": {
@@ -18183,27 +18227,27 @@ export interface operations {
     };
     owner_get_reachy: {
         parameters: {
             query?: never;
             header?: never;
             path?: never;
             cookie?: never;
         };
         requestBody?: never;
         responses: {
-            /** @description ReachyView */
+            /** @description OwnerReachyStatusView */
             200: {
                 headers: {
                     [name: string]: unknown;
                 };
                 content: {
-                    "application/json": components["schemas"]["tuntun_core.api.operational_dtos.ReachyView"];
+                    "application/json": components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerReachyStatusView"];
                 };
             };
         };
     };
     owner_post_reachy_gestures_by_gesture_test: {
         parameters: {
             query?: never;
             header: {
                 "Idempotency-Key": string;
             };
@@ -18376,27 +18420,27 @@ export interface operations {
     };
     owner_get_access: {
         parameters: {
             query?: never;
             header?: never;
             path?: never;
             cookie?: never;
         };
         requestBody?: never;
         responses: {
-            /** @description AccessConfigView */
+            /** @description OwnerAccessStatusView */
             200: {
                 headers: {
                     [name: string]: unknown;
                 };
                 content: {
-                    "application/json": components["schemas"]["tuntun_core.api.operational_dtos.AccessConfigView"];
+                    "application/json": components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerAccessStatusView"];
                 };
             };
         };
     };
     owner_patch_access: {
         parameters: {
             query?: never;
             header: {
                 "Idempotency-Key": string;
             };

## apps/admin/src/api/owner-console-client.test.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/api/owner-console-client.test.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.test.ts
index 4f23906..abfbaae 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/api/owner-console-client.test.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.test.ts
@@ -147,20 +147,114 @@ function searchStatusFixture() {
     pricing_version: "openai-search-pricing-v1",
     provider_review_age_seconds: 60,
     provider_review_version: "openai-search-review-v1",
     reserved_cost_micro_sgd: 2_000,
     schema_version: "1.0",
     search_tool_version: "web-search-v1",
     valid_until: "2026-08-27T09:00:30Z",
   };
 }
 
+function reachyStatusFixture(overrides: Record<string, unknown> = {}) {
+  return {
+    authenticated_session_available: true,
+    gesture_tests: [{display_text: "Nod once.", gesture: "nod"}],
+    observed_at: "2026-09-21T04:30:00Z",
+    privacy_closed: false,
+    state: "ready",
+    transport_configured: true,
+    transport_ready: true,
+    ...overrides,
+  };
+}
+
+const reachyStates = [
+  "not_configured",
+  "ready",
+  "privacy_blocked",
+  "unavailable",
+  "degraded",
+] as const;
+
+function truthfulReachyStatusFixtures() {
+  return [
+    reachyStatusFixture({
+      authenticated_session_available: null,
+      privacy_closed: null,
+      state: "not_configured",
+      transport_configured: false,
+      transport_ready: null,
+    }),
+    reachyStatusFixture({
+      authenticated_session_available: null,
+      privacy_closed: false,
+      state: "not_configured",
+      transport_configured: false,
+      transport_ready: null,
+    }),
+    reachyStatusFixture({
+      authenticated_session_available: null,
+      privacy_closed: true,
+      state: "not_configured",
+      transport_configured: false,
+      transport_ready: null,
+    }),
+    reachyStatusFixture({
+      authenticated_session_available: null,
+      privacy_closed: null,
+      state: "degraded",
+      transport_ready: false,
+    }),
+    reachyStatusFixture({
+      authenticated_session_available: false,
+      privacy_closed: true,
+      state: "degraded",
+      transport_ready: false,
+    }),
+    reachyStatusFixture({
+      authenticated_session_available: true,
+      privacy_closed: false,
+      state: "degraded",
+      transport_ready: false,
+    }),
+    reachyStatusFixture({
+      authenticated_session_available: null,
+      privacy_closed: null,
+      state: "unavailable",
+      transport_ready: null,
+    }),
+    reachyStatusFixture({
+      authenticated_session_available: true,
+      privacy_closed: true,
+      state: "unavailable",
+      transport_ready: null,
+    }),
+    reachyStatusFixture({
+      authenticated_session_available: false,
+      privacy_closed: false,
+      state: "unavailable",
+    }),
+    reachyStatusFixture({
+      authenticated_session_available: null,
+      privacy_closed: true,
+      state: "unavailable",
+    }),
+    reachyStatusFixture({
+      authenticated_session_available: true,
+      privacy_closed: null,
+      state: "unavailable",
+    }),
+    reachyStatusFixture({privacy_closed: true, state: "privacy_blocked"}),
+    reachyStatusFixture(),
+  ];
+}
+
 function providerListFixture() {
   const review = {
     dashboard_sha256: "b".repeat(64),
     expires_at: "2026-12-19T08:00:00.123456Z",
     hard_limit_micros_usd: 100_000_000,
     reviewed_at: "2026-09-20T08:00:00.123456Z",
     source_sha256: "a".repeat(64),
     state: "current",
   };
   const price = (source: string) => ({
@@ -2510,20 +2604,126 @@ describe("owner console browser client", () => {
     const cancelled = vi.fn();
     const client = createAdminApiClient({baseOrigin: "http://127.0.0.1:4173", initialSession: session(),
       signProof: async () => "proof.signature", fetch: async () => new Response(new ReadableStream({cancel: cancelled}), {
         headers: {"Content-Type": "application/octet-stream", "Content-Disposition": 'attachment; filename="backup.ttbk"',
           "Content-Length": String(512 * 1024 * 1024 + 1), "DPoP-Nonce": secondNonce},
       })});
     await expect(client.downloadOneTime(token, {signal: new AbortController().signal})).rejects.toThrow("download exceeds the fixed byte limit");
     expect(cancelled).toHaveBeenCalledOnce(); expect(client.isAuthenticated()).toBe(true);
   });
 
+  it("accepts every truthful Reachy observation state and exact loopback access observation", async () => {
+    for (const payload of truthfulReachyStatusFixtures()) {
+      const client = createAdminApiClient({
+        baseOrigin: "http://127.0.0.1:4173",
+        fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, payload, secondNonce)),
+        initialSession: session(),
+        signProof: async () => "proof.signature",
+      });
+      await expect(client.read("reachy")).resolves.toEqual(payload);
+    }
+
+    const access = {
+      access_mode: "loopback",
+      lan_https: null,
+      observed_at: "2026-09-21T04:30:00+00:00",
+    };
+    const client = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, access, secondNonce)),
+      initialSession: session(),
+      signProof: async () => "proof.signature",
+    });
+    await expect(client.read("access")).resolves.toEqual(access);
+  });
+
+  it("rejects illegal Reachy facts, non-UTC times, malformed registries, and legacy GET shapes", async () => {
+    const invalidReachy: Record<string, unknown>[] = [];
+    for (const truthful of truthfulReachyStatusFixtures()) {
+      for (const state of reachyStates) {
+        if (state !== truthful.state) invalidReachy.push({...truthful, state});
+      }
+    }
+    invalidReachy.push(
+      reachyStatusFixture({
+        authenticated_session_available: null,
+        state: "not_configured",
+        transport_configured: false,
+        transport_ready: true,
+      }),
+      reachyStatusFixture({transport_configured: 1}),
+      reachyStatusFixture({transport_ready: "true"}),
+      reachyStatusFixture({authenticated_session_available: 1}),
+      reachyStatusFixture({privacy_closed: 0}),
+      reachyStatusFixture({gesture_tests: []}),
+      reachyStatusFixture({
+        gesture_tests: [{display_text: "Wrong label.", gesture: "nod"}],
+      }),
+      reachyStatusFixture({
+        gesture_tests: [
+          {display_text: "Nod once.", gesture: "nod"},
+          {display_text: "Nod once.", gesture: "nod"},
+        ],
+      }),
+      reachyStatusFixture({observed_at: "2026-09-21T12:30:00+08:00"}),
+      reachyStatusFixture({observed_at: "2026-02-30T04:30:00Z"}),
+      reachyStatusFixture({ready: true}),
+      {
+        gesture_tests: [{display_text: "Nod once.", gesture: "nod"}],
+        privacy_blocked: false,
+        ready: true,
+        state: "ready",
+        updated_at: "2026-09-21T04:30:00Z",
+      },
+    );
+    for (const field of [
+      "transport_ready",
+      "authenticated_session_available",
+      "privacy_closed",
+    ] as const) {
+      const missingNullable = reachyStatusFixture();
+      Reflect.deleteProperty(missingNullable, field);
+      invalidReachy.push(missingNullable);
+    }
+
+    for (const payload of invalidReachy) {
+      const client = createAdminApiClient({
+        baseOrigin: "http://127.0.0.1:4173",
+        fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, payload, secondNonce)),
+        initialSession: session(),
+        signProof: async () => "proof.signature",
+      });
+      await expect(client.read("reachy")).rejects.toThrow(
+        "reachy response is invalid",
+      );
+    }
+
+    const invalidAccess = [
+      {access_mode: "lan_https", lan_https: null, observed_at: "2026-09-21T04:30:00Z"},
+      {access_mode: "loopback", observed_at: "2026-09-21T04:30:00Z"},
+      {access_mode: "loopback", lan_https: {}, observed_at: "2026-09-21T04:30:00Z"},
+      {access_mode: "loopback", lan_https: null, observed_at: "2026-09-21T12:30:00+08:00"},
+      {access_mode: "loopback", lan_https: null, updated_at: "2026-09-21T04:30:00Z"},
+    ];
+    for (const payload of invalidAccess) {
+      const client = createAdminApiClient({
+        baseOrigin: "http://127.0.0.1:4173",
+        fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, payload, secondNonce)),
+        initialSession: session(),
+        signProof: async () => "proof.signature",
+      });
+      await expect(client.read("access")).rejects.toThrow(
+        "access response is invalid",
+      );
+    }
+  });
+
   it("reports unauthenticated after the low-level session is cleared", async () => {
     const client = createAdminApiClient({
       baseOrigin: "http://127.0.0.1:4173",
       fetch: vi.fn().mockRejectedValue(new Error("transport failed")),
       initialSession: session(),
       signProof: async () => "proof.signature",
     });
 
     expect(client.isAuthenticated()).toBe(true);
     await expect(client.read("overview")).rejects.toThrow(

## apps/admin/src/api/owner-console-client.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/api/owner-console-client.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.ts
index ef949f2..99e8af6 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/api/owner-console-client.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.ts
@@ -1488,26 +1488,21 @@ function validateAdminRead<Key extends AdminReadKey>(
   if (!isValidAdminRead(key, value)) {
     throw new TuntunClientProtocolError(`${key} response is invalid`);
   }
   return value as AdminReadViews[Key];
 }
 
 function isValidAdminRead(key: AdminReadKey, value: unknown): boolean {
   if (!isRecord(value)) return false;
   switch (key) {
     case "access":
-      return (
-        hasExactKeys(value, ["access_mode", "lan_https", "updated_at"]) &&
-        (value.access_mode === "loopback" || value.access_mode === "lan_https") &&
-        (value.lan_https === null || isRecord(value.lan_https)) &&
-        typeof value.updated_at === "string"
-      );
+      return isOwnerAccessStatusView(value);
     case "approvals":
       return isPagedItemsView(value, isApprovalSummaryView);
     case "audit":
       return isPagedItemsView(value, isAuditEventSummaryView);
     case "backups":
       return (
         hasExactKeys(value, ["items", "next_cursor"]) &&
         (value.next_cursor === null ||
           (typeof value.next_cursor === "string" &&
             value.next_cursor.length >= 16 &&
@@ -1561,39 +1556,75 @@ function isValidAdminRead(key: AdminReadKey, value: unknown): boolean {
         hasExactKeys(value, ["passkeys"]) &&
         Array.isArray(value.passkeys) &&
         value.passkeys.length <= 32 &&
         value.passkeys.every(isPasskeyView)
       );
     case "privacy":
       return isPrivacyView(value);
     case "providers":
       return isOwnerProviderListView(value);
     case "reachy":
-      return (
-        hasExactKeys(value, [
-          "gesture_tests",
-          "privacy_blocked",
-          "ready",
-          "state",
-          "updated_at",
-        ]) &&
-        Array.isArray(value.gesture_tests) &&
-        typeof value.privacy_blocked === "boolean" &&
-        typeof value.ready === "boolean" &&
-        typeof value.state === "string" &&
-        typeof value.updated_at === "string"
-      );
+      return isOwnerReachyStatusView(value);
     case "searchStatus":
       return isSearchStatusView(value);
   }
 }
 
+function isOwnerAccessStatusView(value: Record<string, unknown>): boolean {
+  return hasExactKeys(value, ["access_mode", "lan_https", "observed_at"]) &&
+    value.access_mode === "loopback" &&
+    value.lan_https === null &&
+    isUtcRfc3339Timestamp(value.observed_at);
+}
+
+function isOwnerReachyStatusView(value: Record<string, unknown>): boolean {
+  if (!hasExactKeys(value, [
+    "authenticated_session_available",
+    "gesture_tests",
+    "observed_at",
+    "privacy_closed",
+    "state",
+    "transport_configured",
+    "transport_ready",
+  ]) || typeof value.transport_configured !== "boolean" ||
+    !(value.transport_ready === null || typeof value.transport_ready === "boolean") ||
+    !(value.authenticated_session_available === null ||
+      typeof value.authenticated_session_available === "boolean") ||
+    !(value.privacy_closed === null || typeof value.privacy_closed === "boolean") ||
+    !isExactReachyGestureRegistry(value.gesture_tests) ||
+    !isUtcRfc3339Timestamp(value.observed_at)) {
+    return false;
+  }
+
+  let expected: string;
+  if (!value.transport_configured) {
+    expected = "not_configured";
+    if (value.transport_ready !== null ||
+      value.authenticated_session_available !== null) return false;
+  } else if (value.transport_ready === false) {
+    expected = "degraded";
+  } else if (value.transport_ready !== true ||
+    value.authenticated_session_available !== true ||
+    value.privacy_closed === null) {
+    expected = "unavailable";
+  } else {
+    expected = value.privacy_closed ? "privacy_blocked" : "ready";
+  }
+  return value.state === expected;
+}
+
+function isExactReachyGestureRegistry(value: unknown): boolean {
+  return Array.isArray(value) && value.length === 1 && isRecord(value[0]) &&
+    hasExactKeys(value[0], ["display_text", "gesture"]) &&
+    value[0].gesture === "nod" && value[0].display_text === "Nod once.";
+}
+
 function isSearchStatusView(value: Record<string, unknown>): boolean {
   if (
     !hasExactKeys(value, [
       "actual_cost_micro_sgd",
       "citation_status",
       "cloud_state",
       "health",
       "latest_receipt_id",
       "mode",
       "observed_at",

## apps/admin/src/app.test.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/app.test.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.test.tsx
index 76ee7cd..e434929 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/app.test.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.test.tsx
@@ -204,21 +204,21 @@ function pendingApprovalViews(): Partial<ManagementViews> {
       next_cursor: null,
     },
   };
 }
 
 function privacyAccessViews(): Partial<ManagementViews> {
   return {
     access: {
       access_mode: "loopback",
       lan_https: null,
-      updated_at: "2026-08-27T09:00:00Z",
+      observed_at: "2026-08-27T09:00:00Z",
     },
     privacy: {
       edge_acknowledged: false,
       local_authority_closed: false,
       missing_acknowledgements: [],
       privacy_effects: [],
       state: "inactive",
       updated_at: "2026-08-27T09:00:00Z",
     },
   };
@@ -2067,21 +2067,21 @@ describe("App", () => {
           state: "authority_revoked",
           stop_requested_at: null,
         },
       ],
       state: "degraded_local_blocked",
       updated_at: "2026-08-27T09:00:03Z",
     } as unknown as ManagementViews["privacy"];
     const access = {
       access_mode: "loopback",
       lan_https: null,
-      updated_at: "2026-08-27T09:00:00Z",
+      observed_at: "2026-08-27T09:00:00Z",
     } satisfies ManagementViews["access"];
 
     render(
       <App
         initialManagementViews={{
           access,
           privacy: privacyWithEffects,
         }}
       />,
     );

## apps/admin/src/app.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/app.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.tsx
index 0951132..cccffa8 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/app.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.tsx
@@ -26,20 +26,21 @@ import {
 import {isPrivateLanHost} from "./api/client";
 import {
   formatMessage,
   formatSgdMicrosExactForLocale,
   formatTimestampForLocale,
   type Locale,
   type MessageKey,
 } from "./i18n";
 import {LanguageControl} from "./language-control";
 import {BudgetStatusCard, ProviderStatusCards} from "./provider-budget-cards";
+import {AccessStatusCard, ReachyStatusCard} from "./operational-status-cards";
 import {
   BackupPagingController,
   type BackupPagingView,
 } from "./backup-paging";
 import {ProfileLifecyclePanel, type ProfileLifecycleClient} from "./profile-lifecycle";
 import {ProfileConsentPanel, type ProfileConsentClient} from "./profile-consents";
 import "./styles/global.css";
 
 export type {ManagementViews} from "./api/owner-console-client";
 
@@ -899,20 +900,21 @@ function AppSession({
             locale={locale}
             mutationAvailable={mutationAvailable}
             onDraftChange={setBudgetDraft}
             onRunMutation={runPreparedMutation}
             t={t}
           />
         )}
         {route === "reachy-offline" && (
           <ReachyOfflineView
             actionAuthorityFresh={actionAuthorityFresh}
+            locale={locale}
             mutationAvailable={mutationAvailable}
             onRunMutation={runPreparedMutation}
             reachy={management.reachy}
             offline={management.offline}
             t={t}
           />
         )}
         {route === "privacy" && (
           <PrivacyView
             active={privacyShieldActive}
@@ -2156,44 +2158,51 @@ function searchCitationMessageKey(
       return "search.citationRejected";
     case "partial":
       return "search.citationPartial";
     case "not_started":
       return "search.citationNotStarted";
   }
 }
 
 function ReachyOfflineView({
   actionAuthorityFresh,
+  locale,
   mutationAvailable,
   onRunMutation,
   reachy,
   offline,
   t,
 }: {
   actionAuthorityFresh: boolean;
+  locale: Locale;
   mutationAvailable: (path: AdminMutationRequest["path"]) => boolean;
   onRunMutation: RunPreparedMutation;
   reachy: ManagementResource<"reachy">;
   offline: ManagementResource<"offline">;
   t: Translate;
 }) {
   const ready = reachy.status === "ready" && offline.status === "ready";
   const gestureTestAvailable = mutationAvailable(
     "/api/v1/reachy/gestures/{gesture}/test",
   );
   const promptTestAvailable = mutationAvailable("/api/v1/offline/prompts/test");
   const writeControlsAvailable = gestureTestAvailable || promptTestAvailable;
   return (
     <section className="owner-page">
       <div className="page-kicker">{t("reachy.kicker")}</div>
       <h2>{t("route.reachyOffline")}</h2>
-      <ResourceMessage resources={[reachy, offline]} t={t} />
+      <ResourceMessage resources={[reachy]} t={t} />
+      {reachy.status === "ready" && reachy.data !== null && (
+        <ReachyStatusCard reachy={reachy.data} locale={locale} t={t} />
+      )}
+      <h3>{t("reachy.offlineAsr")}</h3>
+      <ResourceMessage resources={[offline]} t={t} />
       {ready && reachy.data !== null && offline.data !== null && (
         <div className="management-stack">
           <p className="private-row">{t("reachy.noVoiceAdmin")}</p>
           {!writeControlsAvailable && (
             <p className="unavailable-state">{t("shell.writeUnavailable")}</p>
           )}
           {writeControlsAvailable && (
             <div className="toolbar-row">
               {gestureTestAvailable && (
                 <button
@@ -2223,29 +2232,25 @@ function ReachyOfflineView({
                       path: "/api/v1/offline/prompts/test",
                       payload: {},
                     });
                   }}
                 >
                   {t("action.testOfflinePrompt")}
                 </button>
               )}
             </div>
           )}
+        </div>
+      )}
+      {offline.status === "ready" && offline.data !== null && (
+        <div className="management-stack">
           <dl className="detail-grid">
-            <div>
-              <dt>{t("ledger.reachy.label")}</dt>
-              <dd>{reachy.data.state}</dd>
-            </div>
-            <div>
-              <dt>{t("common.ready")}</dt>
-              <dd>{reachy.data.ready ? t("common.yes") : t("common.no")}</dd>
-            </div>
             <div>
               <dt>{t("reachy.offlineAsr")}</dt>
               <dd>
                 {offline.data.offline_asr_available
                   ? t("common.available")
                   : t("common.unavailable")}
               </dd>
             </div>
             <div>
               <dt>{t("common.catalog")}</dt>
@@ -2286,71 +2291,75 @@ function PrivacyAccessView({
   onRunMutation: RunPreparedMutation;
   passkeys: ManagementResource<"passkeys">;
   t: Translate;
 }) {
   const ready = privacy.status === "ready" && access.status === "ready";
   const deactivateAvailable = mutationAvailable("/api/v1/privacy/deactivate");
   const accessMutationAvailable =
     lanHttpsAvailable && mutationAvailable("/api/v1/access");
   const writeControlsAvailable = deactivateAvailable || accessMutationAvailable;
   const planes =
-    ready && privacy.data !== null && access.data !== null
-      ? privacyPlaneRows(privacy.data, access.data, locale, t)
+    privacy.status === "ready" && privacy.data !== null
+      ? privacyPlaneRows(privacy.data, locale, t)
       : [];
   return (
     <section className="owner-page">
       <div className="page-kicker">{t("privacyAccess.kicker")}</div>
       <h2>{t("route.privacyAccess")}</h2>
-      <ResourceMessage resources={[privacy, access]} t={t} />
-      {ready && privacy.data !== null && access.data !== null && (
+      <ResourceMessage resources={[access]} t={t} />
+      {access.status === "ready" && access.data !== null && (
+        <AccessStatusCard access={access.data} locale={locale} t={t} />
+      )}
+      <ResourceMessage resources={[privacy]} t={t} />
+      {privacy.status === "ready" && privacy.data !== null && (
         <div className="management-stack">
           <div className="system-list">
             {planes.map((plane) => (
               <div key={plane.label}>
                 <span>{plane.label}</span>
                 <strong>{plane.value}</strong>
               </div>
             ))}
           </div>
           <p className="muted-copy">
             {t("privacyAccess.missing", {
               items:
                 privacy.data.missing_acknowledgements.length === 0
                   ? t("common.none")
                   : privacy.data.missing_acknowledgements.join(", "),
             })}
           </p>
           {!writeControlsAvailable && (
             <p className="unavailable-state">{t("shell.writeUnavailable")}</p>
           )}
-          {writeControlsAvailable && (
+          {ready && writeControlsAvailable && (
             <div className="action-row">
               {deactivateAvailable && (
                 <button
                   type="button"
                   disabled={!actionAuthorityFresh || privacy.data.state === "inactive"}
                   onClick={() => {
                     void onRunMutation({
                       action: t("action.deactivateShield"),
                       method: "POST",
                       path: "/api/v1/privacy/deactivate",
                       payload: {},
                     });
                   }}
                 >
                   {t("action.deactivateShield")}
                 </button>
               )}
               {accessMutationAvailable && (
                 <button
                   type="button"
-                  disabled={!actionAuthorityFresh || access.data.access_mode === "lan_https"}
+                  disabled={!actionAuthorityFresh}
                   onClick={() => {
                     void onRunMutation({
                       action: t("action.enableLanHttps"),
                       method: "PATCH",
                       path: "/api/v1/access",
                       payload: {desired_access: {access_mode: "lan_https"}},
                     });
                   }}
                 >
                   {t("action.enableLanHttps")}
@@ -2869,21 +2878,20 @@ function privacyActivationStatusKey(privacy: ApiPrivacyView): MessageKey {
     return "privacy.activationPartial";
   }
   if (privacy.state === "failed_local_authority") {
     return "privacy.activationFailed";
   }
   return "privacy.activationInactive";
 }
 
 function privacyPlaneRows(
   privacy: ApiPrivacyView,
-  access: ManagementViews["access"],
   locale: Locale,
   t: Translate,
 ): Array<{label: string; value: string}> {
   const privacyWithOptionalEffects = privacy as ApiPrivacyView & {
     privacy_effects?: unknown;
   };
   const effects = isCanonicalPrivacyEffectRegistry(
     privacyWithOptionalEffects.privacy_effects,
   )
     ? privacy.privacy_effects
@@ -2894,24 +2902,20 @@ function privacyPlaneRows(
         label: t("privacyAccess.effectsUnavailable"),
         value: t("privacyAccess.failClosed"),
       },
     ];
   }
   return [
     ...effects.map((effect) => ({
       label: privacyEffectLabel(effect.effect_id, t),
       value: privacyEffectStateLabel(effect.state, t),
     })),
-    {
-      label: t("privacyAccess.planeRemote"),
-      value: access.access_mode,
-    },
     {
       label: t("privacyAccess.planeShieldMode"),
       value: privacy.state,
     },
     {
       label: t("privacyAccess.planeTimer"),
       value: formatTimestamp(locale, privacy.updated_at),
     },
   ];
 }

## apps/admin/src/i18n.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/i18n.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.ts
index da60893..9c6b221 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/i18n.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.ts
@@ -349,20 +349,35 @@ const englishMessages = {
   "profiles.ready": "Encrypted export ready for browser handoff.",
   "profiles.retry": "Retry",
   "profiles.saveEncryptedCopy": "Save encrypted copy",
   "profiles.sectionCopy": "Choose an exact profile, review the prepared server text, then verify with a passkey.",
   "profiles.unavailable": "Profile data is unavailable until an authenticated Core session is current.",
   "profiles.verifyPasskey": "Verify passkey and continue",
   "profiles.verifying": "Verifying the passkey…",
   "reachy.noVoiceAdmin": "No administrative configuration by voice",
   "reachy.offlineAsr": "Offline ASR",
   "reachy.kicker": "Robot safety",
+  "reachyStatus.heading": "Reachy transport observation",
+  "reachyStatus.configured": "Transport configured",
+  "reachyStatus.transport": "Transport ready",
+  "reachyStatus.session": "Authenticated session available",
+  "reachyStatus.privacy": "Privacy authority closed",
+  "reachyStatus.notConfigured": "Transport not configured",
+  "reachyStatus.ready": "Transport and session observed ready",
+  "reachyStatus.privacyBlocked": "Blocked by privacy authority",
+  "reachyStatus.unavailable": "Readiness unverified",
+  "reachyStatus.degraded": "Transport degraded",
+  "reachyStatus.disclaimer": "This is an as-of Core observation. It does not verify audio, movement or a physical stop, and it does not authorize a gesture.",
+  "accessStatus.heading": "Owner access configuration",
+  "accessStatus.mode": "Access mode",
+  "accessStatus.loopback": "Loopback only",
+  "accessStatus.disclaimer": "This describes the composed owner app configuration, not a running-listener or network-reachability check. LAN access is not enabled.",
   "route.aiBudget": "AI & budget",
   "route.approvals": "Approvals",
   "route.audit": "Audit",
   "route.backups": "Backups",
   "route.family": "Family + memory",
   "route.home": "Home",
   "route.memory": "Memory",
   "route.peopleIdentity": "People & identity",
   "route.privacy": "Privacy",
   "route.privacyAccess": "Privacy & access",
@@ -810,20 +825,35 @@ const hindiMessages: Record<MessageKey, string> = {
   "profiles.ready": "एन्क्रिप्टेड निर्यात ब्राउज़र को सौंपने के लिए तैयार है।",
   "profiles.retry": "फिर प्रयास करें",
   "profiles.saveEncryptedCopy": "एन्क्रिप्टेड प्रति सहेजें",
   "profiles.sectionCopy": "सटीक प्रोफ़ाइल चुनें, सर्वर का तैयार पाठ देखें, फिर पासकी से सत्यापित करें।",
   "profiles.unavailable": "प्रमाणित Core सत्र वर्तमान होने तक प्रोफ़ाइल डेटा अनुपलब्ध है।",
   "profiles.verifyPasskey": "पासकी सत्यापित कर जारी रखें",
   "profiles.verifying": "पासकी सत्यापित हो रही है…",
   "reachy.noVoiceAdmin": "आवाज से कोई प्रशासनिक कॉन्फिगरेशन नहीं",
   "reachy.offlineAsr": "ऑफलाइन ASR",
   "reachy.kicker": "रोबोट सुरक्षा",
+  "reachyStatus.heading": "रीची कनेक्शन का अवलोकन",
+  "reachyStatus.configured": "कनेक्शन कॉन्फिगर किया गया",
+  "reachyStatus.transport": "कनेक्शन तैयार",
+  "reachyStatus.session": "प्रमाणित सत्र उपलब्ध",
+  "reachyStatus.privacy": "गोपनीयता अधिकार बंद",
+  "reachyStatus.notConfigured": "कनेक्शन कॉन्फिगर नहीं है",
+  "reachyStatus.ready": "कनेक्शन और सत्र तैयार देखे गए",
+  "reachyStatus.privacyBlocked": "गोपनीयता अधिकार द्वारा बंद",
+  "reachyStatus.unavailable": "तैयारी अपुष्ट है",
+  "reachyStatus.degraded": "कनेक्शन में समस्या है",
+  "reachyStatus.disclaimer": "यह उस समय Core का अवलोकन है। यह आवाज, गति या भौतिक रोक सत्यापित नहीं करता और किसी इशारे की अनुमति नहीं देता।",
+  "accessStatus.heading": "मालिक पहुंच कॉन्फिगरेशन",
+  "accessStatus.mode": "पहुंच का तरीका",
+  "accessStatus.loopback": "केवल इसी मशीन से पहुंच",
+  "accessStatus.disclaimer": "यह तैयार मालिक ऐप का कॉन्फिगरेशन बताता है, चालू नेटवर्क सेवा या नेटवर्क पहुंच की जांच नहीं। LAN पहुंच चालू नहीं है।",
   "route.aiBudget": "एआई और बजट",
   "route.approvals": "अनुमोदन",
   "route.audit": "ऑडिट",
   "route.backups": "बैकअप",
   "route.family": "परिवार और स्मृति",
   "route.home": "होम",
   "route.memory": "स्मृति",
   "route.peopleIdentity": "लोग और पहचान",
   "route.privacy": "गोपनीयता",
   "route.privacyAccess": "गोपनीयता और पहुंच",

## apps/admin/src/operational-status-cards.test.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/operational-status-cards.test.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/operational-status-cards.test.tsx
index e69de29..a9ca361 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/operational-status-cards.test.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/operational-status-cards.test.tsx
@@ -0,0 +1,188 @@
+import {act, cleanup, render, screen, waitFor, within} from "@testing-library/react";
+import {afterEach, describe, expect, it, vi} from "vitest";
+
+import {App, type AdminClient, type ManagementViews} from "./app";
+import {formatTimestampForLocale} from "./i18n";
+import referenceRouteStates from "../../../tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt?raw";
+
+const observedAt = "2026-09-21T08:09:10Z";
+
+function reachy(overrides: Partial<ManagementViews["reachy"]> = {}): ManagementViews["reachy"] {
+  return {
+    state: "degraded",
+    transport_configured: true,
+    transport_ready: false,
+    authenticated_session_available: true,
+    privacy_closed: true,
+    gesture_tests: [{gesture: "nod", display_text: "Nod once."}],
+    observed_at: observedAt,
+    ...overrides,
+  };
+}
+
+function fact(card: HTMLElement, label: string): HTMLElement {
+  const term = within(card).getByText(label, {selector: "dt"});
+  const definition = term.nextElementSibling;
+  expect(definition?.tagName).toBe("DD");
+  return definition as HTMLElement;
+}
+
+afterEach(() => {
+  cleanup();
+  window.history.replaceState(null, "", "/");
+});
+
+describe("independent operational status observations", () => {
+  it("keeps degraded Reachy and closed privacy visible without an offline response", () => {
+    window.history.replaceState(null, "", "/#/reachy-offline");
+    render(<App initialManagementViews={{reachy: reachy()}} />);
+
+    const card = screen.getByRole("article", {name: "Reachy transport observation"});
+    expect(within(card).getByText("Transport degraded")).toBeVisible();
+    expect(fact(card, "Transport configured")).toHaveTextContent(/^yes$/u);
+    expect(fact(card, "Transport ready")).toHaveTextContent(/^no$/u);
+    expect(fact(card, "Authenticated session available")).toHaveTextContent(/^yes$/u);
+    expect(fact(card, "Privacy authority closed")).toHaveTextContent(/^yes$/u);
+    expect(fact(card, "Observed at")).toHaveTextContent(formatTimestampForLocale("en", observedAt));
+    expect(within(card).getByText(/does not verify audio, movement or a physical stop/u)).toBeVisible();
+    expect(screen.queryByRole("button", {name: "Test safe gesture"})).not.toBeInTheDocument();
+  });
+
+  it("shows unknown Reachy facts in Hindi without treating them as negative or ready", () => {
+    window.history.replaceState(null, "", "/#/reachy-offline");
+    render(<App locale="hi" initialManagementViews={{reachy: reachy({
+      state: "unavailable", transport_ready: true,
+      authenticated_session_available: null, privacy_closed: null,
+    })}} />);
+
+    const card = screen.getByRole("article", {name: "रीची कनेक्शन का अवलोकन"});
+    expect(within(card).getByText("तैयारी अपुष्ट है")).toBeVisible();
+    expect(fact(card, "प्रमाणित सत्र उपलब्ध")).toHaveTextContent(/^अज्ञात$/u);
+    expect(fact(card, "गोपनीयता अधिकार बंद")).toHaveTextContent(/^अज्ञात$/u);
+    expect(within(card).getByText(formatTimestampForLocale("hi", observedAt))).toBeVisible();
+  });
+
+  it("retains a successful Reachy read when the offline endpoint fails", async () => {
+    window.history.replaceState(null, "", "/#/reachy-offline");
+    const client: AdminClient = {
+      isAuthenticated: () => true,
+      read: vi.fn(async (key: string) => {
+        if (key === "reachy") return reachy();
+        throw new Error("Owner API unavailable");
+      }) as AdminClient["read"],
+    };
+    render(<App adminClient={client} />);
+    const card = await screen.findByRole("article", {name: "Reachy transport observation"});
+    await waitFor(() => expect(screen.getAllByText("Owner API unavailable").length).toBeGreaterThan(0));
+    expect(within(card).getByText("Transport degraded")).toBeVisible();
+  });
+
+  it("keeps an advertised gesture disabled without fresh owner authority", () => {
+    window.history.replaceState(null, "", "/#/reachy-offline");
+    render(<App initialCapabilities={{
+      access_mode: "loopback", event_stream_paths: [], feature_manifest_available: false,
+      generated_at: observedAt, lan_https_available: false,
+      mutation_paths: ["/api/v1/reachy/gestures/{gesture}/test"],
+      owner_search_available: false, read_paths: ["/api/v1/reachy", "/api/v1/offline"],
+    }} initialManagementViews={{reachy: reachy(), offline: {
+      offline_asr_available: true, prompt_catalog_version: "guest-1",
+      prompt_tests: [{catalog_version: "guest-1", display_text: "Cloud STT consent prompt.",
+        language: "en", prompt_id: "guest_cloud_stt"}],
+      state: "ready", updated_at: observedAt,
+    }}} />);
+    expect(screen.getByRole("button", {name: "Test safe gesture"})).toBeDisabled();
+  });
+
+  it.each([
+    ["en", "Owner access configuration", "Loopback only", "Observed at"],
+    ["hi", "मालिक पहुंच कॉन्फिगरेशन", "केवल इसी मशीन से पहुंच", "अवलोकन का समय"],
+  ] as const)("shows %s access independently of unavailable privacy status", (locale, heading, mode, observed) => {
+    window.history.replaceState(null, "", "/#/privacy-access");
+    render(<App locale={locale} initialManagementViews={{access: {
+      access_mode: "loopback", lan_https: null, observed_at: observedAt,
+    }}} />);
+
+    const card = screen.getByRole("article", {name: heading});
+    expect(within(card).getByText(mode)).toBeVisible();
+    expect(fact(card, observed)).toHaveTextContent(formatTimestampForLocale(locale, observedAt));
+    expect(screen.queryByRole("button", {name: /Enable LAN HTTPS/u})).not.toBeInTheDocument();
+  });
+
+  it("retains a successful access read after the privacy request rejects", async () => {
+    window.history.replaceState(null, "", "/#/privacy-access");
+    let rejectPrivacy!: (error: Error) => void;
+    const privacy = new Promise<never>((_resolve, reject) => { rejectPrivacy = reject; });
+    const client: AdminClient = {
+      isAuthenticated: () => true,
+      read: vi.fn(async (key: string) => {
+        if (key === "access") return {
+          access_mode: "loopback", lan_https: null, observed_at: observedAt,
+        };
+        if (key === "privacy") return privacy;
+        return new Promise(() => {});
+      }) as AdminClient["read"],
+    };
+    render(<App adminClient={client} />);
+
+    const card = await screen.findByRole("article", {name: "Owner access configuration"});
+    expect(within(card).getByText("Loopback only")).toBeVisible();
+    expect(screen.queryByText("Owner API unavailable")).not.toBeInTheDocument();
+    await act(async () => { rejectPrivacy(new Error("Privacy status unavailable")); });
+    expect(await screen.findByText("Owner API unavailable")).toBeVisible();
+    expect(screen.queryByText("Privacy status unavailable")).not.toBeInTheDocument();
+    expect(within(card).getByText("Loopback only")).toBeVisible();
+    expect(fact(card, "Observed at")).toHaveTextContent(formatTimestampForLocale("en", observedAt));
+    expect(screen.queryByRole("button", {name: /Enable LAN HTTPS/u})).not.toBeInTheDocument();
+  });
+
+  it("keeps the degraded privacy/access reference aligned with normalized DOM", async () => {
+    window.history.replaceState(null, "", "/#/privacy-access");
+    const effects = ["p1.conversation_capture", "p2.tuntun_home_dispatch", "p3.camera_outcomes",
+      "p4.room_media_display", "p5.private_ai_desktop_robot", "p6.remote_plugin",
+      "shared_display_projection"] as const;
+    const client: AdminClient = {
+      isAuthenticated: () => true,
+      read: vi.fn(async (key: string) => {
+        if (key !== "overview") return new Promise(() => {});
+        return {active_profile_count: 0, consent_health: "ok",
+          generated_at: "2026-08-27T09:00:00Z", pending_operation_count: 0, profile_count: 0};
+      }) as AdminClient["read"],
+    };
+    render(<App adminClient={client} initialCapabilities={{
+      access_mode: "loopback", event_stream_paths: [], feature_manifest_available: false,
+      generated_at: "2026-08-27T09:00:00Z", lan_https_available: true,
+      mutation_paths: ["/api/v1/privacy/deactivate", "/api/v1/access"],
+      owner_search_available: true, read_paths: ["/api/v1/capabilities", "/api/v1/overview", "/api/v1/search"],
+    }} initialManagementViews={{
+      access: {access_mode: "loopback", lan_https: null, observed_at: "2026-08-27T09:00:00Z"},
+      privacy: {
+        edge_acknowledged: true, local_authority_closed: true,
+        missing_acknowledgements: ["outputs"], state: "degraded_local_blocked",
+        updated_at: "2026-08-27T09:00:03Z",
+        privacy_effects: effects.map((effect_id) => ({
+          acknowledged_at: effect_id === "shared_display_projection" ? null : "2026-08-27T09:00:02Z",
+          authority_revoked_at: "2026-08-27T09:00:00Z",
+          controller: effect_id === "shared_display_projection" ? "outputs" : "privacy_controller",
+          deadline_at: "2026-08-27T09:00:05Z", effect_id,
+          physically_verified_at: effect_id === "shared_display_projection" ? null : "2026-08-27T09:00:03Z",
+          privacy_generation: 42,
+          reason_code: effect_id === "shared_display_projection" ? "privacy_timeout" : "privacy_shield",
+          safe_message_id: `privacy.effect.${effect_id}`,
+          state: effect_id === "shared_display_projection" ? "unverified" : "physically_verified",
+          stop_requested_at: "2026-08-27T09:00:01Z",
+        })),
+      },
+    }} />);
+    await screen.findByText("Core evidence loaded");
+    const normalize = (text: string | null) => (text ?? "").replace(/\s+/gu, " ").trim();
+    const expected = (JSON.parse(referenceRouteStates) as Array<{
+      id: string; workspaceText: string; disabledButtons: string[];
+    }>).find((entry) => entry.id === "degraded");
+    const workspace = screen.getByRole("main");
+    expect(expected).toBeDefined();
+    expect(normalize(workspace.textContent).slice(0, 900)).toBe(expected?.workspaceText);
+    expect(Array.from(workspace.querySelectorAll("button:disabled"))
+      .map((button) => normalize(button.textContent)).sort((a, b) => a.localeCompare(b, "en")))
+      .toEqual(expected?.disabledButtons);
+  });
+});

## apps/admin/src/operational-status-cards.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/operational-status-cards.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/operational-status-cards.tsx
index e69de29..a95e1bb 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/operational-status-cards.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/operational-status-cards.tsx
@@ -0,0 +1,59 @@
+import type {ReactNode} from "react";
+
+import type {ManagementViews} from "./api/owner-console-client";
+import {formatTimestampForLocale, type Locale, type MessageKey} from "./i18n";
+
+type Translate = (key: MessageKey) => string;
+type Display = {locale: Locale; t: Translate};
+
+const reachyStates = {
+  not_configured: "reachyStatus.notConfigured",
+  ready: "reachyStatus.ready",
+  privacy_blocked: "reachyStatus.privacyBlocked",
+  unavailable: "reachyStatus.unavailable",
+  degraded: "reachyStatus.degraded",
+} as const satisfies Record<ManagementViews["reachy"]["state"], MessageKey>;
+
+function Field({label, children}: {label: string; children: ReactNode}) {
+  return <div><dt>{label}</dt><dd>{children}</dd></div>;
+}
+
+function observedBoolean(value: boolean | null, t: Translate): string {
+  return t(value === null ? "evidence.unknown" : value ? "common.yes" : "common.no");
+}
+
+export function ReachyStatusCard({reachy, locale, t}: Display & {
+  reachy: ManagementViews["reachy"];
+}) {
+  return (
+    <article className="management-card" aria-label={t("reachyStatus.heading")}>
+      <h3>{t("reachyStatus.heading")}</h3>
+      <p className={`state-pill ${reachy.state}`}>{t(reachyStates[reachy.state])}</p>
+      <dl className="detail-grid">
+        <Field label={t("reachyStatus.configured")}>{observedBoolean(reachy.transport_configured, t)}</Field>
+        <Field label={t("reachyStatus.transport")}>{observedBoolean(reachy.transport_ready, t)}</Field>
+        <Field label={t("reachyStatus.session")}>{observedBoolean(reachy.authenticated_session_available, t)}</Field>
+        <Field label={t("reachyStatus.privacy")}>{observedBoolean(reachy.privacy_closed, t)}</Field>
+        <Field label={t("evidence.observed")}>{formatTimestampForLocale(locale, reachy.observed_at)}</Field>
+      </dl>
+      <p className="muted-copy">{t("reachyStatus.disclaimer")}</p>
+      <p className="muted-copy">{t("evidence.lastChangeUnknown")}</p>
+    </article>
+  );
+}
+
+export function AccessStatusCard({access, locale, t}: Display & {
+  access: ManagementViews["access"];
+}) {
+  return (
+    <article className="management-card" aria-label={t("accessStatus.heading")}>
+      <h3>{t("accessStatus.heading")}</h3>
+      <dl className="detail-grid">
+        <Field label={t("accessStatus.mode")}>{t("accessStatus.loopback")}</Field>
+        <Field label={t("evidence.observed")}>{formatTimestampForLocale(locale, access.observed_at)}</Field>
+      </dl>
+      <p className="muted-copy">{t("accessStatus.disclaimer")}</p>
+      <p className="muted-copy">{t("evidence.lastChangeUnknown")}</p>
+    </article>
+  );
+}

## apps/core/src/tuntun_core/adapters/sqlcipher/owner_reachy_access_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_reachy_access_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_reachy_access_views.py
index e69de29..9851738 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_reachy_access_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_reachy_access_views.py
@@ -0,0 +1,231 @@
+"""Rollback-only owner reads of existing process-local Reachy/access facts."""
+
+from __future__ import annotations
+
+from datetime import UTC, datetime, timedelta
+from uuid import UUID
+
+from tuntun_contracts.policy import AdminSessionPrincipal
+from tuntun_contracts.ports import ClockPort
+from tuntun_core.adapters.reachy.current_session import (
+    CurrentReachySessionSnapshot,
+)
+from tuntun_core.api.operational_dtos import REACHY_GESTURE_TEST_REGISTRY, ReachyState
+from tuntun_core.api.operational_read_dtos import OwnerAccessStatusView, OwnerReachyStatusView
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.bootstrap.owner_reachy_access_sources import OwnerReachyAccessReadSources
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityObservation
+from tuntun_privacy_atomic import decode_word
+
+from .async_unit_of_work import AsyncUnitOfWorkFactory
+from .owner_provider_budget_views import OwnerMetadataAuthority
+
+_UNAVAILABLE = "owner_reachy_access_unavailable"
+_SESSION_ABSENT = "reachy_authenticated_session_unavailable"
+
+
+def _utc(value: datetime) -> datetime:
+    if type(value) is not datetime or value.utcoffset() != timedelta(0):
+        raise PermissionError(_UNAVAILABLE)
+    return value.astimezone(UTC)
+
+
+class OwnerReachyAccessReader:
+    def __init__(
+        self,
+        *,
+        household_id: UUID,
+        async_uow_factory: AsyncUnitOfWorkFactory,
+        clock: ClockPort,
+        authority: OwnerMetadataAuthority,
+        sources: OwnerReachyAccessReadSources,
+    ) -> None:
+        if (
+            type(household_id) is not UUID
+            or household_id.int == 0
+            or type(async_uow_factory) is not AsyncUnitOfWorkFactory
+            or not callable(getattr(clock, "now", None))
+            or not callable(getattr(authority, "require_current_in_uow", None))
+            or type(sources) is not OwnerReachyAccessReadSources
+        ):
+            raise TypeError("owner Reachy/access composition is incomplete")
+        sources.__post_init__()
+        self._household_id = household_id
+        self._factory = async_uow_factory
+        self._clock = clock
+        self._authority = authority
+        self._sources = sources
+
+    def _context(self, context: OwnerRequestContext) -> None:
+        if (
+            type(context) is not OwnerRequestContext
+            or type(context.principal) is not AdminSessionPrincipal
+        ):
+            raise TypeError("owner Reachy/access requires exact owner context")
+        principal = context.principal
+        AdminSessionPrincipal.model_validate(principal.model_dump(mode="python"), strict=True)
+        OwnerRequestContext(
+            principal=principal, lan_origin_generation=context.lan_origin_generation
+        )
+        for value in (principal.admin_session_id, principal.household_id, principal.subject_id):
+            if type(value) is not UUID or value.int == 0:
+                raise TypeError("owner Reachy/access requires exact principal UUIDs")
+        for version in (
+            principal.owner_generation,
+            principal.profile_version,
+            principal.session_version,
+        ):
+            if type(version) is not int or version < 1:
+                raise TypeError("owner Reachy/access requires exact principal versions")
+        for timestamp in (
+            principal.authenticated_at,
+            principal.idle_expires_at,
+            principal.absolute_expires_at,
+        ):
+            _utc(timestamp)
+        if principal.household_id != self._household_id or principal.access_mode != "loopback":
+            raise PermissionError(_UNAVAILABLE)
+
+    def _tick(self, context: OwnerRequestContext, previous: datetime | None) -> datetime:
+        now = _utc(self._clock.now())
+        principal = context.principal
+        if (previous is not None and now < previous) or not (
+            principal.authenticated_at
+            <= now
+            < min(principal.idle_expires_at, principal.absolute_expires_at)
+        ):
+            raise PermissionError(_UNAVAILABLE)
+        return now
+
+    async def _authorize(self, context: OwnerRequestContext, previous: datetime) -> datetime:
+        now = self._tick(context, previous)
+        async with self._factory() as uow:
+            current = await self._authority.require_current_in_uow(uow, context, now)
+            if type(current) is not OwnerRequestContext or current != context:
+                raise PermissionError(_UNAVAILABLE)
+            await uow.rollback()
+        return self._tick(context, now)
+
+    def _bracket(self) -> tuple[bool | None, PrivacyAuthorityObservation | None]:
+        supervisor = self._sources.supervisor
+        readiness: bool | None = None
+        if supervisor is not None:
+            try:
+                readiness = supervisor.ready
+            except Exception:
+                readiness = None
+            else:
+                if type(readiness) is not bool:
+                    raise RuntimeError(_UNAVAILABLE)
+        privacy = self._sources.privacy_authority
+        observation: PrivacyAuthorityObservation | None = None
+        if privacy is not None:
+            try:
+                observation = privacy.state_snapshot()
+            except Exception:
+                observation = None
+            else:
+                if (
+                    type(observation) is not PrivacyAuthorityObservation
+                    or type(observation.process_epoch) is not UUID
+                    or type(observation.closed) is not bool
+                    or type(observation.generation) is not int
+                    or observation.generation < 1
+                    or type(observation.raw_word) is not int
+                ):
+                    raise RuntimeError(_UNAVAILABLE)
+                try:
+                    closed, _, generation = decode_word(observation.raw_word)
+                except ValueError:
+                    raise RuntimeError(_UNAVAILABLE) from None
+                if closed != observation.closed or generation != observation.generation:
+                    raise RuntimeError(_UNAVAILABLE)
+        return readiness, observation
+
+    async def _snapshot(self) -> tuple[bool | None, CurrentReachySessionSnapshot | None]:
+        channel = self._sources.current_session
+        if channel is None:
+            return None, None
+        try:
+            token = await channel.snapshot()
+        except Exception as error:
+            if type(error) is RuntimeError and error.args == (_SESSION_ABSENT,):
+                return False, None
+            return None, None
+        if type(token) is not CurrentReachySessionSnapshot:
+            raise RuntimeError(_UNAVAILABLE)
+        return True, token
+
+    async def reachy(self, context: OwnerRequestContext) -> OwnerReachyStatusView:
+        self._context(context)
+        previous = self._tick(context, None)
+        for _ in range(2):
+            previous = await self._authorize(context, previous)
+            self._sources.__post_init__()
+            before = self._bracket()
+            available, token = await self._snapshot()
+            previous = self._tick(context, previous)
+            previous = await self._authorize(context, previous)
+            changed = False
+            channel = self._sources.current_session
+            if channel is not None and token is not None:
+                try:
+                    validated = await channel.revalidate(token)
+                except Exception as error:
+                    if type(error) is RuntimeError and error.args == (_SESSION_ABSENT,):
+                        changed = True
+                    else:
+                        available = None
+                else:
+                    if validated is not token:
+                        raise RuntimeError(_UNAVAILABLE)
+            elif available is False:
+                # There is no absence token: only a fresh snapshot proves absence.
+                final_available, _ = await self._snapshot()
+                changed = final_available is not False
+            previous = self._tick(context, previous)
+            after = self._bracket()
+            observed_at = self._tick(context, previous)
+            previous = observed_at
+            if changed or before != after:
+                continue
+            readiness, privacy = after
+            configured = self._sources.supervisor is not None
+            closed = None if privacy is None else privacy.closed
+            state: ReachyState
+            if not configured:
+                state = "not_configured"
+            elif readiness is False:
+                state = "degraded"
+            elif readiness is not True or available is not True or closed is None:
+                state = "unavailable"
+            else:
+                state = "privacy_blocked" if closed else "ready"
+            return OwnerReachyStatusView(
+                state=state,
+                transport_configured=configured,
+                transport_ready=readiness,
+                authenticated_session_available=available,
+                privacy_closed=closed,
+                gesture_tests=REACHY_GESTURE_TEST_REGISTRY,
+                observed_at=observed_at,
+            )
+        raise RuntimeError(_UNAVAILABLE)
+
+    async def access(self, context: OwnerRequestContext) -> OwnerAccessStatusView:
+        self._context(context)
+        previous = self._tick(context, None)
+        previous = await self._authorize(context, previous)
+        self._sources.__post_init__()
+        mode = self._sources.boundary.access_mode
+        previous = await self._authorize(context, previous)
+        if mode != "loopback":
+            raise RuntimeError(_UNAVAILABLE)
+        return OwnerAccessStatusView(
+            access_mode=mode,
+            lan_https=None,
+            observed_at=self._tick(context, previous),
+        )
+
+
+__all__ = ["OwnerReachyAccessReader"]

## apps/core/src/tuntun_core/api/operational_read_dtos.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/api/operational_read_dtos.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/operational_read_dtos.py
index e69de29..b181283 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/api/operational_read_dtos.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/operational_read_dtos.py
@@ -0,0 +1,76 @@
+from __future__ import annotations
+
+from datetime import datetime, timedelta
+from typing import Annotated, Final, Literal, Self
+
+from pydantic import AfterValidator, AwareDatetime, Field, model_validator
+from tuntun_core.api.dtos import OwnerApiModel
+from tuntun_core.api.operational_dtos import (
+    REACHY_GESTURE_TEST_REGISTRY,
+    ReachyGestureOptionView,
+    ReachyState,
+)
+
+
+def _require_utc(value: datetime) -> datetime:
+    if value.utcoffset() != timedelta(0):
+        raise ValueError("timestamp must be UTC")
+    return value
+
+
+type UtcDatetime = Annotated[AwareDatetime, AfterValidator(_require_utc)]
+
+
+class OwnerReachyStatusView(OwnerApiModel):
+    state: ReachyState
+    transport_configured: bool
+    transport_ready: bool | None
+    authenticated_session_available: bool | None
+    privacy_closed: bool | None
+    gesture_tests: Annotated[
+        tuple[ReachyGestureOptionView, ...],
+        Field(min_length=1, max_length=8),
+    ]
+    observed_at: UtcDatetime
+
+    @model_validator(mode="after")
+    def truthful_observed_state(self) -> Self:
+        if not self.transport_configured:
+            expected = "not_configured"
+            if self.transport_ready is not None or self.authenticated_session_available is not None:
+                raise ValueError("unconfigured transport facts must be absent")
+        elif self.transport_ready is False:
+            expected = "degraded"
+        elif (
+            self.transport_ready is not True
+            or self.authenticated_session_available is not True
+            or self.privacy_closed is None
+        ):
+            expected = "unavailable"
+        else:
+            expected = "privacy_blocked" if self.privacy_closed else "ready"
+        if self.state != expected:
+            raise ValueError("Reachy observed state is inconsistent")
+        if self.gesture_tests != REACHY_GESTURE_TEST_REGISTRY:
+            raise ValueError("Reachy gesture registry must be exact")
+        return self
+
+
+class OwnerAccessStatusView(OwnerApiModel):
+    access_mode: Literal["loopback"]
+    lan_https: None
+    observed_at: UtcDatetime
+
+
+OWNER_OPERATIONAL_READ_DTO_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
+    OwnerReachyStatusView,
+    OwnerAccessStatusView,
+)
+
+
+__all__ = (
+    "OWNER_OPERATIONAL_READ_DTO_MODELS",
+    "OwnerAccessStatusView",
+    "OwnerReachyStatusView",
+    "UtcDatetime",
+)

## apps/core/src/tuntun_core/api/owner_app.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/api/owner_app.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_app.py
index 0fea9a0..16b791e 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/api/owner_app.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_app.py
@@ -34,20 +34,22 @@ class OwnerAppDependencies:
 
     def __post_init__(self) -> None:
         if type(self.boundary) is not OwnerApiBoundaryConfig:
             raise TypeError("owner boundary configuration must be exact")
         if self.boundary.access_mode != "loopback":
             raise ValueError("only loopback owner application composition is available")
         if type(self.auth) is not OwnerAuthPorts:
             raise TypeError("owner authentication ports must be exact")
         if type(self.reads) is not OwnerReadPorts:
             raise TypeError("owner read ports must be exact")
+        if self.reads.bound_boundary is not None and self.reads.bound_boundary is not self.boundary:
+            raise ValueError("owner read boundary metadata must match the application boundary")
         if type(self.downloads) is not OwnerDownloadPorts:
             raise TypeError("owner download ports must be exact")
         if type(self.profile_mutations) is not OwnerProfileMutationPorts:
             raise TypeError("owner profile mutation ports must be exact")
         if type(self.status) is not OwnerStatusPorts:
             raise TypeError("owner status ports must be exact")
         if self.static is not None and type(self.static) is not AdminStaticBundle:
             raise TypeError("owner static bundle must be exact")
 
 

## apps/core/src/tuntun_core/api/owner_dto_registry.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/api/owner_dto_registry.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_dto_registry.py
index 149bc3b..d70e17f 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/api/owner_dto_registry.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_dto_registry.py
@@ -3,20 +3,21 @@ from __future__ import annotations
 from collections.abc import Iterable, Mapping
 from dataclasses import dataclass
 from types import MappingProxyType
 from typing import Final, Literal
 
 from tuntun_core.api import (
     auth_dtos,
     identity_memory_dtos,
     lifecycle_dtos,
     operational_dtos,
+    operational_read_dtos,
     owner_admin_dtos,
     profile_consent_dtos,
     provider_budget_read_dtos,
     search_dtos,
 )
 from tuntun_core.api.dtos import (
     DOMAIN_MUTATION_REQUEST_MODELS,
     PREEMPTIVE_PRIVACY_REQUEST_MODELS,
     AcceptedOperationView,
     BoundMutationRequest,
@@ -388,20 +389,21 @@ _CONCRETE_DTO_MODEL_SOURCES: Final[tuple[tuple[type[OwnerApiModel], ...], ...]]
     (
         auth_dtos.PasskeyAssertionApi,
         auth_dtos.PasskeyRegistrationApi,
     ),
     _owner_model_tuple(profile_consent_dtos.PROFILE_CONSENT_OWNER_DTO_MODELS),
     _owner_model_tuple(identity_memory_dtos.IDENTITY_MEMORY_PUBLIC_DTO_MODELS),
     _owner_model_tuple(owner_admin_dtos.OWNER_ADMIN_OWNER_DTO_MODELS),
     _owner_model_tuple(provider_budget_read_dtos.OWNER_PROVIDER_BUDGET_READ_DTO_MODELS),
     _owner_model_tuple(search_dtos.SEARCH_OWNER_DTO_MODELS),
     _owner_model_tuple(operational_dtos.OPERATIONAL_OWNER_DTO_MODELS),
+    _owner_model_tuple(operational_read_dtos.OWNER_OPERATIONAL_READ_DTO_MODELS),
     _owner_model_tuple(lifecycle_dtos.LIFECYCLE_PUBLIC_DTO_MODELS),
 )
 
 OWNER_API_CONCRETE_DTO_MODELS, OWNER_API_CONCRETE_DTO_MODELS_BY_NAME = _unique_model_registry(
     _flatten_model_sources(_CONCRETE_DTO_MODEL_SOURCES)
 )
 
 _ROUTE_TARGET_NAMES: Final[tuple[str, ...]] = _route_target_names()
 OWNER_API_ROUTE_DTO_MODELS, OWNER_API_ROUTE_DTO_MODELS_BY_NAME = _build_route_dto_registry(
     _ROUTE_TARGET_NAMES,

## apps/core/src/tuntun_core/api/owner_reads.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/api/owner_reads.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_reads.py
index a072afa..07ed343 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/api/owner_reads.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_reads.py
@@ -19,26 +19,23 @@ from tuntun_core.api.identity_memory_dtos import (
     MemoryListView,
     MemoryView,
     OpaqueAdminMemoryView,
 )
 from tuntun_core.api.lifecycle_dtos import (
     AuditFilter,
     AuditListView,
     BackupFilter,
     BackupListView,
 )
-from tuntun_core.api.operational_dtos import (
-    AccessConfigView,
-    OfflineCapabilityView,
-    PrivacyView,
-    ReachyView,
-)
+from tuntun_core.api.middleware import OwnerApiBoundaryConfig
+from tuntun_core.api.operational_dtos import OfflineCapabilityView, PrivacyView
+from tuntun_core.api.operational_read_dtos import OwnerAccessStatusView, OwnerReachyStatusView
 from tuntun_core.api.owner_admin_dtos import (
     ApprovalFilter,
     ApprovalListView,
     OwnerSearchFilter,
     OwnerSearchView,
 )
 from tuntun_core.api.owner_auth import OwnerRequestContext, revalidate_owner_request_context
 from tuntun_core.api.profile_consent_dtos import (
     ConsentListView,
     ConsentView,
@@ -71,24 +68,24 @@ def _parse_canonical_uuid_path(value: object) -> UUID:
 
 type CanonicalUuidPath = Annotated[UUID, BeforeValidator(_parse_canonical_uuid_path)]
 type OpaqueMemoryHandlePath = Annotated[
     str,
     Field(min_length=16, max_length=128, pattern=r"^memh_v1_[A-Za-z0-9_]+$"),
 ]
 
 type OverviewReader = Callable[[OwnerRequestContext], Awaitable[OverviewView]]
 type ProviderListReader = Callable[[OwnerRequestContext], Awaitable[OwnerProviderListView]]
 type BudgetReader = Callable[[OwnerRequestContext], Awaitable[OwnerBudgetView]]
-type ReachyReader = Callable[[OwnerRequestContext], Awaitable[ReachyView]]
+type ReachyReader = Callable[[OwnerRequestContext], Awaitable[OwnerReachyStatusView]]
 type OfflineCapabilityReader = Callable[[OwnerRequestContext], Awaitable[OfflineCapabilityView]]
 type PrivacyReader = Callable[[OwnerRequestContext], Awaitable[PrivacyView]]
-type AccessConfigReader = Callable[[OwnerRequestContext], Awaitable[AccessConfigView]]
+type AccessConfigReader = Callable[[OwnerRequestContext], Awaitable[OwnerAccessStatusView]]
 type PasskeyListReader = Callable[[OwnerRequestContext], Awaitable[PasskeyListView]]
 type ProfileReader = Callable[[OwnerRequestContext, UUID], Awaitable[ProfileView]]
 type ConsentListReader = Callable[[OwnerRequestContext, UUID], Awaitable[ConsentListView]]
 type EnrollmentReader = Callable[[OwnerRequestContext, UUID], Awaitable[EnrollmentView]]
 type MemoryReader = Callable[[OwnerRequestContext, str], Awaitable[MemoryView]]
 type BackupListReader = Callable[[OwnerRequestContext, BackupFilter], Awaitable[BackupListView]]
 type ProfileListReader = Callable[[OwnerRequestContext, ProfileFilter], Awaitable[ProfileListView]]
 type MemoryListReader = Callable[[OwnerRequestContext, MemoryFilter], Awaitable[MemoryListView]]
 type ApprovalListReader = Callable[
     [OwnerRequestContext, ApprovalFilter], Awaitable[ApprovalListView]
@@ -116,45 +113,53 @@ class OwnerReadPorts:
     consent_list_reader: ConsentListReader
     enrollment_reader: EnrollmentReader
     memory_reader: MemoryReader
     backup_list_reader: BackupListReader
     profile_list_reader: ProfileListReader
     memory_list_reader: MemoryListReader
     approval_list_reader: ApprovalListReader
     owner_search_reader: OwnerSearchReader
     search_status_reader: SearchStatusReader
     audit_list_reader: AuditListReader
+    bound_boundary: OwnerApiBoundaryConfig | None = None
 
     def __post_init__(self) -> None:
         for dependency in fields(self):
+            if dependency.name == "bound_boundary":
+                continue
             if not callable(getattr(self, dependency.name)):
                 raise TypeError("owner read ports must be callable")
+        if (
+            self.bound_boundary is not None
+            and type(self.bound_boundary) is not OwnerApiBoundaryConfig
+        ):
+            raise TypeError("owner read boundary metadata must be exact")
 
     async def overview(self, context: OwnerRequestContext) -> OverviewView:
         return await self.overview_reader(context)
 
     async def providers(self, context: OwnerRequestContext) -> OwnerProviderListView:
         return await self.provider_list_reader(context)
 
     async def budget(self, context: OwnerRequestContext) -> OwnerBudgetView:
         return await self.budget_reader(context)
 
-    async def reachy(self, context: OwnerRequestContext) -> ReachyView:
+    async def reachy(self, context: OwnerRequestContext) -> OwnerReachyStatusView:
         return await self.reachy_reader(context)
 
     async def offline(self, context: OwnerRequestContext) -> OfflineCapabilityView:
         return await self.offline_capability_reader(context)
 
     async def privacy(self, context: OwnerRequestContext) -> PrivacyView:
         return await self.privacy_reader(context)
 
-    async def access(self, context: OwnerRequestContext) -> AccessConfigView:
+    async def access(self, context: OwnerRequestContext) -> OwnerAccessStatusView:
         return await self.access_config_reader(context)
 
     async def passkeys(self, context: OwnerRequestContext) -> PasskeyListView:
         return await self.passkey_list_reader(context)
 
     async def profile(self, context: OwnerRequestContext, profile_id: UUID) -> ProfileView:
         return await self.profile_reader(context, profile_id)
 
     async def consents(self, context: OwnerRequestContext, profile_id: UUID) -> ConsentListView:
         return await self.consent_list_reader(context, profile_id)

## apps/core/src/tuntun_core/api/route_contract.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/api/route_contract.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/route_contract.py
index cb471c8..bf825e1 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/api/route_contract.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/route_contract.py
@@ -180,38 +180,38 @@ OWNER_API_V1_ROUTES: Final[tuple[OwnerApiRoute, ...]] = (
     _route("GET", "/providers", "Empty", "OwnerProviderListView"),
     _route("PATCH", "/providers/{provider}", "ProviderPatchRequest", "ProviderView"),
     _route(
         "POST",
         "/providers/{provider}/review",
         "ProviderReviewRequest",
         "ProviderReviewView",
     ),
     _route("GET", "/budget", "Empty", "OwnerBudgetView"),
     _route("PATCH", "/budget", "BudgetPatchRequest", "BudgetView"),
-    _route("GET", "/reachy", "Empty", "ReachyView"),
+    _route("GET", "/reachy", "Empty", "OwnerReachyStatusView"),
     _route(
         "POST",
         "/reachy/gestures/{gesture}/test",
         "GestureTestRequest",
         "AcceptedOperationView",
     ),
     _route("GET", "/offline", "Empty", "OfflineCapabilityView"),
     _route(
         "POST",
         "/offline/prompts/test",
         "OfflinePromptTestRequest",
         "AcceptedOperationView",
     ),
     _route("GET", "/privacy", "Empty", "PrivacyView"),
     _route("POST", "/privacy/activate", "PrivacyActivateRequest", "PrivacyView"),
     _route("POST", "/privacy/deactivate", "PrivacyDeactivateRequest", "PrivacyView"),
-    _route("GET", "/access", "Empty", "AccessConfigView"),
+    _route("GET", "/access", "Empty", "OwnerAccessStatusView"),
     _route("PATCH", "/access", "AccessConfigPatchRequest", "AccessConfigView"),
     _route("GET", "/audit", "AuditFilter", "AuditListView"),
     _route("POST", "/audit/verify", "AuditVerifyRequest", "AuditVerificationView"),
     _route("POST", "/audit/exports", "AuditExportRequest", "OneTimeDownloadView"),
     _route("GET", "/backups", "BackupFilter", "BackupListView"),
     _route("POST", "/backups", "BackupCreateRequest", "BackupView"),
     _route(
         "POST",
         "/backups/{backup_id}/verify",
         "BackupVerifyRequest",

## apps/core/src/tuntun_core/api/routes/owner_reads.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/api/routes/owner_reads.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/routes/owner_reads.py
index c12dac4..71f4cf2 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/api/routes/owner_reads.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/routes/owner_reads.py
@@ -13,26 +13,22 @@ from tuntun_core.api.identity_memory_dtos import (
     OpaqueAdminMemoryView,
 )
 from tuntun_core.api.lifecycle_dtos import (
     AuditEventSummaryView,
     AuditFilter,
     AuditListView,
     BackupFilter,
     BackupListView,
     BackupSummaryView,
 )
-from tuntun_core.api.operational_dtos import (
-    AccessConfigView,
-    OfflineCapabilityView,
-    PrivacyView,
-    ReachyView,
-)
+from tuntun_core.api.operational_dtos import OfflineCapabilityView, PrivacyView
+from tuntun_core.api.operational_read_dtos import OwnerAccessStatusView, OwnerReachyStatusView
 from tuntun_core.api.owner_admin_dtos import (
     ApprovalFilter,
     ApprovalListView,
     ApprovalSummaryView,
     OwnerConsoleCapabilitiesView,
     OwnerSearchFilter,
     OwnerSearchResultView,
     OwnerSearchView,
 )
 from tuntun_core.api.owner_auth import (
@@ -161,24 +157,26 @@ def register_owner_read_routes(app: FastAPI) -> None:
         request: Request,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
     ) -> OwnerBudgetView:
         await reject_owner_read_request_authority(request)
         ports = owner_read_ports_from_request(request)
         return await require_exact_owner_read_model(request, ports.budget, context, OwnerBudgetView)
 
     async def reachy(
         request: Request,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
-    ) -> ReachyView:
+    ) -> OwnerReachyStatusView:
         await reject_owner_read_request_authority(request)
         ports = owner_read_ports_from_request(request)
-        return await require_exact_owner_read_model(request, ports.reachy, context, ReachyView)
+        return await require_exact_owner_read_model(
+            request, ports.reachy, context, OwnerReachyStatusView
+        )
 
     async def offline(
         request: Request,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
     ) -> OfflineCapabilityView:
         await reject_owner_read_request_authority(request)
         ports = owner_read_ports_from_request(request)
         return await require_exact_owner_read_model(
             request,
             ports.offline,
@@ -190,25 +188,25 @@ def register_owner_read_routes(app: FastAPI) -> None:
         request: Request,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
     ) -> PrivacyView:
         await reject_owner_read_request_authority(request)
         ports = owner_read_ports_from_request(request)
         return await require_exact_owner_read_model(request, ports.privacy, context, PrivacyView)
 
     async def access(
         request: Request,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
-    ) -> AccessConfigView:
+    ) -> OwnerAccessStatusView:
         await reject_owner_read_request_authority(request)
         ports = owner_read_ports_from_request(request)
         return await require_exact_owner_read_model(
-            request, ports.access, context, AccessConfigView
+            request, ports.access, context, OwnerAccessStatusView
         )
 
     async def passkeys(
         request: Request,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
     ) -> PasskeyListView:
         await reject_owner_read_request_authority(request)
         ports = owner_read_ports_from_request(request)
         return await require_exact_owner_read_model(
             request,
@@ -404,42 +402,42 @@ def register_owner_read_routes(app: FastAPI) -> None:
         "/api/v1/budget",
         budget,
         methods=["GET"],
         response_model=OwnerBudgetView,
         name="owner_reads.budget",
     )
     app.add_api_route(
         "/api/v1/reachy",
         reachy,
         methods=["GET"],
-        response_model=ReachyView,
+        response_model=OwnerReachyStatusView,
         name="owner_reads.reachy",
     )
     app.add_api_route(
         "/api/v1/offline",
         offline,
         methods=["GET"],
         response_model=OfflineCapabilityView,
         name="owner_reads.offline",
     )
     app.add_api_route(
         "/api/v1/privacy",
         privacy,
         methods=["GET"],
         response_model=PrivacyView,
         name="owner_reads.privacy",
     )
     app.add_api_route(
         "/api/v1/access",
         access,
         methods=["GET"],
-        response_model=AccessConfigView,
+        response_model=OwnerAccessStatusView,
         name="owner_reads.access",
     )
     app.add_api_route(
         "/api/v1/credentials/passkeys",
         passkeys,
         methods=["GET"],
         response_model=PasskeyListView,
         name="owner_reads.passkeys",
     )
     app.add_api_route(

## apps/core/src/tuntun_core/bootstrap/container.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/bootstrap/container.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/container.py
index bd2b030..8783fe2 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/bootstrap/container.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/container.py
@@ -92,20 +92,21 @@ from tuntun_core.adapters.sqlcipher.subject_revocation_effect_repository import
 )
 from tuntun_core.adapters.sqlcipher.subject_revocation_outbox_repository import (
     SubjectRevocationOutboxRepository,
 )
 from tuntun_core.api.app import create_app
 from tuntun_core.api.dependencies import (
     CitationInspectionPort,
     ReadinessDependency,
     SimulatedGuestAppDependencies,
 )
+from tuntun_core.api.middleware import OwnerApiBoundaryConfig
 from tuntun_core.bootstrap.action_memory import (
     ActionMemoryRuntime,
     build_backup_external_action_provider,
     build_sqlcipher_action_memory_runtime,
     build_sqlcipher_lifecycle_external_action_provider,
     install_backup_external_action_provider,
     install_lifecycle_external_action_provider,
     require_backup_external_action_provider_ready,
     require_lifecycle_external_action_provider_ready,
 )
@@ -118,20 +119,21 @@ from tuntun_core.bootstrap.lifecycle import (
     start_identity_runtime,
 )
 from tuntun_core.bootstrap.local_presence import build_local_presence_service
 from tuntun_core.bootstrap.operational_views import (
     OperationalViews,
     build_production_operational_views,
 )
 from tuntun_core.bootstrap.owner_provider_budget_sources import (
     OwnerProviderBudgetReadSources,
 )
+from tuntun_core.bootstrap.owner_reachy_access_sources import OwnerReachyAccessReadSources
 from tuntun_core.bootstrap.timers import (
     FixedPromptPlayerPort,
     TimerRuntime,
     TimerRuntimeSupervisor,
     build_sqlcipher_timer_runtime,
     install_timer_action_provider,
 )
 from tuntun_core.config.paths import ApplicationPaths
 from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt, ProfileClass
 from tuntun_core.offline.actions import (
@@ -254,20 +256,21 @@ from tuntun_core.services.persona_builder import PersonaBuilder
 from tuntun_core.services.personalized_turn_context import (
     ActiveSessionContext,
     IdentityContextPort,
     PersonalizedTurnContextProvider,
     ProfileProjectionPort,
     ProviderTurnContext,
     SessionLanguageRegistry,
 )
 from tuntun_core.services.policy.action_registry import ActionRegistry
 from tuntun_core.services.policy.engine import PolicyEngine
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
 from tuntun_core.services.privacy.component_reconciliation import (
     ACK_NAMES,
     PrivacyComponentReconciler,
 )
 from tuntun_core.services.privacy.route_receipts import PrivacyRouteReceiptRepository
 from tuntun_core.services.providers.attempts import (
     AttemptRunner,
     AttemptTemplate,
     TransientProviderError,
 )
@@ -2177,20 +2180,35 @@ class ProductionContainer:
         if self.operational_views is None:
             raise RuntimeError("production_operational_views_not_configured")
         return self.operational_views
 
     def require_owner_provider_budget_read_sources(self) -> OwnerProviderBudgetReadSources:
         sources = self._owner_provider_budget_read_sources
         if type(sources) is not OwnerProviderBudgetReadSources:
             raise RuntimeError("production_owner_provider_budget_read_sources_not_configured")
         return sources
 
+    def owner_reachy_access_read_sources(
+        self, boundary: OwnerApiBoundaryConfig
+    ) -> OwnerReachyAccessReadSources:
+        privacy_authority = (
+            None if self.privacy_post_response is None else self.privacy_post_response.authority
+        )
+        if privacy_authority is not None and type(privacy_authority) is not PrivacyAuthorityStore:
+            raise TypeError("production owner privacy authority must be exact")
+        return OwnerReachyAccessReadSources(
+            boundary=boundary,
+            supervisor=self.reachy_transport_supervisor,
+            current_session=self.current_reachy_session,
+            privacy_authority=privacy_authority,
+        )
+
     @classmethod
     def build(
         cls,
         *,
         reachy: Any,
         sqlcipher_uow_factory: AsyncUnitOfWorkFactory,
         timer_prompt_player: FixedPromptPlayerPort,
         task1_identity_key_provider: Task1IdentityKeyProviderPort,
         clock: ClockPort,
         price_catalog: PriceCatalog,

## apps/core/src/tuntun_core/bootstrap/owner_mutations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/bootstrap/owner_mutations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
index 9828b59..34611f4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
@@ -19,20 +19,21 @@ from tuntun_core.api.profile_action_mapper import ProfileLifecycleActionMapper
 from tuntun_core.api.profile_mutations import OwnerProfileMutationPorts
 from tuntun_core.api.profile_results import OwnerProfileExportResults
 from tuntun_core.bootstrap.action_memory import (
     ActionMemoryRuntime,
     UuidFactory,
     require_lifecycle_external_action_provider_ready,
 )
 from tuntun_core.bootstrap.owner_provider_budget_sources import (
     OwnerProviderBudgetReadSources,
 )
+from tuntun_core.bootstrap.owner_reachy_access_sources import OwnerReachyAccessReadSources
 from tuntun_core.bootstrap.owner_read_views import build_owner_read_ports
 from tuntun_core.services.actions.executor import ActionMutationCoordinatorPort
 from tuntun_core.services.auth.local import LocalAuthenticationService
 from tuntun_core.services.auth.owner_passkeys import (
     ProductionOwnerPasskeyAuthService,
     build_production_owner_auth_ports,
 )
 from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
 from tuntun_core.services.identity.consent import ConsentService
 from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
@@ -70,37 +71,39 @@ class _HouseholdOwnerAuthority:
 def build_owner_profile_mutation_runtime(
     *,
     household_id: UUID,
     async_uow_factory: AsyncUnitOfWorkFactory,
     clock: ClockPort,
     keys: Task1IdentityKeyBundle,
     action_memory: ActionMemoryRuntime,
     authentication: LocalAuthenticationService,
     relying_party: WebAuthnRelyingParty,
     provider_budget_read_sources: OwnerProviderBudgetReadSources,
+    reachy_access_read_sources: OwnerReachyAccessReadSources,
 ) -> OwnerProfileMutationRuntime:
     """Compose the existing authenticated action path; never accept an AuthContext.
 
     The caller supplies the already-installed action/lifecycle and identity runtime.
     This builder performs no provider, Keychain, listener, or hardware operations.
     Auth ports and mutation revalidation share one production WebAuthn service;
     issued grants use the same key material as the identity/action runtime.
     """
     if (
         type(household_id) is not UUID
         or type(async_uow_factory) is not AsyncUnitOfWorkFactory
         or type(keys) is not Task1IdentityKeyBundle
         or type(action_memory) is not ActionMemoryRuntime
         or type(action_memory.child_memory_consents) is not ConsentService
         or type(authentication) is not LocalAuthenticationService
         or type(relying_party) is not WebAuthnRelyingParty
         or type(provider_budget_read_sources) is not OwnerProviderBudgetReadSources
+        or type(reachy_access_read_sources) is not OwnerReachyAccessReadSources
     ):
         raise TypeError("owner profile composition is incomplete")
     require_lifecycle_external_action_provider_ready(action_memory.action_provider_registry)
     ports = build_production_owner_auth_ports(
         uow_factory=async_uow_factory,
         clock=clock,
         relying_party=relying_party,
         local_authentication=authentication,
         binding_root=keys.action_parameters.root_key,
         binding_key_id=keys.action_parameters.key_id,
@@ -113,20 +116,21 @@ def build_owner_profile_mutation_runtime(
     reads = build_owner_read_ports(
         household_id=household_id,
         async_uow_factory=async_uow_factory,
         clock=clock,
         keys=keys,
         auth=ports,
         memory_queries=action_memory.memory_queries,
         action_proposals=action_memory.action_proposals,
         consents=action_memory.child_memory_consents,
         provider_budget_read_sources=provider_budget_read_sources,
+        reachy_access_read_sources=reachy_access_read_sources,
     )
     authority = _HouseholdOwnerAuthority(household_id, ports.sessions)
     ids = UuidFactory()
     profiles_mapper = ProfileLifecycleActionMapper(
         authority=authority,
         profile_crypto=ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id),
         commitments=action_memory.action_parameter_commitments,
         provenance=action_memory.action_provenance,
         sources=action_memory.local_action_sources,
         clock=clock,

## apps/core/src/tuntun_core/bootstrap/owner_reachy_access_sources.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/bootstrap/owner_reachy_access_sources.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_reachy_access_sources.py
index e69de29..bf71db3 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/bootstrap/owner_reachy_access_sources.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_reachy_access_sources.py
@@ -0,0 +1,45 @@
+"""Exact process-owned sources for authenticated owner status observations."""
+
+from __future__ import annotations
+
+from dataclasses import dataclass
+
+from tuntun_core.adapters.reachy.current_session import CurrentReachySessionChannel
+from tuntun_core.adapters.reachy.session import ReachyTransportSupervisorState
+from tuntun_core.api.middleware import OwnerApiBoundaryConfig
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
+
+
+@dataclass(frozen=True, slots=True, repr=False)
+class OwnerReachyAccessReadSources:
+    boundary: OwnerApiBoundaryConfig
+    supervisor: ReachyTransportSupervisorState | None
+    current_session: CurrentReachySessionChannel | None
+    privacy_authority: PrivacyAuthorityStore | None
+
+    def __post_init__(self) -> None:
+        if (
+            type(self.boundary) is not OwnerApiBoundaryConfig
+            or self.boundary.access_mode != "loopback"
+            or (self.supervisor is None) != (self.current_session is None)
+            or (
+                self.supervisor is not None
+                and type(self.supervisor) is not ReachyTransportSupervisorState
+            )
+            or (
+                self.current_session is not None
+                and type(self.current_session) is not CurrentReachySessionChannel
+            )
+            or (
+                self.privacy_authority is not None
+                and type(self.privacy_authority) is not PrivacyAuthorityStore
+            )
+        ):
+            raise TypeError("owner Reachy/access read sources require exact composition")
+        self.boundary.__post_init__()
+
+    def __repr__(self) -> str:
+        return "OwnerReachyAccessReadSources()"
+
+
+__all__ = ["OwnerReachyAccessReadSources"]

## apps/core/src/tuntun_core/bootstrap/owner_read_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/bootstrap/owner_read_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
index e3513a9..2b742a0 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
@@ -6,55 +6,59 @@ from uuid import UUID
 from tuntun_contracts.ports import ClockPort
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
 from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
 from tuntun_core.adapters.sqlcipher.owner_backup_views import SqlOwnerBackupReader
 from tuntun_core.adapters.sqlcipher.owner_consent_views import SqlOwnerConsentReader
 from tuntun_core.adapters.sqlcipher.owner_memory_views import SqlOwnerMemoryReader
 from tuntun_core.adapters.sqlcipher.owner_metadata_views import SqlOwnerMetadataReader
 from tuntun_core.adapters.sqlcipher.owner_provider_budget_views import (
     SqlOwnerProviderBudgetReader,
 )
+from tuntun_core.adapters.sqlcipher.owner_reachy_access_views import OwnerReachyAccessReader
 from tuntun_core.api.auth_dtos import PasskeyListView
 from tuntun_core.api.owner_auth import OwnerAuthPorts, OwnerRequestContext
 from tuntun_core.api.owner_reads import OwnerReadPorts
 from tuntun_core.services.actions.proposals import ActionProposalService
 from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService
 from tuntun_core.services.identity.consent import ConsentService
 from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
 
 from .owner_provider_budget_sources import OwnerProviderBudgetReadSources
+from .owner_reachy_access_sources import OwnerReachyAccessReadSources
 
 
 def build_owner_read_ports(
     *,
     household_id: UUID,
     async_uow_factory: AsyncUnitOfWorkFactory,
     clock: ClockPort,
     keys: Task1IdentityKeyBundle,
     auth: OwnerAuthPorts,
     memory_queries: LocalMemoryQueryService,
     action_proposals: ActionProposalService,
     consents: ConsentService,
     provider_budget_read_sources: OwnerProviderBudgetReadSources,
+    reachy_access_read_sources: OwnerReachyAccessReadSources,
 ) -> OwnerReadPorts:
     """Compose bounded owner reads over the installed auth and identity runtime."""
 
     if (
         type(household_id) is not UUID
         or type(async_uow_factory) is not AsyncUnitOfWorkFactory
         or not callable(getattr(clock, "now", None))
         or type(keys) is not Task1IdentityKeyBundle
         or type(auth) is not OwnerAuthPorts
         or type(memory_queries) is not LocalMemoryQueryService
         or type(action_proposals) is not ActionProposalService
         or type(consents) is not ConsentService
         or type(provider_budget_read_sources) is not OwnerProviderBudgetReadSources
+        or type(reachy_access_read_sources) is not OwnerReachyAccessReadSources
     ):
         raise TypeError("owner read composition is incomplete")
     service = auth.sessions
     if type(service) is not ProductionOwnerPasskeyAuthService or any(
         slot is not service
         for slot in (auth.login, auth.loopback_proofs, auth.step_up, auth.credentials)
     ):
         raise TypeError("owner read composition authority is incomplete")
 
     metadata = SqlOwnerMetadataReader(
@@ -88,45 +92,54 @@ def build_owner_read_ports(
         consents=consents,
     )
     provider_budget_reader = SqlOwnerProviderBudgetReader(
         household_id=household_id,
         async_uow_factory=async_uow_factory,
         clock=clock,
         authority=service,
         sources=provider_budget_read_sources,
     )
 
+    reachy_access_reader = OwnerReachyAccessReader(
+        household_id=household_id,
+        async_uow_factory=async_uow_factory,
+        clock=clock,
+        authority=service,
+        sources=reachy_access_read_sources,
+    )
+
     async def passkeys(context: OwnerRequestContext) -> PasskeyListView:
         if type(context) is not OwnerRequestContext or (
             context.principal.household_id != household_id
         ):
             raise PermissionError("owner_read_household_mismatch")
         return await service.passkeys(context)
 
     async def unavailable(*args: object) -> Never:
         del args
         raise PermissionError("owner_read_source_unavailable")
 
     return OwnerReadPorts(
         overview_reader=unavailable,
         provider_list_reader=provider_budget_reader.providers,
         budget_reader=provider_budget_reader.budget,
-        reachy_reader=unavailable,
+        reachy_reader=reachy_access_reader.reachy,
         offline_capability_reader=unavailable,
         privacy_reader=unavailable,
-        access_config_reader=unavailable,
+        access_config_reader=reachy_access_reader.access,
         passkey_list_reader=passkeys,
         profile_reader=metadata.profile,
         consent_list_reader=consent_reader.consents,
         enrollment_reader=metadata.enrollment,
         memory_reader=memories.memory,
         backup_list_reader=backups.backups,
         profile_list_reader=metadata.profiles,
         memory_list_reader=memories.memories,
         approval_list_reader=unavailable,
         owner_search_reader=unavailable,
         search_status_reader=unavailable,
         audit_list_reader=unavailable,
+        bound_boundary=reachy_access_read_sources.boundary,
     )
 
 
 __all__ = ("build_owner_read_ports",)

## docs/superpowers/plans/2026-09-21-owner-reachy-access-reads.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/docs/superpowers/plans/2026-09-21-owner-reachy-access-reads.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-21-owner-reachy-access-reads.md
index e69de29..ac811ac 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/docs/superpowers/plans/2026-09-21-owner-reachy-access-reads.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-21-owner-reachy-access-reads.md
@@ -0,0 +1,229 @@
+# Owner Reachy and Access Reads Implementation Plan
+
+> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Steps use checkbox syntax; disjoint tasks may run in parallel under the user's explicit instruction. Shared interfaces wait for review.
+
+**Goal:** Replace two unavailable owner-read ports with actual Reachy/access observations and independent EN/HI console views.
+
+**Architecture:** GET-only strict DTOs, a production-owned runtime source bundle,
+authenticated rollback-only readers and exact app-boundary binding. Existing
+mutation receipts and operational effect-time authorities stay unchanged.
+
+**Tech Stack:** Existing Python 3.12/Pydantic/SQLCipher and React/TypeScript;
+pytest/Vitest and installed tools only.
+
+## Global Constraints
+
+- No Git writes, installs, new dependencies, network, listeners, browser, installed database/Keychain, provider/robot/VPN operations, capture, signing or release actions.
+- Preserve the unique 331-path `owner-reachy-access` baseline, all prior accepted work and the empty Git index.
+- `ReachyView`, `AccessConfigView`, gesture POST, access PATCH, privacy/offline DTOs and all mutation receipts remain unchanged.
+- New observation datetimes are exact aware UTC; booleans are strict; missing evidence is explicit null, not false or ready.
+- Runtime facts use the same supervisor, channel, privacy authority and app boundary owned by production composition.
+- Owner authority checks use the existing passkey service; reads rollback and do not hold SQL transactions across channel-lock awaits.
+- No detached work, successful stubs, live probes, physical-readiness claims, or implied installed/home acceptance.
+- Full Phase 1 remains the goal; offline-ASR source lifecycle and the other remaining ports stay explicit work.
+
+Binding spec: `docs/superpowers/specs/2026-09-21-owner-reachy-access-read-design.md`.
+Reports: `.superpowers/sdd/owner-reachy-access-task-N-report.md`.
+Existing linked worktree: `Project_TunTun/.worktrees/live-cloud-production-composition`.
+No commit step is authorized; freeze baseline-relative diffs/hashes for review.
+
+### Task 1: GET contracts, app-boundary metadata and strict client
+
+**Files:**
+- Create `apps/core/src/tuntun_core/api/operational_read_dtos.py`.
+- Modify `apps/core/src/tuntun_core/api/owner_dto_registry.py`, `api/route_contract.py`, `api/owner_reads.py`, `api/routes/owner_reads.py`, `api/owner_app.py`.
+- Generate `packages/contracts/openapi/admin-v1.yaml`, `apps/admin/src/api/generated/admin-v1.ts`.
+- Modify `apps/admin/src/api/owner-console-client.ts` and its `.test.ts`.
+- Create `tests/contract/test_owner_operational_read_dtos.py`.
+- Modify affected GET expectations in `tests/contract/test_owner_api_contract.py`, `tests/contract/test_owner_admin_dtos.py`, `tests/contract/test_owner_operational_dtos.py`, and `tests/integration/api/test_owner_app_composition.py`.
+- Modify `tests/unit/admin/client-types.ts` and `owner-console-client-types.ts` only if generated types require GET fixture migration.
+
+**Interfaces:**
+```python
+class OwnerReachyStatusView(OwnerApiModel):
+    state: ReachyState
+    transport_configured: bool
+    transport_ready: bool | None
+    authenticated_session_available: bool | None
+    privacy_closed: bool | None
+    gesture_tests: tuple[ReachyGestureOptionView, ...]
+    observed_at: UtcDatetime
+
+class OwnerAccessStatusView(OwnerApiModel):
+    access_mode: Literal["loopback"]
+    lan_https: None
+    observed_at: UtcDatetime
+
+# Optional provenance metadata on the closed callable bundle:
+bound_boundary: OwnerApiBoundaryConfig | None = None
+```
+DTO field bounds/registry equality/state derivation are those in the spec.
+Use `OWNER_OPERATIONAL_READ_DTO_MODELS` to register only the two new models.
+GET uses these exact types; legacy mutation models remain separately registered.
+`OwnerAppDependencies` compares nonnull `reads.bound_boundary is boundary`.
+No source reads occur from DTO validation or app dependency construction.
+
+- [x] Write Python and client RED tests. Enumerate every meaningful state row
+  and illegal state/fact pairing, null-versus-omitted, strict bool, UTC timezone,
+  forbidden old fields, wrong gesture registry and malformed datetime cases.
+  Capture legacy schemas before editing and assert unchanged afterward.
+  ```python
+  def test_reachy_get_does_not_reuse_mutation_era_state():
+      from tuntun_core.api.route_contract import OWNER_API_V1_ROUTES
+      rows = {(r.method, r.path): r.response for r in OWNER_API_V1_ROUTES}
+      assert rows["GET", "/api/v1/reachy"] == "OwnerReachyStatusView"
+      assert rows["GET", "/api/v1/access"] == "OwnerAccessStatusView"
+      assert rows["PATCH", "/api/v1/access"] == "AccessConfigView"
+  ```
+  Add actual owner-app tests for matching identity, equal-but-distinct boundary
+  rejection, wrong-type provenance, ordinary null metadata and no auth bypass.
+- [x] Run intended RED via `.venv/bin/pytest tests/contract/test_owner_operational_read_dtos.py -q --tb=short` and focused Vitest client tests.
+- [x] Implement model state validator with this decision chain:
+  ```python
+  if not self.transport_configured:
+      expected = "not_configured"
+      if self.transport_ready is not None or self.authenticated_session_available is not None:
+          raise ValueError("unconfigured transport facts must be absent")
+  elif self.transport_ready is False:
+      expected = "degraded"
+  elif self.transport_ready is not True or self.authenticated_session_available is not True or self.privacy_closed is None:
+      expected = "unavailable"
+  else:
+      expected = "privacy_blocked" if self.privacy_closed else "ready"
+  if self.state != expected:
+      raise ValueError("Reachy observed state is inconsistent")
+  ```
+  Require exact presentation registry and UTC timestamp. Mirror the same closed
+  decision chain and key sets in TS; reuse actual existing canonical UTC parser.
+  Update route/port type annotations and model registry, not mutation paths.
+  Adapt `OwnerReadPorts.__post_init__` to validate metadata separately, retaining
+  callable validation for each actual reader. Add exact-boundary app check.
+- [x] Migrate GET-only `_Reads` fixtures in owner-app composition tests and
+  explicitly reject legacy results. Generate with
+  `.venv/bin/python scripts/generate_openapi.py --write` and
+  `node apps/admin/node_modules/openapi-typescript/bin/cli.js packages/contracts/openapi/admin-v1.yaml -o apps/admin/src/api/generated/admin-v1.ts`.
+- [x] GREEN: new/legacy operational DTO, owner API/admin contract suites,
+  owner-app composition and full owner-console-client Vitest file. Run scoped
+  Ruff/format/mypy, client ESLint and generator drift. UI typing may be pending
+  Task 3; name exact consumers instead of weakening new types. Freeze/report
+  and obtain independent spec/quality review before Task 2 production wiring.
+
+### Task 2: Actual runtime sources, authenticated readers and production wiring
+
+**Files:**
+- Create `apps/core/src/tuntun_core/bootstrap/owner_reachy_access_sources.py`.
+- Create `apps/core/src/tuntun_core/adapters/sqlcipher/owner_reachy_access_views.py`.
+- Modify `apps/core/src/tuntun_core/bootstrap/container.py`, `bootstrap/owner_read_views.py`, `bootstrap/owner_mutations.py`.
+- Create `tests/unit/api/test_owner_reachy_access_sources.py`, `tests/integration/storage/test_owner_reachy_access_views.py`, `tests/integration/test_owner_reachy_access_http.py`.
+- Migrate required source-bundle fixture arguments only in `tests/unit/api/test_owner_read_composition.py`, `test_owner_profile_composition.py`, `tests/integration/storage/test_owner_read_runtime.py`, `test_owner_profile_results.py`, `test_owner_profile_mutations.py`, `test_owner_memory_mutations.py`, and `tests/integration/test_owner_provider_budget_http.py`.
+- Extend `tests/integration/reachy/test_production_composition.py` with no-I/O source-identity composition test if that is the existing real container seam.
+
+**Interfaces:**
+```python
+@dataclass(frozen=True, slots=True, repr=False)
+class OwnerReachyAccessReadSources:
+    boundary: OwnerApiBoundaryConfig
+    supervisor: ReachyTransportSupervisorState | None
+    current_session: CurrentReachySessionChannel | None
+    privacy_authority: PrivacyAuthorityStore | None
+
+class OwnerReachyAccessReader:
+    def __init__(self, *, household_id: UUID,
+                 async_uow_factory: AsyncUnitOfWorkFactory, clock: ClockPort,
+                 authority: OwnerMetadataAuthority,
+                 sources: OwnerReachyAccessReadSources) -> None: ...
+    async def reachy(self, context: OwnerRequestContext) -> OwnerReachyStatusView: ...
+    async def access(self, context: OwnerRequestContext) -> OwnerAccessStatusView: ...
+
+# On ProductionContainer, source references from self only:
+def owner_reachy_access_read_sources(self, boundary: OwnerApiBoundaryConfig
+                                   ) -> OwnerReachyAccessReadSources: ...
+```
+Both builders gain required keyword `reachy_access_read_sources`. Production
+read bundle sets `bound_boundary=sources.boundary`, `reachy_reader=reader.reachy`
+and `access_config_reader=reader.access`; exactly seven other ports remain
+unavailable. No placeholder defaults or injectable replacement source set on
+`ProductionContainer.build`.
+
+- [x] First write source-bundle/read integration RED tests using real channel,
+  native synthetic privacy authority, synthetic DB/passkey authority and existing
+  UoW fixtures. Stage tests before production implementation. Initial cases:
+  ```python
+  result = await reader.reachy(context)
+  assert result.state == "degraded"
+  assert result.transport_ready is False
+  assert result.privacy_closed is True
+  assert result.observed_at == clock.now()
+  ```
+  Cover ready, absent transport/session/privacy, partial/wrong types, exact
+  boundary, unknown source errors, channel replacement/drain, privacy reopen
+  raw-word change, first retry recovery and repeated-change denial. No direct
+  writes to channel internals as evidence of a real transition.
+- [x] RED command: `.venv/bin/pytest tests/unit/api/test_owner_reachy_access_sources.py tests/integration/storage/test_owner_reachy_access_views.py -q --tb=short`.
+  A runtime interface-presence assertion can establish missing capability RED.
+- [x] Implement source bundle independently. Wait for Task 1 review before
+  reader/production integration. Reuse the concrete provider-reader context,
+  UTC/backwards-time and rollback/auth patterns without changing that reader.
+  Sequence initial owner auth; source bracket plus snapshot; terminal owner
+  auth/rollback; positive-token revalidate or resnapshot absence; final matching
+  privacy/raw-word/supervisor bracket and clock/expiry checks. Retry whole source
+  observation once on change. Generic read failures preserve route handling;
+  cancellation is never swallowed and there are no worker tasks or I/O probes.
+- [x] Add auth-before-source spy tests and real SQL revoked/expired/wrong-household,
+  expiry-during-rollback, non-UTC/backwards clock, cancellation, no-DML and no
+  decrypt/identity-body cases. Keep source observation errors distinct from
+  denied owner authority; no errors may return successful ready.
+- [x] Wire exact source references through container and required builder args.
+  Migrate the named fixtures only. Add actual authenticated P256/WebAuthn/DPoP
+  ASGI coverage, reusing existing provider HTTP/login helpers, showing degraded
+  plus privacy-closed and actual loopback configuration; revoke then require401.
+  Wrong app boundary must fail at construction, and sensitive owner routes
+  remain unmounted on Edge/production listeners in this increment.
+- [x] GREEN: source/read/HTTP tests plus migrated composition/storage fixture
+  suites and the existing synthetic installed Guest PTT regression. Run scoped
+  Ruff/format/strict mypy and `git diff --check`. Freeze/report and request
+  independent component review. Do not start any real services.
+
+### Task 3: Independent EN/HI operational views and final integration
+
+**Files:**
+- Modify `apps/admin/src/app.tsx`, `app.test.tsx`, `i18n.ts`, `i18n.test.ts`.
+- Create `apps/admin/src/operational-status-cards.tsx` and `.test.tsx` for the
+  two focused read-only cards.
+- Modify GET fixtures in `tests/e2e/phase1-management.spec.ts`,
+  `tests/e2e/privacy-access.spec.ts`, `tests/e2e/admin-a11y-localization.spec.ts` and the normalized
+  DOM snapshot `tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt`.
+
+**Interfaces:** consume generated `ManagementViews["reachy"]` and `["access"]`.
+Existing mutation callbacks and capability checks stay in `app.tsx`. No client or
+backend changes belong to this task.
+
+- [x] Write actual DOM RED tests: Reachy facts remain visible while offline503;
+  access facts remain visible while privacy503; degraded+closed shows both;
+  null session/privacy says unknown; observation time has its correct label;
+  EN/HI key completeness and existing mutation freshness/capability denial hold.
+- [x] Run focused Vitest RED. Render independent resource sections using existing
+  ResourceMessage/style conventions. Branch each resource on its own status.
+  Use localized state labels rather than raw codes, `common.unknown`-equivalent
+  text for null, and observation disclaimer. Retain registry/capability/freshness
+  gates for gesture/prompt/access/privacy buttons, never treating read success
+  as mutation permission. Preserve privacy effect list when privacy is loaded.
+- [x] Migrate GET fixtures and intentional normalized DOM snapshots. Run focused
+  GREEN, full `node ../../node_modules/vitest/vitest.mjs run` from `apps/admin`,
+  TypeScript `node node_modules/typescript/bin/tsc --noEmit -p apps/admin/tsconfig.json`,
+  full configured ESLint and private Vite build in a fresh mktemp directory.
+- [x] Obtain independent Task 3 review. Root runs one combined backend regression
+  gate covering Tasks1/2 and integration, final generator checks/statics and
+  preservation audit; freeze exact complete increment for final review.
+- [x] Final approval requires all component findings resolved, terminal tests,
+  current hashes and no unexplained baseline change. Update spec/plan/ledger
+  checkboxes only for proven work. Keep full Phase1/home goal active.
+
+## Plan self-review and execution
+
+Task1 owns contract/client/API files, Task2 owns runtime/reader/storage fixtures,
+Task3 owns UI/i18n/DOM fixtures. Task2 source-bundle tests can overlap Task1; its
+reader integration waits for accepted contract. Task3 waits for generated types.
+There is no Git commit, new worktree, install or live-system step. The existing
+linked worktree is verified; accepted prior suites are not restarted as baseline.
+Continue subagent-driven execution under the user's speed/parallelism preference.

## docs/superpowers/specs/2026-09-21-owner-reachy-access-read-design.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/docs/superpowers/specs/2026-09-21-owner-reachy-access-read-design.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-21-owner-reachy-access-read-design.md
index e69de29..4438983 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/docs/superpowers/specs/2026-09-21-owner-reachy-access-read-design.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-21-owner-reachy-access-read-design.md
@@ -0,0 +1,163 @@
+# Owner Reachy and access status reads
+
+## Purpose and authority
+
+Connect the existing authenticated owner console to real Reachy transport/session/
+privacy observations and the exact owner-app boundary configuration. This is a
+read-only Phase 1 increment, not installed-listener, robot, or home acceptance.
+Small projection and internal source-composition changes are covered by the
+user's preapproval. No new authority or mutation is added.
+
+The full Phase 1 goal remains unchanged. Offline ASR status is the next separate
+source-lifecycle increment: its existing model activation may create lock files,
+and usable-model verification requires noncapturing model initialization. It
+must not be folded into a GET or replaced with an always-ready manifest check.
+
+## Alternatives and selected approach
+
+1. **Selected:** separate GET DTOs with independent observed facts and UTC
+   `observed_at`, sharing actual process-owned sources and owner authorization.
+   This expresses missing evidence without inventing last-change timestamps.
+2. Reuse legacy mutation-era DTOs: rejected because their required `updated_at`
+   has no source, and Reachy's exclusive flags lose degraded-plus-privacy facts.
+3. Add persisted state history or live network probes: unnecessary for status
+   projection and would expand storage/runtime authority and implementation.
+
+Keep `ReachyView`, `AccessConfigView`, gesture POST, access PATCH, privacy DTOs,
+offline DTOs, and all mutation receipts unchanged. Only GET `/reachy` and GET
+`/access` receive new concrete response types; generated schema/client bindings
+and strict client validators move together.
+
+## Public contracts
+
+`OwnerReachyStatusView` in `api/operational_read_dtos.py` contains exactly:
+
+- `state`: `not_configured|ready|privacy_blocked|unavailable|degraded`.
+- `transport_configured`: strict boolean.
+- `transport_ready`: strict boolean or required null.
+- `authenticated_session_available`: strict boolean or required null.
+- `privacy_closed`: strict boolean or required null.
+- `gesture_tests`: the exact existing one-option presentation registry.
+- `observed_at`: strict aware UTC datetime, not a transition time.
+
+Apply the first matching row; preserve independent facts in every state:
+
+| Configured | Transport ready | Session available | Privacy closed | State |
+| --- | --- | --- | --- | --- |
+| false | null | null | any | not_configured |
+| true | false | any | any | degraded |
+| true | null | any | any | unavailable |
+| true | true | false/null | any | unavailable |
+| true | true | true | null | unavailable |
+| true | true | true | true | privacy_blocked |
+| true | true | true | false | ready |
+
+Unconfigured transport cannot carry transport/session observations. A closed
+privacy authority does not prove physical stop acknowledgement or mask a failure.
+Ready means only the observed transport latch, authenticated-session pointer and
+open privacy fact agreed; it does not attest hardware/audio/gesture performance.
+
+`OwnerAccessStatusView` contains exactly `access_mode: Literal["loopback"]`,
+`lan_https: None`, and `observed_at` with the same strict UTC rule. These are
+configuration facts for the composed app, not evidence that a listener is running
+or a configuration-change time. LAN remains unavailable in owner app/auth code.
+
+Both models inherit frozen, strict, extra-forbidden `OwnerApiModel`. No defaults
+may turn omitted facts into false/zero/current time. Legacy GET-shaped payloads
+must fail strict client validation. The configured gesture registry is display
+metadata, never an execution grant.
+
+## Source ownership and app binding
+
+New frozen, redacted `OwnerReachyAccessReadSources` in
+`bootstrap/owner_reachy_access_sources.py` owns references to:
+
+```python
+boundary: OwnerApiBoundaryConfig
+supervisor: ReachyTransportSupervisorState | None
+current_session: CurrentReachySessionChannel | None
+privacy_authority: PrivacyAuthorityStore | None
+```
+
+The existing privacy class is `PrivacyAuthorityStore`. Boundary is exact and loopback.
+Supervisor/channel must be both present or both absent; present concrete objects
+must have exact types. Privacy may be absent, producing unknown, not open.
+
+`ProductionContainer.owner_reachy_access_read_sources(boundary)` constructs this
+bundle only from its own exact supervisor/channel and privacy runtime authority.
+It performs no I/O or new source injection. Both owner runtime/read builders
+require `reachy_access_read_sources` and share the existing passkey service.
+
+`OwnerReadPorts` gains optional `bound_boundary` metadata, default null for
+generic/test bundles. Validate that metadata separately from the nineteen
+callable readers. Production builder always supplies `sources.boundary`.
+`OwnerAppDependencies` rejects a nonnull bound boundary that is not its exact
+boundary object. Thus production configuration cannot describe a different app,
+even if that app happens to have an equal-looking loopback mode.
+
+## Reader and concurrency
+
+`OwnerReachyAccessReader` in `adapters/sqlcipher/owner_reachy_access_views.py`
+accepts keyword-only `household_id`, `async_uow_factory`, `clock`, `authority`,
+and `sources`. It exposes async `reachy(context)` and `access(context)`.
+
+- Validate exact owner context/principal, UUIDs, versions, UTC clocks and the
+  configured household before touching runtime sources.
+- Use the existing `require_current_in_uow` owner authority inside rollback-only
+  async SQL transactions before source inspection and again after awaited work.
+  Never hold a transaction while awaiting the session-channel lock.
+- Reject backwards/non-UTC time, expired contexts, changed authority, malformed
+  composition and cancellation. Cancellation propagates unchanged.
+- Reachy brackets session snapshot/revalidation plus final authorization with
+  supervisor readiness and privacy epoch/raw-word observations. A changed
+  bracket/token causes one full observation retry; a second change fails closed
+  with the existing generic unavailable response.
+- Only `snapshot()`'s exact unavailable result proves session absence. A failed
+  `revalidate(old_token)` may mean replacement; retry, never translate it directly
+  into false. Re-sample initially absent session after awaited authorization.
+- Missing source produces null. An ordinary individual observation error may
+  produce null, but never a ready claim. Fail malformed source representations
+  closed. Do not expose object IDs, device/session identity, epoch/generation,
+  raw words, exception details or internal diagnostics.
+- Final UTC/expiry checks occur after all adapter awaits and rollback. Use the
+  completion timestamp of the stable observation. This remains an as-of status:
+  the route performs its existing additional owner revalidation before returning.
+  Do not claim an atomic lease across runtime components or future HTTP delivery.
+- No workers, detached tasks, probes, model activation, SQL DML, persistent state,
+  listener, credential access, recording, gestures, VPN or provider calls.
+
+## Console
+
+Show Reachy and offline resources independently so the still-unavailable offline
+reader cannot hide real Reachy facts. Show access separately when the privacy
+read is unavailable. English/Hindi labels distinguish configured transport,
+transport latch, authenticated session, privacy authority closed and unknown.
+Display `observed_at` as observation time and describe its bounded meaning.
+No raw state-code-only UI, false hardware readiness, or false physical-stop claim.
+
+Preserve prepared mutation/capability/authority-freshness gates. A successful
+read does not enable any mutation. No visual overhaul or browser run is required;
+use existing styles and synthetic DOM tests.
+
+## Acceptance
+
+- [x] Strict Python/TS state matrices, UTC/null/extra-field cases and legacy
+  mutation-schema compatibility pass; both generators have no drift.
+- [x] Real session-channel/privacy sources exercise absence, healthy, degraded,
+  closed/unknown privacy, replacement/drain and close/reopen generation races.
+- [x] Real synthetic SQL owner authority verifies revoked/expired/wrong-household
+  denial, rollback/no-DML and cancellation; no source access precedes auth.
+- [x] Production composition uses exact sources and rejects mismatched app
+  boundaries; authenticated in-memory ASGI reads return nontrivial source values.
+- [x] Independent EN/HI panels and unchanged prepared controls pass DOM tests;
+  affected/full console tests, typing, lint and private output build pass.
+- [x] Scoped Python tests/statics and independent component/final reviews pass;
+  original dirty paths are preserved. No Git/live/home acceptance is implied.
+
+## Design self-review
+
+The new GET contracts carry observations, not invented update history. Source
+ownership and app-boundary equality are explicit. No optional capability is
+enabled. Offline readiness has a distinct unresolved lifecycle, not a fake
+success source. The scope is two real GET connections through client/UI, with
+the rest of Phase 1 still open. Proceed under small-change preapproval.

## packages/contracts/openapi/admin-v1.yaml

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/packages/contracts/openapi/admin-v1.yaml b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/openapi/admin-v1.yaml
index 9e5dba8..4900563 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/packages/contracts/openapi/admin-v1.yaml
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/openapi/admin-v1.yaml
@@ -1459,31 +1459,31 @@ paths:
         '428':
           description: Exact action-bound step-up is required
           content:
             application/json:
               schema:
                 $ref: '#/components/schemas/tuntun_core.api.dtos.StepUpRequiredView'
   /api/v1/reachy:
     get:
       operationId: owner_get_reachy
       x-tuntun-request-dto: Empty
-      x-tuntun-response-dto: ReachyView
+      x-tuntun-response-dto: OwnerReachyStatusView
       security:
       - TuntunAuthorization: []
         TuntunDPoP: []
       responses:
         '200':
-          description: ReachyView
+          description: OwnerReachyStatusView
           content:
             application/json:
               schema:
-                $ref: '#/components/schemas/tuntun_core.api.operational_dtos.ReachyView'
+                $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerReachyStatusView'
   /api/v1/reachy/gestures/{gesture}/test:
     post:
       operationId: owner_post_reachy_gestures_by_gesture_test
       x-tuntun-request-dto: GestureTestRequest
       x-tuntun-response-dto: AcceptedOperationView
       security:
       - TuntunAuthorization: []
         TuntunDPoP: []
       requestBody:
         required: true
@@ -1641,31 +1641,31 @@ paths:
         '428':
           description: Exact action-bound step-up is required
           content:
             application/json:
               schema:
                 $ref: '#/components/schemas/tuntun_core.api.dtos.StepUpRequiredView'
   /api/v1/access:
     get:
       operationId: owner_get_access
       x-tuntun-request-dto: Empty
-      x-tuntun-response-dto: AccessConfigView
+      x-tuntun-response-dto: OwnerAccessStatusView
       security:
       - TuntunAuthorization: []
         TuntunDPoP: []
       responses:
         '200':
-          description: AccessConfigView
+          description: OwnerAccessStatusView
           content:
             application/json:
               schema:
-                $ref: '#/components/schemas/tuntun_core.api.operational_dtos.AccessConfigView'
+                $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerAccessStatusView'
     patch:
       operationId: owner_patch_access
       x-tuntun-request-dto: AccessConfigPatchRequest
       x-tuntun-response-dto: AccessConfigView
       security:
       - TuntunAuthorization: []
         TuntunDPoP: []
       requestBody:
         required: true
         content:
@@ -23001,20 +23001,115 @@ components:
           title: Updated At
           type: string
       required:
       - state
       - ready
       - privacy_blocked
       - gesture_tests
       - updated_at
       title: ReachyView
       type: object
+    tuntun_core.api.operational_read_dtos.OwnerAccessStatusView:
+      $defs:
+        UtcDatetime:
+          format: date-time
+          type: string
+      additionalProperties: false
+      properties:
+        access_mode:
+          const: loopback
+          title: Access Mode
+          type: string
+        lan_https:
+          title: Lan Https
+          type: 'null'
+        observed_at:
+          $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerAccessStatusView/$defs/UtcDatetime'
+      required:
+      - access_mode
+      - lan_https
+      - observed_at
+      title: OwnerAccessStatusView
+      type: object
+    tuntun_core.api.operational_read_dtos.OwnerReachyStatusView:
+      $defs:
+        DisplayText:
+          maxLength: 256
+          minLength: 1
+          type: string
+        ReachyGestureId:
+          const: nod
+          type: string
+        ReachyGestureOptionView:
+          additionalProperties: false
+          properties:
+            gesture:
+              $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerReachyStatusView/$defs/ReachyGestureId'
+            display_text:
+              $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerReachyStatusView/$defs/DisplayText'
+          required:
+          - gesture
+          - display_text
+          title: ReachyGestureOptionView
+          type: object
+        ReachyState:
+          enum:
+          - not_configured
+          - ready
+          - privacy_blocked
+          - unavailable
+          - degraded
+          type: string
+        UtcDatetime:
+          format: date-time
+          type: string
+      additionalProperties: false
+      properties:
+        state:
+          $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerReachyStatusView/$defs/ReachyState'
+        transport_configured:
+          title: Transport Configured
+          type: boolean
+        transport_ready:
+          anyOf:
+          - type: boolean
+          - type: 'null'
+          title: Transport Ready
+        authenticated_session_available:
+          anyOf:
+          - type: boolean
+          - type: 'null'
+          title: Authenticated Session Available
+        privacy_closed:
+          anyOf:
+          - type: boolean
+          - type: 'null'
+          title: Privacy Closed
+        gesture_tests:
+          items:
+            $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerReachyStatusView/$defs/ReachyGestureOptionView'
+          maxItems: 8
+          minItems: 1
+          title: Gesture Tests
+          type: array
+        observed_at:
+          $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerReachyStatusView/$defs/UtcDatetime'
+      required:
+      - state
+      - transport_configured
+      - transport_ready
+      - authenticated_session_available
+      - privacy_closed
+      - gesture_tests
+      - observed_at
+      title: OwnerReachyStatusView
+      type: object
     tuntun_core.api.owner_admin_dtos.ApprovalDecisionFields:
       additionalProperties: false
       properties:
         confirmed:
           const: true
           title: Confirmed
           type: boolean
       required:
       - confirmed
       title: ApprovalDecisionFields

## tests/contract/test_owner_api_contract.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/contract/test_owner_api_contract.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_api_contract.py
index 85941c4..48caebe 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/contract/test_owner_api_contract.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_api_contract.py
@@ -156,38 +156,38 @@ EXPECTED_OWNER_API_V1_ROUTES: tuple[tuple[str, str, str, str], ...] = (
     ("GET", "/api/v1/providers", "Empty", "OwnerProviderListView"),
     ("PATCH", "/api/v1/providers/{provider}", "ProviderPatchRequest", "ProviderView"),
     (
         "POST",
         "/api/v1/providers/{provider}/review",
         "ProviderReviewRequest",
         "ProviderReviewView",
     ),
     ("GET", "/api/v1/budget", "Empty", "OwnerBudgetView"),
     ("PATCH", "/api/v1/budget", "BudgetPatchRequest", "BudgetView"),
-    ("GET", "/api/v1/reachy", "Empty", "ReachyView"),
+    ("GET", "/api/v1/reachy", "Empty", "OwnerReachyStatusView"),
     (
         "POST",
         "/api/v1/reachy/gestures/{gesture}/test",
         "GestureTestRequest",
         "AcceptedOperationView",
     ),
     ("GET", "/api/v1/offline", "Empty", "OfflineCapabilityView"),
     (
         "POST",
         "/api/v1/offline/prompts/test",
         "OfflinePromptTestRequest",
         "AcceptedOperationView",
     ),
     ("GET", "/api/v1/privacy", "Empty", "PrivacyView"),
     ("POST", "/api/v1/privacy/activate", "PrivacyActivateRequest", "PrivacyView"),
     ("POST", "/api/v1/privacy/deactivate", "PrivacyDeactivateRequest", "PrivacyView"),
-    ("GET", "/api/v1/access", "Empty", "AccessConfigView"),
+    ("GET", "/api/v1/access", "Empty", "OwnerAccessStatusView"),
     ("PATCH", "/api/v1/access", "AccessConfigPatchRequest", "AccessConfigView"),
     ("GET", "/api/v1/audit", "AuditFilter", "AuditListView"),
     ("POST", "/api/v1/audit/verify", "AuditVerifyRequest", "AuditVerificationView"),
     ("POST", "/api/v1/audit/exports", "AuditExportRequest", "OneTimeDownloadView"),
     ("GET", "/api/v1/backups", "BackupFilter", "BackupListView"),
     ("POST", "/api/v1/backups", "BackupCreateRequest", "BackupView"),
     (
         "POST",
         "/api/v1/backups/{backup_id}/verify",
         "BackupVerifyRequest",

## tests/contract/test_owner_operational_dtos.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/contract/test_owner_operational_dtos.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_operational_dtos.py
index 4cc8738..7c6342a 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/contract/test_owner_operational_dtos.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_operational_dtos.py
@@ -5,38 +5,38 @@ import importlib
 from datetime import UTC, datetime
 from types import ModuleType
 from typing import cast
 from uuid import UUID
 
 import pytest
 from pydantic import ValidationError
 from tuntun_contracts.base import ContractModel
 
 TARGET_OPERATIONAL_ROWS = (
-    ("GET", "/api/v1/reachy", "Empty", "ReachyView"),
+    ("GET", "/api/v1/reachy", "Empty", "OwnerReachyStatusView"),
     (
         "POST",
         "/api/v1/reachy/gestures/{gesture}/test",
         "GestureTestRequest",
         "AcceptedOperationView",
     ),
     ("GET", "/api/v1/offline", "Empty", "OfflineCapabilityView"),
     (
         "POST",
         "/api/v1/offline/prompts/test",
         "OfflinePromptTestRequest",
         "AcceptedOperationView",
     ),
     ("GET", "/api/v1/privacy", "Empty", "PrivacyView"),
     ("POST", "/api/v1/privacy/activate", "PrivacyActivateRequest", "PrivacyView"),
     ("POST", "/api/v1/privacy/deactivate", "PrivacyDeactivateRequest", "PrivacyView"),
-    ("GET", "/api/v1/access", "Empty", "AccessConfigView"),
+    ("GET", "/api/v1/access", "Empty", "OwnerAccessStatusView"),
     ("PATCH", "/api/v1/access", "AccessConfigPatchRequest", "AccessConfigView"),
 )
 
 SERVER_OWNED_AUTHORITY_FIELDS = frozenset(
     {
         "action_binding",
         "action_name",
         "actor_subject_id",
         "audience_authority",
         "consent_generation",
@@ -257,38 +257,56 @@ def _valid_payloads(operational_dtos: ModuleType) -> dict[str, dict[str, object]
     }
 
 
 def test_operational_slice_route_rows_are_exact_and_stop_before_audit() -> None:
     rows = _route_rows()
     start = rows.index(TARGET_OPERATIONAL_ROWS[0])
     end = rows.index(("GET", "/api/v1/audit", "AuditFilter", "AuditListView"))
     assert rows[start:end] == TARGET_OPERATIONAL_ROWS
 
 
-def test_operational_route_dtos_cover_exact_route_contract_names_without_duplicates() -> None:
+def test_current_operational_route_names_and_legacy_registry_are_exact() -> None:
     operational_dtos = _operational_dtos()
     expected_names = (
         "ReachyView",
         "GestureTestRequest",
         "AcceptedOperationView",
         "OfflineCapabilityView",
         "OfflinePromptTestRequest",
         "PrivacyView",
         "PrivacyActivateRequest",
         "PrivacyDeactivateRequest",
         "AccessConfigView",
         "AccessConfigPatchRequest",
     )
     route_names = {row[2] for row in TARGET_OPERATIONAL_ROWS if row[2] != "Empty"} | {
         row[3] for row in TARGET_OPERATIONAL_ROWS if row[3] not in {"204", "Empty"}
     }
-    assert route_names == set(expected_names)
+    assert route_names == {
+        "OwnerReachyStatusView",
+        "GestureTestRequest",
+        "AcceptedOperationView",
+        "OfflineCapabilityView",
+        "OfflinePromptTestRequest",
+        "PrivacyView",
+        "PrivacyActivateRequest",
+        "PrivacyDeactivateRequest",
+        "OwnerAccessStatusView",
+        "AccessConfigPatchRequest",
+        "AccessConfigView",
+    }
+    read_dtos = _module("tuntun_core.api.operational_read_dtos")
+    registry = _module("tuntun_core.api.owner_dto_registry")
+    for name in ("OwnerReachyStatusView", "OwnerAccessStatusView"):
+        assert registry.OWNER_API_ROUTE_DTO_MODELS_BY_NAME[name] is getattr(read_dtos, name)
+
+    # The legacy registry remains exact even though the two GETs use new DTOs.
     assert set(expected_names) <= set(operational_dtos.__all__)
 
     routed_models = operational_dtos.OPERATIONAL_ROUTE_DTO_MODELS
     assert type(routed_models) is tuple
     assert tuple(model.__name__ for model in routed_models) == expected_names
     assert len(routed_models) == len(set(routed_models)) == len(expected_names)
     assert {getattr(operational_dtos, name) for name in expected_names} == set(routed_models)
     assert routed_models.count(operational_dtos.AcceptedOperationView) == 1
     assert routed_models.count(operational_dtos.PrivacyActivateRequest) == 1
     assert routed_models.count(operational_dtos.PrivacyDeactivateRequest) == 1

## tests/contract/test_owner_operational_read_dtos.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/contract/test_owner_operational_read_dtos.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_operational_read_dtos.py
index e69de29..e8eba09 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/contract/test_owner_operational_read_dtos.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_operational_read_dtos.py
@@ -0,0 +1,326 @@
+from __future__ import annotations
+
+import hashlib
+import json
+from datetime import UTC, datetime, timedelta, timezone
+from typing import Any
+
+import pytest
+from pydantic import ValidationError
+from tuntun_core.api.operational_dtos import AccessConfigView, ReachyView
+
+_OBSERVED_AT = datetime(2026, 9, 21, 4, 30, tzinfo=UTC)
+_STATES = (
+    "not_configured",
+    "ready",
+    "privacy_blocked",
+    "unavailable",
+    "degraded",
+)
+
+
+def _reachy_payload(**overrides: object) -> dict[str, object]:
+    from tuntun_core.api.operational_dtos import REACHY_GESTURE_TEST_REGISTRY
+
+    payload: dict[str, object] = {
+        "state": "ready",
+        "transport_configured": True,
+        "transport_ready": True,
+        "authenticated_session_available": True,
+        "privacy_closed": False,
+        "gesture_tests": REACHY_GESTURE_TEST_REGISTRY,
+        "observed_at": _OBSERVED_AT,
+    }
+    payload.update(overrides)
+    return payload
+
+
+@pytest.mark.parametrize(
+    (
+        "state",
+        "transport_configured",
+        "transport_ready",
+        "authenticated_session_available",
+        "privacy_closed",
+    ),
+    (
+        ("not_configured", False, None, None, None),
+        ("not_configured", False, None, None, False),
+        ("not_configured", False, None, None, True),
+        ("degraded", True, False, None, None),
+        ("degraded", True, False, False, True),
+        ("degraded", True, False, True, False),
+        ("unavailable", True, None, None, None),
+        ("unavailable", True, None, True, True),
+        ("unavailable", True, True, False, False),
+        ("unavailable", True, True, None, True),
+        ("unavailable", True, True, True, None),
+        ("privacy_blocked", True, True, True, True),
+        ("ready", True, True, True, False),
+    ),
+)
+def test_reachy_status_accepts_every_meaningful_first_matching_state_row(
+    state: str,
+    transport_configured: bool,
+    transport_ready: bool | None,
+    authenticated_session_available: bool | None,
+    privacy_closed: bool | None,
+) -> None:
+    from tuntun_core.api.operational_read_dtos import OwnerReachyStatusView
+
+    view = OwnerReachyStatusView.model_validate(
+        _reachy_payload(
+            state=state,
+            transport_configured=transport_configured,
+            transport_ready=transport_ready,
+            authenticated_session_available=authenticated_session_available,
+            privacy_closed=privacy_closed,
+        )
+    )
+
+    assert view.state == state
+    assert view.transport_ready is transport_ready
+    assert view.authenticated_session_available is authenticated_session_available
+    assert view.privacy_closed is privacy_closed
+    assert view.observed_at == _OBSERVED_AT
+
+
+@pytest.mark.parametrize(
+    (
+        "expected_state",
+        "transport_configured",
+        "transport_ready",
+        "authenticated_session_available",
+        "privacy_closed",
+    ),
+    (
+        ("not_configured", False, None, None, True),
+        ("degraded", True, False, True, True),
+        ("unavailable", True, None, True, False),
+        ("unavailable", True, True, False, True),
+        ("unavailable", True, True, True, None),
+        ("privacy_blocked", True, True, True, True),
+        ("ready", True, True, True, False),
+    ),
+)
+def test_reachy_status_rejects_every_illegal_state_for_observed_facts(
+    expected_state: str,
+    transport_configured: bool,
+    transport_ready: bool | None,
+    authenticated_session_available: bool | None,
+    privacy_closed: bool | None,
+) -> None:
+    from tuntun_core.api.operational_read_dtos import OwnerReachyStatusView
+
+    for wrong_state in set(_STATES) - {expected_state}:
+        with pytest.raises(ValidationError, match="inconsistent"):
+            OwnerReachyStatusView.model_validate(
+                _reachy_payload(
+                    state=wrong_state,
+                    transport_configured=transport_configured,
+                    transport_ready=transport_ready,
+                    authenticated_session_available=authenticated_session_available,
+                    privacy_closed=privacy_closed,
+                )
+            )
+
+
+@pytest.mark.parametrize(
+    ("transport_ready", "authenticated_session_available"),
+    ((False, None), (True, None), (None, False), (None, True)),
+)
+def test_unconfigured_reachy_transport_rejects_transport_or_session_facts(
+    transport_ready: bool | None,
+    authenticated_session_available: bool | None,
+) -> None:
+    from tuntun_core.api.operational_read_dtos import OwnerReachyStatusView
+
+    with pytest.raises(ValidationError, match="unconfigured transport facts"):
+        OwnerReachyStatusView.model_validate(
+            _reachy_payload(
+                state="not_configured",
+                transport_configured=False,
+                transport_ready=transport_ready,
+                authenticated_session_available=authenticated_session_available,
+            )
+        )
+
+
+def test_reachy_status_requires_exact_fields_strict_booleans_and_gesture_registry() -> None:
+    from tuntun_core.api.operational_read_dtos import OwnerReachyStatusView
+
+    required_nullable = (
+        "transport_ready",
+        "authenticated_session_available",
+        "privacy_closed",
+    )
+    for field_name in required_nullable:
+        payload = _reachy_payload()
+        del payload[field_name]
+        with pytest.raises(ValidationError, match=field_name):
+            OwnerReachyStatusView.model_validate(payload)
+
+    for field_name in (
+        "transport_configured",
+        "transport_ready",
+        "authenticated_session_available",
+        "privacy_closed",
+    ):
+        for non_bool in (0, 1, "false", "true"):
+            with pytest.raises(ValidationError, match=field_name):
+                OwnerReachyStatusView.model_validate(_reachy_payload(**{field_name: non_bool}))
+
+    invalid_registries: tuple[object, ...] = (
+        (),
+        ({"gesture": "nod", "display_text": "Wrong label."},),
+        ({"gesture": "nod", "display_text": "Nod once."},) * 2,
+        ({"gesture": "wave", "display_text": "Nod once."},),
+    )
+    for gesture_tests in invalid_registries:
+        with pytest.raises(ValidationError):
+            OwnerReachyStatusView.model_validate(_reachy_payload(gesture_tests=gesture_tests))
+
+    for legacy_field in ("ready", "privacy_blocked", "updated_at"):
+        with pytest.raises(ValidationError, match=legacy_field):
+            OwnerReachyStatusView.model_validate(_reachy_payload(**{legacy_field: False}))
+
+
+@pytest.mark.parametrize(
+    "timestamp",
+    (
+        datetime(2026, 9, 21, 4, 30),
+        datetime(2026, 9, 21, 12, 30, tzinfo=timezone(timedelta(hours=8))),
+    ),
+)
+def test_operational_read_models_reject_non_utc_datetime_objects(timestamp: datetime) -> None:
+    from tuntun_core.api.operational_read_dtos import OwnerAccessStatusView, OwnerReachyStatusView
+
+    with pytest.raises(ValidationError, match="UTC|timezone-aware"):
+        OwnerReachyStatusView.model_validate(_reachy_payload(observed_at=timestamp))
+    with pytest.raises(ValidationError, match="UTC|timezone-aware"):
+        OwnerAccessStatusView(
+            access_mode="loopback",
+            lan_https=None,
+            observed_at=timestamp,
+        )
+
+
+@pytest.mark.parametrize(
+    "timestamp",
+    (
+        "2026-09-21T04:30:00",
+        "2026-09-21T12:30:00+08:00",
+        "2026-02-30T04:30:00Z",
+        "not-a-time",
+    ),
+)
+def test_operational_read_models_reject_malformed_or_non_utc_json_datetime(
+    timestamp: str,
+) -> None:
+    from tuntun_core.api.operational_read_dtos import OwnerAccessStatusView, OwnerReachyStatusView
+
+    reachy = _reachy_payload(observed_at=timestamp)
+    reachy["gesture_tests"] = [{"gesture": "nod", "display_text": "Nod once."}]
+    with pytest.raises(ValidationError):
+        OwnerReachyStatusView.model_validate_json(json.dumps(reachy))
+    with pytest.raises(ValidationError):
+        OwnerAccessStatusView.model_validate_json(
+            json.dumps(
+                {
+                    "access_mode": "loopback",
+                    "lan_https": None,
+                    "observed_at": timestamp,
+                }
+            )
+        )
+
+
+def test_access_status_is_exact_loopback_observation_with_required_null() -> None:
+    from tuntun_core.api.operational_read_dtos import OwnerAccessStatusView
+
+    view = OwnerAccessStatusView(
+        access_mode="loopback",
+        lan_https=None,
+        observed_at=_OBSERVED_AT,
+    )
+    assert view.model_dump(mode="json") == {
+        "access_mode": "loopback",
+        "lan_https": None,
+        "observed_at": "2026-09-21T04:30:00Z",
+    }
+
+    invalid_payloads: tuple[dict[str, Any], ...] = (
+        {"access_mode": "lan_https", "lan_https": None, "observed_at": _OBSERVED_AT},
+        {"access_mode": "loopback", "observed_at": _OBSERVED_AT},
+        {
+            "access_mode": "loopback",
+            "lan_https": {},
+            "observed_at": _OBSERVED_AT,
+        },
+        {
+            "access_mode": "loopback",
+            "lan_https": None,
+            "observed_at": _OBSERVED_AT,
+            "updated_at": _OBSERVED_AT,
+        },
+    )
+    for payload in invalid_payloads:
+        with pytest.raises(ValidationError):
+            OwnerAccessStatusView.model_validate(payload)
+
+
+def test_operational_read_registry_contains_only_new_closed_models() -> None:
+    from tuntun_core.api.dtos import OwnerApiModel
+    from tuntun_core.api.operational_read_dtos import (
+        OWNER_OPERATIONAL_READ_DTO_MODELS,
+        OwnerAccessStatusView,
+        OwnerReachyStatusView,
+    )
+
+    assert (
+        OwnerReachyStatusView,
+        OwnerAccessStatusView,
+    ) == OWNER_OPERATIONAL_READ_DTO_MODELS
+    for model in OWNER_OPERATIONAL_READ_DTO_MODELS:
+        assert issubclass(model, OwnerApiModel)
+        assert model.model_config.get("strict") is True
+        assert model.model_config.get("extra") == "forbid"
+        assert model.model_config.get("frozen") is True
+
+    assert tuple(OwnerReachyStatusView.model_fields) == (
+        "state",
+        "transport_configured",
+        "transport_ready",
+        "authenticated_session_available",
+        "privacy_closed",
+        "gesture_tests",
+        "observed_at",
+    )
+    assert tuple(OwnerAccessStatusView.model_fields) == (
+        "access_mode",
+        "lan_https",
+        "observed_at",
+    )
+
+
+def test_reachy_and_access_mutation_era_schemas_remain_unchanged() -> None:
+    expected_hashes = {
+        "ReachyView": "c1b058ea389019d8d7c18b95a123aa21ec056cc37f57c31905a8691b93ceac5b",
+        "AccessConfigView": "6b5f9258a503f563be9e597229a3ec633d503b930e243f9b1b23757676dfa615",
+    }
+    actual_hashes: dict[str, str] = {}
+    for model in (ReachyView, AccessConfigView):
+        canonical = json.dumps(
+            model.model_json_schema(), sort_keys=True, separators=(",", ":")
+        ).encode()
+        actual_hashes[model.__name__] = hashlib.sha256(canonical).hexdigest()
+    assert actual_hashes == expected_hashes
+
+
+def test_reachy_get_does_not_reuse_mutation_era_state() -> None:
+    from tuntun_core.api.route_contract import OWNER_API_V1_ROUTES
+
+    rows = {(route.method, route.path): route.response for route in OWNER_API_V1_ROUTES}
+    assert rows["GET", "/api/v1/reachy"] == "OwnerReachyStatusView"
+    assert rows["GET", "/api/v1/access"] == "OwnerAccessStatusView"
+    assert rows["PATCH", "/api/v1/access"] == "AccessConfigView"

## tests/e2e/admin-a11y-localization.spec.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/e2e/admin-a11y-localization.spec.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/admin-a11y-localization.spec.ts
index c50b3b5..8eb99b5 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/e2e/admin-a11y-localization.spec.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/admin-a11y-localization.spec.ts
@@ -339,21 +339,21 @@ function degradedPrivacyView(): ManagementViews["privacy"] {
     }),
     state: "degraded_local_blocked",
     updated_at: "2026-08-27T09:00:03Z",
   };
 }
 
 function loopbackAccessView(): ManagementViews["access"] {
   return {
     access_mode: "loopback",
     lan_https: null,
-    updated_at: "2026-08-27T09:00:00Z",
+    observed_at: "2026-08-27T09:00:00Z",
   };
 }
 
 function pendingApprovalListView(): ManagementViews["approvals"] {
   return {
     items: [
       {
         approval_id: "appr_visual_test_00001",
         consent_health: "ok",
         count_impact: "single",

## tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt
index 73f0433..d7f43a7 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt
@@ -48,21 +48,21 @@
   {
     "id": "degraded",
     "disabledButtons": [
       "Deactivate shield",
       "Enable LAN HTTPS"
     ],
     "hash": "#/privacy-access",
     "mainHeading": "Privacy & access",
     "routeLinkText": "Privacy & access",
     "searchResultText": "",
-    "workspaceText": "EnvironmentLocal betaRoutePrivacy & accessSessionactiveRoute originlocalhostAttention0ShieldPrivacy Shield activeFeature manifest and freshnessSearch owner consoleHelp: Privacy effects are independent Core-reported facts.Core evidence loadedMicrophoneNot verifiedSeenNo evidenceValidNot applicableNo microphone evidence loadedReachyNot verifiedSeenNo evidenceValidNot applicableNo robot evidence loadedCloudNot verifiedSeenNo evidenceValidNot applicableNo route evidence loadedPrivacy modeNot verifiedSeenNo evidenceValidNot applicableNo privacy receipt loadedTimerNot verifiedSeenNo evidenceValidNot applicableNo action evidence loadedSystem healthNot verifiedSeenNo evidenceValidNot applicableNo runtime evidence loadedPrivacy & accessPrivacy & accessConversation capturephysically verifiedTuntun Home dispatchphysically verifiedCamera outcomesphysically verifiedRoom media displayphysically verifi"
+    "workspaceText": "EnvironmentLocal betaRoutePrivacy & accessSessionactiveRoute originlocalhostAttention0ShieldPrivacy Shield activeFeature manifest and freshnessSearch owner consoleHelp: Privacy effects are independent Core-reported facts.Core evidence loadedMicrophoneNot verifiedSeenNo evidenceValidNot applicableNo microphone evidence loadedReachyNot verifiedSeenNo evidenceValidNot applicableNo robot evidence loadedCloudNot verifiedSeenNo evidenceValidNot applicableNo route evidence loadedPrivacy modeNot verifiedSeenNo evidenceValidNot applicableNo privacy receipt loadedTimerNot verifiedSeenNo evidenceValidNot applicableNo action evidence loadedSystem healthNot verifiedSeenNo evidenceValidNot applicableNo runtime evidence loadedPrivacy & accessPrivacy & accessOwner access configurationAccess modeLoopback onlyObserved at27 Aug 2026, 9:00 amThis describes the composed owner app configuration, not a running"
   },
   {
     "id": "privacy-on",
     "disabledButtons": [],
     "hash": "#/privacy",
     "mainHeading": "Privacy",
     "routeLinkText": "Privacy",
     "searchResultText": "",
     "workspaceText": "EnvironmentLocal betaRoutePrivacySessionactiveRoute originlocalhostAttention0ShieldPrivacy Shield activeFeature manifest and freshnessSearch owner consoleHelp: Privacy shows server-confirmed shield state only.Core evidence loadedMicrophoneNot verifiedSeenNo evidenceValidNot applicableNo microphone evidence loadedReachyNot verifiedSeenNo evidenceValidNot applicableNo robot evidence loadedCloudNot verifiedSeenNo evidenceValidNot applicableNo route evidence loadedPrivacy modeNot verifiedSeenNo evidenceValidNot applicableNo privacy receipt loadedTimerNot verifiedSeenNo evidenceValidNot applicableNo action evidence loadedSystem healthNot verifiedSeenNo evidenceValidNot applicableNo runtime evidence loadedPrivacyPrivacyPrivacy Shield activeTuntun authority is revoked for new capture and egress; independent continuations remain separately labelled."
   },

## tests/e2e/phase1-management.spec.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/e2e/phase1-management.spec.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/phase1-management.spec.ts
index 12de6e9..029e948 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/e2e/phase1-management.spec.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/phase1-management.spec.ts
@@ -16,25 +16,27 @@ type ReachyView = ManagementViews["reachy"];
 
 test("remaining Phase 1 management routes are privacy-safe and storage-free", async ({
   context,
   page,
 }) => {
   await mockAdminGet(page, "/api/v1/approvals", {
     items: [],
     next_cursor: null,
   } satisfies ApprovalListView);
   await mockAdminGet(page, "/api/v1/reachy", {
-    gesture_tests: [{display_text: "Nod readiness check", gesture: "nod"}],
-    privacy_blocked: false,
-    ready: true,
+    gesture_tests: [{display_text: "Nod once.", gesture: "nod"}],
+    privacy_closed: false,
+    transport_configured: true,
+    transport_ready: true,
+    authenticated_session_available: true,
     state: "ready",
-    updated_at: "2026-08-27T09:00:00Z",
+    observed_at: "2026-08-27T09:00:00Z",
   } satisfies ReachyView);
   await mockAdminGet(page, "/api/v1/offline", {
     offline_asr_available: true,
     prompt_catalog_version: "guest-1",
     prompt_tests: [
       {
         catalog_version: "guest-1",
         display_text: "Cloud STT remains disabled in offline test",
         language: "en",
         prompt_id: "guest_cloud_stt",
@@ -45,27 +47,23 @@ test("remaining Phase 1 management routes are privacy-safe and storage-free", as
   } satisfies OfflineCapabilityView);
   await mockAdminGet(page, "/api/v1/privacy", {
     edge_acknowledged: true,
     local_authority_closed: true,
     missing_acknowledgements: [],
     privacy_effects: completePrivacyEffects(),
     state: "active",
     updated_at: "2026-08-27T09:00:00Z",
   } satisfies PrivacyApiView);
   await mockAdminGet(page, "/api/v1/access", {
-    access_mode: "lan_https",
-    lan_https: {
-      csrf_required: true,
-      https_required: true,
-      passkey_required: true,
-    },
-    updated_at: "2026-08-27T09:00:00Z",
+    access_mode: "loopback",
+    lan_https: null,
+    observed_at: "2026-08-27T09:00:00Z",
   } satisfies AccessConfigView);
   await mockAdminGet(page, "/api/v1/audit", {
     items: [
       {
         audit_handle: "audit_e2e_01",
         category: "privacy",
         integrity_state: "verified",
         occurred_at: "2026-08-27T09:00:00Z",
         outcome: "executed",
         public_hash_hex:
@@ -100,21 +98,22 @@ test("remaining Phase 1 management routes are privacy-safe and storage-free", as
     "Conversation capture",
     "Tuntun Home dispatch",
     "Camera outcomes",
     "Room media display",
     "Private AI, desktop, robot",
     "Remote plugin",
     "Shared display projection",
   ] as const) {
     await expect(page.getByText(label, {exact: true})).toBeVisible();
   }
-  await expect(page.getByText("Remote sessions")).toBeVisible();
+  await expect(page.getByRole("article", {name: "Owner access configuration"})).toBeVisible();
+  await expect(page.getByText("Loopback only")).toBeVisible();
 
   expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([
     0,
     0,
   ]);
   expect(await context.cookies()).toEqual([]);
 });
 
 test("production default does not render synthetic records without API data", async ({
   context,

## tests/e2e/privacy-access.spec.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/e2e/privacy-access.spec.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/privacy-access.spec.ts
index 4d243d2..b9cff2b 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/e2e/privacy-access.spec.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/privacy-access.spec.ts
@@ -105,21 +105,21 @@ test("privacy planes render independent Core effect statuses", async ({
         state: "authority_revoked",
         stop_requested_at: null,
       },
     ],
     state: "degraded_local_blocked",
     updated_at: "2026-08-27T09:00:00Z",
   } satisfies PrivacyApiView);
   await mockAdminGet(page, "/api/v1/access", {
     access_mode: "loopback",
     lan_https: null,
-    updated_at: "2026-08-27T09:00:00Z",
+    observed_at: "2026-08-27T09:00:00Z",
   } satisfies AccessConfigView);
 
   await loginWithMockPasskey(page, {
     passkeys: {
       passkeys: [
         {
           capability: "owner_admin",
           created_at: "2026-08-27T08:00:00Z",
           credential_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f",
           factor: "passkey",

## tests/integration/api/test_owner_app_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/api/test_owner_app_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_owner_app_composition.py
index 9b1ccea..2d6e420 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/api/test_owner_app_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_owner_app_composition.py
@@ -36,20 +36,21 @@ from tuntun_core.api.lifecycle_dtos import (
 )
 from tuntun_core.api.middleware import OwnerApiBoundaryConfig
 from tuntun_core.api.operational_dtos import (
     OFFLINE_PROMPT_TEST_REGISTRY,
     REACHY_GESTURE_TEST_REGISTRY,
     AccessConfigView,
     OfflineCapabilityView,
     PrivacyView,
     ReachyView,
 )
+from tuntun_core.api.operational_read_dtos import OwnerAccessStatusView, OwnerReachyStatusView
 from tuntun_core.api.owner_admin_dtos import (
     ApprovalFilter,
     ApprovalListView,
     ApprovalSummaryView,
     BudgetView,
     OwnerSearchFilter,
     OwnerSearchResultView,
     OwnerSearchView,
     ProviderListView,
 )
@@ -349,28 +350,30 @@ class _Reads:
             reserved_micros_sgd=2_000_000,
             projected_micros_sgd=3_000_000,
             accounting_state="recorded",
             freeze={"state": "none", "reason_code": None, "recorded_at": None},
             state="ok",
             provider_review_state="current",
             pricing_state="current",
             updated_at=None,
         )
 
-    async def reachy(self, context: OwnerRequestContext) -> ReachyView:
+    async def reachy(self, context: OwnerRequestContext) -> OwnerReachyStatusView:
         self._record("reachy", context)
-        return ReachyView(
+        return OwnerReachyStatusView(
             state="ready",
-            ready=True,
-            privacy_blocked=False,
+            transport_configured=True,
+            transport_ready=True,
+            authenticated_session_available=True,
+            privacy_closed=False,
             gesture_tests=REACHY_GESTURE_TEST_REGISTRY,
-            updated_at=_NOW,
+            observed_at=_NOW,
         )
 
     async def offline(self, context: OwnerRequestContext) -> OfflineCapabilityView:
         self._record("offline", context)
         return OfflineCapabilityView(
             state="ready",
             offline_asr_available=True,
             prompt_catalog_version="guest-1",
             prompt_tests=OFFLINE_PROMPT_TEST_REGISTRY,
             updated_at=_NOW,
@@ -379,23 +382,27 @@ class _Reads:
     async def privacy(self, context: OwnerRequestContext) -> PrivacyView:
         self._record("privacy", context)
         return PrivacyView(
             state="inactive",
             local_authority_closed=False,
             edge_acknowledged=False,
             missing_acknowledgements=(),
             updated_at=_NOW,
         )
 
-    async def access(self, context: OwnerRequestContext) -> AccessConfigView:
+    async def access(self, context: OwnerRequestContext) -> OwnerAccessStatusView:
         self._record("access", context)
-        return AccessConfigView(access_mode="loopback", lan_https=None, updated_at=_NOW)
+        return OwnerAccessStatusView(
+            access_mode="loopback",
+            lan_https=None,
+            observed_at=_NOW,
+        )
 
     async def search_status(self, context: OwnerRequestContext) -> SearchStatusV1:
         self._record("search_status", context)
         return SearchStatusV1(
             schema_version="1.0",
             cloud_state="ONLINE_ALLOWED",
             mode=SearchModeSummaryV1(
                 schema_version="1.0",
                 web_mode="controlled",
                 reason_code="search_authorized",
@@ -615,27 +622,29 @@ def _read_ports_with_override(
         ),
         audit_list_reader=reads.audit,
     )
 
 
 def _dependencies(
     *,
     login: _Login,
     sessions: _Sessions,
     reads: OwnerReadPorts,
+    boundary: OwnerApiBoundaryConfig | None = None,
 ) -> OwnerAppDependencies:
+    selected_boundary = boundary or OwnerApiBoundaryConfig(
+        access_mode="loopback",
+        allowed_host="127.0.0.1:8787",
+        allowed_origin="http://127.0.0.1:8787",
+    )
     return OwnerAppDependencies(
-        boundary=OwnerApiBoundaryConfig(
-            access_mode="loopback",
-            allowed_host="127.0.0.1:8787",
-            allowed_origin="http://127.0.0.1:8787",
-        ),
+        boundary=selected_boundary,
         auth=OwnerAuthPorts(
             login=login,
             loopback_proofs=_Proofs(),
             sessions=sessions,
         ),
         reads=reads,
     )
 
 
 def _app() -> tuple[OwnerApiApplication, _Login, _Sessions, _Reads]:
@@ -1924,20 +1933,110 @@ def test_owner_read_routes_expose_no_request_body_or_query_authority() -> None:
 
 def test_owner_app_requires_exact_read_port_bundle() -> None:
     with pytest.raises(TypeError, match="owner read ports"):
         _dependencies(
             login=_Login(),
             sessions=_Sessions(),
             reads=cast(OwnerReadPorts, object()),
         )
 
 
+def test_owner_read_ports_accept_null_or_exact_boundary_metadata() -> None:
+    reads = _Reads()
+    ordinary = _read_ports(reads)
+    boundary = OwnerApiBoundaryConfig(
+        access_mode="loopback",
+        allowed_host="127.0.0.1:8787",
+        allowed_origin="http://127.0.0.1:8787",
+    )
+    bound = replace(ordinary, bound_boundary=boundary)
+
+    assert ordinary.bound_boundary is None
+    assert bound.bound_boundary is boundary
+
+
+def test_owner_read_ports_reject_wrong_type_boundary_metadata() -> None:
+    with pytest.raises(TypeError, match="boundary metadata"):
+        replace(
+            _read_ports(_Reads()),
+            bound_boundary=cast(OwnerApiBoundaryConfig, object()),
+        )
+
+
+def test_owner_app_accepts_matching_read_boundary_identity_without_source_reads() -> None:
+    reads = _Reads()
+    boundary = OwnerApiBoundaryConfig(
+        access_mode="loopback",
+        allowed_host="127.0.0.1:8787",
+        allowed_origin="http://127.0.0.1:8787",
+    )
+    dependencies = _dependencies(
+        login=_Login(),
+        sessions=_Sessions(),
+        reads=replace(_read_ports(reads), bound_boundary=boundary),
+        boundary=boundary,
+    )
+
+    create_owner_app(dependencies)
+
+    assert reads.contexts == {}
+
+
+def test_owner_app_rejects_equal_but_distinct_read_boundary() -> None:
+    app_boundary = OwnerApiBoundaryConfig(
+        access_mode="loopback",
+        allowed_host="127.0.0.1:8787",
+        allowed_origin="http://127.0.0.1:8787",
+    )
+    reads_boundary = OwnerApiBoundaryConfig(
+        access_mode="loopback",
+        allowed_host="127.0.0.1:8787",
+        allowed_origin="http://127.0.0.1:8787",
+    )
+    assert reads_boundary == app_boundary
+    assert reads_boundary is not app_boundary
+
+    with pytest.raises(ValueError, match="boundary metadata"):
+        _dependencies(
+            login=_Login(),
+            sessions=_Sessions(),
+            reads=replace(
+                _read_ports(_Reads()),
+                bound_boundary=reads_boundary,
+            ),
+            boundary=app_boundary,
+        )
+
+
+@pytest.mark.asyncio
+async def test_matching_read_boundary_metadata_does_not_bypass_owner_authentication() -> None:
+    reads = _Reads()
+    boundary = OwnerApiBoundaryConfig(
+        access_mode="loopback",
+        allowed_host="127.0.0.1:8787",
+        allowed_origin="http://127.0.0.1:8787",
+    )
+    app = create_owner_app(
+        _dependencies(
+            login=_Login(),
+            sessions=_Sessions(),
+            reads=replace(_read_ports(reads), bound_boundary=boundary),
+            boundary=boundary,
+        )
+    )
+
+    response = await _request(app, "GET", "/api/v1/reachy")
+
+    assert response.status_code == 401
+    assert "reachy" not in reads.contexts
+
+
 @pytest.mark.asyncio
 @pytest.mark.parametrize(("name", "path"), _READ_ROUTE_CASES)
 async def test_owner_read_route_wrong_port_bundle_fails_closed_without_detail_leakage(
     name: str,
     path: str,
 ) -> None:
     app, _login, _sessions, _reads = _app()
     sentinel = f"wrong-port-bundle-leak-{name}"
 
     class _WrongReadPorts:
@@ -1978,31 +2077,31 @@ async def test_owner_read_route_wrong_result_fails_closed_without_detail_leakage
 
     async def wrong_overview(context: OwnerRequestContext) -> OverviewView:
         return cast(OverviewView, await wrong_result(context))
 
     async def wrong_providers(context: OwnerRequestContext) -> OwnerProviderListView:
         return cast(OwnerProviderListView, await wrong_result(context))
 
     async def wrong_budget(context: OwnerRequestContext) -> OwnerBudgetView:
         return cast(OwnerBudgetView, await wrong_result(context))
 
-    async def wrong_reachy(context: OwnerRequestContext) -> ReachyView:
-        return cast(ReachyView, await wrong_result(context))
+    async def wrong_reachy(context: OwnerRequestContext) -> OwnerReachyStatusView:
+        return cast(OwnerReachyStatusView, await wrong_result(context))
 
     async def wrong_offline(context: OwnerRequestContext) -> OfflineCapabilityView:
         return cast(OfflineCapabilityView, await wrong_result(context))
 
     async def wrong_privacy(context: OwnerRequestContext) -> PrivacyView:
         return cast(PrivacyView, await wrong_result(context))
 
-    async def wrong_access(context: OwnerRequestContext) -> AccessConfigView:
-        return cast(AccessConfigView, await wrong_result(context))
+    async def wrong_access(context: OwnerRequestContext) -> OwnerAccessStatusView:
+        return cast(OwnerAccessStatusView, await wrong_result(context))
 
     async def wrong_search_status(context: OwnerRequestContext) -> SearchStatusV1:
         return cast(SearchStatusV1, await wrong_result(context))
 
     overrides: dict[str, _ReadOverride] = {
         "overview": wrong_overview,
         "providers": wrong_providers,
         "budget": wrong_budget,
         "reachy": wrong_reachy,
         "offline": wrong_offline,
@@ -2078,20 +2177,71 @@ async def test_owner_provider_budget_reads_reject_legacy_mutation_dtos(
 
     response = await _request(app, "GET", path, headers=_owner_headers())
 
     assert response.status_code == 503
     assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
     assert response.headers["cache-control"] == "no-store"
     assert response.headers["dpop-nonce"] == _NEXT_NONCE
     assert name in reads.contexts
 
 
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    ("name", "path"),
+    (
+        ("reachy", "/api/v1/reachy"),
+        ("access", "/api/v1/access"),
+    ),
+)
+async def test_owner_operational_reads_reject_legacy_mutation_dtos(
+    name: str,
+    path: str,
+) -> None:
+    reads = _Reads()
+
+    async def legacy_reachy(context: OwnerRequestContext) -> OwnerReachyStatusView:
+        reads._record("reachy", context)
+        return cast(
+            OwnerReachyStatusView,
+            ReachyView(
+                state="ready",
+                ready=True,
+                privacy_blocked=False,
+                gesture_tests=REACHY_GESTURE_TEST_REGISTRY,
+                updated_at=_NOW,
+            ),
+        )
+
+    async def legacy_access(context: OwnerRequestContext) -> OwnerAccessStatusView:
+        reads._record("access", context)
+        return cast(
+            OwnerAccessStatusView,
+            AccessConfigView(
+                access_mode="loopback",
+                lan_https=None,
+                updated_at=_NOW,
+            ),
+        )
+
+    readers: dict[str, _ReadOverride] = {
+        "reachy": legacy_reachy,
+        "access": legacy_access,
+    }
+    app = _app_with_read_ports(_read_ports_with_override(reads, name=name, reader=readers[name]))
+
+    response = await _request(app, "GET", path, headers=_owner_headers())
+
+    assert response.status_code == 503
+    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
+    assert name in reads.contexts
+
+
 @pytest.mark.asyncio
 async def test_owner_read_route_subclass_result_fails_closed_without_detail_leakage() -> None:
     reads = _Reads()
     sentinel = "subclass-result-leak"
 
     class _OverviewSubclass(OverviewView):
         pass
 
     async def wrong_overview(context: OwnerRequestContext) -> OverviewView:
         reads._record("overview", context)

## tests/integration/reachy/test_production_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/reachy/test_production_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/reachy/test_production_composition.py
index 2dfdd63..c38b67c 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/reachy/test_production_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/reachy/test_production_composition.py
@@ -1046,20 +1046,32 @@ def test_production_container_builds_one_shared_core_transport_composition(
         clock=route_clock,
         catalog=catalog,
         runtime_provider_identities=runtime_provider_identities,
         budget_evidence=budget_evidence,
     )
     try:
         state = production.reachy_transport_supervisor
         safety = production.disconnect_safety
         current = production.current_reachy_session
 
+        from tests.unit.api.test_owner_reachy_access_sources import boundary
+
+        config = boundary()
+        assert callable(getattr(production, "owner_reachy_access_read_sources", None)), (
+            "production-owned Reachy/access source composition required"
+        )
+        owner_sources = production.owner_reachy_access_read_sources(config)
+        assert owner_sources.boundary is config
+        assert owner_sources.supervisor is state
+        assert owner_sources.current_session is current
+        assert owner_sources.privacy_authority is None
+
         assert production.readiness_dependencies.count(state) == 1
         assert production.readiness_dependencies.count(current) == 1
         assert production.readiness_dependencies.count(production.budget_lifecycle) == 1
         assert production.reachy_wss_server._readiness is state
         assert production.reachy_wss_server._sessions is current
         assert current.safety is safety
         assert type(production.authenticated_reachy_control) is AuthenticatedControlClient
         assert production.authenticated_reachy_control._channel is current
         assert type(production.reachy_gateway) is ReachyGateway
         assert production.reachy_gateway._control is production.authenticated_reachy_control

## tests/integration/storage/test_owner_memory_mutations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/storage/test_owner_memory_mutations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_memory_mutations.py
index 2548dae..fee9ce2 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/storage/test_owner_memory_mutations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_memory_mutations.py
@@ -58,20 +58,21 @@ from tuntun_core.services.storage_time import utc_storage
 from tests.identity_support import task1_test_identity_keys
 from tests.integration.data_lifecycle.test_export_delete import (
     _CompletingManagedBackupCatalog,
     _insert_lifecycle_subject,
     _profile_export_verifier,
     _profile_export_writer,
 )
 from tests.integration.storage import test_child_trial_consent as consent_support
 from tests.integration.storage import test_production_owner_passkeys as passkeys
 from tests.integration.storage.test_owner_profile_mutations import Clock
+from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources
 
 
 @dataclass
 class OwnerMemoryHarness:
     database: Any
     private_key: Any
     context: Any
     child_id: Any
     keys: Any
     clock: Any
@@ -175,20 +176,21 @@ async def _owner_memory_runtime(database, profile_class="k2"):
             household_id=household_id,
             async_uow_factory=factory,
             clock=clock,
             keys=keys,
             action_memory=actions,
             authentication=identity.identity_services.authentication,
             relying_party=WebAuthnRelyingParty(
                 rp_id=passkeys._RP_ID, origin=passkeys._ORIGIN, rp_name="Tuntun"
             ),
             provider_budget_read_sources=_provider_budget_sources(),
+            reachy_access_read_sources=_reachy_access_sources(),
         )
         harness = OwnerMemoryHarness(
             database,
             private_key,
             context,
             child_id,
             keys,
             clock,
             factory,
             identity,

## tests/integration/storage/test_owner_profile_mutations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/storage/test_owner_profile_mutations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_profile_mutations.py
index 0f35e30..a26efd6 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/storage/test_owner_profile_mutations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_profile_mutations.py
@@ -43,20 +43,21 @@ from tuntun_core.services.providers.review import RuntimeProviderIdentity
 from tests.integration.api import test_owner_app_composition as api_support
 from tests.integration.data_lifecycle.test_export_delete import (
     _CompletingManagedBackupCatalog,
     _insert_lifecycle_subject,
     _profile_export_verifier,
     _profile_export_writer,
     _task1_test_keys,
 )
 from tests.integration.storage import test_production_owner_passkeys as passkeys
 from tests.security.test_loopback_dpop import _proof
+from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources
 
 _HTTP_ORIGIN = "http://127.0.0.1:8787"
 _HTTP_RP_ID = "127.0.0.1"
 
 
 class Clock(passkeys._Clock):
     def monotonic(self) -> float:
         return self.now().timestamp()
 
 
@@ -162,20 +163,21 @@ async def test_owner_profile_lifecycle_uses_real_admin_session_without_conversat
             clock=clock,
             keys=keys,
             action_memory=actions,
             authentication=identity.identity_services.authentication,
             relying_party=WebAuthnRelyingParty(
                 rp_id=_HTTP_RP_ID if through_http else passkeys._RP_ID,
                 origin=_HTTP_ORIGIN if through_http else passkeys._ORIGIN,
                 rp_name="Tuntun",
             ),
             provider_budget_read_sources=_provider_budget_sources(),
+            reachy_access_read_sources=_reachy_access_sources(),
         )
         if through_http:
             await _exercise_http_runtime(
                 owner,
                 private_key,
                 household_id,
                 owner_id,
                 profile_id,
                 intent_type,
                 migrated_database.engine,

## tests/integration/storage/test_owner_profile_results.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/storage/test_owner_profile_results.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_profile_results.py
index f57c4bc..9d08b99 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/storage/test_owner_profile_results.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_profile_results.py
@@ -43,20 +43,21 @@ from tuntun_core.services.storage_time import utc_storage
 from tuntun_core.services.transactions.mutation_scope import AtomicMutationScope
 
 from tests.integration.data_lifecycle.test_export_delete import (
     _CompletingManagedBackupCatalog,
     _insert_lifecycle_subject,
     _profile_export_verifier,
     _profile_export_writer,
     _task1_test_keys,
 )
 from tests.integration.storage import test_production_owner_passkeys as passkeys
+from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources
 
 
 class Clock(passkeys._MutableClock):
     def monotonic(self) -> float:
         return self.now().timestamp()
 
 
 class _UnavailableRuntimeIdentities:
     def require_current(self, provider: str) -> RuntimeProviderIdentity:
         del provider
@@ -149,20 +150,21 @@ async def exported(migrated_database: Any) -> AsyncIterator[ExportHarness]:
             household_id=household_id,
             async_uow_factory=factory,
             clock=clock,
             keys=keys,
             action_memory=actions,
             authentication=identity.identity_services.authentication,
             relying_party=WebAuthnRelyingParty(
                 rp_id=passkeys._RP_ID, origin=passkeys._ORIGIN, rp_name="Tuntun"
             ),
             provider_budget_read_sources=_provider_budget_sources(),
+            reachy_access_read_sources=_reachy_access_sources(),
         )
         intent = ProfileExportIntent(profile_id=profile_id, exact_label="Shalini")
         idempotency_key = uuid4()
         prepared = await owner.mutations.prepare(context, intent, idempotency_key)
         step_up = owner.auth.step_up
         assert step_up is not None
         options = await step_up.create_passkey_options(
             BoundActionRequest(prepared_mutation_id=prepared.id, idempotency_key=idempotency_key),
             context,
         )

## tests/integration/storage/test_owner_reachy_access_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/storage/test_owner_reachy_access_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_reachy_access_views.py
index e69de29..9e53980 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/storage/test_owner_reachy_access_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_reachy_access_views.py
@@ -0,0 +1,525 @@
+from __future__ import annotations
+
+import asyncio
+import importlib
+import importlib.util
+from collections.abc import AsyncIterator, Awaitable, Callable
+from dataclasses import dataclass, replace
+from datetime import datetime, timedelta, timezone
+from typing import Any
+from uuid import UUID, uuid4
+
+import pytest
+import pytest_asyncio
+import sqlalchemy as sa
+from cryptography.hazmat.primitives.asymmetric import ec
+from tuntun_core.adapters.reachy.current_session import CurrentReachySessionChannel
+from tuntun_core.adapters.reachy.session import ReachyTransportSupervisorState
+from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
+from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.bootstrap.container import build_task1_sqlcipher_uow_factory
+from tuntun_core.services.privacy.authority_store import (
+    PrivacyAuthorityObservation,
+    PrivacyAuthorityStore,
+)
+
+from tests.identity_support import task1_test_identity_keys
+from tests.integration.storage import test_production_owner_passkeys as auth
+from tests.unit.api.test_owner_reachy_access_sources import sources
+
+pytestmark = pytest.mark.asyncio
+MODULE = "tuntun_core.adapters.sqlcipher.owner_reachy_access_views"
+
+
+class Clock(auth._MutableClock):
+    def monotonic(self) -> float:
+        return self.now().timestamp()
+
+
+@dataclass
+class Runtime:
+    engine: Any
+    factory: Any
+    clock: Any
+    household: UUID
+    context: OwnerRequestContext
+    authority: Any
+    sources: Any
+    statements: list[str]
+    rollbacks: list[None]
+
+
+@pytest_asyncio.fixture
+async def runtime(migrated_database: Any) -> AsyncIterator[Runtime]:
+    engine = migrated_database.engine
+    household, owner = auth._seed_owner_and_passkey(engine, ec.generate_private_key(ec.SECP256R1()))
+    context = OwnerRequestContext(principal=auth._principal(household, owner))
+    auth._seed_admin_session(engine, context.principal)
+    auth._seed_webauthn_session_authority(engine, context.principal)
+    clock = Clock()
+    factory = build_task1_sqlcipher_uow_factory(engine, clock, task1_test_identity_keys())
+    statements: list[str] = []
+    rollbacks: list[None] = []
+
+    def observe(conn: Any, cursor: Any, statement: str, params: Any, ctx: Any, many: Any) -> None:
+        statements.append(statement)
+
+    def rollback(conn: Any) -> None:
+        rollbacks.append(None)
+
+    sa.event.listen(engine, "before_cursor_execute", observe)
+    sa.event.listen(engine, "rollback", rollback)
+    source_bundle = sources()
+    source_bundle.privacy_authority.reopen_after_verified_owner(
+        source_bundle.privacy_authority.observe_closed_for_verified_owner()
+    )
+    try:
+        yield Runtime(
+            engine,
+            factory,
+            clock,
+            household,
+            context,
+            auth._owner_service(factory, None, clock),
+            source_bundle,
+            statements,
+            rollbacks,
+        )
+    finally:
+        sa.event.remove(engine, "before_cursor_execute", observe)
+        sa.event.remove(engine, "rollback", rollback)
+        await factory.aclose()
+
+
+def reader(rt: Runtime, **overrides: Any) -> Any:
+    assert importlib.util.find_spec(MODULE) is not None, (
+        "authenticated owner Reachy/access reader required"
+    )
+    values = dict(
+        household_id=rt.household,
+        async_uow_factory=rt.factory,
+        clock=rt.clock,
+        authority=rt.authority,
+        sources=rt.sources,
+    )
+    values.update(overrides)
+    return importlib.import_module(MODULE).OwnerReachyAccessReader(**values)
+
+
+async def publish(rt: Runtime) -> None:
+    await rt.sources.current_session.publish(uuid4(), object())
+
+
+class TransitionAuthority:
+    def __init__(
+        self, delegate: Any, transition: Callable[[], Awaitable[None]], *, repeat: bool = False
+    ):
+        self.delegate, self.transition, self.repeat = delegate, transition, repeat
+        self.calls = 0
+
+    async def require_current_in_uow(self, uow: Any, context: Any, now: datetime) -> Any:
+        result = await self.delegate.require_current_in_uow(uow, context, now)
+        self.calls += 1
+        if self.calls == 2 or (self.repeat and self.calls > 2):
+            await self.transition()
+        return result
+
+
+async def test_real_degraded_transport_retains_closed_privacy_and_rolls_back(
+    runtime: Runtime,
+) -> None:
+    await publish(runtime)
+    runtime.sources.supervisor.latch_disconnect_degraded(("synthetic_disconnect",))
+    runtime.sources.privacy_authority.close_and_capture()
+    result = await reader(runtime).reachy(runtime.context)
+    assert result.state == "degraded"
+    assert result.transport_ready is False
+    assert result.authenticated_session_available is True
+    assert result.privacy_closed is True
+    assert result.observed_at == runtime.clock.now()
+    assert len(runtime.rollbacks) >= 2
+    assert all(
+        not sql.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE", "REPLACE"))
+        for sql in runtime.statements
+    )
+    body = result.model_dump_json()
+    assert "synthetic_disconnect" not in body
+    for name in ("device_id", "generation", "raw_word", "process_epoch", "session_id"):
+        assert name not in body
+
+
+@pytest.mark.parametrize("privacy", ["open", "closed", "absent"])
+async def test_healthy_transport_preserves_privacy_knowledge(
+    runtime: Runtime, privacy: str
+) -> None:
+    await publish(runtime)
+    src = runtime.sources
+    if privacy == "closed":
+        src.privacy_authority.close_and_capture()
+    if privacy == "absent":
+        src = replace(src, privacy_authority=None)
+    result = await reader(runtime, sources=src).reachy(runtime.context)
+    assert (
+        result.state
+        == {"open": "ready", "closed": "privacy_blocked", "absent": "unavailable"}[privacy]
+    )
+    assert result.privacy_closed == {"open": False, "closed": True, "absent": None}[privacy]
+
+
+async def test_unconfigured_and_absent_session_are_distinct(runtime: Runtime) -> None:
+    absent = await reader(runtime).reachy(runtime.context)
+    assert absent.transport_configured is True
+    assert absent.authenticated_session_available is False
+    src = replace(runtime.sources, supervisor=None, current_session=None)
+    result = await reader(runtime, sources=src).reachy(runtime.context)
+    assert result.state == "not_configured"
+    assert result.transport_ready is result.authenticated_session_available is None
+    assert result.privacy_closed is False
+
+
+async def test_access_reports_exact_boundary_configuration(runtime: Runtime) -> None:
+    result = await reader(runtime).access(runtime.context)
+    assert result.model_dump() == dict(
+        access_mode="loopback", lan_https=None, observed_at=runtime.clock.now()
+    )
+
+
+@pytest.mark.parametrize("transition", ["replace", "drain", "publish_absent", "withdraw_republish"])
+async def test_channel_transition_retries_instead_of_inferring_absence(
+    runtime: Runtime, transition: str
+) -> None:
+    if transition != "publish_absent":
+        await publish(runtime)
+
+    async def change() -> None:
+        channel = runtime.sources.current_session
+        if transition == "drain":
+            await channel.begin_shutdown_drain()
+        elif transition == "withdraw_republish":
+            current = await channel.snapshot()
+            channel.withdraw_readiness()
+            await channel.publish(current.device_id, current.session)
+        else:
+            await channel.open_publication_generation()
+            await publish(runtime)
+
+    authority = TransitionAuthority(runtime.authority, change)
+    result = await reader(runtime, authority=authority).reachy(runtime.context)
+    assert result.authenticated_session_available is (transition != "drain")
+    assert result.state == ("unavailable" if transition == "drain" else "ready")
+
+
+async def test_privacy_reopen_raw_word_change_retries(runtime: Runtime) -> None:
+    await publish(runtime)
+    privacy = runtime.sources.privacy_authority
+    privacy.close_and_capture()
+    before = privacy.state_snapshot()
+
+    async def reopen() -> None:
+        privacy.reopen_after_verified_owner(privacy.observe_closed_for_verified_owner())
+
+    authority = TransitionAuthority(runtime.authority, reopen)
+    result = await reader(runtime, authority=authority).reachy(runtime.context)
+    after = privacy.state_snapshot()
+    assert before.generation == after.generation and before.raw_word != after.raw_word
+    assert result.privacy_closed is False
+    assert result.state == "ready"
+    assert authority.calls >= 3
+
+
+async def test_repeated_channel_replacement_fails_closed(runtime: Runtime) -> None:
+    await publish(runtime)
+
+    async def replace_session() -> None:
+        await runtime.sources.current_session.open_publication_generation()
+        await publish(runtime)
+
+    authority = TransitionAuthority(runtime.authority, replace_session, repeat=True)
+    with pytest.raises(RuntimeError, match="owner_reachy_access_unavailable"):
+        await reader(runtime, authority=authority).reachy(runtime.context)
+
+
+@pytest.mark.parametrize("method", ["reachy", "access"])
+@pytest.mark.parametrize("damage", ["revoked", "expired", "wrong_household"])
+async def test_denied_owner_never_touches_sources(
+    runtime: Runtime, monkeypatch: Any, damage: str, method: str
+) -> None:
+    if damage == "revoked":
+        with runtime.engine.begin() as conn:
+            conn.exec_driver_sql(
+                "UPDATE admin_sessions SET revoked_at=?", ("2026-09-05T12:00:00.000000Z",)
+            )
+    elif damage == "expired":
+        runtime.clock.current = runtime.context.principal.idle_expires_at
+    context = runtime.context
+    if damage == "wrong_household":
+        context = OwnerRequestContext(
+            principal=context.principal.model_copy(update={"household_id": uuid4()})
+        )
+    touched: list[bool] = []
+
+    async def forbidden(self: Any) -> Any:
+        touched.append(True)
+        raise AssertionError("source accessed before authorization")
+
+    monkeypatch.setattr(CurrentReachySessionChannel, "snapshot", forbidden)
+
+    def forbidden_sync(self: Any) -> Any:
+        touched.append(True)
+        raise AssertionError("source accessed before authorization")
+
+    monkeypatch.setattr(PrivacyAuthorityStore, "state_snapshot", forbidden_sync)
+    monkeypatch.setattr(ReachyTransportSupervisorState, "ready", property(forbidden_sync))
+    with pytest.raises(PermissionError):
+        await getattr(reader(runtime), method)(context)
+    assert not touched
+
+
+@pytest.mark.parametrize("bad_clock", ["naive", "non_utc", "backwards"])
+async def test_invalid_clock_fails_closed(runtime: Runtime, bad_clock: str) -> None:
+    now = runtime.clock.now()
+    values = (
+        [now, now - timedelta(seconds=1)]
+        if bad_clock == "backwards"
+        else [
+            now.replace(tzinfo=None)
+            if bad_clock == "naive"
+            else now.astimezone(timezone(timedelta(hours=8)))
+        ]
+    )
+
+    class Clock:
+        def now(self) -> datetime:
+            return values.pop(0) if len(values) > 1 else values[0]
+
+    with pytest.raises(PermissionError):
+        await reader(runtime, clock=Clock()).reachy(runtime.context)
+
+
+async def test_expiry_during_terminal_rollback_is_denied(
+    runtime: Runtime, monkeypatch: Any
+) -> None:
+    original, calls = AsyncUnitOfWork.rollback, 0
+
+    async def rollback(self: Any) -> None:
+        nonlocal calls
+        await original(self)
+        calls += 1
+        if calls == 2:
+            runtime.clock.current = runtime.context.principal.idle_expires_at
+
+    monkeypatch.setattr(AsyncUnitOfWork, "rollback", rollback)
+    with pytest.raises(PermissionError):
+        await reader(runtime).reachy(runtime.context)
+
+
+async def test_cancellation_is_not_unknown_status(runtime: Runtime, monkeypatch: Any) -> None:
+    async def cancelled(self: Any) -> Any:
+        raise asyncio.CancelledError
+
+    monkeypatch.setattr(CurrentReachySessionChannel, "snapshot", cancelled)
+    with pytest.raises(asyncio.CancelledError):
+        await reader(runtime).reachy(runtime.context)
+
+
+@pytest.mark.parametrize("source", ["session", "privacy", "supervisor"])
+async def test_source_errors_become_unknown_never_absent_or_ready(
+    runtime: Runtime, monkeypatch: Any, source: str
+) -> None:
+    await publish(runtime)
+
+    def unavailable(self: Any) -> Any:
+        raise RuntimeError("private adapter details")
+
+    async def unavailable_async(self: Any) -> Any:
+        unavailable(self)
+
+    if source == "session":
+        monkeypatch.setattr(CurrentReachySessionChannel, "snapshot", unavailable_async)
+    elif source == "privacy":
+        monkeypatch.setattr(PrivacyAuthorityStore, "state_snapshot", unavailable)
+    else:
+        monkeypatch.setattr(ReachyTransportSupervisorState, "ready", property(unavailable))
+    result = await reader(runtime).reachy(runtime.context)
+    assert result.state == "unavailable"
+    field = {
+        "session": "authenticated_session_available",
+        "privacy": "privacy_closed",
+        "supervisor": "transport_ready",
+    }[source]
+    assert getattr(result, field) is None
+    assert "private adapter details" not in result.model_dump_json()
+
+
+@pytest.mark.parametrize("source", ["session", "privacy", "supervisor"])
+async def test_malformed_source_representation_fails_read(
+    runtime: Runtime, monkeypatch: Any, source: str
+) -> None:
+    await publish(runtime)
+    if source == "session":
+
+        async def malformed(self: Any) -> Any:
+            return object()
+
+        monkeypatch.setattr(CurrentReachySessionChannel, "snapshot", malformed)
+    elif source == "privacy":
+        monkeypatch.setattr(
+            PrivacyAuthorityStore,
+            "state_snapshot",
+            lambda self: PrivacyAuthorityObservation(uuid4(), 1, 1, 0),
+        )
+    else:
+        monkeypatch.setattr(ReachyTransportSupervisorState, "ready", property(lambda self: 1))
+    with pytest.raises((RuntimeError, TypeError, ValueError)):
+        await reader(runtime).reachy(runtime.context)
+
+
+async def test_no_profile_decryption_or_transaction_held_across_channel_reads(
+    runtime: Runtime, monkeypatch: Any
+) -> None:
+    await publish(runtime)
+    original_snapshot = CurrentReachySessionChannel.snapshot
+    original_revalidate = CurrentReachySessionChannel.revalidate
+    active: set[int] = set()
+
+    def begin(conn: Any) -> None:
+        active.add(id(conn))
+
+    def end(conn: Any) -> None:
+        active.discard(id(conn))
+
+    async def snapshot(self: Any) -> Any:
+        assert not active, "SQL transaction spans channel lock await"
+        return await original_snapshot(self)
+
+    async def revalidate(self: Any, token: Any) -> Any:
+        assert not active, "SQL transaction spans channel lock await"
+        return await original_revalidate(self, token)
+
+    def decrypt(*args: Any, **kwargs: Any) -> Any:
+        raise AssertionError("status read must not decrypt identity bodies")
+
+    monkeypatch.setattr(CurrentReachySessionChannel, "snapshot", snapshot)
+    monkeypatch.setattr(CurrentReachySessionChannel, "revalidate", revalidate)
+    monkeypatch.setattr(ProfileCrypto, "open_display_label", decrypt)
+    sa.event.listen(runtime.engine, "begin", begin)
+    sa.event.listen(runtime.engine, "rollback", end)
+    try:
+        assert (await reader(runtime).reachy(runtime.context)).state == "ready"
+        assert (await reader(runtime).access(runtime.context)).access_mode == "loopback"
+    finally:
+        sa.event.remove(runtime.engine, "begin", begin)
+        sa.event.remove(runtime.engine, "rollback", end)
+
+
+async def test_repeated_privacy_close_reopen_fails_closed(runtime: Runtime) -> None:
+    await publish(runtime)
+    privacy = runtime.sources.privacy_authority
+
+    async def cycle() -> None:
+        privacy.close_and_capture()
+        privacy.reopen_after_verified_owner(privacy.observe_closed_for_verified_owner())
+
+    with pytest.raises(RuntimeError, match="owner_reachy_access_unavailable"):
+        await reader(
+            runtime, authority=TransitionAuthority(runtime.authority, cycle, repeat=True)
+        ).reachy(runtime.context)
+
+
+async def test_supervisor_change_retries_and_preserves_closed_privacy(runtime: Runtime) -> None:
+    await publish(runtime)
+    runtime.sources.privacy_authority.close_and_capture()
+
+    async def degrade() -> None:
+        runtime.sources.supervisor.latch_disconnect_degraded(("synthetic",))
+
+    result = await reader(
+        runtime, authority=TransitionAuthority(runtime.authority, degrade)
+    ).reachy(runtime.context)
+    assert result.state == "degraded" and result.privacy_closed is True
+
+
+async def test_terminal_authority_denial_is_not_converted_to_unknown(runtime: Runtime) -> None:
+    class DenyTerminal:
+        calls = 0
+
+        async def require_current_in_uow(self, uow: Any, context: Any, now: datetime) -> Any:
+            result = await runtime.authority.require_current_in_uow(uow, context, now)
+            self.calls += 1
+            if self.calls == 2:
+                raise PermissionError("synthetic terminal revocation")
+            return result
+
+    with pytest.raises(PermissionError):
+        await reader(runtime, authority=DenyTerminal()).reachy(runtime.context)
+
+
+async def test_unknown_revalidation_failure_never_proves_absence(
+    runtime: Runtime, monkeypatch: Any
+) -> None:
+    await publish(runtime)
+
+    async def unavailable(self: Any, token: Any) -> Any:
+        raise RuntimeError("synthetic lock failure")
+
+    monkeypatch.setattr(CurrentReachySessionChannel, "revalidate", unavailable)
+    result = await reader(runtime).reachy(runtime.context)
+    assert result.state == "unavailable"
+    assert result.authenticated_session_available is None
+
+
+@pytest.mark.parametrize("time_change", ["expiry", "backwards", "non_utc"])
+async def test_final_session_await_rechecks_time(
+    runtime: Runtime, monkeypatch: Any, time_change: str
+) -> None:
+    await publish(runtime)
+    original = CurrentReachySessionChannel.revalidate
+
+    async def retime(self: Any, token: Any) -> Any:
+        result = await original(self, token)
+        if time_change == "expiry":
+            runtime.clock.current = runtime.context.principal.idle_expires_at
+        elif time_change == "backwards":
+            runtime.clock.current -= timedelta(seconds=1)
+        else:
+            runtime.clock.current = runtime.clock.current.astimezone(timezone(timedelta(hours=8)))
+        return result
+
+    monkeypatch.setattr(CurrentReachySessionChannel, "revalidate", retime)
+    with pytest.raises(PermissionError):
+        await reader(runtime).reachy(runtime.context)
+
+
+@pytest.mark.parametrize("method", ["reachy", "access"])
+async def test_malformed_context_is_denied_before_sql_or_sources(
+    runtime: Runtime, method: str
+) -> None:
+    malformed = OwnerRequestContext(
+        principal=runtime.context.principal.model_copy(
+            update={
+                "owner_generation": True,
+            }
+        )
+    )
+    runtime.statements.clear()
+    with pytest.raises((ValueError, TypeError)):
+        await getattr(reader(runtime), method)(malformed)
+    assert runtime.statements == []
+
+
+async def test_persisted_revocation_after_snapshot_is_denied(
+    runtime: Runtime, monkeypatch: Any
+) -> None:
+    await publish(runtime)
+    original = CurrentReachySessionChannel.snapshot
+
+    async def revoke(self: Any) -> Any:
+        token = await original(self)
+        with runtime.engine.begin() as conn:
+            conn.exec_driver_sql("UPDATE current_owner_authority SET owner_generation=2")
+        return token
+
+    monkeypatch.setattr(CurrentReachySessionChannel, "snapshot", revoke)
+    with pytest.raises(PermissionError):
+        await reader(runtime).reachy(runtime.context)

## tests/integration/storage/test_owner_read_runtime.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/storage/test_owner_read_runtime.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_read_runtime.py
index 2f1a479..a9bf133 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/storage/test_owner_read_runtime.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_read_runtime.py
@@ -33,20 +33,21 @@ from tuntun_core.api.profile_consent_dtos import (
 )
 from tuntun_core.bootstrap.owner_provider_budget_sources import (
     OwnerProviderBudgetReadSources,
 )
 from tuntun_core.services.budget.catalog import PriceCatalog
 from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
 from tuntun_core.services.providers.review import RuntimeProviderIdentity
 from tuntun_core.services.storage_time import utc_storage
 
 from tests.integration.storage import test_production_owner_passkeys as passkey_support
+from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources
 
 pytestmark = pytest.mark.asyncio
 
 
 class _UnavailableRuntimeIdentities:
     def require_current(self, provider: str) -> RuntimeProviderIdentity:
         del provider
         raise RuntimeError("synthetic runtime identity unavailable")
 
 
@@ -171,21 +172,20 @@ async def test_direct_passkey_read_rejects_changed_revoked_or_expired_authority(
     try:
         with pytest.raises(PermissionError):
             await service.passkeys(context)
     finally:
         await factory.aclose()
 
 
 async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
     migrated_database: Any,
 ) -> None:
-    from tuntun_core.api.middleware import OwnerApiBoundaryConfig
     from tuntun_core.api.owner_app import OwnerAppDependencies, create_owner_app
     from tuntun_core.bootstrap.action_memory import (
         build_sqlcipher_action_memory_runtime,
         build_sqlcipher_lifecycle_external_action_provider,
         install_lifecycle_external_action_provider,
     )
     from tuntun_core.bootstrap.container import (
         build_task1_identity_container,
         build_task1_sqlcipher_uow_factory,
     )
@@ -342,20 +342,21 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
             clock=clock,
             keys=keys,
             action_memory=actions,
             authentication=identity.identity_services.authentication,
             relying_party=WebAuthnRelyingParty(
                 rp_id=mutation_support._HTTP_RP_ID,
                 origin=mutation_support._HTTP_ORIGIN,
                 rp_name="Tuntun",
             ),
             provider_budget_read_sources=_provider_budget_sources(),
+            reachy_access_read_sources=_reachy_access_sources(),
         )
         backup_store = SqlManagedBackupCatalog(factory, clock=clock.now)
         expected_backup_states: dict[UUID, str] = {}
         for index in range(101):
             backup_id = UUID(int=10_000 + index)
             command = replace(
                 backup_support._create_command(
                     migrated_database.path.parent,
                     backup_id,
                     "owner-recovery-v1",
@@ -513,41 +514,35 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
         assert profile_result.display_label == profile_label
         assert enrollment_result.profile_id == profile_id
         assert {item.profile_id for item in profile_list_result.profiles} == {
             owner_id,
             profile_id,
             child_id,
         }
 
         unsupported_calls = (
             (runtime.reads.overview_reader, (context,)),
-            (runtime.reads.reachy_reader, (context,)),
             (runtime.reads.offline_capability_reader, (context,)),
             (runtime.reads.privacy_reader, (context,)),
-            (runtime.reads.access_config_reader, (context,)),
             (runtime.reads.approval_list_reader, (context, object())),
             (runtime.reads.owner_search_reader, (context, object())),
             (runtime.reads.search_status_reader, (context,)),
             (runtime.reads.audit_list_reader, (context, object())),
         )
-        assert len(unsupported_calls) == 9
+        assert len(unsupported_calls) == 7
         for reader, arguments in unsupported_calls:
             with pytest.raises(PermissionError, match="^owner_read_source_unavailable$"):
                 await reader(*arguments)
 
         app = create_owner_app(
             OwnerAppDependencies(
-                boundary=OwnerApiBoundaryConfig(
-                    access_mode="loopback",
-                    allowed_host="127.0.0.1:8787",
-                    allowed_origin=mutation_support._HTTP_ORIGIN,
-                ),
+                boundary=runtime.reads.bound_boundary,
                 auth=runtime.auth,
                 reads=runtime.reads,
                 profile_mutations=runtime.profile_mutations,
                 downloads=runtime.downloads,
             )
         )
         proof_key = ec.generate_private_key(ec.SECP256R1())
         transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 47000))
         async with httpx.AsyncClient(
             transport=transport,

## tests/integration/test_owner_provider_budget_http.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/test_owner_provider_budget_http.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_owner_provider_budget_http.py
index 65c87ac..73c6046 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/test_owner_provider_budget_http.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_owner_provider_budget_http.py
@@ -8,21 +8,20 @@ from typing import Any, cast
 from uuid import uuid4
 
 import httpx
 import pytest
 from cryptography.hazmat.primitives.asymmetric import ec
 from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
     SqlCloudActivationEvidenceStore,
 )
 from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
 from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
-from tuntun_core.api.middleware import OwnerApiBoundaryConfig
 from tuntun_core.api.owner_app import OwnerAppDependencies, create_owner_app
 from tuntun_core.bootstrap.action_memory import (
     build_sqlcipher_action_memory_runtime,
     build_sqlcipher_lifecycle_external_action_provider,
     install_lifecycle_external_action_provider,
 )
 from tuntun_core.bootstrap.container import (
     build_task1_identity_container,
     build_task1_sqlcipher_uow_factory,
 )
@@ -51,20 +50,21 @@ from tests.identity_support import task1_test_identity_keys
 from tests.integration.data_lifecycle.test_export_delete import (
     _CompletingManagedBackupCatalog,
     _profile_export_verifier,
     _profile_export_writer,
 )
 from tests.integration.providers import test_sql_cloud_activation_evidence_store as activation
 from tests.integration.storage import test_owner_profile_mutations as mutation_support
 from tests.integration.storage import test_owner_provider_budget_views as provider_support
 from tests.integration.storage import test_production_owner_passkeys as passkeys
 from tests.security.test_loopback_dpop import _proof
+from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources
 
 pytestmark = pytest.mark.asyncio
 pytest_plugins = ("tests.integration.storage.conftest",)
 
 
 async def _sources(
     *,
     engine: Any,
     factory: Any,
     clock: Any,
@@ -214,43 +214,40 @@ async def test_authenticated_provider_budget_reads_expose_real_evidence_and_deny
             relying_party=WebAuthnRelyingParty(
                 rp_id=mutation_support._HTTP_RP_ID,
                 origin=mutation_support._HTTP_ORIGIN,
                 rp_name="Tuntun",
             ),
             provider_budget_read_sources=await _sources(
                 engine=engine,
                 factory=factory,
                 clock=clock,
             ),
+            reachy_access_read_sources=_reachy_access_sources(),
         )
         reservation_runtime = SimpleNamespace(
             engine=engine,
             household=household_id,
             clock=clock,
         )
         provider_support._seed_reservation(
             cast(Any, reservation_runtime),
             state="settled",
             amount=25_000_000,
         )
         provider_support._seed_reservation(
             cast(Any, reservation_runtime),
             state="reserved",
             amount=50_000_000,
         )
         app = create_owner_app(
             OwnerAppDependencies(
-                boundary=OwnerApiBoundaryConfig(
-                    access_mode="loopback",
-                    allowed_host="127.0.0.1:8787",
-                    allowed_origin=mutation_support._HTTP_ORIGIN,
-                ),
+                boundary=runtime.reads.bound_boundary,
                 auth=runtime.auth,
                 reads=runtime.reads,
                 profile_mutations=runtime.profile_mutations,
                 downloads=runtime.downloads,
             )
         )
         proof_key = ec.generate_private_key(ec.SECP256R1())
         transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 47000))
         async with httpx.AsyncClient(
             transport=transport,

## tests/integration/test_owner_reachy_access_http.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/test_owner_reachy_access_http.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_owner_reachy_access_http.py
index e69de29..92516ec 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/test_owner_reachy_access_http.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_owner_reachy_access_http.py
@@ -0,0 +1,158 @@
+from __future__ import annotations
+
+import base64
+import json
+from dataclasses import replace
+from typing import Any
+from uuid import uuid4
+
+import httpx
+import pytest
+from cryptography.hazmat.primitives.asymmetric import ec
+from tuntun_core.api.owner_app import OwnerAppDependencies, create_owner_app
+from tuntun_core.bootstrap.action_memory import build_sqlcipher_action_memory_runtime
+from tuntun_core.bootstrap.container import (
+    build_task1_identity_container,
+    build_task1_sqlcipher_uow_factory,
+)
+from tuntun_core.bootstrap.owner_read_views import build_owner_read_ports
+from tuntun_core.services.auth.owner_passkeys import build_production_owner_auth_ports
+from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
+from tuntun_core.services.budget.evidence import BudgetEvidenceService
+
+from tests.identity_support import task1_test_identity_keys
+from tests.integration.storage import test_owner_profile_mutations as support
+from tests.integration.storage import test_production_owner_passkeys as passkeys
+from tests.security.test_loopback_dpop import _proof
+from tests.unit.api.test_owner_reachy_access_sources import sources
+
+pytestmark = pytest.mark.asyncio
+pytest_plugins = ("tests.integration.storage.conftest",)
+
+
+async def test_authenticated_reachy_access_reads_real_sources_and_denies_revocation(
+    migrated_database: Any,
+) -> None:
+    engine = migrated_database.engine
+    passkey = ec.generate_private_key(ec.SECP256R1())
+    household, owner = passkeys._seed_owner_and_passkey(engine, passkey)
+    with engine.begin() as connection:
+        connection.exec_driver_sql(
+            "UPDATE webauthn_credentials SET rp_id=?,origin=?",
+            (support._HTTP_RP_ID, support._HTTP_ORIGIN),
+        )
+    keys, clock = task1_test_identity_keys(), support.Clock()
+    factory = build_task1_sqlcipher_uow_factory(engine, clock, keys)
+    try:
+        identity = build_task1_identity_container(
+            factory, clock, keys, action_authorities_installed=True
+        )
+        actions = build_sqlcipher_action_memory_runtime(
+            factory,
+            clock,
+            keys,
+            identity_services=identity.identity_services,
+            budget_evidence=BudgetEvidenceService(bytes(range(32)), "synthetic-budget", clock),
+        )
+        auth = build_production_owner_auth_ports(
+            uow_factory=factory,
+            clock=clock,
+            relying_party=WebAuthnRelyingParty(
+                rp_id=support._HTTP_RP_ID, origin=support._HTTP_ORIGIN, rp_name="Tuntun"
+            ),
+            local_authentication=identity.identity_services.authentication,
+            binding_root=keys.action_parameters.root_key,
+            binding_key_id=keys.action_parameters.key_id,
+        )
+        src = sources()
+        await src.current_session.publish(uuid4(), object())
+        src.supervisor.latch_disconnect_degraded(("private synthetic disconnect",))
+        src.privacy_authority.close_and_capture()
+        reads = build_owner_read_ports(
+            household_id=household,
+            async_uow_factory=factory,
+            clock=clock,
+            keys=keys,
+            auth=auth,
+            memory_queries=actions.memory_queries,
+            action_proposals=actions.action_proposals,
+            consents=actions.child_memory_consents,
+            provider_budget_read_sources=support._provider_budget_sources(),
+            reachy_access_read_sources=src,
+        )
+        assert reads.bound_boundary is src.boundary
+        with pytest.raises((TypeError, ValueError)):
+            OwnerAppDependencies(boundary=replace(src.boundary), auth=auth, reads=reads)
+        app = create_owner_app(OwnerAppDependencies(boundary=src.boundary, auth=auth, reads=reads))
+        proof_key = ec.generate_private_key(ec.SECP256R1())
+        async with httpx.AsyncClient(
+            transport=httpx.ASGITransport(app=app, client=("127.0.0.1", 47000)),
+            base_url=support._HTTP_ORIGIN,
+            headers={"Origin": support._HTTP_ORIGIN},
+        ) as client:
+            assert (await client.get("/api/v1/reachy")).status_code == 401
+            options = await client.post("/api/v1/auth/login/passkey/options", json={})
+            assert options.status_code == 200, options.text
+            challenge = json.loads(base64.b64decode(options.json()["public_key_options_json_b64"]))
+            login = await client.post(
+                "/api/v1/auth/login/passkey/verify",
+                json={
+                    "assertion": passkeys._assertion(
+                        private_key=passkey,
+                        challenge=passkeys._unb64url(challenge["challenge"]),
+                        user_handle=passkeys._user_handle(household, owner),
+                        origin=support._HTTP_ORIGIN,
+                        rp_id=support._HTTP_RP_ID,
+                    ).model_dump(mode="json"),
+                    "proof_public_key_p256_jwk_b64": passkeys._proof_public_key_b64(proof_key),
+                },
+            )
+            assert login.status_code == 200, login.text
+            token, nonce = login.json()["loopback_token"], login.json()["proof_nonce"]
+
+            async def signed(path: str) -> httpx.Response:
+                nonlocal nonce
+                response = await client.get(
+                    path,
+                    headers={
+                        "Authorization": f"Tuntun {token}",
+                        "DPoP": _proof(
+                            proof_key,
+                            method="GET",
+                            url=support._HTTP_ORIGIN + path,
+                            body=b"",
+                            token=token,
+                            nonce=nonce,
+                            jti=str(uuid4()),
+                        ),
+                    },
+                )
+                nonce = response.headers.get("dpop-nonce", nonce)
+                assert response.headers["cache-control"] == "no-store"
+                return response
+
+            reachy = await signed("/api/v1/reachy")
+            assert reachy.status_code == 200, reachy.text
+            body = reachy.json()
+            assert body["state"] == "degraded"
+            assert body["transport_configured"] is True
+            assert body["transport_ready"] is False
+            assert body["authenticated_session_available"] is True
+            assert body["privacy_closed"] is True
+            assert "private synthetic disconnect" not in reachy.text
+            access = await signed("/api/v1/access")
+            assert access.status_code == 200, access.text
+            assert access.json() == {
+                "access_mode": "loopback",
+                "lan_https": None,
+                "observed_at": body["observed_at"],
+            }
+            with engine.begin() as connection:
+                connection.exec_driver_sql(
+                    "UPDATE current_owner_authority SET owner_generation=2 WHERE household_id=?",
+                    (str(household),),
+                )
+            assert (await signed("/api/v1/reachy")).status_code == 401
+            assert (await signed("/api/v1/access")).status_code == 401
+    finally:
+        await factory.aclose()

## tests/unit/api/test_owner_profile_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/unit/api/test_owner_profile_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_profile_composition.py
index 2fa26ec..46e4190 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/unit/api/test_owner_profile_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_profile_composition.py
@@ -10,37 +10,47 @@ from tuntun_core.bootstrap.owner_mutations import build_owner_profile_mutation_r
 
 def test_owner_profile_composition_requires_provider_budget_sources_keyword() -> None:
     parameter = inspect.signature(build_owner_profile_mutation_runtime).parameters[
         "provider_budget_read_sources"
     ]
 
     assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
     assert parameter.default is inspect.Parameter.empty
 
 
+def test_owner_profile_composition_requires_reachy_access_sources_keyword() -> None:
+    parameter = inspect.signature(build_owner_profile_mutation_runtime).parameters[
+        "reachy_access_read_sources"
+    ]
+    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
+    assert parameter.default is inspect.Parameter.empty
+
+
 @pytest.mark.parametrize("bad_household", [None, "household", 1])
 def test_owner_profile_composition_requires_exact_household(bad_household):
     with pytest.raises(TypeError, match="owner profile composition"):
         build_owner_profile_mutation_runtime(
             household_id=bad_household,
             async_uow_factory=SimpleNamespace(),
             clock=SimpleNamespace(),
             keys=SimpleNamespace(),
             action_memory=SimpleNamespace(),
             authentication=SimpleNamespace(),
             relying_party=SimpleNamespace(),
             provider_budget_read_sources=SimpleNamespace(),
+            reachy_access_read_sources=SimpleNamespace(),
         )
 
 
 def test_owner_profile_composition_rejects_incomplete_runtime():
     with pytest.raises(TypeError, match="owner profile composition"):
         build_owner_profile_mutation_runtime(
             household_id=uuid4(),
             async_uow_factory=SimpleNamespace(),
             clock=SimpleNamespace(),
             keys=SimpleNamespace(),
             action_memory=SimpleNamespace(),
             authentication=SimpleNamespace(),
             relying_party=SimpleNamespace(),
             provider_budget_read_sources=SimpleNamespace(),
+            reachy_access_read_sources=SimpleNamespace(),
         )

## tests/unit/api/test_owner_reachy_access_sources.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/unit/api/test_owner_reachy_access_sources.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_reachy_access_sources.py
index e69de29..d0c043d 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/unit/api/test_owner_reachy_access_sources.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_reachy_access_sources.py
@@ -0,0 +1,137 @@
+from __future__ import annotations
+
+import importlib
+import importlib.util
+from dataclasses import FrozenInstanceError, replace
+from typing import Any
+from uuid import uuid4
+
+import pytest
+from tuntun_core.adapters.reachy.current_session import (
+    CoreDisconnectSafetyFacade,
+    CurrentReachySessionChannel,
+)
+from tuntun_core.adapters.reachy.session import ReachyTransportSupervisorState
+from tuntun_core.api.middleware import OwnerApiBoundaryConfig
+from tuntun_core.bootstrap.container import (
+    PrivacyPostResponseProductionRuntime,
+    ProductionContainer,
+)
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
+
+MODULE = "tuntun_core.bootstrap.owner_reachy_access_sources"
+
+
+def boundary() -> OwnerApiBoundaryConfig:
+    return OwnerApiBoundaryConfig(
+        access_mode="loopback",
+        allowed_host="127.0.0.1:8787",
+        allowed_origin="http://127.0.0.1:8787",
+    )
+
+
+def channel() -> CurrentReachySessionChannel:
+    async def cancel(turn: object, reason: str) -> None:
+        raise AssertionError("status read must not cancel a turn")
+
+    return CurrentReachySessionChannel(
+        safety=CoreDisconnectSafetyFacade(active_turn_id=lambda: None, cancel_turn=cancel)
+    )
+
+
+def sources(**overrides: Any) -> Any:
+    assert importlib.util.find_spec(MODULE) is not None, "real owner Reachy/access sources required"
+    values = {
+        "boundary": boundary(),
+        "supervisor": ReachyTransportSupervisorState(),
+        "current_session": channel(),
+        "privacy_authority": PrivacyAuthorityStore(uuid4()),
+    }
+    values.update(overrides)
+    return importlib.import_module(MODULE).OwnerReachyAccessReadSources(**values)
+
+
+def test_sources_preserve_exact_references_are_frozen_and_redacted() -> None:
+    config, supervisor, session, privacy = (
+        boundary(),
+        ReachyTransportSupervisorState(),
+        channel(),
+        PrivacyAuthorityStore(uuid4()),
+    )
+    result = sources(
+        boundary=config, supervisor=supervisor, current_session=session, privacy_authority=privacy
+    )
+    assert result.boundary is config
+    assert result.supervisor is supervisor
+    assert result.current_session is session
+    assert result.privacy_authority is privacy
+    assert repr(result) == "OwnerReachyAccessReadSources()"
+    with pytest.raises(FrozenInstanceError):
+        result.supervisor = None
+
+
+def test_sources_allow_explicit_absence_only() -> None:
+    result = sources(supervisor=None, current_session=None, privacy_authority=None)
+    assert result.supervisor is result.current_session is result.privacy_authority is None
+
+
+@pytest.mark.parametrize(
+    "field", ["boundary", "supervisor", "current_session", "privacy_authority"]
+)
+def test_sources_reject_wrong_concrete_types(field: str) -> None:
+    with pytest.raises(TypeError):
+        sources(**{field: object()})
+
+
+@pytest.mark.parametrize("field", ["supervisor", "current_session"])
+def test_sources_reject_partial_transport(field: str) -> None:
+    with pytest.raises(TypeError):
+        sources(**{field: None})
+
+
+def test_sources_reject_lan_boundary() -> None:
+    lan = OwnerApiBoundaryConfig(
+        access_mode="lan_https",
+        allowed_host="tuntun.home.arpa:8443",
+        allowed_origin="https://tuntun.home.arpa:8443",
+    )
+    with pytest.raises((TypeError, ValueError)):
+        sources(boundary=lan)
+
+
+def test_sources_reject_subclasses() -> None:
+    class AlternateSupervisor(ReachyTransportSupervisorState):
+        pass
+
+    with pytest.raises(TypeError):
+        sources(supervisor=AlternateSupervisor())
+    result = sources()
+    assert replace(result, privacy_authority=None).privacy_authority is None
+
+
+def test_container_source_factory_preserves_owned_privacy_without_observation(
+    monkeypatch: Any,
+) -> None:
+    # Only the no-I/O factory seam is under test; real construction is covered
+    # separately by test_production_container_builds_one_shared_core_transport_composition.
+    container = object.__new__(ProductionContainer)
+    src = sources()
+    container.reachy_transport_supervisor = src.supervisor
+    container.current_reachy_session = src.current_session
+    runtime = object.__new__(PrivacyPostResponseProductionRuntime)
+    object.__setattr__(runtime, "authority", src.privacy_authority)
+    container.privacy_post_response = runtime
+
+    def forbidden(self: Any) -> Any:
+        raise AssertionError("source composition must not observe state")
+
+    monkeypatch.setattr(PrivacyAuthorityStore, "state_snapshot", forbidden)
+    monkeypatch.setattr(ReachyTransportSupervisorState, "ready", property(forbidden))
+    result = container.owner_reachy_access_read_sources(src.boundary)
+    assert result.boundary is src.boundary
+    assert result.supervisor is src.supervisor
+    assert result.current_session is src.current_session
+    assert result.privacy_authority is src.privacy_authority
+    object.__setattr__(runtime, "authority", object())
+    with pytest.raises(TypeError):
+        container.owner_reachy_access_read_sources(src.boundary)

## tests/unit/api/test_owner_read_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/unit/api/test_owner_read_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_read_composition.py
index 4a5b0b4..189dbab 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/unit/api/test_owner_read_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_read_composition.py
@@ -31,20 +31,22 @@ from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthS
 from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
 from tuntun_core.services.budget.catalog import PriceCatalog
 from tuntun_core.services.identity.consent import ConsentService
 from tuntun_core.services.identity.runtime import (
     Task1IdentityKeyBundle,
     Task1IdentityKeyMaterial,
 )
 from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
 from tuntun_core.services.providers.review import RuntimeProviderIdentity
 
+from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources
+
 _NOW = datetime(2026, 9, 20, 8, 0, tzinfo=UTC)
 
 
 class _Clock:
     def now(self) -> datetime:
         return _NOW
 
     def monotonic(self) -> float:
         return _NOW.timestamp()
 
@@ -145,20 +147,21 @@ def test_owner_profile_runtime_requires_real_read_bundle() -> None:
 def test_owner_profile_runtime_builds_reads_once_from_existing_sources(
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     household_id = uuid4()
     factory = object.__new__(AsyncUnitOfWorkFactory)
     keys = _keys()
     clock = _Clock()
     service = _service_with_passkey_spy([])
     auth = _auth(service)
     provider_budget_sources = _provider_budget_sources()
+    reachy_access_sources = _reachy_access_sources()
     reads = object.__new__(OwnerReadPorts)
     action_memory = object.__new__(ActionMemoryRuntime)
     child_memory_consents = _consents()
     memory_queries = object.__new__(LocalMemoryQueryService)
     action_proposals = object.__new__(ActionProposalService)
     for name in (
         "action_provider_registry",
         "action_results",
         "action_provenance",
         "local_action_sources",
@@ -220,33 +223,35 @@ def test_owner_profile_runtime_builds_reads_once_from_existing_sources(
     with pytest.raises(TypeError, match="owner profile composition is incomplete"):
         owner_mutations.build_owner_profile_mutation_runtime(
             household_id=household_id,
             async_uow_factory=factory,
             clock=clock,
             keys=keys,
             action_memory=action_memory,
             authentication=authentication,
             relying_party=relying_party,
             provider_budget_read_sources=provider_budget_sources,
+            reachy_access_read_sources=reachy_access_sources,
         )
     assert read_calls == []
     object.__setattr__(action_memory, "child_memory_consents", child_memory_consents)
 
     runtime = owner_mutations.build_owner_profile_mutation_runtime(
         household_id=household_id,
         async_uow_factory=factory,
         clock=clock,
         keys=keys,
         action_memory=action_memory,
         authentication=authentication,
         relying_party=relying_party,
         provider_budget_read_sources=provider_budget_sources,
+        reachy_access_read_sources=reachy_access_sources,
     )
 
     assert runtime.auth is auth
     assert runtime.auth.login is service
     assert runtime.auth.loopback_proofs is service
     assert runtime.auth.sessions is service
     assert runtime.auth.step_up is service
     assert runtime.auth.credentials is service
     assert runtime.reads is reads
     assert runtime.memory_approvals is locator
@@ -254,20 +259,21 @@ def test_owner_profile_runtime_builds_reads_once_from_existing_sources(
     assert read_calls[0] == {
         "household_id": household_id,
         "async_uow_factory": factory,
         "clock": clock,
         "keys": keys,
         "auth": auth,
         "memory_queries": memory_queries,
         "action_proposals": action_proposals,
         "consents": child_memory_consents,
         "provider_budget_read_sources": provider_budget_sources,
+        "reachy_access_read_sources": reachy_access_sources,
     }
     assert len(locator_calls) == 1
     assert locator_calls[0]["consents"] is child_memory_consents
 
 
 @pytest.mark.asyncio
 async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     module = _composition_module()
@@ -275,25 +281,27 @@ async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
     factory = object.__new__(AsyncUnitOfWorkFactory)
     keys = _keys()
     clock = _Clock()
     passkey_calls: list[OwnerRequestContext] = []
     service = _service_with_passkey_spy(passkey_calls)
     auth = _auth(service)
     memory_queries = object.__new__(LocalMemoryQueryService)
     action_proposals = object.__new__(ActionProposalService)
     consents = _consents()
     provider_budget_sources = _provider_budget_sources()
+    reachy_access_sources = _reachy_access_sources()
     metadata_captured: dict[str, object] = {}
     backup_captured: dict[str, object] = {}
     memory_captured: dict[str, object] = {}
     consent_captured: dict[str, object] = {}
     provider_budget_captured: dict[str, object] = {}
+    reachy_access_captured: dict[str, object] = {}
     backup_result = object()
 
     class _Metadata:
         def __init__(self, **dependencies: object) -> None:
             metadata_captured.update(dependencies)
 
         async def profile(self, context: OwnerRequestContext, profile_id: UUID) -> object:
             return (context, profile_id)
 
         async def profiles(self, context: OwnerRequestContext, filters: object) -> object:
@@ -334,35 +342,47 @@ async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
     class _ProviderBudget:
         def __init__(self, **dependencies: object) -> None:
             provider_budget_captured.update(dependencies)
 
         async def providers(self, context: OwnerRequestContext) -> object:
             return ("providers", context)
 
         async def budget(self, context: OwnerRequestContext) -> object:
             return ("budget", context)
 
+    class _ReachyAccess:
+        def __init__(self, **dependencies: object) -> None:
+            reachy_access_captured.update(dependencies)
+
+        async def reachy(self, context: OwnerRequestContext) -> object:
+            return ("reachy", context)
+
+        async def access(self, context: OwnerRequestContext) -> object:
+            return ("access", context)
+
+    monkeypatch.setattr(module, "OwnerReachyAccessReader", _ReachyAccess, raising=False)
     monkeypatch.setattr(module, "SqlOwnerMetadataReader", _Metadata)
     monkeypatch.setattr(module, "SqlOwnerBackupReader", _Backups, raising=False)
     monkeypatch.setattr(module, "SqlOwnerMemoryReader", _Memories, raising=False)
     monkeypatch.setattr(module, "SqlOwnerConsentReader", _Consents, raising=False)
     monkeypatch.setattr(module, "SqlOwnerProviderBudgetReader", _ProviderBudget, raising=False)
     reads = module.build_owner_read_ports(
         household_id=household_id,
         async_uow_factory=factory,
         clock=clock,
         keys=keys,
         auth=auth,
         memory_queries=memory_queries,
         action_proposals=action_proposals,
         consents=consents,
         provider_budget_read_sources=provider_budget_sources,
+        reachy_access_read_sources=reachy_access_sources,
     )
 
     assert type(reads) is OwnerReadPorts
     expected_dependencies = {
         "household_id": household_id,
         "async_uow_factory": factory,
         "clock": clock,
         "keys": keys,
         "authority": service,
     }
@@ -381,47 +401,55 @@ async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
         "consents": consents,
     }
     assert provider_budget_captured == {
         "household_id": household_id,
         "async_uow_factory": factory,
         "clock": clock,
         "authority": service,
         "sources": provider_budget_sources,
     }
     assert reads.memory_reader.__self__ is reads.memory_list_reader.__self__
+    assert reachy_access_captured == {
+        "household_id": household_id,
+        "async_uow_factory": factory,
+        "clock": clock,
+        "authority": service,
+        "sources": reachy_access_sources,
+    }
+    assert reads.bound_boundary is reachy_access_sources.boundary
     context = OwnerRequestContext(principal=_principal(household_id))
     await reads.passkeys(context)
     assert passkey_calls == [context]
     filters = BackupFilter()
     assert await reads.backups(context, filters) == (context, filters, backup_result)
     profile_id = uuid4()
     assert await reads.consents(context, profile_id) == (context, profile_id)
     assert await reads.providers(context) == ("providers", context)
     assert await reads.budget(context) == ("budget", context)
+    assert await reads.reachy(context) == ("reachy", context)
+    assert await reads.access(context) == ("access", context)
 
     wrong_context = OwnerRequestContext(principal=_principal(uuid4()))
     with pytest.raises(PermissionError, match="owner_read_household_mismatch"):
         await reads.passkeys(wrong_context)
     assert passkey_calls == [context]
 
     unsupported_calls = (
         (reads.overview_reader, (context,)),
-        (reads.reachy_reader, (context,)),
         (reads.offline_capability_reader, (context,)),
         (reads.privacy_reader, (context,)),
-        (reads.access_config_reader, (context,)),
         (reads.approval_list_reader, (context, object())),
         (reads.owner_search_reader, (context, object())),
         (reads.search_status_reader, (context,)),
         (reads.audit_list_reader, (context, object())),
     )
-    assert len(unsupported_calls) == 9
+    assert len(unsupported_calls) == 7
     for reader, arguments in unsupported_calls:
         with pytest.raises(PermissionError, match="^owner_read_source_unavailable$"):
             await reader(*arguments)
 
 
 @pytest.mark.parametrize(
     "replacement",
     [
         OwnerAuthPorts(login=None, loopback_proofs=None, sessions=None),
         OwnerAuthPorts(
@@ -453,20 +481,21 @@ def test_owner_read_builder_rejects_incomplete_authority_before_source(
         module.build_owner_read_ports(
             household_id=uuid4(),
             async_uow_factory=object.__new__(AsyncUnitOfWorkFactory),
             clock=_Clock(),
             keys=_keys(),
             auth=replacement,
             memory_queries=memory_queries,
             action_proposals=action_proposals,
             consents=consents,
             provider_budget_read_sources=provider_budget_sources,
+            reachy_access_read_sources=_reachy_access_sources(),
         )
     assert source_calls == []
 
 
 def test_owner_read_builder_rejects_split_authority_before_source(
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     module = _composition_module()
     service = _service_with_passkey_spy([])
     other = _service_with_passkey_spy([])
@@ -492,32 +521,34 @@ def test_owner_read_builder_rejects_split_authority_before_source(
         module.build_owner_read_ports(
             household_id=uuid4(),
             async_uow_factory=object.__new__(AsyncUnitOfWorkFactory),
             clock=_Clock(),
             keys=_keys(),
             auth=split,
             memory_queries=memory_queries,
             action_proposals=action_proposals,
             consents=consents,
             provider_budget_read_sources=provider_budget_sources,
+            reachy_access_read_sources=_reachy_access_sources(),
         )
     assert source_calls == []
 
 
 def test_owner_read_builder_requires_exact_runtime_dependencies() -> None:
     module = _composition_module()
     parameters = inspect.signature(module.build_owner_read_ports).parameters
     for name in (
         "memory_queries",
         "action_proposals",
         "consents",
         "provider_budget_read_sources",
+        "reachy_access_read_sources",
     ):
         assert name in parameters
         assert parameters[name].kind is inspect.Parameter.KEYWORD_ONLY
         assert parameters[name].default is inspect.Parameter.empty
 
     household_id = uuid4()
     factory = object.__new__(AsyncUnitOfWorkFactory)
     keys = _keys()
     service = _service_with_passkey_spy([])
     auth = _auth(service)
@@ -537,47 +568,51 @@ def test_owner_read_builder_requires_exact_runtime_dependencies() -> None:
         module.build_owner_read_ports(
             household_id=household_id,
             async_uow_factory=factory,
             clock=_Clock(),
             keys=keys,
             auth=auth,
             memory_queries=cast(Any, object()),
             action_proposals=action_proposals,
             consents=consents,
             provider_budget_read_sources=provider_budget_sources,
+            reachy_access_read_sources=_reachy_access_sources(),
         )
     with pytest.raises(TypeError, match="owner read composition is incomplete"):
         module.build_owner_read_ports(
             household_id=household_id,
             async_uow_factory=factory,
             clock=_Clock(),
             keys=keys,
             auth=auth,
             memory_queries=memory_queries,
             action_proposals=cast(Any, object()),
             consents=consents,
             provider_budget_read_sources=provider_budget_sources,
+            reachy_access_read_sources=_reachy_access_sources(),
         )
     with pytest.raises(TypeError, match="owner read composition is incomplete"):
         module.build_owner_read_ports(
             household_id=household_id,
             async_uow_factory=factory,
             clock=_Clock(),
             keys=keys,
             auth=auth,
             memory_queries=memory_queries,
             action_proposals=action_proposals,
             consents=cast(Any, object()),
             provider_budget_read_sources=provider_budget_sources,
+            reachy_access_read_sources=_reachy_access_sources(),
         )
     with pytest.raises(TypeError, match="owner read composition is incomplete"):
         module.build_owner_read_ports(
             household_id=household_id,
             async_uow_factory=factory,
             clock=_Clock(),
             keys=keys,
             auth=auth,
             memory_queries=memory_queries,
             action_proposals=action_proposals,
             consents=consents,
             provider_budget_read_sources=cast(Any, object()),
+            reachy_access_read_sources=_reachy_access_sources(),
         )
