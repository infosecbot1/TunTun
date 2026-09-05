const MAX_RESPONSE_BYTES = 1024 * 1024;
const DEFAULT_REQUEST_TIMEOUT_MS = 10_000;
const MIN_REQUEST_TIMEOUT_MS = 100;
const MAX_REQUEST_TIMEOUT_MS = 30_000;
const OPAQUE_VALUE = /^[\x21-\x7e]{43,512}$/;
const UUID_VALUE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
const VISIBLE_ASCII = /^[\x21-\x7e]+$/;

export const STEP_UP_PROTOCOL_PATHS = [
  "/api/v1/auth/step-up/confirmation",
  "/api/v1/auth/step-up/pin",
  "/api/v1/auth/step-up/passkey/options",
  "/api/v1/auth/step-up/passkey/verify",
] as const;

export type StepUpProtocolPath = (typeof STEP_UP_PROTOCOL_PATHS)[number];

export const LOGOUT_PROTOCOL_PATH = "/api/v1/auth/logout" as const;

export type LogoutProtocolPath = typeof LOGOUT_PROTOCOL_PATH;

const STEP_UP_PROTOCOL_PATH_SET: ReadonlySet<string> = new Set(STEP_UP_PROTOCOL_PATHS);

const SERVER_AUTHORITY_FIELDS = new Set([
  "action_binding",
  "action_name",
  "actor_subject_id",
  "audience_authority",
  "consent_generation",
  "current_object_generation",
  "draft_commitment",
  "expected_access_version",
  "expected_budget_version",
  "expected_consent_receipt_id",
  "expected_feature_version",
  "expected_guardian_generation",
  "expected_lan_origin_generation",
  "expected_latest_receipt_id",
  "expected_object_generation",
  "expected_pricing_version",
  "expected_profile_version",
  "expected_provider_version",
  "expected_version",
  "expected_web_consent_receipt_id",
  "feature_generation",
  "guardian_generation",
  "household_id",
  "intent_commitment",
  "lan_origin_generation",
  "manifest_sha256",
  "owner_generation",
  "parameter_commitment",
  "parameters_commitment",
  "policy_version",
  "pricing_version",
  "privacy_generation",
  "profile_version",
  "proposal_id",
  "provider_generation",
  "provider_review_version",
  "registered_asset_id",
  "resource_id",
  "resource_scope",
  "session_id",
  "session_version",
  "subject_id",
  "target_profile_class",
  "turn_id",
]);

export type OwnerApiMethod = "DELETE" | "GET" | "PATCH" | "POST" | "PUT";

export type LoopbackProofInput = Readonly<{
  token: string;
  proofNonce: string;
  method: OwnerApiMethod;
  url: string;
  body: Uint8Array;
}>;

export type LoopbackTransportRequest = Readonly<{
  method: OwnerApiMethod;
  url: string;
  headers: Readonly<Record<string, string>>;
  body: Uint8Array;
  signal: AbortSignal;
  credentials: "omit";
  redirect: "error";
  cache: "no-store";
  referrerPolicy: "no-referrer";
}>;

export type StepUpRequired = Readonly<{
  code: "step_up_required";
  prepared_mutation_id: string;
  idempotency_key: string;
  required_assurance:
    | "confirmed"
    | "pin_verified"
    | "passkey_verified"
    | "recovery_verified";
  display_text: string;
}>;

export type TuntunClientOptions = Readonly<{
  baseOrigin: string;
  token: string;
  proofNonce: string;
  signProof: (input: LoopbackProofInput) => Promise<string>;
  transport: (request: LoopbackTransportRequest) => Promise<Response>;
  idempotencyKey?: () => string;
  requestTimeoutMs?: number;
}>;

type RequestDeadline = Readonly<{
  signal: AbortSignal;
  promise: Promise<never>;
  error: TuntunClientProtocolError;
  clear: () => void;
  timedOut: () => boolean;
}>;

export class TuntunClientProtocolError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "TuntunClientProtocolError";
  }
}

export class TuntunHttpError extends Error {
  readonly status: number;
  readonly code: string | null;

  constructor(status: number, code: string | null) {
    super(`Tuntun request failed with status ${status}`);
    this.name = "TuntunHttpError";
    this.status = status;
    this.code = code;
  }
}

