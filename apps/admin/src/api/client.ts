import {parseCanonicalJson} from "./bounded-json";
import type {components, paths} from "./generated/admin-v1";

const MAX_RESPONSE_BYTES = 1024 * 1024;
const MAX_PROOF_BODY_BYTES = 1024 * 1024;
const MAX_DOWNLOAD_BYTES = 512 * 1024 * 1024;
const MAX_PROOF_URL_BYTES = 8 * 1024;
const DEFAULT_REQUEST_TIMEOUT_MS = 10_000;
const MIN_REQUEST_TIMEOUT_MS = 100;
const MAX_REQUEST_TIMEOUT_MS = 30_000;
const DEFAULT_DOWNLOAD_TIMEOUT_MS = 600_000;
const MIN_DOWNLOAD_TIMEOUT_MS = 100;
const MAX_DOWNLOAD_TIMEOUT_MS = 600_000;
const REQUEST_TIMEOUT_MESSAGE = "request timed out; session is cleared";
const DOWNLOAD_TIMEOUT_MESSAGE = "download timed out; session is cleared";
const OPAQUE_VALUE = /^[\x21-\x7e]{43,512}$/;
const UUID_VALUE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
const VISIBLE_ASCII = /^[\x21-\x7e]+$/;
const ONE_TIME_TOKEN_VALUE = /^[A-Za-z0-9_-]{32,512}$/;

const DOWNLOAD_ACCEPT_HEADER = "application/json, application/octet-stream";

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

const OWNER_JSON_GET_PATHS = [
  "/api/v1/capabilities",
  "/api/v1/credentials/passkeys",
  "/api/v1/overview",
  "/api/v1/profiles",
  "/api/v1/profiles/{profile_id}",
  "/api/v1/profiles/{profile_id}/consents",
  "/api/v1/identity/enrollments/{enrollment_id}",
  "/api/v1/memories",
  "/api/v1/memories/{memory_id}",
  "/api/v1/approvals",
  "/api/v1/providers",
  "/api/v1/budget",
  "/api/v1/reachy",
  "/api/v1/offline",
  "/api/v1/privacy",
  "/api/v1/access",
  "/api/v1/audit",
  "/api/v1/backups",
  "/api/v1/search",
  "/api/v1/search/status",
] as const satisfies ReadonlyArray<OwnerJsonReadPath>;

const OWNER_RAW_GET_PATHS = [
  "/api/v1/status/events",
] as const satisfies ReadonlyArray<OwnerRawGetPath>;

const OWNER_DOWNLOAD_PATHS = [
  "/api/v1/downloads/{one_time_token}",
] as const satisfies ReadonlyArray<OwnerDownloadPath>;

const OWNER_DIRECT_MUTATION_ROUTES = {
  DELETE: [],
  PATCH: [],
  POST: ["/api/v1/privacy/activate"],
  PUT: [],
} as const satisfies {
  readonly [M in OwnerMutationMethod]: ReadonlyArray<OwnerDirectMutationPathFor<M>>;
};

const OWNER_STEP_UP_MUTATION_ROUTES = {
  DELETE: [
    "/api/v1/credentials/passkeys/{credential_id}",
    "/api/v1/profiles/{profile_id}",
    "/api/v1/profiles/{profile_id}/consents/{purpose}",
    "/api/v1/identity/enrollments/{enrollment_id}",
    "/api/v1/memories/{memory_id}",
  ],
  PATCH: [
    "/api/v1/profiles/{profile_id}",
    "/api/v1/memories/{memory_id}",
    "/api/v1/providers/{provider}",
    "/api/v1/budget",
    "/api/v1/access",
  ],
  POST: [
    "/api/v1/credentials/passkeys/registration/options",
    "/api/v1/credentials/passkeys/registration/verify",
    "/api/v1/credentials/recovery-codes",
    "/api/v1/profiles",
    "/api/v1/profiles/{profile_id}/consents",
    "/api/v1/profiles/{profile_id}/exports",
    "/api/v1/identity/enrollments",
    "/api/v1/memories/{memory_id}/expire",
    "/api/v1/memories/exports",
    "/api/v1/approvals/{approval_id}/approve",
    "/api/v1/approvals/{approval_id}/edit-approve",
    "/api/v1/approvals/{approval_id}/reject",
    "/api/v1/providers/{provider}/review",
    "/api/v1/reachy/gestures/{gesture}/test",
    "/api/v1/offline/prompts/test",
    "/api/v1/privacy/deactivate",
    "/api/v1/audit/verify",
    "/api/v1/audit/exports",
    "/api/v1/backups",
    "/api/v1/backups/{backup_id}/verify",
    "/api/v1/backups/{backup_id}/restore",
  ],
  PUT: ["/api/v1/credentials/pin"],
} as const satisfies {
  readonly [M in OwnerMutationMethod]: ReadonlyArray<OwnerStepUpMutationPathFor<M>>;
};

const OWNER_NO_CONTENT_MUTATION_ROUTES = {
  DELETE: [
    "/api/v1/credentials/passkeys/{credential_id}",
    "/api/v1/identity/enrollments/{enrollment_id}",
    "/api/v1/memories/{memory_id}",
  ],
  PATCH: [],
  POST: [],
  PUT: [],
} as const satisfies {
  readonly [M in OwnerMutationMethod]: ReadonlyArray<OwnerNoContentMutationPathFor<M>>;
};

const OWNER_JSON_GET_PATH_SET: ReadonlySet<string> = new Set(OWNER_JSON_GET_PATHS);
const OWNER_RAW_GET_PATH_SET: ReadonlySet<string> = new Set(OWNER_RAW_GET_PATHS);
const OWNER_DOWNLOAD_PATH_SET: ReadonlySet<string> = new Set(OWNER_DOWNLOAD_PATHS);
const OWNER_STEP_UP_MUTATION_ROUTE_SETS: Readonly<Record<OwnerMutationMethod, ReadonlySet<string>>> = {
  DELETE: new Set(OWNER_STEP_UP_MUTATION_ROUTES.DELETE),
  PATCH: new Set(OWNER_STEP_UP_MUTATION_ROUTES.PATCH),
  POST: new Set(OWNER_STEP_UP_MUTATION_ROUTES.POST),
  PUT: new Set(OWNER_STEP_UP_MUTATION_ROUTES.PUT),
};
const OWNER_DIRECT_MUTATION_ROUTE_SETS: Readonly<Record<OwnerMutationMethod, ReadonlySet<string>>> = {
  DELETE: new Set(OWNER_DIRECT_MUTATION_ROUTES.DELETE),
  PATCH: new Set(OWNER_DIRECT_MUTATION_ROUTES.PATCH),
  POST: new Set(OWNER_DIRECT_MUTATION_ROUTES.POST),
  PUT: new Set(OWNER_DIRECT_MUTATION_ROUTES.PUT),
};
const OWNER_NO_CONTENT_MUTATION_ROUTE_SETS: Readonly<Record<OwnerMutationMethod, ReadonlySet<string>>> = {
  DELETE: new Set(OWNER_NO_CONTENT_MUTATION_ROUTES.DELETE),
  PATCH: new Set(OWNER_NO_CONTENT_MUTATION_ROUTES.PATCH),
  POST: new Set(OWNER_NO_CONTENT_MUTATION_ROUTES.POST),
  PUT: new Set(OWNER_NO_CONTENT_MUTATION_ROUTES.PUT),
};

const OWNER_PATH_PARAMETER_RULES = {
  "/api/v1/credentials/passkeys/{credential_id}": {credential_id: "uuid"},
  "/api/v1/profiles/{profile_id}": {profile_id: "uuid"},
  "/api/v1/profiles/{profile_id}/consents": {profile_id: "uuid"},
  "/api/v1/profiles/{profile_id}/consents/{purpose}": {
    profile_id: "uuid",
    purpose: "slug",
  },
  "/api/v1/profiles/{profile_id}/exports": {profile_id: "uuid"},
  "/api/v1/identity/enrollments/{enrollment_id}": {enrollment_id: "uuid"},
  "/api/v1/memories/{memory_id}": {memory_id: "memory_handle"},
  "/api/v1/memories/{memory_id}/expire": {memory_id: "memory_handle"},
  "/api/v1/approvals/{approval_id}/approve": {approval_id: "approval_handle"},
  "/api/v1/approvals/{approval_id}/edit-approve": {approval_id: "approval_handle"},
  "/api/v1/approvals/{approval_id}/reject": {approval_id: "approval_handle"},
  "/api/v1/providers/{provider}": {provider: "provider"},
  "/api/v1/providers/{provider}/review": {provider: "provider"},
  "/api/v1/reachy/gestures/{gesture}/test": {gesture: "gesture"},
  "/api/v1/backups/{backup_id}/verify": {backup_id: "backup_handle"},
  "/api/v1/backups/{backup_id}/restore": {backup_id: "backup_handle"},
  "/api/v1/downloads/{one_time_token}": {one_time_token: "one_time_token"},
} as const satisfies {
  readonly [P in OwnerPathWithPathParameters]: PathParameterRuleMapFor<P>;
};

const OWNER_READ_QUERY_PARAMETERS = {
  "/api/v1/backups": {
    cursor: {kind: "cursor"},
  },
  "/api/v1/profiles": {
    active: {kind: "boolean"},
    cursor: {kind: "cursor"},
    limit: {kind: "limit", minimum: 1, maximum: 100},
    profile_class: {kind: "token", maximumLength: 64},
  },
  "/api/v1/memories": {
    consent_health: {kind: "list", maximumItems: 5, itemMaximumLength: 64},
    created_after: {kind: "date_time"},
    created_before: {kind: "date_time"},
    cursor: {kind: "cursor"},
    expires_before: {kind: "date_time"},
    kinds: {kind: "list", maximumItems: 7, itemMaximumLength: 64},
    limit: {kind: "limit", minimum: 1, maximum: 100},
    profile_id: {kind: "uuid"},
    review_before: {kind: "date_time"},
    sensitivity_bands: {kind: "list", maximumItems: 3, itemMaximumLength: 64},
    states: {kind: "list", maximumItems: 4, itemMaximumLength: 64},
  },
  "/api/v1/approvals": {
    cursor: {kind: "cursor"},
    kind: {kind: "token", maximumLength: 64},
    limit: {kind: "limit", minimum: 1, maximum: 100},
    risk: {kind: "token", maximumLength: 64},
    state: {kind: "token", maximumLength: 64},
  },
  "/api/v1/audit": {
    categories: {kind: "list", maximumItems: 11, itemMaximumLength: 64},
    cursor: {kind: "cursor"},
    limit: {kind: "limit", minimum: 1, maximum: 100},
    occurred_after: {kind: "date_time"},
    occurred_before: {kind: "date_time"},
    outcomes: {kind: "list", maximumItems: 6, itemMaximumLength: 64},
  },
  "/api/v1/search": {
    limit: {kind: "limit", minimum: 1, maximum: 20},
    query: {kind: "token", maximumLength: 64},
  },
} as const satisfies Partial<Record<OwnerJsonReadPath, QueryParameterSpec>>;

