# profile-lifecycle-browser incremental review final-v3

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
index 1ed99f0..58bf415 100644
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
@@ -294,32 +296,42 @@ export function createAdminApiClient(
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
+  let loginOwnershipRevision = 0;
   let sessionRevision = 0;
+  const intentionallyClearedClients = new Set<TuntunClient>();
   const sessionChangeListeners = new Set<(revision: number) => void>();
 
+  function invalidateLoginOwnership(): number {
+    loginOwnershipRevision += 1;
+    return loginOwnershipRevision;
+  }
+
   function publishSessionChange(): void {
     sessionRevision += 1;
     for (const listener of sessionChangeListeners) listener(sessionRevision);
   }
 
   function handleConcreteClientAuthenticationCleared(
     clearedClient: TuntunClient,
   ): void {
     if (client !== clearedClient) return;
+    if (!intentionallyClearedClients.has(clearedClient)) {
+      invalidateLoginOwnership();
+    }
     client = null;
     proofKey = null;
     publishSessionChange();
   }
 
   function clientFromSession(session: LoopbackSessionView): TuntunClient {
     if (!isOwnerSessionView(session)) {
       throw new TuntunClientProtocolError("owner session is invalid");
     }
     let concreteClient: TuntunClient | null = null;
@@ -415,35 +427,58 @@ export function createAdminApiClient(
   ): Promise<AdminReadViews["backups"]> {
     const requestClient = requireClient();
     let value: unknown;
     try {
       value = await requestClient.read(
         "/api/v1/backups",
         cursor === undefined || cursor === null ? undefined : {query: {cursor}},
       );
     } catch (error) {
       if (client === requestClient && !requestClient.isAuthenticated()) {
+        invalidateLoginOwnership();
         client = null;
         proofKey = null;
         publishSessionChange();
       }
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
+        invalidateLoginOwnership();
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
@@ -455,23 +490,31 @@ export function createAdminApiClient(
       return readBackupPage(cursor);
     },
     async capabilities() {
       const result = await requireClient().read("/api/v1/capabilities");
       if (!isOwnerConsoleCapabilitiesView(result)) {
         throw new TuntunClientProtocolError("capabilities response is invalid");
       }
       return result;
     },
     clearSession() {
+      invalidateLoginOwnership();
       const concreteClient = client;
       const sessionChanged = client !== null || proofKey !== null;
-      concreteClient?.clear();
+      if (concreteClient !== null) {
+        intentionallyClearedClients.add(concreteClient);
+        try {
+          concreteClient.clear();
+        } finally {
+          intentionallyClearedClients.delete(concreteClient);
+        }
+      }
       if (client === concreteClient) {
         client = null;
         proofKey = null;
         if (sessionChanged) publishSessionChange();
       }
     },
     async completeStepUp(required, response = {}) {
       const authenticated = requireClient();
       if (required.required_assurance === "confirmed") {
         const grant = await authenticated.request(
@@ -536,70 +579,99 @@ export function createAdminApiClient(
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
-      const nextProofKey = await createProofKey();
-      const optionsView = await publicJson(LOGIN_OPTIONS_PATH, {});
-      if (!isPasskeyOptionsView(optionsView)) {
-        throw new TuntunClientProtocolError("passkey options are invalid");
-      }
-      const credential = await globalThis.navigator.credentials.get({
-        publicKey: decodePasskeyRequestOptions(
-          optionsView.public_key_options_json_b64,
-        ),
-      });
-      const verified = await publicJson(LOGIN_VERIFY_PATH, {
-        assertion: encodeAssertion(credential),
-        proof_public_key_p256_jwk_b64: await exportProofPublicKey(
-          nextProofKey.publicKey,
-        ),
-      });
-      if (!isOwnerSessionView(verified)) {
-        throw new TuntunClientProtocolError("owner session is invalid");
+      const ownership = invalidateLoginOwnership();
+      const ownsLogin = () => loginOwnershipRevision === ownership;
+      try {
+        const nextProofKey = await createProofKey();
+        if (!ownsLogin()) return;
+        const optionsView = await publicJson(LOGIN_OPTIONS_PATH, {});
+        if (!ownsLogin()) return;
+        if (!isPasskeyOptionsView(optionsView)) {
+          throw new TuntunClientProtocolError("passkey options are invalid");
+        }
+        const credential = await globalThis.navigator.credentials.get({
+          publicKey: decodePasskeyRequestOptions(
+            optionsView.public_key_options_json_b64,
+          ),
+        });
+        if (!ownsLogin()) return;
+        const proofPublicKey = await exportProofPublicKey(nextProofKey.publicKey);
+        if (!ownsLogin()) return;
+        const verified = await publicJson(LOGIN_VERIFY_PATH, {
+          assertion: encodeAssertion(credential),
+          proof_public_key_p256_jwk_b64: proofPublicKey,
+        });
+        if (!ownsLogin()) return;
+        if (!isOwnerSessionView(verified)) {
+          throw new TuntunClientProtocolError("owner session is invalid");
+        }
+        const nextClient = clientFromSession(verified);
+        if (!ownsLogin()) {
+          nextClient.clear();
+          return;
+        }
+        proofKey = nextProofKey;
+        client = nextClient;
+        publishSessionChange();
+      } catch (error) {
+        if (!ownsLogin()) return;
+        throw error;
       }
-      proofKey = nextProofKey;
-      client = clientFromSession(verified);
-      publishSessionChange();
     },
     async logout() {
+      invalidateLoginOwnership();
       const concreteClient = client;
       const sessionChanged = client !== null || proofKey !== null;
+      if (concreteClient !== null) {
+        intentionallyClearedClients.add(concreteClient);
+      }
       try {
         await concreteClient?.logout();
       } finally {
-        concreteClient?.clear();
+        try {
+          concreteClient?.clear();
+        } finally {
+          if (concreteClient !== null) {
+            intentionallyClearedClients.delete(concreteClient);
+          }
+        }
         if (client === concreteClient) {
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
@@ -753,21 +825,21 @@ function runC15Mutation<Result>(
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
@@ -817,21 +889,21 @@ function runC15Mutation<Result>(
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
@@ -1371,21 +1443,22 @@ function isValidAdminRead(key: AdminReadKey, value: unknown): boolean {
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
@@ -1826,26 +1899,31 @@ function isProfileSummaryView(value: unknown): boolean {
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
index 72a1dd5..c173372 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/api/owner-console-client.test.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.test.ts
@@ -108,27 +108,27 @@ function canonicalJson(value: unknown): string {
   if (typeof value === "object" && value !== null) {
     const record = value as Record<string, unknown>;
     return `{${Object.keys(record)
       .sort()
       .map((key) => `${JSON.stringify(key)}:${canonicalJson(record[key])}`)
       .join(",")}}`;
   }
   throw new TypeError("test fixture must be JSON");
 }
 
-function session(): LoopbackSessionView {
+function session(marker = "t"): LoopbackSessionView {
   return {
     absolute_expires_at: "2026-08-27T10:00:00Z",
     access_mode: "loopback",
     csrf_token: null,
     idle_expires_at: "2026-08-27T09:30:00Z",
-    loopback_token: token,
+    loopback_token: marker.repeat(43),
     proof_nonce: initialNonce,
   };
 }
 
 function searchStatusFixture() {
   return {
     actual_cost_micro_sgd: 1_000,
     citation_status: "validated",
     cloud_state: "ONLINE_ALLOWED",
     health: "healthy",
@@ -311,20 +311,213 @@ describe("owner console browser client", () => {
       }),
     );
     expect(new Headers(calls[2].init?.headers).get("Authorization")).toBe(
       `Tuntun ${token}`,
     );
     expect(new Headers(calls[2].init?.headers).get("DPoP")).toBe("proof.signature");
     expect(localStorage.length).toBe(0);
     expect(sessionStorage.length).toBe(0);
   });
 
+  it("keeps a newer same-facade login when an older verification completes late", async () => {
+    Object.defineProperty(window.navigator, "credentials", {
+      configurable: true,
+      value: {get: vi.fn().mockResolvedValue(credential())},
+    });
+    const oldVerification = deferred<Response>();
+    const oldVerificationDispatched = deferred<void>();
+    const authorizationHeaders: string[] = [];
+    let verificationCount = 0;
+    const fetchImpl: FetchLike = vi.fn(async (input, init) => {
+      const url = String(input);
+      if (url.endsWith("/api/v1/auth/login/passkey/options")) {
+        return jsonResponse(200, passkeyOptions());
+      }
+      if (url.endsWith("/api/v1/auth/login/passkey/verify")) {
+        verificationCount += 1;
+        if (verificationCount === 1) {
+          oldVerificationDispatched.resolve();
+          return oldVerification.promise;
+        }
+        return jsonResponse(200, session("u"));
+      }
+      if (url.endsWith("/api/v1/overview")) {
+        authorizationHeaders.push(
+          new Headers(init?.headers).get("Authorization") ?? "",
+        );
+        return jsonResponse(
+          200,
+          {
+            active_profile_count: 0,
+            consent_health: "ok",
+            generated_at: "2026-08-27T09:00:00Z",
+            pending_operation_count: 0,
+            profile_count: 0,
+          },
+          secondNonce,
+        );
+      }
+      throw new Error(`unexpected URL ${url}`);
+    });
+    const client = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: fetchImpl,
+      signProof: async () => "proof.signature",
+    });
+    const revisions: number[] = [];
+    client.subscribeSessionChanges((revision) => revisions.push(revision));
+
+    const oldLogin = client.loginWithPasskey();
+    await oldVerificationDispatched.promise;
+    await client.loginWithPasskey();
+    oldVerification.resolve(jsonResponse(200, session()));
+    await oldLogin;
+    await client.read("overview");
+
+    expect(client.isAuthenticated()).toBe(true);
+    expect(client.sessionRevision()).toBe(1);
+    expect(revisions).toEqual([1]);
+    expect(authorizationHeaders).toEqual([`Tuntun ${"u".repeat(43)}`]);
+  });
+
+  it("stops a signed-out login before the credential prompt after clearSession", async () => {
+    const credentialsGet = vi.fn().mockResolvedValue(credential());
+    Object.defineProperty(window.navigator, "credentials", {
+      configurable: true,
+      value: {get: credentialsGet},
+    });
+    const optionsResponse = deferred<Response>();
+    const optionsDispatched = deferred<void>();
+    const fetchImpl: FetchLike = vi.fn(async (input) => {
+      const url = String(input);
+      if (url.endsWith("/api/v1/auth/login/passkey/options")) {
+        optionsDispatched.resolve();
+        return optionsResponse.promise;
+      }
+      throw new Error(`unexpected URL ${url}`);
+    });
+    const client = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: fetchImpl,
+      signProof: async () => "proof.signature",
+    });
+
+    const login = client.loginWithPasskey();
+    await optionsDispatched.promise;
+    client.clearSession();
+    optionsResponse.resolve(jsonResponse(200, passkeyOptions()));
+    await login;
+
+    expect(credentialsGet).not.toHaveBeenCalled();
+    expect(fetchImpl).toHaveBeenCalledOnce();
+    expect(client.isAuthenticated()).toBe(false);
+    expect(client.sessionRevision()).toBe(0);
+  });
+
+  it("does not install a pending signed-out login after logout is invoked", async () => {
+    Object.defineProperty(window.navigator, "credentials", {
+      configurable: true,
+      value: {get: vi.fn().mockResolvedValue(credential())},
+    });
+    const verification = deferred<Response>();
+    const verificationDispatched = deferred<void>();
+    const fetchImpl: FetchLike = vi.fn(async (input) => {
+      const url = String(input);
+      if (url.endsWith("/api/v1/auth/login/passkey/options")) {
+        return jsonResponse(200, passkeyOptions());
+      }
+      if (url.endsWith("/api/v1/auth/login/passkey/verify")) {
+        verificationDispatched.resolve();
+        return verification.promise;
+      }
+      throw new Error(`unexpected URL ${url}`);
+    });
+    const client = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: fetchImpl,
+      signProof: async () => "proof.signature",
+    });
+
+    const login = client.loginWithPasskey();
+    await verificationDispatched.promise;
+    await client.logout();
+    verification.resolve(jsonResponse(200, session()));
+    await login;
+
+    expect(client.isAuthenticated()).toBe(false);
+    expect(client.sessionRevision()).toBe(0);
+  });
+
+  it.each(["login_first", "logout_first"] as const)(
+    "lets a login started after logout survive when %s completes first",
+    async (completionOrder) => {
+      Object.defineProperty(window.navigator, "credentials", {
+        configurable: true,
+        value: {get: vi.fn().mockResolvedValue(credential())},
+      });
+      const logoutResponse = deferred<Response>();
+      const logoutDispatched = deferred<void>();
+      const verification = deferred<Response>();
+      const verificationDispatched = deferred<void>();
+      const fetchImpl: FetchLike = vi.fn(async (input) => {
+        const url = String(input);
+        if (url.endsWith("/api/v1/auth/logout")) {
+          logoutDispatched.resolve();
+          return logoutResponse.promise;
+        }
+        if (url.endsWith("/api/v1/auth/login/passkey/options")) {
+          return jsonResponse(200, passkeyOptions());
+        }
+        if (url.endsWith("/api/v1/auth/login/passkey/verify")) {
+          verificationDispatched.resolve();
+          return verification.promise;
+        }
+        throw new Error(`unexpected URL ${url}`);
+      });
+      const client = createAdminApiClient({
+        baseOrigin: "http://127.0.0.1:4173",
+        fetch: fetchImpl,
+        initialSession: session(),
+        signProof: async () => "proof.signature",
+      });
+
+      const logout = client.logout();
+      await logoutDispatched.promise;
+      const login = client.loginWithPasskey();
+      await verificationDispatched.promise;
+      const resolveLogout = () =>
+        logoutResponse.resolve(
+          new Response(null, {
+            status: 204,
+            headers: {"Cache-Control": "no-store", "DPoP-Nonce": secondNonce},
+          }),
+        );
+      const resolveLogin = () =>
+        verification.resolve(jsonResponse(200, session("u")));
+      if (completionOrder === "login_first") {
+        resolveLogin();
+        await login;
+        expect(client.isAuthenticated()).toBe(true);
+        resolveLogout();
+        await logout;
+      } else {
+        resolveLogout();
+        await logout;
+        expect(client.isAuthenticated()).toBe(false);
+        resolveLogin();
+        await login;
+      }
+
+      expect(client.isAuthenticated()).toBe(true);
+    },
+  );
+
   it("cancels public login JSON before buffering beyond the byte cap", async () => {
     Object.defineProperty(window, "location", {
       configurable: true,
       value: new URL("http://127.0.0.1:4173/"),
     });
     const encoder = new TextEncoder();
     let wasCancelled = false;
     let pulls = 0;
     const oversizedBody = new ReadableStream<Uint8Array>({
       cancel() {
@@ -1483,20 +1676,103 @@ describe("owner console browser client", () => {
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
@@ -1513,21 +1789,21 @@ describe("owner console browser client", () => {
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
@@ -1557,21 +1833,21 @@ describe("owner console browser client", () => {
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
@@ -1612,27 +1888,27 @@ describe("owner console browser client", () => {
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
@@ -1642,21 +1918,21 @@ describe("owner console browser client", () => {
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
@@ -1758,20 +2034,21 @@ describe("owner console browser client", () => {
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
@@ -1779,20 +2056,71 @@ describe("owner console browser client", () => {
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

## apps/admin/src/profile-lifecycle.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/profile-lifecycle.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/profile-lifecycle.tsx
index e69de29..3531642 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/profile-lifecycle.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/profile-lifecycle.tsx
@@ -0,0 +1,884 @@
+import {
+  useCallback,
+  useEffect,
+  useLayoutEffect,
+  useRef,
+  useState,
+  type KeyboardEvent as ReactKeyboardEvent,
+  type ReactNode,
+} from "react";
+
+import {
+  requireProfileDeleteResult,
+  requireProfileExportResult,
+} from "./api/profile-lifecycle-contract";
+import type {
+  AdminApiClient,
+  AdminReadViews,
+  StepUpRequired,
+} from "./api/owner-console-client";
+import {formatMessage, type Locale} from "./i18n";
+import {
+  createProfileDownloadResource,
+  type ProfileDownloadResource,
+} from "./profile-download";
+
+export type ProfileLifecycleClient = Pick<
+  AdminApiClient,
+  | "profilePage"
+  | "mutate"
+  | "completeStepUp"
+  | "downloadOneTime"
+  | "isAuthenticated"
+  | "sessionRevision"
+  | "subscribeSessionChanges"
+>;
+
+export type ProfileLifecyclePanelProps = {
+  client: ProfileLifecycleClient | null;
+  actionAuthorityFresh: () => boolean;
+  exportAvailable: boolean;
+  deleteAvailable: boolean;
+  privacyBlocked: boolean;
+  invalidationSignal: AbortSignal;
+  initialProfiles?: AdminReadViews["profiles"];
+  locale: Locale;
+  onBusyChange: (busy: boolean) => void;
+  onMutationComplete: (operation: "export" | "delete") => void;
+  preemptiveControls?: ReactNode;
+};
+
+type ProfilePage = AdminReadViews["profiles"];
+type Profile = ProfilePage["profiles"][number];
+type OperationKind = "delete" | "export";
+type OperationStage =
+  | "confirm"
+  | "executing"
+  | "preparing"
+  | "ready"
+  | "review"
+  | "verifying";
+type OperationView = {
+  draft: string;
+  kind: OperationKind;
+  prepared: StepUpRequired | null;
+  profile: Profile;
+  stage: OperationStage;
+};
+type PreparedGate = {
+  client: ProfileLifecycleClient;
+  generation: number;
+  reject: (reason?: unknown) => void;
+  required: StepUpRequired;
+  resolve: (grant: string) => void;
+  revision: number;
+  verificationStarted: boolean;
+};
+type ReadyOwner = {
+  client: ProfileLifecycleClient;
+  generation: number;
+  kind: "export";
+  resource: ProfileDownloadResource;
+  revision: number;
+};
+type PendingFocusRestoration = {
+  epoch: number;
+  forceHeading: boolean;
+  target: HTMLElement | null;
+};
+
+const EMPTY_PAGE_STATE = {
+  cursor: null as string | null,
+  failed: false,
+  history: [] as (string | null)[],
+  page: null as ProfilePage | null,
+  pending: false,
+};
+
+export function ProfileLifecyclePanel({
+  actionAuthorityFresh,
+  client,
+  deleteAvailable,
+  exportAvailable,
+  initialProfiles,
+  invalidationSignal,
+  locale,
+  onBusyChange,
+  onMutationComplete,
+  preemptiveControls,
+  privacyBlocked,
+}: ProfileLifecyclePanelProps): React.ReactElement {
+  const [pageState, setPageState] = useState(() => ({
+    ...EMPTY_PAGE_STATE,
+    page: initialProfiles ?? null,
+    pending: client !== null && initialProfiles === undefined,
+  }));
+  const [operation, setOperation] = useState<OperationView | null>(null);
+  const [status, setStatus] = useState<string | null>(null);
+  const [alert, setAlert] = useState<string | null>(null);
+  const sectionHeadingRef = useRef<HTMLHeadingElement>(null);
+  const dialogRef = useRef<HTMLDivElement>(null);
+  const confirmationRef = useRef<HTMLInputElement>(null);
+  const primaryActionRef = useRef<HTMLButtonElement>(null);
+  const cancelActionRef = useRef<HTMLButtonElement>(null);
+  const openerRef = useRef<HTMLElement | null>(null);
+  const focusRestorationEpochRef = useRef(0);
+  const pendingFocusRestorationRef = useRef<PendingFocusRestoration | null>(null);
+  const pageGenerationRef = useRef(0);
+  const initialContextRef = useRef({
+    client,
+    page: initialProfiles,
+    revision: client?.sessionRevision() ?? 0,
+  });
+  const initialSeedAllowedRef = useRef(true);
+  const observedSignalRef = useRef(invalidationSignal);
+  const operationGenerationRef = useRef(0);
+  const duplicateLockRef = useRef(false);
+  const busyRef = useRef(false);
+  const preparedGateRef = useRef<PreparedGate | null>(null);
+  const executionMayHaveStartedRef = useRef(false);
+  const downloadControllerRef = useRef<AbortController | null>(null);
+  const resourceRef = useRef<ProfileDownloadResource | null>(null);
+  const readyOwnerRef = useRef<ReadyOwner | null>(null);
+  const onBusyChangeRef = useRef(onBusyChange);
+  const onMutationCompleteRef = useRef(onMutationComplete);
+  const currentRef = useRef({
+    actionAuthorityFresh,
+    client,
+    deleteAvailable,
+    exportAvailable,
+    invalidationSignal,
+    privacyBlocked,
+  });
+  currentRef.current = {
+    actionAuthorityFresh,
+    client,
+    deleteAvailable,
+    exportAvailable,
+    invalidationSignal,
+    privacyBlocked,
+  };
+  onBusyChangeRef.current = onBusyChange;
+  onMutationCompleteRef.current = onMutationComplete;
+
+  const setBusy = useCallback((value: boolean) => {
+    if (busyRef.current === value) return;
+    busyRef.current = value;
+    onBusyChangeRef.current(value);
+  }, []);
+
+  const requestFocusRestoration = useCallback((forceHeading = false) => {
+    const target = openerRef.current;
+    openerRef.current = null;
+    if (target === null && !forceHeading) return;
+    const epoch = ++focusRestorationEpochRef.current;
+    pendingFocusRestorationRef.current = {epoch, forceHeading, target};
+  }, []);
+
+  const releaseOwnedResources = useCallback(() => {
+    const preparedGate = preparedGateRef.current;
+    preparedGateRef.current = null;
+    preparedGate?.reject(new Error("profile operation invalidated"));
+    downloadControllerRef.current?.abort();
+    downloadControllerRef.current = null;
+    resourceRef.current?.cancel();
+    resourceRef.current = null;
+    readyOwnerRef.current = null;
+  }, []);
+
+  const invalidateOperation = useCallback(
+    (message?: string) => {
+      const hadOperation = operationGenerationRef.current > 0 &&
+        (duplicateLockRef.current || preparedGateRef.current !== null ||
+          downloadControllerRef.current !== null || resourceRef.current !== null);
+      operationGenerationRef.current += 1;
+      releaseOwnedResources();
+      duplicateLockRef.current = false;
+      executionMayHaveStartedRef.current = false;
+      setBusy(false);
+      setOperation(null);
+      setAlert(null);
+      if (message !== undefined && hadOperation) setStatus(message);
+      requestFocusRestoration();
+    },
+    [releaseOwnedResources, requestFocusRestoration, setBusy],
+  );
+
+  const authorityCurrent = useCallback((
+    expectedClient: ProfileLifecycleClient,
+    revision: number,
+    kind: OperationKind,
+  ) => {
+    const current = currentRef.current;
+    return current.client === expectedClient &&
+      !current.invalidationSignal.aborted &&
+      !current.privacyBlocked &&
+      current.actionAuthorityFresh() &&
+      expectedClient.isAuthenticated() &&
+      expectedClient.sessionRevision() === revision &&
+      (kind === "export" ? current.exportAvailable : current.deleteAvailable);
+  }, []);
+
+  const operationCurrent = useCallback((
+    generation: number,
+    expectedClient: ProfileLifecycleClient,
+    revision: number,
+    kind: OperationKind,
+  ) =>
+    generation === operationGenerationRef.current &&
+    authorityCurrent(expectedClient, revision, kind), [authorityCurrent]);
+
+  const invalidateCurrentAuthorityLoss = useCallback((
+    generation: number,
+    kind: OperationKind,
+  ) => {
+    if (generation !== operationGenerationRef.current) return false;
+    invalidateOperation(
+      executionMayHaveStartedRef.current
+        ? formatMessage(
+            locale,
+            kind === "export"
+              ? "profiles.deliveryFailed"
+              : "profiles.outcomeUnconfirmed",
+          )
+        : undefined,
+    );
+    return true;
+  }, [invalidateOperation, locale]);
+
+  const loadPage = useCallback((
+    cursor: string | null,
+    history: (string | null)[],
+    replaceCurrent = false,
+  ) => {
+    const activeClient = currentRef.current.client;
+    if (
+      activeClient === null ||
+      currentRef.current.invalidationSignal.aborted ||
+      !activeClient.isAuthenticated()
+    ) {
+      setPageState({...EMPTY_PAGE_STATE, failed: true});
+      return;
+    }
+    if (replaceCurrent) initialSeedAllowedRef.current = false;
+    const generation = ++pageGenerationRef.current;
+    const revision = activeClient.sessionRevision();
+    setPageState((value) => replaceCurrent
+      ? {...EMPTY_PAGE_STATE, pending: true}
+      : {...value, failed: false, pending: true});
+    void activeClient.profilePage(cursor).then((page) => {
+      if (
+        generation !== pageGenerationRef.current ||
+        currentRef.current.client !== activeClient ||
+        currentRef.current.invalidationSignal.aborted ||
+        !activeClient.isAuthenticated() ||
+        activeClient.sessionRevision() !== revision
+      ) return;
+      setPageState({cursor, failed: false, history, page, pending: false});
+    }).catch(() => {
+      if (generation !== pageGenerationRef.current) return;
+      setPageState((value) => replaceCurrent
+        ? {...EMPTY_PAGE_STATE, failed: true}
+        : {...value, failed: true, pending: false});
+    });
+  }, []);
+
+  useLayoutEffect(() => {
+    if (
+      client === null ||
+      currentRef.current.invalidationSignal.aborted ||
+      !client.isAuthenticated()
+    ) {
+      pageGenerationRef.current += 1;
+      setPageState({...EMPTY_PAGE_STATE, failed: true});
+      return;
+    }
+    const startingRevision = client.sessionRevision();
+    const unsubscribe = client.subscribeSessionChanges(() => {
+      initialSeedAllowedRef.current = false;
+      pageGenerationRef.current += 1;
+      invalidateOperation();
+      if (client.isAuthenticated() && !currentRef.current.invalidationSignal.aborted) {
+        setPageState({...EMPTY_PAGE_STATE, pending: true});
+        loadPage(null, []);
+      } else {
+        setPageState({...EMPTY_PAGE_STATE, failed: true});
+      }
+    });
+    const useInitialSeed =
+      initialSeedAllowedRef.current &&
+      initialContextRef.current.client === client &&
+      initialContextRef.current.revision === startingRevision &&
+      initialContextRef.current.page !== undefined;
+    if (useInitialSeed) {
+      setPageState({...EMPTY_PAGE_STATE, page: initialContextRef.current.page ?? null});
+    } else {
+      initialSeedAllowedRef.current = false;
+      loadPage(null, []);
+    }
+    return () => {
+      unsubscribe();
+      pageGenerationRef.current += 1;
+    };
+  }, [client, invalidateOperation, loadPage]);
+
+  useEffect(() => {
+    const signalChanged = observedSignalRef.current !== invalidationSignal;
+    observedSignalRef.current = invalidationSignal;
+    const abort = () => {
+      pageGenerationRef.current += 1;
+      setPageState({...EMPTY_PAGE_STATE, failed: true});
+      invalidateOperation();
+    };
+    invalidationSignal.addEventListener("abort", abort, {once: true});
+    if (invalidationSignal.aborted) abort();
+    else if (signalChanged && client?.isAuthenticated()) loadPage(null, []);
+    return () => invalidationSignal.removeEventListener("abort", abort);
+  }, [client, invalidationSignal, invalidateOperation, loadPage]);
+
+  const freshNow = actionAuthorityFresh();
+  const activeCapabilityAvailable = operation === null ||
+    (operation.kind === "export" ? exportAvailable : deleteAvailable);
+  useEffect(() => {
+    if (!freshNow || privacyBlocked || !activeCapabilityAvailable) {
+      const kind = operation?.kind;
+      if (kind !== undefined) {
+        invalidateCurrentAuthorityLoss(operationGenerationRef.current, kind);
+      } else {
+        invalidateOperation();
+      }
+    }
+  }, [
+    activeCapabilityAvailable,
+    freshNow,
+    invalidateCurrentAuthorityLoss,
+    invalidateOperation,
+    operation?.kind,
+    privacyBlocked,
+  ]);
+
+  useEffect(() => () => {
+    pageGenerationRef.current += 1;
+    operationGenerationRef.current += 1;
+    releaseOwnedResources();
+    if (busyRef.current) onBusyChangeRef.current(false);
+    busyRef.current = false;
+  }, [releaseOwnedResources]);
+
+  const operationStage = operation?.stage;
+  useLayoutEffect(() => {
+    const pending = pendingFocusRestorationRef.current;
+    if (pending === null || operation !== null) return;
+    pendingFocusRestorationRef.current = null;
+    if (pending.epoch !== focusRestorationEpochRef.current) return;
+    const openerUsable = pending.target !== null &&
+      pending.target.isConnected &&
+      !pending.target.matches(":disabled") &&
+      pending.target.getAttribute("aria-disabled") !== "true";
+    const target = !pending.forceHeading && openerUsable
+      ? pending.target
+      : sectionHeadingRef.current;
+    if (target === null) return;
+    const active = document.activeElement;
+    if (
+      active instanceof HTMLElement &&
+      active !== document.body &&
+      active.isConnected &&
+      active !== target
+    ) return;
+    target.focus();
+    if (document.activeElement !== target && target !== sectionHeadingRef.current) {
+      sectionHeadingRef.current?.focus();
+    }
+  });
+
+  useLayoutEffect(() => {
+    if (operationStage === undefined) return;
+    if (operationStage === "confirm") {
+      confirmationRef.current?.focus();
+    } else if (operationStage === "review" || operationStage === "ready") {
+      (primaryActionRef.current ?? dialogRef.current)?.focus();
+    } else {
+      (cancelActionRef.current ?? dialogRef.current)?.focus();
+    }
+  }, [operationStage]);
+
+  const openOperation = (
+    event: React.MouseEvent<HTMLButtonElement>,
+    profile: Profile,
+    kind: OperationKind,
+  ) => {
+    if (busyRef.current) return;
+    focusRestorationEpochRef.current += 1;
+    pendingFocusRestorationRef.current = null;
+    openerRef.current = event.currentTarget;
+    setStatus(null);
+    setAlert(null);
+    setOperation({draft: "", kind, prepared: null, profile, stage: "confirm"});
+  };
+
+  const submitOperation = () => {
+    if (
+      operation === null ||
+      operation.stage !== "confirm" ||
+      operation.draft !== operation.profile.display_label ||
+      duplicateLockRef.current
+    ) return;
+    const activeClient = currentRef.current.client;
+    if (activeClient === null) return;
+    const revision = activeClient.sessionRevision();
+    const kind = operation.kind;
+    if (!authorityCurrent(activeClient, revision, kind)) return;
+    duplicateLockRef.current = true;
+    executionMayHaveStartedRef.current = false;
+    const generation = ++operationGenerationRef.current;
+    const profile = operation.profile;
+    setBusy(true);
+    setAlert(null);
+    setStatus(formatMessage(locale, "profiles.preparing"));
+    setOperation((value) => value === null ? null : {...value, stage: "preparing"});
+
+    const request = kind === "export"
+      ? {
+          method: "POST" as const,
+          path: "/api/v1/profiles/{profile_id}/exports" as const,
+          pathParams: {profile_id: profile.profile_id},
+          payload: {
+            desired_export: {format: "ttbk" as const, scope: "whole_profile" as const},
+            exact_label: profile.display_label,
+          },
+        }
+      : {
+          method: "DELETE" as const,
+          path: "/api/v1/profiles/{profile_id}" as const,
+          pathParams: {profile_id: profile.profile_id},
+          payload: {exact_label: profile.display_label},
+        };
+
+    const preparedStep = (required: StepUpRequired) => {
+      if (
+        !operationCurrent(generation, activeClient, revision, kind) ||
+        preparedGateRef.current !== null ||
+        required.required_assurance !== "passkey_verified"
+      ) {
+        return Promise.reject(new Error("profile passkey preparation is invalid"));
+      }
+      return new Promise<string>((resolve, reject) => {
+        preparedGateRef.current = {
+          client: activeClient,
+          generation,
+          reject,
+          required,
+          resolve,
+          revision,
+          verificationStarted: false,
+        };
+        setStatus(null);
+        setOperation((value) =>
+          value === null ? null : {...value, prepared: required, stage: "review"});
+      });
+    };
+
+    void activeClient.mutate<unknown>(request, preparedStep).then(async (rawResult) => {
+      if (generation !== operationGenerationRef.current) return;
+      if (!authorityCurrent(activeClient, revision, kind)) {
+        invalidateCurrentAuthorityLoss(generation, kind);
+        return;
+      }
+      if (!executionMayHaveStartedRef.current) {
+        throw new Error("profile mutation bypassed its prepared grant");
+      }
+      if (kind === "delete") {
+        requireProfileDeleteResult(rawResult);
+        onMutationCompleteRef.current("delete");
+        if (generation !== operationGenerationRef.current) return;
+        if (!authorityCurrent(activeClient, revision, kind)) {
+          invalidateCurrentAuthorityLoss(generation, kind);
+          return;
+        }
+        duplicateLockRef.current = false;
+        setBusy(false);
+        requestFocusRestoration(true);
+        setOperation(null);
+        setStatus(formatMessage(locale, "profiles.deleteExecuted"));
+        loadPage(null, [], true);
+        return;
+      }
+
+      const result = requireProfileExportResult(rawResult);
+      onMutationCompleteRef.current("export");
+      if (generation !== operationGenerationRef.current) return;
+      if (!authorityCurrent(activeClient, revision, kind)) {
+        invalidateCurrentAuthorityLoss(generation, kind);
+        return;
+      }
+      const controller = new AbortController();
+      downloadControllerRef.current = controller;
+      setStatus(formatMessage(locale, "profiles.executing"));
+      let artifact;
+      try {
+        artifact = await activeClient.downloadOneTime(result.one_time_token, {
+          signal: controller.signal,
+        });
+      } catch (error) {
+        if (generation !== operationGenerationRef.current) return;
+        throw error;
+      } finally {
+        if (downloadControllerRef.current === controller) {
+          downloadControllerRef.current = null;
+        }
+      }
+      if (generation !== operationGenerationRef.current) {
+        artifact.bytes.fill(0);
+        return;
+      }
+      if (!authorityCurrent(activeClient, revision, kind)) {
+        artifact.bytes.fill(0);
+        invalidateCurrentAuthorityLoss(generation, kind);
+        return;
+      }
+      const resource = createProfileDownloadResource(artifact, (reason) => {
+        const readyOwner = readyOwnerRef.current;
+        if (
+          resourceRef.current !== resource ||
+          readyOwner?.resource !== resource ||
+          generation !== operationGenerationRef.current
+        ) return;
+        resourceRef.current = null;
+        readyOwnerRef.current = null;
+        if (reason === "expired") {
+          setOperation(null);
+          setStatus(formatMessage(locale, "profiles.downloadExpired"));
+          requestFocusRestoration();
+        } else if (reason === "handed-off") {
+          setOperation(null);
+          setStatus(formatMessage(locale, "profiles.downloadRequested"));
+          requestFocusRestoration();
+        } else if (reason === "error") {
+          setAlert(formatMessage(locale, "profiles.deliveryFailed"));
+        }
+      });
+      resourceRef.current = resource;
+      readyOwnerRef.current = {
+        client: activeClient,
+        generation,
+        kind: "export",
+        resource,
+        revision,
+      };
+      duplicateLockRef.current = false;
+      setBusy(false);
+      setStatus(formatMessage(locale, "profiles.ready"));
+      setOperation((value) => value === null ? null : {...value, stage: "ready"});
+    }).catch(() => {
+      if (generation !== operationGenerationRef.current) return;
+      preparedGateRef.current = null;
+      downloadControllerRef.current = null;
+      duplicateLockRef.current = false;
+      setBusy(false);
+      setOperation(null);
+      setAlert(formatMessage(
+        locale,
+        executionMayHaveStartedRef.current
+          ? kind === "export"
+            ? "profiles.deliveryFailed"
+            : "profiles.outcomeUnconfirmed"
+          : "profiles.operationFailed",
+      ));
+      requestFocusRestoration();
+    });
+  };
+
+  const verifyPasskey = () => {
+    const gate = preparedGateRef.current;
+    const view = operation;
+    if (
+      gate === null ||
+      gate.verificationStarted ||
+      view === null ||
+      view.stage !== "review"
+    ) return;
+    if (!operationCurrent(gate.generation, gate.client, gate.revision, view.kind)) {
+      invalidateOperation();
+      return;
+    }
+    gate.verificationStarted = true;
+    setStatus(formatMessage(locale, "profiles.verifying"));
+    setOperation({...view, stage: "verifying"});
+    void gate.client.completeStepUp(gate.required).then((grant) => {
+      if (preparedGateRef.current !== gate) return;
+      if (!operationCurrent(gate.generation, gate.client, gate.revision, view.kind)) {
+        preparedGateRef.current = null;
+        gate.reject(new Error("profile operation changed during passkey verification"));
+        invalidateCurrentAuthorityLoss(gate.generation, view.kind);
+        return;
+      }
+      executionMayHaveStartedRef.current = true;
+      setStatus(formatMessage(locale, "profiles.executing"));
+      setOperation((value) => value === null ? null : {...value, stage: "executing"});
+      preparedGateRef.current = null;
+      gate.resolve(grant);
+    }).catch((error) => {
+      if (preparedGateRef.current !== gate) return;
+      preparedGateRef.current = null;
+      gate.reject(error);
+    });
+  };
+
+  const cancelOperation = () => {
+    const message = executionMayHaveStartedRef.current
+      ? formatMessage(locale, "profiles.outcomeUnconfirmed")
+      : formatMessage(locale, "profiles.cancelledBeforeExecution");
+    invalidateOperation(message);
+  };
+
+  const handoff = () => {
+    const readyOwner = readyOwnerRef.current;
+    if (readyOwner === null || resourceRef.current !== readyOwner.resource) return;
+    if (readyOwner.generation !== operationGenerationRef.current) {
+      readyOwner.resource.cancel();
+      if (readyOwnerRef.current === readyOwner) readyOwnerRef.current = null;
+      if (resourceRef.current === readyOwner.resource) resourceRef.current = null;
+      return;
+    }
+    if (!authorityCurrent(
+      readyOwner.client,
+      readyOwner.revision,
+      readyOwner.kind,
+    )) {
+      invalidateCurrentAuthorityLoss(readyOwner.generation, readyOwner.kind);
+      return;
+    }
+    try {
+      readyOwner.resource.handoff();
+    } catch {
+      setAlert(formatMessage(locale, "profiles.deliveryFailed"));
+    }
+  };
+
+  const onDialogKeyDown = (event: ReactKeyboardEvent<HTMLDivElement>) => {
+    if (event.key === "Escape") {
+      event.preventDefault();
+      cancelOperation();
+      return;
+    }
+    if (event.key !== "Tab") return;
+    const focusable = [...(dialogRef.current?.querySelectorAll<HTMLElement>(
+      'button:not([disabled]), input:not([disabled]), [href]:not([tabindex="-1"])',
+    ) ?? [])];
+    if (focusable.length === 0) return;
+    const activeIndex = focusable.indexOf(document.activeElement as HTMLElement);
+    const nextIndex = event.shiftKey
+      ? activeIndex <= 0 ? focusable.length - 1 : activeIndex - 1
+      : activeIndex < 0 || activeIndex === focusable.length - 1 ? 0 : activeIndex + 1;
+    event.preventDefault();
+    focusable[nextIndex]?.focus();
+  };
+
+  const controlsDisabled =
+    client === null ||
+    invalidationSignal.aborted ||
+    privacyBlocked ||
+    !freshNow ||
+    !client.isAuthenticated() ||
+    busyRef.current;
+  const page = pageState.page;
+
+  return (
+    <section className="profile-lifecycle" aria-labelledby="profile-data-heading">
+      <header className="profile-lifecycle__header">
+        <div>
+          <p className="page-kicker">{formatMessage(locale, "profiles.kicker")}</p>
+          <h2 id="profile-data-heading" ref={sectionHeadingRef} tabIndex={-1}>
+            {formatMessage(locale, "profiles.kicker")}
+          </h2>
+        </div>
+        <p>{formatMessage(locale, "profiles.sectionCopy")}</p>
+      </header>
+      <p className="profile-lifecycle__warning">
+        {formatMessage(locale, "profiles.exportWarning")}
+      </p>
+
+      {pageState.pending && page === null ? (
+        <p role="status">{formatMessage(locale, "common.loadingOwnerApi")}</p>
+      ) : null}
+      {pageState.failed && page === null ? (
+        <p className="profile-lifecycle__unavailable">
+          {formatMessage(locale, "profiles.unavailable")}
+        </p>
+      ) : null}
+      {page !== null && page.profiles.length === 0 ? (
+        <p>{formatMessage(locale, "profiles.empty")}</p>
+      ) : null}
+      {page !== null && page.profiles.length > 0 ? (
+        <ul className="profile-lifecycle__list">
+          {page.profiles.map((profile) => (
+            <li key={profile.profile_id} className="profile-lifecycle__row">
+              <div>
+                <strong>{profile.display_label}</strong>
+                <span>{profile.profile_class}</span>
+              </div>
+              <div className="profile-lifecycle__actions">
+                {exportAvailable ? (
+                  <button
+                    type="button"
+                    disabled={controlsDisabled}
+                    onClick={(event) => openOperation(event, profile, "export")}
+                  >
+                    {formatMessage(locale, "profiles.export")}
+                  </button>
+                ) : null}
+                {deleteAvailable ? (
+                  <button
+                    className="profile-lifecycle__delete"
+                    type="button"
+                    disabled={controlsDisabled}
+                    onClick={(event) => openOperation(event, profile, "delete")}
+                  >
+                    {formatMessage(locale, "profiles.delete")}
+                  </button>
+                ) : null}
+              </div>
+            </li>
+          ))}
+        </ul>
+      ) : null}
+
+      {page !== null ? (
+        <nav className="profile-lifecycle__paging" aria-label={formatMessage(locale, "profiles.pagination")}>
+          <button
+            type="button"
+            disabled={pageState.pending || pageState.cursor === null}
+            onClick={() => {
+              invalidateOperation();
+              loadPage(null, []);
+            }}
+          >{formatMessage(locale, "profiles.first")}</button>
+          <button
+            type="button"
+            disabled={pageState.pending || pageState.history.length === 0}
+            onClick={() => {
+              invalidateOperation();
+              const previous = pageState.history.at(-1) ?? null;
+              loadPage(previous, pageState.history.slice(0, -1));
+            }}
+          >{formatMessage(locale, "profiles.back")}</button>
+          <button
+            type="button"
+            disabled={pageState.pending || page.next_cursor === null}
+            onClick={() => {
+              invalidateOperation();
+              if (page.next_cursor !== null) {
+                loadPage(
+                  page.next_cursor,
+                  [...pageState.history, pageState.cursor].slice(-32),
+                );
+              }
+            }}
+          >{formatMessage(locale, "profiles.next")}</button>
+        </nav>
+      ) : null}
+      {pageState.failed && page !== null ? (
+        <p role="alert">{formatMessage(locale, "profiles.loadFailed")}</p>
+      ) : null}
+      {privacyBlocked ? <p>{formatMessage(locale, "profiles.privacyBlocked")}</p> : null}
+      {status !== null ? <p role="status">{status}</p> : null}
+      {alert !== null ? <p role="alert">{alert}</p> : null}
+
+      {operation !== null ? (
+        <div className="profile-lifecycle__backdrop">
+          <div
+            aria-labelledby="profile-operation-heading"
+            aria-modal="true"
+            className="profile-lifecycle__dialog"
+            onKeyDown={onDialogKeyDown}
+            ref={dialogRef}
+            role="dialog"
+            tabIndex={-1}
+          >
+            <p className="page-kicker">{operation.profile.display_label}</p>
+            <h3 id="profile-operation-heading">
+              {formatMessage(
+                locale,
+                operation.kind === "export" ? "profiles.export" : "profiles.delete",
+              )}
+            </h3>
+            <p>
+              {formatMessage(
+                locale,
+                operation.kind === "export"
+                  ? "profiles.exportConsequence"
+                  : "profiles.deleteConsequence",
+              )}
+            </p>
+            {operation.stage === "confirm" ? (
+              <div className="profile-lifecycle__confirmation">
+                <label htmlFor="profile-exact-label">
+                  {formatMessage(locale, "profiles.confirmExactLabel")}
+                </label>
+                <input
+                  aria-describedby="profile-exact-label-hint"
+                  autoComplete="off"
+                  id="profile-exact-label"
+                  onChange={(event) => setOperation({...operation, draft: event.target.value})}
+                  ref={confirmationRef}
+                  spellCheck={false}
+                  value={operation.draft}
+                />
+                <small id="profile-exact-label-hint">
+                  {formatMessage(locale, "profiles.confirmExactLabelHint")}
+                </small>
+              </div>
+            ) : null}
+            {operation.prepared !== null ? (
+              <div className="profile-lifecycle__review">
+                <strong>{formatMessage(locale, "profiles.preparedReview")}</strong>
+                <p>{operation.prepared.display_text}</p>
+              </div>
+            ) : null}
+            {operation.kind === "export" ? (
+              <p className="profile-lifecycle__warning">
+                {formatMessage(locale, "profiles.exportWarning")}
+              </p>
+            ) : null}
+            {preemptiveControls !== undefined && preemptiveControls !== null ? (
+              <div className="profile-lifecycle__preemptive-controls">
+                {preemptiveControls}
+              </div>
+            ) : null}
+            <div className="profile-lifecycle__dialog-actions">
+              {operation.stage === "confirm" ? (
+                <button
+                  ref={primaryActionRef}
+                  type="button"
+                  disabled={operation.draft !== operation.profile.display_label}
+                  onClick={submitOperation}
+                >
+                  {formatMessage(
+                    locale,
+                    operation.kind === "export"
+                      ? "profiles.prepareExport"
+                      : "profiles.prepareDelete",
+                  )}
+                </button>
+              ) : null}
+              {operation.stage === "review" ? (
+                <button ref={primaryActionRef} type="button" onClick={verifyPasskey}>
+                  {formatMessage(locale, "profiles.verifyPasskey")}
+                </button>
+              ) : null}
+              {operation.stage === "ready" ? (
+                <button ref={primaryActionRef} type="button" onClick={handoff}>
+                  {formatMessage(locale, "profiles.saveEncryptedCopy")}
+                </button>
+              ) : null}
+              <button ref={cancelActionRef} type="button" onClick={cancelOperation}>
+                {formatMessage(locale, "action.cancel")}
+              </button>
+            </div>
+          </div>
+        </div>
+      ) : null}
+    </section>
+  );
+}

## apps/admin/src/profile-lifecycle.test.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/profile-lifecycle.test.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/profile-lifecycle.test.tsx
index e69de29..61c4b7b 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/profile-lifecycle.test.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/profile-lifecycle.test.tsx
@@ -0,0 +1,995 @@
+import {act, cleanup, fireEvent, render, screen, waitFor, within} from "@testing-library/react";
+import {StrictMode} from "react";
+import {afterEach, beforeEach, describe, expect, it, vi} from "vitest";
+
+import type {StepUpRequired} from "./api/owner-console-client";
+import {
+  ProfileLifecyclePanel,
+  type ProfileLifecycleClient,
+  type ProfileLifecyclePanelProps,
+} from "./profile-lifecycle";
+
+const PROFILE_ID = "11111111-1111-4111-8111-111111111111";
+const OPERATION_ID = "22222222-2222-4222-8222-222222222222";
+const TOKEN = "download_token_000000000000000001";
+const exactLabel = "Cafe\u0301  किरण";
+const prepared = {
+  code: "step_up_required" as const,
+  display_text: "Delete <img src=x onerror=alert(1)> only after review",
+  idempotency_key: "33333333-3333-4333-8333-333333333333",
+  prepared_mutation_id: "44444444-4444-4444-8444-444444444444",
+  required_assurance: "passkey_verified" as const,
+};
+
+const firstPage = {
+  next_cursor: "cursor-two",
+  profiles: [
+    {
+      active: true,
+      consent_health: "ok" as const,
+      display_label: exactLabel,
+      profile_class: "adult" as const,
+      profile_id: PROFILE_ID,
+      updated_at: "2026-09-20T00:00:00Z",
+    },
+  ],
+};
+
+type Harness = {
+  client: ProfileLifecycleClient;
+  completeStepUp: ReturnType<typeof vi.fn>;
+  downloadOneTime: ReturnType<typeof vi.fn>;
+  mutate: ReturnType<typeof vi.fn>;
+  profilePage: ReturnType<typeof vi.fn>;
+  publishSession: () => void;
+  setAuthenticated: (value: boolean) => void;
+};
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
+function createHarness(
+  mutateImplementation: (
+    request: unknown,
+    stepUp: (required: StepUpRequired) => Promise<string>,
+  ) => Promise<unknown>,
+): Harness {
+  let authenticated = true;
+  let revision = 7;
+  let sessionListener: ((revision: number) => void) | undefined;
+  const completeStepUp = vi.fn(async () => "grant-for-this-operation");
+  const downloadOneTime = vi.fn(async (_token: string, options?: {signal?: AbortSignal}) => {
+    if (options?.signal?.aborted) throw options.signal.reason;
+    return {
+      bytes: new Uint8Array([9, 8, 7]),
+      filename: "profile-export.ttbk",
+      mediaType: "application/octet-stream" as const,
+    };
+  });
+  const mutate = vi.fn(mutateImplementation);
+  const profilePage = vi.fn(async () => firstPage);
+  return {
+    client: {
+      completeStepUp,
+      downloadOneTime,
+      isAuthenticated: () => authenticated,
+      mutate: mutate as ProfileLifecycleClient["mutate"],
+      profilePage,
+      sessionRevision: () => revision,
+      subscribeSessionChanges: (listener) => {
+        sessionListener = listener;
+        return () => {
+          if (sessionListener === listener) sessionListener = undefined;
+        };
+      },
+    },
+    completeStepUp,
+    downloadOneTime,
+    mutate,
+    profilePage,
+    publishSession: () => {
+      revision += 1;
+      sessionListener?.(revision);
+    },
+    setAuthenticated: (value) => {
+      authenticated = value;
+    },
+  };
+}
+
+function props(
+  harness: Harness,
+  overrides: Partial<ProfileLifecyclePanelProps> = {},
+): ProfileLifecyclePanelProps {
+  return {
+    actionAuthorityFresh: () => true,
+    client: harness.client,
+    deleteAvailable: true,
+    exportAvailable: true,
+    initialProfiles: firstPage,
+    invalidationSignal: new AbortController().signal,
+    locale: "en",
+    onBusyChange: vi.fn(),
+    onMutationComplete: vi.fn(),
+    privacyBlocked: false,
+    ...overrides,
+  };
+}
+
+async function openAndConfirm(
+  action: "Delete profile" | "Export encrypted copy",
+  label = exactLabel,
+) {
+  fireEvent.click(screen.getByRole("button", {name: action}));
+  const dialog = screen.getByRole("dialog");
+  const input = within(dialog).getByRole("textbox", {
+    name: "Type the exact profile label",
+  });
+  fireEvent.change(input, {target: {value: label}});
+  return dialog;
+}
+
+describe("ProfileLifecyclePanel", () => {
+  const createObjectURL = vi.fn(() => "blob:profile-export");
+  const revokeObjectURL = vi.fn();
+
+  beforeEach(() => {
+    createObjectURL.mockClear();
+    revokeObjectURL.mockClear();
+    Object.defineProperties(URL, {
+      createObjectURL: {configurable: true, value: createObjectURL},
+      revokeObjectURL: {configurable: true, value: revokeObjectURL},
+    });
+  });
+
+  afterEach(() => {
+    cleanup();
+    vi.restoreAllMocks();
+  });
+
+  it("runs one prepared passkey export and reports browser handoff without retaining the token", async () => {
+    const bytes = new Uint8Array([9, 8, 7]);
+    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
+    const harness = createHarness(async (_request, stepUp) => {
+      await stepUp(prepared);
+      return {expires_in_seconds: 60, one_time_token: TOKEN};
+    });
+    harness.downloadOneTime.mockResolvedValueOnce({
+      bytes,
+      filename: "profile-export.ttbk",
+      mediaType: "application/octet-stream",
+    });
+    const onMutationComplete = vi.fn();
+    const view = props(harness, {onMutationComplete});
+    render(<ProfileLifecyclePanel {...view} />);
+
+    expect(screen.getByRole("heading", {name: "Profile data"})).toBeVisible();
+    const dialog = await openAndConfirm("Export encrypted copy");
+    const prepare = within(dialog).getByRole("button", {name: "Prepare encrypted export"});
+    fireEvent.click(prepare);
+    fireEvent.click(prepare);
+
+    expect(harness.mutate).toHaveBeenCalledOnce();
+    expect(await within(dialog).findByText(prepared.display_text)).toBeVisible();
+    expect(within(dialog).queryByRole("img")).not.toBeInTheDocument();
+    fireEvent.click(within(dialog).getByRole("button", {name: "Verify passkey and continue"}));
+
+    await waitFor(() => expect(harness.completeStepUp).toHaveBeenCalledOnce());
+    await waitFor(() => expect(harness.downloadOneTime).toHaveBeenCalledOnce());
+    expect(harness.downloadOneTime).toHaveBeenCalledWith(
+      TOKEN,
+      expect.objectContaining({signal: expect.any(AbortSignal)}),
+    );
+    expect(bytes).toEqual(new Uint8Array([0, 0, 0]));
+    expect(onMutationComplete).toHaveBeenCalledWith("export");
+    expect(document.body.textContent).not.toContain(TOKEN);
+
+    fireEvent.click(await within(dialog).findByRole("button", {name: "Save encrypted copy"}));
+    expect(click).toHaveBeenCalledOnce();
+    await waitFor(() =>
+      expect(screen.getByRole("status")).toHaveTextContent(
+        "Download requested — check your browser.",
+      ),
+    );
+    expect(screen.queryByText(/Saved/u)).not.toBeInTheDocument();
+  });
+
+  it("publishes deletion only after this operation releases its prepared passkey grant", async () => {
+    const harness = createHarness(async (_request, stepUp) => {
+      await stepUp(prepared);
+      return {operation_id: OPERATION_ID, state: "executed"};
+    });
+    const onMutationComplete = vi.fn();
+    render(<ProfileLifecyclePanel {...props(harness, {onMutationComplete})} />);
+
+    const dialog = await openAndConfirm("Delete profile");
+    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare profile deletion"}));
+    fireEvent.click(await within(dialog).findByRole("button", {name: "Verify passkey and continue"}));
+
+    await waitFor(() => expect(onMutationComplete).toHaveBeenCalledWith("delete"));
+    expect(screen.getByRole("status")).toHaveTextContent("Profile deletion completed.");
+  });
+
+  it("rejects a direct result that bypasses the operation challenge and grant release", async () => {
+    const harness = createHarness(async () => ({
+      operation_id: OPERATION_ID,
+      state: "executed",
+    }));
+    const onMutationComplete = vi.fn();
+    render(<ProfileLifecyclePanel {...props(harness, {onMutationComplete})} />);
+
+    const dialog = await openAndConfirm("Delete profile");
+    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare profile deletion"}));
+
+    expect(await screen.findByRole("alert")).toHaveTextContent(
+      "failed before execution",
+    );
+    expect(onMutationComplete).not.toHaveBeenCalled();
+    expect(harness.completeStepUp).not.toHaveBeenCalled();
+  });
+
+  it("rejects weaker-than-passkey prepared assurance", async () => {
+    const harness = createHarness(async (_request, stepUp) => {
+      await stepUp({...prepared, required_assurance: "confirmed"});
+      return {operation_id: OPERATION_ID, state: "executed"};
+    });
+    render(<ProfileLifecyclePanel {...props(harness)} />);
+
+    const dialog = await openAndConfirm("Delete profile");
+    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare profile deletion"}));
+
+    expect(await screen.findByRole("alert")).toHaveTextContent("failed before execution");
+    expect(harness.completeStepUp).not.toHaveBeenCalled();
+  });
+
+  it("requires byte-for-byte labels including combining characters and whitespace", async () => {
+    const harness = createHarness(async () => ({}));
+    render(<ProfileLifecyclePanel {...props(harness)} />);
+    const dialog = await openAndConfirm("Delete profile");
+    const input = within(dialog).getByRole("textbox", {name: "Type the exact profile label"});
+    const prepare = within(dialog).getByRole("button", {name: "Prepare profile deletion"});
+
+    fireEvent.change(input, {target: {value: "Café किरण"}});
+    expect(prepare).toBeDisabled();
+    fireEvent.change(input, {target: {value: ` ${exactLabel} `}});
+    expect(prepare).toBeDisabled();
+    fireEvent.change(input, {target: {value: exactLabel}});
+    expect(prepare).toBeEnabled();
+  });
+
+  it("pages with cursor fidelity and clears an open selection on First, Back, and Next", async () => {
+    const secondPage = {
+      next_cursor: null,
+      profiles: [{...firstPage.profiles[0], display_label: "दूसरा", profile_id: OPERATION_ID}],
+    };
+    const harness = createHarness(async () => ({}));
+    harness.profilePage
+      .mockResolvedValueOnce(secondPage)
+      .mockResolvedValueOnce(firstPage)
+      .mockResolvedValueOnce(secondPage)
+      .mockResolvedValueOnce(firstPage);
+    render(<ProfileLifecyclePanel {...props(harness)} />);
+
+    await openAndConfirm("Export encrypted copy");
+    fireEvent.click(screen.getByRole("button", {name: "Next"}));
+    await waitFor(() => expect(harness.profilePage).toHaveBeenCalledWith("cursor-two"));
+    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
+    expect(await screen.findByText("दूसरा")).toBeVisible();
+    fireEvent.click(screen.getByRole("button", {name: "Back"}));
+    await waitFor(() => expect(harness.profilePage).toHaveBeenCalledWith(null));
+    fireEvent.click(screen.getByRole("button", {name: "Next"}));
+    await screen.findByText("दूसरा");
+    fireEvent.click(screen.getByRole("button", {name: "First"}));
+    await waitFor(() => expect(harness.profilePage).toHaveBeenLastCalledWith(null));
+  });
+
+  it("distinguishes an unavailable profile source from an empty household", () => {
+    const harness = createHarness(async () => ({}));
+    const {unmount} = render(
+      <ProfileLifecyclePanel {...props(harness, {client: null, initialProfiles: undefined})} />,
+    );
+    expect(screen.getByText(/Profile data is unavailable/u)).toBeVisible();
+
+    unmount();
+    render(
+      <ProfileLifecyclePanel
+        {...props(harness, {initialProfiles: {next_cursor: null, profiles: []}})}
+      />,
+    );
+    expect(screen.getByText("No profiles returned by Core.")).toBeVisible();
+  });
+
+  it("bounds opaque previous cursor history to 32 entries", async () => {
+    const harness = createHarness(async () => ({}));
+    harness.profilePage.mockImplementation(async (cursor?: string | null) => {
+      const current = cursor === null || cursor === undefined
+        ? 0
+        : Number(cursor.replace("cursor-", ""));
+      return {
+        next_cursor: current < 33 ? `cursor-${current + 1}` : null,
+        profiles: [{
+          ...firstPage.profiles[0],
+          display_label: `page-${current}`,
+          profile_id: `${String(current).padStart(8, "0")}-1111-4111-8111-111111111111`,
+        }],
+      };
+    });
+    render(
+      <ProfileLifecyclePanel
+        {...props(harness, {
+          initialProfiles: {...firstPage, next_cursor: "cursor-1"},
+        })}
+      />,
+    );
+
+    for (let index = 1; index <= 33; index += 1) {
+      fireEvent.click(screen.getByRole("button", {name: "Next"}));
+      await screen.findByText(`page-${index}`);
+    }
+    for (let index = 32; index >= 1; index -= 1) {
+      fireEvent.click(screen.getByRole("button", {name: "Back"}));
+      await screen.findByText(`page-${index}`);
+    }
+
+    expect(screen.getByRole("button", {name: "Back"})).toBeDisabled();
+    expect(screen.getByRole("button", {name: "First"})).toBeEnabled();
+  });
+
+  it("invalidates stale work on same-facade session replacement and parent abort", async () => {
+    let resolvePage: ((page: typeof firstPage) => void) | undefined;
+    const harness = createHarness(async () => ({}));
+    harness.profilePage.mockImplementationOnce(
+      () => new Promise((resolve) => { resolvePage = resolve; }),
+    );
+    const controller = new AbortController();
+    render(
+      <ProfileLifecyclePanel
+        {...props(harness, {initialProfiles: undefined, invalidationSignal: controller.signal})}
+      />,
+    );
+    act(() => {
+      harness.setAuthenticated(false);
+      harness.publishSession();
+      controller.abort();
+      resolvePage?.(firstPage);
+    });
+
+    await waitFor(() => expect(screen.getByText(/unavailable/u)).toBeVisible());
+    expect(screen.queryByText(exactLabel)).not.toBeInTheDocument();
+  });
+
+  it("aborts a scoped download and wipes a late artifact after freshness is lost", async () => {
+    let fresh = true;
+    let resolveDownload: ((artifact: {bytes: Uint8Array; filename: string; mediaType: "application/octet-stream"}) => void) | undefined;
+    const bytes = new Uint8Array([4, 5, 6]);
+    const harness = createHarness(async (_request, stepUp) => {
+      await stepUp(prepared);
+      return {expires_in_seconds: 60, one_time_token: TOKEN};
+    });
+    harness.downloadOneTime.mockImplementationOnce(
+      () => new Promise((resolve) => { resolveDownload = resolve; }),
+    );
+    const initial = props(harness, {actionAuthorityFresh: () => fresh});
+    const {rerender} = render(<ProfileLifecyclePanel {...initial} />);
+    const dialog = await openAndConfirm("Export encrypted copy");
+    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare encrypted export"}));
+    fireEvent.click(await within(dialog).findByRole("button", {name: "Verify passkey and continue"}));
+    await waitFor(() => expect(harness.downloadOneTime).toHaveBeenCalledOnce());
+    const downloadSignal = harness.downloadOneTime.mock.calls[0][1].signal as AbortSignal;
+
+    fresh = false;
+    rerender(<ProfileLifecyclePanel {...initial} />);
+    expect(downloadSignal.aborted).toBe(true);
+    await act(async () => {
+      resolveDownload?.({bytes, filename: "profile-export.ttbk", mediaType: "application/octet-stream"});
+      await Promise.resolve();
+    });
+    expect(bytes).toEqual(new Uint8Array([0, 0, 0]));
+    expect(createObjectURL).not.toHaveBeenCalled();
+  });
+
+  it("suppresses a passkey completion after freshness is lost", async () => {
+    let fresh = true;
+    let resolvePasskey: ((grant: string) => void) | undefined;
+    const harness = createHarness(async (_request, stepUp) => {
+      await stepUp(prepared);
+      return {operation_id: OPERATION_ID, state: "executed"};
+    });
+    harness.completeStepUp.mockImplementationOnce(
+      () => new Promise((resolve) => { resolvePasskey = resolve; }),
+    );
+    const onMutationComplete = vi.fn();
+    const initial = props(harness, {
+      actionAuthorityFresh: () => fresh,
+      onMutationComplete,
+    });
+    const {rerender} = render(<ProfileLifecyclePanel {...initial} />);
+    const dialog = await openAndConfirm("Delete profile");
+    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare profile deletion"}));
+    fireEvent.click(await within(dialog).findByRole("button", {name: "Verify passkey and continue"}));
+    await waitFor(() => expect(harness.completeStepUp).toHaveBeenCalledOnce());
+
+    fresh = false;
+    rerender(<ProfileLifecyclePanel {...initial} />);
+    await act(async () => {
+      resolvePasskey?.("late-grant");
+      await Promise.resolve();
+    });
+
+    expect(onMutationComplete).not.toHaveBeenCalled();
+    expect(screen.queryByText("Profile deletion completed.")).not.toBeInTheDocument();
+  });
+
+  it("rejects the prepared promise promptly when cancelled during an unresolved passkey", async () => {
+    let preparedRejected = false;
+    const neverSettles = new Promise<string>(() => undefined);
+    const harness = createHarness(async (_request, stepUp) => {
+      try {
+        await stepUp(prepared);
+      } catch {
+        preparedRejected = true;
+        throw new Error("prepared gate rejected");
+      }
+      return {operation_id: OPERATION_ID, state: "executed"};
+    });
+    harness.completeStepUp.mockReturnValueOnce(neverSettles);
+    const onBusyChange = vi.fn();
+    render(<ProfileLifecyclePanel {...props(harness, {onBusyChange})} />);
+    const dialog = await openAndConfirm("Delete profile");
+    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare profile deletion"}));
+    fireEvent.click(await within(dialog).findByRole("button", {name: "Verify passkey and continue"}));
+    await waitFor(() => expect(harness.completeStepUp).toHaveBeenCalledOnce());
+
+    fireEvent.click(within(dialog).getByRole("button", {name: "Cancel"}));
+
+    await waitFor(() => expect(preparedRejected).toBe(true));
+    expect(onBusyChange).toHaveBeenNthCalledWith(1, true);
+    expect(onBusyChange).toHaveBeenLastCalledWith(false);
+    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
+  });
+
+  it("revokes ready export instead of handing off after freshness expires without rerender", async () => {
+    let fresh = true;
+    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
+    const harness = createHarness(async (_request, stepUp) => {
+      await stepUp(prepared);
+      return {expires_in_seconds: 60, one_time_token: TOKEN};
+    });
+    render(
+      <ProfileLifecyclePanel
+        {...props(harness, {actionAuthorityFresh: () => fresh})}
+      />,
+    );
+    const dialog = await openAndConfirm("Export encrypted copy");
+    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare encrypted export"}));
+    fireEvent.click(await within(dialog).findByRole("button", {name: "Verify passkey and continue"}));
+    const save = await within(dialog).findByRole("button", {name: "Save encrypted copy"});
+
+    fresh = false;
+    fireEvent.click(save);
+
+    expect(click).not.toHaveBeenCalled();
+    expect(revokeObjectURL).toHaveBeenCalledOnce();
+    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
+  });
+
+  it("revokes ready export when its capability is removed", async () => {
+    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
+    const harness = createHarness(async (_request, stepUp) => {
+      await stepUp(prepared);
+      return {expires_in_seconds: 60, one_time_token: TOKEN};
+    });
+    const initial = props(harness);
+    const {rerender} = render(<ProfileLifecyclePanel {...initial} />);
+    const dialog = await openAndConfirm("Export encrypted copy");
+    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare encrypted export"}));
+    fireEvent.click(await within(dialog).findByRole("button", {name: "Verify passkey and continue"}));
+    await within(dialog).findByRole("button", {name: "Save encrypted copy"});
+
+    rerender(<ProfileLifecyclePanel {...initial} exportAvailable={false} />);
+
+    expect(click).not.toHaveBeenCalled();
+    expect(revokeObjectURL).toHaveBeenCalledOnce();
+    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
+  });
+
+  it("settles the current delete when freshness is lost before its result", async () => {
+    let fresh = true;
+    let resolveMutation: ((result: unknown) => void) | undefined;
+    const harness = createHarness(async (_request, stepUp) => {
+      await stepUp(prepared);
+      return new Promise((resolve) => { resolveMutation = resolve; });
+    });
+    const onBusyChange = vi.fn();
+    const onMutationComplete = vi.fn();
+    render(
+      <ProfileLifecyclePanel
+        {...props(harness, {
+          actionAuthorityFresh: () => fresh,
+          onBusyChange,
+          onMutationComplete,
+        })}
+      />,
+    );
+    const dialog = await openAndConfirm("Delete profile");
+    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare profile deletion"}));
+    fireEvent.click(await within(dialog).findByRole("button", {name: "Verify passkey and continue"}));
+    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Executing"));
+
+    fresh = false;
+    await act(async () => {
+      resolveMutation?.({operation_id: OPERATION_ID, state: "executed"});
+      await Promise.resolve();
+    });
+
+    expect(onMutationComplete).not.toHaveBeenCalled();
+    expect(onBusyChange).toHaveBeenLastCalledWith(false);
+    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
+    expect(screen.getByRole("status")).toHaveTextContent("outcome is unconfirmed");
+  });
+
+  it("settles the current download and wipes late bytes after freshness loss without rerender", async () => {
+    let fresh = true;
+    let resolveDownload: ((artifact: {bytes: Uint8Array; filename: string; mediaType: "application/octet-stream"}) => void) | undefined;
+    const bytes = new Uint8Array([7, 7, 7]);
+    const harness = createHarness(async (_request, stepUp) => {
+      await stepUp(prepared);
+      return {expires_in_seconds: 60, one_time_token: TOKEN};
+    });
+    harness.downloadOneTime.mockImplementationOnce(
+      () => new Promise((resolve) => { resolveDownload = resolve; }),
+    );
+    const onBusyChange = vi.fn();
+    render(
+      <ProfileLifecyclePanel
+        {...props(harness, {
+          actionAuthorityFresh: () => fresh,
+          onBusyChange,
+        })}
+      />,
+    );
+    const dialog = await openAndConfirm("Export encrypted copy");
+    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare encrypted export"}));
+    fireEvent.click(await within(dialog).findByRole("button", {name: "Verify passkey and continue"}));
+    await waitFor(() => expect(harness.downloadOneTime).toHaveBeenCalledOnce());
+
+    fresh = false;
+    await act(async () => {
+      resolveDownload?.({bytes, filename: "profile-export.ttbk", mediaType: "application/octet-stream"});
+      await Promise.resolve();
+    });
+
+    expect(bytes).toEqual(new Uint8Array([0, 0, 0]));
+    expect(createObjectURL).not.toHaveBeenCalled();
+    expect(onBusyChange).toHaveBeenLastCalledWith(false);
+    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
+    expect(screen.getByRole("status")).toHaveTextContent("delivery did not complete");
+  });
+
+  it("does not publish delete completion after its callback invalidates ownership", async () => {
+    const controller = new AbortController();
+    const harness = createHarness(async (_request, stepUp) => {
+      await stepUp(prepared);
+      return {operation_id: OPERATION_ID, state: "executed"};
+    });
+    const onMutationComplete = vi.fn(() => controller.abort());
+    render(
+      <ProfileLifecyclePanel
+        {...props(harness, {
+          invalidationSignal: controller.signal,
+          onMutationComplete,
+        })}
+      />,
+    );
+    const dialog = await openAndConfirm("Delete profile");
+    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare profile deletion"}));
+    fireEvent.click(await within(dialog).findByRole("button", {name: "Verify passkey and continue"}));
+
+    await waitFor(() => expect(onMutationComplete).toHaveBeenCalledOnce());
+    expect(screen.queryByText("Profile deletion completed.")).not.toBeInTheDocument();
+    expect(harness.profilePage).not.toHaveBeenCalled();
+  });
+
+  it("reports an unconfirmed outcome when cancelled after grant release", async () => {
+    let resolveMutation: ((result: unknown) => void) | undefined;
+    const harness = createHarness(async (_request, stepUp) => {
+      await stepUp(prepared);
+      return new Promise((resolve) => { resolveMutation = resolve; });
+    });
+    const onMutationComplete = vi.fn();
+    render(<ProfileLifecyclePanel {...props(harness, {onMutationComplete})} />);
+    const dialog = await openAndConfirm("Delete profile");
+    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare profile deletion"}));
+    fireEvent.click(await within(dialog).findByRole("button", {name: "Verify passkey and continue"}));
+    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Executing"));
+    fireEvent.click(within(dialog).getByRole("button", {name: "Cancel"}));
+
+    expect(screen.getByRole("status")).toHaveTextContent("outcome is unconfirmed");
+    await act(async () => {
+      resolveMutation?.({operation_id: OPERATION_ID, state: "executed"});
+      await Promise.resolve();
+    });
+    expect(onMutationComplete).not.toHaveBeenCalled();
+  });
+
+  it("does not let an obsolete delete completion clear a newer operation", async () => {
+    let resolveMutation: ((result: unknown) => void) | undefined;
+    const harness = createHarness(async (_request, stepUp) => {
+      await stepUp(prepared);
+      return new Promise((resolve) => { resolveMutation = resolve; });
+    });
+    const onMutationComplete = vi.fn();
+    render(<ProfileLifecyclePanel {...props(harness, {onMutationComplete})} />);
+
+    const deleteDialog = await openAndConfirm("Delete profile");
+    fireEvent.click(within(deleteDialog).getByRole("button", {name: "Prepare profile deletion"}));
+    fireEvent.click(await within(deleteDialog).findByRole("button", {name: "Verify passkey and continue"}));
+    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Executing"));
+    fireEvent.click(within(deleteDialog).getByRole("button", {name: "Cancel"}));
+
+    const exportDialog = await openAndConfirm("Export encrypted copy");
+    await act(async () => {
+      resolveMutation?.({operation_id: OPERATION_ID, state: "executed"});
+      await Promise.resolve();
+    });
+
+    expect(exportDialog).toBeInTheDocument();
+    expect(within(exportDialog).getByRole("textbox", {
+      name: "Type the exact profile label",
+    })).toHaveValue(exactLabel);
+    expect(onMutationComplete).not.toHaveBeenCalled();
+  });
+
+  it("aborts the download and wipes late bytes on unmount", async () => {
+    let resolveDownload: ((artifact: {bytes: Uint8Array; filename: string; mediaType: "application/octet-stream"}) => void) | undefined;
+    const bytes = new Uint8Array([6, 6, 6]);
+    const harness = createHarness(async (_request, stepUp) => {
+      await stepUp(prepared);
+      return {expires_in_seconds: 60, one_time_token: TOKEN};
+    });
+    harness.downloadOneTime.mockImplementationOnce(
+      () => new Promise((resolve) => { resolveDownload = resolve; }),
+    );
+    const {unmount} = render(<ProfileLifecyclePanel {...props(harness)} />);
+    const dialog = await openAndConfirm("Export encrypted copy");
+    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare encrypted export"}));
+    fireEvent.click(await within(dialog).findByRole("button", {name: "Verify passkey and continue"}));
+    await waitFor(() => expect(harness.downloadOneTime).toHaveBeenCalledOnce());
+    const signal = harness.downloadOneTime.mock.calls[0][1].signal as AbortSignal;
+
+    unmount();
+    expect(signal.aborted).toBe(true);
+    await act(async () => {
+      resolveDownload?.({bytes, filename: "profile-export.ttbk", mediaType: "application/octet-stream"});
+      await Promise.resolve();
+    });
+    expect(bytes).toEqual(new Uint8Array([0, 0, 0]));
+    expect(createObjectURL).not.toHaveBeenCalled();
+  });
+
+  it("revokes a ready link immediately when privacy state changes", async () => {
+    const harness = createHarness(async (_request, stepUp) => {
+      await stepUp(prepared);
+      return {expires_in_seconds: 60, one_time_token: TOKEN};
+    });
+    const initial = props(harness);
+    const {rerender} = render(<ProfileLifecyclePanel {...initial} />);
+    const dialog = await openAndConfirm("Export encrypted copy");
+    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare encrypted export"}));
+    fireEvent.click(await within(dialog).findByRole("button", {name: "Verify passkey and continue"}));
+    await within(dialog).findByRole("button", {name: "Save encrypted copy"});
+
+    rerender(<ProfileLifecyclePanel {...initial} privacyBlocked />);
+    expect(revokeObjectURL).toHaveBeenCalledOnce();
+    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
+  });
+
+  it("never writes profile data to browser storage, history, or logs", async () => {
+    const setItem = vi.spyOn(Storage.prototype, "setItem");
+    const pushState = vi.spyOn(history, "pushState");
+    const replaceState = vi.spyOn(history, "replaceState");
+    const log = vi.spyOn(console, "log").mockImplementation(() => undefined);
+    const harness = createHarness(async () => ({}));
+    render(<ProfileLifecyclePanel {...props(harness)} />);
+
+    const dialog = await openAndConfirm("Export encrypted copy");
+    fireEvent.keyDown(dialog, {key: "Escape"});
+
+    expect(setItem).not.toHaveBeenCalled();
+    expect(pushState).not.toHaveBeenCalled();
+    expect(replaceState).not.toHaveBeenCalled();
+    expect(log).not.toHaveBeenCalled();
+  });
+
+  it("cancels before grant release, traps focus, restores focus, and supports Escape", async () => {
+    const harness = createHarness(async (_request, stepUp) => {
+      await stepUp(prepared);
+      return {operation_id: OPERATION_ID, state: "executed"};
+    });
+    render(<ProfileLifecyclePanel {...props(harness)} />);
+    const opener = screen.getByRole("button", {name: "Delete profile"});
+    fireEvent.click(opener);
+    const dialog = screen.getByRole("dialog");
+    const input = within(dialog).getByRole("textbox", {name: "Type the exact profile label"});
+    expect(input).toHaveFocus();
+    fireEvent.keyDown(dialog, {key: "Tab", shiftKey: true});
+    expect(within(dialog).getByRole("button", {name: "Cancel"})).toHaveFocus();
+    fireEvent.keyDown(dialog, {key: "Tab"});
+    expect(input).toHaveFocus();
+    fireEvent.keyDown(dialog, {key: "Escape"});
+    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
+    await waitFor(() => expect(opener).toHaveFocus());
+
+    const nextDialog = await openAndConfirm("Delete profile");
+    fireEvent.click(within(nextDialog).getByRole("button", {name: "Prepare profile deletion"}));
+    await within(nextDialog).findByText(prepared.display_text);
+    fireEvent.click(within(nextDialog).getByRole("button", {name: "Cancel"}));
+    expect(await screen.findByRole("status")).toHaveTextContent("Cancelled before execution.");
+  });
+
+  it("keeps actual focus inside the dialog through every operation stage", async () => {
+    let beginPreparation: (() => void) | undefined;
+    let resolvePasskey: ((grant: string) => void) | undefined;
+    let resolveDownload: ((artifact: {bytes: Uint8Array; filename: string; mediaType: "application/octet-stream"}) => void) | undefined;
+    const preparation = new Promise<void>((resolve) => { beginPreparation = resolve; });
+    const harness = createHarness(async (_request, stepUp) => {
+      await preparation;
+      await stepUp(prepared);
+      return {expires_in_seconds: 60, one_time_token: TOKEN};
+    });
+    harness.completeStepUp.mockImplementationOnce(
+      () => new Promise((resolve) => { resolvePasskey = resolve; }),
+    );
+    harness.downloadOneTime.mockImplementationOnce(
+      () => new Promise((resolve) => { resolveDownload = resolve; }),
+    );
+    render(<ProfileLifecyclePanel {...props(harness)} />);
+    const dialog = await openAndConfirm("Export encrypted copy");
+    const prepare = within(dialog).getByRole("button", {name: "Prepare encrypted export"});
+    prepare.focus();
+    fireEvent.click(prepare);
+    await waitFor(() => expect(within(dialog).getByRole("button", {name: "Cancel"})).toHaveFocus());
+
+    await act(async () => {
+      beginPreparation?.();
+      await Promise.resolve();
+    });
+    const verify = await within(dialog).findByRole("button", {name: "Verify passkey and continue"});
+    expect(verify).toHaveFocus();
+    fireEvent.click(verify);
+    await waitFor(() => expect(within(dialog).getByRole("button", {name: "Cancel"})).toHaveFocus());
+
+    await act(async () => {
+      resolvePasskey?.("grant-for-this-operation");
+      await Promise.resolve();
+    });
+    await waitFor(() => expect(harness.downloadOneTime).toHaveBeenCalledOnce());
+    expect(within(dialog).getByRole("button", {name: "Cancel"})).toHaveFocus();
+
+    await act(async () => {
+      resolveDownload?.({
+        bytes: new Uint8Array([1]),
+        filename: "profile-export.ttbk",
+        mediaType: "application/octet-stream",
+      });
+      await Promise.resolve();
+    });
+    const save = await within(dialog).findByRole("button", {name: "Save encrypted copy"});
+    expect(save).toHaveFocus();
+    fireEvent.keyDown(save, {key: "Tab"});
+    expect(within(dialog).getByRole("button", {name: "Cancel"})).toHaveFocus();
+    fireEvent.keyDown(document.activeElement as Element, {key: "Tab", shiftKey: true});
+    expect(save).toHaveFocus();
+    fireEvent.keyDown(save, {key: "Escape"});
+    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
+  });
+
+  it.each(["empty", "failure"] as const)(
+    "clears a continuation page and focuses its heading while the post-delete refresh ends in %s",
+    async (outcome) => {
+      const continuationLabel = "Continuation target";
+      const continuationPage = {
+        next_cursor: "cursor-three",
+        profiles: [{
+          ...firstPage.profiles[0],
+          display_label: continuationLabel,
+          profile_id: OPERATION_ID,
+        }],
+      };
+      const oldFirstRequest = deferred<typeof firstPage>();
+      const refresh = deferred<{next_cursor: null; profiles: []}>();
+      const harness = createHarness(async (_request, stepUp) => {
+        await stepUp(prepared);
+        return {operation_id: OPERATION_ID, state: "executed"};
+      });
+      harness.profilePage
+        .mockResolvedValueOnce(continuationPage)
+        .mockImplementationOnce(() => oldFirstRequest.promise)
+        .mockImplementationOnce(() => refresh.promise);
+      render(<ProfileLifecyclePanel {...props(harness)} />);
+
+      fireEvent.click(screen.getByRole("button", {name: "Next"}));
+      expect(await screen.findByText(continuationLabel)).toBeVisible();
+      fireEvent.click(screen.getByRole("button", {name: "First"}));
+      await waitFor(() => expect(harness.profilePage).toHaveBeenCalledTimes(2));
+
+      const dialog = await openAndConfirm("Delete profile", continuationLabel);
+      fireEvent.click(within(dialog).getByRole("button", {name: "Prepare profile deletion"}));
+      fireEvent.click(await within(dialog).findByRole("button", {name: "Verify passkey and continue"}));
+
+      expect(await screen.findByText("Profile deletion completed.")).toBeVisible();
+      await waitFor(() => expect(harness.profilePage).toHaveBeenCalledTimes(3));
+      expect(harness.profilePage.mock.calls.map(([cursor]) => cursor)).toEqual([
+        "cursor-two",
+        null,
+        null,
+      ]);
+      const heading = screen.getByRole("heading", {name: "Profile data"});
+      expect(heading).toHaveFocus();
+      expect(screen.queryByText(continuationLabel)).not.toBeInTheDocument();
+      expect(screen.queryByRole("button", {name: "Delete profile"})).not.toBeInTheDocument();
+      expect(screen.queryByRole("navigation", {name: "Profile pages"})).not.toBeInTheDocument();
+
+      await act(async () => {
+        oldFirstRequest.resolve(firstPage);
+        await oldFirstRequest.promise;
+      });
+      expect(screen.queryByText(exactLabel)).not.toBeInTheDocument();
+      expect(heading).toHaveFocus();
+
+      await act(async () => {
+        if (outcome === "empty") refresh.resolve({next_cursor: null, profiles: []});
+        else refresh.reject(new Error("synthetic post-delete refresh failure"));
+        await refresh.promise.catch(() => undefined);
+      });
+      if (outcome === "empty") {
+        expect(screen.getByText("No profiles returned by Core.")).toBeVisible();
+        const paging = screen.getByRole("navigation", {name: "Profile pages"});
+        expect(within(paging).getByRole("button", {name: "First"})).toBeDisabled();
+        expect(within(paging).getByRole("button", {name: "Back"})).toBeDisabled();
+        expect(within(paging).getByRole("button", {name: "Next"})).toBeDisabled();
+      } else {
+        expect(screen.getByText(/Profile data is unavailable/u)).toBeVisible();
+        expect(screen.queryByRole("navigation", {name: "Profile pages"})).not.toBeInTheDocument();
+      }
+      expect(screen.queryByText(continuationLabel)).not.toBeInTheDocument();
+      expect(screen.queryByText(exactLabel)).not.toBeInTheDocument();
+      expect(screen.queryByRole("button", {name: "Delete profile"})).not.toBeInTheDocument();
+      expect(heading).toHaveFocus();
+    },
+  );
+
+  it("restores focus after commit when cancelling while the opener is disabled", async () => {
+    const preparation = deferred<void>();
+    const harness = createHarness(async (_request, stepUp) => {
+      await preparation.promise;
+      await stepUp(prepared);
+      return {operation_id: OPERATION_ID, state: "executed"};
+    });
+    render(<ProfileLifecyclePanel {...props(harness)} />);
+    const opener = screen.getByRole("button", {name: "Delete profile"});
+    const dialog = await openAndConfirm("Delete profile");
+    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare profile deletion"}));
+    expect(opener).toBeDisabled();
+    fireEvent.click(within(dialog).getByRole("button", {name: "Cancel"}));
+
+    await waitFor(() => expect(opener).toBeEnabled());
+    expect(opener).toHaveFocus();
+    await act(async () => preparation.resolve());
+  });
+
+  it("does not let a stale restoration steal focus from a newer dialog or user-selected control", async () => {
+    const harness = createHarness(async () => ({}));
+    render(<ProfileLifecyclePanel {...props(harness)} />);
+
+    const firstDialog = await openAndConfirm("Delete profile");
+    fireEvent.click(within(firstDialog).getByRole("button", {name: "Cancel"}));
+    const exportOpener = screen.getByRole("button", {name: "Export encrypted copy"});
+    fireEvent.click(exportOpener);
+    const secondDialog = screen.getByRole("dialog");
+    const input = within(secondDialog).getByRole("textbox", {
+      name: "Type the exact profile label",
+    });
+    await act(async () => Promise.resolve());
+    expect(input).toHaveFocus();
+
+    const selectedControl = screen.getByRole("button", {name: "Next"});
+    selectedControl.focus();
+    fireEvent.click(within(secondDialog).getByRole("button", {name: "Cancel"}));
+    expect(selectedControl).toHaveFocus();
+    await act(async () => Promise.resolve());
+    expect(selectedControl).toHaveFocus();
+  });
+
+  it("consumes the initial seed once when parent invalidation removes it after deletion", async () => {
+    const refreshedPage = {
+      next_cursor: null,
+      profiles: [{...firstPage.profiles[0], display_label: "refreshed profile"}],
+    };
+    const harness = createHarness(async (_request, stepUp) => {
+      await stepUp(prepared);
+      return {operation_id: OPERATION_ID, state: "executed"};
+    });
+    harness.profilePage.mockResolvedValue(refreshedPage);
+    const firstSignal = new AbortController();
+    const base = props(harness, {invalidationSignal: firstSignal.signal});
+    const view = {
+      rerender: undefined as ReturnType<typeof render>["rerender"] | undefined,
+    };
+    const onMutationComplete = vi.fn(() => {
+      view.rerender?.(
+        <ProfileLifecyclePanel
+          {...base}
+          initialProfiles={undefined}
+          onMutationComplete={onMutationComplete}
+        />,
+      );
+    });
+    const rendered = render(
+      <ProfileLifecyclePanel {...base} onMutationComplete={onMutationComplete} />,
+    );
+    view.rerender = rendered.rerender;
+    const dialog = await openAndConfirm("Delete profile");
+    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare profile deletion"}));
+    fireEvent.click(await within(dialog).findByRole("button", {name: "Verify passkey and continue"}));
+
+    expect(await screen.findByText("refreshed profile")).toBeVisible();
+    expect(harness.profilePage).toHaveBeenCalledOnce();
+    expect(harness.profilePage).toHaveBeenCalledWith(null);
+
+    act(() => firstSignal.abort());
+    const nextSignal = new AbortController();
+    rendered.rerender(
+      <ProfileLifecyclePanel
+        {...base}
+        initialProfiles={undefined}
+        invalidationSignal={nextSignal.signal}
+        onMutationComplete={onMutationComplete}
+      />,
+    );
+    expect(await screen.findByText("refreshed profile")).toBeVisible();
+    expect(harness.profilePage).toHaveBeenCalledTimes(2);
+    expect(screen.queryByText(exactLabel)).not.toBeInTheDocument();
+  });
+
+  it("does not turn an initial seed into a live page request during Strict Mode replay", () => {
+    const harness = createHarness(async () => ({}));
+
+    render(
+      <StrictMode>
+        <ProfileLifecyclePanel {...props(harness)} />
+      </StrictMode>,
+    );
+
+    expect(screen.getByText((_content, element) =>
+      element?.tagName === "STRONG" && element.textContent === exactLabel,
+    )).toBeVisible();
+    expect(harness.profilePage).not.toHaveBeenCalled();
+  });
+
+  it("hides unavailable mutations and disables current controls when authority is blocked", () => {
+    const harness = createHarness(async () => ({}));
+    const {rerender} = render(
+      <ProfileLifecyclePanel
+        {...props(harness, {deleteAvailable: false, exportAvailable: false})}
+      />,
+    );
+    expect(screen.queryByRole("button", {name: "Delete profile"})).not.toBeInTheDocument();
+    expect(screen.queryByRole("button", {name: "Export encrypted copy"})).not.toBeInTheDocument();
+
+    rerender(
+      <ProfileLifecyclePanel
+        {...props(harness, {actionAuthorityFresh: () => false, privacyBlocked: true})}
+      />,
+    );
+    expect(screen.getByRole("button", {name: "Delete profile"})).toBeDisabled();
+    expect(screen.getByRole("button", {name: "Export encrypted copy"})).toBeDisabled();
+  });
+});

## apps/admin/src/profile-download.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/profile-download.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/profile-download.ts
index e69de29..45fe109 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/profile-download.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/profile-download.ts
@@ -0,0 +1,88 @@
+import type {OwnerDownloadArtifact} from "./api/owner-console-client";
+
+export const PROFILE_DOWNLOAD_FILENAME = "profile-export.ttbk";
+export const PROFILE_DOWNLOAD_MEDIA_TYPE = "application/octet-stream";
+export const PROFILE_DOWNLOAD_MAX_BYTES = 2_097_152;
+export const PROFILE_DOWNLOAD_LIFETIME_MS = 60_000;
+
+export type ProfileDownloadInvalidationReason =
+  | "cancelled"
+  | "error"
+  | "expired"
+  | "handed-off";
+
+export type ProfileDownloadResource = Readonly<{
+  filename: typeof PROFILE_DOWNLOAD_FILENAME;
+  handoff: () => void;
+  mediaType: typeof PROFILE_DOWNLOAD_MEDIA_TYPE;
+  cancel: () => void;
+  url: string;
+}>;
+
+export function createProfileDownloadResource(
+  artifact: OwnerDownloadArtifact,
+  onInvalidated: (reason: ProfileDownloadInvalidationReason) => void =
+    () => undefined,
+): ProfileDownloadResource {
+  if (
+    artifact.filename !== PROFILE_DOWNLOAD_FILENAME ||
+    artifact.mediaType !== PROFILE_DOWNLOAD_MEDIA_TYPE
+  ) {
+    throw new Error("profile export metadata is invalid");
+  }
+  if (
+    !(artifact.bytes instanceof Uint8Array) ||
+    artifact.bytes.byteLength < 1 ||
+    artifact.bytes.byteLength > PROFILE_DOWNLOAD_MAX_BYTES
+  ) {
+    throw new Error("profile export bytes are invalid");
+  }
+
+  const blobBytes = new Uint8Array(artifact.bytes.byteLength);
+  blobBytes.set(artifact.bytes);
+  const blob = new Blob([blobBytes.buffer], {type: PROFILE_DOWNLOAD_MEDIA_TYPE});
+  artifact.bytes.fill(0);
+  blobBytes.fill(0);
+  const url = URL.createObjectURL(blob);
+  let active = true;
+  let timer: ReturnType<typeof setTimeout> | null = null;
+
+  const cleanup = (reason: ProfileDownloadInvalidationReason) => {
+    if (!active) return;
+    active = false;
+    if (timer !== null) {
+      clearTimeout(timer);
+      timer = null;
+    }
+    try {
+      URL.revokeObjectURL(url);
+      onInvalidated(reason);
+    } catch {
+      onInvalidated("error");
+    }
+  };
+
+  timer = setTimeout(() => cleanup("expired"), PROFILE_DOWNLOAD_LIFETIME_MS);
+
+  return {
+    cancel: () => cleanup("cancelled"),
+    filename: PROFILE_DOWNLOAD_FILENAME,
+    handoff() {
+      if (!active) throw new Error("profile export download is no longer ready");
+      const anchor = document.createElement("a");
+      anchor.download = PROFILE_DOWNLOAD_FILENAME;
+      anchor.href = url;
+      anchor.rel = "noopener";
+      try {
+        anchor.click();
+      } catch (error) {
+        cleanup("error");
+        throw error;
+      }
+      if (timer !== null) clearTimeout(timer);
+      timer = setTimeout(() => cleanup("handed-off"), 0);
+    },
+    mediaType: PROFILE_DOWNLOAD_MEDIA_TYPE,
+    url,
+  };
+}

## apps/admin/src/profile-download.test.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/profile-download.test.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/profile-download.test.ts
index e69de29..3c1be54 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/profile-download.test.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/profile-download.test.ts
@@ -0,0 +1,195 @@
+import {afterEach, beforeEach, describe, expect, it, vi} from "vitest";
+
+import {
+  PROFILE_DOWNLOAD_FILENAME,
+  PROFILE_DOWNLOAD_MEDIA_TYPE,
+  PROFILE_DOWNLOAD_MAX_BYTES,
+  createProfileDownloadResource,
+} from "./profile-download";
+
+describe("profile download resource", () => {
+  const createObjectURL = vi.fn(() => "blob:profile-export");
+  const revokeObjectURL = vi.fn();
+
+  beforeEach(() => {
+    vi.useFakeTimers();
+    createObjectURL.mockClear();
+    revokeObjectURL.mockClear();
+    Object.defineProperties(URL, {
+      createObjectURL: {configurable: true, value: createObjectURL},
+      revokeObjectURL: {configurable: true, value: revokeObjectURL},
+    });
+  });
+
+  afterEach(() => {
+    vi.useRealTimers();
+    vi.restoreAllMocks();
+  });
+
+  it.each([
+    {filename: "other.ttbk", mediaType: PROFILE_DOWNLOAD_MEDIA_TYPE},
+    {filename: PROFILE_DOWNLOAD_FILENAME, mediaType: "application/json"},
+  ])("rejects wrong artifact metadata before allocating a Blob", (metadata) => {
+    const blob = vi.spyOn(globalThis, "Blob");
+
+    expect(() =>
+      createProfileDownloadResource({
+        bytes: new Uint8Array([1]),
+        filename: metadata.filename,
+        mediaType: metadata.mediaType as "application/octet-stream",
+      }),
+    ).toThrow("profile export metadata is invalid");
+    expect(blob).not.toHaveBeenCalled();
+    expect(createObjectURL).not.toHaveBeenCalled();
+  });
+
+  it.each([0, PROFILE_DOWNLOAD_MAX_BYTES + 1])(
+    "rejects %i artifact bytes before allocating a Blob",
+    (size) => {
+      const blob = vi.spyOn(globalThis, "Blob");
+
+      expect(() =>
+        createProfileDownloadResource({
+          bytes: new Uint8Array(size),
+          filename: PROFILE_DOWNLOAD_FILENAME,
+          mediaType: PROFILE_DOWNLOAD_MEDIA_TYPE,
+        }),
+      ).toThrow("profile export bytes are invalid");
+      expect(blob).not.toHaveBeenCalled();
+      expect(createObjectURL).not.toHaveBeenCalled();
+    },
+  );
+
+  it.each([1, PROFILE_DOWNLOAD_MAX_BYTES])(
+    "accepts the %i-byte boundary and wipes the source after Blob ownership",
+    (size) => {
+      const bytes = new Uint8Array(size).fill(7);
+      const resource = createProfileDownloadResource({
+        bytes,
+        filename: PROFILE_DOWNLOAD_FILENAME,
+        mediaType: PROFILE_DOWNLOAD_MEDIA_TYPE,
+      });
+
+      expect(resource.url).toBe("blob:profile-export");
+      expect(bytes.every((byte) => byte === 0)).toBe(true);
+      expect(createObjectURL).toHaveBeenCalledOnce();
+
+      resource.cancel();
+    },
+  );
+
+  it("revokes once when cancelled and remains idempotent after expiry", () => {
+    const resource = createProfileDownloadResource({
+      bytes: new Uint8Array([1]),
+      filename: PROFILE_DOWNLOAD_FILENAME,
+      mediaType: PROFILE_DOWNLOAD_MEDIA_TYPE,
+    });
+
+    resource.cancel();
+    resource.cancel();
+    vi.advanceTimersByTime(60_000);
+
+    expect(revokeObjectURL).toHaveBeenCalledOnce();
+    expect(revokeObjectURL).toHaveBeenCalledWith("blob:profile-export");
+  });
+
+  it("expires after 60 seconds and reports invalidation", () => {
+    const onInvalidated = vi.fn();
+    createProfileDownloadResource(
+      {
+        bytes: new Uint8Array([1]),
+        filename: PROFILE_DOWNLOAD_FILENAME,
+        mediaType: PROFILE_DOWNLOAD_MEDIA_TYPE,
+      },
+      onInvalidated,
+    );
+
+    vi.advanceTimersByTime(59_999);
+    expect(revokeObjectURL).not.toHaveBeenCalled();
+    vi.advanceTimersByTime(1);
+
+    expect(revokeObjectURL).toHaveBeenCalledOnce();
+    expect(onInvalidated).toHaveBeenCalledWith("expired");
+  });
+
+  it("hands the fixed download to an anchor and revokes after the click task", () => {
+    const click = vi
+      .spyOn(HTMLAnchorElement.prototype, "click")
+      .mockImplementation(() => undefined);
+    const resource = createProfileDownloadResource({
+      bytes: new Uint8Array([1]),
+      filename: PROFILE_DOWNLOAD_FILENAME,
+      mediaType: PROFILE_DOWNLOAD_MEDIA_TYPE,
+    });
+
+    resource.handoff();
+
+    expect(click).toHaveBeenCalledOnce();
+    const clickedAnchor = click.mock.instances[0] as unknown as HTMLAnchorElement;
+    expect(clickedAnchor?.download).toBe(PROFILE_DOWNLOAD_FILENAME);
+    expect(clickedAnchor?.href).toBe("blob:profile-export");
+    expect(clickedAnchor?.target).toBe("");
+    expect(vi.getTimerCount()).toBe(1);
+    expect(revokeObjectURL).not.toHaveBeenCalled();
+    vi.runOnlyPendingTimers();
+    expect(revokeObjectURL).toHaveBeenCalledOnce();
+  });
+
+  it("cleans the URL when the browser click throws and never reports handoff", () => {
+    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {
+      throw new Error("click failed");
+    });
+    const onInvalidated = vi.fn();
+    const resource = createProfileDownloadResource(
+      {
+        bytes: new Uint8Array([1]),
+        filename: PROFILE_DOWNLOAD_FILENAME,
+        mediaType: PROFILE_DOWNLOAD_MEDIA_TYPE,
+      },
+      onInvalidated,
+    );
+
+    expect(() => resource.handoff()).toThrow("click failed");
+    expect(revokeObjectURL).toHaveBeenCalledOnce();
+    expect(onInvalidated).toHaveBeenCalledWith("error");
+    expect(onInvalidated).not.toHaveBeenCalledWith("handed-off");
+  });
+
+  it("wipes source bytes and retains no URL when object URL creation throws", () => {
+    createObjectURL.mockImplementationOnce(() => {
+      throw new Error("URL failed");
+    });
+    const bytes = new Uint8Array([9, 8, 7]);
+
+    expect(() =>
+      createProfileDownloadResource({
+        bytes,
+        filename: PROFILE_DOWNLOAD_FILENAME,
+        mediaType: PROFILE_DOWNLOAD_MEDIA_TYPE,
+      }),
+    ).toThrow("URL failed");
+    expect([...bytes]).toEqual([0, 0, 0]);
+    expect(revokeObjectURL).not.toHaveBeenCalled();
+  });
+
+  it("drops its retained URL and reports an error when revocation throws", () => {
+    revokeObjectURL.mockImplementationOnce(() => {
+      throw new Error("revoke failed");
+    });
+    const onInvalidated = vi.fn();
+    const resource = createProfileDownloadResource(
+      {
+        bytes: new Uint8Array([1]),
+        filename: PROFILE_DOWNLOAD_FILENAME,
+        mediaType: PROFILE_DOWNLOAD_MEDIA_TYPE,
+      },
+      onInvalidated,
+    );
+
+    expect(() => resource.cancel()).not.toThrow();
+    resource.cancel();
+    expect(revokeObjectURL).toHaveBeenCalledOnce();
+    expect(onInvalidated).toHaveBeenCalledOnce();
+    expect(onInvalidated).toHaveBeenCalledWith("error");
+  });
+});

## apps/admin/src/i18n.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/i18n.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.ts
index 6238279..ab02d5d 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/i18n.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.ts
@@ -219,20 +219,55 @@ const englishMessages = {
   "privacyEffect.p3": "Camera outcomes",
   "privacyEffect.p4": "Room media display",
   "privacyEffect.p5": "Private AI, desktop, robot",
   "privacyEffect.p6": "Remote plugin",
   "privacyEffect.sharedDisplayProjection": "Shared display projection",
   "privacyEffect.stateAcknowledged": "acknowledged",
   "privacyEffect.stateAuthorityRevoked": "authority revoked",
   "privacyEffect.statePhysicallyVerified": "physically verified",
   "privacyEffect.stateStopRequested": "stop requested",
   "privacyEffect.stateUnverified": "unverified",
+  "profiles.back": "Back",
+  "profiles.cancelledBeforeExecution": "Cancelled before execution.",
+  "profiles.confirmExactLabel": "Type the exact profile label",
+  "profiles.confirmExactLabelHint": "This text is matched exactly, including spaces and accents.",
+  "profiles.delete": "Delete profile",
+  "profiles.deleteConsequence": "This permanently deletes the selected profile after passkey verification.",
+  "profiles.deleteExecuted": "Profile deletion completed.",
+  "profiles.deliveryFailed": "Encrypted export delivery did not complete; export execution may have completed.",
+  "profiles.downloadExpired": "The encrypted download link expired. Start a new export to try again.",
+  "profiles.downloadRequested": "Download requested — check your browser.",
+  "profiles.empty": "No profiles returned by Core.",
+  "profiles.executing": "Executing the prepared profile action…",
+  "profiles.export": "Export encrypted copy",
+  "profiles.exportConsequence": "This creates one encrypted whole-profile export for browser handoff.",
+  "profiles.exportWarning": "Owner-exported copies cannot be remotely revoked after browser handoff.",
+  "profiles.first": "First",
+  "profiles.heading": "Encrypted profile lifecycle",
+  "profiles.kicker": "Profile data",
+  "profiles.loadFailed": "This profile page is unavailable. Core did not return an empty household.",
+  "profiles.next": "Next",
+  "profiles.operationFailed": "The profile action failed before execution.",
+  "profiles.outcomeUnconfirmed": "The profile action may have started; its outcome is unconfirmed.",
+  "profiles.pagination": "Profile pages",
+  "profiles.prepareDelete": "Prepare profile deletion",
+  "profiles.prepareExport": "Prepare encrypted export",
+  "profiles.preparedReview": "Server-prepared review",
+  "profiles.preparing": "Preparing the profile action…",
+  "profiles.privacyBlocked": "Profile actions are unavailable while Privacy Shield is active.",
+  "profiles.ready": "Encrypted export ready for browser handoff.",
+  "profiles.retry": "Retry",
+  "profiles.saveEncryptedCopy": "Save encrypted copy",
+  "profiles.sectionCopy": "Choose an exact profile, review the prepared server text, then verify with a passkey.",
+  "profiles.unavailable": "Profile data is unavailable until an authenticated Core session is current.",
+  "profiles.verifyPasskey": "Verify passkey and continue",
+  "profiles.verifying": "Verifying the passkey…",
   "reachy.noVoiceAdmin": "No administrative configuration by voice",
   "reachy.offlineAsr": "Offline ASR",
   "reachy.kicker": "Robot safety",
   "route.aiBudget": "AI & budget",
   "route.approvals": "Approvals",
   "route.audit": "Audit",
   "route.backups": "Backups",
   "route.family": "Family + memory",
   "route.home": "Home",
   "route.memory": "Memory",
@@ -553,20 +588,55 @@ const hindiMessages: Record<MessageKey, string> = {
   "privacyEffect.p3": "कैमरा परिणाम",
   "privacyEffect.p4": "कमरे का मीडिया प्रदर्शन",
   "privacyEffect.p5": "निजी एआई, डेस्कटॉप और रोबोट",
   "privacyEffect.p6": "दूरस्थ प्लगइन",
   "privacyEffect.sharedDisplayProjection": "साझा स्क्रीन प्रक्षेपण",
   "privacyEffect.stateAcknowledged": "स्वीकृत",
   "privacyEffect.stateAuthorityRevoked": "अधिकार रद्द",
   "privacyEffect.statePhysicallyVerified": "भौतिक रूप से सत्यापित",
   "privacyEffect.stateStopRequested": "रोक अनुरोधित",
   "privacyEffect.stateUnverified": "अपुष्ट",
+  "profiles.back": "पीछे",
+  "profiles.cancelledBeforeExecution": "निष्पादन से पहले रद्द किया गया।",
+  "profiles.confirmExactLabel": "प्रोफ़ाइल का सटीक लेबल लिखें",
+  "profiles.confirmExactLabelHint": "रिक्त स्थान और मात्राओं सहित यह पाठ बिल्कुल समान होना चाहिए।",
+  "profiles.delete": "प्रोफ़ाइल मिटाएं",
+  "profiles.deleteConsequence": "पासकी सत्यापन के बाद चुनी गई प्रोफ़ाइल स्थायी रूप से मिट जाएगी।",
+  "profiles.deleteExecuted": "प्रोफ़ाइल मिटाने का काम पूरा हुआ।",
+  "profiles.deliveryFailed": "एन्क्रिप्टेड निर्यात की सुपुर्दगी पूरी नहीं हुई; निर्यात निष्पादन पूरा हो सकता है।",
+  "profiles.downloadExpired": "एन्क्रिप्टेड डाउनलोड लिंक की अवधि समाप्त हुई। फिर प्रयास करने के लिए नया निर्यात शुरू करें।",
+  "profiles.downloadRequested": "डाउनलोड का अनुरोध किया गया — अपना ब्राउज़र देखें।",
+  "profiles.empty": "Core ने कोई प्रोफ़ाइल नहीं लौटाई।",
+  "profiles.executing": "तैयार प्रोफ़ाइल कार्रवाई निष्पादित हो रही है…",
+  "profiles.export": "एन्क्रिप्टेड प्रति निर्यात करें",
+  "profiles.exportConsequence": "यह ब्राउज़र को सौंपने के लिए पूरी प्रोफ़ाइल का एक एन्क्रिप्टेड निर्यात बनाता है।",
+  "profiles.exportWarning": "ब्राउज़र को सौंपने के बाद मालिक द्वारा निर्यात की गई प्रतियां दूर से रद्द नहीं की जा सकतीं।",
+  "profiles.first": "पहला",
+  "profiles.heading": "एन्क्रिप्टेड प्रोफ़ाइल जीवनचक्र",
+  "profiles.kicker": "प्रोफ़ाइल डेटा",
+  "profiles.loadFailed": "यह प्रोफ़ाइल पृष्ठ अनुपलब्ध है। Core ने खाली परिवार नहीं लौटाया।",
+  "profiles.next": "अगला",
+  "profiles.operationFailed": "प्रोफ़ाइल कार्रवाई निष्पादन से पहले विफल हुई।",
+  "profiles.outcomeUnconfirmed": "प्रोफ़ाइल कार्रवाई शुरू हो सकती है; उसका परिणाम अपुष्ट है।",
+  "profiles.pagination": "प्रोफ़ाइल पृष्ठ",
+  "profiles.prepareDelete": "प्रोफ़ाइल मिटाना तैयार करें",
+  "profiles.prepareExport": "एन्क्रिप्टेड निर्यात तैयार करें",
+  "profiles.preparedReview": "सर्वर द्वारा तैयार समीक्षा",
+  "profiles.preparing": "प्रोफ़ाइल कार्रवाई तैयार हो रही है…",
+  "profiles.privacyBlocked": "Privacy Shield सक्रिय होने पर प्रोफ़ाइल कार्रवाइयां अनुपलब्ध हैं।",
+  "profiles.ready": "एन्क्रिप्टेड निर्यात ब्राउज़र को सौंपने के लिए तैयार है।",
+  "profiles.retry": "फिर प्रयास करें",
+  "profiles.saveEncryptedCopy": "एन्क्रिप्टेड प्रति सहेजें",
+  "profiles.sectionCopy": "सटीक प्रोफ़ाइल चुनें, सर्वर का तैयार पाठ देखें, फिर पासकी से सत्यापित करें।",
+  "profiles.unavailable": "प्रमाणित Core सत्र वर्तमान होने तक प्रोफ़ाइल डेटा अनुपलब्ध है।",
+  "profiles.verifyPasskey": "पासकी सत्यापित कर जारी रखें",
+  "profiles.verifying": "पासकी सत्यापित हो रही है…",
   "reachy.noVoiceAdmin": "आवाज से कोई प्रशासनिक कॉन्फिगरेशन नहीं",
   "reachy.offlineAsr": "ऑफलाइन ASR",
   "reachy.kicker": "रोबोट सुरक्षा",
   "route.aiBudget": "एआई और बजट",
   "route.approvals": "अनुमोदन",
   "route.audit": "ऑडिट",
   "route.backups": "बैकअप",
   "route.family": "परिवार और स्मृति",
   "route.home": "होम",
   "route.memory": "स्मृति",

## apps/admin/src/i18n.test.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/i18n.test.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.test.ts
index e6785b9..f311008 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/i18n.test.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.test.ts
@@ -110,20 +110,43 @@ describe("admin i18n catalog", () => {
 
     for (const [key, expected] of Object.entries(expectedHindiCopy)) {
       const actual = messages.hi[key as keyof typeof messages.hi];
       expect(actual, key).toBe(expected);
       expect(actual.replace(/\{[^}]+\}/gu, ""), key).not.toMatch(
         rejectedHinglishTokens,
       );
     }
   });
 
+  it("provides matching English and Hindi profile lifecycle language", () => {
+    expect(messages.en["profiles.heading"]).toBe("Encrypted profile lifecycle");
+    expect(messages.hi["profiles.heading"]).toBe("एन्क्रिप्टेड प्रोफ़ाइल जीवनचक्र");
+    expect(messages.en["profiles.exportWarning"]).toContain(
+      "cannot be remotely revoked",
+    );
+    expect(messages.hi["profiles.exportWarning"]).toContain(
+      "दूर से रद्द नहीं",
+    );
+    expect(messages.en["profiles.downloadRequested"]).toBe(
+      "Download requested — check your browser.",
+    );
+    expect(messages.hi["profiles.downloadRequested"]).toBe(
+      "डाउनलोड का अनुरोध किया गया — अपना ब्राउज़र देखें।",
+    );
+    expect(messages.en["profiles.outcomeUnconfirmed"]).toContain(
+      "outcome is unconfirmed",
+    );
+    expect(messages.hi["profiles.cancelledBeforeExecution"]).toContain(
+      "निष्पादन से पहले",
+    );
+  });
+
   it("uses Intl for locale-aware timestamps and Singapore-dollar values", () => {
     expect(formatTimestampForLocale("en", "2026-08-27T09:00:00Z")).toContain(
       "Aug",
     );
     expect(formatTimestampForLocale("hi", "2026-08-27T09:00:00Z")).toContain(
       "2026",
     );
     expect(formatSgdMicrosForLocale("en", 150_000_000)).toBe("SGD 150.00");
     expect(formatSgdMicrosForLocale("hi", 150_000_000)).toContain("150.00");
     expect(formatSgdMicrosExactForLocale("en", 2_000)).toBe("SGD 0.002000");

## apps/admin/src/styles/global.css

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/styles/global.css b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/styles/global.css
index dc65ed4..17e0c8e 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/styles/global.css
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/styles/global.css
@@ -718,20 +718,230 @@ input:focus-visible {
   display: grid;
   gap: 12px;
   max-width: 760px;
 }
 
 .system-list div {
   padding-bottom: 12px;
   border-bottom: 1px solid var(--line);
 }
 
+.profile-lifecycle {
+  display: grid;
+  gap: 16px;
+  min-width: 0;
+  padding: clamp(18px, 3vw, 28px);
+  background: var(--owner-panel);
+  border: 1px solid var(--line);
+  border-radius: 8px;
+  box-shadow: 0 12px 36px rgba(23, 35, 31, 0.07);
+}
+
+.profile-lifecycle__header {
+  display: grid;
+  grid-template-columns: minmax(180px, 0.7fr) minmax(240px, 1.3fr);
+  gap: 24px;
+  align-items: end;
+}
+
+.profile-lifecycle__header h2,
+.profile-lifecycle__header p,
+.profile-lifecycle__warning,
+.profile-lifecycle__unavailable {
+  margin-bottom: 0;
+}
+
+.profile-lifecycle__warning {
+  padding: 12px 14px;
+  color: var(--owner-ink);
+  background: color-mix(in srgb, var(--attention-marigold), white 91%);
+  border-left: 4px solid var(--attention-marigold);
+}
+
+.profile-lifecycle__unavailable {
+  padding: 14px;
+  font-weight: 700;
+  color: var(--unknown-slate);
+  background: var(--owner-surface);
+  border: 1px solid var(--line);
+  border-radius: 8px;
+}
+
+.profile-lifecycle__list {
+  display: grid;
+  gap: 10px;
+  padding: 0;
+  margin: 0;
+  list-style: none;
+}
+
+.profile-lifecycle__row {
+  display: grid;
+  grid-template-columns: minmax(0, 1fr) auto;
+  gap: 16px;
+  align-items: center;
+  padding: 14px;
+  background: #fbfcfb;
+  border: 1px solid var(--line);
+  border-radius: 8px;
+}
+
+.profile-lifecycle__row > div:first-child {
+  display: grid;
+  gap: 4px;
+  min-width: 0;
+}
+
+.profile-lifecycle__row strong {
+  overflow-wrap: anywhere;
+}
+
+.profile-lifecycle__row span {
+  font-size: 0.78rem;
+  font-weight: 700;
+  color: var(--unknown-slate);
+  text-transform: uppercase;
+}
+
+.profile-lifecycle__actions,
+.profile-lifecycle__paging,
+.profile-lifecycle__dialog-actions {
+  display: flex;
+  flex-wrap: wrap;
+  gap: 8px;
+}
+
+.profile-lifecycle button {
+  min-height: 44px;
+  padding: 0 14px;
+  font-weight: 800;
+  color: #fff;
+  cursor: pointer;
+  background: var(--privacy-teal);
+  border: 0;
+  border-radius: 8px;
+}
+
+.profile-lifecycle button.profile-lifecycle__delete {
+  background: var(--danger-kumkum);
+}
+
+.profile-lifecycle button:disabled {
+  color: #f5f7f6;
+  cursor: not-allowed;
+  background: var(--unknown-slate);
+}
+
+.profile-lifecycle button:focus-visible,
+.profile-lifecycle input:focus-visible,
+.profile-lifecycle h2:focus-visible {
+  outline: 3px solid color-mix(in srgb, var(--privacy-teal), white 55%);
+  outline-offset: 2px;
+}
+
+.profile-lifecycle__paging {
+  padding-top: 4px;
+  border-top: 1px solid var(--line);
+}
+
+.profile-lifecycle__paging button {
+  color: var(--owner-ink);
+  background: var(--owner-surface);
+  border: 1px solid var(--line);
+}
+
+.profile-lifecycle__backdrop {
+  position: fixed;
+  inset: 0;
+  z-index: 20;
+  display: grid;
+  padding: 20px;
+  overflow-y: auto;
+  background: rgba(23, 35, 31, 0.5);
+  place-items: center;
+}
+
+.profile-lifecycle__dialog {
+  display: grid;
+  gap: 14px;
+  width: min(100%, 600px);
+  padding: clamp(20px, 4vw, 32px);
+  background: var(--owner-panel);
+  border: 1px solid var(--line);
+  border-radius: 8px;
+  box-shadow: var(--shadow);
+}
+
+.profile-lifecycle__dialog h3,
+.profile-lifecycle__dialog p {
+  margin-bottom: 0;
+}
+
+.profile-lifecycle__confirmation {
+  display: grid;
+  gap: 7px;
+}
+
+.profile-lifecycle__confirmation label {
+  font-weight: 800;
+}
+
+.profile-lifecycle__confirmation input {
+  width: 100%;
+  min-height: 44px;
+  padding: 0 12px;
+  color: var(--owner-ink);
+  background: #fff;
+  border: 1px solid var(--line);
+  border-radius: 8px;
+}
+
+.profile-lifecycle__confirmation small {
+  color: var(--unknown-slate);
+}
+
+.profile-lifecycle__review {
+  display: grid;
+  gap: 8px;
+  padding: 14px;
+  background: var(--owner-surface);
+  border: 1px solid var(--line);
+  border-radius: 8px;
+}
+
+.profile-lifecycle__review p {
+  overflow-wrap: anywhere;
+  white-space: pre-wrap;
+}
+
+.profile-lifecycle__preemptive-controls {
+  display: grid;
+  grid-template-columns: minmax(0, 1fr) minmax(140px, auto);
+  gap: 10px;
+  align-items: end;
+  padding-top: 14px;
+  border-top: 1px solid var(--line);
+}
+
+.profile-lifecycle__preemptive-controls .privacy-control {
+  min-width: 0;
+  margin-top: 0;
+}
+
+.profile-lifecycle__preemptive-controls .privacy-control button {
+  background: var(--danger-kumkum);
+}
+
+.profile-lifecycle__preemptive-controls > .logout-button {
+  width: 100%;
+}
+
 @media (width <= 1050px) {
   .owner-console {
     grid-template-columns: 1fr;
     overflow-x: clip;
     background: var(--owner-surface);
   }
 
   .owner-rail {
     position: static;
     border-right: 0;
@@ -783,20 +993,37 @@ input:focus-visible {
   }
 
   .toolbar-row button,
   .action-row button,
   .form-strip button,
   .form-strip input,
   .modal-panel input,
   .pin-step-up input {
     width: 100%;
   }
+
+  .profile-lifecycle__header,
+  .profile-lifecycle__row {
+    grid-template-columns: 1fr;
+  }
+
+  .profile-lifecycle__actions,
+  .profile-lifecycle__preemptive-controls,
+  .profile-lifecycle__dialog-actions {
+    display: grid;
+    grid-template-columns: 1fr;
+  }
+
+  .profile-lifecycle__actions button,
+  .profile-lifecycle__dialog-actions button {
+    width: 100%;
+  }
 }
 
 @media (prefers-reduced-motion: no-preference) {
   .route-button,
     .global-shell-context button,
     .privacy-control button,
     .privacy-panel button,
     .login-panel button,
     .logout-button,
     .toolbar-row button,
@@ -836,35 +1063,50 @@ input:focus-visible {
   }
 
   .brand-mark,
   .connection-status,
   .global-shell-context,
   .login-panel,
   .management-card,
   .modal-panel,
   .plane-fact,
   .privacy-control,
-  .privacy-panel {
+  .privacy-panel,
+  .profile-lifecycle,
+  .profile-lifecycle__dialog,
+  .profile-lifecycle__review,
+  .profile-lifecycle__row {
     border: 1px solid CanvasText;
     box-shadow: none;
   }
 
   .context-grid div,
   .home-grid article,
   .family-layout article,
   .private-row,
   .system-list div,
   .unavailable-state {
     color: CanvasText;
     background: Canvas;
   }
 
+  .profile-lifecycle__backdrop,
+  .profile-lifecycle__confirmation input,
+  .profile-lifecycle__paging button,
+  .profile-lifecycle__review,
+  .profile-lifecycle__row,
+  .profile-lifecycle__unavailable,
+  .profile-lifecycle__warning {
+    color: CanvasText;
+    background: Canvas;
+  }
+
   .route-button {
     color: LinkText;
     background: Canvas;
   }
 
   .route-button[aria-current="page"] {
     color: CanvasText;
     background: Canvas;
   }
 
@@ -901,20 +1143,26 @@ input:focus-visible {
   .privacy-control button,
   .privacy-panel button,
   .toolbar-row button,
   .action-row button,
   .form-strip button {
     color: ButtonText;
     background: ButtonFace;
     border: 1px solid ButtonText;
   }
 
+  .profile-lifecycle button {
+    color: ButtonText;
+    background: ButtonFace;
+    border: 1px solid ButtonText;
+  }
+
   .state-pill {
     color: Canvas;
     background: CanvasText;
     border: 1px solid CanvasText;
   }
 
   .route-button[aria-current="page"] {
     outline: 2px solid CanvasText;
   }
 }

## apps/admin/src/app.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/app.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.tsx
index 987873e..5cf86be 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/app.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.tsx
@@ -1,15 +1,18 @@
 import {
+  useCallback,
   useEffect,
+  useLayoutEffect,
   useMemo,
   useRef,
   useState,
+  useSyncExternalStore,
   type KeyboardEvent as ReactKeyboardEvent,
   type MouseEvent as ReactMouseEvent,
   type MutableRefObject,
 } from "react";
 
 import {
   adminReadPaths,
   isCanonicalPrivacyEffectRegistry,
   type AdminApiClient,
   type AdminMutationRequest,
@@ -27,20 +30,21 @@ import {
   formatSgdMicrosForLocale,
   formatTimestampForLocale,
   type Locale,
   type MessageKey,
 } from "./i18n";
 import {LanguageControl} from "./language-control";
 import {
   BackupPagingController,
   type BackupPagingView,
 } from "./backup-paging";
+import {ProfileLifecyclePanel, type ProfileLifecycleClient} from "./profile-lifecycle";
 import "./styles/global.css";
 
 export type {ManagementViews} from "./api/owner-console-client";
 
 type RouteId =
   | "home"
   | "family"
   | "approvals"
   | "people-identity"
   | "memory"
@@ -125,22 +129,24 @@ type SearchResource = {
 
 export type AdminClient = Pick<AdminApiClient, "read"> &
   Partial<
     Pick<
       AdminApiClient,
       | "activatePrivacyShield"
       | "authorityFreshMs"
       | "backupPage"
       | "capabilities"
       | "completeStepUp"
+      | "downloadOneTime"
       | "isAuthenticated"
       | "mutate"
+      | "profilePage"
       | "searchOwnerConsole"
       | "sessionRevision"
       | "subscribeSessionChanges"
       | "subscribeStatusEvents"
     >
   >;
 
 type AppProps = {
   activatePrivacyShield?: () => Promise<OwnerConsoleSnapshot>;
   initialSnapshot?: OwnerConsoleSnapshot;
@@ -231,58 +237,93 @@ function createInitialManagementState(
   for (const key of managementResourceKeys) {
     const data = initialManagementViews[key];
     state[key] =
       data === undefined
         ? {data: null, status: "loading"}
         : {data, status: "ready"};
   }
   return state as ManagementState;
 }
 
-export function App({
+export function App(props: AppProps = {}) {
+  const client = props.adminClient ?? defaultAdminClient;
+  const subscribe = useCallback(
+    (changed: () => void) => client.subscribeSessionChanges?.(changed) ?? (() => {}),
+    [client],
+  );
+  const getRevision = useCallback(() => client.sessionRevision?.() ?? 0, [client]);
+  const revision = useSyncExternalStore(subscribe, getRevision, getRevision);
+  const authenticated = client.isAuthenticated?.() ?? false;
+  const [scope, setScope] = useState({client, revision, authenticated, generation: 0});
+  if (scope.client !== client || scope.revision !== revision || scope.authenticated !== authenticated) {
+    setScope({client, revision, authenticated, generation: scope.generation + 1});
+  }
+  return <AppSession
+    {...props}
+    key={scope.generation}
+    initialCapabilities={scope.generation === 0 ? props.initialCapabilities : undefined}
+    initialManagementViews={scope.generation === 0 ? props.initialManagementViews : undefined}
+    initialSnapshot={scope.generation === 0 ? props.initialSnapshot : undefined}
+  />;
+}
+
+function AppSession({
   initialSnapshot,
   activatePrivacyShield,
   initialCapabilities,
   initialManagementViews = emptyManagementViews,
   adminClient = defaultAdminClient,
   locale = "en",
   onLocaleChange,
   onLogout,
 }: AppProps = {}) {
   const t = useMemo<Translate>(
     () => (key, values) => formatMessage(locale, key, values),
     [locale],
   );
   const [route, setRoute] = useState<RouteId>(() => routeFromHash() ?? "home");
   const [snapshot, setSnapshot] = useState<OwnerConsoleSnapshot | null>(() =>
     isOwnerConsoleSnapshot(initialSnapshot) ? initialSnapshot : null,
   );
   const [management, setManagement] = useState<ManagementState>(() =>
     createInitialManagementState(initialManagementViews),
   );
+  const invalidatedInitialViewsRef = useRef(new Set<ManagementKey>());
+  const readGenerationRef = useRef(0);
+  const [readGeneration, setReadGeneration] = useState(0);
   const [capabilities, setCapabilities] = useState<CapabilitiesResource>(() =>
     initialCapabilities === undefined
       ? {data: null, status: "loading"}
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
     RestorableBackupSummary | null
   >(null);
   const [restoreConfirmation, setRestoreConfirmation] = useState("");
   const [pendingStepUp, setPendingStepUp] = useState<PendingStepUp | null>(null);
+  const [genericMutationPending, setGenericMutationPending] = useState(false);
+  const genericMutationRef = useRef<AbortController | null>(null);
+  const [profileBusy, setProfileBusy] = useState(false);
+  const profileBusyRef = useRef(false);
+  const [stepUpVerifying, setStepUpVerifying] = useState(false);
+  const stepUpVerifyingRef = useRef(false);
+  const [lifecycleController, setLifecycleController] = useState(() => new AbortController());
+  const lifecycleControllerRef = useRef(lifecycleController);
+  const routeRef = useRef(route);
+  routeRef.current = route;
   const [searchQuery, setSearchQuery] = useState("");
   const [searchResource, setSearchResource] = useState<SearchResource>({
     data: null,
     query: "",
     status: "idle",
   });
   const [stepUpPinDraft, setStepUpPinDraft] = useState("");
   const [authorityValidUntilMs, setAuthorityValidUntilMs] = useState<number | null>(null);
   const pendingStepUpRef = useRef<PendingStepUp | null>(null);
   const restoreOpenerRef = useRef<HTMLElement | null>(null);
@@ -311,25 +352,94 @@ export function App({
   const canActivate =
     connected &&
     (activatePrivacyShield !== undefined ||
       adminClient.activatePrivacyShield !== undefined) &&
     mutationAvailable("/api/v1/privacy/activate") &&
     !privacyShieldActive &&
     !activationPending;
   const planeFacts = useMemo(() => buildPlaneFacts(snapshot, t), [snapshot, t]);
   const actionAuthorityFresh =
     authenticated &&
+    !genericMutationPending &&
+    !profileBusy &&
     pendingStepUp === null &&
     authorityValidUntilMs !== null &&
     authorityValidUntilMs > Date.now();
   const attentionCount = countAttentionItems(management);
   const routeOrigin = classifyRouteOrigin();
+  const lifecycleClient = useMemo(() => (
+    [adminClient.profilePage, adminClient.mutate, adminClient.completeStepUp,
+      adminClient.downloadOneTime, adminClient.isAuthenticated,
+      adminClient.sessionRevision, adminClient.subscribeSessionChanges]
+      .every((method) => typeof method === "function")
+      ? adminClient as ProfileLifecycleClient
+      : null
+  ), [adminClient]);
+  const currentLifecycleFreshness = useRef<() => boolean>(() => false);
+  currentLifecycleFreshness.current = () =>
+    (adminClient.isAuthenticated?.() ?? false) &&
+    genericMutationRef.current === null &&
+    pendingStepUpRef.current === null &&
+    !activationPending &&
+    authorityValidUntilMs !== null && authorityValidUntilMs > Date.now();
+  const lifecycleAuthorityFresh = useCallback(() => currentLifecycleFreshness.current(), []);
+  const handleProfileBusy = useCallback((busy: boolean) => {
+    profileBusyRef.current = busy;
+    setProfileBusy(busy);
+  }, []);
+  const handleProfileMutationComplete = useCallback((operation: "export" | "delete") => {
+    const affected: ManagementKey[] = operation === "delete"
+      ? ["profiles", "memories", "backups", "approvals", "audit"]
+      : ["approvals", "audit"];
+    for (const key of affected) invalidatedInitialViewsRef.current.add(key);
+    readGenerationRef.current += 1;
+    setReadGeneration(readGenerationRef.current);
+    setManagement((current) => {
+      const next = {...current};
+      for (const key of affected) next[key] = {data: null, status: "loading"};
+      return next;
+    });
+    setSearchQuery("");
+    setSearchResource({data: null, query: "", status: "idle"});
+  }, []);
+
+  const invalidateLocalOperations = useCallback(() => {
+    lifecycleControllerRef.current.abort();
+    const nextController = new AbortController();
+    lifecycleControllerRef.current = nextController;
+    setLifecycleController(nextController);
+    genericMutationRef.current?.abort();
+    genericMutationRef.current = null;
+    setGenericMutationPending(false);
+    pendingStepUpRef.current?.reject(new Error("owner context changed"));
+    pendingStepUpRef.current = null;
+    setPendingStepUp(null);
+    setStepUpPinDraft("");
+    stepUpVerifyingRef.current = false;
+    setStepUpVerifying(false);
+  }, []);
+
+  useLayoutEffect(() => {
+    if (lifecycleControllerRef.current.signal.aborted) {
+      const nextController = new AbortController();
+      lifecycleControllerRef.current = nextController;
+      setLifecycleController(nextController);
+    }
+    return () => {
+      readGenerationRef.current += 1;
+      lifecycleControllerRef.current.abort();
+      genericMutationRef.current?.abort();
+      genericMutationRef.current = null;
+      pendingStepUpRef.current?.reject(new Error("owner context changed"));
+      pendingStepUpRef.current = null;
+    };
+  }, []);
 
   useEffect(() => {
     const abortController = new AbortController();
     if (initialCapabilities !== undefined) {
       setCapabilities({data: initialCapabilities, status: "ready"});
       return () => abortController.abort();
     }
     if (!authenticated) {
       setCapabilities({data: null, status: "unavailable"});
       return () => abortController.abort();
@@ -349,58 +459,60 @@ export function App({
       .catch(() => {
         if (!abortController.signal.aborted) {
           setCapabilities({data: null, status: "unavailable"});
         }
       });
     return () => abortController.abort();
   }, [adminClient, authenticated, initialCapabilities]);
 
   useEffect(() => {
     const abortController = new AbortController();
+    const generation = readGenerationRef.current;
+    const current = () => !abortController.signal.aborted && generation === readGenerationRef.current;
     if (!authenticated) {
       return () => abortController.abort();
     }
     void adminClient
       .read("overview")
       .then(() => {
-        if (!abortController.signal.aborted) {
+        if (current()) {
           setStatusNotice({kind: "message", key: "status.coreEvidenceLoaded"});
         }
       })
       .catch(() => {
-        if (!abortController.signal.aborted) {
+        if (current()) {
           setStatusNotice({kind: "message", key: "status.overviewUnavailable"});
         }
       });
     for (const key of routeManagementResourceKeys[route]) {
-      if (initialManagementViews[key] !== undefined) {
+      if (initialManagementViews[key] !== undefined && !invalidatedInitialViewsRef.current.has(key)) {
         continue;
       }
       void adminClient
         .read(key)
         .then((data) => {
-          if (abortController.signal.aborted) return;
+          if (!current()) return;
           setManagement((current) => ({
             ...current,
             [key]: {data, status: "ready"},
           }));
         })
         .catch(() => {
-          if (abortController.signal.aborted) return;
+          if (!current()) return;
           setManagement((current) => ({
             ...current,
             [key]: {data: null, status: "unavailable"},
           }));
         });
     }
     return () => abortController.abort();
-  }, [adminClient, authenticated, initialManagementViews, route]);
+  }, [adminClient, authenticated, initialManagementViews, readGeneration, route]);
 
   useEffect(() => {
     setRestoreTarget(null);
     setRestoreConfirmation("");
   }, [adminClient, authenticated, route]);
 
   useEffect(() => {
     if (
       !authenticated ||
       !statusEventsAvailable ||
@@ -427,33 +539,34 @@ export function App({
     const query = searchQuery.trim();
     if (query.length === 0) {
       setSearchResource({data: null, query: "", status: "idle"});
       return undefined;
     }
     if (!ownerSearchAvailable || adminClient.searchOwnerConsole === undefined) {
       setSearchResource({data: null, query, status: "unavailable"});
       return undefined;
     }
     let cancelled = false;
+    const generation = readGenerationRef.current;
     setSearchResource({data: null, query, status: "loading"});
     void adminClient
       .searchOwnerConsole(query, 8)
       .then((data) => {
-        if (cancelled) return;
+        if (cancelled || generation !== readGenerationRef.current) return;
         setSearchResource(
           data.query === query
             ? {data, query, status: "ready"}
             : {data: null, query, status: "unavailable"},
         );
       })
       .catch(() => {
-        if (!cancelled) {
+        if (!cancelled && generation === readGenerationRef.current) {
           setSearchResource({data: null, query, status: "unavailable"});
         }
       });
     return () => {
       cancelled = true;
     };
   }, [adminClient, ownerSearchAvailable, searchQuery]);
 
   useEffect(() => {
     if (!authenticated) {
@@ -461,35 +574,36 @@ export function App({
       return undefined;
     }
     if (authorityValidUntilMs === null) return undefined;
     const delay = Math.max(0, authorityValidUntilMs - Date.now());
     const timer = window.setTimeout(() => setAuthorityValidUntilMs(null), delay);
     return () => window.clearTimeout(timer);
   }, [authenticated, authorityValidUntilMs]);
 
   useEffect(() => {
     const followHash = () => {
-      const nextRoute = routeFromHash();
-      if (nextRoute !== null) {
+      const nextRoute = routeFromHash() ?? (window.location.hash === "" ? "home" : null);
+      if (nextRoute !== null && nextRoute !== routeRef.current) {
+        invalidateLocalOperations();
         setRoute(nextRoute);
-      } else if (window.location.hash === "") {
-        setRoute("home");
       }
     };
     window.addEventListener("hashchange", followHash);
     return () => window.removeEventListener("hashchange", followHash);
-  }, []);
+  }, [invalidateLocalOperations]);
 
   async function handlePrivacyActivation() {
     if (!canActivate) {
       return;
     }
+    invalidateLocalOperations();
+    setAuthorityValidUntilMs(null);
     setActivationPending(true);
     setStatusNotice({kind: "message", key: "status.waitingPrivacyAuthority"});
     try {
       if (activatePrivacyShield !== undefined) {
         const nextSnapshot = await activatePrivacyShield();
         if (isOwnerConsoleSnapshot(nextSnapshot) && privacyEffectsConfirmed(nextSnapshot)) {
           setSnapshot(nextSnapshot);
           setStatusNotice({kind: "message", key: "status.privacyConfirmed"});
         } else {
           setStatusNotice({kind: "message", key: "status.incompletePrivacy"});
@@ -520,77 +634,99 @@ export function App({
   }
 
   async function runPreparedMutation<Result>({
     action,
     onSuccess,
     ...request
   }: {
     action: string;
     onSuccess?: (result: Result) => void;
   } & AdminMutationRequest) {
-    if (!actionAuthorityFresh || adminClient.mutate === undefined) {
+    if (!actionAuthorityFresh || profileBusyRef.current || genericMutationRef.current !== null || adminClient.mutate === undefined) {
       setStatusNotice({kind: "message", key: "status.authorityUnavailable"});
       return;
     }
     if (!mutationAvailable(request.path)) {
       setStatusNotice({kind: "message", key: "status.writeControlsUnavailable"});
       return;
     }
+    const operation = new AbortController();
+    genericMutationRef.current = operation;
+    setGenericMutationPending(true);
     try {
       const result = await adminClient.mutate<Result>(
         request,
-        (required) => requestStepUpGrant(required, action),
+        (required) => {
+          if (operation.signal.aborted || genericMutationRef.current !== operation) {
+            return Promise.reject(new Error("owner context changed"));
+          }
+          return requestStepUpGrant(required, action);
+        },
       );
+      if (operation.signal.aborted || genericMutationRef.current !== operation) return;
       onSuccess?.(result);
       setStatusNotice({kind: "message", key: "status.preparedAccepted"});
     } catch {
-      if (pendingStepUpRef.current === null) {
+      if (!operation.signal.aborted && genericMutationRef.current === operation && pendingStepUpRef.current === null) {
         setStatusNotice({kind: "message", key: "status.preparedFailed"});
       }
+    } finally {
+      if (genericMutationRef.current === operation) {
+        genericMutationRef.current = null;
+        setGenericMutationPending(false);
+      }
     }
   }
 
   function requestStepUpGrant(
     required: StepUpRequired,
     action: string,
   ): Promise<string> {
     return new Promise((resolve, reject) => {
       const next = {action, reject, required, resolve};
       stepUpOpenerRef.current = activeElementOrNull();
       setStepUpPinDraft("");
       pendingStepUpRef.current = next;
       setPendingStepUp(next);
     });
   }
 
   function closeStepUpDialog(reason: string) {
     pendingStepUpRef.current?.reject(new Error(reason));
-    pendingStepUpRef.current = null;
-    setPendingStepUp(null);
+    invalidateLocalOperations();
     setStatusNotice({kind: "message", key: "status.preparedCancelled"});
     restoreFocusLater(stepUpOpenerRef);
   }
 
   function completeStepUpDialog() {
     const current = pendingStepUpRef.current;
-    if (current === null || adminClient.completeStepUp === undefined) return;
+    const operation = genericMutationRef.current;
+    if (current === null || operation === null || stepUpVerifyingRef.current || adminClient.completeStepUp === undefined) return;
+    stepUpVerifyingRef.current = true;
+    setStepUpVerifying(true);
     setStatusNotice({kind: "message", key: "status.stepUpChecking"});
     void adminClient
       .completeStepUp(current.required, {pin: stepUpPinDraft})
       .then((grantId) => {
+        if (pendingStepUpRef.current !== current || genericMutationRef.current !== operation || operation.signal.aborted) return;
+        stepUpVerifyingRef.current = false;
+        setStepUpVerifying(false);
         current.resolve(grantId);
         pendingStepUpRef.current = null;
         setPendingStepUp(null);
         setStepUpPinDraft("");
         restoreFocusLater(stepUpOpenerRef);
       })
       .catch(() => {
+        if (pendingStepUpRef.current !== current || genericMutationRef.current !== operation || operation.signal.aborted) return;
+        stepUpVerifyingRef.current = false;
+        setStepUpVerifying(false);
         current.reject(new Error("step-up failed"));
         pendingStepUpRef.current = null;
         setPendingStepUp(null);
         setStepUpPinDraft("");
         restoreFocusLater(stepUpOpenerRef);
         setStatusNotice({kind: "message", key: "status.stepUpFailed"});
       });
   }
 
   function closeRestoreDialog() {
@@ -600,46 +736,54 @@ export function App({
 
   function selectRoute(
     event: ReactMouseEvent<HTMLAnchorElement>,
     nextRoute: RouteId,
   ) {
     event.preventDefault();
     selectRouteById(nextRoute);
   }
 
   function selectRouteById(nextRoute: RouteId) {
+    if (nextRoute !== routeRef.current) invalidateLocalOperations();
     window.history.pushState(null, "", `#/${nextRoute}`);
     setRoute(nextRoute);
     setSearchQuery("");
     setSearchResource({data: null, query: "", status: "idle"});
   }
 
+  function handleLogout() {
+    if (onLogout === undefined) return;
+    invalidateLocalOperations();
+    setAuthorityValidUntilMs(null);
+    onLogout();
+  }
+
   return (
     <div className="owner-console">
       <a className="skip-link" href="#owner-workspace">
         {t("skip.ownerWorkspace")}
       </a>
       <aside className="owner-rail" aria-label={t("nav.label")}>
         <div className="brand-lockup">
           <span className="brand-mark" aria-hidden="true">
             {t("brand.mark")}
           </span>
           <div>
             <p className="eyebrow">{t("brand.beta")}</p>
             <h1>{t("brand.ownerConsole")}</h1>
           </div>
         </div>
         {onLocaleChange !== undefined && (
           <LanguageControl locale={locale} onLocaleChange={onLocaleChange} />
         )}
         {onLogout !== undefined && (
-          <button className="logout-button" type="button" onClick={onLogout}>
+          <button className="logout-button" type="button" onClick={handleLogout}>
             {t("action.logout")}
           </button>
         )}
 
         <nav className="route-list" aria-label={t("nav.label")}>
           {routes.map((item) => (
             <a
               key={item.id}
               className="route-button"
               href={`#/${item.id}`}
@@ -752,37 +896,68 @@ export function App({
             t={t}
           />
         )}
         {route === "privacy" && (
           <PrivacyView
             active={privacyShieldActive}
             t={t}
           />
         )}
         {route === "privacy-access" && (
+          <>
           <PrivacyAccessView
             actionAuthorityFresh={actionAuthorityFresh}
             lanHttpsAvailable={capabilityData?.lan_https_available ?? false}
             locale={locale}
             mutationAvailable={mutationAvailable}
             onRunMutation={runPreparedMutation}
             passkeys={management.passkeys}
             privacy={management.privacy}
             access={management.access}
             t={t}
           />
+          <ProfileLifecyclePanel
+            client={lifecycleClient}
+            actionAuthorityFresh={lifecycleAuthorityFresh}
+            exportAvailable={mutationAvailable("/api/v1/profiles/{profile_id}/exports")}
+            deleteAvailable={mutationAvailable("/api/v1/profiles/{profile_id}")}
+            privacyBlocked={privacyShieldActive || activationPending}
+            invalidationSignal={lifecycleController.signal}
+            initialProfiles={invalidatedInitialViewsRef.current.has("profiles") ? undefined : initialManagementViews.profiles}
+            locale={locale}
+            onBusyChange={handleProfileBusy}
+            onMutationComplete={handleProfileMutationComplete}
+            preemptiveControls={(
+              <>
+                <PrivacyShieldControl
+                  active={privacyShieldActive}
+                  connected={connected}
+                  available={mutationAvailable("/api/v1/privacy/activate")}
+                  pending={activationPending}
+                  onActivate={handlePrivacyActivation}
+                  t={t}
+                />
+                {onLogout !== undefined ? (
+                  <button className="logout-button" type="button" onClick={handleLogout}>
+                    {t("action.logout")}
+                  </button>
+                ) : null}
+              </>
+            )}
+          />
+          </>
         )}
         {route === "backups" && (
           <BackupPagingController
             authenticated={authenticated}
             client={adminClient}
-            initialPage={initialManagementViews.backups}
+            initialPage={invalidatedInitialViewsRef.current.has("backups") ? undefined : initialManagementViews.backups}
             onPageChange={() => {
               setRestoreTarget(null);
               setRestoreConfirmation("");
             }}
           >
             {(paging) => (
               <BackupsView
                 actionAuthorityFresh={actionAuthorityFresh}
                 locale={locale}
                 mutationAvailable={mutationAvailable}
@@ -810,21 +985,21 @@ export function App({
             onRunMutation={runPreparedMutation}
             resource={management.audit}
             t={t}
           />
         )}
         {route === "system" && <SystemView connected={connected} t={t} />}
         {pendingStepUp !== null && (
           <StepUpDialog
             pending={pendingStepUp}
             pinValue={stepUpPinDraft}
-            canComplete={adminClient.completeStepUp !== undefined}
+            canComplete={!stepUpVerifying && adminClient.completeStepUp !== undefined}
             onCancel={() => closeStepUpDialog("step-up cancelled")}
             onComplete={completeStepUpDialog}
             onPinChange={setStepUpPinDraft}
             t={t}
           />
         )}
       </main>
     </div>
   );
 }

## apps/admin/src/app.test.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/app.test.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.test.tsx
index 81b2062..d9a4432 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/app.test.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.test.tsx
@@ -1,39 +1,53 @@
 import {
   cleanup,
   fireEvent,
   render,
   screen,
   act,
   waitFor,
   within,
 } from "@testing-library/react";
 import {afterEach, describe, expect, it, vi} from "vitest";
+import {StrictMode} from "react";
 import {
   App,
   classifyRouteOrigin,
   type AdminClient,
   type ManagementViews,
   type OwnerConsoleSnapshot,
 } from "./app";
 import type {
   FetchLike,
   LoopbackSessionView,
   OwnerConsoleCapabilitiesView,
   OwnerSearchView,
 } from "./api/owner-console-client";
 import {createAdminApiClient} from "./api/owner-console-client";
 import type {StatusEventView} from "./api/status-events";
 
+const originalCredentials = Object.getOwnPropertyDescriptor(window.navigator, "credentials");
+const originalCreateURL = Object.getOwnPropertyDescriptor(URL, "createObjectURL");
+const originalRevokeURL = Object.getOwnPropertyDescriptor(URL, "revokeObjectURL");
+
 afterEach(() => {
   cleanup();
+  vi.restoreAllMocks();
   vi.useRealTimers();
+  for (const [target, key, descriptor] of [
+    [window.navigator, "credentials", originalCredentials],
+    [URL, "createObjectURL", originalCreateURL],
+    [URL, "revokeObjectURL", originalRevokeURL],
+  ] as const) {
+    if (descriptor === undefined) Reflect.deleteProperty(target, key);
+    else Object.defineProperty(target, key, descriptor);
+  }
   window.history.replaceState(null, "", "/");
 });
 
 function freshSnapshot(
   overrides: Partial<OwnerConsoleSnapshot> = {},
 ): OwnerConsoleSnapshot {
   return {
     observedAt: new Date(Date.now() - 1_000).toISOString(),
     validUntil: new Date(Date.now() + 300_000).toISOString(),
     microphone: "wake_phrase_only",
@@ -200,21 +214,772 @@ function privacyAccessViews(): Partial<ManagementViews> {
       edge_acknowledged: false,
       local_authority_closed: false,
       missing_acknowledgements: [],
       privacy_effects: [],
       state: "inactive",
       updated_at: "2026-08-27T09:00:00Z",
     },
   };
 }
 
+function profileList(label = "Owner profile"): ManagementViews["profiles"] {
+  return {
+    next_cursor: null,
+    profiles: [{
+      active: true,
+      consent_health: "ok",
+      display_label: label,
+      profile_class: "adult",
+      profile_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f",
+      updated_at: "2026-09-20T09:00:00Z",
+    }],
+  };
+}
+
+function freshStatus(): StatusEventView {
+  return {
+    event_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b",
+    kind: "overview_changed",
+    occurred_at: "2026-09-20T09:00:00Z",
+    profile_class: null,
+    profile_id: null,
+    sequence: 1,
+    summary: "Authority fresh",
+  };
+}
+
+function profileTransport(options: {
+  result?: unknown;
+  factor?: Promise<Credential | null>;
+  download?: () => Response | Promise<Response>;
+  directSuccess?: boolean;
+  preparation?: Promise<void>;
+  execution?: Promise<void>;
+} = {}) {
+  const label = "Cafe\u0301 घर";
+  const profileId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f";
+  const idempotency = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b";
+  const preparedId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588c";
+  const grantId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588d";
+  const token = "download-token-0000000000000000001";
+  const calls: {path: string; init: RequestInit | undefined}[] = [];
+  let deleted = false;
+  let nonceIndex = 0;
+  const nonce = () => `nonce-${String(++nonceIndex).padStart(37, "0")}`;
+  const json = (value: unknown, status = 200) => new Response(canonicalJson(value), {
+    status,
+    headers: {"Content-Type": "application/json", "Cache-Control": "no-store", "DPoP-Nonce": nonce()},
+  });
+  const assertion = {
+    rawId: new Uint8Array([1, 2, 3, 4]).buffer,
+    response: {
+      authenticatorData: new Uint8Array([5, 6]).buffer,
+      clientDataJSON: new Uint8Array([7, 8]).buffer,
+      signature: new Uint8Array([9, 10]).buffer,
+      userHandle: null,
+    },
+    type: "public-key",
+  } as unknown as PublicKeyCredential;
+  const getCredential = vi.fn(() => options.factor ?? Promise.resolve(assertion));
+  Object.defineProperty(window.navigator, "credentials", {configurable: true, value: {get: getCredential}});
+  const downloadResponse = () => new Response(new Uint8Array([7, 8, 9]), {headers: {
+    "Content-Type": "application/octet-stream",
+    "Content-Disposition": 'attachment; filename="profile-export.ttbk"',
+    "DPoP-Nonce": nonce(),
+  }});
+  const client = createAdminApiClient({
+    baseOrigin: "http://127.0.0.1:4173",
+    idempotencyKey: () => idempotency,
+    initialSession: authenticatedSession(),
+    signProof: async () => "proof.signature",
+    fetch: async (input, init) => {
+      const path = new URL(String(input)).pathname;
+      calls.push({path, init});
+      if (path === "/api/v1/status/events") {
+        return new Response(new ReadableStream<Uint8Array>({start(controller) {
+          controller.enqueue(new TextEncoder().encode(`id: ${freshStatus().event_id}\ndata: ${canonicalJson(freshStatus())}\n\n`));
+        }}), {headers: {"Content-Type": "text/event-stream", "DPoP-Nonce": nonce()}});
+      }
+      if (path === "/api/v1/overview") return json({
+        active_profile_count: deleted ? 0 : 1, consent_health: "ok",
+        generated_at: "2026-09-20T09:00:00Z", pending_operation_count: 0, profile_count: deleted ? 0 : 1,
+      });
+      if (path === "/api/v1/profiles") return json(deleted ? {profiles: [], next_cursor: null} : profileList(label));
+      if (path === `/api/v1/profiles/${profileId}` || path === `/api/v1/profiles/${profileId}/exports`) {
+        const body = JSON.parse(await new Response(init?.body).text()) as Record<string, unknown>;
+        if (body.step_up_grant_id === null && !options.directSuccess) {
+          await options.preparation;
+          return json({
+            code: "step_up_required", display_text: `Exact server review: ${label}`,
+            idempotency_key: idempotency, prepared_mutation_id: preparedId, required_assurance: "passkey_verified",
+          }, 428);
+        }
+        await options.execution;
+        const exporting = path.endsWith("/exports");
+        if (!exporting && options.result === undefined) deleted = true;
+        return json(options.result ?? (exporting
+          ? {one_time_token: token, expires_in_seconds: 60}
+          : {operation_id: preparedId, state: "executed"}));
+      }
+      if (path === "/api/v1/auth/step-up/passkey/options") return json({
+        expires_at: "2026-09-20T09:05:00Z",
+        public_key_options_json_b64: btoa(JSON.stringify({
+          challenge: "BQYHCA", rpId: "127.0.0.1", userVerification: "required",
+          allowCredentials: [{id: "AQIDBA", type: "public-key"}],
+        })).replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/u, ""),
+      });
+      if (path === "/api/v1/auth/step-up/passkey/verify") return json({step_up_grant_id: grantId});
+      if (path === `/api/v1/downloads/${token}`) return options.download?.() ?? downloadResponse();
+      return json({status: "unavailable"}, 503);
+    },
+  });
+  return {client, calls, label, profileId, idempotency, grantId, token, getCredential, downloadResponse, assertion};
+}
+
+async function prepareProfileExport(fixture: ReturnType<typeof profileTransport>) {
+  const action = await screen.findByRole("button", {name: "Export encrypted copy"});
+  await waitFor(() => expect(action).toBeEnabled());
+  fireEvent.click(action);
+  const dialog = screen.getByRole("dialog");
+  fireEvent.change(within(dialog).getByLabelText("Type the exact profile label"), {target: {value: fixture.label}});
+  fireEvent.click(within(dialog).getByRole("button", {name: "Prepare encrypted export"}));
+}
+
 describe("App", () => {
+  it("keeps profile operations available after App Strict Mode effect replay", async () => {
+    window.history.replaceState(null, "", "/#/privacy-access");
+    const client = {
+      completeStepUp: vi.fn(), downloadOneTime: vi.fn(), mutate: vi.fn(),
+      isAuthenticated: () => true, profilePage: vi.fn(async () => profileList()),
+      read: neverRead(), sessionRevision: () => 0, subscribeSessionChanges: () => () => {},
+      subscribeStatusEvents: (onEvent: (event: StatusEventView) => void) => {onEvent(freshStatus()); return () => {};},
+    };
+    render(<StrictMode><App adminClient={client}
+      initialCapabilities={writeCapabilities(["/api/v1/profiles/{profile_id}/exports"])}
+      initialManagementViews={{profiles: profileList()}}
+    /></StrictMode>);
+    const action = await screen.findByRole("button", {name: "Export encrypted copy"});
+    await waitFor(() => expect(action).toBeEnabled());
+    fireEvent.click(action);
+    expect(screen.getByRole("dialog")).toBeVisible();
+  });
+
+  it.each(["route", "hash", "privacy", "logout", "session"] as const)("revokes a real export ready link synchronously on %s invalidation", async (invalidation) => {
+    window.history.replaceState(null, "", "/#/privacy-access");
+    const fixture = profileTransport();
+    const createURL = vi.fn(() => "blob:profile-race");
+    const revokeURL = vi.fn();
+    Object.defineProperties(URL, {
+      createObjectURL: {configurable: true, value: createURL},
+      revokeObjectURL: {configurable: true, value: revokeURL},
+    });
+    const handoff = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
+    const privacy = vi.fn(() => {
+      expect(revokeURL).toHaveBeenCalledOnce();
+      return new Promise<OwnerConsoleSnapshot>(() => {});
+    });
+    const logout = vi.fn(() => expect(revokeURL).toHaveBeenCalledOnce());
+    render(<App adminClient={fixture.client} activatePrivacyShield={privacy} onLogout={logout}
+      initialCapabilities={writeCapabilities(["/api/v1/profiles/{profile_id}/exports", "/api/v1/privacy/activate"])} />);
+    await prepareProfileExport(fixture);
+    fireEvent.click(await screen.findByRole("button", {name: "Verify passkey and continue"}));
+    const save = await screen.findByRole("button", {name: "Save encrypted copy"});
+    expect(createURL).toHaveBeenCalledOnce();
+    if (invalidation === "route") fireEvent.click(screen.getByRole("link", {name: "Home"}));
+    if (invalidation === "hash") act(() => {
+      window.history.replaceState(null, "", "/#/home");
+      window.dispatchEvent(new HashChangeEvent("hashchange"));
+    });
+    if (invalidation === "privacy") fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", {name: "Activate Privacy Shield"}));
+    if (invalidation === "logout") fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", {name: "Log out"}));
+    if (invalidation === "session") act(() => fixture.client.clearSession());
+    expect(revokeURL).toHaveBeenCalledExactlyOnceWith("blob:profile-race");
+    expect(screen.queryByRole("button", {name: "Save encrypted copy"})).toBeNull();
+    fireEvent.click(save);
+    expect(handoff).not.toHaveBeenCalled();
+    expect(fixture.calls.filter(({path}) => path.startsWith("/api/v1/downloads/"))).toHaveLength(1);
+  });
+
+  it("does not release a real profile passkey result after route cancellation", async () => {
+    window.history.replaceState(null, "", "/#/privacy-access");
+    const factor = deferred<Credential | null>();
+    const fixture = profileTransport({factor: factor.promise});
+    render(<App adminClient={fixture.client}
+      initialCapabilities={writeCapabilities(["/api/v1/profiles/{profile_id}/exports"])} />);
+    await prepareProfileExport(fixture);
+    fireEvent.click(await screen.findByRole("button", {name: "Verify passkey and continue"}));
+    await waitFor(() => expect(fixture.getCredential).toHaveBeenCalledOnce());
+    fireEvent.click(screen.getByRole("link", {name: "Home"}));
+    await act(async () => factor.resolve(fixture.assertion));
+    await waitFor(() => expect(fixture.calls.some(({path}) => path.endsWith("/passkey/verify"))).toBe(true));
+    expect(fixture.calls.filter(({path}) => path.endsWith("/exports"))).toHaveLength(1);
+    expect(fixture.calls.some(({path}) => path.startsWith("/api/v1/downloads/"))).toBe(false);
+    expect(screen.queryByRole("dialog")).toBeNull();
+  });
+
+  it.each([
+    {name: "direct success without preparation", options: {directSuccess: true}, prepared: false},
+    {name: "malformed issued result", options: {result: {state: "accepted"}}, prepared: true},
+  ])("rejects a real profile $name without downloading", async ({options, prepared}) => {
+    window.history.replaceState(null, "", "/#/privacy-access");
+    const fixture = profileTransport(options);
+    render(<App adminClient={fixture.client}
+      initialCapabilities={writeCapabilities(["/api/v1/profiles/{profile_id}/exports"])} />);
+    await prepareProfileExport(fixture);
+    if (prepared) fireEvent.click(await screen.findByRole("button", {name: "Verify passkey and continue"}));
+    const error = await screen.findByText(prepared
+      ? "Encrypted export delivery did not complete; export execution may have completed."
+      : "The profile action failed before execution.");
+    expect(error).toHaveAttribute("role", "alert");
+    expect(fixture.calls.filter(({path}) => path.endsWith("/exports"))).toHaveLength(prepared ? 2 : 1);
+    expect(fixture.calls.some(({path}) => path.startsWith("/api/v1/downloads/"))).toBe(false);
+    expect(screen.queryByRole("button", {name: "Save encrypted copy"})).toBeNull();
+  });
+
+  it.each(["route", "privacy", "logout"] as const)("aborts real export body reading before %s side effects", async (invalidation) => {
+    window.history.replaceState(null, "", "/#/privacy-access");
+    const reading = deferred<void>();
+    const hold = deferred<void>();
+    const cancel = vi.fn();
+    const fixture = profileTransport({download: () => new Response(new ReadableStream<Uint8Array>({
+      pull: () => {reading.resolve(); return hold.promise;}, cancel,
+    }, {highWaterMark: 0}), {headers: {
+      "Content-Type": "application/octet-stream",
+      "Content-Disposition": 'attachment; filename="profile-export.ttbk"',
+      "DPoP-Nonce": "r".repeat(43),
+    }})});
+    const createURL = vi.fn();
+    Object.defineProperty(URL, "createObjectURL", {configurable: true, value: createURL});
+    const downloadAborted = () => fixture.calls.find(({path}) => path.startsWith("/api/v1/downloads/"))?.init?.signal?.aborted;
+    const privacy = vi.fn(() => {
+      expect(downloadAborted()).toBe(true);
+      return new Promise<OwnerConsoleSnapshot>(() => {});
+    });
+    const logout = vi.fn(() => expect(downloadAborted()).toBe(true));
+    render(<App adminClient={fixture.client} activatePrivacyShield={privacy} onLogout={logout}
+      initialCapabilities={writeCapabilities(["/api/v1/profiles/{profile_id}/exports", "/api/v1/privacy/activate"])} />);
+    await prepareProfileExport(fixture);
+    fireEvent.click(await screen.findByRole("button", {name: "Verify passkey and continue"}));
+    await act(async () => reading.promise);
+    if (invalidation === "route") fireEvent.click(screen.getByRole("link", {name: "Home"}));
+    if (invalidation === "privacy") fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", {name: "Activate Privacy Shield"}));
+    if (invalidation === "logout") fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", {name: "Log out"}));
+    expect(downloadAborted()).toBe(true);
+    await waitFor(() => expect(cancel).toHaveBeenCalledOnce());
+    await act(async () => hold.resolve());
+    expect(fixture.client.isAuthenticated()).toBe(true);
+    expect(createURL).not.toHaveBeenCalled();
+    expect(fixture.calls.filter(({path}) => path.startsWith("/api/v1/downloads/"))).toHaveLength(1);
+    expect(screen.queryByRole("button", {name: "Save encrypted copy"})).toBeNull();
+  });
+
+  it.each(["method", "capability", "freshness"] as const)("does not dispatch profile mutations with missing %s", async (missing) => {
+    window.history.replaceState(null, "", "/#/privacy-access");
+    const fixture = profileTransport();
+    render(<App adminClient={missing === "method" ? {...fixture.client, downloadOneTime: undefined} : fixture.client}
+      initialCapabilities={writeCapabilities(
+        missing === "capability" ? [] : ["/api/v1/profiles/{profile_id}/exports"],
+        missing === "freshness" ? [] : ["/api/v1/status/events"],
+      )} />);
+    const region = screen.getByRole("region", {name: "Profile data"});
+    if (missing === "method") expect(await within(region).findByText("Profile data is unavailable until an authenticated Core session is current.")).toBeVisible();
+    else await within(region).findByText(fixture.label);
+    const action = within(region).queryByRole("button", {name: "Export encrypted copy"});
+    if (missing === "freshness") {
+      expect(action).toBeDisabled();
+      fireEvent.click(action!);
+      expect(fixture.calls.some(({path}) => path === "/api/v1/status/events")).toBe(false);
+    } else expect(action).toBeNull();
+    expect(screen.queryByRole("dialog")).toBeNull();
+    expect(fixture.calls.some(({path}) => path.endsWith("/exports"))).toBe(false);
+  });
+
+  it.each(["profile", "generic"] as const)("excludes competing mutation flows while %s owns the UI without disabling privacy or logout", async (owner) => {
+    window.history.replaceState(null, "", "/#/privacy-access");
+    const fixture = profileTransport();
+    const pendingAccess = deferred<unknown>();
+    const mutate = vi.fn((request, stepUp) => request.path === "/api/v1/access"
+      ? pendingAccess.promise : fixture.client.mutate(request, stepUp)) as NonNullable<AdminClient["mutate"]>;
+    render(<App adminClient={{...fixture.client, mutate}}
+      activatePrivacyShield={() => new Promise(() => {})} onLogout={() => {}}
+      initialCapabilities={writeCapabilities(["/api/v1/profiles/{profile_id}/exports", "/api/v1/access", "/api/v1/privacy/activate"])}
+      initialManagementViews={privacyAccessViews()} />);
+    const profile = await screen.findByRole("button", {name: "Export encrypted copy"});
+    const generic = screen.getByRole("button", {name: "Enable LAN HTTPS"});
+    await waitFor(() => expect(profile).toBeEnabled());
+    if (owner === "profile") {
+      await prepareProfileExport(fixture);
+      await screen.findByRole("button", {name: "Verify passkey and continue"});
+      expect(generic).toBeDisabled();
+      fireEvent.click(generic);
+      expect(mutate).toHaveBeenCalledOnce();
+    } else {
+      fireEvent.click(generic);
+      expect(profile).toBeDisabled();
+      fireEvent.click(profile);
+      expect(screen.queryByRole("dialog")).toBeNull();
+      expect(mutate).toHaveBeenCalledOnce();
+    }
+    if (owner === "profile") {
+      const dialog = screen.getByRole("dialog");
+      expect(within(dialog).getByRole("button", {name: "Activate Privacy Shield"})).toBeEnabled();
+      expect(within(dialog).getByRole("button", {name: "Log out"})).toBeEnabled();
+    } else {
+      expect(screen.getByRole("button", {name: "Activate Privacy Shield"})).toBeEnabled();
+      expect(screen.getByRole("button", {name: "Log out"})).toBeEnabled();
+    }
+    await act(async () => pendingAccess.resolve({state: "accepted"}));
+  });
+
+  it("places equivalent privacy and logout controls inside the profile dialog focus cycle", async () => {
+    window.history.replaceState(null, "", "/#/privacy-access");
+    const fixture = profileTransport();
+    render(<App
+      adminClient={fixture.client}
+      activatePrivacyShield={() => new Promise(() => {})}
+      onLogout={() => {}}
+      initialCapabilities={writeCapabilities([
+        "/api/v1/profiles/{profile_id}/exports",
+        "/api/v1/privacy/activate",
+      ])}
+      initialManagementViews={privacyAccessViews()}
+    />);
+    const profile = await screen.findByRole("button", {name: "Export encrypted copy"});
+    await waitFor(() => expect(profile).toBeEnabled());
+    fireEvent.click(profile);
+    const dialog = screen.getByRole("dialog");
+    const privacy = within(dialog).getByRole("button", {name: "Activate Privacy Shield"});
+    const logout = within(dialog).getByRole("button", {name: "Log out"});
+
+    expect(privacy).toBeEnabled();
+    expect(logout).toBeEnabled();
+    expect(screen.getAllByRole("button", {name: "Activate Privacy Shield"})).toHaveLength(2);
+    expect(screen.getAllByRole("button", {name: "Log out"})).toHaveLength(2);
+    privacy.focus();
+    fireEvent.keyDown(privacy, {key: "Tab"});
+    expect(logout).toHaveFocus();
+    fireEvent.keyDown(logout, {key: "Tab", shiftKey: true});
+    expect(privacy).toHaveFocus();
+  });
+
+  it("keeps dialog preemption reachable through preparing, review, verifying, executing, and ready", async () => {
+    window.history.replaceState(null, "", "/#/privacy-access");
+    const preparation = deferred<void>();
+    const factor = deferred<Credential | null>();
+    const execution = deferred<void>();
+    const download = deferred<Response>();
+    const fixture = profileTransport({
+      download: () => download.promise,
+      execution: execution.promise,
+      factor: factor.promise,
+      preparation: preparation.promise,
+    });
+    Object.defineProperties(URL, {
+      createObjectURL: {configurable: true, value: vi.fn(() => "blob:stage-cycle")},
+      revokeObjectURL: {configurable: true, value: vi.fn()},
+    });
+    render(<App
+      adminClient={fixture.client}
+      activatePrivacyShield={() => new Promise(() => {})}
+      onLogout={() => {}}
+      initialCapabilities={writeCapabilities([
+        "/api/v1/profiles/{profile_id}/exports",
+        "/api/v1/privacy/activate",
+      ])}
+      initialManagementViews={privacyAccessViews()}
+    />);
+    const profile = await screen.findByRole("button", {name: "Export encrypted copy"});
+    await waitFor(() => expect(profile).toBeEnabled());
+    fireEvent.click(profile);
+    const dialog = screen.getByRole("dialog");
+    const expectReachableCycle = () => {
+      const privacy = within(dialog).getByRole("button", {name: "Activate Privacy Shield"});
+      const logout = within(dialog).getByRole("button", {name: "Log out"});
+      expect(privacy).toBeEnabled();
+      expect(logout).toBeEnabled();
+      privacy.focus();
+      fireEvent.keyDown(privacy, {key: "Tab"});
+      expect(logout).toHaveFocus();
+      fireEvent.keyDown(logout, {key: "Tab", shiftKey: true});
+      expect(privacy).toHaveFocus();
+    };
+
+    fireEvent.change(within(dialog).getByLabelText("Type the exact profile label"), {
+      target: {value: fixture.label},
+    });
+    expectReachableCycle();
+    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare encrypted export"}));
+    expect(await screen.findByText("Preparing the profile action…")).toBeVisible();
+    expectReachableCycle();
+
+    await act(async () => preparation.resolve());
+    expect(await within(dialog).findByText(`Exact server review: ${fixture.label}`)).toBeVisible();
+    expectReachableCycle();
+    fireEvent.click(within(dialog).getByRole("button", {name: "Verify passkey and continue"}));
+    await waitFor(() => expect(fixture.getCredential).toHaveBeenCalledOnce());
+    expect(screen.getByText("Verifying the passkey…")).toBeVisible();
+    expectReachableCycle();
+
+    await act(async () => factor.resolve(fixture.assertion));
+    await waitFor(() => expect(fixture.calls.filter(({path}) => path.endsWith("/exports"))).toHaveLength(2));
+    expect(screen.getByText("Executing the prepared profile action…")).toBeVisible();
+    expectReachableCycle();
+    await act(async () => execution.resolve());
+    await waitFor(() => expect(fixture.calls.some(({path}) => path.startsWith("/api/v1/downloads/"))).toBe(true));
+    expectReachableCycle();
+
+    await act(async () => download.resolve(fixture.downloadResponse()));
+    expect(await within(dialog).findByRole("button", {name: "Save encrypted copy"})).toBeEnabled();
+    expectReachableCycle();
+  });
+
+  it.each(["privacy", "logout"] as const)(
+    "preempts a pending real profile factor directly from dialog %s",
+    async (preemption) => {
+      window.history.replaceState(null, "", "/#/privacy-access");
+      const factor = deferred<Credential | null>();
+      const fixture = profileTransport({factor: factor.promise});
+      const privacy = vi.fn(() => new Promise<OwnerConsoleSnapshot>(() => {}));
+      const logout = vi.fn();
+      render(<App
+        adminClient={fixture.client}
+        activatePrivacyShield={privacy}
+        onLogout={logout}
+        initialCapabilities={writeCapabilities([
+          "/api/v1/profiles/{profile_id}/exports",
+          "/api/v1/privacy/activate",
+        ])}
+        initialManagementViews={privacyAccessViews()}
+      />);
+      await prepareProfileExport(fixture);
+      fireEvent.click(await screen.findByRole("button", {name: "Verify passkey and continue"}));
+      await waitFor(() => expect(fixture.getCredential).toHaveBeenCalledOnce());
+      const dialog = screen.getByRole("dialog");
+
+      fireEvent.click(within(dialog).getByRole("button", {
+        name: preemption === "privacy" ? "Activate Privacy Shield" : "Log out",
+      }));
+      expect(preemption === "privacy" ? privacy : logout).toHaveBeenCalledOnce();
+      await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
+      await act(async () => factor.resolve(fixture.assertion));
+      await waitFor(() => expect(fixture.calls.some(({path}) => path.endsWith("/passkey/verify"))).toBe(true));
+      expect(fixture.calls.filter(({path}) => path.endsWith("/exports"))).toHaveLength(1);
+      expect(fixture.calls.some(({path}) => path.startsWith("/api/v1/downloads/"))).toBe(false);
+    },
+  );
+
+  it("keeps missing privacy capability unavailable inside the dialog without removing logout", async () => {
+    window.history.replaceState(null, "", "/#/privacy-access");
+    const fixture = profileTransport();
+    render(<App
+      adminClient={fixture.client}
+      activatePrivacyShield={() => new Promise(() => {})}
+      onLogout={() => {}}
+      initialCapabilities={writeCapabilities(["/api/v1/profiles/{profile_id}/exports"])}
+      initialManagementViews={privacyAccessViews()}
+    />);
+    const profile = await screen.findByRole("button", {name: "Export encrypted copy"});
+    await waitFor(() => expect(profile).toBeEnabled());
+    fireEvent.click(profile);
+    const dialog = screen.getByRole("dialog");
+
+    expect(within(dialog).getByRole("button", {name: "Privacy Shield unavailable"})).toBeDisabled();
+    expect(within(dialog).getByRole("button", {name: "Log out"})).toBeEnabled();
+  });
+
+  it.each(["export", "delete"] as const)("performs an initial profile %s through the real client and transport", async (operation) => {
+    window.history.replaceState(null, "", "/#/privacy-access");
+    const fixture = profileTransport();
+    const createURL = vi.fn(() => "blob:profile-integration");
+    const revokeURL = vi.fn();
+    Object.defineProperties(URL, {
+      createObjectURL: {configurable: true, value: createURL},
+      revokeObjectURL: {configurable: true, value: revokeURL},
+    });
+    const handoff = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
+    render(<App adminClient={fixture.client} initialCapabilities={writeCapabilities([
+      "/api/v1/profiles/{profile_id}/exports", "/api/v1/profiles/{profile_id}",
+    ])} />);
+    const action = await screen.findByRole("button", {name: operation === "export" ? "Export encrypted copy" : "Delete profile"});
+    await waitFor(() => expect(action).toBeEnabled());
+    fireEvent.click(action);
+    const dialog = screen.getByRole("dialog");
+    fireEvent.change(within(dialog).getByLabelText("Type the exact profile label"), {target: {value: fixture.label}});
+    fireEvent.click(within(dialog).getByRole("button", {name: /Prepare/}));
+    expect(await screen.findByText(`Exact server review: ${fixture.label}`)).toBeVisible();
+    const verify = screen.getByRole("button", {name: "Verify passkey and continue"});
+    fireEvent.click(verify);
+    fireEvent.click(verify);
+    if (operation === "export") {
+      const save = await screen.findByRole("button", {name: "Save encrypted copy"});
+      expect(createURL).toHaveBeenCalledOnce();
+      expect(handoff).not.toHaveBeenCalled();
+      fireEvent.click(save);
+      expect(handoff).toHaveBeenCalledOnce();
+      await waitFor(() => expect(revokeURL).toHaveBeenCalledWith("blob:profile-integration"));
+      expect(screen.getByText(/Download requested/)).toBeVisible();
+      expect(fixture.calls.filter(({path}) => path === `/api/v1/downloads/${fixture.token}`)).toHaveLength(1);
+    } else {
+      expect(await screen.findByText("Profile deletion completed.")).toBeVisible();
+      await waitFor(() => expect(fixture.calls.filter(({path}) => path === "/api/v1/profiles")).toHaveLength(2));
+      expect(screen.queryByText(fixture.label)).toBeNull();
+      expect(createURL).not.toHaveBeenCalled();
+      expect(fixture.calls.some(({path}) => path.startsWith("/api/v1/downloads/"))).toBe(false);
+    }
+    expect(fixture.getCredential).toHaveBeenCalledOnce();
+    const mutationPath = `/api/v1/profiles/${fixture.profileId}${operation === "export" ? "/exports" : ""}`;
+    const mutations = fixture.calls.filter(({path}) => path === mutationPath);
+    expect(mutations).toHaveLength(2);
+    const mutationBodies = await Promise.all(mutations.map(async ({init}) =>
+      JSON.parse(await new Response(init?.body).text()) as unknown));
+    expect(mutationBodies).toEqual([
+      expect.objectContaining({exact_label: fixture.label, idempotency_key: fixture.idempotency, step_up_grant_id: null}),
+      expect.objectContaining({exact_label: fixture.label, idempotency_key: fixture.idempotency, step_up_grant_id: fixture.grantId}),
+    ]);
+    expect(mutations.map(({init}) => new Headers(init?.headers).get("Idempotency-Key"))).toEqual([fixture.idempotency, fixture.idempotency]);
+    expect(window.localStorage.length).toBe(0);
+    expect(window.sessionStorage.length).toBe(0);
+    expect(window.location.hash).toBe("#/privacy-access");
+    expect(document.body.textContent).not.toContain(fixture.token);
+  });
+
+  it("clears protected initial views on a real facade session clear without reviving fixtures", async () => {
+    window.history.replaceState(null, "", "/#/people-identity");
+    const client = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: async () => new Response(canonicalJson({
+        active_profile_count: 1,
+        consent_health: "ok",
+        generated_at: "2026-09-20T09:00:00Z",
+        pending_operation_count: 0,
+        profile_count: 1,
+      }), {headers: {"Content-Type": "application/json", "DPoP-Nonce": "o".repeat(43)}}),
+      initialSession: authenticatedSession(),
+      signProof: async () => "proof.signature",
+    });
+    render(<App
+      adminClient={client}
+      initialCapabilities={readOnlyCapabilities()}
+      initialManagementViews={{profiles: profileList("Initial protected label")}}
+      initialSnapshot={freshSnapshot()}
+    />);
+    expect(screen.getByText("Initial protected label")).toBeVisible();
+    act(() => client.clearSession());
+    expect(screen.queryByText("Initial protected label")).toBeNull();
+    expect(screen.queryByText("Wake phrase only")).toBeNull();
+    fireEvent.click(screen.getByRole("link", {name: "Home"}));
+    fireEvent.click(screen.getByRole("link", {name: "People & identity"}));
+    expect(screen.queryByText("Initial protected label")).toBeNull();
+  });
+
+  it("invalidates affected initial caches only after an executed real profile deletion", async () => {
+    window.history.replaceState(null, "", "/#/privacy-access");
+    const fixture = profileTransport();
+    render(<App
+      adminClient={fixture.client}
+      initialCapabilities={writeCapabilities(["/api/v1/profiles/{profile_id}"])}
+      initialManagementViews={{
+        ...pendingApprovalViews(),
+        profiles: profileList(fixture.label),
+        backups: backupPage("stale-deleted-profile-backup", null),
+        memories: {items: [], next_cursor: null},
+        audit: {items: [], next_cursor: null},
+      }}
+    />);
+    const action = await screen.findByRole("button", {name: "Delete profile"});
+    await waitFor(() => expect(action).toBeEnabled());
+    fireEvent.click(action);
+    const dialog = screen.getByRole("dialog");
+    fireEvent.change(within(dialog).getByLabelText("Type the exact profile label"), {target: {value: fixture.label}});
+    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare profile deletion"}));
+    fireEvent.click(await screen.findByRole("button", {name: "Verify passkey and continue"}));
+    expect(await screen.findByText("Profile deletion completed.")).toBeVisible();
+    for (const [routeName, path] of [
+      ["Approvals", "/api/v1/approvals"],
+      ["Memory", "/api/v1/memories"],
+      ["Backups", "/api/v1/backups"],
+      ["Audit", "/api/v1/audit"],
+      ["People & identity", "/api/v1/profiles"],
+    ]) {
+      const before = fixture.calls.filter((call) => call.path === path).length;
+      fireEvent.click(screen.getByRole("link", {name: routeName}));
+      await waitFor(() => expect(fixture.calls.filter((call) => call.path === path).length).toBe(before + 1));
+    }
+    expect(screen.queryByText(fixture.label)).toBeNull();
+    expect(screen.queryByText("stale-deleted-profile-backup")).toBeNull();
+  });
+
+  it("invalidates only approval and audit cached metadata when a real export is issued", async () => {
+    window.history.replaceState(null, "", "/#/privacy-access");
+    const fixture = profileTransport();
+    Object.defineProperties(URL, {
+      createObjectURL: {configurable: true, value: vi.fn(() => "blob:export-cache")},
+      revokeObjectURL: {configurable: true, value: vi.fn()},
+    });
+    render(<App adminClient={fixture.client}
+      initialCapabilities={writeCapabilities(["/api/v1/profiles/{profile_id}/exports"])}
+      initialManagementViews={{...pendingApprovalViews(),
+        profiles: profileList(fixture.label), backups: backupPage("unaffected-backup", null),
+        memories: {items: [], next_cursor: null}, audit: {items: [], next_cursor: null},
+      }} />);
+    await prepareProfileExport(fixture);
+    fireEvent.click(await screen.findByRole("button", {name: "Verify passkey and continue"}));
+    await screen.findByRole("button", {name: "Save encrypted copy"});
+    for (const [routeName, path] of [["Approvals", "/api/v1/approvals"], ["Audit", "/api/v1/audit"]]) {
+      fireEvent.click(screen.getByRole("link", {name: routeName}));
+      await waitFor(() => expect(fixture.calls.filter((call) => call.path === path)).toHaveLength(1));
+    }
+    for (const [routeName, path] of [["Backups", "/api/v1/backups"], ["Memory", "/api/v1/memories"], ["People & identity", "/api/v1/profiles"]]) {
+      fireEvent.click(screen.getByRole("link", {name: routeName}));
+      expect(fixture.calls.filter((call) => call.path === path)).toHaveLength(0);
+    }
+    expect(screen.getByText(fixture.label)).toBeVisible();
+  });
+
+  it("does not let an old approval read repopulate views invalidated by a real profile export", async () => {
+    window.history.replaceState(null, "", "/#/approvals");
+    const fixture = profileTransport();
+    const stale = deferred<ManagementViews["approvals"]>();
+    const current = pendingApprovalViews().approvals!;
+    const fresh = {...current, items: current.items.map((item) => ({...item, summary: "Fresh authoritative approval"}))};
+    let reads = 0;
+    const read: AdminClient["read"] = ((key: Parameters<AdminClient["read"]>[0]) => {
+      if (key === "approvals") return ++reads === 1 ? stale.promise : Promise.resolve(fresh);
+      return fixture.client.read(key);
+    }) as AdminClient["read"];
+    Object.defineProperties(URL, {
+      createObjectURL: {configurable: true, value: vi.fn(() => "blob:read-race")},
+      revokeObjectURL: {configurable: true, value: vi.fn()},
+    });
+    render(<App adminClient={{...fixture.client, read}}
+      initialCapabilities={writeCapabilities(["/api/v1/profiles/{profile_id}/exports"])} />);
+    expect(reads).toBe(1);
+    fireEvent.click(screen.getByRole("link", {name: "Privacy & access"}));
+    await prepareProfileExport(fixture);
+    fireEvent.click(await screen.findByRole("button", {name: "Verify passkey and continue"}));
+    await screen.findByRole("button", {name: "Save encrypted copy"});
+    fireEvent.click(screen.getByRole("link", {name: "Approvals"}));
+    expect(await screen.findByText("Fresh authoritative approval")).toBeVisible();
+    await act(async () => stale.resolve(current));
+    expect(screen.queryByText("Approve server-prepared unit test action")).toBeNull();
+    expect(screen.getByText("Fresh authoritative approval")).toBeVisible();
+    expect(reads).toBe(2);
+  });
+
+  it("renders Profile data independently when privacy and access readers are unavailable", async () => {
+    window.history.replaceState(null, "", "/#/privacy-access");
+    const client = {
+      completeStepUp: vi.fn(),
+      downloadOneTime: vi.fn(),
+      isAuthenticated: () => true,
+      mutate: vi.fn(),
+      profilePage: vi.fn(async () => profileList("Independent profile")),
+      read: vi.fn().mockRejectedValue(new Error("unavailable")),
+      sessionRevision: () => 0,
+      subscribeSessionChanges: () => () => {},
+    };
+    render(<App adminClient={client} initialCapabilities={readOnlyCapabilities()} />);
+    expect(await screen.findByRole("heading", {name: "Profile data"})).toBeVisible();
+    expect(await screen.findByText("Independent profile")).toBeVisible();
+    expect(client.profilePage).toHaveBeenCalledOnce();
+    expect(client.read).not.toHaveBeenCalledWith("profiles");
+    expect(client.mutate).not.toHaveBeenCalled();
+  });
+
+  it("locks a generic prepared mutation synchronously against duplicate clicks", async () => {
+    const pending = deferred<unknown>();
+    const mutate = vi.fn(() => pending.promise) as unknown as AdminClient["mutate"];
+    const client: AdminClient = {
+      isAuthenticated: () => true,
+      mutate,
+      read: neverRead(),
+      subscribeStatusEvents: (onEvent) => {onEvent(freshStatus()); return () => {};},
+    };
+    render(<App
+      adminClient={client}
+      initialCapabilities={writeCapabilities(["/api/v1/approvals/{approval_id}/approve"])}
+      initialManagementViews={pendingApprovalViews()}
+    />);
+    fireEvent.click(screen.getByRole("link", {name: "Approvals"}));
+    const approve = screen.getByRole("button", {name: "Approve"});
+    fireEvent.click(approve);
+    fireEvent.click(approve);
+    expect(mutate).toHaveBeenCalledOnce();
+    await act(async () => pending.resolve({state: "accepted"}));
+  });
+
+  it("does not release a late generic factor after route exit", async () => {
+    const factor = deferred<string>();
+    const released = vi.fn();
+    const client: AdminClient = {
+      completeStepUp: vi.fn(() => factor.promise),
+      isAuthenticated: () => true,
+      mutate: vi.fn(async (_request, stepUp) => {
+        const grant = await stepUp({
+          code: "step_up_required",
+          display_text: "Exact prepared decision",
+          idempotency_key: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b",
+          prepared_mutation_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588c",
+          required_assurance: "passkey_verified",
+        });
+        released(grant);
+        return {state: "accepted"};
+      }) as NonNullable<AdminClient["mutate"]>,
+      read: neverRead(),
+      subscribeStatusEvents: (onEvent) => {onEvent(freshStatus()); return () => {};},
+    };
+    render(<App
+      adminClient={client}
+      initialCapabilities={writeCapabilities(["/api/v1/approvals/{approval_id}/approve"])}
+      initialManagementViews={pendingApprovalViews()}
+    />);
+    fireEvent.click(screen.getByRole("link", {name: "Approvals"}));
+    fireEvent.click(screen.getByRole("button", {name: "Approve"}));
+    const dialog = await screen.findByRole("dialog");
+    fireEvent.click(within(dialog).getByRole("button", {name: /Verify passkey/}));
+    fireEvent.click(screen.getByRole("link", {name: "Home"}));
+    await act(async () => factor.resolve("018f6d41-7b0d-7bb7-8c2a-64e7cbf2588d"));
+    expect(released).not.toHaveBeenCalled();
+    expect(screen.queryByRole("dialog")).toBeNull();
+  });
+
+  it("rejects a late generic prepared challenge after route exit", async () => {
+    const preparation = deferred<void>();
+    const rejected = deferred<void>();
+    const client: AdminClient = {
+      completeStepUp: vi.fn(), isAuthenticated: () => true, read: neverRead(),
+      subscribeStatusEvents: (onEvent) => {onEvent(freshStatus()); return () => {};},
+      mutate: vi.fn(async (_request, stepUp) => {
+        await preparation.promise;
+        try {
+          await stepUp({
+            code: "step_up_required", display_text: "Obsolete prepared review",
+            idempotency_key: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b",
+            prepared_mutation_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588c",
+            required_assurance: "passkey_verified",
+          });
+        } catch {rejected.resolve();}
+        return {state: "accepted"};
+      }) as NonNullable<AdminClient["mutate"]>,
+    };
+    render(<App adminClient={client}
+      initialCapabilities={writeCapabilities(["/api/v1/approvals/{approval_id}/approve"])}
+      initialManagementViews={pendingApprovalViews()} />);
+    fireEvent.click(screen.getByRole("link", {name: "Approvals"}));
+    fireEvent.click(screen.getByRole("button", {name: "Approve"}));
+    fireEvent.click(screen.getByRole("link", {name: "Home"}));
+    await act(async () => preparation.resolve());
+    expect(screen.queryByText("Obsolete prepared review")).toBeNull();
+    await rejected.promise;
+    expect(client.completeStepUp).not.toHaveBeenCalled();
+  });
+
   it("labels only numeric RFC1918 addresses as paired LAN origins", () => {
     expect(classifyRouteOrigin("192.168.1.8")).toBe("paired LAN");
     expect(classifyRouteOrigin("10.20.30.40")).toBe("paired LAN");
     expect(classifyRouteOrigin("172.31.255.254")).toBe("paired LAN");
     expect(classifyRouteOrigin("reachy.local")).toBe("unverified origin");
     expect(classifyRouteOrigin("tuntun.lan")).toBe("unverified origin");
     expect(classifyRouteOrigin("172.32.0.1")).toBe("unverified origin");
   });
 
   it("renders a fail-closed preview when Core has not supplied evidence", () => {
@@ -735,20 +1500,21 @@ describe("App", () => {
         kind: "overview_changed",
         occurred_at: "2026-08-27T09:00:00Z",
         profile_class: null,
         profile_id: null,
         sequence: 1,
         summary: "Authority fresh",
       });
     });
 
     fireEvent.click(screen.getByRole("button", {name: "Review provider"}));
+    await waitFor(() => expect(screen.getByRole("button", {name: "Disable provider"})).toBeEnabled());
     fireEvent.click(screen.getByRole("button", {name: "Disable provider"}));
 
     await waitFor(() => {
       expect(mutate).toHaveBeenCalledWith(
         {
           method: "POST",
           path: "/api/v1/providers/{provider}/review",
           pathParams: {provider: "qwen"},
           payload: {
             desired_review: {

## apps/admin/src/admin-root.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/admin-root.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/admin-root.tsx
index b228367..c638908 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/admin-root.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/admin-root.tsx
@@ -1,11 +1,11 @@
-import {useEffect, useMemo, useState} from "react";
+import {useEffect, useMemo, useRef, useState} from "react";
 
 import {App} from "./app";
 import {createAdminApiClient, type AdminApiClient} from "./api/owner-console-client";
 import {
   chooseInitialLocale,
   formatMessage,
   type Locale,
 } from "./i18n";
 import {LanguageControl} from "./language-control";
 
@@ -18,62 +18,132 @@ export function AdminRoot({
   client: providedClient,
   initialLocale,
 }: AdminRootProps = {}) {
   const client = useMemo(
     () => providedClient ?? createAdminApiClient(),
     [providedClient],
   );
   const [locale, setLocale] = useState<Locale>(
     () => initialLocale ?? chooseInitialLocale(),
   );
-  const [authenticated, setAuthenticated] = useState(() => client.isAuthenticated());
-  const [error, setError] = useState("");
-  const [pending, setPending] = useState(false);
+  const clientOwner = useMemo(
+    () => ({client, key: nextClientOwnerKey()}),
+    [client],
+  );
 
   useEffect(() => {
     document.documentElement.lang = locale;
   }, [locale]);
 
+  return (
+    <AdminSessionRoot
+      key={clientOwner.key}
+      client={clientOwner.client}
+      locale={locale}
+      onLocaleChange={setLocale}
+    />
+  );
+}
+
+let clientOwnerSequence = 0;
+
+function nextClientOwnerKey(): number {
+  clientOwnerSequence += 1;
+  return clientOwnerSequence;
+}
+
+function AdminSessionRoot({
+  client,
+  locale,
+  onLocaleChange,
+}: {
+  client: AdminApiClient;
+  locale: Locale;
+  onLocaleChange: (locale: Locale) => void;
+}) {
+  const [sessionRevision, setSessionRevision] = useState(() =>
+    client.sessionRevision(),
+  );
+  const [authenticated, setAuthenticated] = useState(() =>
+    client.isAuthenticated(),
+  );
+  const [error, setError] = useState("");
+  const [pending, setPending] = useState(false);
+  const attemptRef = useRef(0);
+
+  useEffect(() => {
+    let active = true;
+    const synchronizeSession = (revision: number) => {
+      if (!active) return;
+      setSessionRevision(revision);
+      setAuthenticated(client.isAuthenticated());
+    };
+    const unsubscribe = client.subscribeSessionChanges(synchronizeSession);
+    synchronizeSession(client.sessionRevision());
+    return () => {
+      active = false;
+      attemptRef.current += 1;
+      unsubscribe();
+    };
+  }, [client]);
+
   if (!authenticated) {
     return (
       <main className="login-shell">
         <section className="login-panel" aria-labelledby="login-title">
-          <LanguageControl locale={locale} onLocaleChange={setLocale} />
+          <LanguageControl locale={locale} onLocaleChange={onLocaleChange} />
           <p className="eyebrow">{formatMessage(locale, "login.kicker")}</p>
           <h1 id="login-title">{formatMessage(locale, "login.title")}</h1>
           <p>{formatMessage(locale, "login.copy")}</p>
           {error !== "" && (
             <p className="unavailable-state" role="alert">
               {error}
             </p>
           )}
           <button
             type="button"
             disabled={pending}
             onClick={() => {
               setPending(true);
               setError("");
+              const attempt = attemptRef.current + 1;
+              attemptRef.current = attempt;
               void client
                 .loginWithPasskey()
-                .then(() => setAuthenticated(true))
-                .catch(() => setError(formatMessage(locale, "login.error")))
-                .finally(() => setPending(false));
+                .then(() => {
+                  if (attemptRef.current !== attempt) return;
+                  setSessionRevision(client.sessionRevision());
+                  setAuthenticated(client.isAuthenticated());
+                })
+                .catch(() => {
+                  if (attemptRef.current === attempt) {
+                    setError(formatMessage(locale, "login.error"));
+                  }
+                })
+                .finally(() => {
+                  if (attemptRef.current === attempt) setPending(false);
+                });
             }}
           >
             {formatMessage(locale, pending ? "login.pending" : "login.submit")}
           </button>
         </section>
       </main>
     );
   }
 
   return (
     <App
+      key={sessionRevision}
       adminClient={client}
       locale={locale}
-      onLocaleChange={setLocale}
+      onLocaleChange={onLocaleChange}
       onLogout={() => {
-        void Promise.resolve(client.logout()).finally(() => setAuthenticated(false));
+        attemptRef.current += 1;
+        setPending(false);
+        setAuthenticated(false);
+        setError("");
+        void Promise.resolve(client.logout()).catch(() => undefined);
       }}
     />
   );
 }

## apps/admin/src/admin-root.test.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/admin-root.test.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/admin-root.test.tsx
index ece00de..4a65d24 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/admin-root.test.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/admin-root.test.tsx
@@ -1,56 +1,215 @@
-import {cleanup, fireEvent, render, screen, waitFor} from "@testing-library/react";
+import {
+  act,
+  cleanup,
+  fireEvent,
+  render,
+  screen,
+  waitFor,
+} from "@testing-library/react";
 import {afterEach, describe, expect, it, vi} from "vitest";
 
 import {AdminRoot} from "./admin-root";
-import type {AdminApiClient} from "./api/owner-console-client";
+import {
+  createAdminApiClient,
+  type AdminApiClient,
+  type FetchLike,
+  type LoopbackSessionView,
+} from "./api/owner-console-client";
 
 afterEach(() => {
   cleanup();
 });
 
 function rootClient(overrides: Partial<AdminApiClient> = {}): AdminApiClient {
   return {
     activatePrivacyShield: vi.fn(),
+    authorityFreshMs: vi.fn(() => 60_000),
+    backupPage: vi.fn(),
+    capabilities: vi.fn().mockRejectedValue(new Error("unavailable")),
     clearSession: vi.fn(),
     completeStepUp: vi.fn(),
     downloadOneTime: vi.fn(),
     isAuthenticated: vi.fn(() => false),
     loginWithPasskey: vi.fn(),
     logout: vi.fn(),
     mutate: vi.fn(),
     read: vi.fn(),
+    searchOwnerConsole: vi.fn(),
+    sessionRevision: vi.fn(() => 0),
+    subscribeSessionChanges: vi.fn(() => () => {}),
     subscribeStatusEvents: vi.fn(() => () => {}),
     ...overrides,
   } as AdminApiClient;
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
+function jsonResponse(status: number, value: unknown, nonce?: string): Response {
+  return new Response(canonicalJson(value), {
+    status,
+    headers: {
+      "Cache-Control": "no-store",
+      "Content-Type": "application/json",
+      ...(nonce === undefined ? {} : {"DPoP-Nonce": nonce}),
+    },
+  });
+}
+
+function session(marker = "t"): LoopbackSessionView {
+  return {
+    absolute_expires_at: "2026-09-20T10:00:00Z",
+    access_mode: "loopback",
+    csrf_token: null,
+    idle_expires_at: "2026-09-20T09:30:00Z",
+    loopback_token: marker.repeat(43),
+    proof_nonce: "n".repeat(43),
+  };
+}
+
+function passkeyOptions() {
+  return {
+    expires_at: "2026-09-20T09:05:00Z",
+    public_key_options_json_b64: btoa(
+      JSON.stringify({
+        allowCredentials: [{id: "AQIDBA", type: "public-key"}],
+        challenge: "BQYHCA",
+        rpId: "127.0.0.1",
+        userVerification: "required",
+      }),
+    )
+      .replaceAll("+", "-")
+      .replaceAll("/", "_")
+      .replace(/=+$/u, ""),
+  };
+}
+
+function credential(): PublicKeyCredential {
+  const bytes = (values: number[]) => new Uint8Array(values).buffer;
+  return {
+    rawId: bytes([1, 2, 3, 4]),
+    response: {
+      authenticatorData: bytes([5, 6, 7]),
+      clientDataJSON: bytes([8, 9, 10]),
+      signature: bytes([11, 12, 13]),
+      userHandle: null,
+    },
+    type: "public-key",
+  } as unknown as PublicKeyCredential;
+}
+
+function syntheticFetch(
+  overrides: (url: string) => Response | Promise<Response> | undefined = () =>
+    undefined,
+): FetchLike {
+  let nonceIndex = 0;
+  return vi.fn(async (input) => {
+    const url = String(input);
+    const overridden = overrides(url);
+    if (overridden !== undefined) return overridden;
+    nonceIndex += 1;
+    const nonce = String.fromCharCode(111 + (nonceIndex % 10)).repeat(43);
+    if (url.endsWith("/api/v1/capabilities")) {
+      return jsonResponse(
+        200,
+        {
+          access_mode: "loopback",
+          event_stream_paths: [],
+          feature_manifest_available: false,
+          generated_at: "2026-09-20T09:00:00Z",
+          lan_https_available: false,
+          mutation_paths: [],
+          owner_search_available: false,
+          read_paths: ["/api/v1/capabilities", "/api/v1/overview"],
+        },
+        nonce,
+      );
+    }
+    if (url.endsWith("/api/v1/overview")) {
+      return jsonResponse(
+        200,
+        {
+          active_profile_count: 0,
+          consent_health: "current",
+          generated_at: "2026-09-20T09:00:00Z",
+          pending_operation_count: 0,
+          profile_count: 0,
+        },
+        nonce,
+      );
+    }
+    throw new Error(`unexpected URL ${url}`);
+  });
+}
+
+function realClient(options: {
+  fetch?: FetchLike;
+  initialSession?: LoopbackSessionView;
+} = {}) {
+  return createAdminApiClient({
+    baseOrigin: "http://127.0.0.1:4173",
+    fetch: options.fetch ?? syntheticFetch(),
+    initialSession: options.initialSession,
+    signProof: async () => "proof.signature",
+  });
+}
+
 describe("AdminRoot", () => {
   it("renders a memory-only sign-in shell before reading owner data", () => {
     const client = rootClient();
 
-    render(<AdminRoot client={client} />);
+    render(<AdminRoot client={client} initialLocale="en" />);
 
     expect(screen.getByRole("heading", {name: "Sign in"})).toBeVisible();
     expect(screen.getByRole("button", {name: "Use owner passkey"})).toBeVisible();
     expect(client.read).not.toHaveBeenCalled();
     expect(window.localStorage.length).toBe(0);
     expect(window.sessionStorage.length).toBe(0);
   });
 
   it("logs out by clearing the memory session and returning to sign-in", async () => {
     const client = rootClient({
       isAuthenticated: vi.fn(() => true),
       read: vi.fn().mockRejectedValue(new Error("unavailable")),
     });
 
-    render(<AdminRoot client={client} />);
+    render(<AdminRoot client={client} initialLocale="en" />);
 
     await screen.findByRole("heading", {name: "Tuntun owner console"});
     screen.getByRole("button", {name: "Log out"}).click();
 
     await waitFor(() => {
       expect(client.logout).toHaveBeenCalledOnce();
     });
     expect(screen.getByRole("heading", {name: "Sign in"})).toBeVisible();
   });
 
@@ -84,11 +243,189 @@ describe("AdminRoot", () => {
     expect(document.documentElement.lang).toBe("en");
     expect(screen.getByRole("button", {name: "Use owner passkey"})).toBeVisible();
 
     fireEvent.change(screen.getByLabelText("Language"), {target: {value: "hi"}});
     screen.getByRole("button", {name: "मालिक पासकी का उपयोग करें"}).click();
 
     await screen.findByRole("heading", {name: "टुनटुन मालिक कंसोल"});
     expect(window.localStorage.length).toBe(0);
     expect(window.sessionStorage.length).toBe(0);
   });
+
+  it("unmounts protected state when the real client publishes authentication loss", async () => {
+    const client = realClient({initialSession: session()});
+
+    render(<AdminRoot client={client} initialLocale="en" />);
+
+    expect(
+      await screen.findByRole("heading", {name: "Tuntun owner console"}),
+    ).toBeVisible();
+    await act(async () => client.clearSession());
+
+    expect(screen.getByRole("heading", {name: "Sign in"})).toBeVisible();
+    expect(
+      screen.queryByRole("heading", {name: "Tuntun owner console"}),
+    ).toBeNull();
+  });
+
+  it("remounts protected state on a same-facade real session replacement", async () => {
+    Object.defineProperty(window.navigator, "credentials", {
+      configurable: true,
+      value: {get: vi.fn().mockResolvedValue(credential())},
+    });
+    const fetchImpl = syntheticFetch((url) => {
+      if (url.endsWith("/api/v1/auth/login/passkey/options")) {
+        return jsonResponse(200, passkeyOptions());
+      }
+      if (url.endsWith("/api/v1/auth/login/passkey/verify")) {
+        return jsonResponse(200, session("u"));
+      }
+      return undefined;
+    });
+    const client = realClient({fetch: fetchImpl, initialSession: session()});
+
+    render(<AdminRoot client={client} initialLocale="en" />);
+
+    const search = await screen.findByRole("searchbox");
+    fireEvent.change(search, {target: {value: "private query"}});
+    expect(search).toHaveValue("private query");
+
+    await act(async () => client.loginWithPasskey());
+
+    expect(await screen.findByRole("searchbox")).toHaveValue("");
+    expect(client.sessionRevision()).toBe(1);
+  });
+
+  it("keeps late same-facade login A signed out after B logs out and permits login C", async () => {
+    Object.defineProperty(window.navigator, "credentials", {
+      configurable: true,
+      value: {get: vi.fn().mockResolvedValue(credential())},
+    });
+    const loginAVerification = deferred<Response>();
+    const loginAVerificationDispatched = deferred<void>();
+    let verificationCount = 0;
+    const fetchImpl = syntheticFetch((url) => {
+      if (url.endsWith("/api/v1/auth/login/passkey/options")) {
+        return jsonResponse(200, passkeyOptions());
+      }
+      if (url.endsWith("/api/v1/auth/login/passkey/verify")) {
+        verificationCount += 1;
+        if (verificationCount === 1) {
+          loginAVerificationDispatched.resolve();
+          return loginAVerification.promise;
+        }
+        return jsonResponse(200, session(verificationCount === 2 ? "u" : "v"));
+      }
+      if (url.endsWith("/api/v1/auth/logout")) {
+        return new Response(null, {
+          status: 204,
+          headers: {
+            "Cache-Control": "no-store",
+            "DPoP-Nonce": "z".repeat(43),
+          },
+        });
+      }
+      return undefined;
+    });
+    const client = realClient({fetch: fetchImpl});
+
+    render(<AdminRoot client={client} initialLocale="en" />);
+
+    fireEvent.click(screen.getByRole("button", {name: "Use owner passkey"}));
+    await loginAVerificationDispatched.promise;
+    await act(async () => client.loginWithPasskey());
+    expect(
+      await screen.findByRole("heading", {name: "Tuntun owner console"}),
+    ).toBeVisible();
+
+    fireEvent.click(screen.getByRole("button", {name: "Log out"}));
+    expect(screen.getByRole("heading", {name: "Sign in"})).toBeVisible();
+    await waitFor(() => expect(client.isAuthenticated()).toBe(false));
+
+    loginAVerification.resolve(jsonResponse(200, session()));
+    await waitFor(() => {
+      expect(client.isAuthenticated()).toBe(false);
+      expect(
+        screen.getByRole("button", {name: "Use owner passkey"}),
+      ).toBeEnabled();
+    });
+
+    fireEvent.click(screen.getByRole("button", {name: "Use owner passkey"}));
+    expect(
+      await screen.findByRole("heading", {name: "Tuntun owner console"}),
+    ).toBeVisible();
+    expect(client.isAuthenticated()).toBe(true);
+  });
+
+  it("does not let an obsolete real-client login completion revive a replacement client", async () => {
+    Object.defineProperty(window.navigator, "credentials", {
+      configurable: true,
+      value: {get: vi.fn().mockResolvedValue(credential())},
+    });
+    const oldVerify = deferred<Response>();
+    const oldFetch = syntheticFetch((url) => {
+      if (url.endsWith("/api/v1/auth/login/passkey/options")) {
+        return jsonResponse(200, passkeyOptions());
+      }
+      if (url.endsWith("/api/v1/auth/login/passkey/verify")) {
+        return oldVerify.promise;
+      }
+      return undefined;
+    });
+    const oldClient = realClient({fetch: oldFetch});
+    const replacementClient = realClient();
+    const view = render(<AdminRoot client={oldClient} initialLocale="en" />);
+
+    screen.getByRole("button", {name: "Use owner passkey"}).click();
+    await waitFor(() => expect(oldFetch).toHaveBeenCalledTimes(2));
+    view.rerender(
+      <AdminRoot client={replacementClient} initialLocale="en" />,
+    );
+    oldVerify.resolve(jsonResponse(200, session("u")));
+    await waitFor(() => expect(oldClient.isAuthenticated()).toBe(true));
+
+    expect(screen.getByRole("heading", {name: "Sign in"})).toBeVisible();
+    expect(replacementClient.isAuthenticated()).toBe(false);
+  });
+
+  it("hides protected state before logout settles and ignores its obsolete completion", async () => {
+    const oldLogout = deferred<Response>();
+    const oldClient = realClient({
+      fetch: syntheticFetch((url) => {
+        if (url.endsWith("/api/v1/auth/logout")) return oldLogout.promise;
+        return undefined;
+      }),
+      initialSession: session(),
+    });
+    const replacementClient = realClient({
+      initialSession: session("u"),
+    });
+    const view = render(<AdminRoot client={oldClient} initialLocale="en" />);
+
+    await screen.findByRole("heading", {name: "Tuntun owner console"});
+    fireEvent.click(screen.getByRole("button", {name: "Log out"}));
+    expect(screen.getByRole("heading", {name: "Sign in"})).toBeVisible();
+
+    view.rerender(
+      <AdminRoot client={replacementClient} initialLocale="en" />,
+    );
+    expect(
+      await screen.findByRole("heading", {name: "Tuntun owner console"}),
+    ).toBeVisible();
+
+    oldLogout.resolve(
+      new Response(null, {
+        status: 204,
+        headers: {
+          "Cache-Control": "no-store",
+          "DPoP-Nonce": "z".repeat(43),
+        },
+      }),
+    );
+    await waitFor(() => expect(oldClient.isAuthenticated()).toBe(false));
+
+    expect(
+      screen.getByRole("heading", {name: "Tuntun owner console"}),
+    ).toBeVisible();
+    expect(replacementClient.isAuthenticated()).toBe(true);
+  });
 });

## tests/security/test_export_download_cleanup.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/tests/security/test_export_download_cleanup.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/security/test_export_download_cleanup.py
index f7db8f6..1225330 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/tests/security/test_export_download_cleanup.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/security/test_export_download_cleanup.py
@@ -8,20 +8,21 @@ from datetime import timedelta
 from pathlib import Path
 from typing import Protocol
 from uuid import UUID, uuid4
 
 import httpx
 import pytest
 from alembic import command as alembic_command
 from fastapi import FastAPI
 from starlette.types import Message
 from tuntun_contracts.actions import ActionReceipt
+from tuntun_contracts.memory import MemoryAudience
 from tuntun_contracts.policy import AdminSessionPrincipal, AuthContext
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
 from tuntun_core.adapters.sqlcipher.data_lifecycle import (
     SqlActionResultRepository,
     SqlOneTimeActionResultStore,
 )
 from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
 from tuntun_core.api.downloads import (
     ActionResultDownloadConsumer,
     DownloadArtifact,
@@ -48,20 +49,21 @@ from tuntun_core.services.storage_time import utc_storage
 from tests.integration.data_lifecycle.test_delete_backup_no_resurrection import (
     _run_delete_crash_boundary,
 )
 from tests.integration.data_lifecycle.test_export_delete import (
     NOW,
     SQLCIPHER_KEY,
     _action_result,
     _auth_with,
     _binding,
     _Clock,
+    _insert_child_lifecycle_memory_fixture_sql,
     _lifecycle_config,
     _LifecycleDatabase,
     _MutableClock,
     _private_path,
     _profile_delete_command_for,
     _receipt_for_result,
     _result_auth,
     _seed_deleted_profile_memory,
     _seed_deletion_inventory,
     _sql_profile_deletion_service,
@@ -586,24 +588,26 @@ async def test_profile_export_token_for_deleted_target_is_terminalized_by_profil
     household_id = uuid4()
     owner_id = uuid4()
     child_id = uuid4()
     _seed_deletion_inventory(
         lifecycle_database,
         household_id=household_id,
         profile_id=child_id,
         actor_id=owner_id,
         profile_class="k2",
     )
-    await _seed_deleted_profile_memory(
+    # Historical pre-action-boundary child row; cleanup must still handle it.
+    _insert_child_lifecycle_memory_fixture_sql(
         lifecycle_database,
         household_id=household_id,
-        profile_id=child_id,
+        subject_id=child_id,
+        audience=MemoryAudience.SUBJECT_PRIVATE,
     )
     deleted_api_result, deleted_api_receipt, deleted_api_auth = _result_with_receipt(
         household_id=household_id,
         subject_id=owner_id,
         profile_id=child_id,
         document={"profile": "deleted-child-api-export"},
     )
     deleted_direct_result, deleted_direct_receipt, deleted_direct_auth = _result_with_receipt(
         household_id=household_id,
         subject_id=owner_id,
@@ -684,24 +688,26 @@ async def test_profile_export_stream_rechecks_deleted_child_target_after_consump
     household_id = uuid4()
     owner_id = uuid4()
     child_id = uuid4()
     _seed_deletion_inventory(
         lifecycle_database,
         household_id=household_id,
         profile_id=child_id,
         actor_id=owner_id,
         profile_class="k2",
     )
-    await _seed_deleted_profile_memory(
+    # Historical pre-action-boundary child row; cleanup must still handle it.
+    _insert_child_lifecycle_memory_fixture_sql(
         lifecycle_database,
         household_id=household_id,
-        profile_id=child_id,
+        subject_id=child_id,
+        audience=MemoryAudience.SUBJECT_PRIVATE,
     )
     result, receipt, auth = _result_with_receipt(
         household_id=household_id,
         subject_id=owner_id,
         profile_id=child_id,
         document={"profile": "first-chunk-and-second-chunk"},
     )
     factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
     store = SqlOneTimeActionResultStore(factory, clock=clock)
     try:
@@ -761,24 +767,26 @@ async def test_production_action_result_download_consumer_rechecks_deleted_child
     household_id = uuid4()
     owner_id = uuid4()
     child_id = uuid4()
     _seed_deletion_inventory(
         lifecycle_database,
         household_id=household_id,
         profile_id=child_id,
         actor_id=owner_id,
         profile_class="k2",
     )
-    await _seed_deleted_profile_memory(
+    # Historical pre-action-boundary child row; cleanup must still handle it.
+    _insert_child_lifecycle_memory_fixture_sql(
         lifecycle_database,
         household_id=household_id,
-        profile_id=child_id,
+        subject_id=child_id,
+        audience=MemoryAudience.SUBJECT_PRIVATE,
     )
     result, receipt, auth = _result_with_receipt(
         household_id=household_id,
         subject_id=owner_id,
         profile_id=child_id,
         document={"profile": "production-consumer-first-and-second"},
     )
     factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
     store = SqlOneTimeActionResultStore(factory, clock=clock)
     chunker = _GatedPayloadChunker(len(b'{"profile":"production'))
@@ -860,24 +868,26 @@ async def test_startup_reconciliation_terminalizes_deleted_target_export_after_t
     household_id = uuid4()
     owner_id = uuid4()
     child_id = uuid4()
     _seed_deletion_inventory(
         lifecycle_database,
         household_id=household_id,
         profile_id=child_id,
         actor_id=owner_id,
         profile_class="k2",
     )
-    await _seed_deleted_profile_memory(
+    # Historical pre-action-boundary child row; cleanup must still handle it.
+    _insert_child_lifecycle_memory_fixture_sql(
         lifecycle_database,
         household_id=household_id,
-        profile_id=child_id,
+        subject_id=child_id,
+        audience=MemoryAudience.SUBJECT_PRIVATE,
     )
     result, receipt, auth = _result_with_receipt(
         household_id=household_id,
         subject_id=owner_id,
         profile_id=child_id,
         document={"profile": "crashed-deleted-child-export"},
     )
     factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
     store = SqlOneTimeActionResultStore(factory, clock=clock)
     try:
@@ -1281,25 +1291,27 @@ async def test_memory_export_token_for_deleted_child_target_is_terminalized_by_p
     household_id = uuid4()
     owner_id = uuid4()
     child_id = uuid4()
     _seed_deletion_inventory(
         lifecycle_database,
         household_id=household_id,
         profile_id=child_id,
         actor_id=owner_id,
         profile_class="k2",
     )
-    child_memory_id = await _seed_deleted_profile_memory(
+    # Historical pre-action-boundary child row; cleanup must still handle it.
+    child_memory_id = _insert_child_lifecycle_memory_fixture_sql(
         lifecycle_database,
         household_id=household_id,
-        profile_id=child_id,
-    )
+        subject_id=child_id,
+        audience=MemoryAudience.SUBJECT_PRIVATE,
+    ).memory_id
     owner_memory_id = await _seed_deleted_profile_memory(
         lifecycle_database,
         household_id=household_id,
         profile_id=owner_id,
     )
     route_result, route_receipt, route_auth = _memory_result_with_receipt(
         household_id=household_id,
         actor_id=owner_id,
         target_profile_id=child_id,
         memory_id=child_memory_id,
@@ -1423,25 +1435,27 @@ async def test_memory_export_stream_rechecks_deleted_child_target_after_consumpt
     household_id = uuid4()
     owner_id = uuid4()
     child_id = uuid4()
     _seed_deletion_inventory(
         lifecycle_database,
         household_id=household_id,
         profile_id=child_id,
         actor_id=owner_id,
         profile_class="k2",
     )
-    child_memory_id = await _seed_deleted_profile_memory(
+    # Historical pre-action-boundary child row; cleanup must still handle it.
+    child_memory_id = _insert_child_lifecycle_memory_fixture_sql(
         lifecycle_database,
         household_id=household_id,
-        profile_id=child_id,
-    )
+        subject_id=child_id,
+        audience=MemoryAudience.SUBJECT_PRIVATE,
+    ).memory_id
     result, receipt, auth = _memory_result_with_receipt(
         household_id=household_id,
         actor_id=owner_id,
         target_profile_id=child_id,
         memory_id=child_memory_id,
         document={"memory": "first-chunk-and-second-chunk"},
     )
     factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
     store = SqlOneTimeActionResultStore(factory, clock=clock)
     chunker = _GatedPayloadChunker(len(b'{"memory":"first'))
@@ -1517,25 +1531,27 @@ async def test_startup_reconciliation_cancels_deleted_target_memory_export_after
     household_id = uuid4()
     owner_id = uuid4()
     child_id = uuid4()
     _seed_deletion_inventory(
         lifecycle_database,
         household_id=household_id,
         profile_id=child_id,
         actor_id=owner_id,
         profile_class="k2",
     )
-    child_memory_id = await _seed_deleted_profile_memory(
+    # Historical pre-action-boundary child row; cleanup must still handle it.
+    child_memory_id = _insert_child_lifecycle_memory_fixture_sql(
         lifecycle_database,
         household_id=household_id,
-        profile_id=child_id,
-    )
+        subject_id=child_id,
+        audience=MemoryAudience.SUBJECT_PRIVATE,
+    ).memory_id
     result, receipt, auth = _memory_result_with_receipt(
         household_id=household_id,
         actor_id=owner_id,
         target_profile_id=child_id,
         memory_id=child_memory_id,
         document={"memory": "crashed-deleted-child-memory-export"},
     )
     factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
     store = SqlOneTimeActionResultStore(factory, clock=clock)
     try:
@@ -1579,25 +1595,27 @@ async def test_memory_export_publish_rejects_mismatched_memory_profile_binding(
     household_id = uuid4()
     owner_id = uuid4()
     child_id = uuid4()
     _seed_deletion_inventory(
         lifecycle_database,
         household_id=household_id,
         profile_id=child_id,
         actor_id=owner_id,
         profile_class="k2",
     )
-    child_memory_id = await _seed_deleted_profile_memory(
+    # Historical pre-action-boundary child row; cleanup must still handle it.
+    child_memory_id = _insert_child_lifecycle_memory_fixture_sql(
         lifecycle_database,
         household_id=household_id,
-        profile_id=child_id,
-    )
+        subject_id=child_id,
+        audience=MemoryAudience.SUBJECT_PRIVATE,
+    ).memory_id
     result, _receipt, _auth = _memory_result_with_receipt(
         household_id=household_id,
         actor_id=owner_id,
         target_profile_id=child_id,
         memory_id=child_memory_id,
         profile_id=owner_id,
         document={"memory": "mismatched-memory-profile-binding"},
     )
     factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
     store = SqlOneTimeActionResultStore(factory, clock=clock)

## docs/superpowers/specs/2026-09-20-profile-lifecycle-browser-design.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/docs/superpowers/specs/2026-09-20-profile-lifecycle-browser-design.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-20-profile-lifecycle-browser-design.md
index 9fe33f0..21adddf 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/docs/superpowers/specs/2026-09-20-profile-lifecycle-browser-design.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-20-profile-lifecycle-browser-design.md
@@ -159,20 +159,38 @@ actions cannot roll back an already sent mutation or revoke an owner-saved copy.
 Parent Privacy Shield invocation advances the local epoch before awaiting its
 network result. Logout invalidates locally before awaiting remote revocation.
 Do not clear remote-revocation authority merely to make the UI disappear. Preserve
 existing control behavior and report incomplete activation truthfully.
 
 Only one owner mutation/factor flow may own the UI at a time. Coordinate the
 dedicated operation's busy state with the parent's generic mutation gate without
 blocking the preemptive Privacy Shield or logout controls. This prevents unrelated
 dialogs from acquiring factors concurrently; it does not change server policy.
 
+### Final-review integration clarification
+
+After validated executed deletion, clear the controller-owned profile page,
+cursor/history and seed reuse before the fresh first-page request. A pending or
+failed refresh must not keep the deleted profile actionable. Restore focus after
+React commits closure and page invalidation, using the Profile data heading when
+the opener is deleted; no queued stale restoration may steal a new operation's
+focus. Ordinary page navigation need not discard its previous page on failure.
+
+Keep the existing global Privacy Shield/logout controls outside the panel, and
+provide directly reachable equivalents inside every stage of the modal through an
+optional parent-owned `preemptiveControls?: React.ReactNode` slot. App reuses the
+same current availability and synchronous invalidation handlers in both locations;
+the panel introduces no privacy/auth/network behavior. The focus trap includes the
+equivalent controls. Raising the covered rail would not solve keyboard modality,
+and removing focus containment would weaken the accepted dialog. This is a small
+internal accessibility/integration refinement, not a new product authority choice.
+
 ## Browser artifact lifetime
 
 Accept exactly a nonempty `Uint8Array` of at most 2,097,152 bytes, fixed filename
 `profile-export.ttbk` and `application/octet-stream`. Check before allocating a
 Blob. Do not parse or decrypt ciphertext. Create one Blob URL for the current
 operation, clear the original mutable bytes after Blob ownership is established,
 and expose it only as a download, never navigation or preview.
 
 Keep the ready link for at most 60 seconds; expiry revokes it and requires an
 explicit future operation, never reuses the consumed token. A user click schedules

## docs/superpowers/plans/2026-09-20-profile-lifecycle-browser.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/docs/superpowers/plans/2026-09-20-profile-lifecycle-browser.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-20-profile-lifecycle-browser.md
index 97a35e9..783fe35 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/docs/superpowers/plans/2026-09-20-profile-lifecycle-browser.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-20-profile-lifecycle-browser.md
@@ -49,20 +49,21 @@ export type ProfileLifecyclePanelProps = {
   client: ProfileLifecycleClient | null;
   actionAuthorityFresh: () => boolean;
   exportAvailable: boolean;
   deleteAvailable: boolean;
   privacyBlocked: boolean;
   invalidationSignal: AbortSignal;
   initialProfiles?: AdminReadViews["profiles"];
   locale: Locale;
   onBusyChange: (busy: boolean) => void;
   onMutationComplete: (operation: "export" | "delete") => void;
+  preemptiveControls?: React.ReactNode;
 };
 export function ProfileLifecyclePanel(props: ProfileLifecyclePanelProps): React.ReactElement;
 ```
 
 The callback's current freshness value is tested after awaits, not captured as an
 old boolean. The parent aborts its supplied signal synchronously on privacy/logout
 or route invalidation; the panel also cleans up on unmount and session revision.
 An invalidated signal never admits more work. Parent may create a new local signal
 generation for future explicitly initiated work, subject to unchanged authority.
 
@@ -74,70 +75,70 @@ generation for future explicitly initiated work, subject to unchanged authority.
 - Create: `apps/admin/src/api/profile-lifecycle-contract.ts`
 - Modify: `tests/unit/admin/client.test.ts`
 - Modify: `apps/admin/src/api/owner-console-client.test.ts`
 - Create: `apps/admin/src/api/profile-lifecycle-contract.test.ts`
 
 **Interfaces:** Produce the Task1 interfaces above for Task2. Keep all generated
 wire options closed, generic client APIs backward compatible, and unrelated
 mutation branches unchanged. Send root a brief interface-ready message as soon
 as these signatures exist, without claiming completion before tests/review.
 
-- [ ] Add exact-result RED tests before guards. Literal rejection fixtures include:
+- [x] Add exact-result RED tests before guards. Literal rejection fixtures include:
 
   ```ts
   expect(() => requireProfileExportResult({state: "accepted"})).toThrow();
   expect(() => requireProfileExportResult({one_time_token: "t".repeat(32), expires_in_seconds: true})).toThrow();
   expect(() => requireProfileDeleteResult({operation_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b", state: "pending"})).toThrow();
   ```
 
   Cover every missing/extra field, invalid token/UUID, noninteger/out-of-range expiry,
   array/null/incorrect primitive. Successful values are exact generated-derived
   types with token32..512 Base64URL/expiry1..60 and deletion state only executed.
   Run from `apps/admin`: `node node_modules/vitest/vitest.mjs run src/api/profile-lifecycle-contract.test.ts`.
   Record the intended missing validation, not an unrelated setup error.
 
-- [ ] Implement the two exact guards, and await/use them in only the corresponding
+- [x] Implement the two exact guards, and await/use them in only the corresponding
   `runC15Mutation` branches. Correct the existing profile fixtures to actual token/
   executed responses and passkey challenge. Keep exact-label and idempotency/nonce
   assertions. Test the real high-level client rejects invalid response payloads,
   not merely the standalone validators.
 
-- [ ] Add `profilePage` RED using real facade with synthetic fetch/nonce sequence:
+- [x] Add `profilePage` RED using real facade with synthetic fetch/nonce sequence:
   cursor-only request, opaque Base64URL cursor, page validation, same-facade session
   replacement while awaiting response, and `read("profiles")` first-page delegation.
   Implement from the existing exact concrete-client capture/recheck pattern in
   `readBackupPage`; preserve default limit/omitted filters and no fallback data.
 
-- [ ] Add scoped-cancellation RED cases to the existing real low-level client tests.
+- [x] Add scoped-cancellation RED cases to the existing real low-level client tests.
   Use controlled promises/streams rather than sleeps: already aborted; queued
   download; queued header behind another control; proof signing before dispatch;
   dispatched pending header with rejecting transport; dispatched pending header
   with a late resolving response; synchronous raw acceptance/handoff; pending
   metadata; body read; completion/abort boundary. Assert actual I/O, stream cancel,
   exact auth/nonce outcome, prompt caller rejection and retained internal queue order.
 
-- [ ] Add out-of-band signal support. Propagate only to this download's owned
+- [x] Add out-of-band signal support. Propagate only to this download's owned
   controller, track actual transport dispatch separately from synchronous accepted
   response/fresh nonce, and remove listeners on every exit. Before dispatch, abort
   sends no GET and preserves auth. After dispatch with no accepted fresh nonce,
   clear uncertain loopback authority. After accepted headers, abort only this stream.
   Keep original response cleanup ownership, body/header deadlines, serialized lane,
   bounded buffers and logout behavior. Do not replace the internal queue tail with
   an early-abort Promise.race result. No signal in generated runtime options.
 
-- [ ] Exercise scoped signal through real `downloadOneTime`, including no duplicate
+- [x] Exercise scoped signal through real `downloadOneTime`, including no duplicate
   redemption, preserved byte/media/name metadata, generic512MiB bound unchanged,
   and activation/logout concurrency after known nonce. Cover rejected/wrong signal
   shapes only to the extent required by the public TypeScript/runtime boundary;
   no logging signal reasons or private sentinels.
 
-- [ ] Run covering command from `apps/admin`:
+- [x] Run covering command from `apps/admin`:
   `node node_modules/vitest/vitest.mjs run ../../tests/unit/admin/client.test.ts src/api/owner-console-client.test.ts src/api/profile-lifecycle-contract.test.ts`.
   Run TypeScript and scoped ESLint. Report full commands/RED/GREEN/covering output,
   changed paths/hashes and any shared in-progress typing caveat; never fix another
   owner's files. Freeze for independent task review.
 
 ### Task 2: Dedicated initial-flow panel and ephemeral encrypted download handoff
 
 **Files:**
 - Create: `apps/admin/src/profile-lifecycle.tsx`
 - Create: `apps/admin/src/profile-lifecycle.test.tsx`
@@ -146,148 +147,158 @@ as these signatures exist, without claiming completion before tests/review.
 - Modify: `apps/admin/src/i18n.ts`
 - Modify: `apps/admin/src/i18n.test.ts`
 - Modify: `apps/admin/src/styles/global.css` (new component rules only)
 
 **Interfaces:** Consume Task1 methods/guards and expose exactly
 `ProfileLifecyclePanelProps` above. The new profile download helper owns Blob URL
 and byte cleanup; it must be used by the panel, not a test-only abstraction.
 Do not edit App or either API client. Task2 may initially test the artifact helper
 independently while Task1 publishes its small exact-result module.
 
-- [ ] Add artifact-helper RED tests using actual Uint8Array/Blob and observed DOM
+- [x] Add artifact-helper RED tests using actual Uint8Array/Blob and observed DOM
   URL APIs: reject wrong metadata, empty/oversized bytes; no Blob on invalid input;
   clear original bytes after successful Blob copy; revoke once on cancel/expiry;
   cleanup on URL/click exceptions; no preview/navigation; handed-off status is not
   saved-to-disk. Size boundary is1 and2,097,152 bytes; fixed name/media from design.
 
-- [ ] Implement a small artifact resource used by the panel. One object URL,60s
+- [x] Implement a small artifact resource used by the panel. One object URL,60s
   maximum ready-link lifetime, explicit user download click, post-click-task revoke,
   immediate invalidation revoke and idempotent cleanup. Suppress stale completions
   and wipe late-returned byte buffers before discarding them. Do not decrypt TTBK.
 
-- [ ] Add panel RED for the initial real sequence: page/select exact profile, raw
+- [x] Add panel RED for the initial real sequence: page/select exact profile, raw
   label confirmation, one `mutate`, require passkey prepared review, one verification,
   grant-release marker, exact token response, one download, explicit browser handoff.
   Separately prove delete only publishes completion for exact executed result.
   A direct200 without the operation's own challenge/grant release must fail.
 
-- [ ] Implement the dedicated operation state machine from the design event table.
+- [x] Implement the dedicated operation state machine from the design event table.
   Use a synchronous duplicate-submit lock and exact operation/generation references.
   Display the server review as text before Verify passkey; reject weaker assurance.
   Recheck current auth/revision/freshness/capability/privacy/signal before grant
   release and publication. No callback may resolve or clear a newer operation.
   On pre-grant cancel say cancelled-before-execution; after grant release only
   unconfirmed outcome, never rollback. No automatic retry/recovery/error-code policy.
 
-- [ ] Add paging and invalidation tests: full First/Back/Next,32cursor history bound,
+- [x] Add paging and invalidation tests: full First/Back/Next,32cursor history bound,
   cursor/filter fidelity, selection cleared on page changes, unavailable versus
   empty, stale page after session change, same facade new session, unmount, parent
   signal abort, privacy state change, future freshness loss during passkey/download,
   and pending/body/ready-link cleanup. Observe scoped download signal abortion.
 
-- [ ] Render the section independently of privacy/access readiness. Keep encrypted
+- [x] Render the section independently of privacy/access readiness. Keep encrypted
   export-copy warning visible; exact label equality includes combining characters,
   whitespace and Hindi. Hide unavailable mutation controls per capability; disable
   when auth/freshness/currentness is missing. Keep Privacy Shield outside the panel.
   Add matching English/Hindi messages and only scoped styles using existing tokens.
 
-- [ ] Add keyboard/focus tests for open/Tab/Shift-Tab/Escape/close, focus restoration
+- [x] Add keyboard/focus tests for open/Tab/Shift-Tab/Escape/close, focus restoration
   after deleted opener, status/alert semantics, no HTML execution from labels or
   review text, no private browser storage/history/logging, and no retained token in
   DOM after consumption. Read the real current backend/client shape for fixtures.
 
-- [ ] Run from `apps/admin`:
+- [x] Run from `apps/admin`:
   `node node_modules/vitest/vitest.mjs run src/profile-lifecycle.test.tsx src/profile-download.test.ts src/i18n.test.ts`.
   Run TypeScript/scoped ESLint. Report RED/GREEN/full covering commands/results,
   owned file hashes and limits. Freeze for task review; no real browser claim.
 
 ### Task 3: App ownership, source independence and complete browser-client integration
 
 **Files (root-owned):**
 - Modify: `apps/admin/src/app.tsx`
 - Modify: `apps/admin/src/app.test.tsx`
 - Modify: `apps/admin/src/admin-root.tsx`
 - Modify: `apps/admin/src/admin-root.test.tsx`
 
 **Interfaces:** Consume reviewed Task1/2 APIs. Use a stable real facade or null if
 the required methods are absent; do not reconstruct a changing facade on every
 render. Retain existing startup/capability/SSE policy and other management routes.
 
-- [ ] Add RED proving Profile data is present with independently available profiles
+- [x] Add RED proving Profile data is present with independently available profiles
   while privacy/access reads are unavailable, and absent/unavailable capabilities
   cannot dispatch a mutation. Add a real-client integration fixture with actual
   synthetic nonce/passkey-options/assertion/verify/profile200/download responses.
   Render App without mocking the lifecycle component or its client mutation path.
 
-- [ ] Extend App's client Pick for new methods and place the panel alongside the
+- [x] Extend App's client Pick for new methods and place the panel alongside the
   existing PrivacyAccessView, not inside its combined ready gate. Supply current
   freshness and capabilities, locale, optional initial fixture page and callbacks.
   Keep profile paging controller-owned so App does not issue duplicate profile loads.
 
-- [ ] Add a parent invalidation controller/ref. At privacy activation, logout and
+- [x] Add a parent invalidation controller/ref. At privacy activation, logout and
   route exit, synchronously abort the old signal before awaiting remote work or
   publishing navigation. Invalidate on hash navigation too. Create a new signal
   generation only for future eligible work. Coordinate lifecycle busy state with
   generic mutation start; never block preemptive Privacy Shield or logout.
 
-- [ ] Observe actual session revisions at the root, clear protected state on auth
+- [x] Observe actual session revisions at the root, clear protected state on auth
   loss, and remount/clear on same-facade session replacement. Do not restore initial
   protected fixture/cache state in a new session. Guard async login/logout completions
   by the current client/attempt so an obsolete result cannot revive a session.
   Add real-client/session event tests, not only rerendered booleans.
 
-- [ ] On executed deletion invalidate profiles, memories, backups, approvals and
+- [x] On executed deletion invalidate profiles, memories, backups, approvals and
   audit; refresh only currently visible authorized data and reset profile paging.
   On export issuance invalidate approvals/audit metadata. Track a read generation
   so old in-flight responses cannot refill invalidated or new-session views. Never
   optimistically remove a profile or cache decrypted export bytes.
 
-- [ ] Complete actual App->real client->synthetic transport happy paths for export
+- [x] Complete actual App->real client->synthetic transport happy paths for export
   and delete, plus duplicate clicks, cancellation/late factor, malformed results,
   logout/privacy/route/session races, actual one-time redemption, missing methods,
   missing capability/SSE freshness and unchanged unrelated controls. Verify no
   network listener, real credentials or real browser is involved.
 
-- [ ] Run App/root covering suites then full admin Vitest, TypeScript, ESLint and
+- [x] Run App/root covering suites then full admin Vitest, TypeScript, ESLint and
   production build. Independent Task3 review includes app/cache/ownership delta
   plus recorded Task1/2 reviewed contracts; final integrated review covers all.
 
 ## Root final verification and handoff
 
-- [ ] Capture `profile-lifecycle-browser` baseline with the existing artifact helper
+Final-review correction: all three Important findings from final-review-v1 are
+handled in one wave per .superpowers/sdd/profile-lifecycle-browser-final-fix-brief.md:
+clear controller-owned page/history after executed delete, post-commit focus
+restoration with real deferred refresh tests, and parent-owned equivalent controls
+inside the modal while retaining the global controls. Final-v2 independent review
+approves the integrated correction with no Critical/Important findings. Root's
+334-test full admin run, TypeScript, full ESLint and production build passed;
+backend compatibility remains 120 passed with three retained warnings. Final
+source hashes and original dirty-work preservation were checked before closeout.
+
+- [x] Capture `profile-lifecycle-browser` baseline with the existing artifact helper
   before code; preserve existing owner-memory final-v2 package. Root baseline174
   frontend cases already passed on unchanged pre-feature source, exec88586terminal.
-- [ ] Resolve each task's Spec/Quality review and cross-task caveats before acceptance.
+- [x] Resolve each task's Spec/Quality review and cross-task caveats before acceptance.
   Generate unique incremental diff/hash packages using the captured dirty baseline,
   not HEAD-to-HEAD. Any corrective source delta needs covering tests and re-review.
-- [ ] Run complete admin verification from `apps/admin`:
+- [x] Run complete admin verification from `apps/admin`:
 
   ```sh
   node node_modules/vitest/vitest.mjs run
   node node_modules/typescript/bin/tsc --noEmit
   ```
 
   From worktree root:
 
   ```sh
   node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src apps/admin/vite.config.ts tests/unit/admin tests/e2e tests/ui --max-warnings 0
   ```
 
   Create a private directory with `mktemp -d` and run the existing Vite entry from
   `apps/admin` with `build --outDir` set to that exact directory. No install or
   listener is needed. Record actual output/path; do not assume a build from typing.
-- [ ] Run `.venv/bin/pytest tests/integration/api/test_owner_profile_routes.py tests/security/test_downloads.py tests/security/test_export_download_cleanup.py tests/contract/test_owner_api_openapi.py -q --tb=short` once as backend compatibility evidence. Do not sum overlapping runs.
-- [ ] Inspect source for browser storage/logging/URL/private-label leaks, broad
+- [x] Run `.venv/bin/pytest tests/integration/api/test_owner_profile_routes.py tests/security/test_downloads.py tests/security/test_export_download_cleanup.py tests/contract/test_owner_api_openapi.py -q --tb=short` once as backend compatibility evidence. Do not sum overlapping runs.
+- [x] Inspect source for browser storage/logging/URL/private-label leaks, broad
   invalidation or unrelated auth changes. Prove retained prior dirty hashes,
   unchanged HEAD/empty index and completed source hashes. All material findings
   resolved before the final review/acceptance gate.
-- [ ] Record completion as the initial offline browser workflow only, with actual
+- [x] Record completion as the initial offline browser workflow only, with actual
   visual/installed/capability/physical gates and broader Phase1 work still open.
 
 ## Plan self-review
 
 Task1 supplies real client prerequisites; Task2 owns full ephemeral state/handoff;
 Task3 consumes both through actual client transport and parent control/currentness.
 Signal and client/result names agree across tasks. No task edits another's files.
 The spec's publication, paging, cancellation, accessibility and invalidation
 requirements each have concrete test coverage above. No unanswered recovery,
 recipient or installed-policy decision is silently chosen.
