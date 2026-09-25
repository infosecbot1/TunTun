import {abortableDelay, parseBoundedEventStream} from "./bounded-event-stream";
import {parseCanonicalJson, readBoundedJson} from "./bounded-json";
import {requireConsentListView, type ConsentListView} from "./consent-contract";
import {
  browserLanHttpsTransport,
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
import {requireProfileDeleteResult, requireProfileExportResult} from "./profile-lifecycle-contract";
import {
  createStatusEventAccumulator,
  isStatusEventView,
  type StatusEventView,
} from "./status-events";

const LOGIN_OPTIONS_PATH = "/api/v1/auth/login/passkey/options" as const;
const LOGIN_VERIFY_PATH = "/api/v1/auth/login/passkey/verify" as const;
const REQUEST_TIMEOUT_MS = 10_000;
const AUTHORITY_FRESH_MS = 60_000;

type ApiPayload<Schema> = Schema extends object ? Omit<Schema, "$defs"> : Schema;
type Schema<Name extends keyof components["schemas"]> = ApiPayload<
  components["schemas"][Name]
>;
type JsonGetResponse<Path extends keyof paths> =
  paths[Path] extends {
    get: {
      responses: {
        200: {content: {"application/json": infer Payload}};
      };
    };
  }
    ? Payload
    : never;
type MutationMethodKey = "delete" | "patch" | "post" | "put";
type OperationFor<
  Path extends keyof paths,
  Method extends MutationMethodKey,
> = Method extends keyof paths[Path] ? paths[Path][Method] : never;
type JsonMutationBody<
  Path extends keyof paths,
  Method extends MutationMethodKey,
> = OperationFor<Path, Method> extends {
  requestBody: {content: {"application/json": infer Payload}};
}
  ? Payload
  : never;
type PreparedMutationBody<
  Path extends keyof paths,
  Method extends MutationMethodKey,
> = ApiPayload<JsonMutationBody<Path, Method>> extends infer Body
  ? Body extends object
    ? Omit<Body, "idempotency_key" | "step_up_grant_id">
    : never
  : never;
type PathParameters<
  Path extends keyof paths,
  Method extends MutationMethodKey,
> = OperationFor<Path, Method> extends {parameters: infer Parameters}
  ? Parameters extends {path: infer Params}
    ? Params
    : never
  : never;

export type LoopbackSessionView =
  Schema<"tuntun_core.api.auth_dtos.LoopbackOrLanSessionView">;
export type PasskeyOptionsView =
  Schema<"tuntun_core.api.auth_dtos.PasskeyOptionsView">;
export type StepUpGrantView = Schema<"tuntun_core.api.dtos.StepUpGrantView">;
export type {OwnerDownloadArtifact, StepUpRequired};
export type PrivacyView =
  Schema<"tuntun_core.api.operational_dtos.PrivacyView">;
export type PasskeyListView =
  Schema<"tuntun_core.api.auth_dtos.PasskeyListView">;
export type OwnerConsoleCapabilitiesView =
  Schema<"tuntun_core.api.owner_admin_dtos.OwnerConsoleCapabilitiesView">;
export type OwnerSearchView =
  Schema<"tuntun_core.api.owner_admin_dtos.OwnerSearchView">;
export type SearchStatusView =
  Schema<"tuntun_core.api.search_dtos.SearchStatusV1">;

export const adminReadPaths = {
  access: "/api/v1/access",
  approvals: "/api/v1/approvals",
  audit: "/api/v1/audit",
  backups: "/api/v1/backups",
  budget: "/api/v1/budget",
  memories: "/api/v1/memories",
  offline: "/api/v1/offline",
  overview: "/api/v1/overview",
  passkeys: "/api/v1/credentials/passkeys",
  privacy: "/api/v1/privacy",
  profiles: "/api/v1/profiles",
  providers: "/api/v1/providers",
  reachy: "/api/v1/reachy",
  searchStatus: "/api/v1/search/status",
} as const satisfies Record<string, keyof paths>;

export type AdminReadKey = keyof typeof adminReadPaths;
export type AdminReadViews = {
  [Key in AdminReadKey]: ApiPayload<
    JsonGetResponse<(typeof adminReadPaths)[Key]>
  >;
};
export type ManagementKey = Exclude<AdminReadKey, "overview">;
export type ManagementViews = {
  [Key in ManagementKey]: AdminReadViews[Key];
};

export type FetchLike = (
  input: RequestInfo | URL,
  init?: RequestInit,
) => Promise<Response>;

export type StatusStreamStaleReason = "stale_sequence" | "stream_unavailable";

export type AdminMutationRequest =
  | {
      method: "DELETE";
      path: "/api/v1/profiles/{profile_id}";
      pathParams: PathParameters<"/api/v1/profiles/{profile_id}", "delete">;
      payload: PreparedMutationBody<"/api/v1/profiles/{profile_id}", "delete">;
    }
  | {
      method: "DELETE";
      path: "/api/v1/memories/{memory_id}";
      pathParams: PathParameters<"/api/v1/memories/{memory_id}", "delete">;
      payload: PreparedMutationBody<"/api/v1/memories/{memory_id}", "delete">;
    }
  | {
      method: "PATCH";
      path: "/api/v1/access";
      payload: PreparedMutationBody<"/api/v1/access", "patch">;
      pathParams?: never;
    }
  | {
      method: "PATCH";
      path: "/api/v1/budget";
      payload: PreparedMutationBody<"/api/v1/budget", "patch">;
      pathParams?: never;
    }
  | {
      method: "PATCH";
      path: "/api/v1/providers/{provider}";
      pathParams: PathParameters<"/api/v1/providers/{provider}", "patch">;
      payload: PreparedMutationBody<"/api/v1/providers/{provider}", "patch">;
    }
  | {
      method: "POST";
      path:
        | "/api/v1/approvals/{approval_id}/approve"
        | "/api/v1/approvals/{approval_id}/reject";
      pathParams: PathParameters<
        "/api/v1/approvals/{approval_id}/approve",
        "post"
      >;
      payload: PreparedMutationBody<
        "/api/v1/approvals/{approval_id}/approve",
        "post"
      >;
    }
  | {
      method: "POST";
      path: "/api/v1/profiles/{profile_id}/exports";
      pathParams: PathParameters<
        "/api/v1/profiles/{profile_id}/exports",
        "post"
      >;
      payload: PreparedMutationBody<
        "/api/v1/profiles/{profile_id}/exports",
        "post"
      >;
    }
  | {
      method: "POST";
      path: "/api/v1/identity/enrollments";
      payload: PreparedMutationBody<"/api/v1/identity/enrollments", "post">;
      pathParams?: never;
    }
  | {
      method: "POST";
      path: "/api/v1/memories/{memory_id}/expire";
      pathParams: PathParameters<"/api/v1/memories/{memory_id}/expire", "post">;
      payload: PreparedMutationBody<"/api/v1/memories/{memory_id}/expire", "post">;
    }
  | {
      method: "POST";
      path: "/api/v1/providers/{provider}/review";
      pathParams: PathParameters<"/api/v1/providers/{provider}/review", "post">;
      payload: PreparedMutationBody<"/api/v1/providers/{provider}/review", "post">;
    }
  | {
      method: "POST";
      path: "/api/v1/reachy/gestures/{gesture}/test";
      pathParams: PathParameters<
        "/api/v1/reachy/gestures/{gesture}/test",
        "post"
      >;
      payload: PreparedMutationBody<
        "/api/v1/reachy/gestures/{gesture}/test",
        "post"
      >;
    }
  | {
      method: "POST";
      path: "/api/v1/offline/prompts/test";
      payload: PreparedMutationBody<"/api/v1/offline/prompts/test", "post">;
      pathParams?: never;
    }
  | {
      method: "POST";
      path: "/api/v1/privacy/deactivate";
      payload: PreparedMutationBody<"/api/v1/privacy/deactivate", "post">;
      pathParams?: never;
    }
  | {
      method: "POST";
      path: "/api/v1/audit/verify";
      payload: PreparedMutationBody<"/api/v1/audit/verify", "post">;
      pathParams?: never;
    }
  | {
      method: "POST";
      path: "/api/v1/backups";
      payload: PreparedMutationBody<"/api/v1/backups", "post">;
      pathParams?: never;
    }
  | {
      method: "POST";
      path: "/api/v1/backups/{backup_id}/verify";
      pathParams: PathParameters<"/api/v1/backups/{backup_id}/verify", "post">;
      payload: PreparedMutationBody<"/api/v1/backups/{backup_id}/verify", "post">;
    }
  | {
      method: "POST";
      path: "/api/v1/backups/{backup_id}/restore";
      pathParams: PathParameters<"/api/v1/backups/{backup_id}/restore", "post">;
      payload: PreparedMutationBody<"/api/v1/backups/{backup_id}/restore", "post">;
    };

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
  downloadOneTime: (oneTimeToken: string, options?: {signal?: AbortSignal}) => Promise<OwnerDownloadArtifact>;
  profileConsents: (profileId: string) => Promise<ConsentListView>;
  profilePage: (cursor?: string | null) => Promise<AdminReadViews["profiles"]>;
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
  subscribeSessionChanges: (listener: (revision: number) => void) => () => void;
  subscribeStatusEvents: (
    onEvent: (event: StatusEventView) => void,
    options?: {
      maxReconnects?: number;
      onStale?: (reason: StatusStreamStaleReason) => void;
      signal?: AbortSignal;
    },
  ) => () => void;
};

export type CreateAdminApiClientOptions = {
  baseOrigin?: string;
  fetch?: FetchLike;
  idempotencyKey?: () => string;
  initialSession?: LoopbackSessionView;
  signProof?: (input: LoopbackProofInput) => Promise<string>;
  stepUpPin?: () => Promise<string>;
};

type ProofKeyState = {
  privateKey: CryptoKey;
  publicKey: CryptoKey;
};

