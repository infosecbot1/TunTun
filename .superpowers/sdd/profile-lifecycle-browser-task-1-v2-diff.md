# profile-lifecycle-browser incremental review task-1-v2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/admin/src/api/client.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/api/client.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/client.ts
index 9589535..f7dfe1e 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/api/client.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/client.ts
@@ -1027,41 +1027,75 @@ export class TuntunClient {
   download<P extends OwnerDownloadPath>(
     path: P,
     options: RequestOptions<OperationFor<P, "GET">>,
   ): Promise<Uint8Array> {
     return this.downloadArtifact(path, options).then(({bytes}) => bytes);
   }
 
   downloadArtifact<P extends OwnerDownloadPath>(
     path: P,
     options: RequestOptions<OperationFor<P, "GET">>,
+    downloadOptions?: {signal?: AbortSignal},
   ): Promise<OwnerDownloadArtifact> {
     if (!OWNER_DOWNLOAD_PATH_SET.has(path)) {
       throw new TuntunClientProtocolError("download route is not allowed");
     }
     const runtimeOptions = requireRuntimeOptions(options);
     if (hasOwn(runtimeOptions, "body")) {
       throw new TuntunClientProtocolError("download requests are bodyless");
     }
     if (hasOwn(runtimeOptions, "lastEventId")) {
       throw new TuntunClientProtocolError("SSE resume is only allowed for event streams");
     }
     const materializedPath = materializeOwnerApiPath(path, runtimeOptions);
     const url = requireOwnerApiUrl(this.#baseOrigin, materializedPath);
     const bodyBytes = new Uint8Array();
     requireProofMaterialBounds(url, bodyBytes);
     const headers = requireAdditionalHeaders({Accept: DOWNLOAD_ACCEPT_HEADER});
-    return this.#enqueueDownloadOperation(() =>
-      this.#logoutPending
-        ? Promise.reject(new TuntunClientProtocolError("owner logout is pending"))
-        : this.#downloadArtifactOnce(url, bodyBytes, headers),
-    );
+    const callerSignal = downloadOptions?.signal;
+    if (callerSignal !== undefined && !(callerSignal instanceof AbortSignal)) {
+      throw new TypeError("download signal must be an AbortSignal");
+    }
+    const controller = new AbortController();
+    let dispatchedLoopback = false;
+    let acceptedResponse = false;
+    const abort = (): void => {
+      const error = new TuntunClientProtocolError("download cancelled");
+      // Dispatch consumes nonce authority, even when a transport ignores abort
+      // and resolves later. Accepted headers already transferred a fresh nonce.
+      if (dispatchedLoopback && !acceptedResponse) this.#clearAuthentication(error);
+      controller.abort(error);
+    };
+    if (callerSignal?.aborted) {
+      abort();
+      return Promise.reject(requestDeadlineError(controller.signal));
+    }
+    callerSignal?.addEventListener("abort", abort, {once: true});
+    const run = this.#enqueueDownloadOperation(() => {
+      if (controller.signal.aborted) return Promise.reject(requestDeadlineError(controller.signal));
+      if (this.#logoutPending) return Promise.reject(new TuntunClientProtocolError("owner logout is pending"));
+      return this.#downloadArtifactOnce(url, bodyBytes, headers, controller,
+        mode => {dispatchedLoopback = mode === "loopback";},
+        () => {acceptedResponse = true;});
+    });
+    // The caller may leave a queued entry promptly; its real completion remains
+    // the serialized tail so no successor can bypass a live predecessor.
+    const delivery = run.then(artifact => {
+      if (controller.signal.aborted) {
+        artifact.bytes.fill(0);
+        throw requestDeadlineError(controller.signal);
+      }
+      return artifact;
+    });
+    return waitForSignalAbort(delivery, controller.signal, artifact => artifact.bytes.fill(0)).finally(() => {
+      callerSignal?.removeEventListener("abort", abort);
+    });
   }
 
   request<P extends OwnerJsonReadPath>(
     method: "GET",
     path: P,
     options?: RequestOptions<OperationFor<P, "GET">>,
   ): Promise<OwnerRequestResponse<"GET", P>>;
   request<P extends StepUpProtocolPath>(
     method: "POST",
     path: P,
@@ -1199,61 +1233,66 @@ export class TuntunClient {
     ).then(() => {
       this.#downloadQueueDepth -= 1;
     });
     return run;
   }
 
   async #downloadArtifactOnce(
     url: string,
     bodyBytes: Uint8Array,
     headers: Readonly<Record<string, string>>,
+    controller: AbortController,
+    onDispatch: (mode: OwnerClientAccessMode) => void,
+    onAccepted: () => void,
   ): Promise<OwnerDownloadArtifact> {
     if (this.#auth === null) {
       throw new TuntunClientProtocolError("owner session is cleared");
     }
-    const controller = new AbortController();
     const generation = this.#generation;
     this.#activeDownloadControllers.add(controller);
     let response: Response | undefined;
     let completed = false;
     let deadline: RequestDeadline | undefined;
     try {
       const headerOperation = this.#enqueueOperation(() =>
         this.#downloadHeadersOnce(url, bodyBytes, headers, controller, (acceptedResponse) => {
           // Own cleanup before the raw promise resolves: abortable handoffs may
           // discard its value without ever assigning an awaited response.
           response = acceptedResponse;
           this.#downloadControllersWithHeaders.add(controller);
-        }),
+          onAccepted();
+        }, onDispatch),
       );
       const headerResult = await waitForSignalAbort(
         headerOperation.then((result) => {
           if (controller.signal.aborted) {
             throw requestDeadlineError(controller.signal);
           }
           return result;
         }),
         controller.signal,
       );
       deadline = createRequestDeadline(
         this.#downloadTimeoutMs,
         controller,
         DOWNLOAD_TIMEOUT_MESSAGE,
       );
       const bytes = await Promise.race([
         readBoundedBytes(headerResult.response, controller.signal, MAX_DOWNLOAD_BYTES, "download"),
         deadline.promise,
       ]);
       if (controller.signal.aborted) {
+        bytes.fill(0);
         throw requestDeadlineError(controller.signal);
       }
       if (generation !== this.#generation) {
+        bytes.fill(0);
         throw new TuntunClientProtocolError("session was cleared during download");
       }
       completed = true;
       return {...headerResult.metadata, bytes};
     } catch (error) {
       if (deadline?.timedOut() === true) {
         this.clear();
         throw deadline.error;
       }
       throw error;
@@ -1266,39 +1305,41 @@ export class TuntunClient {
       }
     }
   }
 
   async #downloadHeadersOnce(
     url: string,
     bodyBytes: Uint8Array,
     headers: Readonly<Record<string, string>>,
     controller: AbortController,
     onAcceptedResponse: (response: Response) => void,