const STEP_UP_PROTOCOL_BODY_SPECS = {
  "POST /api/v1/auth/step-up/confirmation": {
    required: ["prepared_mutation_id", "idempotency_key", "response"],
    optional: [],
    fields: {
      prepared_mutation_id: "uuid",
      idempotency_key: "uuid",
      response: "confirmation",
    },
  },
  "POST /api/v1/auth/step-up/pin": {
    required: ["prepared_mutation_id", "idempotency_key", "pin"],
    optional: [],
    fields: {
      prepared_mutation_id: "uuid",
      idempotency_key: "uuid",
      pin: "pin",
    },
  },
  "POST /api/v1/auth/step-up/passkey/options": {
    required: ["prepared_mutation_id", "idempotency_key"],
    optional: [],
    fields: {
      prepared_mutation_id: "uuid",
      idempotency_key: "uuid",
    },
  },
  "POST /api/v1/auth/step-up/passkey/verify": {
    required: ["prepared_mutation_id", "idempotency_key", "assertion"],
    optional: [],
    fields: {
      prepared_mutation_id: "uuid",
      idempotency_key: "uuid",
      assertion: "json_object",
    },
  },
} as const satisfies Record<RegisteredStepUpRouteKey, BodySpec>;

const MUTATION_PAYLOAD_SPECS = {
  "POST /api/v1/credentials/passkeys/registration/options": {
    required: ["capability"],
    optional: [],
    fields: {capability: "owner_credential_capability"},
  },
  "POST /api/v1/credentials/passkeys/registration/verify": {
    required: ["attestation"],
    optional: [],
    fields: {attestation: "json_object"},
  },
  "DELETE /api/v1/credentials/passkeys/{credential_id}": {
    required: [],
    optional: [],
    fields: {},
  },
  "PUT /api/v1/credentials/pin": {
    required: ["pin"],
    optional: [],
    fields: {pin: "pin"},
  },
  "POST /api/v1/credentials/recovery-codes": {
    required: [],
    optional: [],
    fields: {},
  },
  "POST /api/v1/profiles": {
    required: ["desired_profile"],
    optional: [],
    fields: {desired_profile: "json_object"},
  },
  "PATCH /api/v1/profiles/{profile_id}": {
    required: ["desired_profile"],
    optional: [],
    fields: {desired_profile: "json_object"},
  },
  "DELETE /api/v1/profiles/{profile_id}": {
    required: ["exact_label"],
    optional: [],
    fields: {exact_label: "exact_label"},
  },
  "POST /api/v1/profiles/{profile_id}/consents": {
    required: ["desired_consent"],
    optional: [],
    fields: {desired_consent: "json_object"},
  },
  "DELETE /api/v1/profiles/{profile_id}/consents/{purpose}": {
    required: ["desired_consent"],
    optional: [],
    fields: {desired_consent: "json_object"},
  },
  "POST /api/v1/profiles/{profile_id}/exports": {
    required: ["exact_label", "desired_export"],
    optional: [],
    fields: {
      exact_label: "exact_label",
      desired_export: "profile_export",
    },
  },
  "POST /api/v1/identity/enrollments": {
    required: ["profile_id", "modality"],
    optional: ["reenrollment_days"],
    fields: {
      profile_id: "uuid",
      modality: "token",
      reenrollment_days: "reenrollment_days",
    },
  },
  "DELETE /api/v1/identity/enrollments/{enrollment_id}": {
    required: [],
    optional: [],
    fields: {},
  },
  "PATCH /api/v1/memories/{memory_id}": {
    required: [],
    optional: ["expires_at", "review_at"],
    fields: {
      expires_at: "date_time",
      review_at: "date_time",
    },
  },
  "DELETE /api/v1/memories/{memory_id}": {
    required: [],
    optional: [],
    fields: {},
  },
  "POST /api/v1/memories/{memory_id}/expire": {
    required: [],
    optional: [],
    fields: {},
  },
  "POST /api/v1/memories/exports": {
    required: ["memory_handle"],
    optional: ["format"],
    fields: {
      memory_handle: "memory_handle",
      format: "token",
    },
  },
  "POST /api/v1/approvals/{approval_id}/approve": {
    required: ["desired_decision"],
    optional: [],
    fields: {desired_decision: "json_object"},
  },
  "POST /api/v1/approvals/{approval_id}/edit-approve": {
    required: ["desired_edit"],
    optional: [],
    fields: {desired_edit: "json_object"},
  },
  "POST /api/v1/approvals/{approval_id}/reject": {
    required: ["desired_decision"],
    optional: [],
    fields: {desired_decision: "json_object"},
  },
  "PATCH /api/v1/providers/{provider}": {
    required: ["desired_provider"],
    optional: [],
    fields: {desired_provider: "json_object"},
  },
  "POST /api/v1/providers/{provider}/review": {
    required: ["desired_review"],
    optional: [],
    fields: {desired_review: "json_object"},
  },
  "PATCH /api/v1/budget": {
    required: ["hard_limit_micros_sgd"],
    optional: [],
    fields: {hard_limit_micros_sgd: "budget_hard_limit"},
  },
  "POST /api/v1/reachy/gestures/{gesture}/test": {
    required: [],
    optional: [],
    fields: {},
  },
  "POST /api/v1/offline/prompts/test": {
    required: [],
    optional: [],
    fields: {},
  },
  "POST /api/v1/privacy/activate": {
    required: ["reason_code"],
    optional: [],
    fields: {reason_code: "privacy_activation_reason"},
  },
  "POST /api/v1/privacy/deactivate": {
    required: [],
    optional: [],
    fields: {},
  },
  "PATCH /api/v1/access": {
    required: ["desired_access"],
    optional: [],
    fields: {desired_access: "json_object"},
  },
  "POST /api/v1/audit/verify": {
    required: [],
    optional: ["end_audit_handle", "start_audit_handle"],
    fields: {
      end_audit_handle: "audit_handle",
      start_audit_handle: "audit_handle",
    },
  },
  "POST /api/v1/audit/exports": {
    required: ["format"],
    optional: ["end_audit_handle", "start_audit_handle"],
    fields: {
      end_audit_handle: "audit_handle",
      format: "token",
      start_audit_handle: "audit_handle",
    },
  },
  "POST /api/v1/backups": {
    required: ["scope"],
    optional: [],
    fields: {scope: "token"},
  },
  "POST /api/v1/backups/{backup_id}/verify": {
    required: [],
    optional: [],
    fields: {},
  },
  "POST /api/v1/backups/{backup_id}/restore": {
    required: ["exact_label"],
    optional: [],
    fields: {exact_label: "bounded_text"},
  },
} as const satisfies Record<RegisteredDirectMutationRouteKey | RegisteredStepUpMutationRouteKey, BodySpec>;

const OWNER_CREDENTIAL_CAPABILITIES: ReadonlySet<unknown> = new Set([
  "owner_admin",
  "adult_self_consent",
  "profile_persona",
]);
const DOWNLOAD_RESPONSE_MEDIA_TYPES: ReadonlySet<ExpectedResponseBodyMedia> = new Set([
  "application/json",
  "application/octet-stream",
]);

const OWNER_PATH_PARAMETER_RULE_LOOKUP: Partial<
  Record<OwnerApiPath, Readonly<Record<string, PathParameterRule>>>
> = OWNER_PATH_PARAMETER_RULES;
const OWNER_READ_QUERY_PARAMETER_LOOKUP: Partial<
  Record<OwnerJsonReadPath, QueryParameterSpec>
> = OWNER_READ_QUERY_PARAMETERS;

type StripGeneratedSchemaMetadata<T> =
  T extends readonly (infer Item)[]
    ? readonly StripGeneratedSchemaMetadata<Item>[]
    : T extends (infer Item)[]
      ? StripGeneratedSchemaMetadata<Item>[]
      : T extends object
        ? {
            [K in keyof T as K extends "$defs" ? never : K]: StripGeneratedSchemaMetadata<T[K]>;
          }
        : T;
type GeneratedStepUpRequired = StripGeneratedSchemaMetadata<
  components["schemas"]["tuntun_core.api.dtos.StepUpRequiredView"]
>;
type OwnerApiPath = keyof paths & string;
type OwnerMutationMethod = "DELETE" | "PATCH" | "POST" | "PUT";
type MethodKey<M extends OwnerApiMethod> = M extends "DELETE"
  ? "delete"
  : M extends "GET"
    ? "get"
    : M extends "PATCH"
      ? "patch"
      : M extends "POST"
        ? "post"
        : M extends "PUT"
          ? "put"
          : never;
type OperationFor<
  P extends OwnerApiPath,
  M extends OwnerApiMethod,
> = MethodKey<M> extends keyof paths[P] ? NonNullable<paths[P][MethodKey<M>]> : never;
type OwnerRouteForMethod<M extends OwnerApiMethod> = {
  [P in OwnerApiPath]: [OperationFor<P, M>] extends [never] ? never : P;
}[OwnerApiPath];
type RouteParameterNames<P extends string> =
  P extends `${string}{${infer Name}}${infer Tail}` ? Name | RouteParameterNames<Tail> : never;
type OwnerPathWithPathParameters = {
  [P in OwnerApiPath]: RouteParameterNames<P> extends never ? never : P;
}[OwnerApiPath];
type PathParameterRuleMapFor<P extends OwnerApiPath> = Readonly<
  Record<RouteParameterNames<P>, PathParameterRule>
>;
type ResponseMap<Operation> = Operation extends {responses: infer Responses} ? Responses : never;
type JsonSuccessResponse<Operation> =
  Operation extends {responses: infer Responses}
    ? 200 extends keyof Responses
      ? Responses[200] extends {content: {"application/json": infer Body}}
        ? StripGeneratedSchemaMetadata<Body>
        : never
      : never
    : never;
type EventStreamSuccessResponse<Operation> =
  Operation extends {responses: infer Responses}
    ? 200 extends keyof Responses
      ? Responses[200] extends {content: {"text/event-stream": infer Body}}
          ? Body
          : never
      : never
    : never;
type DownloadSuccessResponse<Operation> =
  Operation extends {responses: infer Responses}
    ? 200 extends keyof Responses
      ? Responses[200] extends {content: {"application/octet-stream": infer Body}}
        ? Body
        : never
      : never
    : never;