export class TuntunClient {
  readonly #baseOrigin: string;
  readonly #transport: (request: LoopbackTransportRequest) => Promise<Response>;
  readonly #idempotencyKey: () => string;
  readonly #requestTimeoutMs: number;
  #signProof: ((input: LoopbackProofInput) => Promise<string>) | null;
  #token: string | null;
  #proofNonce: string | null;
  #generation = 0;
  #requestTail: Promise<void> = Promise.resolve();

  constructor(options: TuntunClientOptions) {
    this.#baseOrigin = requireLoopbackOrigin(options.baseOrigin);
    this.#token = requireOpaqueValue(options.token, "loopback token");
    this.#proofNonce = requireOpaqueValue(options.proofNonce, "proof nonce");
    if (typeof options.signProof !== "function" || typeof options.transport !== "function") {
      throw new TypeError("loopback client dependencies must be callable");
    }
    if (options.idempotencyKey !== undefined && typeof options.idempotencyKey !== "function") {
      throw new TypeError("idempotency key factory must be callable");
    }
    this.#signProof = options.signProof;
    this.#transport = options.transport;
    this.#idempotencyKey = options.idempotencyKey ?? (() => crypto.randomUUID());
    this.#requestTimeoutMs = requireRequestTimeoutMs(options.requestTimeoutMs);
  }

  raw(
    method: "GET",
    path: string,
    body?: undefined,
    additionalHeaders?: Readonly<Record<string, string>>,
  ): Promise<Response>;
  raw(
    method: OwnerApiMethod,
    path: string,
    body?: unknown,
    additionalHeaders: Readonly<Record<string, string>> = {},
  ): Promise<Response> {
    if (!isOwnerApiMethod(method)) {
      throw new TuntunClientProtocolError("owner API method is not allowed");
    }
    if (method !== "GET") {
      throw new TuntunClientProtocolError("raw requests are read-only");
    }
    if (body !== undefined) {
      throw new TuntunClientProtocolError("raw requests are bodyless");
    }
    return this.#send(method, path, undefined, additionalHeaders);
  }

  request<T>(method: "GET", path: string, body?: undefined): Promise<T>;
  request<T>(method: "POST", path: StepUpProtocolPath, body: unknown): Promise<T>;
  async request<T>(
    method: OwnerApiMethod,
    path: string,
    body?: unknown,
  ): Promise<T> {
    if (!isOwnerApiMethod(method)) {
      throw new TuntunClientProtocolError("owner API method is not allowed");
    }
    if (method === "GET") {
      if (body !== undefined) {
        throw new TuntunClientProtocolError("read requests are bodyless GET");
      }
      const response = await this.#send(method, path, undefined);
      if (!response.ok) throw await httpError(response);
      return parseSuccess<T>(response);
    }
    if (method === "POST") {
      if (!isStepUpProtocolPath(path)) {
        throw new TuntunClientProtocolError("protocol POST route is not allowed");
      }
      if (body === undefined) {
        throw new TuntunClientProtocolError("protocol POST requests require a body");
      }
      if (!isPlainObject(body)) {
        throw new TuntunClientProtocolError("protocol POST body must be a JSON object");
      }
      requireNoServerAuthority(body);
      const response = await this.#send(method, path, body);
      if (!response.ok) throw await httpError(response);
      return parseSuccess<T>(response);
    }
    if (body !== undefined) {
      throw new TuntunClientProtocolError("read requests are bodyless GET");
    }
    throw new TuntunClientProtocolError("read requests are bodyless GET");
  }

  async logout(): Promise<void> {
    const response = await this.#send("POST", LOGOUT_PROTOCOL_PATH, undefined);
    await requireLogoutNoContent(response);
    this.clear();
  }

