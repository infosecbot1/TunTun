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

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  window.history.replaceState(null, "", "/");
});

function freshSnapshot(
  overrides: Partial<OwnerConsoleSnapshot> = {},
): OwnerConsoleSnapshot {
  return {
    observedAt: new Date(Date.now() - 1_000).toISOString(),
    validUntil: new Date(Date.now() + 300_000).toISOString(),
    microphone: "wake_phrase_only",
    reachy: "stop_all_ready",
    cloud: "outbound_only",
    privacy: "basic_guard",
    timer: "ready",
    system: "lan_only",
    ...overrides,
  };
}

function expectDisconnectedLedger() {
  const ledger = screen.getByLabelText("Phase 1 status ledger");

  expect(within(ledger).getAllByText("Not verified")).toHaveLength(6);
  expect(screen.getByText("Core not connected")).toBeVisible();
  expect(
    screen.getByRole("button", {name: "Connect Core to activate"}),
  ).toBeDisabled();
}

function unavailableAdminClient() {
  return {
    isAuthenticated: vi.fn(() => true),
    read: vi.fn().mockRejectedValue(new Error("Owner API unavailable")),
  };
}

function neverRead(): AdminClient["read"] {
  return vi.fn(() => new Promise(() => {})) as unknown as AdminClient["read"];
}

function deferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((resolvePromise, rejectPromise) => {
    resolve = resolvePromise;
    reject = rejectPromise;
  });
  return {promise, reject, resolve};
}

function backupPage(
  label: string | null,
  nextCursor: string | null,
  index = 1,
): ManagementViews["backups"] {
  const metadataAvailable = label !== null;
  return {
    items: [
      {
        backup_handle: `backh_v1_backup_${String(index).padStart(4, "0")}`,
        chunk_count_band: metadataAvailable ? "few" : null,
        completed_at: metadataAvailable ? "2026-09-20T09:03:00Z" : null,
        confirmation_label: label,
        created_at: "2026-09-20T09:00:00Z",
        expires_at: null,
        integrity_state: metadataAvailable ? "not_verified" : "unavailable",
        manifest_hash_hex: null,
        size_band: metadataAvailable ? "small" : null,
        state: metadataAvailable ? "available" : "creating",
      },
    ],
    next_cursor: nextCursor,
  };
}

function canonicalJson(value: unknown): string {
  if (
    value === null ||
    typeof value === "boolean" ||
    typeof value === "number" ||
    typeof value === "string"
  ) {
    return JSON.stringify(value);
  }
  if (Array.isArray(value)) {
    return `[${value.map((item) => canonicalJson(item)).join(",")}]`;
  }
  if (typeof value === "object" && value !== null) {
    const record = value as Record<string, unknown>;
    return `{${Object.keys(record)
      .sort()
      .map((key) => `${JSON.stringify(key)}:${canonicalJson(record[key])}`)
      .join(",")}}`;
  }
  throw new TypeError("test fixture must be JSON");
}

function authenticatedSession(): LoopbackSessionView {
  return {
    absolute_expires_at: "2026-09-20T10:00:00Z",
    access_mode: "loopback",
    csrf_token: null,
    idle_expires_at: "2026-09-20T09:30:00Z",
    loopback_token: "t".repeat(43),
    proof_nonce: "n".repeat(43),
  };
}

function readOnlyCapabilities(
  overrides: Partial<OwnerConsoleCapabilitiesView> = {},
): OwnerConsoleCapabilitiesView {
  return {
    access_mode: "loopback",
    event_stream_paths: [],
    feature_manifest_available: false,
    generated_at: "2026-08-27T09:00:00Z",
    lan_https_available: false,
    mutation_paths: [],
    owner_search_available: true,
    read_paths: ["/api/v1/capabilities", "/api/v1/overview", "/api/v1/search"],
    ...overrides,
  };
}

function writeCapabilities(
  mutationPaths: OwnerConsoleCapabilitiesView["mutation_paths"],
  eventStreamPaths: OwnerConsoleCapabilitiesView["event_stream_paths"] = [
    "/api/v1/status/events",
  ],
): OwnerConsoleCapabilitiesView {
  return readOnlyCapabilities({
    event_stream_paths: eventStreamPaths,
    lan_https_available: mutationPaths.includes("/api/v1/access"),
    mutation_paths: mutationPaths,
  });
}

function pendingApprovalViews(): Partial<ManagementViews> {
  return {
    approvals: {
      items: [
        {
          approval_id: "appr_unit_test_00001",
          consent_health: "ok",
          count_impact: "single",
          created_at: "2026-08-27T09:00:00Z",
          expires_at: "2026-08-27T10:00:00Z",
          kind: "memory",
          requires_step_up: true,
          reviewed_at: null,
          risk: "low",
          sensitivity: "low",
          state: "pending",
          storage_impact: "low",
          summary: "Approve server-prepared unit test action",
        },
      ],
      next_cursor: null,
    },
  };
}

function privacyAccessViews(): Partial<ManagementViews> {
  return {
    access: {
      access_mode: "loopback",
      lan_https: null,
      updated_at: "2026-08-27T09:00:00Z",
    },
    privacy: {
      edge_acknowledged: false,
      local_authority_closed: false,
      missing_acknowledgements: [],
      privacy_effects: [],
      state: "inactive",
      updated_at: "2026-08-27T09:00:00Z",
    },
  };
}