type OwnerSuccessResponse<Operation> = [JsonSuccessResponse<Operation>] extends [never]
  ? 204 extends keyof ResponseMap<Operation>
    ? void
    : never
  : JsonSuccessResponse<Operation>;
type JsonRequestBody<Operation> =
  Operation extends {requestBody: {content: {"application/json": infer Body}}}
    ? StripGeneratedSchemaMetadata<Body>
    : never;
type PathParameters<Operation> =
  Operation extends {parameters: infer Parameters}
    ? Parameters extends {path?: unknown}
      ? NonNullable<Parameters["path"]>
      : never
    : never;
type QueryParameters<Operation> =
  Operation extends {parameters: infer Parameters}
    ? Parameters extends {query?: unknown}
      ? NonNullable<Parameters["query"]>
      : never
    : never;
type HeaderParameters<Operation> =
  Operation extends {parameters: infer Parameters}
    ? Parameters extends {header?: unknown}
      ? NonNullable<Parameters["header"]>
      : never
    : never;
type HasIdempotencyHeader<Operation> =
  [HeaderParameters<Operation>] extends [never]
    ? false
    : HeaderParameters<Operation> extends {"Idempotency-Key": string}
      ? true
      : false;
type HasStepUpResponse<Operation> = 428 extends keyof ResponseMap<Operation> ? true : false;
type RequestOptions<Operation> =
  ([PathParameters<Operation>] extends [never]
    ? {path?: never}
    : {path: PathParameters<Operation>}) &
  ([QueryParameters<Operation>] extends [never]
    ? {query?: never}
    : {query?: QueryParameters<Operation>}) &
  ([JsonRequestBody<Operation>] extends [never]
    ? {body?: never}
    : {body: JsonRequestBody<Operation>});
type MutationPayload<Body> = Body extends Record<string, unknown>
  ? Omit<Body, "idempotency_key" | "step_up_grant_id"> & {
      idempotency_key?: never;
      step_up_grant_id?: never;
    }
  : never;
type MutationOptions<Operation> =
  ([PathParameters<Operation>] extends [never]
    ? {path?: never}
    : {path: PathParameters<Operation>}) &
  ([QueryParameters<Operation>] extends [never]
    ? {query?: never}
    : {query?: QueryParameters<Operation>}) &
  {body: MutationPayload<JsonRequestBody<Operation>>};
type OwnerJsonReadPath = {
  [P in OwnerRouteForMethod<"GET">]: [JsonSuccessResponse<OperationFor<P, "GET">>] extends [never]
    ? never
    : P;
}[OwnerRouteForMethod<"GET">];
type OwnerRawGetPath = {
  [P in OwnerRouteForMethod<"GET">]: [EventStreamSuccessResponse<OperationFor<P, "GET">>] extends [never]
    ? never
    : P;
}[OwnerRouteForMethod<"GET">];
type OwnerJsonReadPathWithQuery = {
  [P in OwnerJsonReadPath]: [QueryParameters<OperationFor<P, "GET">>] extends [never]
    ? never
    : P;
}[OwnerJsonReadPath];
type OwnerDownloadPath = {
  [P in OwnerRouteForMethod<"GET">]: [DownloadSuccessResponse<OperationFor<P, "GET">>] extends [never]
    ? never
    : P;
}[OwnerRouteForMethod<"GET">];
type OwnerMutationPathFor<M extends OwnerMutationMethod> = {
  [P in OwnerRouteForMethod<M>]: HasIdempotencyHeader<OperationFor<P, M>> extends true
    ? P
    : never;
}[OwnerRouteForMethod<M>];
type OwnerStepUpMutationPathFor<M extends OwnerMutationMethod> = {
  [P in OwnerMutationPathFor<M>]: HasStepUpResponse<OperationFor<P, M>> extends true
    ? P
    : never;
}[OwnerMutationPathFor<M>];
type OwnerNoContentMutationPathFor<M extends OwnerMutationMethod> = {
  [P in OwnerMutationPathFor<M>]: 204 extends keyof ResponseMap<OperationFor<P, M>>
    ? P
    : never;
}[OwnerMutationPathFor<M>];
type OwnerDirectMutationPathFor<M extends OwnerMutationMethod> = {
  [P in OwnerMutationPathFor<M>]: HasStepUpResponse<OperationFor<P, M>> extends true
    ? never
    : P;
}[OwnerMutationPathFor<M>];
type PathParameterRule =
  | "approval_handle"
  | "backup_handle"
  | "gesture"
  | "memory_handle"
  | "one_time_token"
  | "provider"
  | "slug"
  | "uuid";
type QueryScalarKind = "boolean" | "cursor" | "date_time" | "limit" | "token" | "uuid";
type QueryParameterSpec = Readonly<
  Record<
    string,
    | Readonly<{kind: "list"; maximumItems: number; itemMaximumLength: number}>
    | Readonly<{kind: "limit"; minimum: number; maximum: number}>
    | Readonly<{kind: Exclude<QueryScalarKind, "limit">; maximumLength?: number}>
  >
>;
type BodyFieldRule =
  | "audit_handle"
  | "backup_handle"
  | "bounded_text"
  | "budget_hard_limit"
  | "confirmation"
  | "date_time"
  | "exact_label"
  | "json_object"
  | "memory_handle"
  | "owner_credential_capability"
  | "pin"
  | "privacy_activation_reason"
  | "profile_export"
  | "reenrollment_days"
  | "token"
  | "uuid";
type BodySpec = Readonly<{
  required: readonly string[];
  optional: readonly string[];
  fields: Readonly<Record<string, BodyFieldRule>>;
}>;
type RegisteredReadPath = (typeof OWNER_JSON_GET_PATHS)[number];
type RegisteredRawPath = (typeof OWNER_RAW_GET_PATHS)[number];
type RegisteredStepUpPath = (typeof STEP_UP_PROTOCOL_PATHS)[number];
type RegisteredLoginPath =
  | "/api/v1/auth/login/passkey/options"
  | "/api/v1/auth/login/passkey/verify";
type OwnerGeneratedRouteKey = {
  [P in OwnerApiPath]: {
    [M in OwnerApiMethod]: [OperationFor<P, M>] extends [never] ? never : `${M} ${P}`;
  }[OwnerApiMethod];
}[OwnerApiPath];
type RegisteredReadRouteKey = `GET ${RegisteredReadPath}`;
type RegisteredRawRouteKey = `GET ${RegisteredRawPath}`;
type RegisteredDownloadPath = (typeof OWNER_DOWNLOAD_PATHS)[number];
type RegisteredDownloadRouteKey = `GET ${RegisteredDownloadPath}`;
type RegisteredStepUpRouteKey = `POST ${RegisteredStepUpPath}`;
type RegisteredLoginRouteKey = `POST ${RegisteredLoginPath}`;
type RegisteredLogoutRouteKey = `POST ${typeof LOGOUT_PROTOCOL_PATH}`;
type RegisteredDirectMutationRouteKey = {
  [M in OwnerMutationMethod]: `${M} ${(typeof OWNER_DIRECT_MUTATION_ROUTES)[M][number]}`;
}[OwnerMutationMethod];
type RegisteredStepUpMutationRouteKey = {
  [M in OwnerMutationMethod]: `${M} ${(typeof OWNER_STEP_UP_MUTATION_ROUTES)[M][number]}`;
}[OwnerMutationMethod];
type OwnerNoContentMutationRouteKey = {
  [M in OwnerMutationMethod]: `${M} ${OwnerNoContentMutationPathFor<M>}`;
}[OwnerMutationMethod];
type RegisteredNoContentMutationRouteKey = {
  [M in OwnerMutationMethod]: `${M} ${(typeof OWNER_NO_CONTENT_MUTATION_ROUTES)[M][number]}`;
}[OwnerMutationMethod];
type HandledAuthenticatedRouteKey =
  | RegisteredReadRouteKey
  | RegisteredRawRouteKey
  | RegisteredDownloadRouteKey
  | RegisteredStepUpRouteKey
  | RegisteredLogoutRouteKey
  | RegisteredDirectMutationRouteKey
  | RegisteredStepUpMutationRouteKey;
type AssertNever<T extends never> = T;

export type OwnerPathParameterRuleCoverageIsComplete = AssertNever<
  Exclude<OwnerPathWithPathParameters, keyof typeof OWNER_PATH_PARAMETER_RULES>
>;
export type OwnerPathParameterRuleCoverageHasNoExtras = AssertNever<
  Exclude<keyof typeof OWNER_PATH_PARAMETER_RULES, OwnerPathWithPathParameters>
>;
export type OwnerReadQueryCoverageIsComplete = AssertNever<
  Exclude<OwnerJsonReadPathWithQuery, keyof typeof OWNER_READ_QUERY_PARAMETERS>
>;
export type OwnerReadQueryCoverageHasNoExtras = AssertNever<
  Exclude<keyof typeof OWNER_READ_QUERY_PARAMETERS, OwnerJsonReadPathWithQuery>
>;
export type OwnerNoContentMutationCoverageIsComplete = AssertNever<
  Exclude<OwnerNoContentMutationRouteKey, RegisteredNoContentMutationRouteKey>
>;
export type OwnerNoContentMutationCoverageHasNoExtras = AssertNever<
  Exclude<RegisteredNoContentMutationRouteKey, OwnerNoContentMutationRouteKey>
>;
export type OwnerGeneratedRouteClassificationIsComplete = AssertNever<
  Exclude<OwnerGeneratedRouteKey, HandledAuthenticatedRouteKey | RegisteredLoginRouteKey>
>;
export type OwnerGeneratedRouteClassificationHasNoExtras = AssertNever<
  Exclude<HandledAuthenticatedRouteKey | RegisteredLoginRouteKey, OwnerGeneratedRouteKey>
>;
export type OwnerReadResponse<P extends OwnerJsonReadPath> = JsonSuccessResponse<
  OperationFor<P, "GET">
>;
export type OwnerRequestResponse<
  M extends "GET" | "POST",
  P extends M extends "GET" ? OwnerJsonReadPath : StepUpProtocolPath,
> = M extends "GET"
  ? P extends OwnerJsonReadPath
    ? OwnerReadResponse<P>
    : never
  : OwnerSuccessResponse<OperationFor<P & OwnerApiPath, M>>;
export type OwnerMutationResponse<
  M extends OwnerMutationMethod,
  P extends OwnerApiPath,
> = OwnerSuccessResponse<OperationFor<P, M>>;
export type OwnerRawGetResponse<P extends OwnerRawGetPath> = EventStreamSuccessResponse<
  OperationFor<P, "GET">