  #send(
    method: OwnerApiMethod,
    path: string,
    body?: unknown,
    additionalHeaders: Readonly<Record<string, string>> = {},
  ): Promise<Response> {
    const url = requireOwnerApiUrl(this.#baseOrigin, path);
    const bodyBytes = body === undefined ? new Uint8Array() : encodeUtf8(canonicalJson(body));
    const headers = requireAdditionalHeaders(additionalHeaders);
    const run = this.#requestTail.then(
      () => this.#rawOnce(method, url, bodyBytes, body !== undefined, headers),
      () => this.#rawOnce(method, url, bodyBytes, body !== undefined, headers),
    );
    this.#requestTail = run.then(
      () => undefined,
      () => undefined,
    );
    return run;
  }

  async mutate<T>(
    method: "DELETE" | "PATCH" | "POST" | "PUT",
    path: string,
    payload: Readonly<Record<string, unknown>>,
    stepUp: (required: StepUpRequired) => Promise<string>,
  ): Promise<T> {
    if (typeof stepUp !== "function") throw new TypeError("step-up callback must be callable");
    requireNoServerAuthority(payload);
    if ("idempotency_key" in payload || "step_up_grant_id" in payload) {
      throw new TuntunClientProtocolError("mutation envelope fields are client-owned");
    }
    const snapshot = parseCanonicalObject(canonicalJson(payload));
    const idempotencyKey = requireUuid(this.#idempotencyKey(), "idempotency key");
    const headers = {"Idempotency-Key": idempotencyKey};
    const firstBody = {
      ...snapshot,
      idempotency_key: idempotencyKey,
      step_up_grant_id: null,
    };
    const first = await this.#send(method, path, firstBody, headers);
    if (first.status !== 428) {
      if (!first.ok) throw await httpError(first);
      return parseSuccess<T>(first);
    }

    const required = await parseStepUpRequired(first);
    if (required.idempotency_key !== idempotencyKey) {
      throw new TuntunClientProtocolError("prepared mutation idempotency mismatch");
    }
    const stepUpGrantId = requireUuid(await stepUp(required), "step-up grant id");
    const retryBody = {
      ...snapshot,
      idempotency_key: idempotencyKey,
      step_up_grant_id: stepUpGrantId,
    };
    const retry = await this.#send(method, path, retryBody, headers);
    if (retry.status === 428) {
      await readBoundedJson(retry);
      throw new TuntunClientProtocolError("prepared mutation changed or expired");
    }
    if (!retry.ok) throw await httpError(retry);
    return parseSuccess<T>(retry);
  }

  clear(): void {
    this.#generation += 1;
    this.#token = null;
    this.#proofNonce = null;
    this.#signProof = null;
  }

  async #rawOnce(
    method: OwnerApiMethod,
    url: string,
    bodyBytes: Uint8Array,
    hasBody: boolean,
    additionalHeaders: Readonly<Record<string, string>>,
  ): Promise<Response> {
    const deadline = createRequestDeadline(this.#requestTimeoutMs);
    try {
      return await Promise.race([
        this.#rawOnceWithinDeadline(
          method,
          url,
          bodyBytes,
          hasBody,
          additionalHeaders,
          deadline.signal,
        ),
        deadline.promise,
      ]);
    } catch (error) {
      if (deadline.timedOut()) {
        this.clear();
        throw deadline.error;
      }
      throw error;
    } finally {
      deadline.clear();
    }
  }

  async #rawOnceWithinDeadline(
    method: OwnerApiMethod,
    url: string,
    bodyBytes: Uint8Array,
    hasBody: boolean,
    additionalHeaders: Readonly<Record<string, string>>,
    signal: AbortSignal,
  ): Promise<Response> {
    if (this.#token === null || this.#proofNonce === null || this.#signProof === null) {
      throw new TuntunClientProtocolError("loopback session is cleared");
    }
    const generation = this.#generation;
    const token = this.#token;
    const priorNonce = this.#proofNonce;
    const signProof = this.#signProof;
    const proof = await signProof({
      token,
      proofNonce: priorNonce,
      method,
      url,
      body: bodyBytes,
    });
    if (generation !== this.#generation) {
      throw new TuntunClientProtocolError("session was cleared during request");
    }
    if (
      typeof proof !== "string" ||
      !VISIBLE_ASCII.test(proof) ||
      proof.length > 16_384
    ) {
      throw new TuntunClientProtocolError("proof signer returned an invalid envelope");
    }
    const headers = requireAdditionalHeaders(additionalHeaders);
    headers.Authorization = `Tuntun ${token}`;
    headers.DPoP = proof;
    if (!("Accept" in headers)) headers.Accept = "application/json";
    if (hasBody) headers["Content-Type"] = "application/json";

    let response: Response;
    try {
      response = await this.#transport({
        method,
        url,
        headers,
        body: bodyBytes,
        signal,
        credentials: "omit",
        redirect: "error",
        cache: "no-store",
        referrerPolicy: "no-referrer",
      });
    } catch {
      this.clear();
      throw new TuntunClientProtocolError("request outcome is ambiguous; session is cleared");
    }
    if (!(response instanceof Response)) {
      this.clear();
      throw new TuntunClientProtocolError("transport returned an invalid response");
    }
    if (generation !== this.#generation) {
      throw new TuntunClientProtocolError("session was cleared during request");
    }
    const nextNonce = response.headers.get("DPoP-Nonce");
    if (
      nextNonce === null ||
      !OPAQUE_VALUE.test(nextNonce) ||
      nextNonce === priorNonce
    ) {
      this.clear();
      throw new TuntunClientProtocolError("server did not provide a fresh proof nonce");
    }
    this.#proofNonce = nextNonce;
    return response;
  }
}

