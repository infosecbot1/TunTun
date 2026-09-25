import type {ManagementViews} from "../../../apps/admin/src/api/owner-console-client";

export function staleBudgetView(): ManagementViews["budget"] {
  return ownerBudgetView({
    spent_micros_sgd: 80_000_000, reserved_micros_sgd: 5_000_000,
    projected_micros_sgd: 85_000_000, pricing_state: "stale",
    provider_review_state: "stale", state: "unavailable",
  });
}

export function staleProviderListView(): ManagementViews["providers"] {
  const data = ownerProviderView();
  const expired = "2026-08-27T08:00:00Z";
  data.providers = data.providers.map((provider) => provider.provider === "qwen" ? provider : {
    ...provider, availability: "blocked",
    review: provider.review === null ? null : {...provider.review, state: "stale", expires_at: expired},
    routes: provider.routes.map((route) => ({
      ...route, availability: "blocked", review_state: "stale",
      pricing: {...route.pricing, state: "stale", expires_at: expired},
      activation: route.purpose === "cloud_reasoning" ? route.activation
        : {state: "missing", issued_at: null, expires_at: null},
    })),
  });
  return data;
}

export function ownerBudgetView(
  overrides: Partial<ManagementViews["budget"]> = {},
): ManagementViews["budget"] {
  return {
    generated_at: "2026-08-27T09:00:00Z",
    month_key: "2026-08",
    timezone: "Asia/Singapore",
    soft_limit_micros_sgd: 100_000_000,
    hard_limit_micros_sgd: 150_000_000,
    spent_micros_sgd: 30_000_000,
    reserved_micros_sgd: 5_000_000,
    projected_micros_sgd: 35_000_000,
    accounting_state: "recorded",
    freeze: {state: "none", reason_code: null, recorded_at: null},
    state: "ok",
    provider_review_state: "current",
    pricing_state: "current",
    updated_at: null,
    ...overrides,
  };
}

export function ownerProviderView(qwenEnabled = false): ManagementViews["providers"] {
  const routes = [
    ["cloud_stt", "stt", "gpt-transcribe"],
    ["cloud_reasoning", "llm", "gpt-5.6-sol"],
    ["cloud_tts", "tts", "tts-1"],
  ] as const;
  return {
    generated_at: "2026-08-27T09:00:00Z",
    runtime_identity_observed_at: "2026-08-27T09:00:00Z",
    fx: {
      state: "current",
      fx_version: "fx-2026-08",
      effective_at: "2026-08-27T00:00:00Z",
      expires_at: "2026-09-26T00:00:00Z",
      source_sha256: "f".repeat(64),
      micros_sgd_per_usd: 1_350_000,
    },
    providers: [
      {
        provider: "openai",
        configuration_enabled: null,
        toggle_supported: false,
        availability: "ready",
        review: {
          state: "current",
          reviewed_at: "2026-08-27T00:00:00Z",
          expires_at: "2026-09-26T00:00:00Z",
          source_sha256: "d".repeat(64),
          dashboard_sha256: "e".repeat(64),
          hard_limit_micros_usd: 100_000_000,
        },
        routes: routes.map(([purpose, category, model], index) => ({
          purpose,
          category,
          model,
          availability: "ready" as const,
          review_state: "current" as const,
          pricing: {
            state: "current" as const,
            pricing_version: `route-price-${index + 1}`,
            effective_at: "2026-08-27T00:00:00Z",
            expires_at: "2026-09-26T00:00:00Z",
            source_sha256: String(index + 1).repeat(64),
          },
          activation: purpose === "cloud_reasoning"
            ? {state: "not_required" as const, issued_at: null, expires_at: null}
            : {
                state: "current" as const,
                issued_at: "2026-08-27T08:59:00Z",
                expires_at: "2026-08-27T09:04:00Z",
              },
        })),
        updated_at: null,
      },
      {
        provider: "qwen",
        configuration_enabled: qwenEnabled,
        toggle_supported: true,
        availability: qwenEnabled ? "unavailable" : "disabled",
        review: null,
        routes: [],
        updated_at: null,
      },
    ],
  };
}
