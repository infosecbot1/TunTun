# profile-lifecycle-browser incremental review task-3-v2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/admin/src/app.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/app.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.tsx
index 987873e..a85da2e 100644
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
@@ -600,20 +736,21 @@ export function App({
 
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
 
   return (
     <div className="owner-console">
       <a className="skip-link" href="#owner-workspace">
         {t("skip.ownerWorkspace")}
@@ -625,21 +762,25 @@ export function App({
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
+          <button className="logout-button" type="button" onClick={() => {
+            invalidateLocalOperations();
+            setAuthorityValidUntilMs(null);
+            onLogout();
+          }}>
             {t("action.logout")}
           </button>
         )}
 
         <nav className="route-list" aria-label={t("nav.label")}>
           {routes.map((item) => (
             <a
               key={item.id}
               className="route-button"
               href={`#/${item.id}`}
@@ -752,37 +893,51 @@ export function App({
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
@@ -810,21 +965,21 @@ export function App({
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
index 81b2062..36f1748 100644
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
@@ -200,21 +214,604 @@ function privacyAccessViews(): Partial<ManagementViews> {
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
+        if (body.step_up_grant_id === null && !options.directSuccess) return json({
+          code: "step_up_required", display_text: `Exact server review: ${label}`,
+          idempotency_key: idempotency, prepared_mutation_id: preparedId, required_assurance: "passkey_verified",
+        }, 428);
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
+    if (invalidation === "privacy") fireEvent.click(screen.getByRole("button", {name: "Activate Privacy Shield"}));
+    if (invalidation === "logout") fireEvent.click(screen.getByRole("button", {name: "Log out"}));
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
+    if (invalidation === "privacy") fireEvent.click(screen.getByRole("button", {name: "Activate Privacy Shield"}));
+    if (invalidation === "logout") fireEvent.click(screen.getByRole("button", {name: "Log out"}));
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
+    expect(screen.getByRole("button", {name: "Activate Privacy Shield"})).toBeEnabled();
+    expect(screen.getByRole("button", {name: "Log out"})).toBeEnabled();
+    await act(async () => pendingAccess.resolve({state: "accepted"}));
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
@@ -735,20 +1332,21 @@ describe("App", () => {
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