export function browserLoopbackTransport(
  baseOrigin: string,
): (request: LoopbackTransportRequest) => Promise<Response> {
  const transportBaseOrigin = requireLoopbackOrigin(baseOrigin);
  return (request) => browserLoopbackFetch(transportBaseOrigin, request);
}

async function browserLoopbackFetch(
  baseOrigin: string,
  request: LoopbackTransportRequest,
): Promise<Response> {
  const {headers, url} = requireLoopbackTransportRequest(baseOrigin, request);
  const body = request.body.byteLength === 0 ? undefined : Uint8Array.from(request.body).buffer;
  return fetch(url, {
    method: request.method,
    headers,
    body,
    signal: request.signal,
    credentials: "omit",
    redirect: "error",
    cache: "no-store",
    referrerPolicy: "no-referrer",
  });
}

function requireLoopbackTransportRequest(
  baseOrigin: string,
  request: LoopbackTransportRequest,
): {
  headers: Readonly<Record<string, string>>;
  url: string;
} {
  if (
    request === null ||
    typeof request !== "object" ||
    !isOwnerApiMethod(request.method) ||
    !(request.body instanceof Uint8Array) ||
    !isAbortSignal(request.signal)
  ) {
    throw new TuntunClientProtocolError("transport request is invalid");
  }
  const url = requireLoopbackTransportUrl(baseOrigin, request.url);
  const headers = requireTransportHeaders(request.headers, request.body.byteLength > 0);
  if (request.method === "GET" && request.body.byteLength !== 0) {
    throw new TuntunClientProtocolError("GET transport body is forbidden");
  }
  return {headers, url};
}

function requireLoopbackTransportUrl(baseOrigin: string, value: string): string {
  if (typeof value !== "string") {
    throw new TuntunClientProtocolError("transport URL is invalid");
  }
  let parsed: URL;
  try {
    parsed = new URL(value);
  } catch {
    throw new TuntunClientProtocolError("transport URL is invalid");
  }
  if (parsed.origin !== baseOrigin) {
    throw new TuntunClientProtocolError("transport URL escaped the configured origin");
  }
  if (parsed.username !== "" || parsed.password !== "" || parsed.hash !== "") {
    throw new TuntunClientProtocolError("transport URL is invalid");
  }
  const validated = requireOwnerApiUrl(baseOrigin, `${parsed.pathname}${parsed.search}`);
  if (validated !== value || parsed.href !== value) {
    throw new TuntunClientProtocolError("transport URL is invalid");
  }
  return validated;
}

function requireTransportHeaders(
  value: Readonly<Record<string, string>>,
  hasBody: boolean,
): Record<string, string> {
  if (!isPlainObject(value)) {
    throw new TuntunClientProtocolError("transport headers are invalid");
  }
  let hasAuthorization = false;
  let hasProof = false;
  const headers: Record<string, string> = {};
  for (const [name, headerValue] of Object.entries(value)) {
    if (typeof headerValue !== "string") {
      throw new TuntunClientProtocolError("transport headers are invalid");
    }
    if (name === "Authorization") {
      if (!headerValue.startsWith("Tuntun ")) {
        throw new TuntunClientProtocolError("transport authorization is invalid");
      }
      requireOpaqueValue(headerValue.slice("Tuntun ".length), "transport token");
      hasAuthorization = true;
      headers[name] = headerValue;
      continue;
    }
    if (name === "DPoP") {
      if (!VISIBLE_ASCII.test(headerValue) || headerValue.length > 16_384) {
        throw new TuntunClientProtocolError("transport proof is invalid");
      }
      hasProof = true;
      headers[name] = headerValue;
      continue;
    }
    if (name === "Accept" && (headerValue === "application/json" || headerValue === "text/event-stream")) {
      headers[name] = headerValue;
      continue;
    }
    if (name === "Content-Type" && hasBody && headerValue === "application/json") {
      headers[name] = headerValue;
      continue;
    }
    if (name === "Idempotency-Key" && UUID_VALUE.test(headerValue)) {
      headers[name] = headerValue;
      continue;
    }
    throw new TuntunClientProtocolError("transport header is forbidden");
  }
  if (!hasAuthorization || !hasProof) {
    throw new TuntunClientProtocolError("transport authorization is missing");
  }
  return headers;
}