>;
export type OwnerDownloadResponse<P extends OwnerDownloadPath> = DownloadSuccessResponse<
  OperationFor<P, "GET">
>;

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
  credentials: "include" | "omit";
  redirect: "error";
  cache: "no-store";
  referrerPolicy: "no-referrer";
}>;

export type StepUpRequired = Readonly<GeneratedStepUpRequired>;
export type OwnerClientAccessMode = "lan_https" | "loopback";
export type OwnerDownloadArtifact = Readonly<{
  bytes: Uint8Array;
  filename: string;
  mediaType: "application/json" | "application/octet-stream";
}>;

type CommonTuntunClientOptions = Readonly<{
  baseOrigin: string;
  transport: (request: LoopbackTransportRequest) => Promise<Response>;
  idempotencyKey?: () => string;
  onAuthenticationCleared?: () => void;
  requestTimeoutMs?: number;
  downloadTimeoutMs?: number;
}>;

export type LoopbackTuntunClientOptions = CommonTuntunClientOptions &
  Readonly<{
    accessMode?: "loopback";
    token: string;
    proofNonce: string;
    signProof: (input: LoopbackProofInput) => Promise<string>;
    csrfToken?: never;
  }>;

export type LanHttpsTuntunClientOptions = CommonTuntunClientOptions &
  Readonly<{
    accessMode: "lan_https";
    csrfToken: string;
    token?: never;
    proofNonce?: never;
    signProof?: never;
  }>;

export type TuntunClientOptions = LoopbackTuntunClientOptions | LanHttpsTuntunClientOptions;

type LoopbackAuthState = Readonly<{
  mode: "loopback";
  token: string;
  proofNonce: string;
  signProof: (input: LoopbackProofInput) => Promise<string>;
}>;

type LanHttpsAuthState = Readonly<{
  mode: "lan_https";
  csrfToken: string;
}>;

type OwnerAuthState = LanHttpsAuthState | LoopbackAuthState;

type RequestDeadline = Readonly<{
  signal: AbortSignal;
  promise: Promise<never>;
  error: TuntunClientProtocolError;
  clear: () => void;
  timedOut: () => boolean;
}>;

type ResponseHandler<T> = (response: Response, signal: AbortSignal) => Promise<T>;
type RuntimeRequestOptions = Readonly<{
  path?: unknown;
  query?: unknown;
  body?: unknown;
  lastEventId?: unknown;
}>;

type MutationFirstResponse<T> =
  | Readonly<{kind: "success"; value: T}>
  | Readonly<{kind: "step_up"; required: StepUpRequired}>;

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

export function classifyOwnerBaseOrigin(value: string): OwnerClientAccessMode {
  try {
    requireLoopbackOrigin(value);
    return "loopback";
  } catch {
    requireLanHttpsOrigin(value);
    return "lan_https";
  }
}

export class TuntunClient {
  readonly #baseOrigin: string;
  readonly #transport: (request: LoopbackTransportRequest) => Promise<Response>;
  readonly #idempotencyKey: () => string;
  readonly #requestTimeoutMs: number;
  readonly #downloadTimeoutMs: number;
  readonly #onAuthenticationCleared: (() => void) | undefined;
  #auth: OwnerAuthState | null;
  #generation = 0;
  #requestTail: Promise<void> = Promise.resolve();
  #downloadTail: Promise<void> = Promise.resolve();
  #downloadQueueDepth = 0;
  readonly #activeDownloadControllers = new Set<AbortController>();
  readonly #downloadControllersWithHeaders = new Set<AbortController>();
  #logoutPending = false;

  constructor(options: TuntunClientOptions) {
    const accessMode = options.accessMode ?? "loopback";
    this.#baseOrigin =
      accessMode === "lan_https"
        ? requireLanHttpsOrigin(options.baseOrigin)
        : requireLoopbackOrigin(options.baseOrigin);
    if (typeof options.transport !== "function") {
      throw new TypeError("owner client transport must be callable");
    }
    if (options.accessMode === "lan_https") {
      this.#auth = {
        mode: "lan_https",
        csrfToken: requireOpaqueValue(options.csrfToken, "CSRF token"),
      };
    } else {
      if (typeof options.signProof !== "function") {
        throw new TypeError("loopback proof signer must be callable");
      }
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
    if (
      options.onAuthenticationCleared !== undefined &&
      typeof options.onAuthenticationCleared !== "function"
    ) {
      throw new TypeError("authentication observer must be callable");
    }
    this.#transport = options.transport;
    this.#idempotencyKey = options.idempotencyKey ?? (() => crypto.randomUUID());
    this.#onAuthenticationCleared = options.onAuthenticationCleared;
    this.#requestTimeoutMs = requireRequestTimeoutMs(options.requestTimeoutMs);
    this.#downloadTimeoutMs = requireDownloadTimeoutMs(options.downloadTimeoutMs);
  }

  read<P extends OwnerJsonReadPath>(
    path: P,
    options?: RequestOptions<OperationFor<P, "GET">>,
  ): Promise<OwnerReadResponse<P>> {
    return this.request("GET", path, options);
  }

