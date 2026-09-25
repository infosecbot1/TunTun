import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type KeyboardEvent as ReactKeyboardEvent,
  type ReactNode,
} from "react";

import {
  requireProfileDeleteResult,
  requireProfileExportResult,
} from "./api/profile-lifecycle-contract";
import type {
  AdminApiClient,
  AdminReadViews,
  StepUpRequired,
} from "./api/owner-console-client";
import {formatMessage, type Locale} from "./i18n";
import {
  createProfileDownloadResource,
  type ProfileDownloadResource,
} from "./profile-download";

export type ProfileLifecycleClient = Pick<
  AdminApiClient,
  | "profilePage"
  | "mutate"
  | "completeStepUp"
  | "downloadOneTime"
  | "isAuthenticated"
  | "sessionRevision"
  | "subscribeSessionChanges"
>;

export type ProfileLifecyclePanelProps = {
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
  preemptiveControls?: ReactNode;
};

type ProfilePage = AdminReadViews["profiles"];
type Profile = ProfilePage["profiles"][number];
type OperationKind = "delete" | "export";
type OperationStage =
  | "confirm"
  | "executing"
  | "preparing"
  | "ready"
  | "review"
  | "verifying";
type OperationView = {
  draft: string;
  kind: OperationKind;
  prepared: StepUpRequired | null;
  profile: Profile;
  stage: OperationStage;
};
type PreparedGate = {
  client: ProfileLifecycleClient;
  generation: number;
  reject: (reason?: unknown) => void;
  required: StepUpRequired;
  resolve: (grant: string) => void;
  revision: number;
  verificationStarted: boolean;
};
type ReadyOwner = {
  client: ProfileLifecycleClient;
  generation: number;
  kind: "export";
  resource: ProfileDownloadResource;
  revision: number;
};
type PendingFocusRestoration = {
  epoch: number;
  forceHeading: boolean;
  target: HTMLElement | null;
};

const EMPTY_PAGE_STATE = {
  cursor: null as string | null,
  failed: false,
  history: [] as (string | null)[],
  page: null as ProfilePage | null,
  pending: false,
};