function requireLoopbackOrigin(value: string): string {
  let parsed: URL;
  try {
    parsed = new URL(value);
  } catch {
    throw new TuntunClientProtocolError("loopback origin is invalid");
  }
  if (
    parsed.origin !== value ||
    parsed.protocol !== "http:" ||
    parsed.hostname !== "127.0.0.1" ||
    parsed.port === "" ||
    parsed.username !== "" ||
    parsed.password !== ""
  ) {
    throw new TuntunClientProtocolError("loopback origin must be an exact local origin");
  }
  return parsed.origin;
}

function requireOwnerApiUrl(baseOrigin: string, path: string): string {
  const rawPath = typeof path === "string" ? path.split("?", 1)[0] : "";
  if (
    typeof path !== "string" ||
    !path.startsWith("/") ||
    path.startsWith("//") ||
    path.includes("\\") ||
    path.includes("#") ||
    rawPath.includes("%") ||
    rawPath.includes("//") ||
    /\/(?:\.{1,2})(?:\/|$)/.test(rawPath)
  ) {
    throw new TuntunClientProtocolError("owner API path is invalid");
  }
  const parsed = new URL(path, baseOrigin);
  if (
    parsed.origin !== baseOrigin ||
    (parsed.pathname !== "/api/v1" && !parsed.pathname.startsWith("/api/v1/"))
  ) {
    throw new TuntunClientProtocolError("owner API path escaped the local API");
  }
  return parsed.href;
}

function requireOpaqueValue(value: string, label: string): string {
  if (typeof value !== "string" || !OPAQUE_VALUE.test(value)) {
    throw new TuntunClientProtocolError(`${label} is invalid`);
  }
  return value;
}

function requireUuid(value: string, label: string): string {
  if (typeof value !== "string" || !UUID_VALUE.test(value)) {
    throw new TuntunClientProtocolError(`${label} is invalid`);
  }
  return value;
}

function requireRequestTimeoutMs(value: number | undefined): number {
  if (value === undefined) return DEFAULT_REQUEST_TIMEOUT_MS;
  if (
    !Number.isSafeInteger(value) ||
    value < MIN_REQUEST_TIMEOUT_MS ||
    value > MAX_REQUEST_TIMEOUT_MS
  ) {
    throw new TuntunClientProtocolError(
      `request timeout must be between ${MIN_REQUEST_TIMEOUT_MS} and ${MAX_REQUEST_TIMEOUT_MS} ms`,
    );
  }
  return value;
}

function createRequestDeadline(timeoutMs: number): RequestDeadline {
  const controller = new AbortController();
  const error = new TuntunClientProtocolError("request timed out; session is cleared");
  let timer: ReturnType<typeof setTimeout> | undefined;
  let timedOut = false;
  const promise = new Promise<never>((_resolve, reject) => {
    timer = setTimeout(() => {
      timedOut = true;
      controller.abort(error);
      reject(error);
    }, timeoutMs);
  });
  return {
    signal: controller.signal,
    promise,
    error,
    clear: () => {
      if (timer !== undefined) clearTimeout(timer);
    },
    timedOut: () => timedOut,
  };
}

function isOwnerApiMethod(value: unknown): value is OwnerApiMethod {
  return (
    value === "DELETE" ||
    value === "GET" ||
    value === "PATCH" ||
    value === "POST" ||
    value === "PUT"
  );
}

function isStepUpProtocolPath(value: string): value is StepUpProtocolPath {
  return STEP_UP_PROTOCOL_PATH_SET.has(value);
}