export function createAdminApiClient(
  options: CreateAdminApiClientOptions = {},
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
  let loginOwnershipRevision = 0;
  let sessionRevision = 0;
  const intentionallyClearedClients = new Set<TuntunClient>();
  const sessionChangeListeners = new Set<(revision: number) => void>();

  function invalidateLoginOwnership(): number {
    loginOwnershipRevision += 1;
    return loginOwnershipRevision;
  }

  function publishSessionChange(): void {
    sessionRevision += 1;
    for (const listener of sessionChangeListeners) listener(sessionRevision);
  }

  function handleConcreteClientAuthenticationCleared(
    clearedClient: TuntunClient,
  ): void {
    if (client !== clearedClient) return;
    if (!intentionallyClearedClients.has(clearedClient)) {
      invalidateLoginOwnership();
    }
    client = null;
    proofKey = null;
    publishSessionChange();
  }

  function clientFromSession(session: LoopbackSessionView): TuntunClient {
    if (!isOwnerSessionView(session)) {
      throw new TuntunClientProtocolError("owner session is invalid");
    }
    let concreteClient: TuntunClient | null = null;
    const onAuthenticationCleared = () => {
      if (concreteClient !== null) {
        handleConcreteClientAuthenticationCleared(concreteClient);
      }
    };
    if (session.access_mode === "lan_https") {
      const csrfToken = session.csrf_token;
      if (typeof csrfToken !== "string") {
        throw new TuntunClientProtocolError("owner session is invalid");
      }
      concreteClient = new TuntunClient({
        accessMode: "lan_https",
        baseOrigin,
        csrfToken,
        idempotencyKey: options.idempotencyKey,
        onAuthenticationCleared,
        transport:
          options.fetch === undefined
            ? browserLanHttpsTransport(baseOrigin)
            : injectedLoopbackTransport(baseOrigin, fetchImpl),
      });
      return concreteClient;
    }
    const proofNonce = session.proof_nonce;
    const token = session.loopback_token;
    if (typeof proofNonce !== "string" || typeof token !== "string") {
      throw new TuntunClientProtocolError("owner session is invalid");
    }
    concreteClient = new TuntunClient({
      accessMode: "loopback",
      baseOrigin,
      idempotencyKey: options.idempotencyKey,
      onAuthenticationCleared,
      proofNonce,
      signProof: options.signProof ?? defaultSignProof,
      token,
      transport:
        options.fetch === undefined
          ? browserLoopbackTransport(baseOrigin)
          : injectedLoopbackTransport(baseOrigin, fetchImpl),
    });
    return concreteClient;
  }

  function requireClient(): TuntunClient {
    if (client === null) {
      throw new TuntunClientProtocolError("owner session is cleared");
    }
    return client;
  }

  async function defaultSignProof(input: LoopbackProofInput): Promise<string> {
    if (proofKey === null) {
      throw new TuntunClientProtocolError("proof key is not available");
    }
    return createDpopProof(input, proofKey.privateKey);
  }

  async function publicJson(
    path: typeof LOGIN_OPTIONS_PATH | typeof LOGIN_VERIFY_PATH,
    body: Record<string, unknown>,
  ): Promise<unknown> {
    if (fetchImpl === undefined) {
      throw new TuntunClientProtocolError("owner API fetch is unavailable");
    }
    return withDeadline(async (signal) => {
      const response = await fetchImpl(ownerApiUrl(baseOrigin, path), {
        body: JSON.stringify(body),
        cache: "no-store",
        credentials: baseOriginAccessMode === "lan_https" ? "include" : "omit",
        headers: {
          Accept: "application/json",
          "Content-Type": "application/json",
        },
        method: "POST",
        redirect: "error",
        referrerPolicy: "no-referrer",
        signal,
      });
      if (response.status !== 200) {
        throw new TuntunClientProtocolError("owner API request failed");
      }
      requireResponseMedia(response, "application/json");
      return readBoundedJson(response, 262_144, signal);
    });
  }

  async function readBackupPage(
    cursor?: string | null,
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
        invalidateLoginOwnership();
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

  async function readProfilePage(cursor?: string | null): Promise<AdminReadViews["profiles"]> {
    const requestClient = requireClient();
    let value: unknown;
    try {
      value = await requestClient.read("/api/v1/profiles",
        cursor === undefined || cursor === null ? undefined : {query: {cursor}});
    } catch (error) {
      if (client === requestClient && !requestClient.isAuthenticated()) {
        invalidateLoginOwnership();
        client = null;
        proofKey = null;
        publishSessionChange();
      }
      throw error;
    }
    if (client !== requestClient || !requestClient.isAuthenticated()) {
      throw new TuntunClientProtocolError("owner session changed during profile request");
    }
    return validateAdminRead("profiles", value);
  }

  async function readProfileConsents(profileId: string): Promise<ConsentListView> {
    if (!canonicalUuidPattern.test(profileId)) {
      throw new TuntunClientProtocolError("profile id is invalid");
    }
    const requestClient = requireClient();
    const requestSessionRevision = sessionRevision;
    let value: unknown;
    try {
      value = await requestClient.read("/api/v1/profiles/{profile_id}/consents", {
        path: {profile_id: profileId},
      });
    } catch (error) {
      if (client !== requestClient || sessionRevision !== requestSessionRevision) {
        throw new TuntunClientProtocolError(
          "owner session changed during consent request",
        );
      }
      if (!requestClient.isAuthenticated()) {
        invalidateLoginOwnership();
        client = null;
        proofKey = null;
        publishSessionChange();
      }
      throw error;
    }
    if (
      client !== requestClient ||
      sessionRevision !== requestSessionRevision ||
      !requestClient.isAuthenticated()
    ) {
      throw new TuntunClientProtocolError(
        "owner session changed during consent request",
      );
    }
    return requireConsentListView(value, profileId);
  }

  return {
    profileConsents: readProfileConsents,
    profilePage: readProfilePage,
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
    backupPage(cursor) {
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
      invalidateLoginOwnership();
      const concreteClient = client;
      const sessionChanged = client !== null || proofKey !== null;
      if (concreteClient !== null) {
        intentionallyClearedClients.add(concreteClient);
        try {
          concreteClient.clear();
        } finally {
          intentionallyClearedClients.delete(concreteClient);
        }
      }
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
          "POST",
          "/api/v1/auth/step-up/confirmation",
          {
            body: {
              idempotency_key: required.idempotency_key,
              prepared_mutation_id: required.prepared_mutation_id,
              response: "confirm",
            },
          },
        );
        return requireStepUpGrant(grant).step_up_grant_id;
      }
      if (required.required_assurance === "pin_verified") {
        const pin = requireStepUpPin(
          response.pin ?? (options.stepUpPin === undefined ? undefined : await options.stepUpPin()),
        );
        const grant = await authenticated.request(
          "POST",
          "/api/v1/auth/step-up/pin",
          {
            body: {
              idempotency_key: required.idempotency_key,
              pin,
              prepared_mutation_id: required.prepared_mutation_id,
            },
          },
        );
        return requireStepUpGrant(grant).step_up_grant_id;
      }
      if (required.required_assurance === "passkey_verified") {
        const optionsView = await authenticated.request(
          "POST",
          "/api/v1/auth/step-up/passkey/options",
          {
            body: {
              idempotency_key: required.idempotency_key,
              prepared_mutation_id: required.prepared_mutation_id,
            },
          },
        );
        if (!isPasskeyOptionsView(optionsView)) {
          throw new TuntunClientProtocolError("passkey options are invalid");
        }
        const credential = await globalThis.navigator.credentials.get({
          publicKey: decodePasskeyRequestOptions(
            optionsView.public_key_options_json_b64,
          ),
        });
        const grant = await authenticated.request(
          "POST",
          "/api/v1/auth/step-up/passkey/verify",
          {
            body: {
              assertion: encodeAssertion(credential),
              idempotency_key: required.idempotency_key,
              prepared_mutation_id: required.prepared_mutation_id,
            },
          },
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
    downloadOneTime(oneTimeToken, options) {
      return requireClient().downloadArtifact("/api/v1/downloads/{one_time_token}", {
        path: {one_time_token: oneTimeToken},
      }, options);
    },
    isAuthenticated() {
      return client?.isAuthenticated() ?? false;
    },
    async loginWithPasskey() {
      const ownership = invalidateLoginOwnership();
      const ownsLogin = () => loginOwnershipRevision === ownership;
      try {
        const nextProofKey = await createProofKey();
        if (!ownsLogin()) return;
        const optionsView = await publicJson(LOGIN_OPTIONS_PATH, {});
        if (!ownsLogin()) return;
        if (!isPasskeyOptionsView(optionsView)) {
          throw new TuntunClientProtocolError("passkey options are invalid");
        }
        const credential = await globalThis.navigator.credentials.get({
          publicKey: decodePasskeyRequestOptions(
            optionsView.public_key_options_json_b64,
          ),
        });
        if (!ownsLogin()) return;
        const proofPublicKey = await exportProofPublicKey(nextProofKey.publicKey);
        if (!ownsLogin()) return;
        const verified = await publicJson(LOGIN_VERIFY_PATH, {
          assertion: encodeAssertion(credential),
          proof_public_key_p256_jwk_b64: proofPublicKey,
        });
        if (!ownsLogin()) return;
        if (!isOwnerSessionView(verified)) {
          throw new TuntunClientProtocolError("owner session is invalid");
        }
        const nextClient = clientFromSession(verified);
        if (!ownsLogin()) {
          nextClient.clear();
          return;
        }
        proofKey = nextProofKey;
        client = nextClient;
        publishSessionChange();
      } catch (error) {
        if (!ownsLogin()) return;
        throw error;
      }
    },
    async logout() {
      invalidateLoginOwnership();
      const concreteClient = client;
      const sessionChanged = client !== null || proofKey !== null;
      if (concreteClient !== null) {
        intentionallyClearedClients.add(concreteClient);
      }
      try {
        await concreteClient?.logout();
      } finally {
        try {
          concreteClient?.clear();
        } finally {
          if (concreteClient !== null) {
            intentionallyClearedClients.delete(concreteClient);
          }
        }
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
      if (key === "profiles") {
        return readProfilePage() as Promise<AdminReadViews[typeof key]>;
      }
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
        throw new TuntunClientProtocolError("search response is invalid");
      }
      return result;
    },
    sessionRevision() {
      return sessionRevision;
    },
    subscribeSessionChanges(listener) {
      sessionChangeListeners.add(listener);
      return () => sessionChangeListeners.delete(listener);
    },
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

      void (async () => {
        let reconnects = 0;
        let delayMs = 500;
        while (!controller.signal.aborted && reconnects <= maxReconnects) {
          try {
            const response = await requireClient().raw(
              "GET",
              "/api/v1/status/events",
              lastEventId === null ? undefined : {lastEventId},
            );
            if (response.body === null) {
              throw new TuntunClientProtocolError("status stream body is absent");
            }
            await parseBoundedEventStream(response.body, {
              maxEventBytes: 16_384,
              onMessage(data, eventId) {
                const parsed = parseCanonicalJson(data, {
                  maxBytes: 16_384,
                  maxContainers: 64,
                  maxDepth: 8,
                  maxStructureTokens: 256,
                });
                if (!isStatusEventView(parsed)) {
                  throw new TuntunClientProtocolError(
                    "status event response is invalid",
                  );
                }
                if (eventId !== null) {
                  if (eventId !== parsed.event_id) {
                    throw new TuntunClientProtocolError(
                      "status event id does not match event payload",
                    );
                  }
                  if (seenEventIdSet.has(eventId)) {
                    return;
                  }
                }
                if (!accumulator.accept(parsed)) {
                  optionsForStream.onStale?.("stale_sequence");
                  controller.abort();
                  return;
                }
                lastEventId = eventId ?? parsed.event_id;
                rememberSeenEventId(seenEventIds, seenEventIdSet, lastEventId);
                onEvent(parsed);
              },
              signal: controller.signal,
            });
            reconnects += 1;
          } catch {
            if (controller.signal.aborted) return;
            reconnects += 1;
            if (reconnects > maxReconnects) {
              optionsForStream.onStale?.("stream_unavailable");
              controller.abort();
              return;
            }
          }
          await abortableDelay(delayMs, controller.signal);
          delayMs = Math.min(delayMs * 2, 5_000);
        }
      })().finally(() => {
        outerSignal?.removeEventListener("abort", stop);
      });

      return stop;
    },
  };
}

async function readAdminView<Key extends AdminReadKey>(
  client: TuntunClient,
  key: Key,
): Promise<AdminReadViews[Key]> {
  let value: unknown;
  switch (key) {
    case "access":
      value = await client.read("/api/v1/access");
      break;
    case "approvals":
      value = await client.read("/api/v1/approvals");
      break;
    case "audit":
      value = await client.read("/api/v1/audit");
      break;
    case "backups":
      value = await client.read("/api/v1/backups");
      break;
    case "budget":
      value = await client.read("/api/v1/budget");
      break;
    case "memories":
      value = await client.read("/api/v1/memories");
      break;
    case "offline":
      value = await client.read("/api/v1/offline");
      break;
    case "overview":
      value = await client.read("/api/v1/overview");
      break;
    case "passkeys":
      value = await client.read("/api/v1/credentials/passkeys");
      break;
    case "privacy":
      value = await client.read("/api/v1/privacy");
      break;
    case "profiles":
      value = await client.read("/api/v1/profiles");
      break;
    case "providers":
      value = await client.read("/api/v1/providers");
      break;
    case "reachy":
      value = await client.read("/api/v1/reachy");
      break;
    case "searchStatus":
      value = await client.read("/api/v1/search/status");
      break;
  }
  return validateAdminRead(key, value);
}

function runC15Mutation<Result>(
  client: TuntunClient,
  request: AdminMutationRequest,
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
      ).then(requireProfileDeleteResult) as Promise<Result>;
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
      return client.mutate(
        "PATCH",
        "/api/v1/access",
        {body: request.payload},
        stepUp,
      ) as Promise<Result>;
    case "/api/v1/budget":
      requireMethod(request.method, "PATCH");
      return client.mutate(
        "PATCH",
        "/api/v1/budget",
        {body: request.payload},
        stepUp,
      ) as Promise<Result>;
    case "/api/v1/providers/{provider}":
      requireMethod(request.method, "PATCH");
      return client.mutate(
        "PATCH",
        "/api/v1/providers/{provider}",
        {body: request.payload, path: request.pathParams},
        stepUp,
      ) as Promise<Result>;
    case "/api/v1/approvals/{approval_id}/approve":
      requireMethod(request.method, "POST");
      return client.mutate(
        "POST",
        "/api/v1/approvals/{approval_id}/approve",
        {body: request.payload, path: request.pathParams},
        stepUp,
      ) as Promise<Result>;
    case "/api/v1/approvals/{approval_id}/reject":
      requireMethod(request.method, "POST");
      return client.mutate(
        "POST",
        "/api/v1/approvals/{approval_id}/reject",
        {body: request.payload, path: request.pathParams},
        stepUp,
      ) as Promise<Result>;
    case "/api/v1/identity/enrollments":
      requireMethod(request.method, "POST");
      return client.mutate(
        "POST",
        "/api/v1/identity/enrollments",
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
      ).then(requireProfileExportResult) as Promise<Result>;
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
      return client.mutate(
        "POST",
        "/api/v1/providers/{provider}/review",
        {body: request.payload, path: request.pathParams},
        stepUp,
      ) as Promise<Result>;
    case "/api/v1/reachy/gestures/{gesture}/test":
      requireMethod(request.method, "POST");
      return client.mutate(
        "POST",
        "/api/v1/reachy/gestures/{gesture}/test",
        {body: request.payload, path: request.pathParams},
        stepUp,
      ) as Promise<Result>;
    case "/api/v1/offline/prompts/test":
      requireMethod(request.method, "POST");
      return client.mutate(
        "POST",
        "/api/v1/offline/prompts/test",
        {body: request.payload},
        stepUp,
      ) as Promise<Result>;
    case "/api/v1/privacy/deactivate":
      requireMethod(request.method, "POST");
      return client.mutate(
        "POST",
        "/api/v1/privacy/deactivate",
        {body: request.payload},
        stepUp,
      ) as Promise<Result>;
    case "/api/v1/audit/verify":
      requireMethod(request.method, "POST");
      return client.mutate(
        "POST",
        "/api/v1/audit/verify",
        {body: request.payload},
        stepUp,
      ) as Promise<Result>;
    case "/api/v1/backups":
      requireMethod(request.method, "POST");
      return client.mutate(
        "POST",
        "/api/v1/backups",
        {body: request.payload},
        stepUp,
      ) as Promise<Result>;
    case "/api/v1/backups/{backup_id}/verify":
      requireMethod(request.method, "POST");
      return client.mutate(
        "POST",
        "/api/v1/backups/{backup_id}/verify",
        {body: request.payload, path: request.pathParams},
        stepUp,
      ) as Promise<Result>;
    case "/api/v1/backups/{backup_id}/restore":
      requireMethod(request.method, "POST");
      return client.mutate(
        "POST",
        "/api/v1/backups/{backup_id}/restore",
        {body: request.payload, path: request.pathParams},
        stepUp,
      ) as Promise<Result>;
  }
  throw new TuntunClientProtocolError("owner UI mutation route is not registered");
}