  raw<P extends OwnerRawGetPath>(
    method: "GET",
    path: P,
    options?: RequestOptions<OperationFor<P, "GET">> & {lastEventId?: string},
  ): Promise<Response>;
  raw(
    method: OwnerApiMethod,
    routeTemplate: string,
    options?: RuntimeRequestOptions,
  ): Promise<Response> {
    if (!isOwnerApiMethod(method)) {
      throw new TuntunClientProtocolError("owner API method is not allowed");
    }
    if (method !== "GET") {
      throw new TuntunClientProtocolError("raw requests are read-only");
    }
    if (!OWNER_RAW_GET_PATH_SET.has(routeTemplate)) {
      throw new TuntunClientProtocolError("raw GET route is not allowed");
    }
    const runtimeOptions = requireRuntimeOptions(options);
    if (hasOwn(runtimeOptions, "body")) {
      throw new TuntunClientProtocolError("raw requests are bodyless");
    }
    const path = materializeOwnerApiPath(routeTemplate, runtimeOptions);
    const lastEventId = runtimeOptions.lastEventId;
    return this.#sendParsed(method, path, undefined, {
      Accept: rawAcceptHeaderFor(routeTemplate),
      ...(lastEventId === undefined
        ? {}
        : {"Last-Event-ID": requireSseEventId(lastEventId, "last event id")}),
    }, async (response, signal) => {
      await requireGeneratedSuccessResponse(response, signal, 200, "text/event-stream");
      return response;
    });
  }

  download<P extends OwnerDownloadPath>(
    path: P,
    options: RequestOptions<OperationFor<P, "GET">>,
  ): Promise<Uint8Array> {
    return this.downloadArtifact(path, options).then(({bytes}) => bytes);
  }

  downloadArtifact<P extends OwnerDownloadPath>(
    path: P,
    options: RequestOptions<OperationFor<P, "GET">>,
    downloadOptions?: {signal?: AbortSignal},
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
    const callerSignal = downloadOptions?.signal;
    if (callerSignal !== undefined && !(callerSignal instanceof AbortSignal)) {
      throw new TypeError("download signal must be an AbortSignal");
    }
    const controller = new AbortController();
    let dispatchedLoopback = false;
    let acceptedResponse = false;
    const abort = (): void => {
      const error = new TuntunClientProtocolError("download cancelled");
      // Dispatch consumes nonce authority, even when a transport ignores abort
      // and resolves later. Accepted headers already transferred a fresh nonce.
      if (dispatchedLoopback && !acceptedResponse) this.#clearAuthentication(error);
      controller.abort(error);
    };
    if (callerSignal?.aborted) {
      abort();
      return Promise.reject(requestDeadlineError(controller.signal));
    }
    callerSignal?.addEventListener("abort", abort, {once: true});
    const run = this.#enqueueDownloadOperation(() => {
      if (controller.signal.aborted) return Promise.reject(requestDeadlineError(controller.signal));
      if (this.#logoutPending) return Promise.reject(new TuntunClientProtocolError("owner logout is pending"));
      return this.#downloadArtifactOnce(url, bodyBytes, headers, controller,
        mode => {dispatchedLoopback = mode === "loopback";},
        () => {acceptedResponse = true;});
    });
    // The caller may leave a queued entry promptly; its real completion remains
    // the serialized tail so no successor can bypass a live predecessor.
    const delivery = run.then(artifact => {
      if (controller.signal.aborted) {
        artifact.bytes.fill(0);
        throw requestDeadlineError(controller.signal);
      }
      return artifact;
    });
    return waitForSignalAbort(delivery, controller.signal, artifact => artifact.bytes.fill(0)).finally(() => {
      callerSignal?.removeEventListener("abort", abort);
    });
  }

  request<P extends OwnerJsonReadPath>(
    method: "GET",
    path: P,
    options?: RequestOptions<OperationFor<P, "GET">>,
  ): Promise<OwnerRequestResponse<"GET", P>>;
  request<P extends StepUpProtocolPath>(
    method: "POST",
    path: P,
    options: RequestOptions<OperationFor<P, "POST">>,
  ): Promise<OwnerRequestResponse<"POST", P>>;
  async request(
    method: OwnerApiMethod,
    routeTemplate: string,
    options?: RuntimeRequestOptions,
  ): Promise<unknown> {
    if (!isOwnerApiMethod(method)) {
      throw new TuntunClientProtocolError("owner API method is not allowed");
    }
    const runtimeOptions = requireRuntimeOptions(options);
    if (method === "GET") {
      if (!OWNER_JSON_GET_PATH_SET.has(routeTemplate)) {
        throw new TuntunClientProtocolError("owner API route is not registered");
      }
      if (hasOwn(runtimeOptions, "body")) {
        throw new TuntunClientProtocolError("read requests are bodyless GET");
      }
      if (hasOwn(runtimeOptions, "lastEventId")) {
        throw new TuntunClientProtocolError("SSE resume is only allowed for event streams");
      }
      const path = materializeOwnerApiPath(routeTemplate, runtimeOptions);
      return this.#sendParsed(method, path, undefined, {}, async (response, signal) => {
        await requireGeneratedSuccessResponse(response, signal, 200, "application/json");
        return parseSuccess<unknown>(response, signal);
      });
    }
    if (method === "POST") {
      if (!isStepUpProtocolPath(routeTemplate)) {
        throw new TuntunClientProtocolError("protocol POST route is not allowed");
      }
      if (!hasOwn(runtimeOptions, "body")) {
        throw new TuntunClientProtocolError("protocol POST requests require a body");
      }
      if (hasOwn(runtimeOptions, "lastEventId")) {
        throw new TuntunClientProtocolError("SSE resume is only allowed for event streams");
      }
      const body = runtimeOptions.body;
      if (!isPlainObject(body)) {
        throw new TuntunClientProtocolError("protocol POST body must be a JSON object");
      }
      requireNoServerAuthority(body);
      requireGeneratedBody(
        STEP_UP_PROTOCOL_BODY_SPECS[`POST ${routeTemplate}` as RegisteredStepUpRouteKey],
        body,
      );
      const path = materializeOwnerApiPath(routeTemplate, runtimeOptions);
      return this.#sendParsed(method, path, body, {}, async (response, signal) => {
        await requireGeneratedSuccessResponse(response, signal, 200, "application/json");
        return parseSuccess<unknown>(response, signal);
      });
    }
    if (hasOwn(runtimeOptions, "body")) {
      throw new TuntunClientProtocolError("read requests are bodyless GET");
    }
    throw new TuntunClientProtocolError("read requests are bodyless GET");
  }

  async logout(): Promise<void> {
    this.#logoutPending = true;
    const hasHeaderPendingDownload = Array.from(this.#activeDownloadControllers).some(
      (controller) => !this.#downloadControllersWithHeaders.has(controller),
    );
    if (hasHeaderPendingDownload) {
      this.clear();
    } else {
      this.#abortActiveDownloads(
        new TuntunClientProtocolError("download cancelled for logout"),
      );
    }
    try {
      await this.#sendParsed(
        "POST",
        LOGOUT_PROTOCOL_PATH,
        undefined,
        {},
        requireLogoutNoContent,
      );
    } finally {
      this.clear();
    }
  }

  #sendParsed<T>(
    method: OwnerApiMethod,
    path: string,
    body: unknown,
    additionalHeaders: Readonly<Record<string, string>>,
    handler: ResponseHandler<T>,
  ): Promise<T> {
    const url = requireOwnerApiUrl(this.#baseOrigin, path);
    const bodyBytes = body === undefined ? new Uint8Array() : encodeUtf8(canonicalJson(body));
    requireProofMaterialBounds(url, bodyBytes);
    const headers = requireAdditionalHeaders(additionalHeaders);
    return this.#enqueueRequest(async (deadline) => {
      const response = await this.#rawOnceWithinDeadline(
        method,
        url,
        bodyBytes,
        body !== undefined,
        headers,
        deadline.signal,
      );
      return handler(response, deadline.signal);
    });
  }

  #enqueueRequest<T>(
    operation: (deadline: RequestDeadline) => Promise<T>,
  ): Promise<T> {
    return this.#enqueueOperation(() => this.#runWithDeadline(operation));
  }

  #enqueueOperation<T>(operation: () => Promise<T>): Promise<T> {
    const run = this.#requestTail.then(operation, operation);
    this.#requestTail = run.then(
      () => undefined,
      () => undefined,
    );
    return run;
  }

  #enqueueDownloadOperation<T>(operation: () => Promise<T>): Promise<T> {
    this.#downloadQueueDepth += 1;
    const run =
      this.#downloadQueueDepth === 1
        ? operation()
        : this.#downloadTail.then(operation, operation);
    this.#downloadTail = run.then(
      () => undefined,
      () => undefined,
    ).then(() => {
      this.#downloadQueueDepth -= 1;
    });
    return run;
  }

  async #downloadArtifactOnce(
    url: string,
    bodyBytes: Uint8Array,
    headers: Readonly<Record<string, string>>,
    controller: AbortController,
    onDispatch: (mode: OwnerClientAccessMode) => void,
    onAccepted: () => void,
  ): Promise<OwnerDownloadArtifact> {
    if (this.#auth === null) {
      throw new TuntunClientProtocolError("owner session is cleared");
    }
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
          onAccepted();
        }, onDispatch),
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
        bytes.fill(0);
        throw requestDeadlineError(controller.signal);
      }
      if (generation !== this.#generation) {
        bytes.fill(0);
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
    } finally {
      deadline?.clear();
      this.#activeDownloadControllers.delete(controller);
      this.#downloadControllersWithHeaders.delete(controller);
      if (response !== undefined && !completed) {
        cancelResponseBodyWithoutWaiting(response, controller.signal.reason);
      }
    }
  }

  async #downloadHeadersOnce(
    url: string,
    bodyBytes: Uint8Array,
    headers: Readonly<Record<string, string>>,
    controller: AbortController,
    onAcceptedResponse: (response: Response) => void,
    onDispatch: (mode: OwnerClientAccessMode) => void,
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
            onDispatch,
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
        throw requestDeadlineError(controller.signal);
      }
      return {response, metadata};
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

  async #runWithDeadline<T>(
    operation: (deadline: RequestDeadline) => Promise<T>,
  ): Promise<T> {
    const deadline = createRequestDeadline(this.#requestTimeoutMs);
    try {
      return await Promise.race([operation(deadline), deadline.promise]);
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

  mutate<M extends OwnerMutationMethod, P extends OwnerDirectMutationPathFor<M>>(
    method: M,
    path: P,
    options: MutationOptions<OperationFor<P, M>>,
  ): Promise<OwnerMutationResponse<M, P>>;
  mutate<M extends OwnerMutationMethod, P extends OwnerStepUpMutationPathFor<M>>(
    method: M,
    path: P,
    options: MutationOptions<OperationFor<P, M>>,
    stepUp: (required: StepUpRequired) => Promise<string>,
  ): Promise<OwnerMutationResponse<M, P>>;
  async mutate(
    method: OwnerMutationMethod,
    routeTemplate: string,
    options: RuntimeRequestOptions,
    stepUp?: (required: StepUpRequired) => Promise<string>,
  ): Promise<unknown> {
    if (!isOwnerMutationMethod(method)) {
      throw new TuntunClientProtocolError("owner API method is not allowed");
    }
    const mutationKind = ownerMutationKind(method, routeTemplate);
    if (mutationKind === null) {
      throw new TuntunClientProtocolError("owner API mutation route is not registered");
    }
    if (mutationKind === "step_up" && typeof stepUp !== "function") {
      throw new TypeError("step-up callback must be callable");
    }
    if (mutationKind === "direct" && stepUp !== undefined) {
      throw new TuntunClientProtocolError("mutation route does not use step-up");
    }
    const runtimeOptions = requireRuntimeOptions(options);
    if (hasOwn(runtimeOptions, "lastEventId")) {
      throw new TuntunClientProtocolError("SSE resume is only allowed for event streams");
    }
    if (!hasOwn(runtimeOptions, "body")) {
      throw new TuntunClientProtocolError("mutation requests require a body");
    }
    const payload = runtimeOptions.body;
    if (!isPlainObject(payload)) {
      throw new TuntunClientProtocolError("mutation body must be a JSON object");
    }
    requireNoServerAuthority(payload);
    if ("idempotency_key" in payload || "step_up_grant_id" in payload) {
      throw new TuntunClientProtocolError("mutation envelope fields are client-owned");
    }
    const routeKey = `${method} ${routeTemplate}` as RegisteredDirectMutationRouteKey | RegisteredStepUpMutationRouteKey;
    requireGeneratedBody(MUTATION_PAYLOAD_SPECS[routeKey], payload);
    const path = materializeOwnerApiPath(routeTemplate, runtimeOptions);
    const snapshot = parseCanonicalObject(canonicalJson(payload));
    const idempotencyKey = requireUuid(this.#idempotencyKey(), "idempotency key");
    const headers = {"Idempotency-Key": idempotencyKey};
    const firstBody = {
      ...snapshot,
      idempotency_key: idempotencyKey,
      step_up_grant_id: null,
    };

    if (mutationKind === "direct") {
      return this.#sendParsed(method, path, firstBody, headers, async (response, signal) => {
        await requireGeneratedSuccessResponse(
          response,
          signal,
          generatedMutationSuccessStatus(method, routeTemplate),
          generatedMutationSuccessMedia(method, routeTemplate),
        );
        return parseSuccess<unknown>(response, signal);
      });
    }

    if (typeof stepUp !== "function") {
      throw new TypeError("step-up callback must be callable");
    }
    const first = await this.#sendParsed<MutationFirstResponse<unknown>>(
      method,
      path,
      firstBody,
      headers,
      async (response, signal) => {
        if (response.status !== 428) {
          await requireGeneratedSuccessResponse(
            response,
            signal,
            generatedMutationSuccessStatus(method, routeTemplate),
            generatedMutationSuccessMedia(method, routeTemplate),
          );
          return {kind: "success", value: await parseSuccess<unknown>(response, signal)};
        }
        return {kind: "step_up", required: await parseStepUpRequired(response, signal)};
      },
    );
    if (first.kind === "success") return first.value;

    const {required} = first;
    if (required.idempotency_key !== idempotencyKey) {
      throw new TuntunClientProtocolError("prepared mutation idempotency mismatch");
    }
    const stepUpGrantId = requireUuid(await stepUp(required), "step-up grant id");
    const retryBody = {
      ...snapshot,
      idempotency_key: idempotencyKey,
      step_up_grant_id: stepUpGrantId,
    };
    return this.#sendParsed(method, path, retryBody, headers, async (response, signal) => {
      if (response.status === 428) {
        await readBoundedJson(response, signal);
        throw new TuntunClientProtocolError("prepared mutation changed or expired");
      }
      await requireGeneratedSuccessResponse(
        response,
        signal,
        generatedMutationSuccessStatus(method, routeTemplate),
        generatedMutationSuccessMedia(method, routeTemplate),
      );
      return parseSuccess<unknown>(response, signal);
    });
  }

  clear(): void {
    this.#clearAuthentication(
      new TuntunClientProtocolError("session was cleared during download"),
    );
  }

  #clearAuthentication(reason: TuntunClientProtocolError): void {
    const authenticationChanged = this.#auth !== null;
    this.#generation += 1;
    this.#auth = null;
    this.#abortActiveDownloads(reason);
    if (authenticationChanged) {
      try {
        this.#onAuthenticationCleared?.();
      } catch {
        // Observation cannot replace the authentication-clearing outcome.
      }
    }
  }

  isAuthenticated(): boolean {
    return this.#auth !== null;
  }

  #abortActiveDownloads(reason: TuntunClientProtocolError): void {
    for (const controller of this.#activeDownloadControllers) {
      controller.abort(reason);
    }
  }

  async #rawOnceWithinDeadline(
    method: OwnerApiMethod,
    url: string,
    bodyBytes: Uint8Array,
    hasBody: boolean,
    additionalHeaders: Readonly<Record<string, string>>,
    signal: AbortSignal,
    onAcceptedResponse?: (response: Response) => void,
    onDispatch?: (mode: OwnerClientAccessMode) => void,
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
      const proof = await auth.signProof({
        token: auth.token,
        proofNonce: priorNonce,
        method,
        url,
        body: Uint8Array.from(bodyBytes),
      });
      if (signal.aborted) throw requestDeadlineError(signal);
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
      headers.Authorization = `Tuntun ${auth.token}`;
      headers.DPoP = proof;
    } else {
      headers["X-CSRF-Token"] = auth.csrfToken;
    }
    if (!("Accept" in headers)) headers.Accept = "application/json";
    if (hasBody) headers["Content-Type"] = "application/json";

    if (signal.aborted) throw requestDeadlineError(signal);
    let response: Response;
    try {
      onDispatch?.(auth.mode);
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
      });
    } catch {
      const error = new TuntunClientProtocolError(
        "request outcome is ambiguous; session is cleared",
      );
      this.#clearAuthentication(error);
      throw error;
    }
    if (!(response instanceof Response)) {
      const error = new TuntunClientProtocolError("transport returned an invalid response");
      this.#clearAuthentication(error);
      throw error;
    }
    if (signal.aborted) {
      cancelResponseBodyWithoutWaiting(response, signal.reason);
      throw requestDeadlineError(signal);
    }
    if (generation !== this.#generation) {
      cancelResponseBodyWithoutWaiting(response);
      throw new TuntunClientProtocolError("session was cleared during request");
    }
    if (auth.mode === "loopback") {
      const nextNonce = response.headers.get("DPoP-Nonce");
      if (
        nextNonce === null ||
        !OPAQUE_VALUE.test(nextNonce) ||
        nextNonce === priorNonce
      ) {
        cancelResponseBodyWithoutWaiting(response);
        const error = new TuntunClientProtocolError(
          "server did not provide a fresh proof nonce",
        );
        this.#clearAuthentication(error);
        throw error;
      }
      this.#auth = {...auth, proofNonce: nextNonce};
    }
    onAcceptedResponse?.(response);
    return response;
  }
}