function isAbortSignal(value: unknown): value is AbortSignal {
  if (value === null || typeof value !== "object") return false;
  const candidate = value as Partial<AbortSignal>;
  return (
    typeof candidate.aborted === "boolean" &&
    typeof candidate.addEventListener === "function" &&
    typeof candidate.removeEventListener === "function"
  );
}

function requireAdditionalHeaders(
  value: Readonly<Record<string, string>>,
): Record<string, string> {
  const headers: Record<string, string> = {};
  for (const [name, headerValue] of Object.entries(value)) {
    if (name === "Idempotency-Key") {
      if (!UUID_VALUE.test(headerValue)) {
        throw new TuntunClientProtocolError("idempotency header is invalid");
      }
      headers[name] = headerValue;
      continue;
    }
    if (name === "Accept" && headerValue === "text/event-stream") {
      headers[name] = headerValue;
      continue;
    }
    throw new TuntunClientProtocolError("caller-controlled header is forbidden");
  }
  return headers;
}

function requireNoServerAuthority(value: unknown, seen = new WeakSet<object>()): void {
  if (value === null || typeof value !== "object") return;
  if (seen.has(value)) throw new TuntunClientProtocolError("mutation payload is cyclic");
  seen.add(value);
  if (Array.isArray(value)) {
    for (const item of value) requireNoServerAuthority(item, seen);
    seen.delete(value);
    return;
  }
  if (!isPlainObject(value)) {
    throw new TuntunClientProtocolError("mutation payload must contain plain JSON values");
  }
  for (const [key, item] of Object.entries(value)) {
    if (SERVER_AUTHORITY_FIELDS.has(key)) {
      throw new TuntunClientProtocolError(`server-authority field is forbidden: ${key}`);
    }
    requireNoServerAuthority(item, seen);
  }
  seen.delete(value);
}

function canonicalJson(value: unknown): string {
  return canonicalJsonValue(value, new WeakSet<object>());
}

function canonicalJsonValue(value: unknown, seen: WeakSet<object>): string {
  if (value === null) return "null";
  if (typeof value === "boolean" || typeof value === "string") {
    return JSON.stringify(value);
  }
  if (typeof value === "number") {
    if (!Number.isSafeInteger(value)) {
      throw new TuntunClientProtocolError("JSON numbers must be safe integers");
    }
    return JSON.stringify(value);
  }
  if (typeof value !== "object") {
    throw new TuntunClientProtocolError("request body must contain exact JSON values");
  }
  if (seen.has(value)) throw new TuntunClientProtocolError("request body is cyclic");
  seen.add(value);
  let rendered: string;
  if (Array.isArray(value)) {
    rendered = `[${value.map((item) => canonicalJsonValue(item, seen)).join(",")}]`;
  } else {
    if (!isPlainObject(value)) {
      throw new TuntunClientProtocolError("request body must contain plain JSON objects");
    }
    rendered = `{${Object.keys(value)
      .sort()
      .map(
        (key) =>
          `${JSON.stringify(key)}:${canonicalJsonValue(value[key], seen)}`,
      )
      .join(",")}}`;
  }
  seen.delete(value);
  return rendered;
}

function parseCanonicalObject(value: string): Record<string, unknown> {
  const parsed: unknown = JSON.parse(value);
  if (!isPlainObject(parsed)) {
    throw new TuntunClientProtocolError("mutation payload must be a JSON object");
  }
  return parsed;
}

function isPlainObject(value: unknown): value is Record<string, unknown> {
  if (value === null || typeof value !== "object") return false;
  const prototype = Object.getPrototypeOf(value);
  return prototype === Object.prototype || prototype === null;
}

function encodeUtf8(value: string): Uint8Array {
  return new TextEncoder().encode(value);
}

async function parseSuccess<T>(response: Response): Promise<T> {
  if (response.status === 204) {
    const contentLength = response.headers.get("Content-Length");
    if (contentLength !== null && contentLength !== "0") {
      throw new TuntunClientProtocolError("204 response declared a body");
    }
    return undefined as T;
  }
  return (await readBoundedJson(response)) as T;
}