function requireMethod(actual: string, expected: string): void {
  if (actual !== expected) {
    throw new TuntunClientProtocolError("owner UI mutation method mismatch");
  }
}

function requireStepUpGrant(value: unknown): StepUpGrantView {
  if (!isStepUpGrantView(value)) {
    throw new TuntunClientProtocolError("step-up grant is invalid");
  }
  return value;
}

function requireStepUpPin(value: unknown): string {
  if (
    typeof value !== "string" ||
    value.length < 4 ||
    value.length > 128 ||
    hasControlCharacter(value)
  ) {
    throw new TuntunClientProtocolError("step-up PIN is invalid");
  }
  return value;
}

function hasControlCharacter(value: string): boolean {
  return Array.from(value).some((character) => {
    const codePoint = character.codePointAt(0);
    return codePoint !== undefined && (codePoint <= 0x1f || codePoint === 0x7f);
  });
}

async function withDeadline<T>(
  operation: (signal: AbortSignal) => Promise<T>,
): Promise<T> {
  const controller = new AbortController();
  const timeout = setTimeout(() => {
    controller.abort(new TuntunClientProtocolError("request timed out"));
  }, REQUEST_TIMEOUT_MS);
  try {
    return await operation(controller.signal);
  } finally {
    clearTimeout(timeout);
  }
}

function currentLoopbackOrigin(): string {
  const origin = globalThis.location?.origin;
  if (typeof origin !== "string") {
    throw new TuntunClientProtocolError("loopback origin is unavailable");
  }
  return origin;
}

function ownerApiUrl(baseOrigin: string, path: string): string {
  const url = new URL(path, baseOrigin);
  if (
    url.origin !== baseOrigin ||
    url.username !== "" ||
    url.password !== "" ||
    url.hash !== "" ||
    (url.pathname !== "/api/v1" && !url.pathname.startsWith("/api/v1/"))
  ) {
    throw new TuntunClientProtocolError("owner API path is invalid");
  }
  return url.toString();
}

function injectedLoopbackTransport(
  baseOrigin: string,
  fetchImpl: FetchLike | undefined,
): (request: LoopbackTransportRequest) => Promise<Response> {
  if (fetchImpl === undefined) {
    throw new TuntunClientProtocolError("owner API fetch is unavailable");
  }
  return (request) =>
    fetchImpl(ownerApiUrl(baseOrigin, request.url), {
      body:
        request.body.byteLength === 0
          ? undefined
          : Uint8Array.from(request.body).buffer,
      cache: request.cache,
      credentials: request.credentials,
      headers: request.headers,
      method: request.method,
      redirect: request.redirect,
      referrerPolicy: request.referrerPolicy,
      signal: request.signal,
    });
}

function normalizeReconnects(value: number | undefined): number {
  if (value === undefined) return 3;
  if (!Number.isSafeInteger(value) || value < 0 || value > 5) {
    throw new TuntunClientProtocolError("status reconnect limit is invalid");
  }
  return value;
}

function rememberSeenEventId(
  ids: string[],
  idSet: Set<string>,
  eventId: string,
): void {
  idSet.add(eventId);
  ids.push(eventId);
  while (ids.length > 128) {
    const removed = ids.shift();
    if (removed !== undefined) idSet.delete(removed);
  }
}

function requireResponseMedia(response: Response, expected: string): void {
  const contentType = response.headers.get("Content-Type");
  if (contentType === null || contentType.split(";", 1)[0].trim() !== expected) {
    throw new TuntunClientProtocolError("response media does not match generated contract");
  }
}

async function createProofKey(): Promise<ProofKeyState> {
  const pair = await globalThis.crypto.subtle.generateKey(
    {name: "ECDSA", namedCurve: "P-256"},
    false,
    ["sign", "verify"],
  );
  return {
    privateKey: pair.privateKey,
    publicKey: pair.publicKey,
  };
}

async function exportProofPublicKey(publicKey: CryptoKey): Promise<string> {
  const jwk = await globalThis.crypto.subtle.exportKey("jwk", publicKey);
  if (
    jwk.crv !== "P-256" ||
    jwk.kty !== "EC" ||
    typeof jwk.x !== "string" ||
    typeof jwk.y !== "string"
  ) {
    throw new TuntunClientProtocolError("proof public key is invalid");
  }
  const publicJwk = {crv: jwk.crv, kty: jwk.kty, x: jwk.x, y: jwk.y};
  return bytesToBase64(new TextEncoder().encode(JSON.stringify(publicJwk)));
}

async function createDpopProof(
  input: LoopbackProofInput,
  privateKey: CryptoKey,
): Promise<string> {
  const tokenHash = await globalThis.crypto.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(input.token),
  );
  const bodyBytes = new ArrayBuffer(input.body.byteLength);
  new Uint8Array(bodyBytes).set(input.body);
  const bodyHash = await globalThis.crypto.subtle.digest("SHA-256", bodyBytes);
  // Fixed ASCII fields in canonical key order match the server's v1 payload.
  const payload = new TextEncoder().encode(
    JSON.stringify({
      ath: bytesToBase64Url(new Uint8Array(tokenHash)),
      body_sha256: bytesToBase64Url(new Uint8Array(bodyHash)),
      htm: input.method,
      htu: input.url,
      iat: Math.floor(Date.now() / 1000),
      jti: globalThis.crypto.randomUUID(),
      nonce: input.proofNonce,
      v: 1,
    }),
  );
  const signature = await globalThis.crypto.subtle.sign(
    {hash: "SHA-256", name: "ECDSA"},
    privateKey,
    payload,
  );
  return `tuntun-dpop-v1.${bytesToBase64Url(payload)}.${bytesToBase64Url(new Uint8Array(signature))}`;
}

function decodePasskeyRequestOptions(encoded: string): PublicKeyCredentialRequestOptions {
  const parsed = JSON.parse(
    new TextDecoder().decode(base64UrlToBytes(encoded)),
  ) as Record<string, unknown>;
  return {
    ...parsed,
    allowCredentials: Array.isArray(parsed.allowCredentials)
      ? parsed.allowCredentials.map((credential) => {
          if (!isRecord(credential) || typeof credential.id !== "string") {
            throw new TuntunClientProtocolError("passkey descriptor is invalid");
          }
          return {...credential, id: base64UrlToBytes(credential.id)};
        })
      : undefined,
    challenge:
      typeof parsed.challenge === "string"
        ? base64UrlToBytes(parsed.challenge)
        : new Uint8Array(),
  } as PublicKeyCredentialRequestOptions;
}

function encodeAssertion(
  credential: Credential | null,
): Schema<"tuntun_core.api.auth_dtos.PasskeyAssertionApi"> {
  if (
    !isRecord(credential) ||
    credential.type !== "public-key" ||
    !("rawId" in credential) ||
    !isRecord(credential.response)
  ) {
    throw new TuntunClientProtocolError("passkey assertion response is invalid");
  }
  const response = credential.response;
  return {
    authenticator_data_b64: bufferSourceToBase64(response.authenticatorData),
    client_data_json_b64: bufferSourceToBase64(response.clientDataJSON),
    credential_id_b64: bufferSourceToBase64(credential.rawId),
    signature_b64: bufferSourceToBase64(response.signature),
    user_handle_b64:
      response.userHandle === null || response.userHandle === undefined
        ? null
        : bufferSourceToBase64(response.userHandle),
  };
}

