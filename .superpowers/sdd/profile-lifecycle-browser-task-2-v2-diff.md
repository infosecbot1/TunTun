# profile-lifecycle-browser incremental review task-2-v2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/admin/src/profile-lifecycle.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/profile-lifecycle.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/profile-lifecycle.tsx
index e69de29..76711a1 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/profile-lifecycle.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/profile-lifecycle.tsx
@@ -0,0 +1,834 @@
+import {
+  useCallback,
+  useEffect,
+  useLayoutEffect,
+  useRef,
+  useState,
+  type KeyboardEvent as ReactKeyboardEvent,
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
+  const restoreFocus = useCallback(() => {
+    const target = openerRef.current;
+    openerRef.current = null;
+    if (target?.isConnected) target.focus();
+    else sectionHeadingRef.current?.focus();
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
+      queueMicrotask(restoreFocus);
+    },
+    [releaseOwnedResources, restoreFocus, setBusy],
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
+    const generation = ++pageGenerationRef.current;
+    const revision = activeClient.sessionRevision();
+    setPageState((value) => ({...value, failed: false, pending: true}));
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
+      setPageState((value) => ({...value, failed: true, pending: false}));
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
+        setOperation(null);
+        setStatus(formatMessage(locale, "profiles.deleteExecuted"));
+        queueMicrotask(restoreFocus);
+        loadPage(null, []);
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
+          queueMicrotask(restoreFocus);
+        } else if (reason === "handed-off") {
+          setOperation(null);
+          setStatus(formatMessage(locale, "profiles.downloadRequested"));
+          queueMicrotask(restoreFocus);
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
+      queueMicrotask(restoreFocus);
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
index e69de29..2b04cff 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/profile-lifecycle.test.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/profile-lifecycle.test.tsx
@@ -0,0 +1,882 @@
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
+async function openAndConfirm(action: "Delete profile" | "Export encrypted copy") {
+  fireEvent.click(screen.getByRole("button", {name: action}));
+  const dialog = screen.getByRole("dialog");
+  const input = within(dialog).getByRole("textbox", {
+    name: "Type the exact profile label",
+  });
+  fireEvent.change(input, {target: {value: exactLabel}});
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
+  it("restores focus to the section heading when deletion removes its opener", async () => {
+    const harness = createHarness(async (_request, stepUp) => {
+      await stepUp(prepared);
+      return {operation_id: OPERATION_ID, state: "executed"};
+    });
+    const onMutationComplete = vi.fn(() => {
+      screen.getByRole("button", {name: "Delete profile"}).remove();
+    });
+    render(<ProfileLifecyclePanel {...props(harness, {onMutationComplete})} />);
+    const dialog = await openAndConfirm("Delete profile");
+    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare profile deletion"}));
+    fireEvent.click(await within(dialog).findByRole("button", {name: "Verify passkey and continue"}));
+
+    const heading = screen.getByRole("heading", {name: "Profile data"});
+    await waitFor(() => expect(heading).toHaveFocus());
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
index dc65ed4..be598b9 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/profile-lifecycle-browser-review-before/apps/admin/src/styles/global.css
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/styles/global.css
@@ -718,20 +718,208 @@ input:focus-visible {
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
 @media (width <= 1050px) {
   .owner-console {
     grid-template-columns: 1fr;
     overflow-x: clip;
     background: var(--owner-surface);
   }
 
   .owner-rail {
     position: static;
     border-right: 0;
@@ -783,20 +971,36 @@ input:focus-visible {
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
@@ -836,35 +1040,50 @@ input:focus-visible {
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
 
@@ -901,20 +1120,26 @@ input:focus-visible {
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