describe("App", () => {
  it("labels only numeric RFC1918 addresses as paired LAN origins", () => {
    expect(classifyRouteOrigin("192.168.1.8")).toBe("paired LAN");
    expect(classifyRouteOrigin("10.20.30.40")).toBe("paired LAN");
    expect(classifyRouteOrigin("172.31.255.254")).toBe("paired LAN");
    expect(classifyRouteOrigin("reachy.local")).toBe("unverified origin");
    expect(classifyRouteOrigin("tuntun.lan")).toBe("unverified origin");
    expect(classifyRouteOrigin("172.32.0.1")).toBe("unverified origin");
  });

  it("renders a fail-closed preview when Core has not supplied evidence", () => {
    render(<App />);
    const ledger = screen.getByLabelText("Phase 1 status ledger");

    expect(screen.getByRole("heading", {name: "Tuntun owner console"})).toBeVisible();
    expect(screen.getByRole("navigation", {name: "Owner console"})).toBeVisible();
    expect(screen.getByRole("link", {name: "Home"})).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(within(ledger).getByRole("heading", {name: "Microphone"})).toBeVisible();
    expect(within(ledger).getByRole("heading", {name: "Reachy"})).toBeVisible();
    expect(within(ledger).getByRole("heading", {name: "Cloud"})).toBeVisible();
    expect(within(ledger).getByRole("heading", {name: "Privacy mode"})).toBeVisible();
    expect(within(ledger).getByRole("heading", {name: "Timer"})).toBeVisible();
    expect(within(ledger).getByRole("heading", {name: "System health"})).toBeVisible();
    expect(within(ledger).getAllByText("Not verified")).toHaveLength(6);
    expect(screen.getByText("Core not connected")).toBeVisible();
    expect(
      screen.getByRole("button", {name: "Connect Core to activate"}),
    ).toBeDisabled();
    expect(screen.queryByText("Privacy Shield active")).not.toBeInTheDocument();
  });

  it("rejects Core evidence with extra fields", () => {
    render(
      <App
        initialSnapshot={
          {
            ...freshSnapshot(),
            privateProfileMemory: "forbidden_extra_field_value",
          } as OwnerConsoleSnapshot
        }
      />,
    );

    expectDisconnectedLedger();
    expect(screen.queryByText("Wake phrase only")).not.toBeInTheDocument();
  });

  it("rejects Core evidence with malformed RFC3339 timestamps", () => {
    render(
      <App
        initialSnapshot={freshSnapshot({
          observedAt: "2026-09-04 08:00:00Z",
        })}
      />,
    );

    expectDisconnectedLedger();
  });

  it("rejects Core evidence whose validity interval is reversed", () => {
    render(
      <App
        initialSnapshot={freshSnapshot({
          observedAt: new Date(Date.now() + 60_000).toISOString(),
          validUntil: new Date(Date.now() + 30_000).toISOString(),
        })}
      />,
    );

    expectDisconnectedLedger();
  });

  it("rejects expired Core evidence", () => {
    render(
      <App
        initialSnapshot={freshSnapshot({
          observedAt: new Date(Date.now() - 120_000).toISOString(),
          validUntil: new Date(Date.now() - 60_000).toISOString(),
        })}
      />,
    );

    expectDisconnectedLedger();
  });

  it("rejects Core evidence observed materially in the future", () => {
    render(
      <App
        initialSnapshot={freshSnapshot({
          observedAt: new Date(Date.now() + 600_000).toISOString(),
          validUntil: new Date(Date.now() + 900_000).toISOString(),
        })}
      />,
    );

    expectDisconnectedLedger();
  });

  it("keeps only one accessible activation button on the Privacy route", () => {
    render(
      <App
        initialSnapshot={freshSnapshot()}
        initialCapabilities={writeCapabilities(["/api/v1/privacy/activate"])}
        activatePrivacyShield={vi.fn()}
      />,
    );

    fireEvent.click(screen.getByRole("link", {name: "Privacy"}));

    expect(
      screen.getAllByRole("button", {name: "Activate Privacy Shield"}),
    ).toHaveLength(1);
    expect(
      within(screen.getByLabelText("Privacy Shield control")).getByRole("button", {
        name: "Activate Privacy Shield",
      }),
    ).toBeVisible();
  });

  it("uses URL-addressable owner navigation without creating a child console", async () => {
    render(<App />);

    fireEvent.click(screen.getByRole("link", {name: "Family + memory"}));

    await waitFor(() => {
      expect(window.location.hash).toBe("#/family");
    });
    expect(screen.getByRole("link", {name: "Family + memory"})).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(screen.getByRole("heading", {name: "Family + memory"})).toBeVisible();
    expect(screen.getByText("No profile data loaded")).toBeVisible();
    expect(screen.queryByText("Child console")).not.toBeInTheDocument();
  });

  it("keeps the selected view when the skip link moves focus to the workspace", async () => {
    render(<App />);
    fireEvent.click(screen.getByRole("link", {name: "Privacy"}));
    expect(screen.getByRole("heading", {name: "Privacy"})).toBeVisible();

    fireEvent.click(screen.getByRole("link", {name: "Skip to owner workspace"}));

    await waitFor(() => {
      expect(window.location.hash).toBe("#owner-workspace");
    });
    expect(screen.getByRole("heading", {name: "Privacy"})).toBeVisible();
  });

  it("exposes the remaining Phase 1 management screens as owner routes", () => {
    render(
      <App
        adminClient={unavailableAdminClient()}
        initialCapabilities={writeCapabilities(["/api/v1/identity/enrollments"])}
      />,
    );

    for (const routeName of [
      "Family + memory",
      "Approvals",
      "People & identity",
      "Memory",
      "AI & budget",
      "Reachy & offline",
      "Privacy & access",
      "Backups",
      "Audit",
    ]) {
      expect(screen.getByRole("link", {name: routeName})).toBeVisible();
    }

    fireEvent.click(screen.getByRole("link", {name: "People & identity"}));

    expect(screen.getByRole("heading", {name: "People & identity"})).toBeVisible();
    expect(
      screen.getByRole("button", {name: "Start face enrollment"}),
    ).toBeVisible();
    expect(screen.queryByText(/candidate currently|unknown person/i)).not.toBeInTheDocument();
  });

  it("disables prepared mutations until owner authority is fresh and after the freshness lease expires", async () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-08-27T09:00:00Z"));
    let emitStatus: ((event: StatusEventView) => void) | null = null;
    const client: AdminClient = {
      isAuthenticated: vi.fn(() => true),
      mutate: vi.fn(),
      read: neverRead(),
      subscribeStatusEvents: vi.fn((onEvent) => {
        emitStatus = onEvent;
        return () => {};
      }),
    };

    render(
      <App
        adminClient={client}
        initialCapabilities={writeCapabilities([
          "/api/v1/approvals/{approval_id}/approve",
          "/api/v1/approvals/{approval_id}/reject",
        ])}
        initialManagementViews={pendingApprovalViews()}
      />,
    );

    fireEvent.click(screen.getByRole("link", {name: "Approvals"}));
    const approve = screen.getByRole("button", {name: "Approve"});

    expect(approve).toBeDisabled();
    expect(client.subscribeStatusEvents).toHaveBeenCalledOnce();

    act(() => {
      emitStatus?.({
        event_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b",
        kind: "overview_changed",
        occurred_at: "2026-08-27T09:00:00Z",
        profile_class: null,
        profile_id: null,
        sequence: 1,
        summary: "Authority fresh",
      });
    });
    expect(approve).toBeEnabled();

    act(() => {
      vi.advanceTimersByTime(60_001);
    });
    expect(approve).toBeDisabled();
  });

  it("sends approval writes through C15 route templates with path parameters", async () => {
    let emitStatus: ((event: StatusEventView) => void) | null = null;
    const mutate = vi.fn().mockResolvedValue({state: "accepted"});
    const client: AdminClient = {
      isAuthenticated: vi.fn(() => true),
      mutate,
      read: neverRead(),
      subscribeStatusEvents: vi.fn((onEvent) => {
        emitStatus = onEvent;
        return () => {};
      }),
    };

    render(
      <App
        adminClient={client}
        initialCapabilities={writeCapabilities([
          "/api/v1/approvals/{approval_id}/approve",
          "/api/v1/approvals/{approval_id}/reject",
        ])}
        initialManagementViews={pendingApprovalViews()}
      />,
    );

    fireEvent.click(screen.getByRole("link", {name: "Approvals"}));
    act(() => {
      emitStatus?.({
        event_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b",
        kind: "overview_changed",
        occurred_at: "2026-08-27T09:00:00Z",
        profile_class: null,
        profile_id: null,
        sequence: 1,
        summary: "Authority fresh",
      });
    });
    fireEvent.click(screen.getByRole("button", {name: "Approve"}));

    await waitFor(() => {
      expect(mutate).toHaveBeenCalledWith(
        {
          method: "POST",
          path: "/api/v1/approvals/{approval_id}/approve",
          pathParams: {approval_id: "appr_unit_test_00001"},
          payload: {desired_decision: {confirmed: true}},
        },
        expect.any(Function),
      );
    });
  });

  it("routes recovery step-up to a local-presence ceremony instead of a generic completion button", async () => {
    let emitStatus: ((event: StatusEventView) => void) | null = null;
    const mutate = vi.fn(async (_request, stepUp) => {
      await stepUp({
        code: "step_up_required",
        display_text: "Restore backup backup-2026-08-27.",
        idempotency_key: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b",
        prepared_mutation_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588c",
        required_assurance: "recovery_verified",
      });
      return {state: "accepted"};
    }) as unknown as AdminClient["mutate"];
    const client: AdminClient = {
      isAuthenticated: vi.fn(() => true),
      mutate,
      read: neverRead(),
      subscribeStatusEvents: vi.fn((onEvent) => {
        emitStatus = onEvent;
        return () => {};
      }),
    };

    render(
      <App
        adminClient={client}
        initialCapabilities={writeCapabilities([
          "/api/v1/approvals/{approval_id}/approve",
          "/api/v1/approvals/{approval_id}/reject",
        ])}
        initialManagementViews={pendingApprovalViews()}
      />,
    );

    fireEvent.click(screen.getByRole("link", {name: "Approvals"}));
    act(() => {
      emitStatus?.({
        event_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b",
        kind: "overview_changed",
        occurred_at: "2026-08-27T09:00:00Z",
        profile_class: null,
        profile_id: null,
        sequence: 1,
        summary: "Authority fresh",
      });
    });
    fireEvent.click(screen.getByRole("button", {name: "Approve"}));

    expect(
      await screen.findByRole("dialog", {name: "Local recovery required"}),
    ).toBeVisible();
    expect(
      screen.queryByRole("button", {name: "Verify recovery and continue"}),
    ).not.toBeInTheDocument();
    expect(screen.getByText("Recovery cannot be completed in this browser modal.")).toBeVisible();
  });

  it("renders the required authenticated global shell context and search affordance", () => {
    const client: AdminClient = {
      isAuthenticated: vi.fn(() => true),
      read: neverRead(),
    };

    render(
      <App
        adminClient={client}
        initialManagementViews={pendingApprovalViews()}
      />,
    );

    const context = screen.getByLabelText("Global owner console context");
    expect(within(context).getByText("Environment")).toBeVisible();
    expect(within(context).getByText("Local beta")).toBeVisible();
    expect(within(context).getByText("Route")).toBeVisible();
    expect(within(context).getByText("Home")).toBeVisible();
    expect(within(context).getByText("Session")).toBeVisible();
    expect(within(context).getByText("active")).toBeVisible();
    expect(within(context).getByText("Route origin")).toBeVisible();
    expect(within(context).getByText("localhost")).toBeVisible();
    expect(within(context).getByText("Attention")).toBeVisible();
    expect(within(context).getByText("1")).toBeVisible();
    expect(
      within(context).getByRole("button", {name: "Feature manifest and freshness"}),
    ).toBeVisible();
    expect(
      within(context).getByRole("searchbox", {name: "Search owner console"}),
    ).toBeVisible();
    expect(screen.getByText("Help: Home shows family-safe posture only.")).toBeVisible();
  });

  it("hides SSE, mutation, and LAN controls when capabilities do not expose them", () => {
    const client: AdminClient = {
      isAuthenticated: vi.fn(() => true),
      mutate: vi.fn(),
      read: neverRead(),
      subscribeStatusEvents: vi.fn(() => () => {}),
    };

    render(
      <App
        adminClient={client}
        initialCapabilities={readOnlyCapabilities()}
        initialManagementViews={{
          ...pendingApprovalViews(),
          ...privacyAccessViews(),
        }}
      />,
    );

    expect(client.subscribeStatusEvents).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("link", {name: "Approvals"}));
    expect(screen.queryByRole("button", {name: "Approve"})).not.toBeInTheDocument();
    expect(screen.getByText("Owner API write controls are not available.")).toBeVisible();

    fireEvent.click(screen.getByRole("link", {name: "Privacy & access"}));
    expect(
      screen.queryByRole("button", {name: "Enable LAN HTTPS"}),
    ).not.toBeInTheDocument();
    expect(screen.getByText("Owner API write controls are not available.")).toBeVisible();
  });

  it("renders bounded server search results and navigates to returned targets", async () => {
    const search: OwnerSearchView = {
      query: "Front",
      results: [
        {
          description: "Recorder status",
          kind: "device",
          label: "Front camera",
          result_id: "device:camera:front",
          target_route: "privacy-access",
        },
      ],
      truncated: false,
    };
    const searchOwnerConsole = vi.fn().mockResolvedValue(search);
    const client: AdminClient = {
      isAuthenticated: vi.fn(() => true),
      read: neverRead(),
      searchOwnerConsole,
    };

    render(
      <App
        adminClient={client}
        initialCapabilities={readOnlyCapabilities()}
        initialManagementViews={privacyAccessViews()}
      />,
    );

    fireEvent.change(screen.getByRole("searchbox", {name: "Search owner console"}), {
      target: {value: "Front"},
    });

    await waitFor(() => {
      expect(searchOwnerConsole).toHaveBeenCalledWith("Front", 8);
    });
    expect(await screen.findByText("Front camera")).toBeVisible();
    fireEvent.click(screen.getByRole("button", {name: "Front camera Recorder status"}));
    expect(screen.getByRole("heading", {name: "Privacy & access"})).toBeVisible();
  });

  it("wires provider review and enablement through prepared mutations", async () => {
    let emitStatus: ((event: StatusEventView) => void) | null = null;
    const mutate = vi.fn().mockResolvedValue({state: "accepted"});
    const client: AdminClient = {
      isAuthenticated: vi.fn(() => true),
      mutate,
      read: neverRead(),
      subscribeStatusEvents: vi.fn((onEvent) => {
        emitStatus = onEvent;
        return () => {};
      }),
    };

    render(
      <App
        adminClient={client}
        initialCapabilities={writeCapabilities([
          "/api/v1/providers/{provider}/review",
          "/api/v1/providers/{provider}",
        ])}
        initialManagementViews={{
          budget: {
            generated_at: "2026-08-27T09:00:00Z",
            hard_limit_micros_sgd: 100_000_000,
            month_key: "2026-08",
            pricing_state: "current",
            projected_micros_sgd: 48_000_000,
            provider_review_state: "current",
            reserved_micros_sgd: 5_000_000,
            soft_limit_micros_sgd: 100_000_000,
            spent_micros_sgd: 30_000_000,
            state: "ok",
            timezone: "Asia/Singapore",
            updated_at: "2026-08-27T09:01:00Z",
          },
          providers: {
            providers: [
              {
                availability: "enabled",
                enabled: true,
                hard_limit: {
                  currency: "USD",
                  enforcement_status: "enforcing",
                  interval: "provider_month",
                  project_identity_state: "bound",
                  runtime_admin_key_present: false,
                  runtime_credential_kind: "project_service_account",
                  threshold_micros_usd: 20_000_000,
                },
                pricing: {
                  effective_at: "2026-08-27T00:00:00Z",
                  expires_at: "2026-09-26T00:00:00Z",
                  fx_source_sha256: null,
                  fx_version: "sgd-usd-2026-08-27",
                  price_source_sha256: null,
                  pricing_version: "qwen-plus-2026-08-27",
                  state: "current",
                },
                provider: "qwen",
                review: {
                  accepted: false,
                  dashboard_sha256: null,
                  expires_at: "2026-09-26T00:00:00Z",
                  reviewed_at: "2026-08-27T00:00:00Z",
                  source_sha256: null,
                  state: "stale",
                },
                routes: [],
                updated_at: "2026-08-27T09:00:00Z",
              },
            ],
          },
        }}
      />,
    );

    fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));
    act(() => {
      emitStatus?.({
        event_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b",
        kind: "overview_changed",
        occurred_at: "2026-08-27T09:00:00Z",
        profile_class: null,
        profile_id: null,
        sequence: 1,
        summary: "Authority fresh",
      });
    });

    fireEvent.click(screen.getByRole("button", {name: "Review provider"}));
    fireEvent.click(screen.getByRole("button", {name: "Disable provider"}));

    await waitFor(() => {
      expect(mutate).toHaveBeenCalledWith(
        {
          method: "POST",
          path: "/api/v1/providers/{provider}/review",
          pathParams: {provider: "qwen"},
          payload: {
            desired_review: {
              accept_current_evidence: true,
              acknowledge_non_zdr_processing: true,
              acknowledge_provider_limit_is_defense_in_depth: true,
            },
          },
        },
        expect.any(Function),
      );
      expect(mutate).toHaveBeenCalledWith(
        {
          method: "PATCH",
          path: "/api/v1/providers/{provider}",
          pathParams: {provider: "qwen"},
          payload: {desired_provider: {enabled: false}},
        },
        expect.any(Function),
      );
    });
  });

  it("renders truthful content-minimal controlled web posture", () => {
    render(
      <App
        initialCapabilities={readOnlyCapabilities({
          read_paths: [
            "/api/v1/capabilities",
            "/api/v1/overview",
            "/api/v1/search",
            "/api/v1/search/status",
          ],
        })}
        initialManagementViews={{
          searchStatus: {
            actual_cost_micro_sgd: 1_000,
            citation_status: "validated",
            cloud_state: "ONLINE_ALLOWED",
            health: "healthy",
            latest_receipt_id: null,
            mode: {
              controlled_available: true,
              experimental_available: false,
              experimental_expires_at: null,
              pass_cap: 1,
              reason_code: "search_authorized",
              schema_version: "1.0",
              source_cap: 8,
              web_mode: "controlled",
            },
            observed_at: "2026-08-27T09:00:00Z",
            pricing_version: "openai-search-pricing-v1",
            provider_review_age_seconds: 60,
            provider_review_version: "openai-search-review-v1",
            reserved_cost_micro_sgd: 2_000,
            schema_version: "1.0",
            search_tool_version: "web-search-v1",
            valid_until: "2026-08-27T09:00:30Z",
          },
        }}
      />,
    );

    fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));

    const boundary = screen.getByLabelText("Web search boundary");
    expect(within(boundary).getByRole("heading", {name: "Controlled search"})).toBeVisible();
    expect(within(boundary).getByText("Online allowed")).toBeVisible();
    expect(within(boundary).getByText("8 sources / 1 pass")).toBeVisible();
    expect(within(boundary).getByText("openai-search-review-v1")).toBeVisible();
    expect(within(boundary).getByText("openai-search-pricing-v1")).toBeVisible();
    expect(within(boundary).getByText("web-search-v1")).toBeVisible();
    expect(within(boundary).getByText(/SGD\s+0\.002000/u)).toBeVisible();
    expect(within(boundary).getByText(/SGD\s+0\.001000/u)).toBeVisible();
    expect(within(boundary).getByText("Validated")).toBeVisible();
    expect(
      within(boundary).getByText(
        "Queries and page content stay ephemeral. store=false is not Zero Data Retention.",
      ),
    ).toBeVisible();
    expect(
      within(boundary).getByText("Experimental research is not included in this build."),
    ).toBeVisible();
    expect(within(boundary).queryByRole("button", {name: /experimental research/iu})).toBeNull();
    expect(within(boundary).queryByRole("link")).toBeNull();
  });

  it("renders owner-not-subject memory rows without body-derived fields", () => {
    render(
      <App
        initialCapabilities={writeCapabilities([
          "/api/v1/backups/{backup_id}/restore",
        ])}
        initialManagementViews={{
          memories: {
            items: [
              {
                projection_kind: "opaque_admin",
                memory_handle: "memh_v1_memory_opaque_test",
                kind: "semantic",
                state: "active",
                sensitivity_band: "personal",
                created_at: "2026-08-27T08:00:00Z",
                review_at: "2026-09-26T08:00:00Z",
                expires_at: "2026-11-25T08:00:00Z",
                storage_impact: {storage_band: "low", pending_erasure: false},
                count_impact: {
                  related_count_band: "single",
                  pending_lifecycle_actions: 0,
                },
                consent_health: {
                  state: "current",
                  next_review_at: "2026-09-26T08:00:00Z",
                },
              },
            ],
            next_cursor: null,
          },
        } satisfies Partial<ManagementViews>}
      />,
    );

    fireEvent.click(screen.getByRole("link", {name: "Memory"}));

    expect(screen.getByRole("heading", {name: "Memory"})).toBeVisible();
    expect(screen.getByText("Body hidden - subject access required")).toBeVisible();
    expect(screen.queryByText("Private body sentinel")).not.toBeInTheDocument();
    expect(screen.queryByTestId("memory-content-length")).not.toBeInTheDocument();
    expect(screen.queryByTestId("memory-content-commitment")).not.toBeInTheDocument();
    expect(screen.queryByTestId("memory-source-provenance")).not.toBeInTheDocument();
    expect(screen.queryByTestId("memory-audience-detail")).not.toBeInTheDocument();
  });

  it.each([
    ["en", "Memory", "Unavailable", "Does not expire"],
    ["hi", "स्मृति", "अनुपलब्ध", "समाप्ति तिथि नहीं है"],
  ] as const)(
    "renders truthful missing memory metadata in %s",
    (locale, routeName, unavailable, doesNotExpire) => {
      const memoryHandle = `memh_v1_memory_${locale}_0001`;
      render(
        <App
          locale={locale}
          initialManagementViews={{
            memories: {
              items: [
                {
                  projection_kind: "opaque_admin",
                  memory_handle: memoryHandle,
                  kind: "semantic",
                  state: "active",
                  sensitivity_band: "personal",
                  created_at: "2026-08-27T08:00:00Z",
                  review_at: null,
                  expires_at: null,
                  storage_impact: {
                    storage_band: "unavailable",
                    pending_erasure: false,
                  },
                  count_impact: {
                    related_count_band: "unavailable",
                    pending_lifecycle_actions: 0,
                  },
                  consent_health: {
                    state: "unavailable",
                    next_review_at: null,
                  },
                },
              ],
              next_cursor: null,
            },
          } satisfies Partial<ManagementViews>}
        />,
      );

      fireEvent.click(screen.getByRole("link", {name: routeName}));
      const card = screen.getByText(memoryHandle).closest("article");
      expect(card).not.toBeNull();
      expect(within(card as HTMLElement).getAllByText(unavailable)).toHaveLength(4);
      expect(within(card as HTMLElement).getByText(doesNotExpire)).toBeVisible();
      cleanup();
    },
  );

  it("renders independent privacy effect statuses and fails closed without them", () => {
    const privacyWithEffects = {
      edge_acknowledged: false,
      local_authority_closed: true,
      missing_acknowledgements: ["reachy"],
      privacy_effects: [
        {
          acknowledged_at: "2026-08-27T09:00:02Z",
          authority_revoked_at: "2026-08-27T09:00:00Z",
          controller: "reachy_core",
          deadline_at: "2026-08-27T09:00:01Z",
          effect_id: "p1.conversation_capture",
          physically_verified_at: "2026-08-27T09:00:03Z",
          privacy_generation: 42,
          reason_code: "privacy_shield",
          safe_message_id: "privacy.effect.conversation_capture",
          state: "physically_verified",
          stop_requested_at: "2026-08-27T09:00:00Z",
        },
        {
          acknowledged_at: null,
          authority_revoked_at: "2026-08-27T09:00:00Z",
          controller: "home_dispatch",
          deadline_at: "2026-08-27T09:00:05Z",
          effect_id: "p2.tuntun_home_dispatch",
          physically_verified_at: null,
          privacy_generation: 42,
          reason_code: "privacy_shield",
          safe_message_id: "privacy.effect.tuntun_home_dispatch",
          state: "authority_revoked",
          stop_requested_at: null,
        },
        {
          acknowledged_at: null,
          authority_revoked_at: "2026-08-27T09:00:00Z",
          controller: "camera_outcomes",
          deadline_at: "2026-08-27T09:00:05Z",
          effect_id: "p3.camera_outcomes",
          physically_verified_at: null,
          privacy_generation: 42,
          reason_code: "privacy_timeout",
          safe_message_id: "privacy.effect.camera_outcomes",
          state: "unverified",
          stop_requested_at: "2026-08-27T09:00:00Z",
        },
        {
          acknowledged_at: null,
          authority_revoked_at: "2026-08-27T09:00:00Z",
          controller: "room_media",
          deadline_at: "2026-08-27T09:00:05Z",
          effect_id: "p4.room_media_display",
          physically_verified_at: null,
          privacy_generation: 42,
          reason_code: "privacy_shield",
          safe_message_id: "privacy.effect.room_media_display",
          state: "authority_revoked",
          stop_requested_at: null,
        },
        {
          acknowledged_at: null,
          authority_revoked_at: "2026-08-27T09:00:00Z",
          controller: "desktop_robot",
          deadline_at: "2026-08-27T09:00:05Z",
          effect_id: "p5.private_ai_desktop_robot",
          physically_verified_at: null,
          privacy_generation: 42,
          reason_code: "privacy_shield",
          safe_message_id: "privacy.effect.private_ai_desktop_robot",
          state: "authority_revoked",
          stop_requested_at: null,
        },
        {
          acknowledged_at: null,
          authority_revoked_at: "2026-08-27T09:00:00Z",
          controller: "remote_plugin",
          deadline_at: "2026-08-27T09:00:05Z",
          effect_id: "p6.remote_plugin",
          physically_verified_at: null,
          privacy_generation: 42,
          reason_code: "privacy_shield",
          safe_message_id: "privacy.effect.remote_plugin",
          state: "authority_revoked",
          stop_requested_at: null,
        },
        {
          acknowledged_at: null,
          authority_revoked_at: "2026-08-27T09:00:00Z",
          controller: "shared_display",
          deadline_at: "2026-08-27T09:00:05Z",
          effect_id: "shared_display_projection",
          physically_verified_at: null,
          privacy_generation: 42,
          reason_code: "privacy_shield",
          safe_message_id: "privacy.effect.shared_display_projection",
          state: "authority_revoked",
          stop_requested_at: null,
        },
      ],
      state: "degraded_local_blocked",
      updated_at: "2026-08-27T09:00:03Z",
    } as unknown as ManagementViews["privacy"];
    const access = {
      access_mode: "loopback",
      lan_https: null,
      updated_at: "2026-08-27T09:00:00Z",
    } satisfies ManagementViews["access"];

    render(
      <App
        initialManagementViews={{
          access,
          privacy: privacyWithEffects,
        }}
      />,
    );
    fireEvent.click(screen.getByRole("link", {name: "Privacy & access"}));

    expect(screen.getByText("Conversation capture")).toBeVisible();
    expect(screen.getByText("physically verified")).toBeVisible();
    expect(screen.getByText("Camera outcomes")).toBeVisible();
    expect(screen.getByText("unverified")).toBeVisible();
    expect(screen.queryByText("new cloud egress blocked by local authority")).not.toBeInTheDocument();

    cleanup();
    render(
      <App
        initialManagementViews={{
          access,
          privacy: {
            edge_acknowledged: true,
            local_authority_closed: true,
            missing_acknowledgements: [],
            state: "active",
            updated_at: "2026-08-27T09:00:03Z",
          } as unknown as ManagementViews["privacy"],
        }}
      />,
    );
    fireEvent.click(screen.getByRole("link", {name: "Privacy & access"}));
    expect(
      screen.getByText("Privacy effects unavailable - Core did not provide independent status."),
    ).toBeVisible();
    expect(screen.queryByText("new cloud egress blocked by local authority")).not.toBeInTheDocument();
  });

  it("renders the composed passkey inventory with safe empty and capability states", () => {
    window.history.replaceState(null, "", "/#/privacy-access");
    render(
      <App
        initialManagementViews={{
          ...privacyAccessViews(),
          passkeys: {
            passkeys: [
              {
                capability: "owner_admin",
                created_at: "2026-08-27T09:00:00Z",
                credential_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f",
                factor: "passkey",
                last_used_at: null,
              },
            ],
          },
        }}
      />,
    );

    expect(screen.getByRole("heading", {name: "Owner passkeys"})).toBeVisible();
    expect(screen.getByText("Owner administration")).toBeVisible();
    expect(screen.getByText("Never used")).toBeVisible();
    expect(screen.getByText("…cbf2588f")).toBeVisible();

    cleanup();
    render(
      <App
        initialManagementViews={{
          ...privacyAccessViews(),
          passkeys: {passkeys: []},
        }}
      />,
    );
    expect(screen.getByText("No passkeys returned by Core.")).toBeVisible();
  });

  it("moves focus into dialogs and restores the opener on Escape", async () => {
    window.history.replaceState(null, "", "/#/backups");
    render(
      <App
        initialCapabilities={writeCapabilities([
          "/api/v1/backups/{backup_id}/restore",
        ])}
        initialManagementViews={{
          backups: {
            items: [
              {
                backup_handle: "backh_v1_backup_0001",
                chunk_count_band: "few",
                completed_at: "2026-08-27T09:03:00Z",
                confirmation_label: "backup-2026-08-27",
                created_at: "2026-08-27T09:00:00Z",
                expires_at: "2026-09-26T09:00:00Z",
                integrity_state: "verified",
                manifest_hash_hex:
                  "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
                size_band: "small",
                state: "verified",
              },
            ],
            next_cursor: null,
          },
        }}
      />,
    );
    await screen.findByRole("heading", {name: "Backups"});
    const opener = screen.getByRole("button", {name: "Restore backup-2026-08-27"});
    opener.focus();

    fireEvent.click(opener);

    const dialog = await screen.findByRole("dialog", {name: "Confirm restore"});
    const restoreInput = within(dialog).getByLabelText("Type backup-2026-08-27");
    const closeAction = within(dialog).getByRole("button", {name: "Close"});
    await waitFor(() => {
      expect(restoreInput).toHaveFocus();
    });
    opener.focus();
    fireEvent.keyDown(dialog, {key: "Tab"});
    expect(restoreInput).toHaveFocus();
    fireEvent.keyDown(restoreInput, {key: "Tab", shiftKey: true});
    expect(closeAction).toHaveFocus();
    fireEvent.keyDown(closeAction, {key: "Tab"});
    expect(restoreInput).toHaveFocus();
    fireEvent.keyDown(restoreInput, {key: "Escape"});
    await waitFor(() => {
      expect(dialog).not.toBeInTheDocument();
      expect(opener).toHaveFocus();
    });
  });

  it("replaces backup pages and navigates with exact Next, Back, and First cursors", async () => {
    window.history.replaceState(null, "", "/#/backups");
    const first = deferred<ManagementViews["backups"]>();
    const next = deferred<ManagementViews["backups"]>();
    const calls: Array<string | null | undefined> = [];
    const backupPageRequest = vi.fn((cursor?: string | null) => {
      calls.push(cursor);
      if (calls.length === 1) return first.promise;
      if (calls.length === 2) return next.promise;
      return Promise.resolve(
        cursor === null || cursor === undefined
          ? backupPage("backup-first", "curh_v1_NEXTCURSOR0001", 1)
          : backupPage("backup-next", null, 2),
      );
    });
    const client: AdminClient = {
      backupPage: backupPageRequest,
      isAuthenticated: vi.fn(() => true),
      read: neverRead(),
    };
    render(<App adminClient={client} initialCapabilities={readOnlyCapabilities()} />);

    await waitFor(() => expect(backupPageRequest).toHaveBeenCalledWith(undefined));
    expect(screen.getByRole("button", {name: "Next"})).toBeDisabled();
    first.resolve(backupPage("backup-first", "curh_v1_NEXTCURSOR0001", 1));
    expect(await screen.findByText("backup-first")).toBeVisible();

    fireEvent.click(screen.getByRole("button", {name: "Next"}));
    expect(backupPageRequest).toHaveBeenLastCalledWith("curh_v1_NEXTCURSOR0001");
    expect(screen.getByRole("button", {name: "Next"})).toBeDisabled();
    expect(screen.getByRole("button", {name: "Back"})).toBeDisabled();
    expect(screen.getByText("backup-first")).toBeVisible();
    next.resolve(backupPage("backup-next", null, 2));
    expect(await screen.findByText("backup-next")).toBeVisible();
    expect(screen.queryByText("backup-first")).toBeNull();
    expect(screen.getByRole("button", {name: "Next"})).toBeDisabled();

    fireEvent.click(screen.getByRole("button", {name: "Back"}));
    await waitFor(() => expect(backupPageRequest).toHaveBeenLastCalledWith(null));
    expect(await screen.findByText("backup-first")).toBeVisible();
    fireEvent.click(screen.getByRole("button", {name: "Next"}));
    expect(await screen.findByText("backup-next")).toBeVisible();
    fireEvent.click(screen.getByRole("button", {name: "First"}));
    await waitFor(() => expect(backupPageRequest).toHaveBeenLastCalledWith(null));
    expect(await screen.findByText("backup-first")).toBeVisible();
    expect(calls).toEqual([
      undefined,
      "curh_v1_NEXTCURSOR0001",
      null,
      "curh_v1_NEXTCURSOR0001",
      null,
    ]);
  });

  it("retains the displayed backup page on failure and retries the exact cursor", async () => {
    window.history.replaceState(null, "", "/#/backups");
    const failedNext = deferred<ManagementViews["backups"]>();
    const backupPageRequest = vi
      .fn()
      .mockResolvedValueOnce(backupPage("backup-current", "curh_v1_RETRYCURSOR001", 1))
      .mockImplementationOnce(() => failedNext.promise)
      .mockResolvedValueOnce(backupPage("backup-retried", null, 2));
    render(
      <App
        adminClient={{
          backupPage: backupPageRequest,
          isAuthenticated: vi.fn(() => true),
          read: neverRead(),
        }}
        initialCapabilities={readOnlyCapabilities()}
      />,
    );

    expect(await screen.findByText("backup-current")).toBeVisible();
    fireEvent.click(screen.getByRole("button", {name: "Next"}));
    failedNext.reject(new Error("offline"));
    expect(
      await screen.findByText(
        "Could not load this backup page. The current page is still shown.",
      ),
    ).toBeVisible();
    expect(screen.getByText("backup-current")).toBeVisible();
    fireEvent.click(screen.getByRole("button", {name: "Retry"}));
    expect(await screen.findByText("backup-retried")).toBeVisible();
    expect(backupPageRequest.mock.calls.map(([cursor]) => cursor)).toEqual([
      undefined,
      "curh_v1_RETRYCURSOR001",
      "curh_v1_RETRYCURSOR001",
    ]);
  });

  it("bounds backup cursor history at 32 entries while keeping First available", async () => {
    window.history.replaceState(null, "", "/#/backups");
    const request = vi.fn(async (cursor?: string | null) => {
      const index = cursor === undefined || cursor === null
        ? 0
        : Number(cursor.replace("curh_v1_CURSOR", ""));
      return backupPage(
        `backup-${index}`,
        index < 33 ? `curh_v1_CURSOR${index + 1}` : null,
        index + 1,
      );
    });
    render(
      <App
        adminClient={{
          backupPage: request,
          isAuthenticated: vi.fn(() => true),
          read: neverRead(),
        }}
        initialCapabilities={readOnlyCapabilities()}
      />,
    );

    for (let index = 0; index < 33; index += 1) {
      expect(await screen.findByText(`backup-${index}`)).toBeVisible();
      fireEvent.click(screen.getByRole("button", {name: "Next"}));
    }
    expect(await screen.findByText("backup-33")).toBeVisible();
    for (let index = 32; index >= 1; index -= 1) {
      fireEvent.click(screen.getByRole("button", {name: "Back"}));
      expect(await screen.findByText(`backup-${index}`)).toBeVisible();
    }
    expect(screen.getByRole("button", {name: "Back"})).toBeDisabled();
    fireEvent.click(screen.getByRole("button", {name: "First"}));
    expect(await screen.findByText("backup-0")).toBeVisible();
  });

  it("ignores late backup results after route exit and client replacement", async () => {
    window.history.replaceState(null, "", "/#/backups");
    const oldPage = deferred<ManagementViews["backups"]>();
    const lateRoutePage = deferred<ManagementViews["backups"]>();
    const oldClient: AdminClient = {
      backupPage: vi.fn(() => oldPage.promise),
      isAuthenticated: vi.fn(() => true),
      read: neverRead(),
    };
    const newClient: AdminClient = {
      backupPage: vi
        .fn()
        .mockResolvedValueOnce(
          backupPage("backup-new-client", "curh_v1_NEWCLIENTNEXT1", 2),
        )
        .mockImplementationOnce(() => lateRoutePage.promise),
      isAuthenticated: vi.fn(() => true),
      read: neverRead(),
    };
    const view = render(
      <App adminClient={oldClient} initialCapabilities={readOnlyCapabilities()} />,
    );
    await waitFor(() => expect(oldClient.backupPage).toHaveBeenCalledOnce());
    view.rerender(
      <App adminClient={newClient} initialCapabilities={readOnlyCapabilities()} />,
    );
    oldPage.reject(new Error("stale client failure"));
    expect(await screen.findByText("backup-new-client")).toBeVisible();
    expect(screen.queryByText(/Could not load this backup page/u)).toBeNull();

    fireEvent.click(screen.getByRole("button", {name: "Next"}));
    await waitFor(() => expect(newClient.backupPage).toHaveBeenCalledTimes(2));
    fireEvent.click(screen.getByRole("link", {name: "Home"}));
    lateRoutePage.reject(new Error("stale route failure"));
    expect(screen.queryByText(/Could not load this backup page/u)).toBeNull();
  });

  it("invalidates a pending backup page when authentication changes", async () => {
    window.history.replaceState(null, "", "/#/backups");
    const pending = deferred<ManagementViews["backups"]>();
    const authenticated = vi.fn(() => true);
    const client: AdminClient = {
      backupPage: vi.fn(() => pending.promise),
      isAuthenticated: authenticated,
      read: neverRead(),
    };
    const view = render(
      <App adminClient={client} initialCapabilities={readOnlyCapabilities()} />,
    );
    await waitFor(() => expect(client.backupPage).toHaveBeenCalledOnce());

    authenticated.mockReturnValue(false);
    view.rerender(
      <App adminClient={client} initialCapabilities={readOnlyCapabilities()} />,
    );
    pending.resolve(backupPage("backup-stale-auth", null));

    expect(await screen.findByText("Owner API unavailable")).toBeVisible();
    expect(screen.queryByText("backup-stale-auth")).toBeNull();
  });

  it("clears a displayed backup page, history, and restore dialog on client replacement", async () => {
    window.history.replaceState(null, "", "/#/backups");
    const replacementPage = deferred<ManagementViews["backups"]>();
    const oldClient: AdminClient = {
      backupPage: vi.fn().mockResolvedValue(
        backupPage("backup-old-client", "curh_v1_OLDCLIENTNEXT1"),
      ),
      isAuthenticated: vi.fn(() => true),
      read: neverRead(),
    };
    const replacementClient: AdminClient = {
      backupPage: vi.fn(() => replacementPage.promise),
      isAuthenticated: vi.fn(() => true),
      read: neverRead(),
    };
    const view = render(
      <App
        adminClient={oldClient}
        initialCapabilities={writeCapabilities([
          "/api/v1/backups/{backup_id}/restore",
        ])}
      />,
    );
    fireEvent.click(
      await screen.findByRole("button", {name: "Restore backup-old-client"}),
    );
    expect(await screen.findByRole("dialog", {name: "Confirm restore"})).toBeVisible();

    view.rerender(
      <App
        adminClient={replacementClient}
        initialCapabilities={writeCapabilities([
          "/api/v1/backups/{backup_id}/restore",
        ])}
      />,
    );
    expect(screen.queryByText("backup-old-client")).toBeNull();
    expect(screen.queryByRole("dialog", {name: "Confirm restore"})).toBeNull();
    expect(screen.getByRole("button", {name: "Back"})).toBeDisabled();
    expect(screen.getByRole("button", {name: "First"})).toBeDisabled();

    replacementPage.reject(new Error("replacement unavailable"));
    expect(await screen.findByText("Owner API unavailable")).toBeVisible();
    expect(screen.queryByText("backup-old-client")).toBeNull();
  });

  it("does not revive an initial backup fixture after authentication is lost", async () => {
    window.history.replaceState(null, "", "/#/backups");
    const authenticated = vi.fn(() => true);
    const client: AdminClient = {
      backupPage: vi.fn(),
      isAuthenticated: authenticated,
      read: neverRead(),
    };
    const initialManagementViews = {
      backups: backupPage("backup-initial-fixture", null),
    } satisfies Partial<ManagementViews>;
    const view = render(
      <App
        adminClient={client}
        initialCapabilities={writeCapabilities([
          "/api/v1/backups/{backup_id}/restore",
        ])}
        initialManagementViews={initialManagementViews}
      />,
    );
    fireEvent.click(
      screen.getByRole("button", {name: "Restore backup-initial-fixture"}),
    );
    expect(await screen.findByRole("dialog", {name: "Confirm restore"})).toBeVisible();

    authenticated.mockReturnValue(false);
    view.rerender(
      <App
        adminClient={client}
        initialCapabilities={writeCapabilities([
          "/api/v1/backups/{backup_id}/restore",
        ])}
        initialManagementViews={initialManagementViews}
      />,
    );

    expect(await screen.findByText("Owner API unavailable")).toBeVisible();
    expect(screen.queryByText("backup-initial-fixture")).toBeNull();
    expect(screen.queryByRole("dialog", {name: "Confirm restore"})).toBeNull();
    expect(client.backupPage).not.toHaveBeenCalled();
  });

  it("clears backup state on same-facade session replacement and clear without an App rerender", async () => {
    window.history.replaceState(null, "", "/#/backups");
    const oldNext = deferred<ManagementViews["backups"]>();
    const replacementFirst = deferred<ManagementViews["backups"]>();
    const replacementNext = deferred<ManagementViews["backups"]>();
    let authenticated = true;
    let revision = 0;
    const listeners = new Set<(revision: number) => void>();
    const request = vi
      .fn()
      .mockResolvedValueOnce(
        backupPage("backup-old-session", "curh_v1_OLDSESSIONNEXT1"),
      )
      .mockImplementationOnce(() => oldNext.promise)
      .mockImplementationOnce(() => replacementFirst.promise)
      .mockImplementationOnce(() => replacementNext.promise);
    const client: AdminClient = {
      backupPage: request,
      isAuthenticated: vi.fn(() => authenticated),
      read: neverRead(),
      sessionRevision: () => revision,
      subscribeSessionChanges(listener) {
        listeners.add(listener);
        return () => listeners.delete(listener);
      },
    };
    const publishSessionChange = (nextAuthenticated: boolean) => {
      authenticated = nextAuthenticated;
      revision += 1;
      for (const listener of listeners) listener(revision);
    };
    render(
      <App
        adminClient={client}
        initialCapabilities={writeCapabilities([
          "/api/v1/backups/{backup_id}/restore",
        ])}
      />,
    );
    fireEvent.click(
      await screen.findByRole("button", {name: "Restore backup-old-session"}),
    );
    expect(await screen.findByRole("dialog", {name: "Confirm restore"})).toBeVisible();
    fireEvent.click(screen.getByRole("button", {name: "Next"}));

    act(() => publishSessionChange(true));
    expect(screen.queryByText("backup-old-session")).toBeNull();
    expect(screen.queryByRole("dialog", {name: "Confirm restore"})).toBeNull();
    await waitFor(() => expect(request).toHaveBeenCalledTimes(3));
    replacementFirst.resolve(
      backupPage("backup-replacement-session", "curh_v1_REPLACENEXT001", 2),
    );
    expect(await screen.findByText("backup-replacement-session")).toBeVisible();
    expect(screen.getByRole("button", {name: "Back"})).toBeDisabled();
    expect(screen.getByRole("button", {name: "First"})).toBeDisabled();
    await act(async () => {
      oldNext.reject(new Error("late old-session error"));
      await Promise.resolve();
    });
    expect(screen.queryByText(/Could not load this backup page/u)).toBeNull();

    fireEvent.click(screen.getByRole("button", {name: "Next"}));
    await waitFor(() => expect(request).toHaveBeenCalledTimes(4));
    act(() => publishSessionChange(false));
    expect(await screen.findByText("Owner API unavailable")).toBeVisible();
    expect(screen.queryByText("backup-replacement-session")).toBeNull();
    await act(async () => {
      replacementNext.resolve(backupPage("backup-late-after-clear", null, 3));
      await Promise.resolve();
    });
    expect(screen.queryByText("backup-late-after-clear")).toBeNull();
  });

  it("clears backup state when a real facade loses authentication on a non-backup request", async () => {
    window.history.replaceState(null, "", "/#/backups");
    let failOverview = false;
    let nonceIndex = 0;
    let backupCalls = 0;
    let overviewCalls = 0;
    const response = (value: unknown) => {
      nonceIndex += 1;
      return new Response(canonicalJson(value), {
        status: 200,
        headers: {
          "Cache-Control": "no-store",
          "Content-Type": "application/json",
          "DPoP-Nonce": `nonce-${String(nonceIndex).padStart(37, "0")}`,
        },
      });
    };
    const fetchImpl: FetchLike = vi.fn(async (input) => {
      const url = new URL(String(input));
      if (url.pathname === "/api/v1/backups") {
        backupCalls += 1;
        return response(
          backupCalls === 1
            ? backupPage("backup-real-first", "curh_v1_REALNEXTCURSOR1", 1)
            : backupPage("backup-real-second", null, 2),
        );
      }
      if (url.pathname === "/api/v1/overview") {
        overviewCalls += 1;
        if (failOverview) throw new Error("non-backup transport failed");
        return response({
          active_profile_count: 0,
          consent_health: "ok",
          generated_at: "2026-09-20T09:00:00Z",
          pending_operation_count: 0,
          profile_count: 0,
        });
      }
      throw new Error(`unexpected URL ${url}`);
    });
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      fetch: fetchImpl,
      initialSession: authenticatedSession(),
      signProof: async () => "proof.signature",
    });
    render(
      <App
        adminClient={client}
        initialCapabilities={writeCapabilities([
          "/api/v1/backups/{backup_id}/restore",
        ], [])}
      />,
    );

    expect(await screen.findByText("backup-real-first")).toBeVisible();
    fireEvent.click(screen.getByRole("button", {name: "Next"}));
    expect(await screen.findByText("backup-real-second")).toBeVisible();
    expect(screen.getByRole("button", {name: "Back"})).toBeEnabled();
    expect(screen.getByRole("button", {name: "First"})).toBeEnabled();
    fireEvent.click(
      screen.getByRole("button", {name: "Restore backup-real-second"}),
    );
    expect(await screen.findByRole("dialog", {name: "Confirm restore"})).toBeVisible();
    await waitFor(() => expect(overviewCalls).toBe(1));

    failOverview = true;
    await act(async () => {
      await expect(client.read("overview")).rejects.toThrow(
        "request outcome is ambiguous; session is cleared",
      );
    });

    expect(await screen.findByText("Owner API unavailable")).toBeVisible();
    expect(screen.queryByText("backup-real-second")).toBeNull();
    expect(screen.queryByRole("dialog", {name: "Confirm restore"})).toBeNull();
    expect(screen.getByRole("button", {name: "Back"})).toBeDisabled();
    expect(screen.getByRole("button", {name: "First"})).toBeDisabled();
  });

  it("shows unavailable backup metadata without creating a restore target", async () => {
    window.history.replaceState(null, "", "/#/backups");
    render(
      <App
        adminClient={{
          backupPage: vi.fn().mockResolvedValue(backupPage(null, null)),
          isAuthenticated: vi.fn(() => true),
          read: neverRead(),
        }}
        initialCapabilities={writeCapabilities([
          "/api/v1/backups/{backup_id}/verify",
          "/api/v1/backups/{backup_id}/restore",
        ])}
      />,
    );

    await screen.findByRole("heading", {name: "Backups"});
    expect(await screen.findAllByText("Unavailable")).toHaveLength(3);
    expect(screen.queryByRole("button", {name: /Restore/u})).toBeNull();
    expect(screen.getByRole("button", {name: "Verify backup"})).toBeVisible();
  });

  it("keeps exact known backup labels in restore payloads and clears the dialog on route exit", async () => {
    window.history.replaceState(null, "", "/#/backups");
    let emitStatus: ((event: StatusEventView) => void) | null = null;
    const mutate = vi.fn().mockResolvedValue({state: "accepted"});
    render(
      <App
        adminClient={{
          backupPage: vi.fn().mockResolvedValue(
            backupPage("post-deletion-0123456789ab-cdef01234567", null),
          ),
          isAuthenticated: vi.fn(() => true),
          mutate,
          read: neverRead(),
          subscribeStatusEvents: vi.fn((onEvent) => {
            emitStatus = onEvent;
            return () => {};
          }),
        }}
        initialCapabilities={writeCapabilities([
          "/api/v1/backups/{backup_id}/restore",
        ])}
      />,
    );
    const label = "post-deletion-0123456789ab-cdef01234567";
    const opener = await screen.findByRole("button", {name: `Restore ${label}`});
    act(() => {
      emitStatus?.({
        event_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b",
        kind: "overview_changed",
        occurred_at: "2026-09-20T09:00:00Z",
        profile_class: null,
        profile_id: null,
        sequence: 1,
        summary: "Authority fresh",
      });
    });
    fireEvent.click(opener);
    const dialog = await screen.findByRole("dialog", {name: "Confirm restore"});
    fireEvent.change(within(dialog).getByLabelText(`Type ${label}`), {
      target: {value: label},
    });
    fireEvent.click(
      within(dialog).getByRole("button", {name: "Verify passkey and restore"}),
    );
    await waitFor(() =>
      expect(mutate).toHaveBeenCalledWith(
        {
          method: "POST",
          path: "/api/v1/backups/{backup_id}/restore",
          pathParams: {backup_id: "backh_v1_backup_0001"},
          payload: {exact_label: label},
        },
        expect.any(Function),
      ),
    );
    fireEvent.click(screen.getByRole("link", {name: "Home"}));
    expect(screen.queryByRole("dialog", {name: "Confirm restore"})).toBeNull();
  });

  it("keeps legacy backup clients on one page without pretending Next is available", async () => {
    window.history.replaceState(null, "", "/#/backups");
    const read = vi.fn(async (key: keyof ManagementViews | "overview") => {
      if (key === "backups") {
        return backupPage("backup-legacy", "curh_v1_LEGACYNEXT0001");
      }
      return new Promise(() => {});
    }) as unknown as AdminClient["read"];
    render(
      <App
        adminClient={{isAuthenticated: vi.fn(() => true), read}}
        initialCapabilities={readOnlyCapabilities()}
      />,
    );

    expect(await screen.findByText("backup-legacy")).toBeVisible();
    expect(screen.getByRole("button", {name: "Next"})).toBeDisabled();
    expect(read).toHaveBeenCalledWith("backups");
  });

  it("does not render synthetic records when production has no API data", async () => {
    render(<App adminClient={unavailableAdminClient()} />);

    for (const routeName of [
      "Approvals",
      "People & identity",
      "Memory",
      "AI & budget",
      "Reachy & offline",
      "Privacy & access",
      "Backups",
      "Audit",
    ]) {
      fireEvent.click(screen.getByRole("link", {name: routeName}));
      expect(screen.getByRole("heading", {name: routeName})).toBeVisible();
      await waitFor(() => {
        expect(screen.getByText("Owner API unavailable")).toBeVisible();
      });
    }

    for (const forbidden of [
      "Adult subject A",
      "Child subject A",
      "memory-proposal-2026-08-27-a",
      "backup-2026-08-27",
      "Private body sentinel",
      "eligible-generation-p1-r0",
      "Example profile structure",
      "Family member",
      "Guarded learner",
    ]) {
      expect(screen.queryByText(forbidden)).not.toBeInTheDocument();
    }
  });

  it("shows only backend-confirmed Privacy Shield state", async () => {
    const activatePrivacyShield = vi.fn().mockResolvedValue({
      ...freshSnapshot(),
      microphone: "muted",
      cloud: "blocked",
      privacy: "shield_active",
    } satisfies OwnerConsoleSnapshot);
    const connectedSnapshot = freshSnapshot();
    render(
      <App
        initialSnapshot={connectedSnapshot}
        initialCapabilities={writeCapabilities(["/api/v1/privacy/activate"])}
        activatePrivacyShield={activatePrivacyShield}
      />,
    );
    const privacyControl = screen.getByLabelText("Privacy Shield control");

    fireEvent.click(
      within(privacyControl).getByRole("button", {name: "Activate Privacy Shield"}),
    );

    expect(activatePrivacyShield).toHaveBeenCalledOnce();
    expect(
      await within(privacyControl).findByText("Privacy Shield active"),
    ).toBeVisible();
    expect(screen.getByText("Cloud route blocked")).toBeVisible();
  });

  it("rejects an incomplete activation response without claiming protection", async () => {
    const activatePrivacyShield = vi.fn().mockResolvedValue({
      ...freshSnapshot(),
      privacy: "shield_active",
    } satisfies OwnerConsoleSnapshot);
    const connectedSnapshot = freshSnapshot();
    render(
      <App
        initialSnapshot={connectedSnapshot}
        initialCapabilities={writeCapabilities(["/api/v1/privacy/activate"])}
        activatePrivacyShield={activatePrivacyShield}
      />,
    );

    fireEvent.click(screen.getByRole("button", {name: "Activate Privacy Shield"}));

    expect(
      await screen.findByText("Core did not confirm every Privacy Shield effect."),
    ).toBeVisible();
    expect(screen.queryByText("Privacy Shield active")).not.toBeInTheDocument();
    expect(screen.queryByText("Cloud route blocked")).not.toBeInTheDocument();
  });
});