function bufferSourceToBase64(value: unknown): string {
  if (value instanceof ArrayBuffer) return bytesToBase64(new Uint8Array(value));
  if (ArrayBuffer.isView(value)) {
    return bytesToBase64(
      new Uint8Array(value.buffer, value.byteOffset, value.byteLength),
    );
  }
  throw new TuntunClientProtocolError("passkey binary field is invalid");
}

function bytesToBase64(bytes: Uint8Array): string {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary);
}

function bytesToBase64Url(bytes: Uint8Array): string {
  return bytesToBase64(bytes).replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/u, "");
}

function base64UrlToBytes(value: string): Uint8Array {
  const padded = value.replaceAll("-", "+").replaceAll("_", "/").padEnd(
    Math.ceil(value.length / 4) * 4,
    "=",
  );
  const binary = atob(padded);
  return Uint8Array.from(binary, (character) => character.charCodeAt(0));
}

const canonicalPrivacyEffectIds = [
  "p1.conversation_capture",
  "p2.tuntun_home_dispatch",
  "p3.camera_outcomes",
  "p4.room_media_display",
  "p5.private_ai_desktop_robot",
  "p6.remote_plugin",
  "shared_display_projection",
] as const;
const privacyEffectIds = new Set<string>(canonicalPrivacyEffectIds);
const canonicalPrivacyAcknowledgements = [
  "reachy",
  "stt",
  "llm",
  "tts",
  "outputs",
  "graph",
  "ephemeral",
  "identity_buffers",
  "admin_cache",
] as const;
const privacyEffectStates = new Set([
  "acknowledged",
  "authority_revoked",
  "physically_verified",
  "stop_requested",
  "unverified",
]);
const privacyStates = new Set([
  "active",
  "degraded_local_blocked",
  "failed_local_authority",
  "inactive",
]);
const ownerCredentialCapabilities = new Set([
  "adult_self_consent",
  "owner_admin",
  "profile_persona",
]);
const canonicalUuidPattern =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/u;
const approvalHandlePattern = /^appr_[A-Za-z0-9_-]{11,123}$/u;
const approvalCursorPattern = /^[A-Za-z0-9_-]{16,512}$/u;
const consentHealthStates = new Set(["ok", "needs_attention", "unavailable"]);
const approvalKinds = new Set([
  "budget",
  "identity_enrollment",
  "memory",
  "provider",
  "sensitive_change",
]);
const approvalStates = new Set(["approved", "closed", "expired", "pending", "rejected"]);
const approvalRisks = new Set(["critical", "high", "low", "medium", "unavailable"]);
const approvalSensitivityBands = new Set([
  "high",
  "low",
  "moderate",
  "restricted",
  "unavailable",
]);
const storageImpactBands = new Set(["high", "low", "moderate", "none", "unavailable"]);
const countImpactBands = new Set(["few", "many", "none", "single", "unavailable"]);
const memoryStorageImpactBands = new Set([
  "high",
  "low",
  "moderate",
  "none",
  "unavailable",
]);
const memoryCountImpactBands = new Set([
  "few",
  "many",
  "none",
  "single",
  "unavailable",
]);
const auditCategories = new Set([
  "access",
  "auth",
  "backup",
  "budget",
  "consent",
  "download",
  "memory",
  "privacy",
  "profile",
  "provider",
  "system",
]);
const auditOutcomes = new Set([
  "allowed",
  "blocked",
  "denied",
  "executed",
  "failed",
  "redacted",
]);
const auditIntegrityStates = new Set([
  "gap",
  "tampered",
  "unavailable",
  "verified",
]);
const backupLifecycleStates = new Set([
  "available",
  "creating",
  "expired",
  "failed",
  "restore_pending",
  "restore_running",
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
const backupSummaryCountBands = new Set(["few", "many", "none", "single"]);
const backupSummarySizeBands = new Set(["empty", "large", "medium", "small"]);
const backupConfirmationLabelPattern =
  /^(?:backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}|post-deletion-[0-9a-f]{12}-[0-9a-f]{12})$/u;
const backupHandlePattern = /^backh_v1_[A-Za-z0-9_]+$/u;
const lifecycleCursorPattern = /^curh_v1_[A-Za-z0-9_]+$/u;
const integrityHashPattern = /^[0-9a-f]{64}$/u;
const profileClasses = new Set(["adult", "guest", "k2", "n1", "owner"]);
const providerNames = new Set(["openai", "qwen"]);
const providerReadAvailabilities = new Set([
  "blocked",
  "disabled",
  "ready",
  "unavailable",
]);
const providerReviewStates = new Set([
  "current",
  "drifted",
  "invalid",
  "missing",
  "not_covered",
  "not_yet_valid",
  "stale",
  "unavailable",
]);
const providerPriceStates = new Set([
  "ambiguous",
  "current",
  "invalid",
  "missing",
  "not_yet_valid",
  "stale",
]);
const providerFxStates = new Set(["current", "invalid", "missing", "not_yet_valid", "stale"]);
const providerActivationStates = new Set(["current", "missing", "not_required", "unavailable"]);
const providerRouteAvailabilities = new Set(["blocked", "ready", "unavailable"]);
const providerAccountingStates = new Set(["recorded", "unknown", "unavailable"]);
const providerBudgetStates = new Set(["hard_stopped", "ok", "soft_warning", "unavailable"]);
const providerFreezeStates = new Set(["invalid", "none", "present", "unavailable"]);
const providerFreezeReasons = new Set([
  "budget_total_invalid_unknown_overage",
  "budget_total_missing_unknown_overage",
  "deployment_lifecycle",
  "estimate_overrun",
  "hard_cap_actual_exceeded",
  "privacy_shield",
  "provider_usage_missing_unknown_overage",
  "provider_usage_out_of_range_unknown_overage",
  "provider_usage_partial_unknown_overage",
]);
const unknownOverageFreezeReasons = new Set([
  "budget_total_invalid_unknown_overage",
  "budget_total_missing_unknown_overage",
  "provider_usage_missing_unknown_overage",
  "provider_usage_out_of_range_unknown_overage",
  "provider_usage_partial_unknown_overage",
]);
const digestPattern = /^[0-9a-f]{64}$/u;
const modelSlugPattern = /^[A-Za-z0-9_.:-]{1,128}$/u;
const providerPurposes = new Set([
  "cloud_reasoning",
  "cloud_stt",
  "cloud_tts",
]);
const providerCategories = new Set(["llm", "stt", "tts"]);
const memoryKinds = new Set([
  "episodic",
  "policy",
  "preference",
  "procedural",
  "relational",
  "semantic",
  "working",
]);
const memoryStates = new Set([
  "active",
  "expired",
  "pending_delete",
  "suspended",
]);
const memorySensitivityBands = new Set(["high", "low", "personal"]);
const memoryConsentStates = new Set([
  "blocked",
  "current",
  "review_due",
  "stale",
  "unavailable",
]);
const ownerSearchResultKinds = new Set(["device", "owner_record", "route"]);
const searchCitationStates = new Set([
  "not_started",
  "partial",
  "rejected",
  "validated",
]);
const searchCloudStates = new Set(["OFFLINE_ONLY", "ONLINE_ALLOWED"]);
const searchHealthStates = new Set(["disabled", "healthy", "unavailable"]);
const searchWebModes = new Set([
  "controlled",
  "experimental_multi_pass",
  "no_web",
]);
const searchReasonCodePattern = /^[a-z0-9][a-z0-9._-]{0,127}$/u;
const awareRfc3339TimestampPattern =
  /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.(\d+))?(Z|[+-]\d{2}:\d{2})$/u;
const ownerConsoleRouteIds = new Set([
  "ai-budget",
  "approvals",
  "audit",
  "backups",
  "family",
  "home",
  "memory",
  "people-identity",
  "privacy",
  "privacy-access",
  "reachy-offline",
  "system",
]);

function validateAdminRead<Key extends AdminReadKey>(
  key: Key,
  value: unknown,
): AdminReadViews[Key] {
  if (!isValidAdminRead(key, value)) {
    throw new TuntunClientProtocolError(`${key} response is invalid`);
  }
  return value as AdminReadViews[Key];
}

