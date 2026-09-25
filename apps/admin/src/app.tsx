import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  useSyncExternalStore,
  type KeyboardEvent as ReactKeyboardEvent,
  type MouseEvent as ReactMouseEvent,
  type MutableRefObject,
} from "react";

import {
  adminReadPaths,
  isCanonicalPrivacyEffectRegistry,
  type AdminApiClient,
  type AdminMutationRequest,
  type ManagementKey,
  type ManagementViews,
  type OwnerConsoleCapabilitiesView,
  type OwnerSearchView,
  type PrivacyView as ApiPrivacyView,
  type StepUpRequired,
} from "./api/owner-console-client";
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
import {AccessStatusCard, OfflineStatusCard, ReachyStatusCard} from "./operational-status-cards";
import {
  BackupPagingController,
  type BackupPagingView,
} from "./backup-paging";
import {ProfileLifecyclePanel, type ProfileLifecycleClient} from "./profile-lifecycle";
import {ProfileConsentPanel, type ProfileConsentClient} from "./profile-consents";
import {privacyEffectMessageKey} from "./privacy-effect-messages";
import "./styles/global.css";

export type {ManagementViews} from "./api/owner-console-client";

type RouteId =
  | "home"
  | "family"
  | "approvals"
  | "people-identity"
  | "memory"
  | "ai-budget"
  | "reachy-offline"
  | "privacy"
  | "privacy-access"
  | "backups"
  | "audit"
  | "system";
type PlaneTone = "ready" | "guarded" | "attention" | "blocked";

type PlaneFact = {
  label: string;
  state: string;
  detail: string;
  observedAt: string;
  validUntil: string;
  tone: PlaneTone;
};
type Translate = (
  key: MessageKey,
  values?: Record<string, string | number>,
) => string;
type StatusNotice =
  | {key: MessageKey; kind: "message"}
  | {kind: "raw"; text: string};

export type OwnerConsoleSnapshot = {
  observedAt: string;
  validUntil: string;
  microphone: "wake_phrase_only" | "muted";
  reachy: "stop_all_ready" | "unavailable";
  cloud: "outbound_only" | "blocked";
  privacy: "basic_guard" | "shield_active";
  timer: "ready" | "unavailable";
  system: "lan_only" | "unavailable";
};

const managementResourcePaths = {
  access: adminReadPaths.access,
  approvals: adminReadPaths.approvals,
  audit: adminReadPaths.audit,
  backups: adminReadPaths.backups,
  budget: adminReadPaths.budget,
  memories: adminReadPaths.memories,
  offline: adminReadPaths.offline,
  passkeys: adminReadPaths.passkeys,
  privacy: adminReadPaths.privacy,
  profiles: adminReadPaths.profiles,
  providers: adminReadPaths.providers,
  reachy: adminReadPaths.reachy,
  searchStatus: adminReadPaths.searchStatus,
} as const satisfies Record<ManagementKey, string>;

type ManagementPayload = ManagementViews[ManagementKey];

type ManagementResource<Key extends ManagementKey> = {
  data: ManagementViews[Key] | null;
  status: "loading" | "ready" | "unavailable";
};

type AnyManagementResource = {
  data: ManagementPayload | null;
  status: "loading" | "ready" | "unavailable";
};

type ManagementState = {
  [Key in ManagementKey]: ManagementResource<Key>;
};

type CapabilitiesResource = {
  data: OwnerConsoleCapabilitiesView | null;
  status: "loading" | "ready" | "unavailable";
};

type SearchResource = {
  data: OwnerSearchView | null;
  query: string;
  status: "idle" | "loading" | "ready" | "unavailable";
};

export type AdminClient = Pick<AdminApiClient, "read"> &
  Partial<
    Pick<
      AdminApiClient,
      | "activatePrivacyShield"
      | "authorityFreshMs"
      | "backupPage"
      | "capabilities"
      | "completeStepUp"
      | "downloadOneTime"
      | "isAuthenticated"
      | "mutate"
      | "profilePage"
      | "profileConsents"
      | "searchOwnerConsole"
      | "sessionRevision"
      | "subscribeSessionChanges"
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

type BackupSummary = ManagementViews["backups"]["items"][number];
type RestorableBackupSummary = BackupSummary & {confirmation_label: string};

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
  {id: "backups", labelKey: "route.backups"},
  {id: "audit", labelKey: "route.audit"},
  {id: "system", labelKey: "route.system"},
];

function routeForSearchTarget(targetRoute: RouteId) {
  const route = routes.find(({id}) => id === targetRoute);
  if (route === undefined) {
    throw new Error(`Missing closed route: ${targetRoute}`);
  }
  return route;
}

const ownerConsoleSnapshotKeys = [
  "observedAt",
  "validUntil",
  "microphone",
  "reachy",
  "cloud",
  "privacy",
  "timer",
  "system",
] as const satisfies ReadonlyArray<keyof OwnerConsoleSnapshot>;

const ownerConsoleSnapshotKeySet: ReadonlySet<PropertyKey> = new Set(
  ownerConsoleSnapshotKeys,
);
const rfc3339TimestampPattern =
  /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?(Z|([+-])(\d{2}):(\d{2}))$/;
const maxObservedClockSkewMs = 5 * 60 * 1000;