+    onDispatch: (mode: OwnerClientAccessMode) => void,
   ): Promise<Readonly<{
     response: Response;
     metadata: Pick<OwnerDownloadArtifact, "filename" | "mediaType">;
   }>> {
     if (controller.signal.aborted) {
       throw requestDeadlineError(controller.signal);
     }
     const deadline = createRequestDeadline(this.#requestTimeoutMs, controller);
     try {
       const response = await waitForSignalAbort(
         Promise.race([
           this.#rawOnceWithinDeadline(
             "GET",
             url,
             bodyBytes,
             false,
             headers,
             controller.signal,
             onAcceptedResponse,
+            onDispatch,
           ),
           deadline.promise,
         ]),
         controller.signal,
       );
       const metadata = await Promise.race([
         requireDownloadArtifactHeaders(response, controller.signal),
         deadline.promise,
       ]);
       if (controller.signal.aborted) {
@@ -1481,20 +1522,21 @@ export class TuntunClient {
   }
 
   async #rawOnceWithinDeadline(
     method: OwnerApiMethod,
     url: string,
     bodyBytes: Uint8Array,
     hasBody: boolean,
     additionalHeaders: Readonly<Record<string, string>>,
     signal: AbortSignal,
     onAcceptedResponse?: (response: Response) => void,
+    onDispatch?: (mode: OwnerClientAccessMode) => void,
   ): Promise<Response> {
     if (this.#auth === null) {
       throw new TuntunClientProtocolError("owner session is cleared");
     }
     const generation = this.#generation;
     const auth = this.#auth;
     const headers = requireAdditionalHeaders(additionalHeaders);
     let priorNonce: string | null = null;
     if (auth.mode === "loopback") {
       priorNonce = auth.proofNonce;
@@ -1517,22 +1559,24 @@ export class TuntunClient {
         throw new TuntunClientProtocolError("proof signer returned an invalid envelope");
       }
       headers.Authorization = `Tuntun ${auth.token}`;
       headers.DPoP = proof;
     } else {
       headers["X-CSRF-Token"] = auth.csrfToken;
     }
     if (!("Accept" in headers)) headers.Accept = "application/json";
     if (hasBody) headers["Content-Type"] = "application/json";
 
+    if (signal.aborted) throw requestDeadlineError(signal);
     let response: Response;
     try {
+      onDispatch?.(auth.mode);
       response = await this.#transport({
         method,
         url,
         headers,
         body: bodyBytes,
         signal,
         credentials: auth.mode === "lan_https" ? "include" : "omit",
         redirect: "error",
         cache: "no-store",
         referrerPolicy: "no-referrer",
@@ -2784,33 +2828,38 @@ function cancelReaderWithoutWaiting(
 
 function cancelResponseBodyWithoutWaiting(response: Response, reason?: unknown): void {
   if (response.body === null || response.body.locked) return;
   try {
     void response.body.cancel(reason).catch(() => undefined);
   } catch {
     // Cleanup must never replace the primary protocol or transport failure.
   }
 }
 
-function waitForSignalAbort<T>(operation: Promise<T>, signal: AbortSignal): Promise<T> {
-  if (signal.aborted) return Promise.reject(requestDeadlineError(signal));
+function waitForSignalAbort<T>(
+  operation: Promise<T>, signal: AbortSignal, discard?: (value: T) => void,
+): Promise<T> {
+  if (signal.aborted) {
+    void operation.then(value => discard?.(value), () => undefined);
+    return Promise.reject(requestDeadlineError(signal));
+  }
   return new Promise<T>((resolve, reject) => {
     let settled = false;
     const abort = (): void => {
       if (settled) return;
       settled = true;
       reject(requestDeadlineError(signal));
     };
     signal.addEventListener("abort", abort, {once: true});
     operation.then(
       (value) => {
-        if (settled) return;
+        if (settled) {discard?.(value); return;}
         settled = true;
         signal.removeEventListener("abort", abort);
         resolve(value);
       },
       (error: unknown) => {
         if (settled) return;
         settled = true;
         signal.removeEventListener("abort", abort);
         reject(error);
       },

## apps/admin/src/api/owner-console-client.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/api/owner-console-client.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.ts
index 1ed99f0..9548a25 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/api/owner-console-client.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.ts
@@ -5,20 +5,21 @@ import {
   browserLoopbackTransport,
   classifyOwnerBaseOrigin,
   TuntunClient,
   TuntunClientProtocolError,
   type LoopbackProofInput,
   type LoopbackTransportRequest,
   type OwnerDownloadArtifact,
   type StepUpRequired,
 } from "./client";
 import type {components, paths} from "./generated/admin-v1";
+import {requireProfileDeleteResult, requireProfileExportResult} from "./profile-lifecycle-contract";
 import {
   createStatusEventAccumulator,
   isStatusEventView,
   type StatusEventView,
 } from "./status-events";
 
 const LOGIN_OPTIONS_PATH = "/api/v1/auth/login/passkey/options" as const;
 const LOGIN_VERIFY_PATH = "/api/v1/auth/login/passkey/verify" as const;
 const REQUEST_TIMEOUT_MS = 10_000;
 const AUTHORITY_FRESH_MS = 60_000;
@@ -246,21 +247,22 @@ export type AdminMutationRequest =
 export type AdminApiClient = {
   activatePrivacyShield: () => Promise<PrivacyView>;
   authorityFreshMs: () => number;
   backupPage: (cursor?: string | null) => Promise<AdminReadViews["backups"]>;
   capabilities: () => Promise<OwnerConsoleCapabilitiesView>;
   clearSession: () => void;
   completeStepUp: (
     required: StepUpRequired,
     response?: {pin?: string},
   ) => Promise<string>;
-  downloadOneTime: (oneTimeToken: string) => Promise<OwnerDownloadArtifact>;
+  downloadOneTime: (oneTimeToken: string, options?: {signal?: AbortSignal}) => Promise<OwnerDownloadArtifact>;
+  profilePage: (cursor?: string | null) => Promise<AdminReadViews["profiles"]>;
   isAuthenticated: () => boolean;
   loginWithPasskey: () => Promise<void>;
   logout: () => Promise<void>;
   mutate: <Result>(
     request: AdminMutationRequest,
     stepUp: (required: StepUpRequired) => Promise<string>,
   ) => Promise<Result>;
   read: <Key extends AdminReadKey>(key: Key) => Promise<AdminReadViews[Key]>;
   searchOwnerConsole: (query: string, limit?: number) => Promise<OwnerSearchView>;
   sessionRevision: () => number;
@@ -429,21 +431,42 @@ export function createAdminApiClient(
       throw error;
     }
     if (client !== requestClient || !requestClient.isAuthenticated()) {
       throw new TuntunClientProtocolError(
         "owner session changed during backup request",
       );
     }
     return validateAdminRead("backups", value);
   }
 
+  async function readProfilePage(cursor?: string | null): Promise<AdminReadViews["profiles"]> {
+    const requestClient = requireClient();
+    let value: unknown;
+    try {
+      value = await requestClient.read("/api/v1/profiles",
+        cursor === undefined || cursor === null ? undefined : {query: {cursor}});
+    } catch (error) {
+      if (client === requestClient && !requestClient.isAuthenticated()) {
+        client = null;
+        proofKey = null;
+        publishSessionChange();
+      }
+      throw error;
+    }
+    if (client !== requestClient || !requestClient.isAuthenticated()) {
+      throw new TuntunClientProtocolError("owner session changed during profile request");
+    }
+    return validateAdminRead("profiles", value);
+  }
+
   return {
+    profilePage: readProfilePage,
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
@@ -536,24 +559,24 @@ export function createAdminApiClient(
         );
         return requireStepUpGrant(grant).step_up_grant_id;
       }
       if (required.required_assurance === "recovery_verified") {
         throw new TuntunClientProtocolError(
           "recovery step-up requires local presence ceremony",
         );
       }
       throw new TuntunClientProtocolError("step-up factor is unavailable");
     },
-    downloadOneTime(oneTimeToken) {
+    downloadOneTime(oneTimeToken, options) {
       return requireClient().downloadArtifact("/api/v1/downloads/{one_time_token}", {
         path: {one_time_token: oneTimeToken},
-      });
+      }, options);
     },
     isAuthenticated() {
       return client?.isAuthenticated() ?? false;
     },
     async loginWithPasskey() {
       const nextProofKey = await createProofKey();
       const optionsView = await publicJson(LOGIN_OPTIONS_PATH, {});
       if (!isPasskeyOptionsView(optionsView)) {
         throw new TuntunClientProtocolError("passkey options are invalid");
       }
@@ -586,20 +609,23 @@ export function createAdminApiClient(
           client = null;
           proofKey = null;
           if (sessionChanged) publishSessionChange();
         }
       }
     },
     async mutate(request, stepUp) {
       return runC15Mutation(requireClient(), request, stepUp);
     },
     read(key) {
+      if (key === "profiles") {
+        return readProfilePage() as Promise<AdminReadViews[typeof key]>;
+      }
       if (key === "backups") {
         return readBackupPage() as Promise<AdminReadViews[typeof key]>;
       }
       return readAdminView(requireClient(), key);
     },
     async searchOwnerConsole(query, limit = 8) {
       const result = await requireClient().read("/api/v1/search", {
         query: {limit, query},
       });
       if (!isOwnerSearchView(result)) {
@@ -753,21 +779,21 @@ function runC15Mutation<Result>(
   stepUp: (required: StepUpRequired) => Promise<string>,
 ): Promise<Result> {
   switch (request.path) {
     case "/api/v1/profiles/{profile_id}":
       requireMethod(request.method, "DELETE");
       return client.mutate(
         "DELETE",
         "/api/v1/profiles/{profile_id}",
         {body: request.payload, path: request.pathParams},
         stepUp,
-      ) as Promise<Result>;
+      ).then(requireProfileDeleteResult) as Promise<Result>;
     case "/api/v1/memories/{memory_id}":
       requireMethod(request.method, "DELETE");
       return client.mutate(
         "DELETE",
         "/api/v1/memories/{memory_id}",
         {body: request.payload, path: request.pathParams},
         stepUp,
       ) as Promise<Result>;
     case "/api/v1/access":
       requireMethod(request.method, "PATCH");
@@ -817,21 +843,21 @@ function runC15Mutation<Result>(
         {body: request.payload},
         stepUp,
       ) as Promise<Result>;
     case "/api/v1/profiles/{profile_id}/exports":
       requireMethod(request.method, "POST");
       return client.mutate(
         "POST",
         "/api/v1/profiles/{profile_id}/exports",
         {body: request.payload, path: request.pathParams},
         stepUp,
-      ) as Promise<Result>;
+      ).then(requireProfileExportResult) as Promise<Result>;
     case "/api/v1/memories/{memory_id}/expire":
       requireMethod(request.method, "POST");
       return client.mutate(
         "POST",
         "/api/v1/memories/{memory_id}/expire",
         {body: request.payload, path: request.pathParams},
         stepUp,
       ) as Promise<Result>;
     case "/api/v1/providers/{provider}/review":
       requireMethod(request.method, "POST");
@@ -1371,21 +1397,22 @@ function isValidAdminRead(key: AdminReadKey, value: unknown): boolean {
             value.next_cursor.length >= 16 &&
             value.next_cursor.length <= 512 &&
             lifecycleCursorPattern.test(value.next_cursor))) &&
         isArrayOf(value.items, isBackupSummaryView)
       );
     case "memories":
       return isPagedItemsView(value, isOpaqueMemoryView);
     case "profiles":
       return (
         hasExactKeys(value, ["next_cursor", "profiles"]) &&
-        isNullableString(value.next_cursor) &&
+        (value.next_cursor === null || (typeof value.next_cursor === "string" &&
+          /^[A-Za-z0-9_-]{16,512}$/u.test(value.next_cursor))) &&
         isArrayOf(value.profiles, isProfileSummaryView)
       );
     case "budget":
       return (
         hasExactKeys(value, [
           "generated_at",
           "hard_limit_micros_sgd",
           "month_key",
           "pricing_state",
           "projected_micros_sgd",
@@ -1826,26 +1853,31 @@ function isProfileSummaryView(value: unknown): boolean {
   if (!isRecord(value)) return false;
   return (
     hasExactKeys(value, [
       "active",
       "consent_health",
       "display_label",
       "profile_class",
       "profile_id",
       "updated_at",
     ]) &&
-    isString(value.profile_id) &&
+    typeof value.profile_id === "string" && canonicalUuidPattern.test(value.profile_id) &&
     enumHas(profileClasses, value.profile_class) &&
-    isString(value.display_label) &&
+    typeof value.display_label === "string" && value.display_label.length >= 1 &&
+    Array.from(value.display_label).length <= 128 &&
+    Array.from(value.display_label).every(character => {
+      const point = character.codePointAt(0)!;
+      return point >= 32 && point !== 127;
+    }) &&
     typeof value.active === "boolean" &&
     enumHas(consentHealthStates, value.consent_health) &&
-    isString(value.updated_at)
+    isAwareRfc3339Timestamp(value.updated_at)
   );
 }
 
 function isProviderView(value: unknown): boolean {
   if (!isRecord(value)) return false;
   return (
     hasExactKeys(value, [
       "availability",
       "enabled",
       "hard_limit",

## apps/admin/src/api/profile-lifecycle-contract.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/api/profile-lifecycle-contract.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/profile-lifecycle-contract.ts
index e69de29..5c092c9 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/api/profile-lifecycle-contract.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/profile-lifecycle-contract.ts
@@ -0,0 +1,32 @@
+import {TuntunClientProtocolError, type OwnerMutationResponse} from "./client";
+
+export type ProfileExportResult = OwnerMutationResponse<"POST", "/api/v1/profiles/{profile_id}/exports">;
+export type ProfileDeleteResult = OwnerMutationResponse<"DELETE", "/api/v1/profiles/{profile_id}"> & {state: "executed"};
+
+export function requireProfileExportResult(value: unknown): ProfileExportResult {
+  if (!exactRecord(value, ["one_time_token", "expires_in_seconds"]) ||
+      typeof value.one_time_token !== "string" ||
+      !/^[A-Za-z0-9_-]{32,512}$/u.test(value.one_time_token) ||
+      typeof value.expires_in_seconds !== "number" ||
+      !Number.isInteger(value.expires_in_seconds) ||
+      value.expires_in_seconds < 1 || value.expires_in_seconds > 60) {
+    throw new TuntunClientProtocolError("profile export response is invalid");
+  }
+  return value as ProfileExportResult;
+}
+
+export function requireProfileDeleteResult(value: unknown): ProfileDeleteResult {
+  if (!exactRecord(value, ["operation_id", "state"]) ||
+      typeof value.operation_id !== "string" ||
+      !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/u.test(value.operation_id) ||
+      value.state !== "executed") {
+    throw new TuntunClientProtocolError("profile delete response is invalid");
+  }
+  return value as ProfileDeleteResult;
+}
+
+function exactRecord(value: unknown, keys: readonly string[]): value is Record<string, unknown> {
+  return typeof value === "object" && value !== null && !Array.isArray(value) &&
+    Object.keys(value).length === keys.length &&
+    keys.every(key => Object.prototype.hasOwnProperty.call(value, key));
+}

## tests/unit/admin/client.test.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/tests/unit/admin/client.test.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/admin/client.test.ts
index 195b8ea..d8c20c8 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/tests/unit/admin/client.test.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/admin/client.test.ts
@@ -203,20 +203,231 @@ async function promiseState(
   await flushMicrotasks();
   return state;
 }
 
 function pendingPromise<T>(): Promise<T> {
   return new Promise<T>(() => {
     // Intentionally never settles.
   });
 }
 
+function controlled<T>() {
+  let resolve!: (value: T) => void;
+  let reject!: (reason?: unknown) => void;
+  const promise = new Promise<T>((yes, no) => {resolve = yes; reject = no;});
+  return {promise, resolve, reject};
+}
+
+describe("scoped download cancellation", () => {
+  const route = "/api/v1/downloads/{one_time_token}";
+  const wire = {path: {one_time_token: "download-token-0000000000000000001"}};
+  const fixture = (nonce: string, bytes = new Uint8Array([1, 2, 3])) => new Response(bytes, {
+    headers: {"Content-Type": "application/octet-stream", "Content-Disposition": 'attachment; filename="profile-export.ttbk"', "DPoP-Nonce": nonce},
+  });
+  const drain = async () => {for (let index = 0; index < 50; index++) await Promise.resolve();};
+
+  it("rejects an already aborted caller without signing or I/O and keeps authority", async () => {
+    const scope = new AbortController(); scope.abort("private reason");
+    const signProof = vi.fn(async () => "proof.signature");
+    const transport = vi.fn(async () => fixture(secondNonce));
+    const client = clientFromOptions({baseOrigin, token, proofNonce: initialNonce, signProof, transport});
+    const result = client.downloadArtifact(route, wire, {signal: scope.signal}).catch((error: unknown) => error);
+    try {
+      await drain();
+      expect(await result).toMatchObject({message: "download cancelled"});
+      expect(signProof).not.toHaveBeenCalled(); expect(transport).not.toHaveBeenCalled();
+      expect(client.isAuthenticated()).toBe(true);
+    } finally {client.clear();}
+  });
+
+  it("promptly cancels a queued caller while retaining the internal download order", async () => {
+    const firstCancel = vi.fn();
+    const firstResponse = hangingDownloadResponse(secondNonce, firstCancel);
+    const calls: LoopbackTransportRequest[] = [];
+    const client = clientFromOptions({baseOrigin, token, proofNonce: initialNonce,
+      signProof: async () => "proof.signature", transport: async request => {
+        calls.push(request); return calls.length === 1 ? firstResponse : fixture(thirdNonce);
+      }});
+    const firstScope = new AbortController();
+    const first = client.downloadArtifact(route, wire, {signal: firstScope.signal}).catch((e: unknown) => e);
+    await drain();
+    const scope = new AbortController();
+    const queued = client.downloadArtifact(route, wire, {signal: scope.signal}).catch((e: unknown) => e);
+    const third = client.downloadArtifact(route, wire).catch((e: unknown) => e);
+    try {
+      scope.abort(); await drain();
+      expect(await promiseState(queued)).toBe("fulfilled");
+      expect(await queued).toMatchObject({message: "download cancelled"});
+      expect(calls).toHaveLength(1); expect(firstResponse.body?.locked).toBe(true);
+      firstScope.abort(); await first;
+      expect(await third).toMatchObject({bytes: new Uint8Array([1, 2, 3])});
+      expect(calls).toHaveLength(2); expect(firstCancel).toHaveBeenCalledOnce();
+      expect(client.isAuthenticated()).toBe(true);
+    } finally {client.clear();}
+  });
+
+  it.each(["control queue", "proof signing"] as const)("preserves the unsent nonce when cancelled during %s", async phase => {
+    const signing = controlled<string>(); const started = controlled<void>();
+    const proofs: LoopbackProofInput[] = []; const calls: LoopbackTransportRequest[] = [];
+    const client = clientFromOptions({baseOrigin, token, proofNonce: initialNonce,
+      signProof: async input => {proofs.push(input); if (proofs.length === 1) {started.resolve(); return signing.promise;} return "proof.signature";},
+      transport: async request => {calls.push(request); return jsonResponse(200, {}, calls.length === 1 ? secondNonce : thirdNonce);}});
+    const blocker = phase === "control queue" ? client.read("/api/v1/overview") : undefined;
+    const scope = new AbortController();
+    const result = client.downloadArtifact(route, wire, {signal: scope.signal}).catch((e: unknown) => e);
+    await started.promise;
+    try {
+      scope.abort(); await drain();
+      expect(await promiseState(result)).toBe("fulfilled");
+      expect(await result).toMatchObject({message: "download cancelled"});
+      expect(calls).toHaveLength(0); expect(client.isAuthenticated()).toBe(true);
+      signing.resolve("proof.signature"); await blocker; await drain();
+      await client.read("/api/v1/overview");
+      expect(calls.every(call => call.url.endsWith("/overview"))).toBe(true);
+      expect(proofs.at(-1)?.proofNonce).toBe(phase === "control queue" ? secondNonce : initialNonce);
+    } finally {signing.resolve("proof.signature"); client.clear(); await blocker?.catch(() => undefined);}
+  });
+
+  it.each(["reject", "late response"] as const)("clears uncertain authority immediately after dispatch with %s", async outcome => {
+    const pending = controlled<Response>(); const dispatched = controlled<AbortSignal>(); const cancel = vi.fn();
+    const cleared = vi.fn(); const scope = new AbortController();
+    const client = clientFromOptions({baseOrigin, token, proofNonce: initialNonce,
+      onAuthenticationCleared: cleared, signProof: async () => "proof.signature",
+      transport: async request => {dispatched.resolve(request.signal); return pending.promise;}});
+    const result = client.downloadArtifact(route, wire, {signal: scope.signal}).catch((e: unknown) => e);
+    const signal = await dispatched.promise;
+    try {
+      scope.abort("never expose this"); await drain();
+      expect(await promiseState(result)).toBe("fulfilled");
+      expect(await result).toMatchObject({message: "download cancelled"});
+      expect(signal.aborted).toBe(true); expect(client.isAuthenticated()).toBe(false);
+      expect(cleared).toHaveBeenCalledOnce();
+      if (outcome === "reject") pending.reject(new Error("transport cancelled"));
+      else pending.resolve(hangingDownloadResponse(secondNonce, cancel));
+      await drain();
+      expect(client.isAuthenticated()).toBe(false); expect(cleared).toHaveBeenCalledOnce();
+      expect(cancel).toHaveBeenCalledTimes(outcome === "reject" ? 0 : 1);
+    } finally {pending.resolve(hangingDownloadResponse(secondNonce, cancel)); client.clear();}
+  });
+
+  it.each(["nonce acceptance", "metadata handoff", "body read"] as const)("preserves fresh authority and cancels the owned stream at %s", async phase => {
+    const scope = new AbortController(); const cancel = vi.fn();
+    const response = hangingDownloadResponse(secondNonce, cancel);
+    const proofs: LoopbackProofInput[] = [];
+    const get = response.headers.get.bind(response.headers);
+    vi.spyOn(response.headers, "get").mockImplementation(name => {
+      const value = get(name);
+      if ((phase === "nonce acceptance" && name.toLowerCase() === "dpop-nonce") ||
+          (phase === "metadata handoff" && name.toLowerCase() === "content-disposition")) queueMicrotask(() => scope.abort());
+      return value;
+    });
+    const client = clientFromOptions({baseOrigin, token, proofNonce: initialNonce,
+      signProof: async input => {proofs.push(input); return "proof.signature";},
+      transport: async request => request.url.includes("/downloads/") ? response : jsonResponse(200, {}, thirdNonce)});
+    const result = client.downloadArtifact(route, wire, {signal: scope.signal}).catch((e: unknown) => e);
+    try {
+      await drain(); if (phase === "body read") {expect(response.body?.locked).toBe(true); scope.abort();}
+      await drain(); expect(await promiseState(result)).toBe("fulfilled");
+      expect(await result).toMatchObject({message: "download cancelled"});
+      expect(cancel).toHaveBeenCalledOnce(); expect(client.isAuthenticated()).toBe(true);
+      await client.read("/api/v1/overview"); expect(proofs.at(-1)?.proofNonce).toBe(secondNonce);
+    } finally {client.clear();}
+  });
+
+  it("cleans a metadata response while its error body is pending", async () => {
+    const scope = new AbortController(); const cancel = vi.fn();
+    const response = hangingJsonResponse(400, secondNonce, cancel);
+    const client = clientFromOptions({baseOrigin, token, proofNonce: initialNonce,
+      signProof: async () => "proof.signature", transport: async () => response});
+    const result = client.downloadArtifact(route, wire, {signal: scope.signal}).catch((e: unknown) => e);
+    try {
+      await drain(); expect(response.body?.locked).toBe(true); scope.abort(); await drain();
+      expect(await promiseState(result)).toBe("fulfilled");
+      expect(cancel).toHaveBeenCalledOnce(); expect(client.isAuthenticated()).toBe(true);
+    } finally {client.clear();}
+  });
+
+  it("removes caller listeners after completion and abort cannot revoke completed bytes or authority", async () => {
+    const scope = new AbortController();
+    const add = vi.spyOn(scope.signal, "addEventListener"); const remove = vi.spyOn(scope.signal, "removeEventListener");
+    const client = clientFromOptions({baseOrigin, token, proofNonce: initialNonce,
+      signProof: async () => "proof.signature", transport: async () => fixture(secondNonce)});
+    const artifact = await client.downloadArtifact(route, wire, {signal: scope.signal});
+    expect(add).toHaveBeenCalledOnce(); expect(remove).toHaveBeenCalledOnce();
+    expect(remove.mock.calls[0][1]).toBe(add.mock.calls[0][1]);
+    scope.abort(); expect(artifact.bytes).toEqual(new Uint8Array([1, 2, 3])); expect(client.isAuthenticated()).toBe(true);
+  });
+
+  it("erases completed bytes when scoped abort wins the final caller handoff", async () => {
+    const scope = new AbortController();
+    const client = clientFromOptions({baseOrigin, token, proofNonce: initialNonce,
+      signProof: async () => "proof.signature", transport: async () => fixture(secondNonce)});
+    const originalThen = Promise.prototype.then;
+    let intercepted: Uint8Array | undefined;
+    Promise.prototype.then = function (this: Promise<unknown>,
+      onFulfilled?: ((value: unknown) => unknown) | null,
+      onRejected?: ((reason: unknown) => unknown) | null) {
+      return originalThen.call(this, (value: unknown) => {
+        const result = onFulfilled ? onFulfilled(value) : value;
+        if (onFulfilled && result === value && !intercepted &&
+          typeof value === "object" && value !== null && "bytes" in value && value.bytes instanceof Uint8Array) {
+          intercepted = value.bytes;
+          queueMicrotask(() => scope.abort());
+        }
+        return result;
+      }, onRejected);
+    } as typeof Promise.prototype.then;
+    try {
+      await expect(client.downloadArtifact(route, wire, {signal: scope.signal})).rejects.toThrow("download cancelled");
+      await drain();
+      expect(intercepted).toEqual(new Uint8Array([0, 0, 0]));
+      expect(client.isAuthenticated()).toBe(true);
+    } finally {Promise.prototype.then = originalThen; client.clear();}
+  });
+
+  it("erases completed bytes when scoped abort wins the body-result handoff", async () => {
+    const scope = new AbortController();
+    const client = clientFromOptions({baseOrigin, token, proofNonce: initialNonce,
+      signProof: async () => "proof.signature", transport: async () => fixture(secondNonce)});
+    const originalThen = Promise.prototype.then;
+    let intercepted: Uint8Array | undefined;
+    Promise.prototype.then = function (this: Promise<unknown>,
+      onFulfilled?: ((value: unknown) => unknown) | null,
+      onRejected?: ((reason: unknown) => unknown) | null) {
+      return originalThen.call(this, (value: unknown) => {
+        if (value instanceof Uint8Array && !intercepted) {
+          intercepted = value;
+          queueMicrotask(() => scope.abort());
+        }
+        return onFulfilled ? onFulfilled(value) : value;
+      }, onRejected);
+    } as typeof Promise.prototype.then;
+    try {
+      await expect(client.downloadArtifact(route, wire, {signal: scope.signal})).rejects.toThrow("download cancelled");
+      await drain();
+      expect(intercepted).toEqual(new Uint8Array([0, 0, 0]));
+      expect(client.isAuthenticated()).toBe(true);
+    } finally {Promise.prototype.then = originalThen; client.clear();}
+  });
+
+  it("keeps generated request options closed and rejects invalid scoped signals before I/O", () => {
+    const transport = vi.fn(async () => fixture(secondNonce));
+    const client = clientFromOptions({baseOrigin, token, proofNonce: initialNonce,
+      signProof: async () => "proof.signature", transport});
+    expect(() => client.downloadArtifact(route, {...wire, signal: new AbortController().signal} as never)).toThrow();
+    for (const signal of [null, true, {}, "signal"]) {
+      expect(() => client.downloadArtifact(route, wire, {signal: signal as never})).toThrow("AbortSignal");
+    }
+    expect(transport).not.toHaveBeenCalled(); expect(client.isAuthenticated()).toBe(true);
+  });
+});
+
 function clientFromOptions(options: ClientOptionsForTest): TuntunClient {
   return new TuntunClient(options as ConstructorParameters<typeof TuntunClient>[0]);
 }
 
 function clientFor(
   responses: Response[],
   calls: LoopbackTransportRequest[],
   proofs: LoopbackProofInput[],
 ): TuntunClient {
   return new TuntunClient({

## apps/admin/src/api/owner-console-client.test.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/api/owner-console-client.test.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.test.ts
index 72a1dd5..d6512da 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/api/owner-console-client.test.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.test.ts
@@ -1483,20 +1483,103 @@ describe("owner console browser client", () => {
           method: "POST",
           path: "/api/v1/approvals/appr_unit_test_00001/approve" as never,
           pathParams: {approval_id: "appr_unit_test_00001"},
           payload: {desired_decision: {confirmed: true}},
         },
         async () => "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588d",
       ),
     ).rejects.toThrow();
   });
 
+  it.each(["export", "delete"] as const)("rejects invalid %s results through the real facade", async (operation) => {
+    const fetchImpl = vi.fn(async () => jsonResponse(200, {state: "accepted"}, secondNonce));
+    const client = createAdminApiClient({baseOrigin: "http://127.0.0.1:4173", fetch: fetchImpl,
+      initialSession: session(), signProof: async () => "proof.signature"});
+    const target = {profile_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f"};
+    await expect(client.mutate(operation === "export" ? {
+      method: "POST", path: "/api/v1/profiles/{profile_id}/exports", pathParams: target,
+      payload: {exact_label: "Cafe\u0301", desired_export: {format: "ttbk", scope: "whole_profile"}},
+    } : {method: "DELETE", path: "/api/v1/profiles/{profile_id}", pathParams: target,
+      payload: {exact_label: "Cafe\u0301"}}, async () => "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588d",
+    )).rejects.toThrow(`profile ${operation} response is invalid`);
+    expect(fetchImpl).toHaveBeenCalledOnce();
+  });
+
+  it("loads opaque profile continuation pages with cursor only and delegates first-page reads", async () => {
+    const cursor = "profile_page_A-0123456789";
+    const proofs: LoopbackProofInput[] = [];
+    const calls: string[] = [];
+    const client = createAdminApiClient({baseOrigin: "http://127.0.0.1:4173",
+      initialSession: session(), signProof: async input => {proofs.push(input); return "proof.signature";},
+      fetch: async input => {calls.push(String(input)); return jsonResponse(200,
+        {profiles: [], next_cursor: calls.length === 1 ? cursor : null},
+        [secondNonce, thirdNonce, fourthNonce][calls.length - 1]);},
+    });
+    expect(await client.profilePage()).toEqual({profiles: [], next_cursor: cursor});
+    expect(await client.profilePage(cursor)).toEqual({profiles: [], next_cursor: null});
+    expect(await client.read("profiles")).toEqual({profiles: [], next_cursor: null});
+    expect(calls).toEqual(["http://127.0.0.1:4173/api/v1/profiles",
+      `http://127.0.0.1:4173/api/v1/profiles?cursor=${cursor}`, "http://127.0.0.1:4173/api/v1/profiles"]);
+    expect(proofs.map(input => input.proofNonce)).toEqual([initialNonce, secondNonce, thirdNonce]);
+  });
+
+  it.each([{profiles: [], next_cursor: "bad cursor"}, {profiles: [], next_cursor: "a".repeat(513)},
+    {profiles: [], next_cursor: null, extra: true}, {items: [], next_cursor: null}])(
+    "rejects invalid profile page %#", async page => {
+      const client = createAdminApiClient({baseOrigin: "http://127.0.0.1:4173", initialSession: session(),
+        signProof: async () => "proof.signature", fetch: async () => jsonResponse(200, page, secondNonce)});
+      await expect(client.profilePage()).rejects.toThrow("response");
+    });
+
+  it.each(["profilePage", "read"] as const)("fences same-facade session replacement in %s", async method => {
+    Object.defineProperty(window.navigator, "credentials", {configurable: true,
+      value: {get: vi.fn().mockResolvedValue(credential())}});
+    const pending = deferred<Response>();
+    const dispatched = deferred<void>();
+    const client = createAdminApiClient({baseOrigin: "http://127.0.0.1:4173", initialSession: session(),
+      signProof: async () => "proof.signature", fetch: async input => {
+        const url = String(input);
+        if (url.endsWith("/api/v1/profiles")) {dispatched.resolve(); return pending.promise;}
+        if (url.endsWith("/options")) return jsonResponse(200, passkeyOptions());
+        if (url.endsWith("/verify")) return jsonResponse(200, session());
+        throw new Error("unexpected request");
+      }});
+    const page = method === "read" ? client.read("profiles") : client.profilePage();
+    await dispatched.promise;
+    await client.loginWithPasskey();
+    pending.resolve(jsonResponse(200, {profiles: [], next_cursor: null}, secondNonce));
+    await expect(page).rejects.toThrow("owner session changed during profile request");
+    expect(client.isAuthenticated()).toBe(true);
+  });
+
+  it("validates generated profile summary bounds without normalizing display labels", async () => {
+    const summary = {active: true, consent_health: "ok", display_label: "Cafe\u0301",
+      profile_class: "adult", profile_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f", updated_at: "2026-09-20T09:00:00Z"};
+    const invalid = [
+      {profiles: Array.from({length: 101}, () => summary), next_cursor: null},
+      ...[{profile_id: "invalid"}, {updated_at: "not a timestamp"}, {display_label: ""},
+        {display_label: "a".repeat(129)}, {display_label: "label\n"}, {display_label: "label\u007f"},
+        {active: "true"}, {extra: true}].map(override => ({profiles: [{...summary, ...override}], next_cursor: null})),
+    ];
+    for (const page of invalid) {
+      const client = createAdminApiClient({baseOrigin: "http://127.0.0.1:4173", initialSession: session(),
+        signProof: async () => "proof.signature", fetch: async () => jsonResponse(200, page, secondNonce)});
+      await expect(client.profilePage()).rejects.toThrow("profiles response is invalid");
+    }
+    for (const display_label of [summary.display_label, "😀".repeat(128), " label "]) {
+      const client = createAdminApiClient({baseOrigin: "http://127.0.0.1:4173", initialSession: session(),
+        signProof: async () => "proof.signature", fetch: async () => jsonResponse(200,
+          {profiles: [{...summary, display_label}], next_cursor: null}, secondNonce)});
+      expect((await client.profilePage()).profiles[0].display_label).toBe(display_label);
+    }
+  });
+
   it("exports a profile with exact label bytes through the bound step-up retry", async () => {
     Object.defineProperty(window, "location", {
       configurable: true,
       value: new URL("http://127.0.0.1:4173/"),
     });
     Object.defineProperty(window.navigator, "credentials", {
       configurable: true,
       value: {get: vi.fn().mockResolvedValue(credential())},
     });
     const calls: Array<Readonly<{url: string; init: RequestInit | undefined}>> = [];
@@ -1513,21 +1596,21 @@ describe("owner console browser client", () => {
       required_assurance: "passkey_verified",
     } as const;
     let exportAttempts = 0;
     const fetchImpl: FetchLike = vi.fn(async (input, init) => {
       const url = String(input);
       calls.push({url, init});
       if (url.endsWith(`/api/v1/profiles/${profileId}/exports`)) {
         exportAttempts += 1;
         return exportAttempts === 1
           ? jsonResponse(428, prepared, secondNonce)
-          : jsonResponse(200, {state: "accepted"}, fifthNonce);
+          : jsonResponse(200, {one_time_token: token, expires_in_seconds: 60}, fifthNonce);
       }
       if (url.endsWith("/api/v1/auth/step-up/passkey/options")) {
         return jsonResponse(200, passkeyOptions(), thirdNonce);
       }
       if (url.endsWith("/api/v1/auth/step-up/passkey/verify")) {
         return jsonResponse(
           200,
           {step_up_grant_id: stepUpGrantId},
           fourthNonce,
         );
@@ -1557,21 +1640,21 @@ describe("owner console browser client", () => {
           method: "POST",
           path: "/api/v1/profiles/{profile_id}/exports",
           pathParams: {profile_id: profileId},
           payload: {
             desired_export: {format: "ttbk", scope: "whole_profile"},
             exact_label: exactLabel,
           },
         },
         stepUp,
       ),
-    ).resolves.toEqual({state: "accepted"});
+    ).resolves.toEqual({one_time_token: token, expires_in_seconds: 60});
 
     expect(stepUp).toHaveBeenCalledOnce();
     expect(calls.map(({url}) => new URL(url).pathname)).toEqual([
       `/api/v1/profiles/${profileId}/exports`,
       "/api/v1/auth/step-up/passkey/options",
       "/api/v1/auth/step-up/passkey/verify",
       `/api/v1/profiles/${profileId}/exports`,
     ]);
     expect(calls.map(({init}) => init?.method)).toEqual([
       "POST",
@@ -1612,27 +1695,27 @@ describe("owner console browser client", () => {
     const idempotencyKey = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b";
     const preparedMutationId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588c";
     const stepUpGrantId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588d";
     const profileId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f";
     const exactLabel = "Cafe\u0301";
     const prepared = {
       code: "step_up_required",
       display_text: `Delete ${exactLabel} exactly.`,
       idempotency_key: idempotencyKey,
       prepared_mutation_id: preparedMutationId,
-      required_assurance: "confirmed",
+      required_assurance: "passkey_verified",
     } as const;
     const fetchImpl: FetchLike = vi.fn(async (input, init) => {
       calls.push({url: String(input), init});
       return calls.length === 1
         ? jsonResponse(428, prepared, secondNonce)
-        : jsonResponse(200, {state: "accepted"}, thirdNonce);
+        : jsonResponse(200, {operation_id: idempotencyKey, state: "executed"}, thirdNonce);
     });
     const client = createAdminApiClient({
       baseOrigin: "http://127.0.0.1:4173",
       fetch: fetchImpl,
       idempotencyKey: () => idempotencyKey,
       initialSession: session(),
       signProof: async () => "proof.signature",
     });
     const stepUp = vi.fn(async (required) => {
       expect(required).toEqual(prepared);
@@ -1642,21 +1725,21 @@ describe("owner console browser client", () => {
     await expect(
       client.mutate(
         {
           method: "DELETE",
           path: "/api/v1/profiles/{profile_id}",
           pathParams: {profile_id: profileId},
           payload: {exact_label: exactLabel},
         },
         stepUp,
       ),
-    ).resolves.toEqual({state: "accepted"});
+    ).resolves.toEqual({operation_id: idempotencyKey, state: "executed"});
 
     expect(stepUp).toHaveBeenCalledOnce();
     expect(calls.map(({url}) => new URL(url).pathname)).toEqual([
       `/api/v1/profiles/${profileId}`,
       `/api/v1/profiles/${profileId}`,
     ]);
     expect(calls.map(({init}) => init?.method)).toEqual(["DELETE", "DELETE"]);
     const bodies = await Promise.all(
       calls.map(({init}) => new Response(init?.body).text()),
     );
@@ -1758,20 +1841,21 @@ describe("owner console browser client", () => {
     });
     const client = createAdminApiClient({
       baseOrigin: "http://127.0.0.1:4173",
       fetch: fetchImpl,
       initialSession: session(),
       signProof: async () => "proof.signature",
     });
 
     const artifact = await client.downloadOneTime(
       "download-token-0000000000000000001",
+      {signal: new AbortController().signal},
     );
 
     expect(Array.from(artifact.bytes)).toEqual(Array.from(bytes));
     expect(artifact.filename).toBe("profile-export.ttbk");
     expect(artifact.mediaType).toBe("application/octet-stream");
 
     expect(calls).toHaveLength(1);
     expect(new URL(calls[0].url).pathname).toBe(
       "/api/v1/downloads/download-token-0000000000000000001",
     );
@@ -1779,20 +1863,71 @@ describe("owner console browser client", () => {
     const headers = new Headers(calls[0].init?.headers);
     expect(headers.get("Authorization")).toBe(`Tuntun ${token}`);
     expect(headers.get("DPoP")).toBe("proof.signature");
     expect(headers.get("Accept")).toBe(
       "application/json, application/octet-stream",
     );
     expect(localStorage.length).toBe(0);
     expect(sessionStorage.length).toBe(0);
   });
 
+  it.each(["activation", "logout"] as const)("propagates scoped download cancellation and permits %s with the fresh nonce", async control => {
+    const scope = new AbortController(); const cancel = vi.fn();
+    const bodyRead = deferred<void>();
+    const response = new Response(new ReadableStream<Uint8Array>({
+      cancel,
+      pull() {bodyRead.resolve();},
+    }, {highWaterMark: 0}), {
+      headers: {"Content-Type": "application/octet-stream", "Content-Disposition": 'attachment; filename="profile-export.ttbk"', "DPoP-Nonce": secondNonce},
+    });
+    const calls: Array<{url: string; init?: RequestInit}> = [];
+    const proofs: LoopbackProofInput[] = [];
+    const privacy = {state: "failed_local_authority", edge_acknowledged: false, local_authority_closed: false,
+      missing_acknowledgements: [], privacy_effects: [], updated_at: "2026-09-20T09:00:00Z"};
+    const client = createAdminApiClient({baseOrigin: "http://127.0.0.1:4173", initialSession: session(),
+      signProof: async input => {proofs.push(input); return "proof.signature";},
+      fetch: async (input, init) => {
+        const url = String(input); calls.push({url, init});
+        if (url.includes("/downloads/")) return response;
+        if (url.endsWith("/privacy/activate")) return jsonResponse(200, privacy, thirdNonce);
+        if (url.endsWith("/auth/logout")) return new Response(null, {status: 204, headers: {"DPoP-Nonce": thirdNonce}});
+        throw new Error("unexpected request");
+      }});
+    const result = client.downloadOneTime(token, {signal: scope.signal}).catch((e: unknown) => e);
+    try {
+      await bodyRead.promise;
+      expect(response.body?.locked).toBe(true);
+      scope.abort("private reason");
+      expect(await result).toMatchObject({message: "download cancelled"});
+      expect(calls[0].init?.signal?.aborted).toBe(true);
+      expect(client.isAuthenticated()).toBe(true);
+      if (control === "activation") await expect(client.activatePrivacyShield()).resolves.toEqual(privacy);
+      else await client.logout();
+      expect(calls).toHaveLength(2);
+      expect(calls.filter(call => call.url.includes("/downloads/"))).toHaveLength(1);
+      expect(proofs.map(proof => proof.proofNonce)).toEqual([initialNonce, secondNonce]);
+      expect(cancel).toHaveBeenCalledOnce();
+      expect(client.isAuthenticated()).toBe(control === "activation");
+    } finally {client.clearSession();}
+  });
+
+  it("keeps the generic 512 MiB bound through scoped facade downloads", async () => {
+    const cancelled = vi.fn();
+    const client = createAdminApiClient({baseOrigin: "http://127.0.0.1:4173", initialSession: session(),
+      signProof: async () => "proof.signature", fetch: async () => new Response(new ReadableStream({cancel: cancelled}), {
+        headers: {"Content-Type": "application/octet-stream", "Content-Disposition": 'attachment; filename="backup.ttbk"',
+          "Content-Length": String(512 * 1024 * 1024 + 1), "DPoP-Nonce": secondNonce},
+      })});
+    await expect(client.downloadOneTime(token, {signal: new AbortController().signal})).rejects.toThrow("download exceeds the fixed byte limit");
+    expect(cancelled).toHaveBeenCalledOnce(); expect(client.isAuthenticated()).toBe(true);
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

## apps/admin/src/api/profile-lifecycle-contract.test.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/api/profile-lifecycle-contract.test.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/profile-lifecycle-contract.test.ts
index e69de29..8be8cba 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/api/profile-lifecycle-contract.test.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/profile-lifecycle-contract.test.ts
@@ -0,0 +1,47 @@
+import {describe, expect, expectTypeOf, it} from "vitest";
+import {requireProfileDeleteResult, requireProfileExportResult, type ProfileDeleteResult} from "./profile-lifecycle-contract";
+
+const operationId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b";
+const exported = {one_time_token: "t".repeat(32), expires_in_seconds: 60};
+const deleted = {operation_id: operationId, state: "executed"};
+
+describe("exact profile lifecycle results", () => {
+  it("returns an executed-only deletion type", () => {
+    const result = requireProfileDeleteResult(deleted);
+    expectTypeOf(result.state).toEqualTypeOf<"executed">();
+    const executed: "executed" = result.state;
+    // @ts-expect-error Validated deletion results cannot represent pending execution.
+    const pending: ProfileDeleteResult = {operation_id: operationId, state: "pending"};
+    expect(executed).toBe("executed");
+    expect(pending.state).toBe("pending");
+  });
+  it("rejects legacy and coerced result fixtures", () => {
+    expect(() => requireProfileExportResult({state: "accepted"})).toThrow();
+    expect(() => requireProfileExportResult({one_time_token: "t".repeat(32), expires_in_seconds: true})).toThrow();
+    expect(() => requireProfileDeleteResult({operation_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b", state: "pending"})).toThrow();
+  });
+  it.each([
+    null, [], true, 1, "export", {},
+    {one_time_token: exported.one_time_token}, {expires_in_seconds: 60},
+    {...exported, extra: true},
+    ...[null, 123, "t".repeat(31), "t".repeat(513), "t".repeat(31) + "=", "t".repeat(31) + "/", "t".repeat(32) + "\n"].map(one_time_token => ({...exported, one_time_token})),
+    ...[null, true, "60", 0, 61, 1.5, Infinity, NaN].map(expires_in_seconds => ({...exported, expires_in_seconds})),
+  ])("rejects invalid export %#", value => {
+    expect(() => requireProfileExportResult(value)).toThrow("profile export response is invalid");
+  });
+  it.each([
+    null, [], true, 1, "delete", {}, {operation_id: operationId}, {state: "executed"},
+    {...deleted, extra: true},
+    ...["pending", "accepted", "confirmed", null, true].map(state => ({...deleted, state})),
+    ...[null, 123, "bad", operationId.toUpperCase(), operationId + "\n", operationId.replaceAll("-", "")].map(operation_id => ({...deleted, operation_id})),
+  ])("rejects invalid deletion %#", value => {
+    expect(() => requireProfileDeleteResult(value)).toThrow("profile delete response is invalid");
+  });
+  it("accepts exact generated results and inclusive token/expiry bounds", () => {
+    for (const length of [32, 512]) for (const expiry of [1, 60]) {
+      const value = {one_time_token: "a_-0".repeat(128).slice(0, length), expires_in_seconds: expiry};
+      expect(requireProfileExportResult(value)).toEqual(value);
+    }
+    expect(requireProfileDeleteResult(deleted)).toEqual(deleted);
+  });
+});
