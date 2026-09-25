# Incremental owner-backup task 5-v3

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty paths compared with captured turn baseline, clean paths with HEAD, new paths with empty.


## apps/admin/src/api/client.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/api/client.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/client.ts
index d7be80d..417550c 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/api/client.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/client.ts
@@ -172,20 +172,23 @@ const OWNER_PATH_PARAMETER_RULES = {
   "/api/v1/providers/{provider}/review": {provider: "provider"},
   "/api/v1/reachy/gestures/{gesture}/test": {gesture: "gesture"},
   "/api/v1/backups/{backup_id}/verify": {backup_id: "backup_handle"},
   "/api/v1/backups/{backup_id}/restore": {backup_id: "backup_handle"},
   "/api/v1/downloads/{one_time_token}": {one_time_token: "one_time_token"},
 } as const satisfies {
   readonly [P in OwnerPathWithPathParameters]: PathParameterRuleMapFor<P>;
 };
 
 const OWNER_READ_QUERY_PARAMETERS = {
+  "/api/v1/backups": {
+    cursor: {kind: "cursor"},
+  },
   "/api/v1/profiles": {
     active: {kind: "boolean"},
     cursor: {kind: "cursor"},
     limit: {kind: "limit", minimum: 1, maximum: 100},
     profile_class: {kind: "token", maximumLength: 64},
   },
   "/api/v1/memories": {
     consent_health: {kind: "list", maximumItems: 4, itemMaximumLength: 64},
     created_after: {kind: "date_time"},
     created_before: {kind: "date_time"},
@@ -826,20 +829,21 @@ export type OwnerClientAccessMode = "lan_https" | "loopback";
 export type OwnerDownloadArtifact = Readonly<{
   bytes: Uint8Array;
   filename: string;
   mediaType: "application/json" | "application/octet-stream";
 }>;
 
 type CommonTuntunClientOptions = Readonly<{
   baseOrigin: string;
   transport: (request: LoopbackTransportRequest) => Promise<Response>;
   idempotencyKey?: () => string;
+  onAuthenticationCleared?: () => void;
   requestTimeoutMs?: number;
   downloadTimeoutMs?: number;
 }>;
 
 export type LoopbackTuntunClientOptions = CommonTuntunClientOptions &
   Readonly<{
     accessMode?: "loopback";
     token: string;
     proofNonce: string;
     signProof: (input: LoopbackProofInput) => Promise<string>;
@@ -919,20 +923,21 @@ export function classifyOwnerBaseOrigin(value: string): OwnerClientAccessMode {
     return "lan_https";
   }
 }
 
 export class TuntunClient {
   readonly #baseOrigin: string;
   readonly #transport: (request: LoopbackTransportRequest) => Promise<Response>;
   readonly #idempotencyKey: () => string;
   readonly #requestTimeoutMs: number;
   readonly #downloadTimeoutMs: number;
+  readonly #onAuthenticationCleared: (() => void) | undefined;
   #auth: OwnerAuthState | null;
   #generation = 0;
   #requestTail: Promise<void> = Promise.resolve();
   #downloadTail: Promise<void> = Promise.resolve();
   #downloadQueueDepth = 0;
   readonly #activeDownloadControllers = new Set<AbortController>();
   readonly #downloadControllersWithHeaders = new Set<AbortController>();
   #logoutPending = false;
 
   constructor(options: TuntunClientOptions) {
@@ -956,22 +961,29 @@ export class TuntunClient {
       this.#auth = {
         mode: "loopback",
         proofNonce: requireOpaqueValue(options.proofNonce, "proof nonce"),
         signProof: options.signProof,
         token: requireOpaqueValue(options.token, "loopback token"),
       };
     }
     if (options.idempotencyKey !== undefined && typeof options.idempotencyKey !== "function") {
       throw new TypeError("idempotency key factory must be callable");
     }
+    if (
+      options.onAuthenticationCleared !== undefined &&
+      typeof options.onAuthenticationCleared !== "function"
+    ) {
+      throw new TypeError("authentication observer must be callable");
+    }
     this.#transport = options.transport;
     this.#idempotencyKey = options.idempotencyKey ?? (() => crypto.randomUUID());
+    this.#onAuthenticationCleared = options.onAuthenticationCleared;
     this.#requestTimeoutMs = requireRequestTimeoutMs(options.requestTimeoutMs);
     this.#downloadTimeoutMs = requireDownloadTimeoutMs(options.downloadTimeoutMs);
   }
 
   read<P extends OwnerJsonReadPath>(
     path: P,
     options?: RequestOptions<OperationFor<P, "GET">>,
   ): Promise<OwnerReadResponse<P>> {
     return this.request("GET", path, options);
   }
@@ -1438,23 +1450,31 @@ export class TuntunClient {
     });
   }
 
   clear(): void {
     this.#clearAuthentication(
       new TuntunClientProtocolError("session was cleared during download"),
     );
   }
 
   #clearAuthentication(reason: TuntunClientProtocolError): void {
+    const authenticationChanged = this.#auth !== null;
     this.#generation += 1;
     this.#auth = null;
     this.#abortActiveDownloads(reason);
+    if (authenticationChanged) {
+      try {
+        this.#onAuthenticationCleared?.();
+      } catch {
+        // Observation cannot replace the authentication-clearing outcome.
+      }
+    }
   }
 
   isAuthenticated(): boolean {
     return this.#auth !== null;
   }
 
   #abortActiveDownloads(reason: TuntunClientProtocolError): void {
     for (const controller of this.#activeDownloadControllers) {
       controller.abort(reason);
     }

## apps/admin/src/api/owner-console-client.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/api/owner-console-client.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.ts
index a1f3ccd..f332f91 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/api/owner-console-client.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.ts
@@ -239,36 +239,39 @@ export type AdminMutationRequest =
   | {
       method: "POST";
       path: "/api/v1/backups/{backup_id}/restore";
       pathParams: PathParameters<"/api/v1/backups/{backup_id}/restore", "post">;
       payload: PreparedMutationBody<"/api/v1/backups/{backup_id}/restore", "post">;
     };
 
 export type AdminApiClient = {
   activatePrivacyShield: () => Promise<PrivacyView>;
   authorityFreshMs: () => number;
+  backupPage: (cursor?: string | null) => Promise<AdminReadViews["backups"]>;
   capabilities: () => Promise<OwnerConsoleCapabilitiesView>;
   clearSession: () => void;
   completeStepUp: (
     required: StepUpRequired,
     response?: {pin?: string},
   ) => Promise<string>;
   downloadOneTime: (oneTimeToken: string) => Promise<OwnerDownloadArtifact>;
   isAuthenticated: () => boolean;
   loginWithPasskey: () => Promise<void>;
   logout: () => Promise<void>;
   mutate: <Result>(
     request: AdminMutationRequest,
     stepUp: (required: StepUpRequired) => Promise<string>,
   ) => Promise<Result>;
   read: <Key extends AdminReadKey>(key: Key) => Promise<AdminReadViews[Key]>;
   searchOwnerConsole: (query: string, limit?: number) => Promise<OwnerSearchView>;
+  sessionRevision: () => number;
+  subscribeSessionChanges: (listener: (revision: number) => void) => () => void;
   subscribeStatusEvents: (
     onEvent: (event: StatusEventView) => void,
     options?: {
       maxReconnects?: number;
       onStale?: (reason: StatusStreamStaleReason) => void;
       signal?: AbortSignal;
     },
   ) => () => void;
 };
 