function isValidAdminRead(key: AdminReadKey, value: unknown): boolean {
  if (!isRecord(value)) return false;
  switch (key) {
    case "access":
      return isOwnerAccessStatusView(value);
    case "approvals":
      return isApprovalListView(value);
    case "audit":
      return isPagedItemsView(value, isAuditEventSummaryView);
    case "backups":
      return (
        hasExactKeys(value, ["items", "next_cursor"]) &&
        (value.next_cursor === null ||
          (typeof value.next_cursor === "string" &&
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
        (value.next_cursor === null || (typeof value.next_cursor === "string" &&
          /^[A-Za-z0-9_-]{16,512}$/u.test(value.next_cursor))) &&
        isArrayOf(value.profiles, isProfileSummaryView)
      );
    case "budget":
      return isOwnerBudgetView(value);
    case "offline":
      return isOwnerOfflineStatusView(value);
    case "overview":
      return (
        hasExactKeys(value, [
          "active_profile_count",
          "consent_health",
          "generated_at",
          "pending_operation_count",
          "profile_count",
        ]) &&
        isBoundedSafeInteger(value.active_profile_count, 0, 16) &&
        isBoundedSafeInteger(value.profile_count, 0, 16) &&
        Number(value.active_profile_count) <= Number(value.profile_count) &&
        isBoundedSafeInteger(value.pending_operation_count, 0, 128) &&
        ["ok", "needs_attention", "unavailable"].includes(
          value.consent_health as string,
        ) &&
        isAwareRfc3339Timestamp(value.generated_at)
      );
    case "passkeys":
      return (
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
      return isOwnerReachyStatusView(value);
    case "searchStatus":
      return isSearchStatusView(value);
  }
}

const offlineInitializationStates = [
  "not_configured", "unverified", "checking", "ready", "unavailable", "stale", "stopped",
];
const offlinePromptRegistry = ([
  ["guest_cloud_stt", "STT"],
  ["guest_cloud_reasoning", "reasoning"],
  ["guest_cloud_tts", "TTS"],
] as const).flatMap(([prompt_id, label]) => ([
  ["en", ""], ["hi", " Hindi"], ["hinglish", " Hinglish"],
] as const).map(([language, languageLabel]) => ({
  prompt_id, language, catalog_version: "guest-1",
  display_text: `Cloud ${label}${languageLabel} consent prompt.`,
})));

function isOwnerOfflineStatusView(value: Record<string, unknown>): boolean {
  if (!hasExactKeys(value, [
    "state", "initialization_state", "offline_asr_available", "privacy_closed",
    "asr_observed_at", "observed_at", "prompt_catalog_version", "prompt_tests",
  ]) || typeof value.initialization_state !== "string" ||
    !offlineInitializationStates.includes(value.initialization_state) ||
    typeof value.offline_asr_available !== "boolean" ||
    !(value.privacy_closed === null || typeof value.privacy_closed === "boolean") ||
    !isUtcRfc3339Timestamp(value.asr_observed_at) ||
    !isUtcRfc3339Timestamp(value.observed_at) ||
    compareAwareRfc3339Timestamps(value.asr_observed_at, value.observed_at) > 0 ||
    value.prompt_catalog_version !== "guest-1" ||
    !Array.isArray(value.prompt_tests) || value.prompt_tests.length !== offlinePromptRegistry.length ||
    !value.prompt_tests.every((item: unknown, index: number) => {
      const expected = offlinePromptRegistry[index];
      return expected !== undefined && isRecord(item) &&
        hasExactKeys(item, ["prompt_id", "language", "catalog_version", "display_text"]) &&
        item.prompt_id === expected.prompt_id && item.language === expected.language &&
        item.catalog_version === expected.catalog_version && item.display_text === expected.display_text;
    })) return false;
  const available = value.initialization_state === "ready" && value.privacy_closed !== null;
  const expected = available ? (value.privacy_closed ? "privacy_blocked" : "ready") : "unavailable";
  return value.offline_asr_available === available && value.state === expected;
}

function isOwnerAccessStatusView(value: Record<string, unknown>): boolean {
  return hasExactKeys(value, ["access_mode", "lan_https", "observed_at"]) &&
    value.access_mode === "loopback" &&
    value.lan_https === null &&
    isUtcRfc3339Timestamp(value.observed_at);
}

function isOwnerReachyStatusView(value: Record<string, unknown>): boolean {
  if (!hasExactKeys(value, [
    "authenticated_session_available",
    "gesture_tests",
    "observed_at",
    "privacy_closed",
    "state",
    "transport_configured",
    "transport_ready",
  ]) || typeof value.transport_configured !== "boolean" ||
    !(value.transport_ready === null || typeof value.transport_ready === "boolean") ||
    !(value.authenticated_session_available === null ||
      typeof value.authenticated_session_available === "boolean") ||
    !(value.privacy_closed === null || typeof value.privacy_closed === "boolean") ||
    !isExactReachyGestureRegistry(value.gesture_tests) ||
    !isUtcRfc3339Timestamp(value.observed_at)) {
    return false;
  }

  let expected: string;
  if (!value.transport_configured) {
    expected = "not_configured";
    if (value.transport_ready !== null ||
      value.authenticated_session_available !== null) return false;
  } else if (value.transport_ready === false) {
    expected = "degraded";
  } else if (value.transport_ready !== true ||
    value.authenticated_session_available !== true ||
    value.privacy_closed === null) {
    expected = "unavailable";
  } else {
    expected = value.privacy_closed ? "privacy_blocked" : "ready";
  }
  return value.state === expected;
}

function isExactReachyGestureRegistry(value: unknown): boolean {
  return Array.isArray(value) && value.length === 1 && isRecord(value[0]) &&
    hasExactKeys(value[0], ["display_text", "gesture"]) &&
    value[0].gesture === "nod" && value[0].display_text === "Nod once.";
}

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
      "pricing_version",
      "provider_review_age_seconds",
      "provider_review_version",
      "reserved_cost_micro_sgd",
      "schema_version",
      "search_tool_version",
      "valid_until",
    ]) ||
    value.schema_version !== "1.0" ||
    !enumHas(searchCloudStates, value.cloud_state) ||
    !isSearchModeSummaryView(value.mode) ||
    !enumHas(searchHealthStates, value.health) ||
    !isNullableBoundedString(value.provider_review_version, 128, true) ||
    !isNullableNonNegativeSafeInteger(value.provider_review_age_seconds) ||
    !isNullableBoundedString(value.pricing_version, 128, true) ||
    !isNullableBoundedString(value.search_tool_version, 128, true) ||
    !isNonNegativeSafeInteger(value.reserved_cost_micro_sgd) ||
    !isNonNegativeSafeInteger(value.actual_cost_micro_sgd) ||
    !enumHas(searchCitationStates, value.citation_status) ||
    !isNullableCanonicalUuid(value.latest_receipt_id) ||
    !isAwareRfc3339Timestamp(value.observed_at) ||
    !isAwareRfc3339Timestamp(value.valid_until)
  ) {
    return false;
  }
  const observedAt = Date.parse(value.observed_at);
  const validUntil = Date.parse(value.valid_until);
  if (validUntil <= observedAt) return false;
  return value.cloud_state !== "OFFLINE_ONLY" || value.mode.web_mode === "no_web";
}

function isSearchModeSummaryView(
  value: unknown,
): value is Record<string, unknown> & {web_mode: string} {
  if (!isRecord(value)) return false;
  return (
    hasExactKeys(value, [
      "controlled_available",
      "experimental_available",
      "experimental_expires_at",
      "pass_cap",
      "reason_code",
      "schema_version",
      "source_cap",
      "web_mode",
    ]) &&
    value.schema_version === "1.0" &&
    enumHas(searchWebModes, value.web_mode) &&
    typeof value.reason_code === "string" &&
    searchReasonCodePattern.test(value.reason_code) &&
    typeof value.controlled_available === "boolean" &&
    typeof value.experimental_available === "boolean" &&
    isBoundedSafeInteger(value.source_cap, 0, 20) &&
    isBoundedSafeInteger(value.pass_cap, 0, 4) &&
    (value.experimental_expires_at === null ||
      isAwareRfc3339Timestamp(value.experimental_expires_at))
  );
}

function isAwareRfc3339Timestamp(value: unknown): value is string {
  if (typeof value !== "string" || value.length > 64) return false;
  const match = awareRfc3339TimestampPattern.exec(value);
  if (match === null) return false;
  const [, yearText, monthText, dayText, hourText, minuteText, secondText] =
    match;
  const year = Number(yearText);
  const month = Number(monthText);
  const day = Number(dayText);
  const hour = Number(hourText);
  const minute = Number(minuteText);
  const second = Number(secondText);
  if (year < 1) return false;
  if (month < 1 || month > 12) return false;
  if (day < 1 || day > new Date(Date.UTC(year, month, 0)).getUTCDate()) {
    return false;
  }
  if (hour > 23 || minute > 59 || second > 59) return false;
  return Number.isFinite(Date.parse(value));
}

function compareAwareRfc3339Timestamps(left: string, right: string): number {
  const leftMatch = awareRfc3339TimestampPattern.exec(left);
  const rightMatch = awareRfc3339TimestampPattern.exec(right);
  if (leftMatch === null || rightMatch === null) {
    throw new TypeError("timestamp comparison requires aware RFC3339 values");
  }
  const leftSeconds = Date.parse(`${left.slice(0, 19)}${leftMatch[8]}`) / 1_000;
  const rightSeconds = Date.parse(`${right.slice(0, 19)}${rightMatch[8]}`) / 1_000;
  if (leftSeconds !== rightSeconds) return leftSeconds < rightSeconds ? -1 : 1;

  const leftFraction = leftMatch[7] ?? "";
  const rightFraction = rightMatch[7] ?? "";
  const width = Math.max(leftFraction.length, rightFraction.length);
  const normalizedLeft = leftFraction.padEnd(width, "0");
  const normalizedRight = rightFraction.padEnd(width, "0");
  if (normalizedLeft === normalizedRight) return 0;
  return normalizedLeft < normalizedRight ? -1 : 1;
}

function compareApprovalTimestamps(left: string, right: string): number {
  const atPythonMicrosecondPrecision = (value: string): string => {
    const match = awareRfc3339TimestampPattern.exec(value);
    if (match === null) {
      throw new TypeError("timestamp comparison requires aware RFC3339 values");
    }
    const fraction = (match[7] ?? "").slice(0, 6).padEnd(6, "0");
    return `${value.slice(0, 19)}.${fraction}${match[8]}`;
  };
  return compareAwareRfc3339Timestamps(
    atPythonMicrosecondPrecision(left),
    atPythonMicrosecondPrecision(right),
  );
}

function isDurationAtMostDays(start: string, end: string, days: number): boolean {
  const startMatch = awareRfc3339TimestampPattern.exec(start);
  const endMatch = awareRfc3339TimestampPattern.exec(end);
  if (startMatch === null || endMatch === null) return false;
  const width = Math.max((startMatch[7] ?? "").length, (endMatch[7] ?? "").length);
  const scale = 10n ** BigInt(width);
  const exactUnits = (value: string, match: RegExpExecArray): bigint => {
    const seconds = Date.parse(`${value.slice(0, 19)}${match[8]}`) / 1_000;
    const fraction = (match[7] ?? "").padEnd(width, "0") || "0";
    return BigInt(seconds) * scale + BigInt(fraction);
  };
  const duration = exactUnits(end, endMatch) - exactUnits(start, startMatch);
  return duration <= BigInt(days * 86_400) * scale;
}

function isBoundedSafeInteger(value: unknown, minimum: number, maximum: number): boolean {
  return Number.isSafeInteger(value) && Number(value) >= minimum && Number(value) <= maximum;
}

function isNonNegativeSafeInteger(value: unknown): boolean {
  return Number.isSafeInteger(value) && Number(value) >= 0;
}

function isNullableNonNegativeSafeInteger(value: unknown): boolean {
  return value === null || isNonNegativeSafeInteger(value);
}

function isNullableBoundedString(
  value: unknown,
  maximumLength: number,
  allowEmpty: boolean,
): boolean {
  return (
    value === null ||
    (typeof value === "string" &&
      value.length <= maximumLength &&
      (allowEmpty || value.length > 0))
  );
}

function isNullableCanonicalUuid(value: unknown): boolean {
  return value === null || (typeof value === "string" && canonicalUuidPattern.test(value));
}

function isPasskeyView(value: unknown): boolean {
  if (!isRecord(value)) return false;
  return (
    hasExactKeys(value, [
      "capability",
      "created_at",
      "credential_id",
      "factor",
      "last_used_at",
    ]) &&
    typeof value.credential_id === "string" &&
    canonicalUuidPattern.test(value.credential_id) &&
    enumHas(ownerCredentialCapabilities, value.capability) &&
    value.factor === "passkey" &&
    typeof value.created_at === "string" &&
    isNullableString(value.last_used_at)
  );
}

function hasExactKeys(
  value: Record<string, unknown>,
  expected: readonly string[],
): boolean {
  const actual = Object.keys(value).sort();
  const sortedExpected = [...expected].sort();
  return (
    actual.length === sortedExpected.length &&
    actual.every((key, index) => key === sortedExpected[index])
  );
}

function isPagedItemsView(
  value: Record<string, unknown>,
  itemValidator: (item: unknown) => boolean,
): boolean {
  return (
    hasExactKeys(value, ["items", "next_cursor"]) &&
    isNullableString(value.next_cursor) &&
    isArrayOf(value.items, itemValidator)
  );
}

function isArrayOf(
  value: unknown,
  itemValidator: (item: unknown) => boolean,
): boolean {
  return Array.isArray(value) && value.length <= 100 && value.every(itemValidator);
}

function unknownArrayIncludes(value: unknown, item: string): boolean {
  return Array.isArray(value) && value.includes(item);
}

function isNullableString(value: unknown): boolean {
  return value === null || typeof value === "string";
}

function isString(value: unknown): value is string {
  return typeof value === "string";
}

function enumHas(values: ReadonlySet<string>, value: unknown): boolean {
  return typeof value === "string" && values.has(value);
}