export function ProfileLifecyclePanel({
  actionAuthorityFresh,
  client,
  deleteAvailable,
  exportAvailable,
  initialProfiles,
  invalidationSignal,
  locale,
  onBusyChange,
  onMutationComplete,
  preemptiveControls,
  privacyBlocked,
}: ProfileLifecyclePanelProps): React.ReactElement {
  const [pageState, setPageState] = useState(() => ({
    ...EMPTY_PAGE_STATE,
    page: initialProfiles ?? null,
    pending: client !== null && initialProfiles === undefined,
  }));
  const [operation, setOperation] = useState<OperationView | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const [alert, setAlert] = useState<string | null>(null);
  const sectionHeadingRef = useRef<HTMLHeadingElement>(null);
  const dialogRef = useRef<HTMLDivElement>(null);
  const confirmationRef = useRef<HTMLInputElement>(null);
  const primaryActionRef = useRef<HTMLButtonElement>(null);
  const cancelActionRef = useRef<HTMLButtonElement>(null);
  const openerRef = useRef<HTMLElement | null>(null);
  const focusRestorationEpochRef = useRef(0);
  const pendingFocusRestorationRef = useRef<PendingFocusRestoration | null>(null);
  const pageGenerationRef = useRef(0);
  const initialContextRef = useRef({
    client,
    page: initialProfiles,
    revision: client?.sessionRevision() ?? 0,
  });
  const initialSeedAllowedRef = useRef(true);
  const observedSignalRef = useRef(invalidationSignal);
  const operationGenerationRef = useRef(0);
  const duplicateLockRef = useRef(false);
  const busyRef = useRef(false);
  const preparedGateRef = useRef<PreparedGate | null>(null);
  const executionMayHaveStartedRef = useRef(false);
  const downloadControllerRef = useRef<AbortController | null>(null);
  const resourceRef = useRef<ProfileDownloadResource | null>(null);
  const readyOwnerRef = useRef<ReadyOwner | null>(null);
  const onBusyChangeRef = useRef(onBusyChange);
  const onMutationCompleteRef = useRef(onMutationComplete);
  const currentRef = useRef({
    actionAuthorityFresh,
    client,
    deleteAvailable,
    exportAvailable,
    invalidationSignal,
    privacyBlocked,
  });
  currentRef.current = {
    actionAuthorityFresh,
    client,
    deleteAvailable,
    exportAvailable,
    invalidationSignal,
    privacyBlocked,
  };
  onBusyChangeRef.current = onBusyChange;
  onMutationCompleteRef.current = onMutationComplete;

  const setBusy = useCallback((value: boolean) => {
    if (busyRef.current === value) return;
    busyRef.current = value;
    onBusyChangeRef.current(value);
  }, []);

  const requestFocusRestoration = useCallback((forceHeading = false) => {
    const target = openerRef.current;
    openerRef.current = null;
    if (target === null && !forceHeading) return;
    const epoch = ++focusRestorationEpochRef.current;
    pendingFocusRestorationRef.current = {epoch, forceHeading, target};
  }, []);

  const releaseOwnedResources = useCallback(() => {
    const preparedGate = preparedGateRef.current;
    preparedGateRef.current = null;
    preparedGate?.reject(new Error("profile operation invalidated"));
    downloadControllerRef.current?.abort();
    downloadControllerRef.current = null;
    resourceRef.current?.cancel();
    resourceRef.current = null;
    readyOwnerRef.current = null;
  }, []);

  const invalidateOperation = useCallback(
    (message?: string) => {
      const hadOperation = operationGenerationRef.current > 0 &&
        (duplicateLockRef.current || preparedGateRef.current !== null ||
          downloadControllerRef.current !== null || resourceRef.current !== null);
      operationGenerationRef.current += 1;
      releaseOwnedResources();
      duplicateLockRef.current = false;
      executionMayHaveStartedRef.current = false;
      setBusy(false);
      setOperation(null);
      setAlert(null);
      if (message !== undefined && hadOperation) setStatus(message);
      requestFocusRestoration();
    },
    [releaseOwnedResources, requestFocusRestoration, setBusy],
  );

  const authorityCurrent = useCallback((
    expectedClient: ProfileLifecycleClient,
    revision: number,
    kind: OperationKind,
  ) => {
    const current = currentRef.current;
    return current.client === expectedClient &&
      !current.invalidationSignal.aborted &&
      !current.privacyBlocked &&
      current.actionAuthorityFresh() &&
      expectedClient.isAuthenticated() &&
      expectedClient.sessionRevision() === revision &&
      (kind === "export" ? current.exportAvailable : current.deleteAvailable);
  }, []);

  const operationCurrent = useCallback((
    generation: number,
    expectedClient: ProfileLifecycleClient,
    revision: number,
    kind: OperationKind,
  ) =>
    generation === operationGenerationRef.current &&
    authorityCurrent(expectedClient, revision, kind), [authorityCurrent]);

  const invalidateCurrentAuthorityLoss = useCallback((
    generation: number,
    kind: OperationKind,
  ) => {
    if (generation !== operationGenerationRef.current) return false;
    invalidateOperation(
      executionMayHaveStartedRef.current
        ? formatMessage(
            locale,
            kind === "export"
              ? "profiles.deliveryFailed"
              : "profiles.outcomeUnconfirmed",
          )
        : undefined,
    );
    return true;
  }, [invalidateOperation, locale]);

  const loadPage = useCallback((
    cursor: string | null,
    history: (string | null)[],
    replaceCurrent = false,
  ) => {
    const activeClient = currentRef.current.client;
    if (
      activeClient === null ||
      currentRef.current.invalidationSignal.aborted ||
      !activeClient.isAuthenticated()
    ) {
      setPageState({...EMPTY_PAGE_STATE, failed: true});
      return;
    }
    if (replaceCurrent) initialSeedAllowedRef.current = false;
    const generation = ++pageGenerationRef.current;
    const revision = activeClient.sessionRevision();
    setPageState((value) => replaceCurrent
      ? {...EMPTY_PAGE_STATE, pending: true}
      : {...value, failed: false, pending: true});
    void activeClient.profilePage(cursor).then((page) => {
      if (
        generation !== pageGenerationRef.current ||
        currentRef.current.client !== activeClient ||
        currentRef.current.invalidationSignal.aborted ||
        !activeClient.isAuthenticated() ||
        activeClient.sessionRevision() !== revision
      ) return;
      setPageState({cursor, failed: false, history, page, pending: false});
    }).catch(() => {
      if (generation !== pageGenerationRef.current) return;
      setPageState((value) => replaceCurrent
        ? {...EMPTY_PAGE_STATE, failed: true}
        : {...value, failed: true, pending: false});
    });
  }, []);

  useLayoutEffect(() => {
    if (
      client === null ||
      currentRef.current.invalidationSignal.aborted ||
      !client.isAuthenticated()
    ) {
      pageGenerationRef.current += 1;
      setPageState({...EMPTY_PAGE_STATE, failed: true});
      return;
    }
    const startingRevision = client.sessionRevision();
    const unsubscribe = client.subscribeSessionChanges(() => {
      initialSeedAllowedRef.current = false;
      pageGenerationRef.current += 1;
      invalidateOperation();
      if (client.isAuthenticated() && !currentRef.current.invalidationSignal.aborted) {
        setPageState({...EMPTY_PAGE_STATE, pending: true});
        loadPage(null, []);
      } else {
        setPageState({...EMPTY_PAGE_STATE, failed: true});
      }
    });
    const useInitialSeed =
      initialSeedAllowedRef.current &&
      initialContextRef.current.client === client &&
      initialContextRef.current.revision === startingRevision &&
      initialContextRef.current.page !== undefined;
    if (useInitialSeed) {
      setPageState({...EMPTY_PAGE_STATE, page: initialContextRef.current.page ?? null});
    } else {
      initialSeedAllowedRef.current = false;
      loadPage(null, []);
    }
    return () => {
      unsubscribe();
      pageGenerationRef.current += 1;
    };
  }, [client, invalidateOperation, loadPage]);

  useEffect(() => {
    const signalChanged = observedSignalRef.current !== invalidationSignal;
    observedSignalRef.current = invalidationSignal;
    const abort = () => {
      pageGenerationRef.current += 1;
      setPageState({...EMPTY_PAGE_STATE, failed: true});
      invalidateOperation();
    };
    invalidationSignal.addEventListener("abort", abort, {once: true});
    if (invalidationSignal.aborted) abort();
    else if (signalChanged && client?.isAuthenticated()) loadPage(null, []);
    return () => invalidationSignal.removeEventListener("abort", abort);
  }, [client, invalidationSignal, invalidateOperation, loadPage]);

  const freshNow = actionAuthorityFresh();
  const activeCapabilityAvailable = operation === null ||
    (operation.kind === "export" ? exportAvailable : deleteAvailable);
  useEffect(() => {
    if (!freshNow || privacyBlocked || !activeCapabilityAvailable) {
      const kind = operation?.kind;
      if (kind !== undefined) {
        invalidateCurrentAuthorityLoss(operationGenerationRef.current, kind);
      } else {
        invalidateOperation();
      }
    }
  }, [
    activeCapabilityAvailable,
    freshNow,
    invalidateCurrentAuthorityLoss,
    invalidateOperation,
    operation?.kind,
    privacyBlocked,
  ]);

  useEffect(() => () => {
    pageGenerationRef.current += 1;
    operationGenerationRef.current += 1;
    releaseOwnedResources();
    if (busyRef.current) onBusyChangeRef.current(false);
    busyRef.current = false;
  }, [releaseOwnedResources]);

  const operationStage = operation?.stage;
  useLayoutEffect(() => {
    const pending = pendingFocusRestorationRef.current;
    if (pending === null || operation !== null) return;
    pendingFocusRestorationRef.current = null;
    if (pending.epoch !== focusRestorationEpochRef.current) return;
    const openerUsable = pending.target !== null &&
      pending.target.isConnected &&
      !pending.target.matches(":disabled") &&
      pending.target.getAttribute("aria-disabled") !== "true";
    const target = !pending.forceHeading && openerUsable
      ? pending.target
      : sectionHeadingRef.current;
    if (target === null) return;
    const active = document.activeElement;
    if (
      active instanceof HTMLElement &&
      active !== document.body &&
      active.isConnected &&
      active !== target
    ) return;
    target.focus();
    if (document.activeElement !== target && target !== sectionHeadingRef.current) {
      sectionHeadingRef.current?.focus();
    }
  });

  useLayoutEffect(() => {
    if (operationStage === undefined) return;
    if (operationStage === "confirm") {
      confirmationRef.current?.focus();
    } else if (operationStage === "review" || operationStage === "ready") {
      (primaryActionRef.current ?? dialogRef.current)?.focus();
    } else {
      (cancelActionRef.current ?? dialogRef.current)?.focus();
    }
  }, [operationStage]);

  const openOperation = (
    event: React.MouseEvent<HTMLButtonElement>,
    profile: Profile,
    kind: OperationKind,
  ) => {
    if (busyRef.current) return;
    focusRestorationEpochRef.current += 1;
    pendingFocusRestorationRef.current = null;
    openerRef.current = event.currentTarget;
    setStatus(null);
    setAlert(null);
    setOperation({draft: "", kind, prepared: null, profile, stage: "confirm"});
  };

  const submitOperation = () => {
    if (
      operation === null ||
      operation.stage !== "confirm" ||
      operation.draft !== operation.profile.display_label ||
      duplicateLockRef.current
    ) return;
    const activeClient = currentRef.current.client;
    if (activeClient === null) return;
    const revision = activeClient.sessionRevision();
    const kind = operation.kind;
    if (!authorityCurrent(activeClient, revision, kind)) return;
    duplicateLockRef.current = true;
    executionMayHaveStartedRef.current = false;
    const generation = ++operationGenerationRef.current;
    const profile = operation.profile;
    setBusy(true);
    setAlert(null);
    setStatus(formatMessage(locale, "profiles.preparing"));
    setOperation((value) => value === null ? null : {...value, stage: "preparing"});

    const request = kind === "export"
      ? {
          method: "POST" as const,
          path: "/api/v1/profiles/{profile_id}/exports" as const,
          pathParams: {profile_id: profile.profile_id},
          payload: {
            desired_export: {format: "ttbk" as const, scope: "whole_profile" as const},
            exact_label: profile.display_label,
          },
        }
      : {
          method: "DELETE" as const,
          path: "/api/v1/profiles/{profile_id}" as const,
          pathParams: {profile_id: profile.profile_id},
          payload: {exact_label: profile.display_label},
        };

    const preparedStep = (required: StepUpRequired) => {
      if (
        !operationCurrent(generation, activeClient, revision, kind) ||
        preparedGateRef.current !== null ||
        required.required_assurance !== "passkey_verified"
      ) {
        return Promise.reject(new Error("profile passkey preparation is invalid"));
      }
      return new Promise<string>((resolve, reject) => {
        preparedGateRef.current = {
          client: activeClient,
          generation,
          reject,
          required,
          resolve,
          revision,
          verificationStarted: false,
        };
        setStatus(null);
        setOperation((value) =>
          value === null ? null : {...value, prepared: required, stage: "review"});
      });
    };

    void activeClient.mutate<unknown>(request, preparedStep).then(async (rawResult) => {
      if (generation !== operationGenerationRef.current) return;
      if (!authorityCurrent(activeClient, revision, kind)) {
        invalidateCurrentAuthorityLoss(generation, kind);
        return;
      }
      if (!executionMayHaveStartedRef.current) {
        throw new Error("profile mutation bypassed its prepared grant");
      }
      if (kind === "delete") {
        requireProfileDeleteResult(rawResult);
        onMutationCompleteRef.current("delete");
        if (generation !== operationGenerationRef.current) return;
        if (!authorityCurrent(activeClient, revision, kind)) {
          invalidateCurrentAuthorityLoss(generation, kind);
          return;
        }
        duplicateLockRef.current = false;
        setBusy(false);
        requestFocusRestoration(true);
        setOperation(null);
        setStatus(formatMessage(locale, "profiles.deleteExecuted"));
        loadPage(null, [], true);
        return;
      }

      const result = requireProfileExportResult(rawResult);
      onMutationCompleteRef.current("export");
      if (generation !== operationGenerationRef.current) return;
      if (!authorityCurrent(activeClient, revision, kind)) {
        invalidateCurrentAuthorityLoss(generation, kind);
        return;
      }
      const controller = new AbortController();
      downloadControllerRef.current = controller;
      setStatus(formatMessage(locale, "profiles.executing"));
      let artifact;
      try {
        artifact = await activeClient.downloadOneTime(result.one_time_token, {
          signal: controller.signal,
        });
      } catch (error) {
        if (generation !== operationGenerationRef.current) return;
        throw error;
      } finally {
        if (downloadControllerRef.current === controller) {
          downloadControllerRef.current = null;
        }
      }
      if (generation !== operationGenerationRef.current) {
        artifact.bytes.fill(0);
        return;
      }
      if (!authorityCurrent(activeClient, revision, kind)) {
        artifact.bytes.fill(0);
        invalidateCurrentAuthorityLoss(generation, kind);
        return;
      }
      const resource = createProfileDownloadResource(artifact, (reason) => {
        const readyOwner = readyOwnerRef.current;
        if (
          resourceRef.current !== resource ||
          readyOwner?.resource !== resource ||
          generation !== operationGenerationRef.current
        ) return;
        resourceRef.current = null;
        readyOwnerRef.current = null;
        if (reason === "expired") {
          setOperation(null);
          setStatus(formatMessage(locale, "profiles.downloadExpired"));
          requestFocusRestoration();
        } else if (reason === "handed-off") {
          setOperation(null);
          setStatus(formatMessage(locale, "profiles.downloadRequested"));
          requestFocusRestoration();
        } else if (reason === "error") {
          setAlert(formatMessage(locale, "profiles.deliveryFailed"));
        }
      });
      resourceRef.current = resource;
      readyOwnerRef.current = {
        client: activeClient,
        generation,
        kind: "export",
        resource,
        revision,
      };
      duplicateLockRef.current = false;
      setBusy(false);
      setStatus(formatMessage(locale, "profiles.ready"));
      setOperation((value) => value === null ? null : {...value, stage: "ready"});
    }).catch(() => {
      if (generation !== operationGenerationRef.current) return;
      preparedGateRef.current = null;
      downloadControllerRef.current = null;
      duplicateLockRef.current = false;
      setBusy(false);
      setOperation(null);
      setAlert(formatMessage(
        locale,
        executionMayHaveStartedRef.current
          ? kind === "export"
            ? "profiles.deliveryFailed"
            : "profiles.outcomeUnconfirmed"
          : "profiles.operationFailed",
      ));
      requestFocusRestoration();
    });
  };

  const verifyPasskey = () => {
    const gate = preparedGateRef.current;
    const view = operation;
    if (
      gate === null ||
      gate.verificationStarted ||
      view === null ||
      view.stage !== "review"
    ) return;
    if (!operationCurrent(gate.generation, gate.client, gate.revision, view.kind)) {
      invalidateOperation();
      return;
    }
    gate.verificationStarted = true;
    setStatus(formatMessage(locale, "profiles.verifying"));
    setOperation({...view, stage: "verifying"});
    void gate.client.completeStepUp(gate.required).then((grant) => {
      if (preparedGateRef.current !== gate) return;
      if (!operationCurrent(gate.generation, gate.client, gate.revision, view.kind)) {
        preparedGateRef.current = null;
        gate.reject(new Error("profile operation changed during passkey verification"));
        invalidateCurrentAuthorityLoss(gate.generation, view.kind);
        return;
      }
      executionMayHaveStartedRef.current = true;
      setStatus(formatMessage(locale, "profiles.executing"));
      setOperation((value) => value === null ? null : {...value, stage: "executing"});
      preparedGateRef.current = null;
      gate.resolve(grant);
    }).catch((error) => {
      if (preparedGateRef.current !== gate) return;
      preparedGateRef.current = null;
      gate.reject(error);
    });
  };

  const cancelOperation = () => {
    const message = executionMayHaveStartedRef.current
      ? formatMessage(locale, "profiles.outcomeUnconfirmed")
      : formatMessage(locale, "profiles.cancelledBeforeExecution");
    invalidateOperation(message);
  };

  const handoff = () => {
    const readyOwner = readyOwnerRef.current;
    if (readyOwner === null || resourceRef.current !== readyOwner.resource) return;
    if (readyOwner.generation !== operationGenerationRef.current) {
      readyOwner.resource.cancel();
      if (readyOwnerRef.current === readyOwner) readyOwnerRef.current = null;
      if (resourceRef.current === readyOwner.resource) resourceRef.current = null;
      return;
    }
    if (!authorityCurrent(
      readyOwner.client,
      readyOwner.revision,
      readyOwner.kind,
    )) {
      invalidateCurrentAuthorityLoss(readyOwner.generation, readyOwner.kind);
      return;
    }
    try {
      readyOwner.resource.handoff();
    } catch {
      setAlert(formatMessage(locale, "profiles.deliveryFailed"));
    }
  };

  const onDialogKeyDown = (event: ReactKeyboardEvent<HTMLDivElement>) => {
    if (event.key === "Escape") {
      event.preventDefault();
      cancelOperation();
      return;
    }
    if (event.key !== "Tab") return;
    const focusable = [...(dialogRef.current?.querySelectorAll<HTMLElement>(
      'button:not([disabled]), input:not([disabled]), [href]:not([tabindex="-1"])',
    ) ?? [])];
    if (focusable.length === 0) return;
    const activeIndex = focusable.indexOf(document.activeElement as HTMLElement);
    const nextIndex = event.shiftKey
      ? activeIndex <= 0 ? focusable.length - 1 : activeIndex - 1
      : activeIndex < 0 || activeIndex === focusable.length - 1 ? 0 : activeIndex + 1;
    event.preventDefault();
    focusable[nextIndex]?.focus();
  };

  const controlsDisabled =
    client === null ||
    invalidationSignal.aborted ||
    privacyBlocked ||
    !freshNow ||
    !client.isAuthenticated() ||
    busyRef.current;
  const page = pageState.page;

  return (
    <section className="profile-lifecycle" aria-labelledby="profile-data-heading">
      <header className="profile-lifecycle__header">
        <div>
          <p className="page-kicker">{formatMessage(locale, "profiles.kicker")}</p>
          <h2 id="profile-data-heading" ref={sectionHeadingRef} tabIndex={-1}>
            {formatMessage(locale, "profiles.kicker")}
          </h2>
        </div>
        <p>{formatMessage(locale, "profiles.sectionCopy")}</p>
      </header>
      <p className="profile-lifecycle__warning">
        {formatMessage(locale, "profiles.exportWarning")}
      </p>

      {pageState.pending && page === null ? (
        <p role="status">{formatMessage(locale, "common.loadingOwnerApi")}</p>
      ) : null}
      {pageState.failed && page === null ? (
        <p className="profile-lifecycle__unavailable">
          {formatMessage(locale, "profiles.unavailable")}
        </p>
      ) : null}
      {page !== null && page.profiles.length === 0 ? (
        <p>{formatMessage(locale, "profiles.empty")}</p>
      ) : null}
      {page !== null && page.profiles.length > 0 ? (
        <ul className="profile-lifecycle__list">
          {page.profiles.map((profile) => (
            <li key={profile.profile_id} className="profile-lifecycle__row">
              <div>
                <strong>{profile.display_label}</strong>
                <span>{profile.profile_class}</span>
              </div>
              <div className="profile-lifecycle__actions">
                {exportAvailable ? (
                  <button
                    type="button"
                    disabled={controlsDisabled}
                    onClick={(event) => openOperation(event, profile, "export")}
                  >
                    {formatMessage(locale, "profiles.export")}
                  </button>
                ) : null}
                {deleteAvailable ? (
                  <button
                    className="profile-lifecycle__delete"
                    type="button"
                    disabled={controlsDisabled}
                    onClick={(event) => openOperation(event, profile, "delete")}
                  >
                    {formatMessage(locale, "profiles.delete")}
                  </button>
                ) : null}
              </div>
            </li>
          ))}
        </ul>
      ) : null}

      {page !== null ? (
        <nav className="profile-lifecycle__paging" aria-label={formatMessage(locale, "profiles.pagination")}>
          <button
            type="button"
            disabled={pageState.pending || pageState.cursor === null}
            onClick={() => {
              invalidateOperation();
              loadPage(null, []);
            }}
          >{formatMessage(locale, "profiles.first")}</button>
          <button
            type="button"
            disabled={pageState.pending || pageState.history.length === 0}
            onClick={() => {
              invalidateOperation();
              const previous = pageState.history.at(-1) ?? null;
              loadPage(previous, pageState.history.slice(0, -1));
            }}
          >{formatMessage(locale, "profiles.back")}</button>
          <button
            type="button"
            disabled={pageState.pending || page.next_cursor === null}
            onClick={() => {
              invalidateOperation();
              if (page.next_cursor !== null) {
                loadPage(
                  page.next_cursor,
                  [...pageState.history, pageState.cursor].slice(-32),
                );
              }
            }}
          >{formatMessage(locale, "profiles.next")}</button>
        </nav>
      ) : null}
      {pageState.failed && page !== null ? (
        <p role="alert">{formatMessage(locale, "profiles.loadFailed")}</p>
      ) : null}
      {privacyBlocked ? <p>{formatMessage(locale, "profiles.privacyBlocked")}</p> : null}
      {status !== null ? <p role="status">{status}</p> : null}
      {alert !== null ? <p role="alert">{alert}</p> : null}

      {operation !== null ? (
        <div className="profile-lifecycle__backdrop">
          <div
            aria-labelledby="profile-operation-heading"
            aria-modal="true"
            className="profile-lifecycle__dialog"
            onKeyDown={onDialogKeyDown}
            ref={dialogRef}
            role="dialog"
            tabIndex={-1}
          >
            <p className="page-kicker">{operation.profile.display_label}</p>
            <h3 id="profile-operation-heading">
              {formatMessage(
                locale,
                operation.kind === "export" ? "profiles.export" : "profiles.delete",
              )}
            </h3>
            <p>
              {formatMessage(
                locale,
                operation.kind === "export"
                  ? "profiles.exportConsequence"
                  : "profiles.deleteConsequence",
              )}
            </p>
            {operation.stage === "confirm" ? (
              <div className="profile-lifecycle__confirmation">
                <label htmlFor="profile-exact-label">
                  {formatMessage(locale, "profiles.confirmExactLabel")}
                </label>
                <input
                  aria-describedby="profile-exact-label-hint"
                  autoComplete="off"
                  id="profile-exact-label"
                  onChange={(event) => setOperation({...operation, draft: event.target.value})}
                  ref={confirmationRef}
                  spellCheck={false}
                  value={operation.draft}
                />
                <small id="profile-exact-label-hint">
                  {formatMessage(locale, "profiles.confirmExactLabelHint")}
                </small>
              </div>
            ) : null}
            {operation.prepared !== null ? (
              <div className="profile-lifecycle__review">
                <strong>{formatMessage(locale, "profiles.preparedReview")}</strong>
                <p>{operation.prepared.display_text}</p>
              </div>
            ) : null}
            {operation.kind === "export" ? (
              <p className="profile-lifecycle__warning">
                {formatMessage(locale, "profiles.exportWarning")}
              </p>
            ) : null}
            {preemptiveControls !== undefined && preemptiveControls !== null ? (
              <div className="profile-lifecycle__preemptive-controls">
                {preemptiveControls}
              </div>
            ) : null}
            <div className="profile-lifecycle__dialog-actions">
              {operation.stage === "confirm" ? (
                <button
                  ref={primaryActionRef}
                  type="button"
                  disabled={operation.draft !== operation.profile.display_label}
                  onClick={submitOperation}
                >
                  {formatMessage(
                    locale,
                    operation.kind === "export"
                      ? "profiles.prepareExport"
                      : "profiles.prepareDelete",
                  )}
                </button>
              ) : null}
              {operation.stage === "review" ? (
                <button ref={primaryActionRef} type="button" onClick={verifyPasskey}>
                  {formatMessage(locale, "profiles.verifyPasskey")}
                </button>
              ) : null}
              {operation.stage === "ready" ? (
                <button ref={primaryActionRef} type="button" onClick={handoff}>
                  {formatMessage(locale, "profiles.saveEncryptedCopy")}
                </button>
              ) : null}
              <button ref={cancelActionRef} type="button" onClick={cancelOperation}>
                {formatMessage(locale, "action.cancel")}
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </section>
  );
}
