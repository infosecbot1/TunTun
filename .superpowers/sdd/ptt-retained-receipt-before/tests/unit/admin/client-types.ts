import {
  type OwnerDownloadArtifact,
  type StepUpRequired,
  TuntunClient,
} from "../../../apps/admin/src/api/client";

declare const client: TuntunClient;
declare const stepUp: (required: StepUpRequired) => Promise<string>;

const preparedMutationId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588c";
const idempotencyKey = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b";

void client.request("GET", "/api/v1/overview");
void client.request("GET", "/api/v1/providers");
void client.request("GET", "/api/v1/budget");
void client.request("GET", "/api/v1/audit", {query: {limit: 25}});
void client.request("GET", "/api/v1/backups", {
  query: {cursor: "curh_v1_AAAAAAAAAAAAAAAA"},
});
void client.request("GET", "/api/v1/backups", {query: {cursor: null}});
void client.request("GET", "/api/v1/memories", {
  query: {
    consent_health: [
      "blocked",
      "current",
      "review_due",
      "stale",
      "unavailable",
    ],
    created_after: "2026-08-27T08:00:00Z",
    created_before: "2026-08-28T08:00:00Z",
    cursor: "cursor_0123456789abcdef",
    expires_before: "2027-08-27T08:00:00Z",
    kinds: ["episodic", "working"],
    limit: 10,
    profile_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f",
    review_before: "2026-09-27T08:00:00Z",
    sensitivity_bands: ["low", "personal"],
    states: ["active", "expired"],
  },
});
// @ts-expect-error Backup pages have a fixed server-side limit.
void client.request("GET", "/api/v1/backups", {query: {limit: 100}});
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
  {
    body: {hard_limit_micros_sgd: 150_000_000},
  },
  stepUp,
);
void client.mutate(
  "PATCH",
  "/api/v1/providers/{provider}",
  {
    body: {desired_provider: {enabled: false}},
    path: {provider: "openai"},
  },
  stepUp,
);
void client.mutate("POST", "/api/v1/privacy/activate", {
  body: {reason_code: "owner_console"},
});
void client.raw("GET", "/api/v1/status/events");
void client.download("/api/v1/downloads/{one_time_token}", {
  path: {one_time_token: "download-token-0000000000000000001"},
});
const artifact: Promise<OwnerDownloadArtifact> = client.downloadArtifact(
  "/api/v1/downloads/{one_time_token}",
  {path: {one_time_token: "download-token-0000000000000000001"}},
);
void artifact;
const authenticated: boolean = client.isAuthenticated();
void authenticated;

declare const downloadedArtifact: OwnerDownloadArtifact;
const closedMediaType: "application/json" | "application/octet-stream" =
  downloadedArtifact.mediaType;
void closedMediaType;
// @ts-expect-error Download metadata is immutable.
downloadedArtifact.filename = "caller-controlled.bin";

// @ts-expect-error Unknown generated routes must not typecheck.
void client.request("GET", "/api/v1/not-a-route");

// @ts-expect-error Query strings are built from typed query objects, not raw path input.
void client.request("GET", "/api/v1/audit?limit=25");

// @ts-expect-error Public request POST is limited to generated step-up protocol routes.
void client.request("POST", "/api/v1/privacy/activate", {
  body: {reason_code: "owner_console"},
});

void client.mutate(
  "DELETE",
  // @ts-expect-error Mutation method must match the generated operation for the route.
  "/api/v1/budget",
  {
    body: {hard_limit_micros_sgd: 150_000_000},
  },
  stepUp,
);

void client.mutate(
  "PATCH",
  // @ts-expect-error Mutation routes must come from the generated operation set.
  "/api/v1/not-a-route",
  {
    body: {hard_limit_micros_sgd: 150_000_000},
  },
  stepUp,
);

void client.mutate(
  "PATCH",
  "/api/v1/budget",
  {
    // @ts-expect-error Caller input must not include mutation-envelope fields.
    body: {hard_limit_micros_sgd: 150_000_000, idempotency_key: idempotencyKey},
  },
  stepUp,
);

// @ts-expect-error Raw GET is only for generated streaming routes.
void client.raw("GET", "/api/v1/overview");

// @ts-expect-error One-time downloads use the bounded download API, not raw.
void client.raw("GET", "/api/v1/downloads/{one_time_token}", {
  path: {one_time_token: "download-token-0000000000000000001"},
});