function isApprovalSummaryView(value: unknown): boolean {
  if (!isRecord(value)) return false;
  const shapeIsValid =
    hasExactKeys(value, [
      "approval_id",
      "consent_health",
      "count_impact",
      "created_at",
      "expires_at",
      "kind",
      "requires_step_up",
      "reviewed_at",
      "risk",
      "sensitivity",
      "state",
      "storage_impact",
      "summary",
    ]) &&
    isString(value.approval_id) &&
    approvalHandlePattern.test(value.approval_id) &&
    enumHas(approvalKinds, value.kind) &&
    enumHas(approvalStates, value.state) &&
    enumHas(approvalRisks, value.risk) &&
    enumHas(approvalSensitivityBands, value.sensitivity) &&
    isBoundedDisplayText(value.summary, 256) &&
    isAwareRfc3339Timestamp(value.created_at) &&
    (value.reviewed_at === null || isAwareRfc3339Timestamp(value.reviewed_at)) &&
    (value.expires_at === null || isAwareRfc3339Timestamp(value.expires_at)) &&
    enumHas(storageImpactBands, value.storage_impact) &&
    enumHas(countImpactBands, value.count_impact) &&
    enumHas(consentHealthStates, value.consent_health) &&
    typeof value.requires_step_up === "boolean";
  if (!shapeIsValid) return false;

  const createdAt = value.created_at as string;
  const reviewedAt = value.reviewed_at as string | null;
  const expiresAt = value.expires_at as string | null;
  const state = value.state as string;
  if (
    expiresAt !== null &&
    compareApprovalTimestamps(expiresAt, createdAt) <= 0
  ) {
    return false;
  }
  if (state === "pending" || state === "expired") {
    return reviewedAt === null && expiresAt !== null;
  }
  if (state === "closed") return reviewedAt === null;
  if (reviewedAt === null) return true;
  return (
    compareApprovalTimestamps(reviewedAt, createdAt) >= 0 &&
    (expiresAt === null || compareApprovalTimestamps(reviewedAt, expiresAt) < 0)
  );
}

function isBoundedDisplayText(value: unknown, maximumCodePoints: number): value is string {
  if (typeof value !== "string") return false;
  if (
    Array.from(value).some((character) => {
      const codePoint = character.codePointAt(0);
      return codePoint !== undefined && (codePoint <= 31 || codePoint === 127);
    })
  ) {
    return false;
  }
  const codePoints = Array.from(value.normalize("NFC")).length;
  return codePoints >= 1 && codePoints <= maximumCodePoints;
}

function isApprovalListView(value: unknown): boolean {
  return (
    isRecord(value) &&
    hasExactKeys(value, ["items", "next_cursor"]) &&
    (value.next_cursor === null ||
      (typeof value.next_cursor === "string" && approvalCursorPattern.test(value.next_cursor))) &&
    isArrayOf(value.items, isApprovalSummaryView)
  );
}

function isAuditEventSummaryView(value: unknown): boolean {
  if (!isRecord(value)) return false;
  return (
    hasExactKeys(value, [
      "audit_handle",
      "category",
      "integrity_state",
      "occurred_at",
      "outcome",
      "public_hash_hex",
      "reason_code",
    ]) &&
    isString(value.audit_handle) &&
    isString(value.occurred_at) &&
    enumHas(auditCategories, value.category) &&
    enumHas(auditOutcomes, value.outcome) &&
    isString(value.reason_code) &&
    enumHas(auditIntegrityStates, value.integrity_state) &&
    isString(value.public_hash_hex)
  );
}

function isBackupSummaryView(value: unknown): boolean {
  if (!isRecord(value)) return false;
  if (
    !hasExactKeys(value, [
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
    ]) ||
    typeof value.backup_handle !== "string" ||
    value.backup_handle.length < 16 ||
    value.backup_handle.length > 128 ||
    !backupHandlePattern.test(value.backup_handle) ||
    !enumHas(backupLifecycleStates, value.state) ||
    !isAwareRfc3339Timestamp(value.created_at) ||
    (value.completed_at !== null && !isAwareRfc3339Timestamp(value.completed_at)) ||
    (value.expires_at !== null && !isAwareRfc3339Timestamp(value.expires_at)) ||
    !enumHas(backupIntegrityStates, value.integrity_state) ||
    (value.manifest_hash_hex !== null &&
      (typeof value.manifest_hash_hex !== "string" ||
        !integrityHashPattern.test(value.manifest_hash_hex)))
  ) {
    return false;
  }
  const createdAt = Date.parse(value.created_at);
  const completedAt = value.completed_at === null
    ? null
    : Date.parse(value.completed_at);
  const expiresAt = value.expires_at === null ? null : Date.parse(value.expires_at);
  if (completedAt !== null && completedAt < createdAt) return false;
  if (
    expiresAt !== null &&
    (expiresAt <= createdAt || (completedAt !== null && expiresAt <= completedAt))
  ) {
    return false;
  }
  if (value.state === "expired" && expiresAt === null) return false;
  if (
    (value.state === "creating" || value.state === "verifying") &&
    completedAt !== null
  ) {
    return false;
  }
  if (
    value.state !== "creating" &&
    value.state !== "verifying" &&
    completedAt === null
  ) {
    return false;
  }
  if (
    (value.state === "verified" ||
      value.state === "restore_pending" ||
      value.state === "restored") &&
    value.integrity_state !== "verified"
  ) {
    return false;
  }
  const metadata = [
    value.confirmation_label,
    value.size_band,
    value.chunk_count_band,
  ];
  const metadataMissing = metadata.some((item) => item === null);
  if (metadataMissing) {
    if (!metadata.every((item) => item === null)) return false;
    const incompleteStateMatches =
      (value.state === "creating" && value.integrity_state === "unavailable") ||
      (value.state === "failed" && value.integrity_state === "failed");
    return incompleteStateMatches && value.manifest_hash_hex === null;
  }
  if (
    typeof value.confirmation_label !== "string" ||
    !backupConfirmationLabelPattern.test(value.confirmation_label) ||
    !enumHas(backupSummarySizeBands, value.size_band) ||
    !enumHas(backupSummaryCountBands, value.chunk_count_band)
  ) {
    return false;
  }
  if (value.integrity_state === "verified") {
    return value.manifest_hash_hex !== null;
  }
  return value.manifest_hash_hex === null;
}

function isProfileSummaryView(value: unknown): boolean {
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
    typeof value.profile_id === "string" && canonicalUuidPattern.test(value.profile_id) &&
    enumHas(profileClasses, value.profile_class) &&
    typeof value.display_label === "string" && value.display_label.length >= 1 &&
    Array.from(value.display_label).length <= 128 &&
    Array.from(value.display_label).every(character => {
      const point = character.codePointAt(0)!;
      return point >= 32 && point !== 127;
    }) &&
    typeof value.active === "boolean" &&
    enumHas(consentHealthStates, value.consent_health) &&
    isAwareRfc3339Timestamp(value.updated_at)
  );
}

function isOwnerProviderListView(value: Record<string, unknown>): boolean {
  if (
    !hasExactKeys(value, [
      "fx",
      "generated_at",
      "providers",
      "runtime_identity_observed_at",
    ]) ||
    !isUtcRfc3339Timestamp(value.generated_at) ||
    (value.runtime_identity_observed_at !== null &&
      !isUtcRfc3339Timestamp(value.runtime_identity_observed_at)) ||
    !isOwnerFxEvidenceView(value.fx) ||
    !Array.isArray(value.providers) ||
    value.providers.length < 1 ||
    value.providers.length > 2 ||
    !value.providers.every(isOwnerProviderView)
  ) {
    return false;
  }
  if (
    typeof value.runtime_identity_observed_at === "string" &&
    compareAwareRfc3339Timestamps(
      value.runtime_identity_observed_at,
      value.generated_at,
    ) > 0
  ) {
    return false;
  }
  const providers = value.providers as Record<string, unknown>[];
  const fx = value.fx as Record<string, unknown>;
  if (
    providers[0].provider !== "openai" ||
    (providers.length === 2 && providers[1].provider !== "qwen")
  ) {
    return false;
  }
  const openai = providers[0];
  if (!isRecord(openai.review) || !Array.isArray(openai.routes)) return false;
  const review = openai.review;
  const routes = openai.routes;
  if (
    value.runtime_identity_observed_at === null &&
    routes.some((route) => isRecord(route) &&
      (route.review_state === "current" || route.review_state === "drifted"))
  ) {
    return false;
  }
  if (
    !hasTemporalEvidenceState(
      fx.state,
      fx.effective_at,
      fx.expires_at,
      value.generated_at,
    ) ||
    !hasTemporalEvidenceState(
      review.state,
      review.reviewed_at,
      review.expires_at,
      value.generated_at,
    )
  ) {
    return false;
  }
  const structuralReviewStates = new Set(["invalid", "missing", "not_yet_valid", "stale"]);
  const routeReviewStates = routes.map((route) =>
    isRecord(route) ? route.review_state : undefined
  );
  if (
    structuralReviewStates.has(String(review.state))
      ? routeReviewStates.some((state) => state !== review.state)
      : routeReviewStates.some((state) => structuralReviewStates.has(String(state)))
  ) {
    return false;
  }
  return routes.every((route) =>
    isRecord(route) &&
    isRecord(route.pricing) &&
    isRecord(route.activation) &&
    hasTemporalEvidenceState(
      route.pricing.state,
      route.pricing.effective_at,
      route.pricing.expires_at,
      value.generated_at as string,
    ) &&
    (route.activation.state !== "current" ||
      (typeof route.activation.issued_at === "string" &&
        typeof route.activation.expires_at === "string" &&
        compareAwareRfc3339Timestamps(route.activation.issued_at, value.generated_at as string) <= 0 &&
        compareAwareRfc3339Timestamps(value.generated_at as string, route.activation.expires_at) < 0)) &&
    route.availability === expectedRouteAvailability(route, fx)
  );
}

function isOwnerProviderView(value: unknown): boolean {
  if (!isRecord(value) || !hasExactKeys(value, [
    "availability",
    "configuration_enabled",
    "provider",
    "review",
    "routes",
    "toggle_supported",
    "updated_at",
  ]) || !enumHas(providerNames, value.provider) ||
    !enumHas(providerReadAvailabilities, value.availability) ||
    typeof value.toggle_supported !== "boolean" || value.updated_at !== null ||
    !Array.isArray(value.routes) || value.routes.length > 3 ||
    !value.routes.every(isOwnerProviderRouteView)) {
    return false;
  }
  if (value.provider === "qwen") {
    return typeof value.configuration_enabled === "boolean" &&
      value.toggle_supported && value.review === null && value.routes.length === 0 &&
      value.availability === (value.configuration_enabled ? "unavailable" : "disabled");
  }
  if (value.configuration_enabled !== null || value.toggle_supported ||
    !isOwnerReviewEvidenceView(value.review) || value.routes.length !== 3) {
    return false;
  }
  const routes = value.routes;
  const matrix = [
    ["cloud_stt", "stt", "gpt-transcribe"],
    ["cloud_reasoning", "llm", "gpt-5.6-sol"],
    ["cloud_tts", "tts", "tts-1"],
  ];
  if (!routes.every((route, index) =>
    isRecord(route) && route.purpose === matrix[index][0] &&
    route.category === matrix[index][1] && route.model === matrix[index][2]
  )) return false;
  const precedence = [
    "invalid", "drifted", "unavailable", "missing", "not_covered",
    "not_yet_valid", "stale", "current",
  ];
  const aggregateReview = precedence.find((state) =>
    routes.some((route) => isRecord(route) && route.review_state === state)
  );
  if (!isRecord(value.review) || value.review.state !== aggregateReview) return false;
  const routeStates = routes.map((route) => isRecord(route) ? route.availability : undefined);
  const aggregate = routeStates.every((state) => state === "ready")
    ? "ready"
    : routeStates.includes("unavailable") ? "unavailable" : "blocked";
  return value.availability === aggregate;
}