export function browserLoopbackTransport(
  baseOrigin: string,
): (request: LoopbackTransportRequest) => Promise<Response> {
  const transportBaseOrigin = requireLoopbackOrigin(baseOrigin);
  return (request) => browserLoopbackFetch(transportBaseOrigin, request);
}

export function browserLanHttpsTransport(
  baseOrigin: string,
): (request: LoopbackTransportRequest) => Promise<Response> {
  const transportBaseOrigin = requireLanHttpsOrigin(baseOrigin);
  return (request) => browserLanHttpsFetch(transportBaseOrigin, request);
}

async function browserLoopbackFetch(
  baseOrigin: string,
  request: LoopbackTransportRequest,
): Promise<Response> {
  const {headers, url} = requireTransportRequest(baseOrigin, request, "loopback");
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

async function browserLanHttpsFetch(
  baseOrigin: string,
  request: LoopbackTransportRequest,
): Promise<Response> {
  const {headers, url} = requireTransportRequest(baseOrigin, request, "lan_https");
  const body = request.body.byteLength === 0 ? undefined : Uint8Array.from(request.body).buffer;
  return fetch(url, {
    method: request.method,
    headers,
    body,
    signal: request.signal,
    credentials: "include",
    redirect: "error",
    cache: "no-store",
    referrerPolicy: "no-referrer",
  });
}

type TransportAuthMode = "lan_https" | "loopback";

function requireTransportRequest(
  baseOrigin: string,
  request: LoopbackTransportRequest,
  mode: TransportAuthMode,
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
  const headers = requireTransportHeaders(request.headers, request.body.byteLength > 0, mode);
  const expectedCredentials = mode === "lan_https" ? "include" : "omit";
  if (request.credentials !== expectedCredentials) {
    throw new TuntunClientProtocolError("transport credentials are invalid");
  }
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
  mode: TransportAuthMode,
): Record<string, string> {
  if (!isPlainObject(value)) {
    throw new TuntunClientProtocolError("transport headers are invalid");
  }
  let hasAuthorization = false;
  let hasProof = false;
  let hasCsrf = false;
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
    if (name === "X-CSRF-Token") {
      requireOpaqueValue(headerValue, "transport CSRF token");
      hasCsrf = true;
      headers[name] = headerValue;
      continue;
    }
    if (
      name === "Accept" &&
      (headerValue === "application/json" ||
        headerValue === "application/octet-stream" ||
        headerValue === "text/event-stream")
    ) {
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
    if (name === "Last-Event-ID") {
      headers[name] = requireSseEventId(headerValue, "last event id");
      continue;
    }
    throw new TuntunClientProtocolError("transport header is forbidden");
  }
  if (mode === "loopback" && (!hasAuthorization || !hasProof || hasCsrf)) {
    throw new TuntunClientProtocolError("transport authorization is missing");
  }
  if (mode === "lan_https" && (!hasCsrf || hasAuthorization || hasProof)) {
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

function requireLanHttpsOrigin(value: string): string {
  let parsed: URL;
  try {
    parsed = new URL(value);
  } catch {
    throw new TuntunClientProtocolError("LAN HTTPS origin is invalid");
  }
  if (
    parsed.origin !== value ||
    parsed.protocol !== "https:" ||
    parsed.port === "" ||
    parsed.username !== "" ||
    parsed.password !== "" ||
    !isPrivateLanHost(parsed.hostname)
  ) {
    throw new TuntunClientProtocolError(
      "LAN HTTPS origin must be an approved private LAN origin",
    );
  }
  return parsed.origin;
}

export function isPrivateLanHost(hostname: string): boolean {
  const host = hostname.toLowerCase();
  const ipv4 = host.match(/^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$/u);
  if (ipv4 !== null) {
    const octets = ipv4.slice(1).map(Number);
    if (octets.some((octet) => !Number.isInteger(octet) || octet < 0 || octet > 255)) {
      return false;
    }
    const [first, second] = octets;
    return (
      first === 10 ||
      (first === 192 && second === 168) ||
      (first === 172 && second >= 16 && second <= 31)
    );
  }
  return false;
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
    `${parsed.pathname}${parsed.search}` !== path ||
    parsed.href !== `${baseOrigin}${path}`
  ) {
    throw new TuntunClientProtocolError("owner API path is invalid");
  }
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

function requireSseEventId(value: unknown, label: string): string {
  if (
    typeof value !== "string" ||
    value.length < 1 ||
    value.length > 256 ||
    !VISIBLE_ASCII.test(value)
  ) {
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

function requireDownloadTimeoutMs(value: number | undefined): number {
  if (value === undefined) return DEFAULT_DOWNLOAD_TIMEOUT_MS;
  if (
    !Number.isSafeInteger(value) ||
    value < MIN_DOWNLOAD_TIMEOUT_MS ||
    value > MAX_DOWNLOAD_TIMEOUT_MS
  ) {
    throw new TuntunClientProtocolError(
      `download timeout must be between ${MIN_DOWNLOAD_TIMEOUT_MS} and ${MAX_DOWNLOAD_TIMEOUT_MS} ms`,
    );
  }
  return value;
}

function createRequestDeadline(
  timeoutMs: number,
  controller = new AbortController(),
  message = REQUEST_TIMEOUT_MESSAGE,
): RequestDeadline {
  const error = new TuntunClientProtocolError(message);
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

function isOwnerMutationMethod(value: unknown): value is OwnerMutationMethod {
  return value === "DELETE" || value === "PATCH" || value === "POST" || value === "PUT";
}

function ownerMutationKind(
  method: OwnerMutationMethod,
  routeTemplate: string,
): "direct" | "step_up" | null {
  if (OWNER_DIRECT_MUTATION_ROUTE_SETS[method].has(routeTemplate)) return "direct";
  if (OWNER_STEP_UP_MUTATION_ROUTE_SETS[method].has(routeTemplate)) return "step_up";
  return null;
}

function rawAcceptHeaderFor(routeTemplate: string): "text/event-stream" {
  if (routeTemplate === "/api/v1/status/events") return "text/event-stream";
  throw new TuntunClientProtocolError("raw GET route is not allowed");
}

function requireRuntimeOptions(value: unknown): RuntimeRequestOptions {
  if (value === undefined) return {};
  if (!isPlainObject(value)) {
    throw new TuntunClientProtocolError("request options must be a plain object");
  }
  const options: Record<string, unknown> = {};
  for (const [key, item] of Object.entries(value)) {
    if (key !== "path" && key !== "query" && key !== "body" && key !== "lastEventId") {
      throw new TuntunClientProtocolError("request option is not generated");
    }
    options[key] = item;
  }
  return options;
}

function materializeOwnerApiPath(
  routeTemplate: string,
  options: RuntimeRequestOptions,
): string {
  const path = materializeRoutePath(routeTemplate, options.path);
  return appendCanonicalQuery(path, options.query, querySpecFor(routeTemplate));
}

function materializeRoutePath(routeTemplate: string, pathParameters: unknown): string {
  const parameterNames = routeParameterNames(routeTemplate);
  if (parameterNames.length === 0) {
    if (pathParameters !== undefined) {
      throw new TuntunClientProtocolError("path parameters are not generated for this route");
    }
    return routeTemplate;
  }
  if (!isPlainObject(pathParameters)) {
    throw new TuntunClientProtocolError("path parameters are required");
  }
  const actualNames = Object.keys(pathParameters).sort();
  const expectedNames = [...parameterNames].sort();
  if (actualNames.join("\0") !== expectedNames.join("\0")) {
    throw new TuntunClientProtocolError("path parameter set is not generated");
  }
  let materialized = routeTemplate;
  const rules = pathRulesFor(routeTemplate);
  for (const name of parameterNames) {
    materialized = materialized.replace(
      `{${name}}`,
      requirePathSegment(pathParameters[name], name, rules[name]),
    );
  }
  return materialized;
}

function routeParameterNames(routeTemplate: string): string[] {
  return [...routeTemplate.matchAll(/\{([^{}]+)\}/g)].map((match) => match[1]);
}

function pathRulesFor(routeTemplate: string): Readonly<Record<string, PathParameterRule>> {
  const rules = OWNER_PATH_PARAMETER_RULE_LOOKUP[routeTemplate as OwnerApiPath];
  return rules ?? {};
}

function requirePathSegment(
  value: unknown,
  name: string,
  rule: PathParameterRule | undefined,
): string {
  if (typeof value !== "string" || value === "." || value === "..") {
    throw new TuntunClientProtocolError(`path parameter is invalid: ${name}`);
  }
  if (!/^[A-Za-z0-9._~!$&'()*+,;=:@-]+$/.test(value)) {
    throw new TuntunClientProtocolError(`path parameter is invalid: ${name}`);
  }
  if (!pathSegmentMatchesRule(value, rule)) {
    throw new TuntunClientProtocolError(`path parameter is invalid: ${name}`);
  }
  return value;
}

function pathSegmentMatchesRule(value: string, rule: PathParameterRule | undefined): boolean {
  if (rule === undefined || rule === "slug") return /^[a-z][a-z0-9_]{0,63}$/.test(value);
  if (rule === "uuid") return UUID_VALUE.test(value);
  if (rule === "provider") return /^[a-z][a-z0-9_]{0,63}$/.test(value);
  if (rule === "gesture") return value === "nod";
  if (rule === "memory_handle") {
    return (
      /^memh_v1_[A-Za-z0-9_]+$/.test(value) &&
      value.length >= 16 &&
      value.length <= 128
    );
  }
  if (rule === "approval_handle") return /^appr_[A-Za-z0-9_-]{11,123}$/.test(value);
  if (rule === "backup_handle") {
    return /^backh_v1_[A-Za-z0-9_]+$/.test(value) && value.length <= 128;
  }
  if (rule === "one_time_token") return ONE_TIME_TOKEN_VALUE.test(value);
  return false;
}

function querySpecFor(routeTemplate: string): QueryParameterSpec | undefined {
  return OWNER_READ_QUERY_PARAMETER_LOOKUP[routeTemplate as OwnerJsonReadPath];
}

function appendCanonicalQuery(
  path: string,
  query: unknown,
  spec: QueryParameterSpec | undefined,
): string {
  if (query === undefined) return path;
  if (spec === undefined) {
    throw new TuntunClientProtocolError("query parameters are not generated for this route");
  }
  if (!isPlainObject(query)) {
    throw new TuntunClientProtocolError("query parameters must be a plain object");
  }
  const allowed = new Set(Object.keys(spec));
  const parameters = new URLSearchParams();
  for (const key of Object.keys(query).sort()) {
    if (!allowed.has(key)) {
      throw new TuntunClientProtocolError(`query parameter is not registered: ${key}`);
    }
    appendQueryValue(parameters, key, query[key], spec[key]);
  }
  const rendered = parameters.toString();
  return rendered === "" ? path : `${path}?${rendered}`;
}

function appendQueryValue(
  parameters: URLSearchParams,
  key: string,
  value: unknown,
  spec: QueryParameterSpec[string],
): void {
  if (value === null || value === undefined) return;
  if (spec.kind === "list") {
    if (!Array.isArray(value)) {
      throw new TuntunClientProtocolError(`query parameter is invalid: ${key}`);
    }
    if (value.length > spec.maximumItems) {
      throw new TuntunClientProtocolError(`query parameter is invalid: ${key}`);
    }
    const normalized = value.map((item) =>
      requireCanonicalQueryListItem(item, key, spec.itemMaximumLength),
    );
    const unique = new Set(normalized);
    if (unique.size !== normalized.length) {
      throw new TuntunClientProtocolError(`query parameter has duplicate values: ${key}`);
    }
    const ordered = [...unique].sort();
    for (const item of ordered) parameters.append(key, item);
    return;
  }
  if (Array.isArray(value)) {
    throw new TuntunClientProtocolError(`query parameter is invalid: ${key}`);
  }
  appendQueryScalar(parameters, key, value, spec);
}

function appendQueryScalar(
  parameters: URLSearchParams,
  key: string,
  value: unknown,
  spec: Exclude<QueryParameterSpec[string], {kind: "list"}>,
): void {
  if (spec.kind === "boolean") {
    if (typeof value !== "boolean") {
      throw new TuntunClientProtocolError(`query parameter is invalid: ${key}`);
    }
    parameters.append(key, value ? "true" : "false");
    return;
  }
  if (spec.kind === "limit") {
    if (
      typeof value !== "number" ||
      !Number.isSafeInteger(value) ||
      value < spec.minimum ||
      value > spec.maximum
    ) {
      throw new TuntunClientProtocolError(`query parameter is invalid: ${key}`);
    }
    parameters.append(key, String(value));
    return;
  }
  if (spec.kind === "uuid") {
    if (typeof value !== "string" || !UUID_VALUE.test(value)) {
      throw new TuntunClientProtocolError(`query parameter is invalid: ${key}`);
    }
    parameters.append(key, value);
    return;
  }
  if (spec.kind === "date_time") {
    const rendered = requireBoundedQueryString(value, key, 64);
    if (Number.isNaN(Date.parse(rendered))) {
      throw new TuntunClientProtocolError(`query parameter is invalid: ${key}`);
    }
    parameters.append(key, rendered);
    return;
  }
  if (spec.kind === "cursor") {
    parameters.append(key, requireBoundedQueryString(value, key, 512));
    return;
  }
  if (spec.kind === "token") {
    parameters.append(key, requireBoundedQueryString(value, key, spec.maximumLength ?? 128));
    return;
  }
  throw new TuntunClientProtocolError(`query parameter is invalid: ${key}`);
}

function requireCanonicalQueryListItem(
  value: unknown,
  key: string,
  maximumLength: number,
): string {
  const rendered = requireBoundedQueryString(value, key, maximumLength);
  if (rendered.includes(",") || rendered.includes("%")) {
    throw new TuntunClientProtocolError(`query parameter is invalid: ${key}`);
  }
  return rendered;
}

function requireBoundedQueryString(
  value: unknown,
  key: string,
  maximumLength: number,
): string {
  if (
    typeof value !== "string" ||
    value.length === 0 ||
    value.length > maximumLength ||
    containsControlCharacter(value)
  ) {
    throw new TuntunClientProtocolError(`query parameter is invalid: ${key}`);
  }
  return value;
}

function hasOwn(value: object, key: string): boolean {
  return Object.prototype.hasOwnProperty.call(value, key);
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
    if (
      name === "Accept" &&
      (headerValue === DOWNLOAD_ACCEPT_HEADER ||
        headerValue === "application/octet-stream" ||
        headerValue === "text/event-stream")
    ) {
      headers[name] = headerValue;
      continue;
    }
    if (name === "Last-Event-ID") {
      headers[name] = requireSseEventId(headerValue, "last event id");
      continue;
    }
    throw new TuntunClientProtocolError("caller-controlled header is forbidden");
  }
  return headers;
}

function requireGeneratedBody(spec: BodySpec, value: Record<string, unknown>): void {
  const allowed = new Set([...spec.required, ...spec.optional]);
  for (const key of Object.keys(value)) {
    if (!allowed.has(key)) {
      throw new TuntunClientProtocolError(`request body field is not generated: ${key}`);
    }
  }
  for (const key of spec.required) {
    if (!hasOwn(value, key)) {
      throw new TuntunClientProtocolError(`request body field is missing: ${key}`);
    }
  }
  for (const [key, rule] of Object.entries(spec.fields)) {
    if (hasOwn(value, key)) requireBodyField(rule, key, value[key]);
  }
}

function requireBodyField(rule: BodyFieldRule, key: string, value: unknown): void {
  if (rule === "uuid") {
    if (typeof value !== "string" || !UUID_VALUE.test(value)) {
      throw new TuntunClientProtocolError(`request body field is invalid: ${key}`);
    }
    return;
  }
  if (rule === "json_object") {
    if (!isPlainObject(value)) {
      throw new TuntunClientProtocolError(`request body field is invalid: ${key}`);
    }
    return;
  }
  if (rule === "profile_export") {
    if (
      !isPlainObject(value) ||
      Object.keys(value).length !== 2 ||
      !hasOwn(value, "format") ||
      !hasOwn(value, "scope") ||
      value.format !== "ttbk" ||
      value.scope !== "whole_profile"
    ) {
      throw new TuntunClientProtocolError(`request body field is invalid: ${key}`);
    }
    return;
  }
  if (rule === "owner_credential_capability") {
    if (!OWNER_CREDENTIAL_CAPABILITIES.has(value)) {
      throw new TuntunClientProtocolError(`request body field is invalid: ${key}`);
    }
    return;
  }
  if (rule === "confirmation") {
    if (value !== "confirm") {
      throw new TuntunClientProtocolError(`request body field is invalid: ${key}`);
    }
    return;
  }
  if (rule === "pin") {
    if (
      typeof value !== "string" ||
      value.length < 4 ||
      value.length > 128 ||
      containsControlCharacter(value)
    ) {
      throw new TuntunClientProtocolError(`request body field is invalid: ${key}`);
    }
    return;
  }
  if (rule === "budget_hard_limit") {
    if (
      typeof value !== "number" ||
      !Number.isSafeInteger(value) ||
      value < 100_000_000 ||
      value > 150_000_000
    ) {
      throw new TuntunClientProtocolError(`request body field is invalid: ${key}`);
    }
    return;
  }
  if (rule === "reenrollment_days") {
    if (
      typeof value !== "number" ||
      !Number.isSafeInteger(value) ||
      value < 30 ||
      value > 365
    ) {
      throw new TuntunClientProtocolError(`request body field is invalid: ${key}`);
    }
    return;
  }
  if (rule === "date_time") {
    if (
      typeof value !== "string" ||
      value.length === 0 ||
      value.length > 64 ||
      containsControlCharacter(value) ||
      Number.isNaN(Date.parse(value))
    ) {
      throw new TuntunClientProtocolError(`request body field is invalid: ${key}`);
    }
    return;
  }
  if (rule === "memory_handle") {
    if (
      typeof value !== "string" ||
      !/^memh_v1_[A-Za-z0-9_]+$/.test(value) ||
      value.length > 128
    ) {
      throw new TuntunClientProtocolError(`request body field is invalid: ${key}`);
    }
    return;
  }
  if (rule === "audit_handle") {
    if (
      typeof value !== "string" ||
      !/^audh_v1_[A-Za-z0-9_]+$/.test(value) ||
      value.length > 128
    ) {
      throw new TuntunClientProtocolError(`request body field is invalid: ${key}`);
    }
    return;
  }
  if (rule === "backup_handle") {
    if (
      typeof value !== "string" ||
      !/^backh_v1_[A-Za-z0-9_]+$/.test(value) ||
      value.length > 128
    ) {
      throw new TuntunClientProtocolError(`request body field is invalid: ${key}`);
    }
    return;
  }
  if (rule === "bounded_text") {
    if (
      typeof value !== "string" ||
      value.length === 0 ||
      value.length > 512 ||
      containsControlCharacter(value)
    ) {
      throw new TuntunClientProtocolError(`request body field is invalid: ${key}`);
    }
    return;
  }
  if (rule === "exact_label") {
    if (
      typeof value !== "string" ||
      [...value].length === 0 ||
      [...value].length > 128 ||
      containsExactLabelForbiddenCodePoint(value)
    ) {
      throw new TuntunClientProtocolError(`request body field is invalid: ${key}`);
    }
    return;
  }
  if (rule === "token") {
    if (
      typeof value !== "string" ||
      value.length === 0 ||
      value.length > 128 ||
      containsControlCharacter(value)
    ) {
      throw new TuntunClientProtocolError(`request body field is invalid: ${key}`);
    }
    return;
  }
  if (rule === "privacy_activation_reason") {
    if (value !== "owner_console" && value !== "suspected_exposure") {
      throw new TuntunClientProtocolError(`request body field is invalid: ${key}`);
    }
    return;
  }
  throw new TuntunClientProtocolError(`request body field is invalid: ${key}`);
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

function requireProofMaterialBounds(url: string, bodyBytes: Uint8Array): void {
  if (encodeUtf8(url).byteLength > MAX_PROOF_URL_BYTES) {
    throw new TuntunClientProtocolError("request URL exceeds proof bound");
  }
  if (bodyBytes.byteLength > MAX_PROOF_BODY_BYTES) {
    throw new TuntunClientProtocolError("request body exceeds proof bound");
  }
}

type ExpectedResponseBodyMedia =
  | "application/json"
  | "application/octet-stream"
  | "text/event-stream";
type ExpectedSuccessMedia =
  | ExpectedResponseBodyMedia
  | ReadonlySet<ExpectedResponseBodyMedia>
  | "none";

async function requireGeneratedSuccessResponse(
  response: Response,
  signal: AbortSignal,
  expectedStatus: 200 | 204,
  expectedMedia: ExpectedSuccessMedia,
): Promise<void> {
  if (response.status !== expectedStatus) {
    if (response.status < 200 || response.status >= 300) {
      throw await httpError(response, signal);
    }
    throw new TuntunClientProtocolError(
      "response status does not match generated contract",
    );
  }
  if (expectedMedia === "none") {
    const contentLength = response.headers.get("Content-Length");
    if (contentLength !== null && contentLength !== "0") {
      throw new TuntunClientProtocolError("response declared a body");
    }
    if (response.body !== null) {
      throw new TuntunClientProtocolError("response included a body");
    }
    return;
  }
  requireResponseMedia(response, expectedMedia);
}

function requireResponseMedia(
  response: Response,
  expectedMedia: Exclude<ExpectedSuccessMedia, "none">,
): void {
  const contentType = response.headers.get("Content-Type");
  const actualMedia = contentType?.split(";", 1)[0].trim();
  if (
    actualMedia === undefined ||
    (typeof expectedMedia === "string"
      ? actualMedia !== expectedMedia
      : !expectedMedia.has(actualMedia as ExpectedResponseBodyMedia))
  ) {
    throw new TuntunClientProtocolError(
      "response media does not match generated contract",
    );
  }
}

function generatedMutationSuccessStatus(
  method: OwnerMutationMethod,
  routeTemplate: string,
): 200 | 204 {
  if (OWNER_NO_CONTENT_MUTATION_ROUTE_SETS[method].has(routeTemplate)) return 204;
  return 200;
}

function generatedMutationSuccessMedia(
  method: OwnerMutationMethod,
  routeTemplate: string,
): ExpectedSuccessMedia {
  return generatedMutationSuccessStatus(method, routeTemplate) === 204
    ? "none"
    : "application/json";
}

async function parseSuccess<T>(response: Response, signal: AbortSignal): Promise<T> {
  if (response.status === 204) {
    return undefined as T;
  }
  return (await readBoundedJson(response, signal)) as T;
}

async function requireDownloadArtifactHeaders(
  response: Response,
  signal: AbortSignal,
): Promise<Pick<OwnerDownloadArtifact, "filename" | "mediaType">> {
  await requireGeneratedSuccessResponse(
    response,
    signal,
    200,
    DOWNLOAD_RESPONSE_MEDIA_TYPES,
  );
  const contentType = response.headers.get("Content-Type");
  const mediaType = contentType?.split(";", 1)[0].trim();
  if (mediaType !== "application/json" && mediaType !== "application/octet-stream") {
    throw new TuntunClientProtocolError(
      "response media does not match generated contract",
    );
  }
  const disposition = response.headers.get("Content-Disposition");
  const match = /^attachment; filename="([A-Za-z0-9][A-Za-z0-9._-]{0,126})"$/.exec(
    disposition ?? "",
  );
  if (match === null) {
    throw new TuntunClientProtocolError("download filename metadata is invalid");
  }
  return {
    filename: match[1],
    mediaType,
  };
}

async function requireLogoutNoContent(response: Response, signal: AbortSignal): Promise<void> {
  await requireGeneratedSuccessResponse(response, signal, 204, "none");
}

async function parseStepUpRequired(response: Response, signal: AbortSignal): Promise<StepUpRequired> {
  const value = await readBoundedJson(response, signal);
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

function containsExactLabelForbiddenCodePoint(value: string): boolean {
  return Array.from(value).some((character) => {
    const codePoint = character.codePointAt(0);
    return (
      codePoint !== undefined &&
      (codePoint <= 0x1f ||
        (codePoint >= 0x7f && codePoint <= 0x9f) ||
        (codePoint >= 0xd800 && codePoint <= 0xdfff))
    );
  });
}

async function httpError(response: Response, signal: AbortSignal): Promise<TuntunHttpError> {
  let code: string | null = null;
  try {
    const value = await readBoundedJson(response, signal);
    if (
      isPlainObject(value) &&
      typeof value.status === "string" &&
      /^[a-z][a-z0-9_]{0,63}$/.test(value.status)
    ) {
      code = value.status;
    }
  } catch (error: unknown) {
    if (isRequestDeadlineError(error, signal)) throw error;
    code = null;
  }
  return new TuntunHttpError(response.status, code);
}

async function readBoundedJson(response: Response, signal: AbortSignal): Promise<unknown> {
  requireResponseMedia(response, "application/json");
  const bytes = await readBoundedBytes(response, signal, MAX_RESPONSE_BYTES, "response");
  let text: string;
  try {
    text = new TextDecoder("utf-8", {fatal: true}).decode(bytes);
  } catch {
    throw new TuntunClientProtocolError("response is not valid UTF-8");
  }
  try {
    return parseCanonicalJson(text, {
      maxBytes: MAX_RESPONSE_BYTES,
      maxContainers: 4_096,
      maxDepth: 64,
      maxStructureTokens: 16_384,
    });
  } catch (error) {
    if (error instanceof TuntunClientProtocolError) throw error;
    if (error instanceof SyntaxError) {
      throw new TuntunClientProtocolError("response JSON is invalid");
    }
    if (error instanceof Error) {
      throw new TuntunClientProtocolError(error.message);
    }
    throw new TuntunClientProtocolError("response JSON is invalid");
  }
}

async function readBoundedBytes(
  response: Response,
  signal: AbortSignal,
  maximumBytes: number,
  label: "download" | "response",
): Promise<Uint8Array> {
  const declaredLength = response.headers.get("Content-Length");
  if (declaredLength !== null) {
    if (!/^(0|[1-9][0-9]*)$/.test(declaredLength)) {
      throw new TuntunClientProtocolError("response content length is invalid");
    }
    if (Number(declaredLength) > maximumBytes) {
      throw new TuntunClientProtocolError(`${label} exceeds the fixed byte limit`);
    }
  }
  if (response.body === null) {
    throw new TuntunClientProtocolError(`${label} body is absent`);
  }
  const reader = response.body.getReader();
  const chunks: Uint8Array[] = [];
  let total = 0;
  const cancelOnAbort = (): void => {
    cancelReaderWithoutWaiting(reader, requestDeadlineError(signal));
  };
  try {
    if (signal.aborted) {
      cancelOnAbort();
      throw requestDeadlineError(signal);
    }
    signal.addEventListener("abort", cancelOnAbort, {once: true});
    while (true) {
      const result = await readBodyChunk(reader, signal);
      if (result.done) break;
      total += result.value.byteLength;
      if (total > maximumBytes) {
        cancelReaderWithoutWaiting(reader);
        throw new TuntunClientProtocolError(`${label} exceeds the fixed byte limit`);
      }
      chunks.push(result.value);
    }
  } finally {
    signal.removeEventListener("abort", cancelOnAbort);
    try {
      reader.releaseLock();
    } catch {
      // A hostile stream may keep a read pending after cancellation; preserve the primary error.
    }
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
  return bytes;
}

function cancelReaderWithoutWaiting(
  reader: ReadableStreamDefaultReader<Uint8Array>,
  reason?: unknown,
): void {
  try {
    void reader.cancel(reason).catch(() => undefined);
  } catch {
    // Cleanup must never replace the primary protocol or transport failure.
  }
}

function cancelResponseBodyWithoutWaiting(response: Response, reason?: unknown): void {
  if (response.body === null || response.body.locked) return;
  try {
    void response.body.cancel(reason).catch(() => undefined);
  } catch {
    // Cleanup must never replace the primary protocol or transport failure.
  }
}

function waitForSignalAbort<T>(
  operation: Promise<T>, signal: AbortSignal, discard?: (value: T) => void,
): Promise<T> {
  if (signal.aborted) {
    void operation.then(value => discard?.(value), () => undefined);
    return Promise.reject(requestDeadlineError(signal));
  }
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
        if (settled) {discard?.(value); return;}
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
    );
  });
}

async function readBodyChunk(
  reader: ReadableStreamDefaultReader<Uint8Array>,
  signal: AbortSignal,
): Promise<ReadableStreamReadResult<Uint8Array>> {
  if (signal.aborted) throw requestDeadlineError(signal);
  return new Promise<ReadableStreamReadResult<Uint8Array>>((resolve, reject) => {
    let settled = false;
    const abort = (): void => {
      if (settled) return;
      settled = true;
      reject(requestDeadlineError(signal));
    };
    signal.addEventListener("abort", abort, {once: true});
    reader.read().then(
      (result) => {
        if (settled) return;
        settled = true;
        signal.removeEventListener("abort", abort);
        resolve(result);
      },
      (error: unknown) => {
        if (settled) return;
        settled = true;
        signal.removeEventListener("abort", abort);
        reject(error);
      },
    );
  });
}

function requestDeadlineError(signal: AbortSignal): TuntunClientProtocolError {
  const reason: unknown = signal.reason;
  if (reason instanceof TuntunClientProtocolError) return reason;
  return new TuntunClientProtocolError(REQUEST_TIMEOUT_MESSAGE);
}

function isRequestDeadlineError(error: unknown, signal: AbortSignal): boolean {
  const reason: unknown = signal.reason;
  return (
    signal.aborted &&
    (error === reason ||
      (error instanceof TuntunClientProtocolError &&
        error.message === REQUEST_TIMEOUT_MESSAGE))
  );
}