@@ -291,58 +294,84 @@ export function createAdminApiClient(
 ): AdminApiClient {
   const fetchImpl = options.fetch ?? globalThis.fetch?.bind(globalThis);
   const baseOrigin = options.baseOrigin ?? currentLoopbackOrigin();
   const baseOriginAccessMode = classifyOwnerBaseOrigin(baseOrigin);
   const authorityFreshMs = AUTHORITY_FRESH_MS;
   let proofKey: ProofKeyState | null = null;
   let client: TuntunClient | null =
     options.initialSession === undefined
       ? null
       : clientFromSession(options.initialSession);
+  let sessionRevision = 0;
+  const sessionChangeListeners = new Set<(revision: number) => void>();
+
+  function publishSessionChange(): void {
+    sessionRevision += 1;
+    for (const listener of sessionChangeListeners) listener(sessionRevision);
+  }
+
+  function handleConcreteClientAuthenticationCleared(
+    clearedClient: TuntunClient,
+  ): void {
+    if (client !== clearedClient) return;
+    client = null;
+    proofKey = null;
+    publishSessionChange();
+  }
 
   function clientFromSession(session: LoopbackSessionView): TuntunClient {
     if (!isOwnerSessionView(session)) {
       throw new TuntunClientProtocolError("owner session is invalid");
     }
+    let concreteClient: TuntunClient | null = null;
+    const onAuthenticationCleared = () => {
+      if (concreteClient !== null) {
+        handleConcreteClientAuthenticationCleared(concreteClient);
+      }
+    };
     if (session.access_mode === "lan_https") {
       const csrfToken = session.csrf_token;
       if (typeof csrfToken !== "string") {
         throw new TuntunClientProtocolError("owner session is invalid");
       }
-      return new TuntunClient({
+      concreteClient = new TuntunClient({
         accessMode: "lan_https",
         baseOrigin,
         csrfToken,
         idempotencyKey: options.idempotencyKey,
+        onAuthenticationCleared,
         transport:
           options.fetch === undefined
             ? browserLanHttpsTransport(baseOrigin)
             : injectedLoopbackTransport(baseOrigin, fetchImpl),
       });
+      return concreteClient;
     }
     const proofNonce = session.proof_nonce;
     const token = session.loopback_token;
     if (typeof proofNonce !== "string" || typeof token !== "string") {
       throw new TuntunClientProtocolError("owner session is invalid");
     }
-    return new TuntunClient({
+    concreteClient = new TuntunClient({
       accessMode: "loopback",
       baseOrigin,
       idempotencyKey: options.idempotencyKey,
+      onAuthenticationCleared,
       proofNonce,
       signProof: options.signProof ?? defaultSignProof,
       token,
       transport:
         options.fetch === undefined
           ? browserLoopbackTransport(baseOrigin)
           : injectedLoopbackTransport(baseOrigin, fetchImpl),
     });
+    return concreteClient;
   }
 
   function requireClient(): TuntunClient {
     if (client === null) {
       throw new TuntunClientProtocolError("owner session is cleared");
     }
     return client;
   }
 
   async function defaultSignProof(input: LoopbackProofInput): Promise<string> {
@@ -374,46 +403,80 @@ export function createAdminApiClient(
         signal,
       });
       if (response.status !== 200) {
         throw new TuntunClientProtocolError("owner API request failed");
       }
       requireResponseMedia(response, "application/json");
       return readBoundedJson(response, 262_144, signal);
     });
   }
 
+  async function readBackupPage(
+    cursor?: string | null,
+  ): Promise<AdminReadViews["backups"]> {
+    const requestClient = requireClient();
+    let value: unknown;
+    try {
+      value = await requestClient.read(
+        "/api/v1/backups",
+        cursor === undefined || cursor === null ? undefined : {query: {cursor}},
+      );
+    } catch (error) {
+      if (client === requestClient && !requestClient.isAuthenticated()) {
+        client = null;
+        proofKey = null;
+        publishSessionChange();
+      }
+      throw error;
+    }
+    if (client !== requestClient || !requestClient.isAuthenticated()) {
+      throw new TuntunClientProtocolError(
+        "owner session changed during backup request",
+      );
+    }
+    return validateAdminRead("backups", value);
+  }
+
   return {
     async activatePrivacyShield() {
       const result = await requireClient().mutate(
         "POST",
         "/api/v1/privacy/activate",
         {body: {reason_code: "owner_console"}},
       );
       if (!isPrivacyView(result)) {
         throw new TuntunClientProtocolError("privacy response is invalid");
       }
       return result;
     },
     authorityFreshMs() {
       return authorityFreshMs;
     },
+    backupPage(cursor) {
+      return readBackupPage(cursor);
+    },
     async capabilities() {
       const result = await requireClient().read("/api/v1/capabilities");
       if (!isOwnerConsoleCapabilitiesView(result)) {
         throw new TuntunClientProtocolError("capabilities response is invalid");
       }
       return result;
     },
     clearSession() {
-      client?.clear();
-      client = null;
-      proofKey = null;
+      const concreteClient = client;
+      const sessionChanged = client !== null || proofKey !== null;
+      concreteClient?.clear();
+      if (client === concreteClient) {
+        client = null;
+        proofKey = null;
+        if (sessionChanged) publishSessionChange();
+      }
     },
     async completeStepUp(required, response = {}) {
       const authenticated = requireClient();
       if (required.required_assurance === "confirmed") {
         const grant = await authenticated.request(
           "POST",
           "/api/v1/auth/step-up/confirmation",
           {
             body: {
               idempotency_key: required.idempotency_key,
@@ -503,45 +566,61 @@ export function createAdminApiClient(
         assertion: encodeAssertion(credential),
         proof_public_key_p256_jwk_b64: await exportProofPublicKey(
           nextProofKey.publicKey,
         ),
       });
       if (!isOwnerSessionView(verified)) {
         throw new TuntunClientProtocolError("owner session is invalid");
       }
       proofKey = nextProofKey;
       client = clientFromSession(verified);
+      publishSessionChange();
     },
     async logout() {
+      const concreteClient = client;
+      const sessionChanged = client !== null || proofKey !== null;
       try {
-        await client?.logout();
+        await concreteClient?.logout();
       } finally {
-        client?.clear();
-        client = null;
-        proofKey = null;
+        concreteClient?.clear();
+        if (client === concreteClient) {
+          client = null;
+          proofKey = null;
+          if (sessionChanged) publishSessionChange();
+        }
       }
     },
     async mutate(request, stepUp) {
       return runC15Mutation(requireClient(), request, stepUp);
     },
     read(key) {
+      if (key === "backups") {
+        return readBackupPage() as Promise<AdminReadViews[typeof key]>;
+      }
       return readAdminView(requireClient(), key);
     },
     async searchOwnerConsole(query, limit = 8) {
       const result = await requireClient().read("/api/v1/search", {
         query: {limit, query},
       });
       if (!isOwnerSearchView(result)) {
         throw new TuntunClientProtocolError("search response is invalid");
       }
       return result;
     },
+    sessionRevision() {
+      return sessionRevision;
+    },
+    subscribeSessionChanges(listener) {
+      sessionChangeListeners.add(listener);
+      return () => sessionChangeListeners.delete(listener);
+    },
     subscribeStatusEvents(onEvent, optionsForStream = {}) {
       const controller = new AbortController();
       const accumulator = createStatusEventAccumulator();
       const outerSignal = optionsForStream.signal;
       const stop = () => controller.abort();
       const maxReconnects = normalizeReconnects(optionsForStream.maxReconnects);
       const seenEventIds: string[] = [];
       const seenEventIdSet = new Set<string>();
       let lastEventId: string | null = null;
       outerSignal?.addEventListener("abort", stop, {once: true});
@@ -1149,21 +1228,27 @@ const backupLifecycleStates = new Set([
   "restored",
   "verified",
   "verifying",
 ]);
 const backupIntegrityStates = new Set([
   "failed",
   "not_verified",
   "unavailable",
   "verified",
 ]);
-const lifecycleSizeBands = new Set(["empty", "large", "medium", "small"]);
+const backupSummaryCountBands = new Set(["few", "many", "none", "single"]);
+const backupSummarySizeBands = new Set(["empty", "large", "medium", "small"]);
+const backupConfirmationLabelPattern =
+  /^(?:backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}|post-deletion-[0-9a-f]{12}-[0-9a-f]{12})$/u;
+const backupHandlePattern = /^backh_v1_[A-Za-z0-9_]+$/u;
+const lifecycleCursorPattern = /^curh_v1_[A-Za-z0-9_]+$/u;
+const integrityHashPattern = /^[0-9a-f]{64}$/u;
 const profileClasses = new Set(["adult", "guest", "k2", "n1", "owner"]);
 const providerNames = new Set(["openai", "qwen"]);
 const providerAvailabilities = new Set([
   "disabled",
   "enabled",
   "pricing_required",
   "review_required",
   "unavailable",
 ]);
 const providerReviewStates = new Set([
@@ -1265,21 +1350,29 @@ function isValidAdminRead(key: AdminReadKey, value: unknown): boolean {
         hasExactKeys(value, ["access_mode", "lan_https", "updated_at"]) &&
         (value.access_mode === "loopback" || value.access_mode === "lan_https") &&
         (value.lan_https === null || isRecord(value.lan_https)) &&
         typeof value.updated_at === "string"
       );
     case "approvals":
       return isPagedItemsView(value, isApprovalSummaryView);
     case "audit":
       return isPagedItemsView(value, isAuditEventSummaryView);
     case "backups":
-      return isPagedItemsView(value, isBackupSummaryView);
+      return (
+        hasExactKeys(value, ["items", "next_cursor"]) &&
+        (value.next_cursor === null ||
+          (typeof value.next_cursor === "string" &&
+            value.next_cursor.length >= 16 &&
+            value.next_cursor.length <= 512 &&
+            lifecycleCursorPattern.test(value.next_cursor))) &&
+        isArrayOf(value.items, isBackupSummaryView)
+      );
     case "memories":
       return isPagedItemsView(value, isMemoryView);
     case "profiles":
       return (
         hasExactKeys(value, ["next_cursor", "profiles"]) &&
         isNullableString(value.next_cursor) &&
         isArrayOf(value.profiles, isProfileSummaryView)
       );
     case "budget":
       return (
@@ -1611,44 +1704,107 @@ function isAuditEventSummaryView(value: unknown): boolean {
     enumHas(auditCategories, value.category) &&
     enumHas(auditOutcomes, value.outcome) &&
     isString(value.reason_code) &&
     enumHas(auditIntegrityStates, value.integrity_state) &&
     isString(value.public_hash_hex)
   );
 }
 
 function isBackupSummaryView(value: unknown): boolean {
   if (!isRecord(value)) return false;
-  return (
-    hasExactKeys(value, [
+  if (
+    !hasExactKeys(value, [
       "backup_handle",
       "chunk_count_band",
       "completed_at",
       "confirmation_label",
       "created_at",
       "expires_at",
       "integrity_state",
       "manifest_hash_hex",
       "size_band",
       "state",
-    ]) &&
-    isString(value.backup_handle) &&
-    isString(value.confirmation_label) &&
-    enumHas(backupLifecycleStates, value.state) &&
-    isString(value.created_at) &&
-    isNullableString(value.completed_at) &&
-    isNullableString(value.expires_at) &&
-    enumHas(lifecycleSizeBands, value.size_band) &&
-    enumHas(countImpactBands, value.chunk_count_band) &&
-    enumHas(backupIntegrityStates, value.integrity_state) &&
-    isNullableString(value.manifest_hash_hex)
-  );
+    ]) ||
+    typeof value.backup_handle !== "string" ||
+    value.backup_handle.length < 16 ||
+    value.backup_handle.length > 128 ||
+    !backupHandlePattern.test(value.backup_handle) ||
+    !enumHas(backupLifecycleStates, value.state) ||
+    !isAwareRfc3339Timestamp(value.created_at) ||
+    (value.completed_at !== null && !isAwareRfc3339Timestamp(value.completed_at)) ||
+    (value.expires_at !== null && !isAwareRfc3339Timestamp(value.expires_at)) ||
+    !enumHas(backupIntegrityStates, value.integrity_state) ||
+    (value.manifest_hash_hex !== null &&
+      (typeof value.manifest_hash_hex !== "string" ||
+        !integrityHashPattern.test(value.manifest_hash_hex)))
+  ) {
+    return false;
+  }
+  const createdAt = Date.parse(value.created_at);
+  const completedAt = value.completed_at === null
+    ? null
+    : Date.parse(value.completed_at);
+  const expiresAt = value.expires_at === null ? null : Date.parse(value.expires_at);
+  if (completedAt !== null && completedAt < createdAt) return false;
+  if (
+    expiresAt !== null &&
+    (expiresAt <= createdAt || (completedAt !== null && expiresAt <= completedAt))
+  ) {
+    return false;
+  }
+  if (value.state === "expired" && expiresAt === null) return false;
+  if (
+    (value.state === "creating" || value.state === "verifying") &&
+    completedAt !== null
+  ) {
+    return false;
+  }
+  if (
+    value.state !== "creating" &&
+    value.state !== "verifying" &&
+    completedAt === null
+  ) {
+    return false;
+  }
+  if (
+    (value.state === "verified" ||
+      value.state === "restore_pending" ||
+      value.state === "restored") &&
+    value.integrity_state !== "verified"
+  ) {
+    return false;
+  }
+  const metadata = [
+    value.confirmation_label,
+    value.size_band,
+    value.chunk_count_band,
+  ];
+  const metadataMissing = metadata.some((item) => item === null);
+  if (metadataMissing) {
+    if (!metadata.every((item) => item === null)) return false;
+    const incompleteStateMatches =
+      (value.state === "creating" && value.integrity_state === "unavailable") ||
+      (value.state === "failed" && value.integrity_state === "failed");
+    return incompleteStateMatches && value.manifest_hash_hex === null;
+  }
+  if (
+    typeof value.confirmation_label !== "string" ||
+    !backupConfirmationLabelPattern.test(value.confirmation_label) ||
+    !enumHas(backupSummarySizeBands, value.size_band) ||
+    !enumHas(backupSummaryCountBands, value.chunk_count_band)
+  ) {
+    return false;
+  }
+  if (value.integrity_state === "verified") {
+    return value.manifest_hash_hex !== null;
+  }
+  return value.manifest_hash_hex === null;
 }
 
 function isProfileSummaryView(value: unknown): boolean {
   if (!isRecord(value)) return false;
   return (
     hasExactKeys(value, [
       "active",
       "consent_health",
       "display_label",
       "profile_class",

## apps/admin/src/api/owner-console-client.test.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/api/owner-console-client.test.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.test.ts
index d0d36bc..4c1f458 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/api/owner-console-client.test.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.test.ts
@@ -7,20 +7,47 @@ import {
   type LoopbackSessionView,
 } from "./owner-console-client";
 
 const token = "t".repeat(43);
 const csrfToken = "c".repeat(43);
 const initialNonce = "n".repeat(43);
 const secondNonce = "o".repeat(43);
 const thirdNonce = "p".repeat(43);
 const fourthNonce = "q".repeat(43);
 const fifthNonce = "r".repeat(43);
+const backupCursor = `curh_v1_${"A".repeat(116)}`;
+
+function deferred<T>() {
+  let resolve!: (value: T | PromiseLike<T>) => void;
+  let reject!: (reason?: unknown) => void;
+  const promise = new Promise<T>((resolvePromise, rejectPromise) => {
+    resolve = resolvePromise;
+    reject = rejectPromise;
+  });
+  return {promise, reject, resolve};
+}
+
+function backupSummary(overrides: Record<string, unknown> = {}) {
+  return {
+    backup_handle: "backh_v1_backup_0001",
+    chunk_count_band: "few",
+    completed_at: "2026-09-20T09:03:00Z",
+    confirmation_label: "backup-2026-09-20",
+    created_at: "2026-09-20T09:00:00Z",
+    expires_at: null,
+    integrity_state: "not_verified",
+    manifest_hash_hex: null,
+    size_band: "small",
+    state: "available",
+    ...overrides,
+  };
+}
 
 function jsonResponse(status: number, value: unknown, nonce?: string): Response {
   return new Response(canonicalJson(value), {
     status,
     headers: {
       "Cache-Control": "no-store",
       "Content-Type": "application/json",
       ...(nonce === undefined ? {} : {"DPoP-Nonce": nonce}),
     },
   });
@@ -510,20 +537,365 @@ describe("owner console browser client", () => {
     vi.spyOn(globalThis, "fetch").mockImplementation(fetchImpl);
     const client = createAdminApiClient({
       baseOrigin: "http://127.0.0.1:4173",
       initialSession: session(),
       signProof: async () => "proof.signature",
     });
 
     await expect(client.read("profiles")).resolves.toEqual(profileList);
   });
 
+  it("loads first and cursor backup pages through exact signed URLs", async () => {
+    const calls: Array<Readonly<{url: string; init: RequestInit | undefined}>> = [];
+    const signedUrls: string[] = [];
+    const firstPage = {items: [backupSummary()], next_cursor: backupCursor};
+    const nextPage = {
+      items: [
+        backupSummary({
+          backup_handle: "backh_v1_backup_0002",
+          confirmation_label: "post-deletion-0123456789ab-cdef01234567",
+        }),
+      ],
+      next_cursor: null,
+    };
+    const fetchImpl: FetchLike = vi
+      .fn()
+      .mockImplementationOnce(async (input, init) => {
+        calls.push({url: String(input), init});
+        return jsonResponse(200, firstPage, secondNonce);
+      })
+      .mockImplementationOnce(async (input, init) => {
+        calls.push({url: String(input), init});
+        return jsonResponse(200, nextPage, thirdNonce);
+      });
+    const client = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: fetchImpl,
+      initialSession: session(),
+      signProof: async (input) => {
+        signedUrls.push(input.url);
+        return "proof.signature";
+      },
+    });
+
+    const first = await client.backupPage();
+    const next = await client.backupPage(first.next_cursor);
+
+    expect(first).toEqual(firstPage);
+    expect(next).toEqual(nextPage);
+    expect(calls.map(({url}) => url)).toEqual([
+      "http://127.0.0.1:4173/api/v1/backups",
+      `http://127.0.0.1:4173/api/v1/backups?cursor=${backupCursor}`,
+    ]);
+    expect(signedUrls).toEqual(calls.map(({url}) => url));
+  });
+
+  it("omits absent and null backup cursors and keeps read(backups) compatible", async () => {
+    const calls: string[] = [];
+    const page = {items: [], next_cursor: null};
+    const fetchImpl: FetchLike = vi.fn(async (input) => {
+      calls.push(String(input));
+      return jsonResponse(
+        200,
+        page,
+        calls.length === 1 ? secondNonce : calls.length === 2 ? thirdNonce : fourthNonce,
+      );
+    });
+    const client = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: fetchImpl,
+      initialSession: session(),
+      signProof: async () => "proof.signature",
+    });
+
+    await expect(client.backupPage()).resolves.toEqual(page);
+    await expect(client.backupPage(null)).resolves.toEqual(page);
+    await expect(client.read("backups")).resolves.toEqual(page);
+    expect(calls).toEqual([
+      "http://127.0.0.1:4173/api/v1/backups",
+      "http://127.0.0.1:4173/api/v1/backups",
+      "http://127.0.0.1:4173/api/v1/backups",
+    ]);
+  });
+
+  it("accepts coherent unavailable backup summaries and exact post-deletion labels", async () => {
+    const page = {
+      items: [
+        backupSummary({
+          chunk_count_band: null,
+          completed_at: null,
+          confirmation_label: null,
+          integrity_state: "unavailable",
+          size_band: null,
+          state: "creating",
+        }),
+        backupSummary({
+          backup_handle: "backh_v1_backup_0002",
+          chunk_count_band: null,
+          confirmation_label: null,
+          integrity_state: "failed",
+          size_band: null,
+          state: "failed",
+        }),
+        backupSummary({
+          backup_handle: "backh_v1_backup_0003",
+          confirmation_label: "post-deletion-0123456789ab-cdef01234567",
+        }),
+      ],
+      next_cursor: null,
+    };
+    const client = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: vi.fn(async () => jsonResponse(200, page, secondNonce)),
+      initialSession: session(),
+      signProof: async () => "proof.signature",
+    });
+
+    await expect(client.backupPage()).resolves.toEqual(page);
+  });
+
+  it("accepts public DTO legacy bands and temporally valid expiry metadata", async () => {
+    const page = {
+      items: [
+        backupSummary({chunk_count_band: "none", size_band: "empty"}),
+        backupSummary({
+          backup_handle: "backh_v1_backup_expired_0002",
+          expires_at: "2026-09-20T10:00:00Z",
+          state: "expired",
+        }),
+      ],
+      next_cursor: null,
+    };
+    const client = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: vi.fn(async () => jsonResponse(200, page, secondNonce)),
+      initialSession: session(),
+      signProof: async () => "proof.signature",
+    });
+
+    await expect(client.backupPage()).resolves.toEqual(page);
+  });
+
+  it("rejects malformed, oversized, and incoherent backup pages", async () => {
+    const missingLabel: Record<string, unknown> = backupSummary();
+    delete missingLabel.confirmation_label;
+    const invalidItems = [
+      missingLabel,
+      backupSummary({confirmation_label: "unknown-label"}),
+      backupSummary({confirmation_label: "post-deletion-0123456789AB-cdef01234567"}),
+      backupSummary({completed_at: null}),
+      backupSummary({
+        completed_at: "2026-09-20T08:59:59Z",
+      }),
+      backupSummary({
+        completed_at: "2026-09-20T09:03:00Z",
+        state: "creating",
+      }),
+      backupSummary({confirmation_label: null}),
+      backupSummary({backup_handle: "backh_v1_A"}),
+      backupSummary({expires_at: "not-a-time"}),
+      backupSummary({expires_at: "2026-09-20T08:59:59Z"}),
+      backupSummary({expires_at: "2026-09-20T09:02:59Z"}),
+      backupSummary({state: "expired"}),
+      backupSummary({
+        chunk_count_band: null,
+        confirmation_label: null,
+        integrity_state: "unavailable",
+        size_band: null,
+        state: "available",
+      }),
+      backupSummary({
+        chunk_count_band: null,
+        confirmation_label: null,
+        integrity_state: "failed",
+        manifest_hash_hex: "0".repeat(64),
+        size_band: null,
+        state: "failed",
+      }),
+    ];
+    const pages = [
+      ...invalidItems.map((item) => ({items: [item], next_cursor: null})),
+      {
+        items: Array.from({length: 101}, (_, index) =>
+          backupSummary({backup_handle: `backh_v1_backup_${String(index).padStart(4, "0")}`}),
+        ),
+        next_cursor: null,
+      },
+    ];
+
+    for (const page of pages) {
+      const client = createAdminApiClient({
+        baseOrigin: "http://127.0.0.1:4173",
+        fetch: vi.fn(async () => jsonResponse(200, page, secondNonce)),
+        initialSession: session(),
+        signProof: async () => "proof.signature",
+      });
+      await expect(client.backupPage(), JSON.stringify(page)).rejects.toThrow(
+        "backups response is invalid",
+      );
+    }
+  });
+
+  it("rejects a backup page that completes after the concrete request client is replaced", async () => {
+    Object.defineProperty(window.navigator, "credentials", {
+      configurable: true,
+      value: {get: vi.fn().mockResolvedValue(credential())},
+    });
+    const pendingBackup = deferred<Response>();
+    const fetchImpl: FetchLike = vi.fn(async (input) => {
+      const url = String(input);
+      if (url.endsWith("/api/v1/backups")) return pendingBackup.promise;
+      if (url.endsWith("/api/v1/auth/login/passkey/options")) {
+        return jsonResponse(200, passkeyOptions());
+      }
+      if (url.endsWith("/api/v1/auth/login/passkey/verify")) {
+        return jsonResponse(200, session());
+      }
+      throw new Error(`unexpected URL ${url}`);
+    });
+    const client = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: fetchImpl,
+      initialSession: session(),
+      signProof: async () => "proof.signature",
+    });
+
+    const latePage = client.backupPage();
+    await vi.waitFor(() => expect(fetchImpl).toHaveBeenCalledOnce());
+    await client.loginWithPasskey();
+    pendingBackup.resolve(
+      jsonResponse(200, {items: [backupSummary()], next_cursor: null}, secondNonce),
+    );
+
+    await expect(latePage).rejects.toThrow(
+      "owner session changed during backup request",
+    );
+  });
+
+  it("ignores a late authentication failure from a replaced concrete client", async () => {
+    Object.defineProperty(window.navigator, "credentials", {
+      configurable: true,
+      value: {get: vi.fn().mockResolvedValue(credential())},
+    });
+    const pendingBackup = deferred<Response>();
+    const fetchImpl: FetchLike = vi.fn(async (input) => {
+      const url = String(input);
+      if (url.endsWith("/api/v1/backups")) return pendingBackup.promise;
+      if (url.endsWith("/api/v1/auth/login/passkey/options")) {
+        return jsonResponse(200, passkeyOptions());
+      }
+      if (url.endsWith("/api/v1/auth/login/passkey/verify")) {
+        return jsonResponse(200, session());
+      }
+      throw new Error(`unexpected URL ${url}`);
+    });
+    const client = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: fetchImpl,
+      initialSession: session(),
+      signProof: async () => "proof.signature",
+    });
+    const revisions: number[] = [];
+    client.subscribeSessionChanges((revision) => revisions.push(revision));
+
+    const latePage = client.backupPage();
+    await vi.waitFor(() => expect(fetchImpl).toHaveBeenCalledOnce());
+    await client.loginWithPasskey();
+    pendingBackup.reject(new Error("old client transport failed"));
+
+    await expect(latePage).rejects.toThrow(
+      "request outcome is ambiguous; session is cleared",
+    );
+    expect(client.isAuthenticated()).toBe(true);
+    expect(client.sessionRevision()).toBe(1);
+    expect(revisions).toEqual([1]);
+  });
+
+  it("publishes monotonic in-memory session revisions for clear and client replacement", async () => {
+    Object.defineProperty(window.navigator, "credentials", {
+      configurable: true,
+      value: {get: vi.fn().mockResolvedValue(credential())},
+    });
+    const fetchImpl: FetchLike = vi.fn(async (input) => {
+      const url = String(input);
+      if (url.endsWith("/api/v1/auth/login/passkey/options")) {
+        return jsonResponse(200, passkeyOptions());
+      }
+      if (url.endsWith("/api/v1/auth/login/passkey/verify")) {
+        return jsonResponse(200, session());
+      }
+      throw new Error(`unexpected URL ${url}`);
+    });
+    const client = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: fetchImpl,
+      initialSession: session(),
+      signProof: async () => "proof.signature",
+    });
+    const revisions: number[] = [];
+    const unsubscribe = client.subscribeSessionChanges((revision) => {
+      revisions.push(revision);
+    });
+
+    expect(client.sessionRevision()).toBe(0);
+    client.clearSession();
+    expect(client.sessionRevision()).toBe(1);
+    await client.loginWithPasskey();
+    expect(client.sessionRevision()).toBe(2);
+    expect(revisions).toEqual([1, 2]);
+
+    unsubscribe();
+    client.clearSession();
+    expect(client.sessionRevision()).toBe(3);
+    expect(revisions).toEqual([1, 2]);
+  });
+
+  it("publishes one revision for logout and backup transport invalidation", async () => {
+    const logoutClient = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: vi.fn(async () => new Response(null, {
+        status: 204,
+        headers: {
+          "Cache-Control": "no-store",
+          "DPoP-Nonce": secondNonce,
+        },
+      })),
+      initialSession: session(),
+      signProof: async () => "proof.signature",
+    });
+    const logoutRevisions: number[] = [];
+    logoutClient.subscribeSessionChanges((revision) => logoutRevisions.push(revision));
+
+    await logoutClient.logout();
+    logoutClient.clearSession();
+    expect(logoutRevisions).toEqual([1]);
+
+    const failedBackupClient = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: vi.fn(async () => {
+        throw new Error("backup transport failed");
+      }),
+      initialSession: session(),
+      signProof: async () => "proof.signature",
+    });
+    const backupRevisions: number[] = [];
+    failedBackupClient.subscribeSessionChanges((revision) => {
+      backupRevisions.push(revision);
+    });
+
+    await expect(failedBackupClient.backupPage()).rejects.toThrow(
+      "request outcome is ambiguous; session is cleared",
+    );
+    failedBackupClient.clearSession();
+    expect(backupRevisions).toEqual([1]);
+  });
+
   it("reads and validates the composed passkey inventory route", async () => {
     Object.defineProperty(window, "location", {
       configurable: true,
       value: new URL("http://127.0.0.1:4173/"),
     });
     const passkeyList = {
       passkeys: [
         {
           capability: "owner_admin",
           created_at: "2026-08-27T09:00:00Z",

## apps/admin/src/app.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/app.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.tsx
index e8f3d24..2a60753 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/app.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.tsx
@@ -23,20 +23,24 @@ import {
 import {isPrivateLanHost} from "./api/client";
 import {
   formatMessage,
   formatSgdMicrosExactForLocale,
   formatSgdMicrosForLocale,
   formatTimestampForLocale,
   type Locale,
   type MessageKey,
 } from "./i18n";
 import {LanguageControl} from "./language-control";
+import {
+  BackupPagingController,
+  type BackupPagingView,
+} from "./backup-paging";
 import "./styles/global.css";
 
 export type {ManagementViews} from "./api/owner-console-client";
 
 type RouteId =
   | "home"
   | "family"
   | "approvals"
   | "people-identity"
   | "memory"
@@ -118,40 +122,46 @@ type SearchResource = {
   query: string;
   status: "idle" | "loading" | "ready" | "unavailable";
 };
 
 export type AdminClient = Pick<AdminApiClient, "read"> &
   Partial<
     Pick<
       AdminApiClient,
       | "activatePrivacyShield"
       | "authorityFreshMs"
+      | "backupPage"
       | "capabilities"
       | "completeStepUp"
       | "isAuthenticated"
       | "mutate"
       | "searchOwnerConsole"
+      | "sessionRevision"
+      | "subscribeSessionChanges"
       | "subscribeStatusEvents"
     >
   >;
 
 type AppProps = {
   activatePrivacyShield?: () => Promise<OwnerConsoleSnapshot>;
   initialSnapshot?: OwnerConsoleSnapshot;
   initialCapabilities?: OwnerConsoleCapabilitiesView;
   initialManagementViews?: Partial<ManagementViews>;
   adminClient?: AdminClient;
   locale?: Locale;
   onLocaleChange?: (locale: Locale) => void;
   onLogout?: () => void;
 };
 
+type BackupSummary = ManagementViews["backups"]["items"][number];
+type RestorableBackupSummary = BackupSummary & {confirmation_label: string};
+
 const routes: Array<{id: RouteId; labelKey: MessageKey}> = [
   {id: "home", labelKey: "route.home"},
   {id: "family", labelKey: "route.family"},
   {id: "approvals", labelKey: "route.approvals"},
   {id: "people-identity", labelKey: "route.peopleIdentity"},
   {id: "memory", labelKey: "route.memory"},
   {id: "ai-budget", labelKey: "route.aiBudget"},
   {id: "reachy-offline", labelKey: "route.reachyOffline"},
   {id: "privacy", labelKey: "route.privacy"},
   {id: "privacy-access", labelKey: "route.privacyAccess"},
@@ -178,21 +188,21 @@ const rfc3339TimestampPattern =
   /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?(Z|([+-])(\d{2}):(\d{2}))$/;
 const maxObservedClockSkewMs = 5 * 60 * 1000;
 
 const managementResourceKeys = Object.keys(
   managementResourcePaths,
 ) as ManagementKey[];
 const routeManagementResourceKeys = {
   "ai-budget": ["budget", "providers", "searchStatus"],
   approvals: ["approvals"],
   audit: ["audit"],
-  backups: ["backups"],
+  backups: [],
   family: [],
   home: [],
   memory: ["memories"],
   "people-identity": ["profiles"],
   privacy: ["privacy"],
   "privacy-access": ["privacy", "access", "passkeys"],
   "reachy-offline": ["reachy", "offline"],
   system: [],
 } as const satisfies Record<RouteId, readonly ManagementKey[]>;
 const emptyManagementViews: Partial<ManagementViews> = {};
@@ -255,21 +265,21 @@ export function App({
       : {data: initialCapabilities, status: "ready"},
   );
   const [activationPending, setActivationPending] = useState(false);
   const [statusNotice, setStatusNotice] = useState<StatusNotice>(
     snapshot === null
       ? {kind: "message", key: "status.coreNotConnected"}
       : {kind: "message", key: "status.coreEvidenceLoaded"},
   );
   const [budgetDraft, setBudgetDraft] = useState("");
   const [restoreTarget, setRestoreTarget] = useState<
-    ManagementViews["backups"]["items"][number] | null
+    RestorableBackupSummary | null
   >(null);
   const [restoreConfirmation, setRestoreConfirmation] = useState("");
   const [pendingStepUp, setPendingStepUp] = useState<PendingStepUp | null>(null);
   const [searchQuery, setSearchQuery] = useState("");
   const [searchResource, setSearchResource] = useState<SearchResource>({
     data: null,
     query: "",
     status: "idle",
   });
   const [stepUpPinDraft, setStepUpPinDraft] = useState("");
@@ -378,20 +388,25 @@ export function App({
           if (abortController.signal.aborted) return;
           setManagement((current) => ({
             ...current,
             [key]: {data: null, status: "unavailable"},
           }));
         });
     }
     return () => abortController.abort();
   }, [adminClient, authenticated, initialManagementViews, route]);
 
+  useEffect(() => {
+    setRestoreTarget(null);
+    setRestoreConfirmation("");
+  }, [adminClient, authenticated, route]);
+
   useEffect(() => {
     if (
       !authenticated ||
       !statusEventsAvailable ||
       adminClient.subscribeStatusEvents === undefined
     ) {
       return undefined;
     }
     return adminClient.subscribeStatusEvents(
       (event) => {
@@ -750,37 +765,49 @@ export function App({
             locale={locale}
             mutationAvailable={mutationAvailable}
             onRunMutation={runPreparedMutation}
             passkeys={management.passkeys}
             privacy={management.privacy}
             access={management.access}
             t={t}
           />
         )}
         {route === "backups" && (
-          <BackupsView
-            actionAuthorityFresh={actionAuthorityFresh}
-            locale={locale}
-            mutationAvailable={mutationAvailable}
-            onRunMutation={runPreparedMutation}
-            resource={management.backups}
-            restoreConfirmation={restoreConfirmation}
-            restoreTarget={restoreTarget}
-            onConfirmationChange={setRestoreConfirmation}
-            onOpenRestore={(backup) => {
-              restoreOpenerRef.current = activeElementOrNull();
-              setRestoreTarget(backup);
+          <BackupPagingController
+            authenticated={authenticated}
+            client={adminClient}
+            initialPage={initialManagementViews.backups}
+            onPageChange={() => {
+              setRestoreTarget(null);
               setRestoreConfirmation("");
             }}
-            onCloseRestore={closeRestoreDialog}
-            t={t}
-          />
+          >
+            {(paging) => (
+              <BackupsView
+                actionAuthorityFresh={actionAuthorityFresh}
+                locale={locale}
+                mutationAvailable={mutationAvailable}
+                onRunMutation={runPreparedMutation}
+                paging={paging}
+                restoreConfirmation={restoreConfirmation}
+                restoreTarget={restoreTarget}
+                onConfirmationChange={setRestoreConfirmation}
+                onOpenRestore={(backup) => {
+                  restoreOpenerRef.current = activeElementOrNull();
+                  setRestoreTarget(backup);
+                  setRestoreConfirmation("");
+                }}
+                onCloseRestore={closeRestoreDialog}
+                t={t}
+              />
+            )}
+          </BackupPagingController>
         )}
         {route === "audit" && (
           <AuditView
             actionAuthorityFresh={actionAuthorityFresh}
             locale={locale}
             mutationAvailable={mutationAvailable}
             onRunMutation={runPreparedMutation}
             resource={management.audit}
             t={t}
           />
@@ -2231,41 +2258,48 @@ function PrivacyAccessView({
                 </div>
               )
             )}
           </section>
         </div>
       )}
     </section>
   );
 }
 
+function asRestorableBackup(backup: BackupSummary): RestorableBackupSummary {
+  if (backup.confirmation_label === null) {
+    throw new Error("backup confirmation label is unavailable");
+  }
+  return backup as RestorableBackupSummary;
+}
+
 function BackupsView({
   actionAuthorityFresh,
   locale,
   mutationAvailable,
   onRunMutation,
-  resource,
+  paging,
   restoreTarget,
   restoreConfirmation,
   onOpenRestore,
   onCloseRestore,
   onConfirmationChange,
   t,
 }: {
   actionAuthorityFresh: boolean;
   locale: Locale;
   mutationAvailable: (path: AdminMutationRequest["path"]) => boolean;
   onRunMutation: RunPreparedMutation;
-  resource: ManagementResource<"backups">;
-  restoreTarget: ManagementViews["backups"]["items"][number] | null;
+  paging: BackupPagingView;
+  restoreTarget: RestorableBackupSummary | null;
   restoreConfirmation: string;
-  onOpenRestore: (backup: ManagementViews["backups"]["items"][number]) => void;
+  onOpenRestore: (backup: RestorableBackupSummary) => void;
   onCloseRestore: () => void;
   onConfirmationChange: (value: string) => void;
   t: Translate;
 }) {
   const restoreInputRef = useRef<HTMLInputElement | null>(null);
   const createAvailable = mutationAvailable("/api/v1/backups");
   const verifyAvailable = mutationAvailable("/api/v1/backups/{backup_id}/verify");
   const restoreAvailable = mutationAvailable("/api/v1/backups/{backup_id}/restore");
   const writeControlsAvailable = createAvailable || verifyAvailable || restoreAvailable;
 
@@ -2305,45 +2339,64 @@ function BackupsView({
                 method: "POST",
                 path: "/api/v1/backups",
                 payload: {scope: "owner_private_data"},
               });
             }}
           >
             {t("action.createBackup")}
           </button>
         </div>
       )}
-      <ResourceMessage resources={[resource]} t={t} />
-      {resource.status === "ready" && resource.data !== null && (
+      {paging.pending && paging.page === null && (
+        <p className="muted-copy" role="status">{t("common.loadingOwnerApi")}</p>
+      )}
+      {paging.failed && paging.page === null && (
+        <p className="unavailable-state" role="alert">
+          {t("common.ownerApiUnavailable")}
+        </p>
+      )}
+      {paging.failed && paging.page !== null && (
+        <p className="unavailable-state" role="alert">
+          {t("backups.pageLoadFailed")}
+        </p>
+      )}
+      {paging.failed && (
+        <div className="toolbar-row">
+          <button type="button" disabled={paging.pending} onClick={paging.retry}>
+            {t("backups.retry")}
+          </button>
+        </div>
+      )}
+      {paging.page !== null && (
         <div className="management-stack">
-          {resource.data.items.length === 0 ? (
+          {paging.page.items.length === 0 ? (
             <p className="muted-copy">{t("backups.empty")}</p>
           ) : (
-            resource.data.items.map((backup) => (
+            paging.page.items.map((backup) => (
               <article className="management-card" key={backup.backup_handle}>
                 <div className="card-head">
                   <div>
                     <p className="eyebrow">{backup.state}</p>
-                    <h3>{backup.confirmation_label}</h3>
+                    <h3>{backup.confirmation_label ?? t("common.unavailable")}</h3>
                   </div>
                   <span className={`state-pill ${backup.integrity_state}`}>
                     {backup.integrity_state}
                   </span>
                 </div>
                 <dl className="detail-grid">
                   <div>
-                    <dt>{t("common.size")}</dt>
-                    <dd>{backup.size_band}</dd>
+                    <dt>{t("backups.contentSize")}</dt>
+                    <dd>{backup.size_band ?? t("common.unavailable")}</dd>
                   </div>
                   <div>
                     <dt>{t("common.chunks")}</dt>
-                    <dd>{backup.chunk_count_band}</dd>
+                    <dd>{backup.chunk_count_band ?? t("common.unavailable")}</dd>
                   </div>
                   <div>
                     <dt>{t("common.created")}</dt>
                     <dd>{formatTimestamp(locale, backup.created_at)}</dd>
                   </div>
                 </dl>
                 {(verifyAvailable || restoreAvailable) && (
                   <div className="action-row">
                     {verifyAvailable && (
                       <button
@@ -2352,35 +2405,51 @@ function BackupsView({
                         onClick={() => {
                           void onRunMutation({
                             action: t("action.verifyBackupRequest"),
                             method: "POST",
                             path: "/api/v1/backups/{backup_id}/verify",
                             pathParams: {backup_id: backup.backup_handle},
                             payload: {},
                           });
                         }}
                       >
-                        {t("action.verifyBackup", {label: backup.confirmation_label})}
+                        {backup.confirmation_label === null
+                          ? t("action.verifyBackupRequest")
+                          : t("action.verifyBackup", {label: backup.confirmation_label})}
                       </button>
                     )}
-                    {restoreAvailable && (
-                      <button type="button" onClick={() => onOpenRestore(backup)}>
+                    {restoreAvailable && backup.confirmation_label !== null && (
+                      <button
+                        type="button"
+                        onClick={() => onOpenRestore(asRestorableBackup(backup))}
+                      >
                         {t("action.restore", {label: backup.confirmation_label})}
                       </button>
                     )}
                   </div>
                 )}
               </article>
             ))
           )}
         </div>
       )}
+      <div className="toolbar-row" aria-label={t("backups.pagination")}>
+        <button type="button" disabled={!paging.canFirst} onClick={paging.first}>
+          {t("backups.first")}
+        </button>
+        <button type="button" disabled={!paging.canBack} onClick={paging.back}>
+          {t("backups.back")}
+        </button>
+        <button type="button" disabled={!paging.canNext} onClick={paging.next}>
+          {t("backups.next")}
+        </button>
+      </div>
       {restoreTarget !== null && (
         <div
           aria-labelledby="restore-dialog-title"
           aria-modal="true"
           className="modal-panel"
           onKeyDownCapture={(event) => handleDialogKeyDown(event, onCloseRestore)}
           onKeyDown={(event) => handleDialogKeyDown(event, onCloseRestore)}
           role="dialog"
         >
           <h3 id="restore-dialog-title">{t("backups.confirmRestore")}</h3>
@@ -2395,20 +2464,26 @@ function BackupsView({
           />
           <div className="action-row">
             <button
               type="button"
               disabled={
                 !restoreAvailable ||
                 !actionAuthorityFresh ||
                 restoreConfirmation !== restoreTarget.confirmation_label
               }
               onClick={() => {
+                if (
+                  restoreTarget.confirmation_label === null ||
+                  restoreConfirmation !== restoreTarget.confirmation_label
+                ) {
+                  return;
+                }
                 void onRunMutation({
                   action: t("action.restore", {
                     label: restoreTarget.confirmation_label,
                   }),
                   method: "POST",
                   path: "/api/v1/backups/{backup_id}/restore",
                   pathParams: {backup_id: restoreTarget.backup_handle},
                   payload: {exact_label: restoreTarget.confirmation_label},
                 });
               }}

## apps/admin/src/app.test.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/app.test.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.test.tsx
index ef0e7d9..d7fafcb 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/app.test.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.test.tsx
@@ -9,23 +9,26 @@ import {
 } from "@testing-library/react";
 import {afterEach, describe, expect, it, vi} from "vitest";
 import {
   App,
   classifyRouteOrigin,
   type AdminClient,
   type ManagementViews,
   type OwnerConsoleSnapshot,
 } from "./app";
 import type {
+  FetchLike,
+  LoopbackSessionView,
   OwnerConsoleCapabilitiesView,
   OwnerSearchView,
 } from "./api/owner-console-client";
+import {createAdminApiClient} from "./api/owner-console-client";
 import type {StatusEventView} from "./api/status-events";
 
 afterEach(() => {
   cleanup();
   vi.useRealTimers();
   window.history.replaceState(null, "", "/");
 });
 
 function freshSnapshot(
   overrides: Partial<OwnerConsoleSnapshot> = {},
@@ -57,20 +60,88 @@ function unavailableAdminClient() {
   return {
     isAuthenticated: vi.fn(() => true),
     read: vi.fn().mockRejectedValue(new Error("Owner API unavailable")),
   };
 }
 
 function neverRead(): AdminClient["read"] {
   return vi.fn(() => new Promise(() => {})) as unknown as AdminClient["read"];
 }
 
+function deferred<T>() {
+  let resolve!: (value: T | PromiseLike<T>) => void;
+  let reject!: (reason?: unknown) => void;
+  const promise = new Promise<T>((resolvePromise, rejectPromise) => {
+    resolve = resolvePromise;
+    reject = rejectPromise;
+  });
+  return {promise, reject, resolve};
+}
+
+function backupPage(
+  label: string | null,
+  nextCursor: string | null,
+  index = 1,
+): ManagementViews["backups"] {
+  const metadataAvailable = label !== null;
+  return {
+    items: [
+      {
+        backup_handle: `backh_v1_backup_${String(index).padStart(4, "0")}`,
+        chunk_count_band: metadataAvailable ? "few" : null,
+        completed_at: metadataAvailable ? "2026-09-20T09:03:00Z" : null,
+        confirmation_label: label,
+        created_at: "2026-09-20T09:00:00Z",
+        expires_at: null,
+        integrity_state: metadataAvailable ? "not_verified" : "unavailable",
+        manifest_hash_hex: null,
+        size_band: metadataAvailable ? "small" : null,
+        state: metadataAvailable ? "available" : "creating",
+      },
+    ],
+    next_cursor: nextCursor,
+  };
+}
+
+function canonicalJson(value: unknown): string {
+  if (
+    value === null ||
+    typeof value === "boolean" ||
+    typeof value === "number" ||
+    typeof value === "string"
+  ) {
+    return JSON.stringify(value);
+  }
+  if (Array.isArray(value)) {
+    return `[${value.map((item) => canonicalJson(item)).join(",")}]`;
+  }
+  if (typeof value === "object" && value !== null) {
+    const record = value as Record<string, unknown>;
+    return `{${Object.keys(record)
+      .sort()
+      .map((key) => `${JSON.stringify(key)}:${canonicalJson(record[key])}`)
+      .join(",")}}`;
+  }
+  throw new TypeError("test fixture must be JSON");
+}
+
+function authenticatedSession(): LoopbackSessionView {
+  return {
+    absolute_expires_at: "2026-09-20T10:00:00Z",
+    access_mode: "loopback",
+    csrf_token: null,
+    idle_expires_at: "2026-09-20T09:30:00Z",
+    loopback_token: "t".repeat(43),
+    proof_nonce: "n".repeat(43),
+  };
+}
+
 function readOnlyCapabilities(
   overrides: Partial<OwnerConsoleCapabilitiesView> = {},
 ): OwnerConsoleCapabilitiesView {
   return {
     access_mode: "loopback",
     event_stream_paths: [],
     feature_manifest_available: false,
     generated_at: "2026-08-27T09:00:00Z",
     lan_https_available: false,
     mutation_paths: [],
@@ -1043,20 +1114,551 @@ describe("App", () => {
     expect(closeAction).toHaveFocus();
     fireEvent.keyDown(closeAction, {key: "Tab"});
     expect(restoreInput).toHaveFocus();
     fireEvent.keyDown(restoreInput, {key: "Escape"});
     await waitFor(() => {
       expect(dialog).not.toBeInTheDocument();
       expect(opener).toHaveFocus();
     });
   });
 
+  it("replaces backup pages and navigates with exact Next, Back, and First cursors", async () => {
+    window.history.replaceState(null, "", "/#/backups");
+    const first = deferred<ManagementViews["backups"]>();
+    const next = deferred<ManagementViews["backups"]>();
+    const calls: Array<string | null | undefined> = [];
+    const backupPageRequest = vi.fn((cursor?: string | null) => {
+      calls.push(cursor);
+      if (calls.length === 1) return first.promise;
+      if (calls.length === 2) return next.promise;
+      return Promise.resolve(
+        cursor === null || cursor === undefined
+          ? backupPage("backup-first", "curh_v1_NEXTCURSOR0001", 1)
+          : backupPage("backup-next", null, 2),
+      );
+    });
+    const client: AdminClient = {
+      backupPage: backupPageRequest,
+      isAuthenticated: vi.fn(() => true),
+      read: neverRead(),
+    };
+    render(<App adminClient={client} initialCapabilities={readOnlyCapabilities()} />);
+
+    await waitFor(() => expect(backupPageRequest).toHaveBeenCalledWith(undefined));
+    expect(screen.getByRole("button", {name: "Next"})).toBeDisabled();
+    first.resolve(backupPage("backup-first", "curh_v1_NEXTCURSOR0001", 1));
+    expect(await screen.findByText("backup-first")).toBeVisible();
+
+    fireEvent.click(screen.getByRole("button", {name: "Next"}));
+    expect(backupPageRequest).toHaveBeenLastCalledWith("curh_v1_NEXTCURSOR0001");
+    expect(screen.getByRole("button", {name: "Next"})).toBeDisabled();
+    expect(screen.getByRole("button", {name: "Back"})).toBeDisabled();
+    expect(screen.getByText("backup-first")).toBeVisible();
+    next.resolve(backupPage("backup-next", null, 2));
+    expect(await screen.findByText("backup-next")).toBeVisible();
+    expect(screen.queryByText("backup-first")).toBeNull();
+    expect(screen.getByRole("button", {name: "Next"})).toBeDisabled();
+
+    fireEvent.click(screen.getByRole("button", {name: "Back"}));
+    await waitFor(() => expect(backupPageRequest).toHaveBeenLastCalledWith(null));
+    expect(await screen.findByText("backup-first")).toBeVisible();
+    fireEvent.click(screen.getByRole("button", {name: "Next"}));
+    expect(await screen.findByText("backup-next")).toBeVisible();
+    fireEvent.click(screen.getByRole("button", {name: "First"}));
+    await waitFor(() => expect(backupPageRequest).toHaveBeenLastCalledWith(null));
+    expect(await screen.findByText("backup-first")).toBeVisible();
+    expect(calls).toEqual([
+      undefined,
+      "curh_v1_NEXTCURSOR0001",
+      null,
+      "curh_v1_NEXTCURSOR0001",
+      null,
+    ]);
+  });
+
+  it("retains the displayed backup page on failure and retries the exact cursor", async () => {
+    window.history.replaceState(null, "", "/#/backups");
+    const failedNext = deferred<ManagementViews["backups"]>();
+    const backupPageRequest = vi
+      .fn()
+      .mockResolvedValueOnce(backupPage("backup-current", "curh_v1_RETRYCURSOR001", 1))
+      .mockImplementationOnce(() => failedNext.promise)
+      .mockResolvedValueOnce(backupPage("backup-retried", null, 2));
+    render(
+      <App
+        adminClient={{
+          backupPage: backupPageRequest,
+          isAuthenticated: vi.fn(() => true),
+          read: neverRead(),
+        }}
+        initialCapabilities={readOnlyCapabilities()}
+      />,
+    );
+
+    expect(await screen.findByText("backup-current")).toBeVisible();
+    fireEvent.click(screen.getByRole("button", {name: "Next"}));
+    failedNext.reject(new Error("offline"));
+    expect(
+      await screen.findByText(
+        "Could not load this backup page. The current page is still shown.",
+      ),
+    ).toBeVisible();
+    expect(screen.getByText("backup-current")).toBeVisible();
+    fireEvent.click(screen.getByRole("button", {name: "Retry"}));
+    expect(await screen.findByText("backup-retried")).toBeVisible();
+    expect(backupPageRequest.mock.calls.map(([cursor]) => cursor)).toEqual([
+      undefined,
+      "curh_v1_RETRYCURSOR001",
+      "curh_v1_RETRYCURSOR001",
+    ]);
+  });
+
+  it("bounds backup cursor history at 32 entries while keeping First available", async () => {
+    window.history.replaceState(null, "", "/#/backups");
+    const request = vi.fn(async (cursor?: string | null) => {
+      const index = cursor === undefined || cursor === null
+        ? 0
+        : Number(cursor.replace("curh_v1_CURSOR", ""));
+      return backupPage(
+        `backup-${index}`,
+        index < 33 ? `curh_v1_CURSOR${index + 1}` : null,
+        index + 1,
+      );
+    });
+    render(
+      <App
+        adminClient={{
+          backupPage: request,
+          isAuthenticated: vi.fn(() => true),
+          read: neverRead(),
+        }}
+        initialCapabilities={readOnlyCapabilities()}
+      />,
+    );
+
+    for (let index = 0; index < 33; index += 1) {
+      expect(await screen.findByText(`backup-${index}`)).toBeVisible();
+      fireEvent.click(screen.getByRole("button", {name: "Next"}));
+    }
+    expect(await screen.findByText("backup-33")).toBeVisible();
+    for (let index = 32; index >= 1; index -= 1) {
+      fireEvent.click(screen.getByRole("button", {name: "Back"}));
+      expect(await screen.findByText(`backup-${index}`)).toBeVisible();
+    }
+    expect(screen.getByRole("button", {name: "Back"})).toBeDisabled();
+    fireEvent.click(screen.getByRole("button", {name: "First"}));
+    expect(await screen.findByText("backup-0")).toBeVisible();
+  });
+
+  it("ignores late backup results after route exit and client replacement", async () => {
+    window.history.replaceState(null, "", "/#/backups");
+    const oldPage = deferred<ManagementViews["backups"]>();
+    const lateRoutePage = deferred<ManagementViews["backups"]>();
+    const oldClient: AdminClient = {
+      backupPage: vi.fn(() => oldPage.promise),
+      isAuthenticated: vi.fn(() => true),
+      read: neverRead(),
+    };
+    const newClient: AdminClient = {
+      backupPage: vi
+        .fn()
+        .mockResolvedValueOnce(
+          backupPage("backup-new-client", "curh_v1_NEWCLIENTNEXT1", 2),
+        )
+        .mockImplementationOnce(() => lateRoutePage.promise),
+      isAuthenticated: vi.fn(() => true),
+      read: neverRead(),
+    };
+    const view = render(
+      <App adminClient={oldClient} initialCapabilities={readOnlyCapabilities()} />,
+    );
+    await waitFor(() => expect(oldClient.backupPage).toHaveBeenCalledOnce());
+    view.rerender(
+      <App adminClient={newClient} initialCapabilities={readOnlyCapabilities()} />,
+    );
+    oldPage.reject(new Error("stale client failure"));
+    expect(await screen.findByText("backup-new-client")).toBeVisible();
+    expect(screen.queryByText(/Could not load this backup page/u)).toBeNull();
+
+    fireEvent.click(screen.getByRole("button", {name: "Next"}));
+    await waitFor(() => expect(newClient.backupPage).toHaveBeenCalledTimes(2));
+    fireEvent.click(screen.getByRole("link", {name: "Home"}));
+    lateRoutePage.reject(new Error("stale route failure"));
+    expect(screen.queryByText(/Could not load this backup page/u)).toBeNull();
+  });
+
+  it("invalidates a pending backup page when authentication changes", async () => {
+    window.history.replaceState(null, "", "/#/backups");
+    const pending = deferred<ManagementViews["backups"]>();
+    const authenticated = vi.fn(() => true);
+    const client: AdminClient = {
+      backupPage: vi.fn(() => pending.promise),
+      isAuthenticated: authenticated,
+      read: neverRead(),
+    };
+    const view = render(
+      <App adminClient={client} initialCapabilities={readOnlyCapabilities()} />,
+    );
+    await waitFor(() => expect(client.backupPage).toHaveBeenCalledOnce());
+
+    authenticated.mockReturnValue(false);
+    view.rerender(
+      <App adminClient={client} initialCapabilities={readOnlyCapabilities()} />,
+    );
+    pending.resolve(backupPage("backup-stale-auth", null));
+
+    expect(await screen.findByText("Owner API unavailable")).toBeVisible();
+    expect(screen.queryByText("backup-stale-auth")).toBeNull();
+  });
+
+  it("clears a displayed backup page, history, and restore dialog on client replacement", async () => {
+    window.history.replaceState(null, "", "/#/backups");
+    const replacementPage = deferred<ManagementViews["backups"]>();
+    const oldClient: AdminClient = {
+      backupPage: vi.fn().mockResolvedValue(
+        backupPage("backup-old-client", "curh_v1_OLDCLIENTNEXT1"),
+      ),
+      isAuthenticated: vi.fn(() => true),
+      read: neverRead(),
+    };
+    const replacementClient: AdminClient = {
+      backupPage: vi.fn(() => replacementPage.promise),
+      isAuthenticated: vi.fn(() => true),
+      read: neverRead(),
+    };
+    const view = render(
+      <App
+        adminClient={oldClient}
+        initialCapabilities={writeCapabilities([
+          "/api/v1/backups/{backup_id}/restore",
+        ])}
+      />,
+    );
+    fireEvent.click(
+      await screen.findByRole("button", {name: "Restore backup-old-client"}),
+    );
+    expect(await screen.findByRole("dialog", {name: "Confirm restore"})).toBeVisible();
+
+    view.rerender(
+      <App
+        adminClient={replacementClient}
+        initialCapabilities={writeCapabilities([
+          "/api/v1/backups/{backup_id}/restore",
+        ])}
+      />,
+    );
+    expect(screen.queryByText("backup-old-client")).toBeNull();
+    expect(screen.queryByRole("dialog", {name: "Confirm restore"})).toBeNull();
+    expect(screen.getByRole("button", {name: "Back"})).toBeDisabled();
+    expect(screen.getByRole("button", {name: "First"})).toBeDisabled();
+
+    replacementPage.reject(new Error("replacement unavailable"));
+    expect(await screen.findByText("Owner API unavailable")).toBeVisible();
+    expect(screen.queryByText("backup-old-client")).toBeNull();
+  });
+
+  it("does not revive an initial backup fixture after authentication is lost", async () => {
+    window.history.replaceState(null, "", "/#/backups");
+    const authenticated = vi.fn(() => true);
+    const client: AdminClient = {
+      backupPage: vi.fn(),
+      isAuthenticated: authenticated,
+      read: neverRead(),
+    };
+    const initialManagementViews = {
+      backups: backupPage("backup-initial-fixture", null),
+    } satisfies Partial<ManagementViews>;
+    const view = render(
+      <App
+        adminClient={client}
+        initialCapabilities={writeCapabilities([
+          "/api/v1/backups/{backup_id}/restore",
+        ])}
+        initialManagementViews={initialManagementViews}
+      />,
+    );
+    fireEvent.click(
+      screen.getByRole("button", {name: "Restore backup-initial-fixture"}),
+    );
+    expect(await screen.findByRole("dialog", {name: "Confirm restore"})).toBeVisible();
+
+    authenticated.mockReturnValue(false);
+    view.rerender(
+      <App
+        adminClient={client}
+        initialCapabilities={writeCapabilities([
+          "/api/v1/backups/{backup_id}/restore",
+        ])}
+        initialManagementViews={initialManagementViews}
+      />,
+    );
+
+    expect(await screen.findByText("Owner API unavailable")).toBeVisible();
+    expect(screen.queryByText("backup-initial-fixture")).toBeNull();
+    expect(screen.queryByRole("dialog", {name: "Confirm restore"})).toBeNull();
+    expect(client.backupPage).not.toHaveBeenCalled();
+  });
+
+  it("clears backup state on same-facade session replacement and clear without an App rerender", async () => {
+    window.history.replaceState(null, "", "/#/backups");
+    const oldNext = deferred<ManagementViews["backups"]>();
+    const replacementFirst = deferred<ManagementViews["backups"]>();
+    const replacementNext = deferred<ManagementViews["backups"]>();
+    let authenticated = true;
+    let revision = 0;
+    const listeners = new Set<(revision: number) => void>();
+    const request = vi
+      .fn()
+      .mockResolvedValueOnce(
+        backupPage("backup-old-session", "curh_v1_OLDSESSIONNEXT1"),
+      )
+      .mockImplementationOnce(() => oldNext.promise)
+      .mockImplementationOnce(() => replacementFirst.promise)
+      .mockImplementationOnce(() => replacementNext.promise);
+    const client: AdminClient = {
+      backupPage: request,
+      isAuthenticated: vi.fn(() => authenticated),
+      read: neverRead(),
+      sessionRevision: () => revision,
+      subscribeSessionChanges(listener) {
+        listeners.add(listener);
+        return () => listeners.delete(listener);
+      },
+    };
+    const publishSessionChange = (nextAuthenticated: boolean) => {
+      authenticated = nextAuthenticated;
+      revision += 1;
+      for (const listener of listeners) listener(revision);
+    };
+    render(
+      <App
+        adminClient={client}
+        initialCapabilities={writeCapabilities([
+          "/api/v1/backups/{backup_id}/restore",
+        ])}
+      />,
+    );
+    fireEvent.click(
+      await screen.findByRole("button", {name: "Restore backup-old-session"}),
+    );
+    expect(await screen.findByRole("dialog", {name: "Confirm restore"})).toBeVisible();
+    fireEvent.click(screen.getByRole("button", {name: "Next"}));
+
+    act(() => publishSessionChange(true));
+    expect(screen.queryByText("backup-old-session")).toBeNull();
+    expect(screen.queryByRole("dialog", {name: "Confirm restore"})).toBeNull();
+    await waitFor(() => expect(request).toHaveBeenCalledTimes(3));
+    replacementFirst.resolve(
+      backupPage("backup-replacement-session", "curh_v1_REPLACENEXT001", 2),
+    );
+    expect(await screen.findByText("backup-replacement-session")).toBeVisible();
+    expect(screen.getByRole("button", {name: "Back"})).toBeDisabled();
+    expect(screen.getByRole("button", {name: "First"})).toBeDisabled();
+    await act(async () => {
+      oldNext.reject(new Error("late old-session error"));
+      await Promise.resolve();
+    });
+    expect(screen.queryByText(/Could not load this backup page/u)).toBeNull();
+
+    fireEvent.click(screen.getByRole("button", {name: "Next"}));
+    await waitFor(() => expect(request).toHaveBeenCalledTimes(4));
+    act(() => publishSessionChange(false));
+    expect(await screen.findByText("Owner API unavailable")).toBeVisible();
+    expect(screen.queryByText("backup-replacement-session")).toBeNull();
+    await act(async () => {
+      replacementNext.resolve(backupPage("backup-late-after-clear", null, 3));
+      await Promise.resolve();
+    });
+    expect(screen.queryByText("backup-late-after-clear")).toBeNull();
+  });
+
+  it("clears backup state when a real facade loses authentication on a non-backup request", async () => {
+    window.history.replaceState(null, "", "/#/backups");
+    let failOverview = false;
+    let nonceIndex = 0;
+    let backupCalls = 0;
+    let overviewCalls = 0;
+    const response = (value: unknown) => {
+      nonceIndex += 1;
+      return new Response(canonicalJson(value), {
+        status: 200,
+        headers: {
+          "Cache-Control": "no-store",
+          "Content-Type": "application/json",
+          "DPoP-Nonce": `nonce-${String(nonceIndex).padStart(37, "0")}`,
+        },
+      });
+    };
+    const fetchImpl: FetchLike = vi.fn(async (input) => {
+      const url = new URL(String(input));
+      if (url.pathname === "/api/v1/backups") {
+        backupCalls += 1;
+        return response(
+          backupCalls === 1
+            ? backupPage("backup-real-first", "curh_v1_REALNEXTCURSOR1", 1)
+            : backupPage("backup-real-second", null, 2),
+        );
+      }
+      if (url.pathname === "/api/v1/overview") {
+        overviewCalls += 1;
+        if (failOverview) throw new Error("non-backup transport failed");
+        return response({
+          active_profile_count: 0,
+          consent_health: "ok",
+          generated_at: "2026-09-20T09:00:00Z",
+          pending_operation_count: 0,
+          profile_count: 0,
+        });
+      }
+      throw new Error(`unexpected URL ${url}`);
+    });
+    const client = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: fetchImpl,
+      initialSession: authenticatedSession(),
+      signProof: async () => "proof.signature",
+    });
+    render(
+      <App
+        adminClient={client}
+        initialCapabilities={writeCapabilities([
+          "/api/v1/backups/{backup_id}/restore",
+        ], [])}
+      />,
+    );
+
+    expect(await screen.findByText("backup-real-first")).toBeVisible();
+    fireEvent.click(screen.getByRole("button", {name: "Next"}));
+    expect(await screen.findByText("backup-real-second")).toBeVisible();
+    expect(screen.getByRole("button", {name: "Back"})).toBeEnabled();
+    expect(screen.getByRole("button", {name: "First"})).toBeEnabled();
+    fireEvent.click(
+      screen.getByRole("button", {name: "Restore backup-real-second"}),
+    );
+    expect(await screen.findByRole("dialog", {name: "Confirm restore"})).toBeVisible();
+    await waitFor(() => expect(overviewCalls).toBe(1));
+
+    failOverview = true;
+    await act(async () => {
+      await expect(client.read("overview")).rejects.toThrow(
+        "request outcome is ambiguous; session is cleared",
+      );
+    });
+
+    expect(await screen.findByText("Owner API unavailable")).toBeVisible();
+    expect(screen.queryByText("backup-real-second")).toBeNull();
+    expect(screen.queryByRole("dialog", {name: "Confirm restore"})).toBeNull();
+    expect(screen.getByRole("button", {name: "Back"})).toBeDisabled();
+    expect(screen.getByRole("button", {name: "First"})).toBeDisabled();
+  });
+
+  it("shows unavailable backup metadata without creating a restore target", async () => {
+    window.history.replaceState(null, "", "/#/backups");
+    render(
+      <App
+        adminClient={{
+          backupPage: vi.fn().mockResolvedValue(backupPage(null, null)),
+          isAuthenticated: vi.fn(() => true),
+          read: neverRead(),
+        }}
+        initialCapabilities={writeCapabilities([
+          "/api/v1/backups/{backup_id}/verify",
+          "/api/v1/backups/{backup_id}/restore",
+        ])}
+      />,
+    );
+
+    await screen.findByRole("heading", {name: "Backups"});
+    expect(await screen.findAllByText("Unavailable")).toHaveLength(3);
+    expect(screen.queryByRole("button", {name: /Restore/u})).toBeNull();
+    expect(screen.getByRole("button", {name: "Verify backup"})).toBeVisible();
+  });
+
+  it("keeps exact known backup labels in restore payloads and clears the dialog on route exit", async () => {
+    window.history.replaceState(null, "", "/#/backups");
+    let emitStatus: ((event: StatusEventView) => void) | null = null;
+    const mutate = vi.fn().mockResolvedValue({state: "accepted"});
+    render(
+      <App
+        adminClient={{
+          backupPage: vi.fn().mockResolvedValue(
+            backupPage("post-deletion-0123456789ab-cdef01234567", null),
+          ),
+          isAuthenticated: vi.fn(() => true),
+          mutate,
+          read: neverRead(),
+          subscribeStatusEvents: vi.fn((onEvent) => {
+            emitStatus = onEvent;
+            return () => {};
+          }),
+        }}
+        initialCapabilities={writeCapabilities([
+          "/api/v1/backups/{backup_id}/restore",
+        ])}
+      />,
+    );
+    const label = "post-deletion-0123456789ab-cdef01234567";
+    const opener = await screen.findByRole("button", {name: `Restore ${label}`});
+    act(() => {
+      emitStatus?.({
+        event_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b",
+        kind: "overview_changed",
+        occurred_at: "2026-09-20T09:00:00Z",
+        profile_class: null,
+        profile_id: null,
+        sequence: 1,
+        summary: "Authority fresh",
+      });
+    });
+    fireEvent.click(opener);
+    const dialog = await screen.findByRole("dialog", {name: "Confirm restore"});
+    fireEvent.change(within(dialog).getByLabelText(`Type ${label}`), {
+      target: {value: label},
+    });
+    fireEvent.click(
+      within(dialog).getByRole("button", {name: "Verify passkey and restore"}),
+    );
+    await waitFor(() =>
+      expect(mutate).toHaveBeenCalledWith(
+        {
+          method: "POST",
+          path: "/api/v1/backups/{backup_id}/restore",
+          pathParams: {backup_id: "backh_v1_backup_0001"},
+          payload: {exact_label: label},
+        },
+        expect.any(Function),
+      ),
+    );
+    fireEvent.click(screen.getByRole("link", {name: "Home"}));
+    expect(screen.queryByRole("dialog", {name: "Confirm restore"})).toBeNull();
+  });
+
+  it("keeps legacy backup clients on one page without pretending Next is available", async () => {
+    window.history.replaceState(null, "", "/#/backups");
+    const read = vi.fn(async (key: keyof ManagementViews | "overview") => {
+      if (key === "backups") {
+        return backupPage("backup-legacy", "curh_v1_LEGACYNEXT0001");
+      }
+      return new Promise(() => {});
+    }) as unknown as AdminClient["read"];
+    render(
+      <App
+        adminClient={{isAuthenticated: vi.fn(() => true), read}}
+        initialCapabilities={readOnlyCapabilities()}
+      />,
+    );
+
+    expect(await screen.findByText("backup-legacy")).toBeVisible();
+    expect(screen.getByRole("button", {name: "Next"})).toBeDisabled();
+    expect(read).toHaveBeenCalledWith("backups");
+  });
+
   it("does not render synthetic records when production has no API data", async () => {
     render(<App adminClient={unavailableAdminClient()} />);
 
     for (const routeName of [
       "Approvals",
       "People & identity",
       "Memory",
       "AI & budget",
       "Reachy & offline",
       "Privacy & access",

## apps/admin/src/i18n.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/i18n.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.ts
index b5c1354..1499446 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/i18n.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.ts
@@ -32,22 +32,30 @@ const englishMessages = {
   "action.verifyBackupRequest": "Verify backup",
   "action.verifyAuditChain": "Verify audit chain",
   "action.verifyChain": "Verify chain",
   "action.verifyPasskeyRestore": "Verify passkey and restore",
   "approvals.disabled": "Controls disabled until owner authority is fresh",
   "approvals.empty": "No approval requests returned by Core.",
   "approvals.stepUpRequired": "Server-prepared step-up required",
   "audit.empty": "No audit events returned by Core.",
   "audit.kicker": "Lifecycle",
   "backups.confirmRestore": "Confirm restore",
+  "backups.back": "Back",
+  "backups.contentSize": "Content size",
   "backups.empty": "No backups returned by Core.",
+  "backups.first": "First",
   "backups.kicker": "Lifecycle",
+  "backups.next": "Next",
+  "backups.pageLoadFailed":
+    "Could not load this backup page. The current page is still shown.",
+  "backups.pagination": "Backup pages",
+  "backups.retry": "Retry",
   "backups.typeLabel": "Type {label}",
   "brand.beta": "Local beta",
   "brand.mark": "T",
   "brand.ownerConsole": "Tuntun owner console",
   "common.available": "available",
   "common.catalog": "Catalog",
   "common.chunks": "Chunks",
   "common.consent": "Consent",
   "common.created": "Created",
   "common.enabled": "Enabled",
@@ -352,22 +360,30 @@ const hindiMessages: Record<MessageKey, string> = {
   "action.verifyBackupRequest": "बैकअप सत्यापन",
   "action.verifyAuditChain": "ऑडिट श्रृंखला सत्यापन",
   "action.verifyChain": "श्रृंखला सत्यापित करें",
   "action.verifyPasskeyRestore": "पासकी सत्यापित कर पुनर्स्थापित करें",
   "approvals.disabled": "ताजा मालिक अधिकार मिलने तक नियंत्रण बंद हैं",
   "approvals.empty": "Core ने कोई अनुमोदन अनुरोध नहीं लौटाया।",
   "approvals.stepUpRequired": "सर्वर-तैयार अतिरिक्त सत्यापन आवश्यक",
   "audit.empty": "Core ने कोई ऑडिट घटना नहीं लौटाई।",
   "audit.kicker": "जीवनचक्र",
   "backups.confirmRestore": "पुनर्स्थापन की पुष्टि करें",
+  "backups.back": "पीछे",
+  "backups.contentSize": "सामग्री का आकार",
   "backups.empty": "Core ने कोई बैकअप नहीं लौटाया।",
+  "backups.first": "पहला",
   "backups.kicker": "जीवनचक्र",
+  "backups.next": "आगे",
+  "backups.pageLoadFailed":
+    "यह बैकअप पृष्ठ लोड नहीं हुआ। वर्तमान पृष्ठ अभी भी दिखाया गया है।",
+  "backups.pagination": "बैकअप पृष्ठ",
+  "backups.retry": "फिर प्रयास करें",
   "backups.typeLabel": "{label} टाइप करें",
   "brand.beta": "स्थानीय बीटा",
   "brand.mark": "T",
   "brand.ownerConsole": "टुनटुन मालिक कंसोल",
   "common.available": "उपलब्ध",
   "common.catalog": "कैटलॉग",
   "common.chunks": "खंड",
   "common.consent": "सहमति",
   "common.created": "बनाया गया",
   "common.enabled": "चालू",

## tests/unit/admin/client.test.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/unit/admin/client.test.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/admin/client.test.ts
index ae3b04d..9a8e975 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/unit/admin/client.test.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/admin/client.test.ts
@@ -255,20 +255,62 @@ describe("TuntunClient", () => {
   it("reports only whether in-memory owner authentication is still present", () => {
     const client = clientFor([], [], []) as TuntunClient & {
       isAuthenticated: () => boolean;
     };
 
     expect(client.isAuthenticated()).toBe(true);
     client.clear();
     expect(client.isAuthenticated()).toBe(false);
   });
 
+  it("reports a concrete authentication transition exactly once", async () => {
+    const onAuthenticationCleared = vi.fn();
+    const client = clientFromOptions({
+      baseOrigin,
+      token,
+      proofNonce: initialNonce,
+      onAuthenticationCleared,
+      signProof: async () => "proof.signature",
+      transport: async () => {
+        throw new Error("transport failed");
+      },
+    });
+
+    await expect(client.read("/api/v1/overview")).rejects.toThrow(
+      "request outcome is ambiguous; session is cleared",
+    );
+    expect(onAuthenticationCleared).toHaveBeenCalledOnce();
+
+    client.clear();
+    expect(onAuthenticationCleared).toHaveBeenCalledOnce();
+  });
+
+  it("does not let an authentication observer replace the protocol failure", async () => {
+    const client = clientFromOptions({
+      baseOrigin,
+      token,
+      proofNonce: initialNonce,
+      onAuthenticationCleared: () => {
+        throw new Error("observer failed");
+      },
+      signProof: async () => "proof.signature",
+      transport: async () => {
+        throw new Error("transport failed");
+      },
+    });
+
+    await expect(client.read("/api/v1/overview")).rejects.toThrow(
+      "request outcome is ambiguous; session is cleared",
+    );
+    expect(client.isAuthenticated()).toBe(false);
+  });
+
   it("accepts the backend opaque visible-ASCII token domain exactly", () => {
     const opaqueToken = "+/=" + "x".repeat(40);
     const opaqueNonce = "!~" + "y".repeat(41);
 
     expect(
       () =>
         new TuntunClient({
           baseOrigin,
           token: opaqueToken,
           proofNonce: opaqueNonce,
@@ -988,20 +1030,63 @@ describe("TuntunClient", () => {
         "POST",
         "/api/v1/backups/{backup_id}/verify",
         {path: {backup_id: backupConfirmationLabel}, body: {}},
         async () => stepUpGrantId,
       ),
     ).rejects.toThrow("path parameter is invalid: backup_id");
     expect(invalidProofs).toEqual([]);
     expect(invalidCalls).toEqual([]);
   });
 
+  it("signs the exact backup cursor URL and rejects every non-cursor query before signing", async () => {
+    const calls: LoopbackTransportRequest[] = [];
+    const proofs: LoopbackProofInput[] = [];
+    const cursor = `curh_v1_${"A".repeat(116)}`;
+    const client = clientFor(
+      [
+        jsonResponse(200, {items: [], next_cursor: cursor}, secondNonce),
+        jsonResponse(200, {items: [], next_cursor: null}, thirdNonce),
+        jsonResponse(200, {items: [], next_cursor: null}, fourthNonce),
+      ],
+      calls,
+      proofs,
+    );
+
+    await expect(
+      client.read("/api/v1/backups", {query: {cursor}}),
+    ).resolves.toEqual({items: [], next_cursor: cursor});
+    await expect(
+      client.read("/api/v1/backups", {query: {cursor: null}}),
+    ).resolves.toEqual({items: [], next_cursor: null});
+    await expect(client.read("/api/v1/backups")).resolves.toEqual({
+      items: [],
+      next_cursor: null,
+    });
+
+    expect(calls.map(({url}) => url)).toEqual([
+      `${baseOrigin}/api/v1/backups?cursor=${cursor}`,
+      `${baseOrigin}/api/v1/backups`,
+      `${baseOrigin}/api/v1/backups`,
+    ]);
+    expect(proofs.map(({url}) => url)).toEqual(calls.map(({url}) => url));
+
+    const unsafeRequest = client.request.bind(client) as unknown as UnsafeRequest;
+    await expect(
+      unsafeRequest("GET", "/api/v1/backups", {query: {limit: 100}}),
+    ).rejects.toThrow("query parameter is not registered: limit");
+    await expect(
+      unsafeRequest("GET", "/api/v1/backups", {query: {debug: true}}),
+    ).rejects.toThrow("query parameter is not registered: debug");
+    expect(calls).toHaveLength(3);
+    expect(proofs).toHaveLength(3);
+  });
+
   it("rejects path parameter and query escape hatches before signing", async () => {
     const calls: LoopbackTransportRequest[] = [];
     const proofs: LoopbackProofInput[] = [];
     const client = clientFor([], calls, proofs);
     const request = client.request.bind(client) as unknown as UnsafeRequest;
 
     for (const options of [
       {},
       {path: {}},
       {path: {profile_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f", extra: "x"}},

## tests/unit/admin/client-types.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/unit/admin/client-types.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/admin/client-types.ts
index e3d6693..11c3bf7 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/unit/admin/client-types.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/admin/client-types.ts
@@ -5,20 +5,26 @@ import {
 } from "../../../apps/admin/src/api/client";
 
 declare const client: TuntunClient;
 declare const stepUp: (required: StepUpRequired) => Promise<string>;
 
 const preparedMutationId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588c";
 const idempotencyKey = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b";
 
 void client.request("GET", "/api/v1/overview");
 void client.request("GET", "/api/v1/audit", {query: {limit: 25}});
+void client.request("GET", "/api/v1/backups", {
+  query: {cursor: "curh_v1_AAAAAAAAAAAAAAAA"},
+});
+void client.request("GET", "/api/v1/backups", {query: {cursor: null}});
+// @ts-expect-error Backup pages have a fixed server-side limit.
+void client.request("GET", "/api/v1/backups", {query: {limit: 100}});
 void client.request("POST", "/api/v1/auth/step-up/pin", {
   body: {
     prepared_mutation_id: preparedMutationId,
     idempotency_key: idempotencyKey,
     pin: "12345678",
   },
 });
 void client.mutate(
   "PATCH",
   "/api/v1/budget",

## tests/unit/admin/owner-console-client-types.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/unit/admin/owner-console-client-types.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/admin/owner-console-client-types.ts
index dbb8d7f..448b9e3 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/unit/admin/owner-console-client-types.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/admin/owner-console-client-types.ts
@@ -24,20 +24,45 @@ const deleteRequest: AdminMutationRequest = {
   pathParams: {profile_id: profileId},
   payload: {exact_label: "Cafe\u0301"},
 };
 
 void client.mutate(exportRequest, stepUp);
 void client.mutate(deleteRequest, stepUp);
 const downloadArtifact: Promise<OwnerDownloadArtifact> = client.downloadOneTime(
   "download-token-0000000000000000001",
 );
 void downloadArtifact;
+const firstBackupPage = client.backupPage();
+const nextBackupPage = client.backupPage("curh_v1_AAAAAAAAAAAAAAAA");
+const nullBackupPage = client.backupPage(null);
+void firstBackupPage;
+void nextBackupPage;
+void nullBackupPage;
+
+declare const backupPage: Awaited<typeof firstBackupPage>;
+const nullableSummaryLabel: string | null = backupPage.items[0].confirmation_label;
+void nullableSummaryLabel;
+const sessionRevision: number = client.sessionRevision();
+void sessionRevision;
+const stopSessionChanges = client.subscribeSessionChanges((revision) => {
+  const nextRevision: number = revision;
+  void nextRevision;
+});
+stopSessionChanges();
+// @ts-expect-error Nullable list labels are not valid restore payload labels.
+const invalidRestoreRequest: AdminMutationRequest = {
+  method: "POST",
+  path: "/api/v1/backups/{backup_id}/restore",
+  pathParams: {backup_id: backupPage.items[0].backup_handle},
+  payload: {exact_label: backupPage.items[0].confirmation_label},
+};
+void invalidRestoreRequest;
 
 // @ts-expect-error Profile export is a generated POST operation.
 const wrongExportMethod: AdminMutationRequest = {
   method: "DELETE",
   path: "/api/v1/profiles/{profile_id}/exports",
   pathParams: {profile_id: profileId},
   payload: {
     desired_export: {format: "ttbk", scope: "whole_profile"},
     exact_label: "Adult profile",
   },

## apps/admin/src/backup-paging.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/backup-paging.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/backup-paging.tsx
index e69de29..33197bf 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/backup-paging.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/backup-paging.tsx
@@ -0,0 +1,205 @@
+import {
+  useCallback,
+  useLayoutEffect,
+  useRef,
+  useState,
+  type ReactNode,
+} from "react";
+
+import type {AdminReadViews} from "./api/owner-console-client";
+
+type BackupPage = AdminReadViews["backups"];
+
+export type BackupPageState = {
+  page: BackupPage | null;
+  cursor: string | null;
+  previousCursors: (string | null)[];
+  pending: boolean;
+  failed: boolean;
+};
+
+export type BackupPagingClient = {
+  backupPage?: (cursor?: string | null) => Promise<BackupPage>;
+  isAuthenticated?: () => boolean;
+  read: (key: "backups") => Promise<BackupPage>;
+  sessionRevision?: () => number;
+  subscribeSessionChanges?: (listener: (revision: number) => void) => () => void;
+};
+
+export type BackupPagingView = BackupPageState & {
+  back: () => void;
+  canBack: boolean;
+  canFirst: boolean;
+  canNext: boolean;
+  first: () => void;
+  next: () => void;
+  retry: () => void;
+};
+
+type RequestIntent = {
+  cursor: string | null | undefined;
+  nextCursor: string | null;
+  previousCursors: (string | null)[];
+};
+
+const emptyState: BackupPageState = {
+  cursor: null,
+  failed: false,
+  page: null,
+  pending: true,
+  previousCursors: [],
+};
+
+export function BackupPagingController({
+  authenticated,
+  children,
+  client,
+  initialPage,
+  onPageChange,
+}: {
+  authenticated: boolean;
+  children: (view: BackupPagingView) => ReactNode;
+  client: BackupPagingClient;
+  initialPage?: BackupPage;
+  onPageChange: () => void;
+}) {
+  const [state, setState] = useState<BackupPageState>(emptyState);
+  const [observedSessionRevision, setObservedSessionRevision] = useState(
+    () => client.sessionRevision?.() ?? 0,
+  );
+  const generationRef = useRef(0);
+  const initialContextRef = useRef({
+    authenticated,
+    client,
+    initialPage,
+    sessionRevision: observedSessionRevision,
+  });
+  const initialPageAllowedRef = useRef(true);
+  const retryRef = useRef<RequestIntent | null>(null);
+  const onPageChangeRef = useRef(onPageChange);
+  onPageChangeRef.current = onPageChange;
+
+  const load = useCallback((intent: RequestIntent) => {
+    const generation = ++generationRef.current;
+    retryRef.current = intent;
+    setState((current) => ({...current, failed: false, pending: true}));
+    const request = client.backupPage === undefined
+      ? client.read("backups")
+      : client.backupPage(intent.cursor);
+    void request
+      .then((page) => {
+        if (generation !== generationRef.current) return;
+        retryRef.current = null;
+        setState({
+          cursor: intent.nextCursor,
+          failed: false,
+          page,
+          pending: false,
+          previousCursors: intent.previousCursors,
+        });
+        onPageChangeRef.current();
+      })
+      .catch(() => {
+        if (generation !== generationRef.current) return;
+        setState((current) => ({...current, failed: true, pending: false}));
+      });
+  }, [client]);
+
+  useLayoutEffect(() => {
+    setObservedSessionRevision(client.sessionRevision?.() ?? 0);
+    return client.subscribeSessionChanges?.((revision) => {
+      generationRef.current += 1;
+      retryRef.current = null;
+      initialPageAllowedRef.current = false;
+      const currentAuthenticated = client.isAuthenticated?.() ?? authenticated;
+      setState(
+        currentAuthenticated
+          ? emptyState
+          : {...emptyState, failed: true, pending: false},
+      );
+      onPageChangeRef.current();
+      setObservedSessionRevision(revision);
+    });
+  }, [authenticated, client]);
+
+  useLayoutEffect(() => {
+    generationRef.current += 1;
+    retryRef.current = null;
+    if (
+      client !== initialContextRef.current.client ||
+      authenticated !== initialContextRef.current.authenticated ||
+      observedSessionRevision !== initialContextRef.current.sessionRevision
+    ) {
+      initialPageAllowedRef.current = false;
+    }
+    const useInitialPage =
+      initialPageAllowedRef.current &&
+      initialContextRef.current.initialPage !== undefined;
+    if (useInitialPage) {
+      setState({
+        cursor: null,
+        failed: false,
+        page: initialContextRef.current.initialPage ?? null,
+        pending: false,
+        previousCursors: [],
+      });
+    } else if (client.isAuthenticated?.() ?? authenticated) {
+      setState(emptyState);
+      load({cursor: undefined, nextCursor: null, previousCursors: []});
+    } else {
+      setState({...emptyState, failed: true, pending: false});
+    }
+    return () => {
+      generationRef.current += 1;
+      retryRef.current = null;
+    };
+  }, [authenticated, client, load, observedSessionRevision]);
+
+  const next = () => {
+    if (
+      state.pending ||
+      client.backupPage === undefined ||
+      state.page?.next_cursor === null ||
+      state.page?.next_cursor === undefined
+    ) {
+      return;
+    }
+    load({
+      cursor: state.page.next_cursor,
+      nextCursor: state.page.next_cursor,
+      previousCursors: [...state.previousCursors, state.cursor].slice(-32),
+    });
+  };
+  const back = () => {
+    if (state.pending || state.previousCursors.length === 0) return;
+    const cursor = state.previousCursors[state.previousCursors.length - 1];
+    load({
+      cursor,
+      nextCursor: cursor,
+      previousCursors: state.previousCursors.slice(0, -1),
+    });
+  };
+  const first = () => {
+    if (state.pending || state.cursor === null) return;
+    load({cursor: null, nextCursor: null, previousCursors: []});
+  };
+  const retry = () => {
+    if (state.pending || retryRef.current === null) return;
+    load(retryRef.current);
+  };
+
+  return children({
+    ...state,
+    back,
+    canBack: !state.pending && state.previousCursors.length > 0,
+    canFirst: !state.pending && state.cursor !== null,
+    canNext:
+      !state.pending &&
+      client.backupPage !== undefined &&
+      state.page?.next_cursor !== null &&
+      state.page?.next_cursor !== undefined,
+    first,
+    next,
+    retry,
+  });
+}