function isOwnerReviewEvidenceView(value: unknown): boolean {
  if (!isRecord(value) || !hasExactKeys(value, [
    "dashboard_sha256", "expires_at", "hard_limit_micros_usd",
    "reviewed_at", "source_sha256", "state",
  ]) || !enumHas(providerReviewStates, value.state)) return false;
  const metadata = [value.reviewed_at, value.expires_at, value.source_sha256,
    value.dashboard_sha256, value.hard_limit_micros_usd];
  if (value.state === "missing" || value.state === "invalid") {
    return metadata.every((item) => item === null);
  }
  return isUtcRfc3339Timestamp(value.reviewed_at) &&
    isUtcRfc3339Timestamp(value.expires_at) &&
    isDigest(value.source_sha256) && isDigest(value.dashboard_sha256) &&
    isBoundedSafeInteger(value.hard_limit_micros_usd, 1, 100_000_000) &&
    compareAwareRfc3339Timestamps(value.reviewed_at, value.expires_at) < 0 &&
    isDurationAtMostDays(value.reviewed_at, value.expires_at, 90);
}

function isOwnerPriceEvidenceView(value: unknown): boolean {
  if (!isRecord(value) || !hasExactKeys(value, [
    "effective_at", "expires_at", "pricing_version", "source_sha256", "state",
  ]) || !enumHas(providerPriceStates, value.state)) return false;
  const metadata = [value.pricing_version, value.effective_at, value.expires_at, value.source_sha256];
  if (["ambiguous", "invalid", "missing"].includes(String(value.state))) {
    return metadata.every((item) => item === null);
  }
  return isBoundedVersion(value.pricing_version) && isUtcRfc3339Timestamp(value.effective_at) &&
    isUtcRfc3339Timestamp(value.expires_at) && isDigest(value.source_sha256) &&
    compareAwareRfc3339Timestamps(value.effective_at, value.expires_at) < 0;
}

function isOwnerFxEvidenceView(value: unknown): boolean {
  if (!isRecord(value) || !hasExactKeys(value, [
    "effective_at", "expires_at", "fx_version", "micros_sgd_per_usd",
    "source_sha256", "state",
  ]) || !enumHas(providerFxStates, value.state)) return false;
  const metadata = [value.fx_version, value.effective_at, value.expires_at,
    value.source_sha256, value.micros_sgd_per_usd];
  if (value.state === "invalid" || value.state === "missing") {
    return metadata.every((item) => item === null);
  }
  return isBoundedVersion(value.fx_version) && isUtcRfc3339Timestamp(value.effective_at) &&
    isUtcRfc3339Timestamp(value.expires_at) && isDigest(value.source_sha256) &&
    isBoundedSafeInteger(value.micros_sgd_per_usd, 1, 10_000_000) &&
    compareAwareRfc3339Timestamps(value.effective_at, value.expires_at) < 0;
}

function isOwnerActivationEvidenceView(value: unknown): boolean {
  if (!isRecord(value) || !hasExactKeys(value, ["expires_at", "issued_at", "state"]) ||
    !enumHas(providerActivationStates, value.state)) return false;
  if (value.state !== "current") return value.issued_at === null && value.expires_at === null;
  return isUtcRfc3339Timestamp(value.issued_at) && isUtcRfc3339Timestamp(value.expires_at) &&
    compareAwareRfc3339Timestamps(value.issued_at, value.expires_at) < 0;
}

function isOwnerProviderRouteView(value: unknown): boolean {
  if (!isRecord(value) || !hasExactKeys(value, [
    "activation", "availability", "category", "model", "pricing", "purpose", "review_state",
  ]) || !enumHas(providerPurposes, value.purpose) || !enumHas(providerCategories, value.category) ||
    !modelSlugPattern.test(String(value.model)) ||
    !enumHas(providerRouteAvailabilities, value.availability) ||
    !enumHas(providerReviewStates, value.review_state) ||
    !isOwnerPriceEvidenceView(value.pricing) || !isOwnerActivationEvidenceView(value.activation)) {
    return false;
  }
  const expected = value.purpose === "cloud_stt" ? ["stt", "gpt-transcribe"]
    : value.purpose === "cloud_reasoning" ? ["llm", "gpt-5.6-sol"] : ["tts", "tts-1"];
  if (value.category !== expected[0] || value.model !== expected[1] || !isRecord(value.activation)) {
    return false;
  }
  if ((value.purpose === "cloud_reasoning") !== (value.activation.state === "not_required")) {
    return false;
  }
  const unavailable = value.review_state === "unavailable" || value.activation.state === "unavailable";
  const locallyReady = value.review_state === "current" && isRecord(value.pricing) &&
    value.pricing.state === "current" && ["current", "not_required"].includes(String(value.activation.state));
  return unavailable ? value.availability === "unavailable"
    : value.availability !== "unavailable" && (value.availability !== "ready" || locallyReady);
}

function expectedRouteAvailability(
  route: Record<string, unknown>,
  fx: Record<string, unknown>,
): string {
  if (!isRecord(route.activation) || !isRecord(route.pricing)) return "blocked";
  if (route.review_state === "unavailable" || route.activation.state === "unavailable") {
    return "unavailable";
  }
  return route.review_state === "current" && route.pricing.state === "current" &&
    fx.state === "current" && ["current", "not_required"].includes(String(route.activation.state))
    ? "ready" : "blocked";
}

function hasTemporalEvidenceState(
  state: unknown,
  startsAt: unknown,
  expiresAt: unknown,
  generatedAt: string,
): boolean {
  if (typeof startsAt !== "string" || typeof expiresAt !== "string") return true;
  if (state === "not_yet_valid") {
    return compareAwareRfc3339Timestamps(startsAt, generatedAt) > 0;
  }
  if (state === "stale") {
    return compareAwareRfc3339Timestamps(expiresAt, generatedAt) <= 0;
  }
  return compareAwareRfc3339Timestamps(startsAt, generatedAt) <= 0 &&
    compareAwareRfc3339Timestamps(generatedAt, expiresAt) < 0;
}

function isDigest(value: unknown): value is string {
  return typeof value === "string" && digestPattern.test(value) && value !== "0".repeat(64);
}

function isBoundedVersion(value: unknown): value is string {
  if (typeof value !== "string") return false;
  const points = Array.from(value);
  return points.length >= 1 && points.length <= 128 && points.every((character) => {
    const point = character.codePointAt(0);
    return point !== undefined && point > 31 && (point < 127 || point > 159) &&
      (point < 0xd800 || point > 0xdfff);
  });
}

function isUtcRfc3339Timestamp(value: unknown): value is string {
  return isAwareRfc3339Timestamp(value) && /(?:Z|\+00:00)$/u.test(value);
}

function isOwnerBudgetView(value: Record<string, unknown>): boolean {
  if (!hasExactKeys(value, [
    "accounting_state", "freeze", "generated_at", "hard_limit_micros_sgd", "month_key",
    "pricing_state", "projected_micros_sgd", "provider_review_state", "reserved_micros_sgd",
    "soft_limit_micros_sgd", "spent_micros_sgd", "state", "timezone", "updated_at",
  ]) || !isUtcRfc3339Timestamp(value.generated_at) || value.timezone !== "Asia/Singapore" ||
    typeof value.month_key !== "string" || !enumHas(providerPriceStates, value.pricing_state) ||
    !enumHas(providerReviewStates, value.provider_review_state) ||
    !enumHas(providerAccountingStates, value.accounting_state) ||
    !enumHas(providerBudgetStates, value.state) || value.updated_at !== null ||
    !isBoundedSafeInteger(value.soft_limit_micros_sgd, 0, 150_000_000) ||
    !isBoundedSafeInteger(value.hard_limit_micros_sgd, 0, 150_000_000) ||
    Number(value.soft_limit_micros_sgd) > Number(value.hard_limit_micros_sgd) ||
    !isOwnerBudgetFreezeView(value.freeze)) return false;
  const generated = new Date(Date.parse(value.generated_at) + 8 * 3_600_000);
  const expectedMonth = `${generated.getUTCFullYear().toString().padStart(4, "0")}-${(generated.getUTCMonth() + 1).toString().padStart(2, "0")}`;
  if (value.month_key !== expectedMonth) return false;
  const amounts = [value.spent_micros_sgd, value.reserved_micros_sgd, value.projected_micros_sgd];
  const amountValid = (amount: unknown) => amount === null || isBoundedSafeInteger(amount, 0, 9_000_000_000_000_000);
  if (!amounts.every(amountValid)) return false;
  if (value.accounting_state === "unavailable") {
    if (!amounts.every((amount) => amount === null)) return false;
  } else if (amounts.some((amount) => amount === null) ||
    Number(value.spent_micros_sgd) + Number(value.reserved_micros_sgd) !== Number(value.projected_micros_sgd)) {
    return false;
  }
  const freeze = value.freeze as Record<string, unknown>;
  if (typeof freeze.recorded_at === "string" &&
    compareAwareRfc3339Timestamps(freeze.recorded_at, value.generated_at) > 0) return false;
  if ((freeze.state === "invalid" ||
    (freeze.state === "present" && unknownOverageFreezeReasons.has(String(freeze.reason_code)))) &&
    value.accounting_state === "recorded") return false;
  const projected = value.projected_micros_sgd;
  const expectedState = ["invalid", "present"].includes(String(freeze.state)) ? "hard_stopped"
    : freeze.state === "unavailable" || value.accounting_state !== "recorded" || projected === null
      ? "unavailable"
      : Number(projected) > Number(value.hard_limit_micros_sgd) ? "hard_stopped"
        : value.provider_review_state !== "current" || value.pricing_state !== "current" ? "unavailable"
          : Number(projected) > Number(value.soft_limit_micros_sgd) ? "soft_warning" : "ok";
  return value.state === expectedState;
}

function isOwnerBudgetFreezeView(value: unknown): boolean {
  if (!isRecord(value) || !hasExactKeys(value, ["reason_code", "recorded_at", "state"]) ||
    !enumHas(providerFreezeStates, value.state)) return false;
  if (value.state === "present") {
    return enumHas(providerFreezeReasons, value.reason_code) &&
      isUtcRfc3339Timestamp(value.recorded_at);
  }
  return value.reason_code === null && value.recorded_at === null;
}

function hasCommonMemoryKeys(value: Record<string, unknown>): boolean {
  return (
    typeof value.memory_handle === "string" &&
    value.memory_handle.length >= 16 &&
    value.memory_handle.length <= 128 &&
    /^memh_v1_[A-Za-z0-9_]+$/u.test(value.memory_handle) &&
    enumHas(memoryKinds, value.kind) &&
    enumHas(memoryStates, value.state) &&
    isAwareRfc3339Timestamp(value.created_at) &&
    (value.review_at === null || isAwareRfc3339Timestamp(value.review_at)) &&
    (value.expires_at === null || isAwareRfc3339Timestamp(value.expires_at)) &&
    isMemoryStorageImpactView(value.storage_impact) &&
    isMemoryCountImpactView(value.count_impact) &&
    isMemoryConsentHealthView(value.consent_health)
  );
}

function isOpaqueMemoryView(value: unknown): boolean {
  if (!isRecord(value)) return false;
  return (
    hasExactKeys(value, [
      "consent_health",
      "count_impact",
      "created_at",
      "expires_at",
      "kind",
      "memory_handle",
      "projection_kind",
      "review_at",
      "sensitivity_band",
      "state",
      "storage_impact",
    ]) &&
    value.projection_kind === "opaque_admin" &&
    hasCommonMemoryKeys(value) &&
    enumHas(memorySensitivityBands, value.sensitivity_band) &&
    hasCoherentMemoryLifecycle(value)
  );
}