const managementResourceKeys = Object.keys(
  managementResourcePaths,
) as ManagementKey[];
const routeManagementResourceKeys = {
  "ai-budget": ["budget", "providers", "searchStatus"],
  approvals: ["approvals"],
  audit: ["audit"],
  backups: [],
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

const defaultAdminClient: AdminClient = {
  isAuthenticated: () => false,
  read: () => Promise.reject(new Error("owner API unavailable")),
};

type PendingStepUp = {
  action: string;
  reject: (reason?: unknown) => void;
  required: StepUpRequired;
  resolve: (grantId: string) => void;
};

type RunPreparedMutation = <Result>(request: {
  action: string;
  onSuccess?: (result: Result) => void;
} & AdminMutationRequest) => Promise<void>;

function createInitialManagementState(
  initialManagementViews: Partial<ManagementViews>,
): ManagementState {
  const state = {} as Record<ManagementKey, AnyManagementResource>;
  for (const key of managementResourceKeys) {
    const data = initialManagementViews[key];
    state[key] =
      data === undefined
        ? {data: null, status: "loading"}
        : {data, status: "ready"};
  }
  return state as ManagementState;
}

export function App(props: AppProps = {}) {
  const client = props.adminClient ?? defaultAdminClient;
  const subscribe = useCallback(
    (changed: () => void) => client.subscribeSessionChanges?.(changed) ?? (() => {}),
    [client],
  );
  const getRevision = useCallback(() => client.sessionRevision?.() ?? 0, [client]);
  const revision = useSyncExternalStore(subscribe, getRevision, getRevision);
  const authenticated = client.isAuthenticated?.() ?? false;
  const [scope, setScope] = useState({client, revision, authenticated, generation: 0});
  if (scope.client !== client || scope.revision !== revision || scope.authenticated !== authenticated) {
    setScope({client, revision, authenticated, generation: scope.generation + 1});
  }
  return <AppSession
    {...props}
    key={scope.generation}
    initialCapabilities={scope.generation === 0 ? props.initialCapabilities : undefined}
    initialManagementViews={scope.generation === 0 ? props.initialManagementViews : undefined}
    initialSnapshot={scope.generation === 0 ? props.initialSnapshot : undefined}
  />;
}

function AppSession({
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
  const invalidatedInitialViewsRef = useRef(new Set<ManagementKey>());
  const readGenerationRef = useRef(0);
  const [readGeneration, setReadGeneration] = useState(0);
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
  const [genericMutationPending, setGenericMutationPending] = useState(false);
  const genericMutationRef = useRef<AbortController | null>(null);
  const [profileBusy, setProfileBusy] = useState(false);
  const profileBusyRef = useRef(false);
  const [stepUpVerifying, setStepUpVerifying] = useState(false);
  const stepUpVerifyingRef = useRef(false);
  const [lifecycleController, setLifecycleController] = useState(() => new AbortController());
  const lifecycleControllerRef = useRef(lifecycleController);
  const routeRef = useRef(route);
  routeRef.current = route;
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
  const stepUpOpenerRef = useRef<HTMLElement | null>(null);
  const authenticated = adminClient.isAuthenticated?.() ?? false;
  const connected = snapshot !== null || authenticated;
  const statusMessage =
    statusNotice.kind === "raw" ? statusNotice.text : t(statusNotice.key);
  const routeLabel = t(routes.find((item) => item.id === route)?.labelKey ?? "route.home");
  const capabilityData =
    capabilities.status === "ready" ? capabilities.data : null;
  const mutationAvailable = (path: string) =>
    capabilityData !== null && hasCapabilityPath(capabilityData.mutation_paths, path);
  const statusEventsAvailable =
    capabilityData !== null &&
    hasCapabilityPath(capabilityData.event_stream_paths, "/api/v1/status/events");
  const ownerSearchAvailable =
    capabilityData !== null &&
    capabilityData.owner_search_available &&
    hasCapabilityPath(capabilityData.read_paths, "/api/v1/search") &&
    adminClient.searchOwnerConsole !== undefined;
  const profileConsentReadAvailable =
    capabilityData !== null &&
    hasCapabilityPath(
      capabilityData.read_paths,
      "/api/v1/profiles/{profile_id}/consents",
    );
  const apiPrivacy = management.privacy.data;
  const privacyShieldActive =
    (apiPrivacy !== null && privacyAuthorityRevoked(apiPrivacy)) ||
    (snapshot !== null && privacyEffectsConfirmed(snapshot));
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
    !genericMutationPending &&
    !profileBusy &&
    pendingStepUp === null &&
    authorityValidUntilMs !== null &&
    authorityValidUntilMs > Date.now();
  const attentionCount = countAttentionItems(management);
  const routeOrigin = classifyRouteOrigin();
  const lifecycleClient = useMemo(() => (
    [adminClient.profilePage, adminClient.mutate, adminClient.completeStepUp,
      adminClient.downloadOneTime, adminClient.isAuthenticated,
      adminClient.sessionRevision, adminClient.subscribeSessionChanges]
      .every((method) => typeof method === "function")
      ? adminClient as ProfileLifecycleClient
      : null
  ), [adminClient]);
  const profileConsentClient = useMemo(() => (
    [adminClient.profileConsents, adminClient.isAuthenticated,
      adminClient.sessionRevision, adminClient.subscribeSessionChanges]
      .every((method) => typeof method === "function")
      ? adminClient as ProfileConsentClient
      : null
  ), [adminClient]);
  const currentLifecycleFreshness = useRef<() => boolean>(() => false);
  currentLifecycleFreshness.current = () =>
    (adminClient.isAuthenticated?.() ?? false) &&
    genericMutationRef.current === null &&
    pendingStepUpRef.current === null &&
    !activationPending &&
    authorityValidUntilMs !== null && authorityValidUntilMs > Date.now();
  const lifecycleAuthorityFresh = useCallback(() => currentLifecycleFreshness.current(), []);
  const handleProfileBusy = useCallback((busy: boolean) => {
    profileBusyRef.current = busy;
    setProfileBusy(busy);
  }, []);
  const handleProfileMutationComplete = useCallback((operation: "export" | "delete") => {
    const affected: ManagementKey[] = operation === "delete"
      ? ["profiles", "memories", "backups", "approvals", "audit"]
      : ["approvals", "audit"];
    for (const key of affected) invalidatedInitialViewsRef.current.add(key);
    readGenerationRef.current += 1;
    setReadGeneration(readGenerationRef.current);
    setManagement((current) => {
      const next = {...current};
      for (const key of affected) next[key] = {data: null, status: "loading"};
      return next;
    });
    setSearchQuery("");
    setSearchResource({data: null, query: "", status: "idle"});
  }, []);

  const invalidateLocalOperations = useCallback(() => {
    lifecycleControllerRef.current.abort();
    const nextController = new AbortController();
    lifecycleControllerRef.current = nextController;
    setLifecycleController(nextController);
    genericMutationRef.current?.abort();
    genericMutationRef.current = null;
    setGenericMutationPending(false);
    pendingStepUpRef.current?.reject(new Error("owner context changed"));
    pendingStepUpRef.current = null;
    setPendingStepUp(null);
    setStepUpPinDraft("");
    stepUpVerifyingRef.current = false;
    setStepUpVerifying(false);
  }, []);

  useLayoutEffect(() => {
    if (lifecycleControllerRef.current.signal.aborted) {
      const nextController = new AbortController();
      lifecycleControllerRef.current = nextController;
      setLifecycleController(nextController);
    }
    return () => {
      readGenerationRef.current += 1;
      lifecycleControllerRef.current.abort();
      genericMutationRef.current?.abort();
      genericMutationRef.current = null;
      pendingStepUpRef.current?.reject(new Error("owner context changed"));
      pendingStepUpRef.current = null;
    };
  }, []);

  useEffect(() => {
    const abortController = new AbortController();
    if (initialCapabilities !== undefined) {
      setCapabilities({data: initialCapabilities, status: "ready"});
      return () => abortController.abort();
    }
    if (!authenticated) {
      setCapabilities({data: null, status: "unavailable"});
      return () => abortController.abort();
    }
    if (adminClient.capabilities === undefined) {
      setCapabilities({data: null, status: "unavailable"});
      return () => abortController.abort();
    }
    setCapabilities({data: null, status: "loading"});
    void adminClient
      .capabilities()
      .then((data) => {
        if (!abortController.signal.aborted) {
          setCapabilities({data, status: "ready"});
        }
      })
      .catch(() => {
        if (!abortController.signal.aborted) {
          setCapabilities({data: null, status: "unavailable"});
        }
      });
    return () => abortController.abort();
  }, [adminClient, authenticated, initialCapabilities]);

  useEffect(() => {
    const abortController = new AbortController();
    const generation = readGenerationRef.current;
    const current = () => !abortController.signal.aborted && generation === readGenerationRef.current;
    if (!authenticated) {
      return () => abortController.abort();
    }
    void adminClient
      .read("overview")
      .then(() => {
        if (current()) {
          setStatusNotice({kind: "message", key: "status.coreEvidenceLoaded"});
        }
      })
      .catch(() => {
        if (current()) {
          setStatusNotice({kind: "message", key: "status.overviewUnavailable"});
        }
      });
    const requestedKeys = new Set<ManagementKey>([
      "privacy",
      ...routeManagementResourceKeys[route],
    ]);
    for (const key of requestedKeys) {
      if (initialManagementViews[key] !== undefined && !invalidatedInitialViewsRef.current.has(key)) {
        continue;
      }
      void adminClient
        .read(key)
        .then((data) => {
          if (!current()) return;
          setManagement((current) => ({
            ...current,
            [key]: {data, status: "ready"},
          }));
        })
        .catch(() => {
          if (!current()) return;
          setManagement((current) => ({
            ...current,
            [key]: {data: null, status: "unavailable"},
          }));
        });
    }
    return () => abortController.abort();
  }, [adminClient, authenticated, initialManagementViews, readGeneration, route]);

  useEffect(() => {
    setRestoreTarget(null);
    setRestoreConfirmation("");
  }, [adminClient, authenticated, route]);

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
        setAuthorityValidUntilMs(Date.now() + (adminClient.authorityFreshMs?.() ?? 60_000));
        setStatusNotice({kind: "raw", text: event.summary});
      },
        {
        maxReconnects: 3,
        onStale: () => {
          setAuthorityValidUntilMs(null);
          setStatusNotice({kind: "message", key: "status.authorityUnavailable"});
        },
      },
    );
  }, [adminClient, authenticated, statusEventsAvailable]);

  useEffect(() => {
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
    const generation = readGenerationRef.current;
    setSearchResource({data: null, query, status: "loading"});
    void adminClient
      .searchOwnerConsole(query, 8)
      .then((data) => {
        if (cancelled || generation !== readGenerationRef.current) return;
        setSearchResource(
          data.query === query
            ? {data, query, status: "ready"}
            : {data: null, query, status: "unavailable"},
        );
      })
      .catch(() => {
        if (!cancelled && generation === readGenerationRef.current) {
          setSearchResource({data: null, query, status: "unavailable"});
        }
      });
    return () => {
      cancelled = true;
    };
  }, [adminClient, ownerSearchAvailable, searchQuery]);

  useEffect(() => {
    if (!authenticated) {
      setAuthorityValidUntilMs(null);
      return undefined;
    }
    if (authorityValidUntilMs === null) return undefined;
    const delay = Math.max(0, authorityValidUntilMs - Date.now());
    const timer = window.setTimeout(() => setAuthorityValidUntilMs(null), delay);
    return () => window.clearTimeout(timer);
  }, [authenticated, authorityValidUntilMs]);

  useEffect(() => {
    const followHash = () => {
      const nextRoute = routeFromHash() ?? (window.location.hash === "" ? "home" : null);
      if (nextRoute !== null && nextRoute !== routeRef.current) {
        invalidateLocalOperations();
        setRoute(nextRoute);
      }
    };
    window.addEventListener("hashchange", followHash);
    return () => window.removeEventListener("hashchange", followHash);
  }, [invalidateLocalOperations]);

  async function handlePrivacyActivation() {
    if (!canActivate) {
      return;
    }
    invalidateLocalOperations();
    setAuthorityValidUntilMs(null);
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
        }
        return;
      }
      if (adminClient.activatePrivacyShield !== undefined) {
        const nextPrivacy = await adminClient.activatePrivacyShield();
        setManagement((current) => ({
          ...current,
          privacy: {data: nextPrivacy, status: "ready"},
        }));
        setStatusNotice({
          kind: "message",
          key: privacyActivationStatusKey(nextPrivacy),
        });
        return;
      }
      setStatusNotice({
        kind: "message",
        key: "status.privacyActivationFailedClosed",
      });
    } catch {
      setStatusNotice({kind: "message", key: "status.privacyActivationFailed"});
    } finally {
      setActivationPending(false);
    }
  }

  async function runPreparedMutation<Result>({
    action,
    onSuccess,
    ...request
  }: {
    action: string;
    onSuccess?: (result: Result) => void;
  } & AdminMutationRequest) {
    if (!actionAuthorityFresh || profileBusyRef.current || genericMutationRef.current !== null || adminClient.mutate === undefined) {
      setStatusNotice({kind: "message", key: "status.authorityUnavailable"});
      return;
    }
    if (!mutationAvailable(request.path)) {
      setStatusNotice({kind: "message", key: "status.writeControlsUnavailable"});
      return;
    }
    const operation = new AbortController();
    genericMutationRef.current = operation;
    setGenericMutationPending(true);
    try {
      const result = await adminClient.mutate<Result>(
        request,
        (required) => {
          if (operation.signal.aborted || genericMutationRef.current !== operation) {
            return Promise.reject(new Error("owner context changed"));
          }
          return requestStepUpGrant(required, action);
        },
      );
      if (operation.signal.aborted || genericMutationRef.current !== operation) return;
      onSuccess?.(result);
      setStatusNotice({kind: "message", key: "status.preparedAccepted"});
    } catch {
      if (!operation.signal.aborted && genericMutationRef.current === operation && pendingStepUpRef.current === null) {
        setStatusNotice({kind: "message", key: "status.preparedFailed"});
      }
    } finally {
      if (genericMutationRef.current === operation) {
        genericMutationRef.current = null;
        setGenericMutationPending(false);
      }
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
    invalidateLocalOperations();
    setStatusNotice({kind: "message", key: "status.preparedCancelled"});
    restoreFocusLater(stepUpOpenerRef);
  }

  function completeStepUpDialog() {
    const current = pendingStepUpRef.current;
    const operation = genericMutationRef.current;
    if (current === null || operation === null || stepUpVerifyingRef.current || adminClient.completeStepUp === undefined) return;
    stepUpVerifyingRef.current = true;
    setStepUpVerifying(true);
    setStatusNotice({kind: "message", key: "status.stepUpChecking"});
    void adminClient
      .completeStepUp(current.required, {pin: stepUpPinDraft})
      .then((grantId) => {
        if (pendingStepUpRef.current !== current || genericMutationRef.current !== operation || operation.signal.aborted) return;
        stepUpVerifyingRef.current = false;
        setStepUpVerifying(false);
        current.resolve(grantId);
        pendingStepUpRef.current = null;
        setPendingStepUp(null);
        setStepUpPinDraft("");
        restoreFocusLater(stepUpOpenerRef);
      })
      .catch(() => {
        if (pendingStepUpRef.current !== current || genericMutationRef.current !== operation || operation.signal.aborted) return;
        stepUpVerifyingRef.current = false;
        setStepUpVerifying(false);
        current.reject(new Error("step-up failed"));
        pendingStepUpRef.current = null;
        setPendingStepUp(null);
        setStepUpPinDraft("");
        restoreFocusLater(stepUpOpenerRef);
        setStatusNotice({kind: "message", key: "status.stepUpFailed"});
      });
  }

  function closeRestoreDialog() {
    setRestoreTarget(null);
    restoreFocusLater(restoreOpenerRef);
  }

  function selectRoute(
    event: ReactMouseEvent<HTMLAnchorElement>,
    nextRoute: RouteId,
  ) {
    event.preventDefault();
    selectRouteById(nextRoute);
  }

  function selectRouteById(nextRoute: RouteId) {
    if (nextRoute !== routeRef.current) invalidateLocalOperations();
    window.history.pushState(null, "", `#/${nextRoute}`);
    setRoute(nextRoute);
    setSearchQuery("");
    setSearchResource({data: null, query: "", status: "idle"});
  }

  function handleLogout() {
    if (onLogout === undefined) return;
    invalidateLocalOperations();
    setAuthorityValidUntilMs(null);
    onLogout();
  }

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
          <button className="logout-button" type="button" onClick={handleLogout}>
            {t("action.logout")}
          </button>
        )}

        <nav className="route-list" aria-label={t("nav.label")}>
          {routes.map((item) => (
            <a
              key={item.id}
              className="route-button"
              href={`#/${item.id}`}
              aria-current={route === item.id ? "page" : undefined}
              onClick={(event) => selectRoute(event, item.id)}
            >
              {t(item.labelKey)}
            </a>
          ))}
        </nav>

        <PrivacyShieldControl
          active={privacyShieldActive}
          connected={connected}
          available={mutationAvailable("/api/v1/privacy/activate")}
          pending={activationPending}
          onActivate={handlePrivacyActivation}
          t={t}
        />
      </aside>

      <main className="owner-workspace" id="owner-workspace" tabIndex={-1}>
        <GlobalShellContext
          attentionCount={attentionCount}
          helpText={t(routeHelpKey(route))}
          routeLabel={routeLabel}
          routeOrigin={routeOrigin}
          searchQuery={searchQuery}
          sessionActive={authenticated}
          shieldActive={privacyShieldActive}
          t={t}
          onFeatureManifest={() =>
            setStatusNotice({
              kind: "message",
              key: "status.featureManifestUnavailable",
            })
          }
          onSearchChange={setSearchQuery}
          onSearchResultSelect={selectRouteById}
          searchAvailable={ownerSearchAvailable}
          searchResource={searchResource}
        />
        <p className="connection-status" role="status" aria-live="polite">
          {statusMessage}
        </p>
        <PlaneLedger
          facts={planeFacts}
          label={t("ledger.label")}
          seenLabel={t("common.seen")}
          validLabel={t("common.valid")}
        />
        {route === "home" && (
          <HomeView
            connected={connected}
            privacyShieldActive={privacyShieldActive}
            t={t}
          />
        )}
        {route === "family" && <FamilyMemoryView t={t} />}
        {route === "approvals" && (
          <ApprovalsView
            actionAuthorityFresh={actionAuthorityFresh}
            mutationAvailable={mutationAvailable}
            onRunMutation={runPreparedMutation}
            resource={management.approvals}
            t={t}
          />
        )}
        {route === "people-identity" && (
          <PeopleIdentityView
            actionAuthorityFresh={actionAuthorityFresh}
            consentClient={profileConsentClient}
            consentReadAvailable={profileConsentReadAvailable}
            locale={locale}
            mutationAvailable={mutationAvailable}
            onRunMutation={runPreparedMutation}
            resource={management.profiles}
            t={t}
          />
        )}
        {route === "memory" && (
          <MemoryView
            actionAuthorityFresh={actionAuthorityFresh}
            locale={locale}
            mutationAvailable={mutationAvailable}
            onRunMutation={runPreparedMutation}
            resource={management.memories}
            t={t}
          />
        )}
        {route === "ai-budget" && (
          <AiBudgetView
            actionAuthorityFresh={actionAuthorityFresh}
            budget={management.budget}
            providers={management.providers}
            searchStatus={management.searchStatus}
            draft={budgetDraft}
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
            locale={locale}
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
            t={t}
          />
        )}
        {route === "privacy-access" && (
          <>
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
          <ProfileLifecyclePanel
            client={lifecycleClient}
            actionAuthorityFresh={lifecycleAuthorityFresh}
            exportAvailable={mutationAvailable("/api/v1/profiles/{profile_id}/exports")}
            deleteAvailable={mutationAvailable("/api/v1/profiles/{profile_id}")}
            privacyBlocked={privacyShieldActive || activationPending}
            invalidationSignal={lifecycleController.signal}
            initialProfiles={invalidatedInitialViewsRef.current.has("profiles") ? undefined : initialManagementViews.profiles}
            locale={locale}
            onBusyChange={handleProfileBusy}
            onMutationComplete={handleProfileMutationComplete}
            preemptiveControls={(
              <>
                <PrivacyShieldControl
                  active={privacyShieldActive}
                  connected={connected}
                  available={mutationAvailable("/api/v1/privacy/activate")}
                  pending={activationPending}
                  onActivate={handlePrivacyActivation}
                  t={t}
                />
                {onLogout !== undefined ? (
                  <button className="logout-button" type="button" onClick={handleLogout}>
                    {t("action.logout")}
                  </button>
                ) : null}
              </>
            )}
          />
          </>
        )}
        {route === "backups" && (
          <BackupPagingController
            authenticated={authenticated}
            client={adminClient}
            initialPage={invalidatedInitialViewsRef.current.has("backups") ? undefined : initialManagementViews.backups}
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
                onRunMutation={runPreparedMutation}
                paging={paging}
                restoreConfirmation={restoreConfirmation}
                restoreTarget={restoreTarget}
                onConfirmationChange={setRestoreConfirmation}
                onOpenRestore={(backup) => {
                  restoreOpenerRef.current = activeElementOrNull();
                  setRestoreTarget(backup);
                  setRestoreConfirmation("");
                }}
                onCloseRestore={closeRestoreDialog}
                t={t}
              />
            )}
          </BackupPagingController>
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
        )}
        {route === "system" && <SystemView connected={connected} t={t} />}
        {pendingStepUp !== null && (
          <StepUpDialog
            pending={pendingStepUp}
            pinValue={stepUpPinDraft}
            canComplete={!stepUpVerifying && adminClient.completeStepUp !== undefined}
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

function routeFromHash(): RouteId | null {
  const candidate = window.location.hash.replace(/^#\/?/, "");
  return routes.some(({id}) => id === candidate) ? (candidate as RouteId) : null;
}

function hasCapabilityPath(paths: readonly string[], path: string): boolean {
  return paths.includes(path);
}

function GlobalShellContext({
  attentionCount,
  helpText,
  onFeatureManifest,
  onSearchChange,
  onSearchResultSelect,
  routeLabel,
  routeOrigin,
  searchAvailable,
  searchQuery,
  searchResource,
  sessionActive,
  shieldActive,
  t,
}: {
  attentionCount: number;
  helpText: string;
  onFeatureManifest: () => void;
  onSearchChange: (value: string) => void;
  onSearchResultSelect: (route: RouteId) => void;
  routeLabel: string;
  routeOrigin: string;
  searchAvailable: boolean;
  searchQuery: string;
  searchResource: SearchResource;
  sessionActive: boolean;
  shieldActive: boolean;
  t: Translate;
}) {
  return (
    <section className="global-shell-context" aria-label={t("shell.contextLabel")}>
      <div className="context-grid">
        <div>
          <span>{t("shell.environment")}</span>
          <strong>{t("brand.beta")}</strong>
        </div>
        <div>
          <span>{t("shell.route")}</span>
          <strong>{routeLabel}</strong>
        </div>
        <div>
          <span>{t("shell.session")}</span>
          <strong>{sessionActive ? t("shell.sessionActive") : t("shell.sessionInactive")}</strong>
        </div>
        <div>
          <span>{t("shell.routeOrigin")}</span>
          <strong>{routeOrigin}</strong>
        </div>
        <div>
          <span>{t("shell.attention")}</span>
          <strong>{attentionCount}</strong>
        </div>
        <div>
          <span>{t("shell.shield")}</span>
          <strong>{shieldActive ? t("privacy.shieldActive") : t("privacy.shieldInactive")}</strong>
        </div>
      </div>
      <div className="context-actions">
        <button type="button" onClick={onFeatureManifest}>
          {t("shell.featureManifest")}
        </button>
        <label className="context-search">
          <span>{t("shell.search")}</span>
          <input
            aria-controls="owner-console-search-results"
            type="search"
            value={searchQuery}
            onChange={(event) => onSearchChange(event.currentTarget.value)}
          />
        </label>
        <SearchResults
          onSelect={onSearchResultSelect}
          searchAvailable={searchAvailable}
          searchQuery={searchQuery}
          searchResource={searchResource}
          t={t}
        />
      </div>
      <p className="context-help">{t("shell.help", {text: helpText})}</p>
    </section>
  );
}

function SearchResults({
  onSelect,
  searchAvailable,
  searchQuery,
  searchResource,
  t,
}: {
  onSelect: (route: RouteId) => void;
  searchAvailable: boolean;
  searchQuery: string;
  searchResource: SearchResource;
  t: Translate;
}) {
  const trimmedQuery = searchQuery.trim();
  if (trimmedQuery.length === 0) {
    return <div hidden id="owner-console-search-results" />;
  }

  if (!searchAvailable || searchResource.status === "unavailable") {
    return (
      <p
        aria-live="polite"
        className="search-results unavailable-state"
        id="owner-console-search-results"
        role="status"
      >
        {t("shell.searchUnavailable")}
      </p>
    );
  }
  if (searchResource.status === "loading") {
    return (
      <p
        aria-live="polite"
        className="search-results muted-copy"
        id="owner-console-search-results"
        role="status"
      >
        {t("shell.searchPending")}
      </p>
    );
  }
  if (
    searchResource.status !== "ready" ||
    searchResource.data === null ||
    searchResource.data.results.length === 0
  ) {
    return (
      <p
        aria-live="polite"
        className="search-results muted-copy"
        id="owner-console-search-results"
        role="status"
      >
        {t("shell.searchEmpty")}
      </p>
    );
  }

  return (
    <ul
      aria-label={t("shell.searchResults")}
      className="search-results"
      id="owner-console-search-results"
      role="listbox"
    >
      {searchResource.data.results.map((result) => {
        const displayLabel = result.kind === "route"
          ? t(routeForSearchTarget(result.target_route).labelKey)
          : result.label;
        return (
          <li key={result.result_id} role="option">
            <button
              type="button"
              onClick={() => onSelect(result.target_route)}
            >
              <span>{displayLabel}</span>
              {result.description !== null && <span>{result.description}</span>}
            </button>
          </li>
        );
      })}
    </ul>
  );
}

function routeHelpKey(route: RouteId): MessageKey {
  switch (route) {
    case "home":
      return "help.home";
    case "family":
      return "help.family";
    case "approvals":
      return "help.approvals";
    case "people-identity":
      return "help.peopleIdentity";
    case "memory":
      return "help.memory";
    case "ai-budget":
      return "help.aiBudget";
    case "reachy-offline":
      return "help.reachyOffline";
    case "privacy":
      return "help.privacy";
    case "privacy-access":
      return "help.privacyAccess";
    case "backups":
      return "help.backups";
    case "audit":
      return "help.audit";
    case "system":
      return "help.system";
  }
}

function countAttentionItems(management: ManagementState): number {
  const approvals = management.approvals;
  if (approvals.status !== "ready" || approvals.data === null) return 0;
  return approvals.data.items.filter((item) => item.state === "pending").length;
}

export function classifyRouteOrigin(
  hostname = window.location.hostname,
): string {
  hostname = hostname.toLocaleLowerCase();
  if (hostname === "" || hostname === "localhost" || hostname === "127.0.0.1") {
    return "localhost";
  }
  if (isPrivateLanHost(hostname)) {
    return "paired LAN";
  }
  return "unverified origin";
}

function activeElementOrNull(): HTMLElement | null {
  return document.activeElement instanceof HTMLElement ? document.activeElement : null;
}

function restoreFocusLater(ref: MutableRefObject<HTMLElement | null>): void {
  const target = ref.current;
  ref.current = null;
  if (target === null) return;
  window.setTimeout(() => target.focus(), 0);
}

function handleDialogKeyDown(
  event: ReactKeyboardEvent<HTMLElement>,
  onEscape: () => void,
): void {
  if (event.defaultPrevented) return;
  if (event.key === "Escape") {
    event.preventDefault();
    event.stopPropagation();
    onEscape();
    return;
  }
  if (event.key !== "Tab") return;
  const focusable = findFocusableDialogElements(event.currentTarget);
  if (focusable.length === 0) {
    event.preventDefault();
    return;
  }
  const first = focusable[0];
  const last = focusable.at(-1) ?? first;
  const activeElement = activeElementOrNull();
  const focusIsOutsideDialog =
    activeElement === null || !event.currentTarget.contains(activeElement);
  if (event.shiftKey && (focusIsOutsideDialog || activeElement === first)) {
    event.preventDefault();
    last.focus();
  } else if (!event.shiftKey && (focusIsOutsideDialog || activeElement === last)) {
    event.preventDefault();
    first.focus();
  }
}

function findFocusableDialogElements(container: HTMLElement): HTMLElement[] {
  const selector = [
    "a[href]",
    "button:not([disabled])",
    "input:not([disabled])",
    "select:not([disabled])",
    "textarea:not([disabled])",
    "[tabindex]:not([tabindex='-1'])",
  ].join(",");
  return Array.from(container.querySelectorAll<HTMLElement>(selector)).filter(
    (element) =>
      element.getAttribute("aria-hidden") !== "true" &&
      element.tabIndex >= 0,
  );
}

function buildPlaneFacts(
  snapshot: OwnerConsoleSnapshot | null,
  t: Translate,
): PlaneFact[] {
  if (snapshot === null) {
    return buildDisconnectedFacts(t);
  }
  const shieldActive = privacyEffectsConfirmed(snapshot);
  return [
    {
      label: t("ledger.microphone.label"),
      state:
        snapshot.microphone === "muted"
          ? t("ledger.microphone.muted")
          : t("ledger.microphone.wakeOnly"),
      detail: t("ledger.microphone.detail"),
      observedAt: snapshot.observedAt,
      validUntil: snapshot.validUntil,
      tone: snapshot.microphone === "muted" ? "blocked" : "guarded",
    },
    {
      label: t("ledger.reachy.label"),
      state:
        snapshot.reachy === "stop_all_ready"
          ? t("ledger.reachy.stopReady")
          : t("common.unavailable"),
      detail: t("ledger.reachy.detail"),
      observedAt: snapshot.observedAt,
      validUntil: snapshot.validUntil,
      tone: snapshot.reachy === "stop_all_ready" ? "ready" : "attention",
    },
    {
      label: t("ledger.cloud.label"),
      state:
        snapshot.cloud === "blocked"
          ? t("ledger.cloud.routeBlocked")
          : t("ledger.cloud.outbound"),
      detail: t("ledger.cloud.detail"),
      observedAt: snapshot.observedAt,
      validUntil: snapshot.validUntil,
      tone: snapshot.cloud === "blocked" ? "blocked" : "guarded",
    },
    {
      label: t("ledger.privacy.label"),
      state: shieldActive
        ? t("ledger.privacy.shieldActive")
        : t("ledger.privacy.basicGuard"),
      detail:
        snapshot.privacy === "shield_active" && !shieldActive
          ? t("ledger.privacy.incomplete")
          : t("ledger.privacy.detail"),
      observedAt: snapshot.observedAt,
      validUntil: snapshot.validUntil,
      tone: shieldActive ? "blocked" : "attention",
    },
    {
      label: t("ledger.timer.label"),
      state:
        snapshot.timer === "ready"
          ? t("ledger.timer.localReady")
          : t("common.unavailable"),
      detail: t("ledger.timer.detail"),
      observedAt: snapshot.observedAt,
      validUntil: snapshot.validUntil,
      tone: snapshot.timer === "ready" ? "ready" : "attention",
    },
    {
      label: t("ledger.system.health"),
      state:
        snapshot.system === "lan_only"
          ? t("ledger.system.lanOnly")
          : t("common.unavailable"),
      detail: t("ledger.system.runtime"),
      observedAt: snapshot.observedAt,
      validUntil: snapshot.validUntil,
      tone: snapshot.system === "lan_only" ? "guarded" : "attention",
    },
  ];
}

function buildDisconnectedFacts(t: Translate): PlaneFact[] {
  return [
    [t("ledger.microphone.label"), t("ledger.disconnected.microphone")],
    [t("ledger.reachy.label"), t("ledger.disconnected.reachy")],
    [t("ledger.cloud.label"), t("ledger.disconnected.cloud")],
    [t("ledger.privacy.label"), t("ledger.disconnected.privacy")],
    [t("ledger.timer.label"), t("ledger.disconnected.timer")],
    [t("ledger.system.health"), t("ledger.disconnected.system")],
  ].map(([label, detail]) => ({
    label,
    state: t("common.notVerified"),
    detail,
    observedAt: t("common.noEvidence"),
    validUntil: t("common.notApplicable"),
    tone: "attention" as const,
  }));
}

function PlaneLedger({
  facts,
  label,
  seenLabel,
  validLabel,
}: {
  facts: PlaneFact[];
  label: string;
  seenLabel: string;
  validLabel: string;
}) {
  return (
    <section className="plane-ledger" aria-label={label}>
      {facts.map((fact) => (
        <article className={`plane-fact ${fact.tone}`} key={fact.label}>
          <div>
            <h2>{fact.label}</h2>
            <p>{fact.state}</p>
          </div>
          <dl>
            <div>
              <dt>{seenLabel}</dt>
              <dd>{fact.observedAt}</dd>
            </div>
            <div>
              <dt>{validLabel}</dt>
              <dd>{fact.validUntil}</dd>
            </div>
          </dl>
          <span>{fact.detail}</span>
        </article>
      ))}
    </section>
  );
}

function PrivacyShieldControl({
  active,
  available,
  connected,
  pending,
  onActivate,
  t,
}: {
  active: boolean;
  available: boolean;
  connected: boolean;
  pending: boolean;
  onActivate: () => void;
  t: Translate;
}) {
  return (
    <section className="privacy-control" aria-label={t("privacyControl.region")}>
      <p>
        {active
          ? t("privacyControl.titleActive")
          : t("privacyControl.titleInactive")}
      </p>
      <button
        type="button"
        onClick={onActivate}
        disabled={!connected || !available || active || pending}
      >
        {privacyButtonLabel({active, available, connected, pending, t})}
      </button>
    </section>
  );
}

function privacyButtonLabel({
  active,
  available,
  connected,
  pending,
  t,
}: {
  active: boolean;
  available: boolean;
  connected: boolean;
  pending: boolean;
  t: Translate;
}) {
  if (active) return t("privacyControl.activeButton");
  if (!connected) return t("privacyControl.connect");
  if (!available) return t("privacyControl.unavailable");
  if (pending) return t("privacyControl.pending");
  return t("privacyControl.activate");
}

function HomeView({
  connected,
  privacyShieldActive,
  t,
}: {
  connected: boolean;
  privacyShieldActive: boolean;
  t: Translate;
}) {
  return (
    <section className="owner-page">
      <div className="page-kicker">{t("home.kicker")}</div>
      <h2>{t("route.home")}</h2>
      <div className="home-grid">
        <article>
          <h3>{t("home.reachyHeading")}</h3>
          <p>
            {connected
              ? t("home.reachyReady")
              : t("home.reachyMissing")}
          </p>
        </article>
        <article>
          <h3>{t("home.conversationHeading")}</h3>
          <p>
            {connected
              ? t("home.conversationReady")
              : t("home.conversationMissing")}
          </p>
        </article>
        <article>
          <h3>{t("home.privacyHeading")}</h3>
          <p>
            {privacyShieldActive
              ? t("home.privacyActive")
              : t("home.privacyInactive")}
          </p>
        </article>
      </div>
    </section>
  );
}

function FamilyMemoryView({t}: {t: Translate}) {
  return (
    <section className="owner-page">
      <div className="page-kicker">{t("route.family")}</div>
      <h2>{t("route.family")}</h2>
      <p className="muted-copy">{t("family.noProfileData")}</p>
      <div className="family-layout">
        <article>
          <h3>{t("route.peopleIdentity")}</h3>
          <p className="muted-copy">{t("family.noSynthetic")}</p>
        </article>
        <article>
          <h3>{t("family.memoryReview")}</h3>
          <p className="private-row">{t("memory.bodyHidden")}</p>
          <p className="muted-copy">{t("family.pendingMemories")}</p>
        </article>
      </div>
    </section>
  );
}

type ApprovalItem = ManagementViews["approvals"]["items"][number];

const approvalKindKeys = {
  memory: "approval.kind.memory",
  identity_enrollment: "approval.kind.identity_enrollment",
  sensitive_change: "approval.kind.sensitive_change",
  budget: "approval.kind.budget",
  provider: "approval.kind.provider",
} as const satisfies Record<ApprovalItem["kind"], MessageKey>;

const approvalStateKeys = {
  pending: "approval.state.pending",
  approved: "approval.state.approved",
  rejected: "approval.state.rejected",
  expired: "approval.state.expired",
  closed: "approval.state.closed",
} as const satisfies Record<ApprovalItem["state"], MessageKey>;

const approvalRiskKeys = {
  low: "approval.value.low",
  medium: "approval.value.medium",
  high: "approval.value.high",
  critical: "approval.value.critical",
  unavailable: "approval.value.unavailable",
} as const satisfies Record<ApprovalItem["risk"], MessageKey>;

const approvalSensitivityKeys = {
  low: "approval.value.low",
  moderate: "approval.value.moderate",
  high: "approval.value.high",
  restricted: "approval.value.restricted",
  unavailable: "approval.value.unavailable",
} as const satisfies Record<ApprovalItem["sensitivity"], MessageKey>;

const approvalStorageKeys = {
  none: "approval.value.none",
  low: "approval.value.low",
  moderate: "approval.value.moderate",
  high: "approval.value.high",
  unavailable: "approval.value.unavailable",
} as const satisfies Record<ApprovalItem["storage_impact"], MessageKey>;

const approvalCountKeys = {
  none: "approval.count.none",
  single: "approval.count.single",
  few: "approval.count.few",
  many: "approval.count.many",
  unavailable: "approval.count.unavailable",
} as const satisfies Record<ApprovalItem["count_impact"], MessageKey>;

const approvalConsentKeys = {
  ok: "approval.consent.ok",
  needs_attention: "approval.consent.needs_attention",
  unavailable: "approval.consent.unavailable",
} as const satisfies Record<ApprovalItem["consent_health"], MessageKey>;

const approvalSummaryKeys = {
  "approval.memory.create": "approval.summary.memoryCreate",
  "approval.memory.replace": "approval.summary.memoryReplace",
  "approval.memory.delete": "approval.summary.memoryDelete",
  "approval.memory.action": "approval.summary.memoryAction",
  "approval.memory.guardian_review": "approval.summary.memoryGuardianReview",
  "approval.identity.enroll": "approval.summary.identityEnroll",
  "approval.identity.cancel": "approval.summary.identityCancel",
  "approval.budget.change": "approval.summary.budgetChange",
  "approval.provider.review": "approval.summary.providerReview",
  "approval.provider.configure": "approval.summary.providerConfigure",
  "approval.sensitive.change": "approval.summary.sensitiveChange",
  "approval.closed.invalidated": "approval.summary.closedInvalidated",
  "approval.closed.unknown": "approval.summary.closedUnknown",
} as const satisfies Record<string, MessageKey>;

const approvalSummaryKinds = {
  "approval.memory.create": "memory",
  "approval.memory.replace": "memory",
  "approval.memory.delete": "memory",
  "approval.memory.action": "memory",
  "approval.identity.enroll": "identity_enrollment",
  "approval.identity.cancel": "identity_enrollment",
  "approval.budget.change": "budget",
  "approval.provider.review": "provider",
  "approval.provider.configure": "provider",
  "approval.sensitive.change": "sensitive_change",
} as const satisfies Record<string, ApprovalItem["kind"]>;

function approvalSummaryMessageKey(approval: ApprovalItem): MessageKey {
  const summary = approval.summary;
  if (summary === "approval.closed.invalidated" || summary === "approval.closed.unknown") {
    return approval.state === "closed"
      ? approvalSummaryKeys[summary]
      : "approval.summary.fallback";
  }
  if (summary === "approval.memory.guardian_review") {
    return approval.kind === "memory" && approval.state === "pending"
      ? approvalSummaryKeys[summary]
      : "approval.summary.fallback";
  }
  if (summary in approvalSummaryKinds) {
    const knownSummary = summary as keyof typeof approvalSummaryKinds;
    return approvalSummaryKinds[knownSummary] === approval.kind
      ? approvalSummaryKeys[knownSummary]
      : "approval.summary.fallback";
  }
  return "approval.summary.fallback";
}

function ApprovalsView({
  actionAuthorityFresh,
  mutationAvailable,
  onRunMutation,
  resource,
  t,
}: {
  actionAuthorityFresh: boolean;
  mutationAvailable: (path: AdminMutationRequest["path"]) => boolean;
  onRunMutation: RunPreparedMutation;
  resource: ManagementResource<"approvals">;
  t: Translate;
}) {
  const approveAvailable = mutationAvailable(
    "/api/v1/approvals/{approval_id}/approve",
  );
  const rejectAvailable = mutationAvailable(
    "/api/v1/approvals/{approval_id}/reject",
  );
  const writeControlsAvailable = approveAvailable || rejectAvailable;
  return (
    <section className="owner-page">
      <div className="page-kicker">{t("nav.label")}</div>
      <h2>{t("route.approvals")}</h2>
      <ResourceMessage resources={[resource]} t={t} />
      {resource.status === "ready" && resource.data !== null && (
        <div className="management-stack">
          {!writeControlsAvailable && (
            <p className="unavailable-state">{t("shell.writeUnavailable")}</p>
          )}
          {resource.data.items.length === 0 ? (
            <p className="muted-copy">{t("approvals.empty")}</p>
          ) : (
            resource.data.items.map((approval) => {
              const guardianReview =
                approval.kind === "memory" &&
                approval.state === "pending" &&
                approval.summary === "approval.memory.guardian_review";
              const canApprove = guardianReview && actionAuthorityFresh && approveAvailable;
              const canReject = guardianReview && actionAuthorityFresh && rejectAvailable;
              return (
              <article className="management-card" key={approval.approval_id}>
                <div className="card-head">
                  <div>
                    <p className="eyebrow">{t(approvalKindKeys[approval.kind])}</p>
                    <h3>{t(approvalSummaryMessageKey(approval))}</h3>
                  </div>
                  <span className={`state-pill ${approval.risk}`}>
                    {t(approvalRiskKeys[approval.risk])}
                  </span>
                </div>
                <dl className="detail-grid">
                  <div>
                    <dt>{t("common.state")}</dt>
                    <dd>{t(approvalStateKeys[approval.state])}</dd>
                  </div>
                  <div>
                    <dt>{t("common.sensitivity")}</dt>
                    <dd>{t(approvalSensitivityKeys[approval.sensitivity])}</dd>
                  </div>
                  <div>
                    <dt>{t("common.storage")}</dt>
                    <dd>{t(approvalStorageKeys[approval.storage_impact])}</dd>
                  </div>
                  <div>
                    <dt>{t("approvals.directTargets")}</dt>
                    <dd>{t(approvalCountKeys[approval.count_impact])}</dd>
                  </div>
                  <div>
                    <dt>{t("common.consent")}</dt>
                    <dd>{t(approvalConsentKeys[approval.consent_health])}</dd>
                  </div>
                  <div>
                    <dt>{t("approvals.reviewTime")}</dt>
                    <dd>
                      {approval.reviewed_at !== null ? (
                        <time dateTime={approval.reviewed_at}>{approval.reviewed_at}</time>
                      ) : approval.state === "approved" || approval.state === "rejected" ? (
                        t("approvals.reviewTimeMissing")
                      ) : (
                        t("approvals.notReviewed")
                      )}
                    </dd>
                  </div>
                </dl>
                {guardianReview ? (
                  <div className="action-row">
                    {approveAvailable && (
                      <button
                        type="button"
                        disabled={!canApprove}
                        onClick={() => {
                          void onRunMutation({
                            action: t("action.approveRequest"),
                            method: "POST",
                            path: "/api/v1/approvals/{approval_id}/approve",
                            pathParams: {approval_id: approval.approval_id},
                            payload: {desired_decision: {confirmed: true}},
                          });
                        }}
                      >
                        {t("action.approve")}
                      </button>
                    )}
                    {rejectAvailable && (
                      <button
                        type="button"
                        disabled={!canReject}
                        onClick={() => {
                          void onRunMutation({
                            action: t("action.rejectRequest"),
                            method: "POST",
                            path: "/api/v1/approvals/{approval_id}/reject",
                            pathParams: {approval_id: approval.approval_id},
                            payload: {desired_decision: {confirmed: true}},
                          });
                        }}
                      >
                        {t("action.reject")}
                      </button>
                    )}
                    <span>
                      {actionAuthorityFresh
                        ? t("approvals.stepUpRequired")
                        : t("approvals.disabled")}
                    </span>
                  </div>
                ) : (
                  <p className="muted-copy">{t("approvals.readOnly")}</p>
                )}
              </article>
              );
            })
          )}
        </div>
      )}
    </section>
  );
}

function PeopleIdentityView({
  actionAuthorityFresh,
  consentClient,
  consentReadAvailable,
  locale,
  mutationAvailable,
  onRunMutation,
  resource,
  t,
}: {
  actionAuthorityFresh: boolean;
  consentClient: ProfileConsentClient | null;
  consentReadAvailable: boolean;
  locale: Locale;
  mutationAvailable: (path: AdminMutationRequest["path"]) => boolean;
  onRunMutation: RunPreparedMutation;
  resource: ManagementResource<"profiles">;
  t: Translate;
}) {
  const firstActiveProfile =
    resource.status === "ready" && resource.data !== null
      ? resource.data.profiles.find((profile) => profile.active)
      : undefined;
  const enrollmentAvailable = mutationAvailable("/api/v1/identity/enrollments");
  return (
    <section className="owner-page">
      <div className="page-kicker">{t("identity.kicker")}</div>
      <h2>{t("route.peopleIdentity")}</h2>
      <p className="muted-copy">{t("identity.passkeyPresence")}</p>
      {enrollmentAvailable ? (
        <div className="toolbar-row">
          <button
            type="button"
            disabled={!actionAuthorityFresh || firstActiveProfile === undefined}
            onClick={() => {
              if (firstActiveProfile === undefined) return;
              void onRunMutation({
                action: t("action.startFaceEnrollment"),
                method: "POST",
                path: "/api/v1/identity/enrollments",
                payload: {
                  modality: "face",
                  profile_id: firstActiveProfile.profile_id,
                  reenrollment_days: 180,
                },
              });
            }}
          >
            {t("action.startFaceEnrollment")}
          </button>
          <span className="muted-copy">
            {actionAuthorityFresh
              ? t("identity.cameraClosed")
              : t("identity.disabled")}
          </span>
        </div>
      ) : (
        <p className="unavailable-state">{t("shell.writeUnavailable")}</p>
      )}
      <ResourceMessage resources={[resource]} t={t} />
      {resource.status === "ready" && resource.data !== null && (
        <div className="management-grid">
          {resource.data.profiles.length === 0 ? (
            <p className="muted-copy">{t("identity.empty")}</p>
          ) : (
            resource.data.profiles.map((profile) => (
              <article className="management-card" key={profile.profile_id}>
                <div className="card-head">
                  <div>
                    <p className="eyebrow">{profile.profile_class}</p>
                    <h3>{profile.display_label}</h3>
                  </div>
                  <span className={`state-pill ${profile.consent_health}`}>
                    {profile.consent_health}
                  </span>
                </div>
                <dl className="detail-grid">
                  <div>
                    <dt>{t("common.status")}</dt>
                    <dd>{profile.active ? "active" : "inactive"}</dd>
                  </div>
                  <div>
                    <dt>{t("common.updated")}</dt>
                    <dd>{formatTimestamp(locale, profile.updated_at)}</dd>
                  </div>
                </dl>
                <ProfileConsentPanel
                  client={consentClient}
                  locale={locale}
                  profileId={profile.profile_id}
                  readAvailable={consentReadAvailable}
                />
              </article>
            ))
          )}
        </div>
      )}
    </section>
  );
}

function MemoryView({
  actionAuthorityFresh,
  locale,
  mutationAvailable,
  onRunMutation,
  resource,
  t,
}: {
  actionAuthorityFresh: boolean;
  locale: Locale;
  mutationAvailable: (path: AdminMutationRequest["path"]) => boolean;
  onRunMutation: RunPreparedMutation;
  resource: ManagementResource<"memories">;
  t: Translate;
}) {
  const expireAvailable = mutationAvailable("/api/v1/memories/{memory_id}/expire");
  const deleteAvailable = mutationAvailable("/api/v1/memories/{memory_id}");
  const writeControlsAvailable = expireAvailable || deleteAvailable;
  return (
    <section className="owner-page">
      <div className="page-kicker">{t("route.memory")}</div>
      <h2>{t("route.memory")}</h2>
      <ResourceMessage resources={[resource]} t={t} />
      {resource.status === "ready" && resource.data !== null && (
        <div className="management-stack">
          {!writeControlsAvailable && (
            <p className="unavailable-state">{t("shell.writeUnavailable")}</p>
          )}
          {resource.data.items.length === 0 ? (
            <p className="muted-copy">{t("memory.empty")}</p>
          ) : (
            resource.data.items.map((memory) => (
              <article className="management-card" key={memory.memory_handle}>
                <div className="card-head">
                  <div>
                    <p className="eyebrow">{memory.kind}</p>
                    <h3>{t("memory.lifecycleRecord")}</h3>
                    <p className="record-handle">{memory.memory_handle}</p>
                  </div>
                  <span className={`state-pill ${memory.state}`}>{memory.state}</span>
                </div>
                <p className="private-row">{t("memory.bodyHidden")}</p>
                <dl className="detail-grid">
                  <div>
                    <dt>{t("common.sensitivity")}</dt>
                    <dd>{memory.sensitivity_band}</dd>
                  </div>
                  <div>
                    <dt>{t("common.storage")}</dt>
                    <dd>
                      {memory.storage_impact.storage_band === "unavailable"
                        ? t("common.unavailable")
                        : memory.storage_impact.storage_band}
                    </dd>
                  </div>
                  <div>
                    <dt>{t("common.relatedCount")}</dt>
                    <dd>
                      {memory.count_impact.related_count_band === "unavailable"
                        ? t("common.unavailable")
                        : memory.count_impact.related_count_band}
                    </dd>
                  </div>
                  <div>
                    <dt>{t("common.consent")}</dt>
                    <dd>
                      {memory.consent_health.state === "unavailable"
                        ? t("common.unavailable")
                        : memory.consent_health.state}
                    </dd>
                  </div>
                  <div>
                    <dt>{t("common.review")}</dt>
                    <dd>
                      {memory.review_at === null
                        ? t("common.unavailable")
                        : formatTimestamp(locale, memory.review_at)}
                    </dd>
                  </div>
                  <div>
                    <dt>{t("common.expires")}</dt>
                    <dd>
                      {memory.expires_at === null
                        ? t("common.doesNotExpire")
                        : formatTimestamp(locale, memory.expires_at)}
                    </dd>
                  </div>
                </dl>
                {writeControlsAvailable && (
                  <div className="action-row">
                    {expireAvailable && (
                      <button
                        type="button"
                        disabled={!actionAuthorityFresh}
                        onClick={() => {
                          void onRunMutation({
                            action: t("action.expire"),
                            method: "POST",
                            path: "/api/v1/memories/{memory_id}/expire",
                            pathParams: {memory_id: memory.memory_handle},
                            payload: {},
                          });
                        }}
                      >
                        {t("action.expire")}
                      </button>
                    )}
                    {deleteAvailable && (
                      <button
                        type="button"
                        disabled={!actionAuthorityFresh}
                        onClick={() => {
                          void onRunMutation({
                            action: t("action.delete"),
                            method: "DELETE",
                            path: "/api/v1/memories/{memory_id}",
                            pathParams: {memory_id: memory.memory_handle},
                            payload: {},
                          });
                        }}
                      >
                        {t("action.delete")}
                      </button>
                    )}
                    {!actionAuthorityFresh && (
                      <span>{t("memory.lifecycleDisabled")}</span>
                    )}
                  </div>
                )}
              </article>
            ))
          )}
        </div>
      )}
    </section>
  );
}

function AiBudgetView({
  actionAuthorityFresh, budget, providers, searchStatus, draft, locale,
  mutationAvailable, onDraftChange, onRunMutation, t,
}: {
  actionAuthorityFresh: boolean;
  budget: ManagementResource<"budget">;
  providers: ManagementResource<"providers">;
  searchStatus: ManagementResource<"searchStatus">;
  draft: string;
  locale: Locale;
  mutationAvailable: (path: AdminMutationRequest["path"]) => boolean;
  onDraftChange: (value: string) => void;
  onRunMutation: RunPreparedMutation;
  t: Translate;
}) {
  const budgetReady = budget.status === "ready" && budget.data !== null;
  const budgetWriteAvailable = mutationAvailable("/api/v1/budget");
  const providerReviewAvailable = mutationAvailable("/api/v1/providers/{provider}/review");
  const providerToggleAvailable = mutationAvailable("/api/v1/providers/{provider}");
  const hardLimit = budget.data?.hard_limit_micros_sgd ?? 0;
  const hardLimitDisplay = draft || microsToSgdDollars(hardLimit);
  const parsedDraft = Number(draft || microsToSgdDollars(hardLimit));
  const canStage = budgetWriteAvailable && actionAuthorityFresh && budgetReady &&
    Number.isFinite(parsedDraft) && parsedDraft > 0;

  return (
    <section className="owner-page">
      <div className="page-kicker">{t("common.pricing")}</div>
      <h2>{t("route.aiBudget")}</h2>
      <SearchBoundaryCard locale={locale} resource={searchStatus} t={t} />
      <ResourceMessage resources={[searchStatus]} t={t} />
      <div className="management-stack">
        <section aria-labelledby="monthly-budget-heading">
          <h3 id="monthly-budget-heading">{t("budget.heading")}</h3>
          <ResourceMessage resources={[budget]} t={t} />
          {budgetReady && budget.data !== null && (
            <BudgetStatusCard budget={budget.data} locale={locale} t={t}>
              {!budgetWriteAvailable && <p className="unavailable-state">{t("shell.writeUnavailable")}</p>}
              {budgetWriteAvailable && (
                <div className="form-strip">
                  <label htmlFor="hard-limit">{t("form.hardLimit")}</label>
                  <input id="hard-limit" inputMode="decimal" min="0" step="1" type="number"
                    value={hardLimitDisplay}
                    onChange={(event) => onDraftChange(event.currentTarget.value)} />
                  <button type="button" disabled={!canStage} onClick={() => {
                    void onRunMutation({
                      action: t("action.saveBudget"), method: "PATCH", path: "/api/v1/budget",
                      payload: {hard_limit_micros_sgd: Math.round(parsedDraft * 1_000_000)},
                    });
                  }}>{t("action.save")}</button>
                </div>
              )}
            </BudgetStatusCard>
          )}
        </section>
        <section aria-labelledby="provider-status-heading">
          <h3 id="provider-status-heading">{t("providers.heading")}</h3>
          <ResourceMessage resources={[providers]} t={t} />
          {providers.status === "ready" && providers.data !== null && (
            <ProviderStatusCards providers={providers.data} locale={locale} t={t}
              renderActions={(provider) => (
                <div className="action-row">
                  {providerReviewAvailable && (
                    <button type="button" disabled={!actionAuthorityFresh} onClick={() => {
                      void onRunMutation({
                        action: t("action.reviewProvider"), method: "POST",
                        path: "/api/v1/providers/{provider}/review",
                        pathParams: {provider: provider.provider},
                        payload: {desired_review: {
                          accept_current_evidence: true,
                          acknowledge_non_zdr_processing: true,
                          acknowledge_provider_limit_is_defense_in_depth: true,
                        }},
                      });
                    }}>{t("action.reviewProvider")}</button>
                  )}
                  {providerToggleAvailable && provider.toggle_supported && (
                    <button type="button" disabled={!actionAuthorityFresh} onClick={() => {
                      void onRunMutation({
                        action: provider.configuration_enabled
                          ? t("action.disableProvider") : t("action.enableProvider"),
                        method: "PATCH", path: "/api/v1/providers/{provider}",
                        pathParams: {provider: provider.provider},
                        payload: {desired_provider: {enabled: !provider.configuration_enabled}},
                      });
                    }}>{provider.configuration_enabled ? t("action.disableProvider") : t("action.enableProvider")}</button>
                  )}
                  {!providerReviewAvailable && !(providerToggleAvailable && provider.toggle_supported) && (
                    <p className="unavailable-state">{t("shell.writeUnavailable")}</p>
                  )}
                </div>
              )} />
          )}
        </section>
      </div>
    </section>
  );
}

function SearchBoundaryCard({
  locale,
  resource,
  t,
}: {
  locale: Locale;
  resource: ManagementResource<"searchStatus">;
  t: Translate;
}) {
  if (resource.status !== "ready" || resource.data === null) return null;
  const status = resource.data;
  const experimentalMessage = status.mode.experimental_available
    ? status.mode.experimental_expires_at === null
      ? t("search.experimentalAvailable")
      : t("search.experimentalAvailableUntil", {
          timestamp: formatTimestamp(locale, status.mode.experimental_expires_at),
        })
    : t("search.experimentalAbsent");
  return (
    <article
      aria-label={t("search.boundary")}
      className="management-card search-boundary-card"
    >
      <div className="card-head">
        <div>
          <p className="eyebrow">{t("search.kicker")}</p>
          <h3>{t(searchModeMessageKey(status.mode.web_mode))}</h3>
        </div>
        <span className={`state-pill ${status.health}`}>
          {t(searchHealthMessageKey(status.health))}
        </span>
      </div>
      <div className="boundary-axes">
        <div>
          <span>{t("search.cloudRoute")}</span>
          <strong>{t(searchCloudMessageKey(status.cloud_state))}</strong>
        </div>
        <div>
          <span>{t("search.webMode")}</span>
          <strong>{t(searchModeMessageKey(status.mode.web_mode))}</strong>
        </div>
      </div>
      <p className="boundary-cap">
        {t(
          status.mode.pass_cap === 1
            ? "search.capSummaryOne"
            : "search.capSummaryMany",
          {passes: status.mode.pass_cap, sources: status.mode.source_cap},
        )}
      </p>
      <dl className="detail-grid">
        <div>
          <dt>{t("search.providerReview")}</dt>
          <dd>{status.provider_review_version ?? t("common.notVerified")}</dd>
        </div>
        <div>
          <dt>{t("search.providerReviewAge")}</dt>
          <dd>
            {status.provider_review_age_seconds === null
              ? t("common.notVerified")
              : t("search.ageSeconds", {
                  seconds: status.provider_review_age_seconds,
                })}
          </dd>
        </div>
        <div>
          <dt>{t("search.pricingVersion")}</dt>
          <dd>{status.pricing_version ?? t("common.notVerified")}</dd>
        </div>
        <div>
          <dt>{t("search.toolVersion")}</dt>
          <dd>{status.search_tool_version ?? t("common.notVerified")}</dd>
        </div>
        <div>
          <dt>{t("search.reservedCost")}</dt>
          <dd>
            {formatSgdMicrosExactForLocale(
              locale,
              status.reserved_cost_micro_sgd,
            )}
          </dd>
        </div>
        <div>
          <dt>{t("search.actualCost")}</dt>
          <dd>
            {formatSgdMicrosExactForLocale(locale, status.actual_cost_micro_sgd)}
          </dd>
        </div>
        <div>
          <dt>{t("search.citations")}</dt>
          <dd>{t(searchCitationMessageKey(status.citation_status))}</dd>
        </div>
        <div>
          <dt>{t("search.reason")}</dt>
          <dd className="record-handle">{status.mode.reason_code}</dd>
        </div>
        <div>
          <dt>{t("common.seen")}</dt>
          <dd>{formatTimestamp(locale, status.observed_at)}</dd>
        </div>
        <div>
          <dt>{t("common.valid")}</dt>
          <dd>{formatTimestamp(locale, status.valid_until)}</dd>
        </div>
      </dl>
      <p className="boundary-disclosure">{t("search.ephemeralDisclosure")}</p>
      <p className="boundary-experimental">{experimentalMessage}</p>
    </article>
  );
}

function searchCloudMessageKey(
  cloudState: ManagementViews["searchStatus"]["cloud_state"],
): MessageKey {
  return cloudState === "ONLINE_ALLOWED"
    ? "search.cloudOnline"
    : "search.cloudOffline";
}

function searchModeMessageKey(
  webMode: ManagementViews["searchStatus"]["mode"]["web_mode"],
): MessageKey {
  switch (webMode) {
    case "controlled":
      return "search.modeControlled";
    case "no_web":
      return "search.modeNoWeb";
    case "experimental_multi_pass":
      return "search.modeExperimental";
  }
}

function searchHealthMessageKey(
  health: ManagementViews["searchStatus"]["health"],
): MessageKey {
  switch (health) {
    case "healthy":
      return "search.healthHealthy";
    case "disabled":
      return "search.healthDisabled";
    case "unavailable":
      return "search.healthUnavailable";
  }
}

function searchCitationMessageKey(
  citationStatus: ManagementViews["searchStatus"]["citation_status"],
): MessageKey {
  switch (citationStatus) {
    case "validated":
      return "search.citationValidated";
    case "rejected":
      return "search.citationRejected";
    case "partial":
      return "search.citationPartial";
    case "not_started":
      return "search.citationNotStarted";
  }
}

function ReachyOfflineView({
  actionAuthorityFresh,
  locale,
  mutationAvailable,
  onRunMutation,
  reachy,
  offline,
  t,
}: {
  actionAuthorityFresh: boolean;
  locale: Locale;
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
      <ResourceMessage resources={[reachy]} t={t} />
      {reachy.status === "ready" && reachy.data !== null && (
        <ReachyStatusCard reachy={reachy.data} locale={locale} t={t} />
      )}
      <h3>{t("reachy.offlineAsr")}</h3>
      <ResourceMessage resources={[offline]} t={t} />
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
                  type="button"
                  disabled={!actionAuthorityFresh || reachy.data.gesture_tests.length === 0}
                  onClick={() => {
                    void onRunMutation({
                      action: t("action.testSafeGesture"),
                      method: "POST",
                      path: "/api/v1/reachy/gestures/{gesture}/test",
                      pathParams: {gesture: "nod"},
                      payload: {},
                    });
                  }}
                >
                  {t("action.testSafeGesture")}
                </button>
              )}
              {promptTestAvailable && (
                <button
                  type="button"
                  disabled={!actionAuthorityFresh || offline.data.prompt_tests.length === 0}
                  onClick={() => {
                    void onRunMutation({
                      action: t("action.testOfflinePrompt"),
                      method: "POST",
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
        </div>
      )}
      {offline.status === "ready" && offline.data !== null && (
        <div className="management-stack">
          <OfflineStatusCard view={offline.data} locale={locale} t={t} />
          <div className="management-grid">
            {offline.data.prompt_tests.map((test) => (
              <article className="management-card" key={`${test.prompt_id}-${test.language}`}>
                <h3>{test.display_text}</h3>
                <p className="muted-copy">{test.language}</p>
              </article>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}

function PrivacyAccessView({
  actionAuthorityFresh,
  lanHttpsAvailable,
  privacy,
  access,
  locale,
  mutationAvailable,
  onRunMutation,
  passkeys,
  t,
}: {
  actionAuthorityFresh: boolean;
  lanHttpsAvailable: boolean;
  privacy: ManagementResource<"privacy">;
  access: ManagementResource<"access">;
  locale: Locale;
  mutationAvailable: (path: AdminMutationRequest["path"]) => boolean;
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
    privacy.status === "ready" && privacy.data !== null
      ? privacyPlaneRows(privacy.data, locale, t)
      : [];
  return (
    <section className="owner-page">
      <div className="page-kicker">{t("privacyAccess.kicker")}</div>
      <h2>{t("route.privacyAccess")}</h2>
      <ResourceMessage resources={[access]} t={t} />
      {access.status === "ready" && access.data !== null && (
        <AccessStatusCard access={access.data} locale={locale} t={t} />
      )}
      <ResourceMessage resources={[privacy]} t={t} />
      {privacy.status === "ready" && privacy.data !== null && (
        <div className="management-stack">
          <div className="system-list">
            {planes.map((plane) => (
              <div key={plane.label}>
                <span>{plane.label}</span>
                <strong>{plane.value}</strong>
                {plane.detail !== undefined && <p>{plane.detail}</p>}
              </div>
            ))}
          </div>
          {planes.some((plane) => plane.detail !== undefined) && (
            <p className="muted-copy">{t("privacyEffect.currentProcessDisclosure")}</p>
          )}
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
          {ready && writeControlsAvailable && (
            <div className="action-row">
              {deactivateAvailable && (
                <button
                  type="button"
                  disabled={!actionAuthorityFresh || !privacyAuthorityRevoked(privacy.data)}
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
                  disabled={!actionAuthorityFresh}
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
                </button>
              )}
            </div>
          )}
          <section aria-labelledby="owner-passkeys-heading">
            <h3 id="owner-passkeys-heading">{t("privacyAccess.passkeys")}</h3>
            <ResourceMessage resources={[passkeys]} t={t} />
            {passkeys.status === "ready" && passkeys.data !== null && (
              passkeys.data.passkeys.length === 0 ? (
                <p className="muted-copy">{t("privacyAccess.passkeysEmpty")}</p>
              ) : (
                <div className="management-grid">
                  {passkeys.data.passkeys.map((passkey, index) => (
                    <article className="management-card" key={passkey.credential_id}>
                      <h4>{t("privacyAccess.passkeyIndex", {index: index + 1})}</h4>
                      <dl className="detail-grid">
                        <div>
                          <dt>{t("privacyAccess.passkeyCapability")}</dt>
                          <dd>{passkeyCapabilityLabel(passkey.capability, t)}</dd>
                        </div>
                        <div>
                          <dt>{t("privacyAccess.passkeyIdentifier")}</dt>
                          <dd>{`…${passkey.credential_id.slice(-8)}`}</dd>
                        </div>
                        <div>
                          <dt>{t("common.created")}</dt>
                          <dd>{formatTimestamp(locale, passkey.created_at)}</dd>
                        </div>
                        <div>
                          <dt>{t("privacyAccess.passkeyLastUsed")}</dt>
                          <dd>
                            {passkey.last_used_at === null
                              ? t("privacyAccess.passkeyNeverUsed")
                              : formatTimestamp(locale, passkey.last_used_at)}
                          </dd>
                        </div>
                      </dl>
                    </article>
                  ))}
                </div>
              )
            )}
          </section>
        </div>
      )}
    </section>
  );
}

function asRestorableBackup(backup: BackupSummary): RestorableBackupSummary {
  if (backup.confirmation_label === null) {
    throw new Error("backup confirmation label is unavailable");
  }
  return backup as RestorableBackupSummary;
}

function BackupsView({
  actionAuthorityFresh,
  locale,
  mutationAvailable,
  onRunMutation,
  paging,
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
  paging: BackupPagingView;
  restoreTarget: RestorableBackupSummary | null;
  restoreConfirmation: string;
  onOpenRestore: (backup: RestorableBackupSummary) => void;
  onCloseRestore: () => void;
  onConfirmationChange: (value: string) => void;
  t: Translate;
}) {
  const restoreInputRef = useRef<HTMLInputElement | null>(null);
  const createAvailable = mutationAvailable("/api/v1/backups");
  const verifyAvailable = mutationAvailable("/api/v1/backups/{backup_id}/verify");
  const restoreAvailable = mutationAvailable("/api/v1/backups/{backup_id}/restore");
  const writeControlsAvailable = createAvailable || verifyAvailable || restoreAvailable;

  useEffect(() => {
    if (restoreTarget !== null) {
      restoreInputRef.current?.focus();
    }
  }, [restoreTarget]);

  useEffect(() => {
    if (restoreTarget === null) return undefined;
    const handleEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        onCloseRestore();
      }
    };
    document.addEventListener("keydown", handleEscape, true);
    return () => document.removeEventListener("keydown", handleEscape, true);
  }, [onCloseRestore, restoreTarget]);

  return (
    <section className="owner-page">
      <div className="page-kicker">{t("backups.kicker")}</div>
      <h2>{t("route.backups")}</h2>
      {!writeControlsAvailable && (
        <p className="unavailable-state">{t("shell.writeUnavailable")}</p>
      )}
      {createAvailable && (
        <div className="toolbar-row">
          <button
            type="button"
            disabled={!actionAuthorityFresh}
            onClick={() => {
              void onRunMutation({
                action: t("action.createBackup"),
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
      {paging.pending && paging.page === null && (
        <p className="muted-copy" role="status">{t("common.loadingOwnerApi")}</p>
      )}
      {paging.failed && paging.page === null && (
        <p className="unavailable-state" role="alert">
          {t("common.ownerApiUnavailable")}
        </p>
      )}
      {paging.failed && paging.page !== null && (
        <p className="unavailable-state" role="alert">
          {t("backups.pageLoadFailed")}
        </p>
      )}
      {paging.failed && (
        <div className="toolbar-row">
          <button type="button" disabled={paging.pending} onClick={paging.retry}>
            {t("backups.retry")}
          </button>
        </div>
      )}
      {paging.page !== null && (
        <div className="management-stack">
          {paging.page.items.length === 0 ? (
            <p className="muted-copy">{t("backups.empty")}</p>
          ) : (
            paging.page.items.map((backup) => (
              <article className="management-card" key={backup.backup_handle}>
                <div className="card-head">
                  <div>
                    <p className="eyebrow">{backup.state}</p>
                    <h3>{backup.confirmation_label ?? t("common.unavailable")}</h3>
                  </div>
                  <span className={`state-pill ${backup.integrity_state}`}>
                    {backup.integrity_state}
                  </span>
                </div>
                <dl className="detail-grid">
                  <div>
                    <dt>{t("backups.contentSize")}</dt>
                    <dd>{backup.size_band ?? t("common.unavailable")}</dd>
                  </div>
                  <div>
                    <dt>{t("common.chunks")}</dt>
                    <dd>{backup.chunk_count_band ?? t("common.unavailable")}</dd>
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
                        type="button"
                        disabled={!actionAuthorityFresh}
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
                        {backup.confirmation_label === null
                          ? t("action.verifyBackupRequest")
                          : t("action.verifyBackup", {label: backup.confirmation_label})}
                      </button>
                    )}
                    {restoreAvailable && backup.confirmation_label !== null && (
                      <button
                        type="button"
                        onClick={() => onOpenRestore(asRestorableBackup(backup))}
                      >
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
      <div className="toolbar-row" aria-label={t("backups.pagination")}>
        <button type="button" disabled={!paging.canFirst} onClick={paging.first}>
          {t("backups.first")}
        </button>
        <button type="button" disabled={!paging.canBack} onClick={paging.back}>
          {t("backups.back")}
        </button>
        <button type="button" disabled={!paging.canNext} onClick={paging.next}>
          {t("backups.next")}
        </button>
      </div>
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
          <label htmlFor="restore-confirmation">
            {t("backups.typeLabel", {label: restoreTarget.confirmation_label})}
          </label>
          <input
            id="restore-confirmation"
            ref={restoreInputRef}
            value={restoreConfirmation}
            onChange={(event) => onConfirmationChange(event.currentTarget.value)}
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
                if (
                  restoreTarget.confirmation_label === null ||
                  restoreConfirmation !== restoreTarget.confirmation_label
                ) {
                  return;
                }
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
            >
              {t("action.verifyPasskeyRestore")}
            </button>
            <button type="button" onClick={onCloseRestore}>
              {t("action.close")}
            </button>
          </div>
        </div>
      )}
    </section>
  );
}

function AuditView({
  actionAuthorityFresh,
  locale,
  mutationAvailable,
  onRunMutation,
  resource,
  t,
}: {
  actionAuthorityFresh: boolean;
  locale: Locale;
  mutationAvailable: (path: AdminMutationRequest["path"]) => boolean;
  onRunMutation: RunPreparedMutation;
  resource: ManagementResource<"audit">;
  t: Translate;
}) {
  const verifyAvailable = mutationAvailable("/api/v1/audit/verify");
  return (
    <section className="owner-page">
      <div className="page-kicker">{t("audit.kicker")}</div>
      <h2>{t("route.audit")}</h2>
      {!verifyAvailable && (
        <p className="unavailable-state">{t("shell.writeUnavailable")}</p>
      )}
      {verifyAvailable && (
        <div className="toolbar-row">
          <button
            type="button"
            disabled={!actionAuthorityFresh}
            onClick={() => {
              void onRunMutation({
                action: t("action.verifyAuditChain"),
                method: "POST",
                path: "/api/v1/audit/verify",
                payload: {
                  end_audit_handle: null,
                  start_audit_handle: null,
                },
              });
            }}
          >
            {t("action.verifyChain")}
          </button>
        </div>
      )}
      <ResourceMessage resources={[resource]} t={t} />
      {resource.status === "ready" && resource.data !== null && (
        <div className="management-stack">
          {resource.data.items.length === 0 ? (
            <p className="muted-copy">{t("audit.empty")}</p>
          ) : (
            resource.data.items.map((event) => (
              <article className="management-card" key={event.audit_handle}>
                <div className="card-head">
                  <div>
                    <p className="eyebrow">{event.category}</p>
                    <h3>{event.reason_code}</h3>
                  </div>
                  <span className={`state-pill ${event.integrity_state}`}>
                    {event.integrity_state}
                  </span>
                </div>
                <dl className="detail-grid">
                  <div>
                    <dt>{t("common.outcome")}</dt>
                    <dd>{event.outcome}</dd>
                  </div>
                  <div>
                    <dt>{t("common.occurred")}</dt>
                    <dd>{formatTimestamp(locale, event.occurred_at)}</dd>
                  </div>
                  <div>
                    <dt>{t("common.hash")}</dt>
                    <dd>{event.public_hash_hex.slice(0, 12)}</dd>
                  </div>
                </dl>
              </article>
            ))
          )}
        </div>
      )}
    </section>
  );
}

function PrivacyView({
  active,
  t,
}: {
  active: boolean;
  t: Translate;
}) {
  return (
    <section className="owner-page">
      <div className="page-kicker">{t("privacy.kicker")}</div>
      <h2>{t("route.privacy")}</h2>
      <div className="privacy-panel">
        <h3>{active ? t("privacy.shieldActive") : t("privacy.shieldInactive")}</h3>
        <p>
          {active
            ? t("privacy.activeBody")
            : t("privacy.inactiveBody")}
        </p>
      </div>
    </section>
  );
}

function StepUpDialog({
  canComplete,
  onCancel,
  onComplete,
  onPinChange,
  pending,
  pinValue,
  t,
}: {
  canComplete: boolean;
  onCancel: () => void;
  onComplete: () => void;
  onPinChange: (value: string) => void;
  pending: PendingStepUp;
  pinValue: string;
  t: Translate;
}) {
  const primaryRef = useRef<HTMLButtonElement | null>(null);
  const pinRef = useRef<HTMLInputElement | null>(null);
  const recoveryOnly = pending.required.required_assurance === "recovery_verified";
  const pinRequired = pending.required.required_assurance === "pin_verified";
  const completeDisabled = !canComplete || (pinRequired && pinValue.length < 4);

  useEffect(() => {
    if (pinRequired) {
      pinRef.current?.focus();
      return;
    }
    primaryRef.current?.focus();
  }, [pending, pinRequired]);

  return (
    <div
      aria-describedby="step-up-summary"
      aria-labelledby="step-up-title"
      aria-modal="true"
      className="modal-panel"
      onKeyDownCapture={(event) => handleDialogKeyDown(event, onCancel)}
      onKeyDown={(event) => handleDialogKeyDown(event, onCancel)}
      role="dialog"
    >
      <p className="eyebrow">{pending.action}</p>
      <h3 id="step-up-title">
        {recoveryOnly ? t("stepup.localRecoveryTitle") : t("stepup.preparedAction")}
      </h3>
      <p id="step-up-summary">{pending.required.display_text}</p>
      {recoveryOnly && (
        <p className="unavailable-state">{t("stepup.localRecoveryBody")}</p>
      )}
      <dl className="detail-grid">
        <div>
          <dt>
            {t("stepup.preparedMutation", {
              mutation: pending.required.prepared_mutation_id,
            })}
          </dt>
          <dd className="record-handle">{pending.required.prepared_mutation_id}</dd>
        </div>
        <div>
          <dt>{t("stepup.assurance")}</dt>
          <dd>{pending.required.required_assurance}</dd>
        </div>
      </dl>
      {pinRequired && (
        <label className="pin-step-up" htmlFor="step-up-pin">
          {t("stepup.pinLabel")}
          <input
            autoComplete="one-time-code"
            id="step-up-pin"
            inputMode="numeric"
            ref={pinRef}
            type="password"
            value={pinValue}
            onChange={(event) => onPinChange(event.currentTarget.value)}
          />
        </label>
      )}
      <div className="action-row">
        {!recoveryOnly && (
          <button
            ref={primaryRef}
            type="button"
            disabled={completeDisabled}
            onClick={onComplete}
          >
            {stepUpButtonLabel(pending.required, t)}
          </button>
        )}
        <button ref={recoveryOnly ? primaryRef : undefined} type="button" onClick={onCancel}>
          {t("stepup.cancel")}
        </button>
      </div>
    </div>
  );
}

function stepUpButtonLabel(required: StepUpRequired, t: Translate): string {
  if (required.required_assurance === "passkey_verified") {
    return t("stepup.verifyPasskey");
  }
  if (required.required_assurance === "pin_verified") {
    return t("stepup.verifyPin");
  }
  if (required.required_assurance === "recovery_verified") {
    return t("stepup.verifyRecovery");
  }
  return t("stepup.confirmContinue");
}

function privacyAuthorityRevoked(privacy: ApiPrivacyView): boolean {
  return (
    privacy.local_authority_closed &&
    (privacy.state === "active" || privacy.state === "degraded_local_blocked")
  );
}

function privacyActivationStatusKey(privacy: ApiPrivacyView): MessageKey {
  if (privacy.state === "active" && privacy.missing_acknowledgements.length === 0) {
    return "privacy.activationExact";
  }
  if (privacyAuthorityRevoked(privacy)) {
    return "privacy.activationPartial";
  }
  if (privacy.state === "failed_local_authority") {
    return "privacy.activationFailed";
  }
  return "privacy.activationInactive";
}

function privacyPlaneRows(
  privacy: ApiPrivacyView,
  locale: Locale,
  t: Translate,
): Array<{detail?: string; label: string; value: string}> {
  const privacyWithOptionalEffects = privacy as ApiPrivacyView & {
    privacy_effects?: unknown;
  };
  const effects = isCanonicalPrivacyEffectRegistry(
    privacyWithOptionalEffects.privacy_effects,
  )
    ? privacy.privacy_effects
    : [];
  if (
    privacy.state === "inactive" &&
    Array.isArray(privacyWithOptionalEffects.privacy_effects) &&
    privacyWithOptionalEffects.privacy_effects.length === 0
  ) {
    return [
      {
        label: t("privacyAccess.planeShieldMode"),
        value: privacyStateLabel(privacy.state, t),
      },
      {
        label: t("privacyAccess.planeTimer"),
        value: formatTimestamp(locale, privacy.updated_at),
      },
    ];
  }
  if (effects.length === 0) {
    return [
      {
        label: t("privacyAccess.effectsUnavailable"),
        value: t("privacyAccess.failClosed"),
      },
    ];
  }
  return [
    ...effects.map((effect) => ({
      detail: t(privacyEffectMessageKey(effect)),
      label: privacyEffectLabel(effect.effect_id, t),
      value: privacyEffectStateLabel(effect.state, t),
    })),
    {
      label: t("privacyAccess.planeShieldMode"),
      value: privacyStateLabel(privacy.state, t),
    },
    {
      label: t("privacyAccess.planeTimer"),
      value: formatTimestamp(locale, privacy.updated_at),
    },
  ];
}

function privacyStateLabel(state: ApiPrivacyView["state"], t: Translate): string {
  switch (state) {
    case "active":
      return t("privacyAccess.stateActive");
    case "degraded_local_blocked":
      return t("privacyAccess.stateDegradedLocalBlocked");
    case "failed_local_authority":
      return t("privacyAccess.stateFailedLocalAuthority");
    case "inactive":
      return t("privacyAccess.stateInactive");
  }
}

function privacyEffectLabel(effectId: ApiPrivacyView["privacy_effects"][number]["effect_id"], t: Translate): string {
  switch (effectId) {
    case "p1.conversation_capture":
      return t("privacyEffect.p1");
    case "p2.tuntun_home_dispatch":
      return t("privacyEffect.p2");
    case "p3.camera_outcomes":
      return t("privacyEffect.p3");
    case "p4.room_media_display":
      return t("privacyEffect.p4");
    case "p5.private_ai_desktop_robot":
      return t("privacyEffect.p5");
    case "p6.remote_plugin":
      return t("privacyEffect.p6");
    case "shared_display_projection":
      return t("privacyEffect.sharedDisplayProjection");
  }
}

function privacyEffectStateLabel(effectState: ApiPrivacyView["privacy_effects"][number]["state"], t: Translate): string {
  switch (effectState) {
    case "authority_revoked":
      return t("privacyEffect.stateAuthorityRevoked");
    case "stop_requested":
      return t("privacyEffect.stateStopRequested");
    case "acknowledged":
      return t("privacyEffect.stateAcknowledged");
    case "physically_verified":
      return t("privacyEffect.statePhysicallyVerified");
    case "unverified":
      return t("privacyEffect.stateUnverified");
  }
}

function passkeyCapabilityLabel(
  capability: ManagementViews["passkeys"]["passkeys"][number]["capability"],
  t: Translate,
): string {
  switch (capability) {
    case "adult_self_consent":
      return t("privacyAccess.passkeyAdultSelfConsent");
    case "owner_admin":
      return t("privacyAccess.passkeyOwnerAdmin");
    case "profile_persona":
      return t("privacyAccess.passkeyProfilePersona");
  }
}

function SystemView({connected, t}: {connected: boolean; t: Translate}) {
  return (
    <section className="owner-page">
      <div className="page-kicker">{t("system.kicker")}</div>
      <h2>{t("route.system")}</h2>
      <p className="muted-copy">
        {connected ? t("system.runtimeEvidence") : t("system.notEvidence")}
      </p>
      <div className="system-list">
        <div>
          <span>{t("system.coreMac")}</span>
          <strong>
            {connected ? t("system.localHost") : t("common.notVerified")}
          </strong>
        </div>
        <div>
          <span>{t("system.storage")}</span>
          <strong>
            {connected ? t("system.coreMode") : t("common.notVerified")}
          </strong>
        </div>
        <div>
          <span>{t("system.routerBoundary")}</span>
          <strong>{connected ? t("system.lanOnly") : t("common.notVerified")}</strong>
        </div>
        <div>
          <span>{t("ledger.reachy.label")}</span>
          <strong>
            {connected ? t("system.coreState") : t("common.notVerified")}
          </strong>
        </div>
      </div>
    </section>
  );
}

function ResourceMessage({
  resources,
  t,
}: {
  resources: Array<{data: unknown; status: "loading" | "ready" | "unavailable"}>;
  t: Translate;
}) {
  if (resources.some(({status}) => status === "unavailable")) {
    return (
      <p className="unavailable-state" role="alert">
        {t("common.ownerApiUnavailable")}
      </p>
    );
  }
  if (resources.some(({status}) => status === "loading")) {
    return (
      <p className="muted-copy" role="status">
        {t("common.loadingOwnerApi")}
      </p>
    );
  }
  return null;
}

function formatTimestamp(locale: Locale, value: string): string {
  return formatTimestampForLocale(locale, value);
}

function microsToSgdDollars(value: number): string {
  return Number.isFinite(value) ? String(value / 1_000_000) : "";
}

function privacyEffectsConfirmed(snapshot: OwnerConsoleSnapshot): boolean {
  return (
    snapshot.privacy === "shield_active" &&
    snapshot.microphone === "muted" &&
    snapshot.cloud === "blocked"
  );
}

function isOwnerConsoleSnapshot(value: unknown): value is OwnerConsoleSnapshot {
  if (typeof value !== "object" || value === null) return false;
  const candidate = value as Record<string, unknown>;
  return (
    hasExactOwnerConsoleSnapshotKeys(candidate) &&
    hasValidEvidenceWindow(candidate.observedAt, candidate.validUntil) &&
    (candidate.microphone === "wake_phrase_only" || candidate.microphone === "muted") &&
    (candidate.reachy === "stop_all_ready" || candidate.reachy === "unavailable") &&
    (candidate.cloud === "outbound_only" || candidate.cloud === "blocked") &&
    (candidate.privacy === "basic_guard" || candidate.privacy === "shield_active") &&
    (candidate.timer === "ready" || candidate.timer === "unavailable") &&
    (candidate.system === "lan_only" || candidate.system === "unavailable")
  );
}

function hasExactOwnerConsoleSnapshotKeys(candidate: Record<string, unknown>): boolean {
  const keys = Reflect.ownKeys(candidate);
  return (
    keys.length === ownerConsoleSnapshotKeys.length &&
    keys.every((key) => ownerConsoleSnapshotKeySet.has(key))
  );
}

function hasValidEvidenceWindow(
  observedAt: unknown,
  validUntil: unknown,
): boolean {
  const observedAtMs = parseRfc3339Timestamp(observedAt);
  const validUntilMs = parseRfc3339Timestamp(validUntil);
  if (observedAtMs === null || validUntilMs === null) return false;

  const now = Date.now();
  return (
    validUntilMs > observedAtMs &&
    observedAtMs <= now + maxObservedClockSkewMs &&
    validUntilMs > now
  );
}

function parseRfc3339Timestamp(value: unknown): number | null {
  if (!safeEvidenceText(value)) return null;
  const match = rfc3339TimestampPattern.exec(value);
  if (match === null) return null;

  const [, yearText, monthText, dayText, hourText, minuteText, secondText] =
    match;
  const year = Number(yearText);
  const month = Number(monthText);
  const day = Number(dayText);
  const hour = Number(hourText);
  const minute = Number(minuteText);
  const second = Number(secondText);

  if (month < 1 || month > 12) return null;
  const daysInMonth = new Date(Date.UTC(year, month, 0)).getUTCDate();
  if (day < 1 || day > daysInMonth) return null;
  if (hour > 23 || minute > 59 || second > 59) return null;

  const timestamp = Date.parse(value);
  return Number.isFinite(timestamp) ? timestamp : null;
}

function safeEvidenceText(value: unknown): value is string {
  if (typeof value !== "string" || value.length < 1 || value.length > 128) {
    return false;
  }
  return Array.from(value).every((character) => {
    const codePoint = character.codePointAt(0);
    return codePoint !== undefined && codePoint >= 0x20 && codePoint !== 0x7F;
  });
}