async function requireLogoutNoContent(response: Response): Promise<void> {
  if (!response.ok) throw await httpError(response);
  if (response.status !== 204) {
    throw new TuntunClientProtocolError("logout response must be 204 No Content");
  }
  const contentLength = response.headers.get("Content-Length");
  if (contentLength !== null && contentLength !== "0") {
    throw new TuntunClientProtocolError("logout response declared a body");
  }
  if (response.body !== null) {
    throw new TuntunClientProtocolError("logout response included a body");
  }
}

async function parseStepUpRequired(response: Response): Promise<StepUpRequired> {
  const value = await readBoundedJson(response);
  if (!isPlainObject(value)) {
    throw new TuntunClientProtocolError("step-up response must be an object");
  }
  const expectedKeys = [
    "code",
    "display_text",
    "idempotency_key",
    "prepared_mutation_id",
    "required_assurance",
  ];
  if (Object.keys(value).sort().join("\0") !== expectedKeys.sort().join("\0")) {
    throw new TuntunClientProtocolError("step-up response shape is invalid");
  }
  const assurance = value.required_assurance;
  if (
    value.code !== "step_up_required" ||
    typeof value.prepared_mutation_id !== "string" ||
    !UUID_VALUE.test(value.prepared_mutation_id) ||
    typeof value.idempotency_key !== "string" ||
    !UUID_VALUE.test(value.idempotency_key) ||
    (assurance !== "confirmed" &&
      assurance !== "pin_verified" &&
      assurance !== "passkey_verified" &&
      assurance !== "recovery_verified") ||
    typeof value.display_text !== "string" ||
    value.display_text.length < 1 ||
    value.display_text.length > 256 ||
    containsControlCharacter(value.display_text)
  ) {
    throw new TuntunClientProtocolError("step-up response fields are invalid");
  }
  return {
    code: "step_up_required",
    prepared_mutation_id: value.prepared_mutation_id,
    idempotency_key: value.idempotency_key,
    required_assurance: assurance,
    display_text: value.display_text,
  };
}

function containsControlCharacter(value: string): boolean {
  return Array.from(value).some((character) => {
    const codePoint = character.codePointAt(0);
    return codePoint !== undefined && (codePoint <= 0x1f || codePoint === 0x7f);
  });
}

async function httpError(response: Response): Promise<TuntunHttpError> {
  let code: string | null = null;
  try {
    const value = await readBoundedJson(response);
    if (
      isPlainObject(value) &&
      typeof value.status === "string" &&
      /^[a-z][a-z0-9_]{0,63}$/.test(value.status)
    ) {
      code = value.status;
    }
  } catch {
    code = null;
  }
  return new TuntunHttpError(response.status, code);
}

async function readBoundedJson(response: Response): Promise<unknown> {
  const contentType = response.headers.get("Content-Type");
  if (contentType === null || contentType.split(";", 1)[0].trim() !== "application/json") {
    throw new TuntunClientProtocolError("response is not canonical JSON");
  }
  const declaredLength = response.headers.get("Content-Length");
  if (declaredLength !== null) {
    if (!/^(0|[1-9][0-9]*)$/.test(declaredLength)) {
      throw new TuntunClientProtocolError("response content length is invalid");
    }
    if (Number(declaredLength) > MAX_RESPONSE_BYTES) {
      throw new TuntunClientProtocolError("response exceeds the fixed byte limit");
    }
  }
  if (response.body === null) {
    throw new TuntunClientProtocolError("JSON response body is absent");
  }
  const reader = response.body.getReader();
  const chunks: Uint8Array[] = [];
  let total = 0;
  while (true) {
    const result = await reader.read();
    if (result.done) break;
    total += result.value.byteLength;
    if (total > MAX_RESPONSE_BYTES) {
      await reader.cancel();
      throw new TuntunClientProtocolError("response exceeds the fixed byte limit");
    }
    chunks.push(result.value);
  }
  if (declaredLength !== null && Number(declaredLength) !== total) {
    throw new TuntunClientProtocolError("response content length does not match body");
  }
  const bytes = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, offset);
    offset += chunk.byteLength;
  }
  let text: string;
  try {
    text = new TextDecoder("utf-8", {fatal: true}).decode(bytes);
  } catch {
    throw new TuntunClientProtocolError("response is not valid UTF-8");
  }
  try {
    return JSON.parse(text) as unknown;
  } catch {
    throw new TuntunClientProtocolError("response JSON is invalid");
  }
}