function isMemoryStorageImpactView(value: unknown): boolean {
  if (!isRecord(value)) return false;
  return (
    hasExactKeys(value, ["pending_erasure", "storage_band"]) &&
    typeof value.pending_erasure === "boolean" &&
    enumHas(memoryStorageImpactBands, value.storage_band)
  );
}

function isMemoryCountImpactView(value: unknown): boolean {
  if (!isRecord(value)) return false;
  return (
    hasExactKeys(value, ["pending_lifecycle_actions", "related_count_band"]) &&
    isBoundedSafeInteger(value.pending_lifecycle_actions, 0, 64) &&
    enumHas(memoryCountImpactBands, value.related_count_band)
  );
}

function isMemoryConsentHealthView(value: unknown): boolean {
  if (!isRecord(value)) return false;
  return (
    hasExactKeys(value, ["next_review_at", "state"]) &&
    enumHas(memoryConsentStates, value.state) &&
    (value.next_review_at === null || isAwareRfc3339Timestamp(value.next_review_at))
  );
}

function hasCoherentMemoryLifecycle(value: Record<string, unknown>): boolean {
  if (
    typeof value.created_at !== "string" ||
    (value.review_at !== null && typeof value.review_at !== "string") ||
    (value.expires_at !== null && typeof value.expires_at !== "string") ||
    !isRecord(value.storage_impact) ||
    !isRecord(value.count_impact) ||
    !isRecord(value.consent_health)
  ) {
    return false;
  }
  if (
    value.review_at !== null &&
    compareAwareRfc3339Timestamps(value.review_at, value.created_at) < 0
  ) {
    return false;
  }
  if (
    value.expires_at !== null &&
    compareAwareRfc3339Timestamps(value.expires_at, value.created_at) < 0
  ) {
    return false;
  }
  if (
    value.review_at !== null &&
    value.expires_at !== null &&
    compareAwareRfc3339Timestamps(value.expires_at, value.review_at) < 0
  ) {
    return false;
  }
  if (value.state === "expired" && value.expires_at === null) return false;
  if (value.state !== "pending_delete" && value.storage_impact.pending_erasure) {
    return false;
  }
  if (
    value.state === "pending_delete" &&
    value.storage_impact.pending_erasure === false &&
    value.count_impact.pending_lifecycle_actions === 0
  ) {
    return false;
  }

  const nextReviewAt = value.consent_health.next_review_at;
  if (
    (value.consent_health.state === "review_due" ||
      value.consent_health.state === "stale") &&
    nextReviewAt === null
  ) {
    return false;
  }
  if (
    (value.consent_health.state === "blocked" ||
      value.consent_health.state === "unavailable") &&
    nextReviewAt !== null
  ) {
    return false;
  }
  return !(
    typeof nextReviewAt === "string" &&
    compareAwareRfc3339Timestamps(nextReviewAt, value.created_at) < 0
  );
}

function isOwnerConsoleCapabilitiesView(
  value: unknown,
): value is OwnerConsoleCapabilitiesView {
  if (!isRecord(value)) return false;
  const readPaths = value.read_paths;
  const mutationPaths = value.mutation_paths;
  const eventStreamPaths = value.event_stream_paths;
  return (
    hasExactKeys(value, [
      "access_mode",
      "event_stream_paths",
      "feature_manifest_available",
      "generated_at",
      "lan_https_available",
      "mutation_paths",
      "owner_search_available",
      "read_paths",
    ]) &&
    (value.access_mode === "loopback" || value.access_mode === "lan_https") &&
    isArrayOf(readPaths, isOwnerApiSurfacePath) &&
    isArrayOf(mutationPaths, isOwnerApiSurfacePath) &&
    isArrayOf(eventStreamPaths, isOwnerApiSurfacePath) &&
    typeof value.lan_https_available === "boolean" &&
    typeof value.owner_search_available === "boolean" &&
    typeof value.feature_manifest_available === "boolean" &&
    typeof value.generated_at === "string" &&
    value.owner_search_available ===
      unknownArrayIncludes(readPaths, "/api/v1/search") &&
    (!value.lan_https_available ||
      unknownArrayIncludes(mutationPaths, "/api/v1/access")) &&
    (!value.feature_manifest_available ||
      unknownArrayIncludes(readPaths, "/api/v1/feature-manifest"))
  );
}

function isOwnerSearchView(value: unknown): value is OwnerSearchView {
  if (!isRecord(value)) return false;
  return (
    hasExactKeys(value, ["query", "results", "truncated"]) &&
    isOwnerSearchQuery(value.query) &&
    isArrayOf(value.results, isOwnerSearchResultView) &&
    typeof value.truncated === "boolean"
  );
}

function isOwnerSearchResultView(value: unknown): boolean {
  if (!isRecord(value)) return false;
  return (
    hasExactKeys(value, [
      "description",
      "kind",
      "label",
      "result_id",
      "target_route",
    ]) &&
    isString(value.result_id) &&
    value.result_id.length >= 8 &&
    value.result_id.length <= 128 &&
    /^[A-Za-z0-9_.:-]+$/u.test(value.result_id) &&
    enumHas(ownerSearchResultKinds, value.kind) &&
    isString(value.label) &&
    enumHas(ownerConsoleRouteIds, value.target_route) &&
    isNullableString(value.description)
  );
}

function isOwnerSearchQuery(value: unknown): value is string {
  return (
    typeof value === "string" &&
    value.length >= 1 &&
    value.length <= 64 &&
    !hasControlCharacter(value)
  );
}

function isOwnerApiSurfacePath(value: unknown): value is string {
  return (
    typeof value === "string" &&
    value.length >= 7 &&
    value.length <= 128 &&
    /^\/api\/v1(?:\/[A-Za-z0-9{}_-]+)+$/u.test(value)
  );
}

function isPrivacyEffectStatusView(value: unknown): boolean {
  if (!isRecord(value)) return false;
  if (
    !hasExactKeys(value, [
      "acknowledged_at",
      "authority_revoked_at",
      "controller",
      "deadline_at",
      "effect_id",
      "physically_verified_at",
      "privacy_generation",
      "reason_code",
      "safe_message_id",
      "state",
      "stop_requested_at",
    ]) ||
    !enumHas(privacyEffectIds, value.effect_id) ||
    !Number.isSafeInteger(value.privacy_generation) ||
    Number(value.privacy_generation) < 0 ||
    !enumHas(privacyEffectStates, value.state) ||
    !isAwareRfc3339Timestamp(value.authority_revoked_at) ||
    (value.stop_requested_at !== null && !isAwareRfc3339Timestamp(value.stop_requested_at)) ||
    (value.acknowledged_at !== null && !isAwareRfc3339Timestamp(value.acknowledged_at)) ||
    (value.physically_verified_at !== null &&
      !isAwareRfc3339Timestamp(value.physically_verified_at)) ||
    (value.deadline_at !== null && !isAwareRfc3339Timestamp(value.deadline_at)) ||
    !isPrivacyDisplayText(value.controller) ||
    !isPrivacyDisplayText(value.reason_code) ||
    !isPrivacyDisplayText(value.safe_message_id)
  ) {
    return false;
  }

  const present = [
    value.stop_requested_at !== null,
    value.acknowledged_at !== null,
    value.physically_verified_at !== null,
  ];
  const patterns: Record<string, readonly boolean[]> = {
    authority_revoked: [false, false, false],
    stop_requested: [true, false, false],
    acknowledged: [true, true, false],
    physically_verified: [true, true, true],
  };
  const required = typeof value.state === "string" ? patterns[value.state] : undefined;
  if (required && present.some((item, index) => item !== required[index])) {
    return false;
  }

  const ordered = [
    value.authority_revoked_at,
    value.stop_requested_at,
    value.acknowledged_at,
    value.physically_verified_at,
  ].filter((item): item is string => typeof item === "string");
  if (ordered.some((item, index) => index > 0 &&
    compareAwareRfc3339Timestamps(ordered[index - 1], item) > 0)) {
    return false;
  }
  return !(typeof value.deadline_at === "string" &&
    compareAwareRfc3339Timestamps(value.deadline_at, ordered[0]) < 0);
}

function isPrivacyDisplayText(value: unknown): value is string {
  if (typeof value !== "string" || value !== value.trim()) return false;
  const points = Array.from(value);
  return points.length >= 1 && points.length <= 256 && points.every(character =>
    !/\p{C}/u.test(character) &&
    (character === " " || !/\p{White_Space}/u.test(character)));
}

export function isCanonicalPrivacyEffectRegistry(
  value: unknown,
): value is PrivacyView["privacy_effects"] {
  return (
    Array.isArray(value) &&
    value.length === canonicalPrivacyEffectIds.length &&
    canonicalPrivacyEffectIds.every(
      (effectId, index) => {
        if (!Object.hasOwn(value, index)) return false;
        const effect = value[index];
        return (
          isPrivacyEffectStatusView(effect) &&
          isRecord(effect) &&
          effect.effect_id === effectId
        );
      },
    )
  );
}

function isOwnerSessionView(value: unknown): value is LoopbackSessionView {
  if (!isRecord(value)) return false;
  if (
    typeof value.idle_expires_at !== "string" ||
    typeof value.absolute_expires_at !== "string"
  ) {
    return false;
  }
  if (value.access_mode === "loopback") {
    return (
      typeof value.loopback_token === "string" &&
      typeof value.proof_nonce === "string" &&
      value.csrf_token === null
    );
  }
  if (value.access_mode === "lan_https") {
    return (
      value.loopback_token === null &&
      value.proof_nonce === null &&
      typeof value.csrf_token === "string"
    );
  }
  return false;
}

function isPasskeyOptionsView(value: unknown): value is PasskeyOptionsView {
  return (
    isRecord(value) &&
    typeof value.public_key_options_json_b64 === "string" &&
    typeof value.expires_at === "string"
  );
}

function isStepUpGrantView(value: unknown): value is StepUpGrantView {
  return isRecord(value) && typeof value.step_up_grant_id === "string";
}

function isPrivacyView(value: unknown): value is PrivacyView {
  if (
    !isRecord(value) ||
    !hasExactKeys(value, [
      "edge_acknowledged",
      "local_authority_closed",
      "missing_acknowledgements",
      "privacy_effects",
      "state",
      "updated_at",
    ]) ||
    !enumHas(privacyStates, value.state) ||
    typeof value.local_authority_closed !== "boolean" ||
    typeof value.edge_acknowledged !== "boolean" ||
    !isCanonicalPrivacyAcknowledgementSubset(value.missing_acknowledgements) ||
    !isAwareRfc3339Timestamp(value.updated_at)
  ) {
    return false;
  }

  const missing = value.missing_acknowledgements;
  if (value.state === "inactive" || value.state === "failed_local_authority") {
    return !value.local_authority_closed &&
      !value.edge_acknowledged &&
      missing.length === 0 &&
      Array.isArray(value.privacy_effects) &&
      value.privacy_effects.length === 0;
  }
  if (!value.local_authority_closed ||
    !isCanonicalPrivacyEffectRegistry(value.privacy_effects)) {
    return false;
  }
  if (value.state === "active") {
    return value.edge_acknowledged && missing.length === 0;
  }
  return missing.length > 0 &&
    value.edge_acknowledged === !missing.includes("reachy");
}

function isCanonicalPrivacyAcknowledgementSubset(value: unknown): value is string[] {
  if (!Array.isArray(value) ||
    !value.every(item => typeof item === "string")) {
    return false;
  }
  const selected = new Set(value);
  const canonical = canonicalPrivacyAcknowledgements.filter(name => selected.has(name));
  return canonical.length === value.length &&
    canonical.every((name, index) => name === value[index]);
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
