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
import {StrictMode} from "react";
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
import {ownerBudgetView, ownerProviderView, staleBudgetView, staleProviderListView} from "../../../tests/unit/admin/provider-budget-fixtures";
import referenceRouteStates from "../../../tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt?raw";

const originalCredentials = Object.getOwnPropertyDescriptor(window.navigator, "credentials");
const originalCreateURL = Object.getOwnPropertyDescriptor(URL, "createObjectURL");
const originalRevokeURL = Object.getOwnPropertyDescriptor(URL, "revokeObjectURL");

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.useRealTimers();
  for (const [target, key, descriptor] of [
    [window.navigator, "credentials", originalCredentials],
    [URL, "createObjectURL", originalCreateURL],
    [URL, "revokeObjectURL", originalRevokeURL],
  ] as const) {
    if (descriptor === undefined) Reflect.deleteProperty(target, key);
    else Object.defineProperty(target, key, descriptor);
  }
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
          summary: "approval.memory.guardian_review",
        },
      ],
      next_cursor: null,
    },
  };
}

type ApprovalSummary = ManagementViews["approvals"]["items"][number];

function approvalSummary(overrides: Partial<ApprovalSummary> = {}): ApprovalSummary {
  return {
    approval_id: `appr_r1_${"A".repeat(106)}`,
    consent_health: "ok",
    count_impact: "single",
    created_at: "2026-09-21T09:00:00+08:00",
    expires_at: "2026-09-21T02:00:00Z",
    kind: "memory",
    requires_step_up: false,
    reviewed_at: null,
    risk: "low",
    sensitivity: "moderate",
    state: "pending",
    storage_impact: "none",
    summary: "approval.memory.create",
    ...overrides,
  };
}

function privacyAccessViews(): Partial<ManagementViews> {
  return {
    access: {
      access_mode: "loopback",
      lan_https: null,
      observed_at: "2026-08-27T09:00:00Z",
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

function projectedPrivacyView(
  options: {
    complete?: boolean;
    origin?: "activation_close" | "initial_closed";
  } = {},
): ManagementViews["privacy"] {
  const complete = options.complete ?? true;
  const origin = options.origin ?? "initial_closed";
  const p1Code = origin === "initial_closed"
    ? complete
      ? "privacy_initial_closed_acknowledged"
      : "privacy_initial_closed_ack_incomplete"
    : complete
      ? "privacy_activation_close_acknowledged"
      : "privacy_activation_close_ack_incomplete";
  const effect = (
    effect_id: ManagementViews["privacy"]["privacy_effects"][number]["effect_id"],
    reason_code: string,
    state: ManagementViews["privacy"]["privacy_effects"][number]["state"] = "unverified",
  ): ManagementViews["privacy"]["privacy_effects"][number] => ({
    acknowledged_at: state === "acknowledged" ? "2026-09-21T09:00:02Z" : null,
    authority_revoked_at: "2026-09-21T09:00:00Z",
    controller: "core",
    deadline_at: null,
    effect_id,
    physically_verified_at: null,
    privacy_generation: 42,
    reason_code,
    safe_message_id: reason_code,
    state,
    stop_requested_at: state === "acknowledged" ? "2026-09-21T09:00:01Z" : null,
  });
  return {
    edge_acknowledged: true,
    local_authority_closed: true,
    missing_acknowledgements: complete ? [] : ["llm"],
    privacy_effects: [
      effect("p1.conversation_capture", p1Code, complete ? "acknowledged" : "unverified"),
      effect("p2.tuntun_home_dispatch", "privacy_home_dispatch_not_installed"),
      effect("p3.camera_outcomes", "privacy_camera_outcomes_not_installed"),
      effect("p4.room_media_display", "privacy_room_media_not_installed"),
      effect("p5.private_ai_desktop_robot", "privacy_private_ai_desktop_robot_not_installed"),
      effect("p6.remote_plugin", "privacy_remote_plugin_not_installed"),
      effect("shared_display_projection", "privacy_shared_display_not_installed"),
    ],
    state: complete ? "active" : "degraded_local_blocked",
    updated_at: "2026-09-21T09:00:03Z",
  };
}

function profileList(label = "Owner profile"): ManagementViews["profiles"] {
  return {
    next_cursor: null,
    profiles: [{
      active: true,
      consent_health: "ok",
      display_label: label,
      profile_class: "adult",
      profile_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f",
      updated_at: "2026-09-20T09:00:00Z",
    }],
  };
}

function freshStatus(): StatusEventView {
  return {
    event_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b",
    kind: "overview_changed",
    occurred_at: "2026-09-20T09:00:00Z",
    profile_class: null,
    profile_id: null,
    sequence: 1,
    summary: "Authority fresh",
  };
}

function profileTransport(options: {
  result?: unknown;
  factor?: Promise<Credential | null>;
  download?: () => Response | Promise<Response>;
  directSuccess?: boolean;
  preparation?: Promise<void>;
  execution?: Promise<void>;
} = {}) {
  const label = "Cafe\u0301 घर";
  const profileId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f";
  const idempotency = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b";
  const preparedId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588c";
  const grantId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588d";
  const token = "download-token-0000000000000000001";
  const calls: {path: string; init: RequestInit | undefined}[] = [];
  let deleted = false;
  let nonceIndex = 0;
  const nonce = () => `nonce-${String(++nonceIndex).padStart(37, "0")}`;
  const json = (value: unknown, status = 200) => new Response(canonicalJson(value), {
    status,
    headers: {"Content-Type": "application/json", "Cache-Control": "no-store", "DPoP-Nonce": nonce()},
  });
  const assertion = {
    rawId: new Uint8Array([1, 2, 3, 4]).buffer,
    response: {
      authenticatorData: new Uint8Array([5, 6]).buffer,
      clientDataJSON: new Uint8Array([7, 8]).buffer,
      signature: new Uint8Array([9, 10]).buffer,
      userHandle: null,
    },
    type: "public-key",
  } as unknown as PublicKeyCredential;
  const getCredential = vi.fn(() => options.factor ?? Promise.resolve(assertion));
  Object.defineProperty(window.navigator, "credentials", {configurable: true, value: {get: getCredential}});
  const downloadResponse = () => new Response(new Uint8Array([7, 8, 9]), {headers: {
    "Content-Type": "application/octet-stream",
    "Content-Disposition": 'attachment; filename="profile-export.ttbk"',
    "DPoP-Nonce": nonce(),
  }});
  const client = createAdminApiClient({
    baseOrigin: "http://127.0.0.1:4173",
    idempotencyKey: () => idempotency,
    initialSession: authenticatedSession(),
    signProof: async () => "proof.signature",
    fetch: async (input, init) => {
      const path = new URL(String(input)).pathname;
      calls.push({path, init});
      if (path === "/api/v1/status/events") {
        return new Response(new ReadableStream<Uint8Array>({start(controller) {
          controller.enqueue(new TextEncoder().encode(`id: ${freshStatus().event_id}\ndata: ${canonicalJson(freshStatus())}\n\n`));
        }}), {headers: {"Content-Type": "text/event-stream", "DPoP-Nonce": nonce()}});
      }
      if (path === "/api/v1/overview") return json({
        active_profile_count: deleted ? 0 : 1, consent_health: "ok",
        generated_at: "2026-09-20T09:00:00Z", pending_operation_count: 0, profile_count: deleted ? 0 : 1,
      });
      if (path === "/api/v1/profiles") return json(deleted ? {profiles: [], next_cursor: null} : profileList(label));
      if (path === `/api/v1/profiles/${profileId}` || path === `/api/v1/profiles/${profileId}/exports`) {
        const body = JSON.parse(await new Response(init?.body).text()) as Record<string, unknown>;
        if (body.step_up_grant_id === null && !options.directSuccess) {
          await options.preparation;
          return json({
            code: "step_up_required", display_text: `Exact server review: ${label}`,
            idempotency_key: idempotency, prepared_mutation_id: preparedId, required_assurance: "passkey_verified",
          }, 428);
        }
        await options.execution;
        const exporting = path.endsWith("/exports");
        if (!exporting && options.result === undefined) deleted = true;
        return json(options.result ?? (exporting
          ? {one_time_token: token, expires_in_seconds: 60}
          : {operation_id: preparedId, state: "executed"}));
      }
      if (path === "/api/v1/auth/step-up/passkey/options") return json({
        expires_at: "2026-09-20T09:05:00Z",
        public_key_options_json_b64: btoa(JSON.stringify({
          challenge: "BQYHCA", rpId: "127.0.0.1", userVerification: "required",
          allowCredentials: [{id: "AQIDBA", type: "public-key"}],
        })).replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/u, ""),
      });
      if (path === "/api/v1/auth/step-up/passkey/verify") return json({step_up_grant_id: grantId});
      if (path === `/api/v1/downloads/${token}`) return options.download?.() ?? downloadResponse();
      return json({status: "unavailable"}, 503);
    },
  });
  return {client, calls, label, profileId, idempotency, grantId, token, getCredential, downloadResponse, assertion};
}

function consentTransport(options: {consentResponse?: Promise<unknown> | unknown} = {}) {
  const profileId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f";
  const calls: {path: string; init: RequestInit | undefined}[] = [];
  let nonceIndex = 0;
  const json = (value: unknown, status = 200) => new Response(canonicalJson(value), {
    status,
    headers: {
      "Cache-Control": "no-store",
      "Content-Type": "application/json",
      "DPoP-Nonce": `nonce-${String(++nonceIndex).padStart(37, "0")}`,
    },
  });
  const consentResponse = options.consentResponse ?? {
    consents: [{
      display_text: "Face recognition: No consent decision is recorded.",
      expires_at: null,
      granted_at: null,
      purpose: "face",
      state: "missing",
      updated_at: null,
    }],
    profile_id: profileId,
  };
  const client = createAdminApiClient({
    baseOrigin: "http://127.0.0.1:4173",
    fetch: async (input, init) => {
      const path = new URL(String(input)).pathname;
      calls.push({path, init});
      if (path === `/api/v1/profiles/${profileId}/consents`) {
        return json(await consentResponse);
      }
      if (path === "/api/v1/overview") {
        return json({
          active_profile_count: 1,
          consent_health: "ok",
          generated_at: "2026-09-21T09:00:00Z",
          pending_operation_count: 0,
          profile_count: 1,
        });
      }
      return json({status: "unavailable"}, 503);
    },
    initialSession: authenticatedSession(),
    signProof: async () => "proof.signature",
  });
  return {calls, client, profileId};
}

async function prepareProfileExport(fixture: ReturnType<typeof profileTransport>) {
  const action = await screen.findByRole("button", {name: "Export encrypted copy"});
  await waitFor(() => expect(action).toBeEnabled());
  fireEvent.click(action);
  const dialog = screen.getByRole("dialog");
  fireEvent.change(within(dialog).getByLabelText("Type the exact profile label"), {target: {value: fixture.label}});
  fireEvent.click(within(dialog).getByRole("button", {name: "Prepare encrypted export"}));
}

describe("App", () => {
  it("reads profile consent through the real facade and synthetic nonce transport without mutation or SSE capability", async () => {
    window.history.replaceState(null, "", "/#/people-identity");
    const fixture = consentTransport();
    render(
      <App
        adminClient={fixture.client}
        initialCapabilities={readOnlyCapabilities({
          read_paths: [
            "/api/v1/capabilities",
            "/api/v1/overview",
            "/api/v1/profiles/{profile_id}/consents",
          ],
        })}
        initialManagementViews={{profiles: profileList()}}
      />,
    );

    fireEvent.click(await screen.findByRole("button", {name: "Show consent status"}));
    expect(await screen.findAllByText("No decision recorded")).toHaveLength(2);
    const request = fixture.calls.find(
      ({path}) => path === `/api/v1/profiles/${fixture.profileId}/consents`,
    );
    expect(request).toBeDefined();
    expect(request?.init?.method).toBe("GET");
    expect(new Headers(request?.init?.headers).get("DPoP")).toBeTruthy();
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);
  });

  it("fails closed on a malformed real-facade consent response", async () => {
    window.history.replaceState(null, "", "/#/people-identity");
    const fixture = consentTransport({
      consentResponse: {
        consents: [{
          display_text: "private malformed detail",
          expires_at: null,
          granted_at: null,
          purpose: "face",
          state: "missing",
          updated_at: "2026-09-21T09:00:00Z",
        }],
        profile_id: "33333333-3333-4333-8333-333333333333",
      },
    });
    render(
      <App
        adminClient={fixture.client}
        initialCapabilities={readOnlyCapabilities({
          read_paths: [
            "/api/v1/capabilities",
            "/api/v1/overview",
            "/api/v1/profiles/{profile_id}/consents",
          ],
        })}
        initialManagementViews={{profiles: profileList()}}
      />,
    );

    fireEvent.click(await screen.findByRole("button", {name: "Show consent status"}));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Consent status could not be loaded.",
    );
    expect(document.body.textContent).not.toContain("private malformed detail");
  });

  it("does not publish a pending real-facade consent response after session loss", async () => {
    window.history.replaceState(null, "", "/#/people-identity");
    const response = deferred<unknown>();
    const fixture = consentTransport({consentResponse: response.promise});
    render(
      <App
        adminClient={fixture.client}
        initialCapabilities={readOnlyCapabilities({
          read_paths: [
            "/api/v1/capabilities",
            "/api/v1/overview",
            "/api/v1/profiles/{profile_id}/consents",
          ],
        })}
        initialManagementViews={{profiles: profileList()}}
      />,
    );

    fireEvent.click(await screen.findByRole("button", {name: "Show consent status"}));
    act(() => fixture.client.clearSession());
    await act(async () => {
      response.resolve({
        consents: [{
          display_text: "late private value",
          expires_at: null,
          granted_at: null,
          purpose: "face",
          state: "missing",
          updated_at: null,
        }],
        profile_id: fixture.profileId,
      });
      await response.promise;
      await Promise.resolve();
    });

    expect(screen.queryByText("late private value")).not.toBeInTheDocument();
    expect(screen.queryByText("Face recognition")).not.toBeInTheDocument();
  });

  it("keeps profile operations available after App Strict Mode effect replay", async () => {
    window.history.replaceState(null, "", "/#/privacy-access");
    const client = {
      completeStepUp: vi.fn(), downloadOneTime: vi.fn(), mutate: vi.fn(),
      isAuthenticated: () => true, profilePage: vi.fn(async () => profileList()),
      read: neverRead(), sessionRevision: () => 0, subscribeSessionChanges: () => () => {},
      subscribeStatusEvents: (onEvent: (event: StatusEventView) => void) => {onEvent(freshStatus()); return () => {};},
    };
    render(<StrictMode><App adminClient={client}
      initialCapabilities={writeCapabilities(["/api/v1/profiles/{profile_id}/exports"])}
      initialManagementViews={{profiles: profileList()}}
    /></StrictMode>);
    const action = await screen.findByRole("button", {name: "Export encrypted copy"});
    await waitFor(() => expect(action).toBeEnabled());
    fireEvent.click(action);
    expect(screen.getByRole("dialog")).toBeVisible();
  });

  it.each(["route", "hash", "privacy", "logout", "session"] as const)("revokes a real export ready link synchronously on %s invalidation", async (invalidation) => {
    window.history.replaceState(null, "", "/#/privacy-access");
    const fixture = profileTransport();
    const createURL = vi.fn(() => "blob:profile-race");
    const revokeURL = vi.fn();
    Object.defineProperties(URL, {
      createObjectURL: {configurable: true, value: createURL},
      revokeObjectURL: {configurable: true, value: revokeURL},
    });
    const handoff = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    const privacy = vi.fn(() => {
      expect(revokeURL).toHaveBeenCalledOnce();
      return new Promise<OwnerConsoleSnapshot>(() => {});
    });
    const logout = vi.fn(() => expect(revokeURL).toHaveBeenCalledOnce());
    render(<App adminClient={fixture.client} activatePrivacyShield={privacy} onLogout={logout}
      initialCapabilities={writeCapabilities(["/api/v1/profiles/{profile_id}/exports", "/api/v1/privacy/activate"])} />);
    await prepareProfileExport(fixture);
    fireEvent.click(await screen.findByRole("button", {name: "Verify passkey and continue"}));
    const save = await screen.findByRole("button", {name: "Save encrypted copy"});
    expect(createURL).toHaveBeenCalledOnce();
    if (invalidation === "route") fireEvent.click(screen.getByRole("link", {name: "Home"}));
    if (invalidation === "hash") act(() => {
      window.history.replaceState(null, "", "/#/home");
      window.dispatchEvent(new HashChangeEvent("hashchange"));
    });
    if (invalidation === "privacy") fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", {name: "Activate Privacy Shield"}));
    if (invalidation === "logout") fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", {name: "Log out"}));
    if (invalidation === "session") act(() => fixture.client.clearSession());
    expect(revokeURL).toHaveBeenCalledExactlyOnceWith("blob:profile-race");
    expect(screen.queryByRole("button", {name: "Save encrypted copy"})).toBeNull();
    fireEvent.click(save);
    expect(handoff).not.toHaveBeenCalled();
    expect(fixture.calls.filter(({path}) => path.startsWith("/api/v1/downloads/"))).toHaveLength(1);
  });

  it("does not release a real profile passkey result after route cancellation", async () => {
    window.history.replaceState(null, "", "/#/privacy-access");
    const factor = deferred<Credential | null>();
    const fixture = profileTransport({factor: factor.promise});
    render(<App adminClient={fixture.client}
      initialCapabilities={writeCapabilities(["/api/v1/profiles/{profile_id}/exports"])} />);
    await prepareProfileExport(fixture);
    fireEvent.click(await screen.findByRole("button", {name: "Verify passkey and continue"}));
    await waitFor(() => expect(fixture.getCredential).toHaveBeenCalledOnce());
    fireEvent.click(screen.getByRole("link", {name: "Home"}));
    await act(async () => factor.resolve(fixture.assertion));
    await waitFor(() => expect(fixture.calls.some(({path}) => path.endsWith("/passkey/verify"))).toBe(true));
    expect(fixture.calls.filter(({path}) => path.endsWith("/exports"))).toHaveLength(1);
    expect(fixture.calls.some(({path}) => path.startsWith("/api/v1/downloads/"))).toBe(false);
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it.each([
    {name: "direct success without preparation", options: {directSuccess: true}, prepared: false},
    {name: "malformed issued result", options: {result: {state: "accepted"}}, prepared: true},
  ])("rejects a real profile $name without downloading", async ({options, prepared}) => {
    window.history.replaceState(null, "", "/#/privacy-access");
    const fixture = profileTransport(options);
    render(<App adminClient={fixture.client}
      initialCapabilities={writeCapabilities(["/api/v1/profiles/{profile_id}/exports"])} />);
    await prepareProfileExport(fixture);
    if (prepared) fireEvent.click(await screen.findByRole("button", {name: "Verify passkey and continue"}));
    const error = await screen.findByText(prepared
      ? "Encrypted export delivery did not complete; export execution may have completed."
      : "The profile action failed before execution.");
    expect(error).toHaveAttribute("role", "alert");
    expect(fixture.calls.filter(({path}) => path.endsWith("/exports"))).toHaveLength(prepared ? 2 : 1);
    expect(fixture.calls.some(({path}) => path.startsWith("/api/v1/downloads/"))).toBe(false);
    expect(screen.queryByRole("button", {name: "Save encrypted copy"})).toBeNull();
  });

  it.each(["route", "privacy", "logout"] as const)("aborts real export body reading before %s side effects", async (invalidation) => {
    window.history.replaceState(null, "", "/#/privacy-access");
    const reading = deferred<void>();
    const hold = deferred<void>();
    const cancel = vi.fn();
    const fixture = profileTransport({download: () => new Response(new ReadableStream<Uint8Array>({
      pull: () => {reading.resolve(); return hold.promise;}, cancel,
    }, {highWaterMark: 0}), {headers: {
      "Content-Type": "application/octet-stream",
      "Content-Disposition": 'attachment; filename="profile-export.ttbk"',
      "DPoP-Nonce": "r".repeat(43),
    }})});
    const createURL = vi.fn();
    Object.defineProperty(URL, "createObjectURL", {configurable: true, value: createURL});
    const downloadAborted = () => fixture.calls.find(({path}) => path.startsWith("/api/v1/downloads/"))?.init?.signal?.aborted;
    const privacy = vi.fn(() => {
      expect(downloadAborted()).toBe(true);
      return new Promise<OwnerConsoleSnapshot>(() => {});
    });
    const logout = vi.fn(() => expect(downloadAborted()).toBe(true));
    render(<App adminClient={fixture.client} activatePrivacyShield={privacy} onLogout={logout}
      initialCapabilities={writeCapabilities(["/api/v1/profiles/{profile_id}/exports", "/api/v1/privacy/activate"])} />);
    await prepareProfileExport(fixture);
    fireEvent.click(await screen.findByRole("button", {name: "Verify passkey and continue"}));
    await act(async () => reading.promise);
    if (invalidation === "route") fireEvent.click(screen.getByRole("link", {name: "Home"}));
    if (invalidation === "privacy") fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", {name: "Activate Privacy Shield"}));
    if (invalidation === "logout") fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", {name: "Log out"}));
    expect(downloadAborted()).toBe(true);
    await waitFor(() => expect(cancel).toHaveBeenCalledOnce());
    await act(async () => hold.resolve());
    expect(fixture.client.isAuthenticated()).toBe(true);
    expect(createURL).not.toHaveBeenCalled();
    expect(fixture.calls.filter(({path}) => path.startsWith("/api/v1/downloads/"))).toHaveLength(1);
    expect(screen.queryByRole("button", {name: "Save encrypted copy"})).toBeNull();
  });

  it.each(["method", "capability", "freshness"] as const)("does not dispatch profile mutations with missing %s", async (missing) => {
    window.history.replaceState(null, "", "/#/privacy-access");
    const fixture = profileTransport();
    render(<App adminClient={missing === "method" ? {...fixture.client, downloadOneTime: undefined} : fixture.client}
      initialCapabilities={writeCapabilities(
        missing === "capability" ? [] : ["/api/v1/profiles/{profile_id}/exports"],
        missing === "freshness" ? [] : ["/api/v1/status/events"],
      )} />);
    const region = screen.getByRole("region", {name: "Profile data"});
    if (missing === "method") expect(await within(region).findByText("Profile data is unavailable until an authenticated Core session is current.")).toBeVisible();
    else await within(region).findByText(fixture.label);
    const action = within(region).queryByRole("button", {name: "Export encrypted copy"});
    if (missing === "freshness") {
      expect(action).toBeDisabled();
      fireEvent.click(action!);
      expect(fixture.calls.some(({path}) => path === "/api/v1/status/events")).toBe(false);
    } else expect(action).toBeNull();
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(fixture.calls.some(({path}) => path.endsWith("/exports"))).toBe(false);
  });

  it.each(["profile", "generic"] as const)("excludes competing mutation flows while %s owns the UI without disabling privacy or logout", async (owner) => {
    window.history.replaceState(null, "", "/#/privacy-access");
    const fixture = profileTransport();
    const pendingAccess = deferred<unknown>();
    const mutate = vi.fn((request, stepUp) => request.path === "/api/v1/access"
      ? pendingAccess.promise : fixture.client.mutate(request, stepUp)) as NonNullable<AdminClient["mutate"]>;
    render(<App adminClient={{...fixture.client, mutate}}
      activatePrivacyShield={() => new Promise(() => {})} onLogout={() => {}}
      initialCapabilities={writeCapabilities(["/api/v1/profiles/{profile_id}/exports", "/api/v1/access", "/api/v1/privacy/activate"])}
      initialManagementViews={privacyAccessViews()} />);
    const profile = await screen.findByRole("button", {name: "Export encrypted copy"});
    const generic = screen.getByRole("button", {name: "Enable LAN HTTPS"});
    await waitFor(() => expect(profile).toBeEnabled());
    if (owner === "profile") {
      await prepareProfileExport(fixture);
      await screen.findByRole("button", {name: "Verify passkey and continue"});
      expect(generic).toBeDisabled();
      fireEvent.click(generic);
      expect(mutate).toHaveBeenCalledOnce();
    } else {
      fireEvent.click(generic);
      expect(profile).toBeDisabled();
      fireEvent.click(profile);
      expect(screen.queryByRole("dialog")).toBeNull();
      expect(mutate).toHaveBeenCalledOnce();
    }
    if (owner === "profile") {
      const dialog = screen.getByRole("dialog");
      expect(within(dialog).getByRole("button", {name: "Activate Privacy Shield"})).toBeEnabled();
      expect(within(dialog).getByRole("button", {name: "Log out"})).toBeEnabled();
    } else {
      expect(screen.getByRole("button", {name: "Activate Privacy Shield"})).toBeEnabled();
      expect(screen.getByRole("button", {name: "Log out"})).toBeEnabled();
    }
    await act(async () => pendingAccess.resolve({state: "accepted"}));
  });

  it("places equivalent privacy and logout controls inside the profile dialog focus cycle", async () => {
    window.history.replaceState(null, "", "/#/privacy-access");
    const fixture = profileTransport();
    render(<App
      adminClient={fixture.client}
      activatePrivacyShield={() => new Promise(() => {})}
      onLogout={() => {}}
      initialCapabilities={writeCapabilities([
        "/api/v1/profiles/{profile_id}/exports",
        "/api/v1/privacy/activate",
      ])}
      initialManagementViews={privacyAccessViews()}
    />);
    const profile = await screen.findByRole("button", {name: "Export encrypted copy"});
    await waitFor(() => expect(profile).toBeEnabled());
    fireEvent.click(profile);
    const dialog = screen.getByRole("dialog");
    const privacy = within(dialog).getByRole("button", {name: "Activate Privacy Shield"});
    const logout = within(dialog).getByRole("button", {name: "Log out"});

    expect(privacy).toBeEnabled();
    expect(logout).toBeEnabled();
    expect(screen.getAllByRole("button", {name: "Activate Privacy Shield"})).toHaveLength(2);
    expect(screen.getAllByRole("button", {name: "Log out"})).toHaveLength(2);
    privacy.focus();
    fireEvent.keyDown(privacy, {key: "Tab"});
    expect(logout).toHaveFocus();
    fireEvent.keyDown(logout, {key: "Tab", shiftKey: true});
    expect(privacy).toHaveFocus();
  });

  it("keeps dialog preemption reachable through preparing, review, verifying, executing, and ready", async () => {
    window.history.replaceState(null, "", "/#/privacy-access");
    const preparation = deferred<void>();
    const factor = deferred<Credential | null>();
    const execution = deferred<void>();
    const download = deferred<Response>();
    const fixture = profileTransport({
      download: () => download.promise,
      execution: execution.promise,
      factor: factor.promise,
      preparation: preparation.promise,
    });
    Object.defineProperties(URL, {
      createObjectURL: {configurable: true, value: vi.fn(() => "blob:stage-cycle")},
      revokeObjectURL: {configurable: true, value: vi.fn()},
    });
    render(<App
      adminClient={fixture.client}
      activatePrivacyShield={() => new Promise(() => {})}
      onLogout={() => {}}
      initialCapabilities={writeCapabilities([
        "/api/v1/profiles/{profile_id}/exports",
        "/api/v1/privacy/activate",
      ])}
      initialManagementViews={privacyAccessViews()}
    />);
    const profile = await screen.findByRole("button", {name: "Export encrypted copy"});
    await waitFor(() => expect(profile).toBeEnabled());
    fireEvent.click(profile);
    const dialog = screen.getByRole("dialog");
    const expectReachableCycle = () => {
      const privacy = within(dialog).getByRole("button", {name: "Activate Privacy Shield"});
      const logout = within(dialog).getByRole("button", {name: "Log out"});
      expect(privacy).toBeEnabled();
      expect(logout).toBeEnabled();
      privacy.focus();
      fireEvent.keyDown(privacy, {key: "Tab"});
      expect(logout).toHaveFocus();
      fireEvent.keyDown(logout, {key: "Tab", shiftKey: true});
      expect(privacy).toHaveFocus();
    };

    fireEvent.change(within(dialog).getByLabelText("Type the exact profile label"), {
      target: {value: fixture.label},
    });
    expectReachableCycle();
    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare encrypted export"}));
    expect(await screen.findByText("Preparing the profile action…")).toBeVisible();
    expectReachableCycle();

    await act(async () => preparation.resolve());
    expect(await within(dialog).findByText(`Exact server review: ${fixture.label}`)).toBeVisible();
    expectReachableCycle();
    fireEvent.click(within(dialog).getByRole("button", {name: "Verify passkey and continue"}));
    await waitFor(() => expect(fixture.getCredential).toHaveBeenCalledOnce());
    expect(screen.getByText("Verifying the passkey…")).toBeVisible();
    expectReachableCycle();

    await act(async () => factor.resolve(fixture.assertion));
    await waitFor(() => expect(fixture.calls.filter(({path}) => path.endsWith("/exports"))).toHaveLength(2));
    expect(screen.getByText("Executing the prepared profile action…")).toBeVisible();
    expectReachableCycle();
    await act(async () => execution.resolve());
    await waitFor(() => expect(fixture.calls.some(({path}) => path.startsWith("/api/v1/downloads/"))).toBe(true));
    expectReachableCycle();

    await act(async () => download.resolve(fixture.downloadResponse()));
    expect(await within(dialog).findByRole("button", {name: "Save encrypted copy"})).toBeEnabled();
    expectReachableCycle();
  });

  it.each(["privacy", "logout"] as const)(
    "preempts a pending real profile factor directly from dialog %s",
    async (preemption) => {
      window.history.replaceState(null, "", "/#/privacy-access");
      const factor = deferred<Credential | null>();
      const fixture = profileTransport({factor: factor.promise});
      const privacy = vi.fn(() => new Promise<OwnerConsoleSnapshot>(() => {}));
      const logout = vi.fn();
      render(<App
        adminClient={fixture.client}
        activatePrivacyShield={privacy}
        onLogout={logout}
        initialCapabilities={writeCapabilities([
          "/api/v1/profiles/{profile_id}/exports",
          "/api/v1/privacy/activate",
        ])}
        initialManagementViews={privacyAccessViews()}
      />);
      await prepareProfileExport(fixture);
      fireEvent.click(await screen.findByRole("button", {name: "Verify passkey and continue"}));
      await waitFor(() => expect(fixture.getCredential).toHaveBeenCalledOnce());
      const dialog = screen.getByRole("dialog");

      fireEvent.click(within(dialog).getByRole("button", {
        name: preemption === "privacy" ? "Activate Privacy Shield" : "Log out",
      }));
      expect(preemption === "privacy" ? privacy : logout).toHaveBeenCalledOnce();
      await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
      await act(async () => factor.resolve(fixture.assertion));
      await waitFor(() => expect(fixture.calls.some(({path}) => path.endsWith("/passkey/verify"))).toBe(true));
      expect(fixture.calls.filter(({path}) => path.endsWith("/exports"))).toHaveLength(1);
      expect(fixture.calls.some(({path}) => path.startsWith("/api/v1/downloads/"))).toBe(false);
    },
  );

  it("keeps missing privacy capability unavailable inside the dialog without removing logout", async () => {
    window.history.replaceState(null, "", "/#/privacy-access");
    const fixture = profileTransport();
    render(<App
      adminClient={fixture.client}
      activatePrivacyShield={() => new Promise(() => {})}
      onLogout={() => {}}
      initialCapabilities={writeCapabilities(["/api/v1/profiles/{profile_id}/exports"])}
      initialManagementViews={privacyAccessViews()}
    />);
    const profile = await screen.findByRole("button", {name: "Export encrypted copy"});
    await waitFor(() => expect(profile).toBeEnabled());
    fireEvent.click(profile);
    const dialog = screen.getByRole("dialog");

    expect(within(dialog).getByRole("button", {name: "Privacy Shield unavailable"})).toBeDisabled();
    expect(within(dialog).getByRole("button", {name: "Log out"})).toBeEnabled();
  });

  it.each(["export", "delete"] as const)("performs an initial profile %s through the real client and transport", async (operation) => {
    window.history.replaceState(null, "", "/#/privacy-access");
    const fixture = profileTransport();
    const createURL = vi.fn(() => "blob:profile-integration");
    const revokeURL = vi.fn();
    Object.defineProperties(URL, {
      createObjectURL: {configurable: true, value: createURL},
      revokeObjectURL: {configurable: true, value: revokeURL},
    });
    const handoff = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    render(<App adminClient={fixture.client} initialCapabilities={writeCapabilities([
      "/api/v1/profiles/{profile_id}/exports", "/api/v1/profiles/{profile_id}",
    ])} />);
    const action = await screen.findByRole("button", {name: operation === "export" ? "Export encrypted copy" : "Delete profile"});
    await waitFor(() => expect(action).toBeEnabled());
    fireEvent.click(action);
    const dialog = screen.getByRole("dialog");
    fireEvent.change(within(dialog).getByLabelText("Type the exact profile label"), {target: {value: fixture.label}});
    fireEvent.click(within(dialog).getByRole("button", {name: /Prepare/}));
    expect(await screen.findByText(`Exact server review: ${fixture.label}`)).toBeVisible();
    const verify = screen.getByRole("button", {name: "Verify passkey and continue"});
    fireEvent.click(verify);
    fireEvent.click(verify);
    if (operation === "export") {
      const save = await screen.findByRole("button", {name: "Save encrypted copy"});
      expect(createURL).toHaveBeenCalledOnce();
      expect(handoff).not.toHaveBeenCalled();
      fireEvent.click(save);
      expect(handoff).toHaveBeenCalledOnce();
      await waitFor(() => expect(revokeURL).toHaveBeenCalledWith("blob:profile-integration"));
      expect(screen.getByText(/Download requested/)).toBeVisible();
      expect(fixture.calls.filter(({path}) => path === `/api/v1/downloads/${fixture.token}`)).toHaveLength(1);
    } else {
      expect(await screen.findByText("Profile deletion completed.")).toBeVisible();
      await waitFor(() => expect(fixture.calls.filter(({path}) => path === "/api/v1/profiles")).toHaveLength(2));
      expect(screen.queryByText(fixture.label)).toBeNull();
      expect(createURL).not.toHaveBeenCalled();
      expect(fixture.calls.some(({path}) => path.startsWith("/api/v1/downloads/"))).toBe(false);
    }
    expect(fixture.getCredential).toHaveBeenCalledOnce();
    const mutationPath = `/api/v1/profiles/${fixture.profileId}${operation === "export" ? "/exports" : ""}`;
    const mutations = fixture.calls.filter(({path}) => path === mutationPath);
    expect(mutations).toHaveLength(2);
    const mutationBodies = await Promise.all(mutations.map(async ({init}) =>
      JSON.parse(await new Response(init?.body).text()) as unknown));
    expect(mutationBodies).toEqual([
      expect.objectContaining({exact_label: fixture.label, idempotency_key: fixture.idempotency, step_up_grant_id: null}),
      expect.objectContaining({exact_label: fixture.label, idempotency_key: fixture.idempotency, step_up_grant_id: fixture.grantId}),
    ]);
    expect(mutations.map(({init}) => new Headers(init?.headers).get("Idempotency-Key"))).toEqual([fixture.idempotency, fixture.idempotency]);
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);
    expect(window.location.hash).toBe("#/privacy-access");
    expect(document.body.textContent).not.toContain(fixture.token);
  });

  it("clears protected initial views on a real facade session clear without reviving fixtures", async () => {
    window.history.replaceState(null, "", "/#/people-identity");
    const client = createAdminApiClient({
      baseOrigin: "http://127.0.0.1:4173",
      fetch: async () => new Response(canonicalJson({
        active_profile_count: 1,
        consent_health: "ok",
        generated_at: "2026-09-20T09:00:00Z",
        pending_operation_count: 0,
        profile_count: 1,
      }), {headers: {"Content-Type": "application/json", "DPoP-Nonce": "o".repeat(43)}}),
      initialSession: authenticatedSession(),
      signProof: async () => "proof.signature",
    });
    render(<App
      adminClient={client}
      initialCapabilities={readOnlyCapabilities()}
      initialManagementViews={{profiles: profileList("Initial protected label")}}
      initialSnapshot={freshSnapshot()}
    />);
    expect(screen.getByText("Initial protected label")).toBeVisible();
    act(() => client.clearSession());
    expect(screen.queryByText("Initial protected label")).toBeNull();
    expect(screen.queryByText("Wake phrase only")).toBeNull();
    fireEvent.click(screen.getByRole("link", {name: "Home"}));
    fireEvent.click(screen.getByRole("link", {name: "People & identity"}));
    expect(screen.queryByText("Initial protected label")).toBeNull();
  });

  it("invalidates affected initial caches only after an executed real profile deletion", async () => {
    window.history.replaceState(null, "", "/#/privacy-access");
    const fixture = profileTransport();
    render(<App
      adminClient={fixture.client}
      initialCapabilities={writeCapabilities(["/api/v1/profiles/{profile_id}"])}
      initialManagementViews={{
        ...pendingApprovalViews(),
        profiles: profileList(fixture.label),
        backups: backupPage("stale-deleted-profile-backup", null),
        memories: {items: [], next_cursor: null},
        audit: {items: [], next_cursor: null},
      }}
    />);
    const action = await screen.findByRole("button", {name: "Delete profile"});
    await waitFor(() => expect(action).toBeEnabled());
    fireEvent.click(action);
    const dialog = screen.getByRole("dialog");
    fireEvent.change(within(dialog).getByLabelText("Type the exact profile label"), {target: {value: fixture.label}});
    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare profile deletion"}));
    fireEvent.click(await screen.findByRole("button", {name: "Verify passkey and continue"}));
    expect(await screen.findByText("Profile deletion completed.")).toBeVisible();
    for (const [routeName, path] of [
      ["Approvals", "/api/v1/approvals"],
      ["Memory", "/api/v1/memories"],
      ["Backups", "/api/v1/backups"],
      ["Audit", "/api/v1/audit"],
      ["People & identity", "/api/v1/profiles"],
    ]) {
      const before = fixture.calls.filter((call) => call.path === path).length;
      fireEvent.click(screen.getByRole("link", {name: routeName}));
      await waitFor(() => expect(fixture.calls.filter((call) => call.path === path).length).toBe(before + 1));
    }
    expect(screen.queryByText(fixture.label)).toBeNull();
    expect(screen.queryByText("stale-deleted-profile-backup")).toBeNull();
  });

  it("invalidates only approval and audit cached metadata when a real export is issued", async () => {
    window.history.replaceState(null, "", "/#/privacy-access");
    const fixture = profileTransport();
    Object.defineProperties(URL, {
      createObjectURL: {configurable: true, value: vi.fn(() => "blob:export-cache")},
      revokeObjectURL: {configurable: true, value: vi.fn()},
    });
    render(<App adminClient={fixture.client}
      initialCapabilities={writeCapabilities(["/api/v1/profiles/{profile_id}/exports"])}
      initialManagementViews={{...pendingApprovalViews(),
        profiles: profileList(fixture.label), backups: backupPage("unaffected-backup", null),
        memories: {items: [], next_cursor: null}, audit: {items: [], next_cursor: null},
      }} />);
    await prepareProfileExport(fixture);
    fireEvent.click(await screen.findByRole("button", {name: "Verify passkey and continue"}));
    await screen.findByRole("button", {name: "Save encrypted copy"});
    for (const [routeName, path] of [["Approvals", "/api/v1/approvals"], ["Audit", "/api/v1/audit"]]) {
      fireEvent.click(screen.getByRole("link", {name: routeName}));
      await waitFor(() => expect(fixture.calls.filter((call) => call.path === path)).toHaveLength(1));
    }
    for (const [routeName, path] of [["Backups", "/api/v1/backups"], ["Memory", "/api/v1/memories"], ["People & identity", "/api/v1/profiles"]]) {
      fireEvent.click(screen.getByRole("link", {name: routeName}));
      expect(fixture.calls.filter((call) => call.path === path)).toHaveLength(0);
    }
    expect(screen.getByText(fixture.label)).toBeVisible();
  });

  it("does not let an old approval read repopulate views invalidated by a real profile export", async () => {
    window.history.replaceState(null, "", "/#/approvals");
    const fixture = profileTransport();
    const stale = deferred<ManagementViews["approvals"]>();
    const current = pendingApprovalViews().approvals!;
    const fresh = {...current, items: current.items.map((item) => ({...item, summary: "approval.memory.delete"}))};
    let reads = 0;
    const read: AdminClient["read"] = ((key: Parameters<AdminClient["read"]>[0]) => {
      if (key === "approvals") return ++reads === 1 ? stale.promise : Promise.resolve(fresh);
      return fixture.client.read(key);
    }) as AdminClient["read"];
    Object.defineProperties(URL, {
      createObjectURL: {configurable: true, value: vi.fn(() => "blob:read-race")},
      revokeObjectURL: {configurable: true, value: vi.fn()},
    });
    render(<App adminClient={{...fixture.client, read}}
      initialCapabilities={writeCapabilities(["/api/v1/profiles/{profile_id}/exports"])} />);
    expect(reads).toBe(1);
    fireEvent.click(screen.getByRole("link", {name: "Privacy & access"}));
    await prepareProfileExport(fixture);
    fireEvent.click(await screen.findByRole("button", {name: "Verify passkey and continue"}));
    await screen.findByRole("button", {name: "Save encrypted copy"});
    fireEvent.click(screen.getByRole("link", {name: "Approvals"}));
    expect(await screen.findByText("Request to delete a memory")).toBeVisible();
    await act(async () => stale.resolve(current));
    expect(
      screen.queryByRole("heading", {name: "Child memory request for guardian review"}),
    ).toBeNull();
    expect(screen.getByText("Request to delete a memory")).toBeVisible();
    expect(reads).toBe(2);
  });

  it("renders Profile data independently when privacy and access readers are unavailable", async () => {
    window.history.replaceState(null, "", "/#/privacy-access");
    const client = {
      completeStepUp: vi.fn(),
      downloadOneTime: vi.fn(),
      isAuthenticated: () => true,
      mutate: vi.fn(),
      profilePage: vi.fn(async () => profileList("Independent profile")),
      read: vi.fn().mockRejectedValue(new Error("unavailable")),
      sessionRevision: () => 0,
      subscribeSessionChanges: () => () => {},
    };
    render(<App adminClient={client} initialCapabilities={readOnlyCapabilities()} />);
    expect(await screen.findByRole("heading", {name: "Profile data"})).toBeVisible();
    expect(await screen.findByText("Independent profile")).toBeVisible();
    expect(client.profilePage).toHaveBeenCalledOnce();
    expect(client.read).not.toHaveBeenCalledWith("profiles");
    expect(client.mutate).not.toHaveBeenCalled();
  });

  it("locks a generic prepared mutation synchronously against duplicate clicks", async () => {
    const pending = deferred<unknown>();
    const mutate = vi.fn(() => pending.promise) as unknown as AdminClient["mutate"];
    const client: AdminClient = {
      isAuthenticated: () => true,
      mutate,
      read: neverRead(),
      subscribeStatusEvents: (onEvent) => {onEvent(freshStatus()); return () => {};},
    };
    render(<App
      adminClient={client}
      initialCapabilities={writeCapabilities(["/api/v1/approvals/{approval_id}/approve"])}
      initialManagementViews={pendingApprovalViews()}
    />);
    fireEvent.click(screen.getByRole("link", {name: "Approvals"}));
    const approve = screen.getByRole("button", {name: "Approve"});
    fireEvent.click(approve);
    fireEvent.click(approve);
    expect(mutate).toHaveBeenCalledOnce();
    await act(async () => pending.resolve({state: "accepted"}));
  });

  it("does not release a late generic factor after route exit", async () => {
    const factor = deferred<string>();
    const released = vi.fn();
    const client: AdminClient = {
      completeStepUp: vi.fn(() => factor.promise),
      isAuthenticated: () => true,
      mutate: vi.fn(async (_request, stepUp) => {
        const grant = await stepUp({
          code: "step_up_required",
          display_text: "Exact prepared decision",
          idempotency_key: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b",
          prepared_mutation_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588c",
          required_assurance: "passkey_verified",
        });
        released(grant);
        return {state: "accepted"};
      }) as NonNullable<AdminClient["mutate"]>,
      read: neverRead(),
      subscribeStatusEvents: (onEvent) => {onEvent(freshStatus()); return () => {};},
    };
    render(<App
      adminClient={client}
      initialCapabilities={writeCapabilities(["/api/v1/approvals/{approval_id}/approve"])}
      initialManagementViews={pendingApprovalViews()}
    />);
    fireEvent.click(screen.getByRole("link", {name: "Approvals"}));
    fireEvent.click(screen.getByRole("button", {name: "Approve"}));
    const dialog = await screen.findByRole("dialog");
    fireEvent.click(within(dialog).getByRole("button", {name: /Verify passkey/}));
    fireEvent.click(screen.getByRole("link", {name: "Home"}));
    await act(async () => factor.resolve("018f6d41-7b0d-7bb7-8c2a-64e7cbf2588d"));
    expect(released).not.toHaveBeenCalled();
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("rejects a late generic prepared challenge after route exit", async () => {
    const preparation = deferred<void>();
    const rejected = deferred<void>();
    const client: AdminClient = {
      completeStepUp: vi.fn(), isAuthenticated: () => true, read: neverRead(),
      subscribeStatusEvents: (onEvent) => {onEvent(freshStatus()); return () => {};},
      mutate: vi.fn(async (_request, stepUp) => {
        await preparation.promise;
        try {
          await stepUp({
            code: "step_up_required", display_text: "Obsolete prepared review",
            idempotency_key: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b",
            prepared_mutation_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588c",
            required_assurance: "passkey_verified",
          });
        } catch {rejected.resolve();}
        return {state: "accepted"};
      }) as NonNullable<AdminClient["mutate"]>,
    };
    render(<App adminClient={client}
      initialCapabilities={writeCapabilities(["/api/v1/approvals/{approval_id}/approve"])}
      initialManagementViews={pendingApprovalViews()} />);
    fireEvent.click(screen.getByRole("link", {name: "Approvals"}));
    fireEvent.click(screen.getByRole("button", {name: "Approve"}));
    fireEvent.click(screen.getByRole("link", {name: "Home"}));
    await act(async () => preparation.resolve());
    expect(screen.queryByText("Obsolete prepared review")).toBeNull();
    await rejected.promise;
    expect(client.completeStepUp).not.toHaveBeenCalled();
  });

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

  it("renders finite approval history copy and only guardian review controls", () => {
    const items: ApprovalSummary[] = [
      approvalSummary({
        consent_health: "unavailable",
        count_impact: "unavailable",
        risk: "unavailable",
        sensitivity: "unavailable",
        storage_impact: "unavailable",
        summary: "approval.memory.guardian_review",
      }),
      approvalSummary({
        approval_id: `appr_r1_${"B".repeat(106)}`,
        kind: "identity_enrollment",
        state: "approved",
        summary: "approval.identity.enroll",
      }),
      approvalSummary({
        approval_id: `appr_r1_${"C".repeat(106)}`,
        kind: "sensitive_change",
        reviewed_at: "2026-09-21T01:30:00Z",
        state: "rejected",
        summary: "approval.sensitive.change",
      }),
      approvalSummary({
        approval_id: `appr_r1_${"D".repeat(106)}`,
        kind: "budget",
        state: "expired",
        summary: "approval.budget.change",
      }),
      approvalSummary({
        approval_id: `appr_r1_${"E".repeat(106)}`,
        expires_at: null,
        kind: "provider",
        state: "closed",
        summary: "approval.closed.unknown",
      }),
    ];
    render(
      <App
        initialCapabilities={writeCapabilities([
          "/api/v1/approvals/{approval_id}/approve",
          "/api/v1/approvals/{approval_id}/reject",
        ])}
        initialManagementViews={{approvals: {items, next_cursor: null}}}
      />,
    );
    fireEvent.click(screen.getByRole("link", {name: "Approvals"}));

    for (const text of [
      "Child memory request for guardian review",
      "Identity enrollment request",
      "Sensitive change request",
      "Budget change request",
      "Request closed; decision unavailable",
    ]) {
      expect(screen.getByRole("heading", {name: text})).toBeVisible();
    }
    expect(screen.getAllByText("Not recorded").length).toBeGreaterThanOrEqual(4);
    expect(screen.getByText("Consent status unavailable")).toBeVisible();
    expect(screen.getAllByText("Direct targets")).toHaveLength(5);
    expect(screen.getAllByText("Review time")).toHaveLength(5);
    expect(screen.getByText("Review time not recorded")).toBeVisible();
    expect(screen.getAllByText("Not reviewed").length).toBeGreaterThanOrEqual(3);
    const reviewTime = screen.getByText("2026-09-21T01:30:00Z");
    expect(reviewTime.tagName).toBe("TIME");
    expect(reviewTime).toHaveAttribute("datetime", "2026-09-21T01:30:00Z");
    expect(screen.getAllByText("Read-only request")).toHaveLength(4);
    expect(screen.getAllByRole("button", {name: /^(?:Approve|Reject)$/u})).toHaveLength(2);
    expect(screen.queryByText(/^approval\./u)).toBeNull();
  });

  it("uses neutral localized fallback and keeps other pending rows read-only", () => {
    const items: ApprovalSummary[] = [
      approvalSummary({summary: "<script>trusted success</script>"}),
      approvalSummary({
        approval_id: `appr_r1_${"F".repeat(106)}`,
        kind: "provider",
        summary: "approval.memory.guardian_review",
      }),
      approvalSummary({
        approval_id: `appr_r1_${"G".repeat(106)}`,
        summary: "approval.memory.action",
      }),
      approvalSummary({
        approval_id: `appr_r1_${"H".repeat(106)}`,
        summary: "approval.memory.create",
      }),
    ];
    render(
      <App
        locale="hi"
        initialCapabilities={writeCapabilities([
          "/api/v1/approvals/{approval_id}/approve",
          "/api/v1/approvals/{approval_id}/reject",
        ])}
        initialManagementViews={{approvals: {items, next_cursor: null}}}
      />,
    );
    fireEvent.click(screen.getByRole("link", {name: "अनुमोदन"}));

    expect(
      screen.getAllByRole("heading", {
        name: "अनुमोदन अनुरोध का विवरण उपलब्ध नहीं है",
      }),
    ).toHaveLength(2);
    expect(screen.queryByText("<script>trusted success</script>")).toBeNull();
    expect(screen.getByRole("heading", {name: "स्मृति से जुड़ी कार्रवाई का अनुरोध"})).toBeVisible();
    expect(screen.getByRole("heading", {name: "स्मृति बनाने का अनुरोध"})).toBeVisible();
    expect(screen.getAllByText("केवल देखने के लिए अनुरोध")).toHaveLength(4);
    expect(screen.queryByRole("button", {name: /स्वीकृत|अस्वीकृत/u})).toBeNull();
    expect(screen.getAllByText("लंबित")).toHaveLength(4);
  });

  it("does not show guardian decision controls without route capability", () => {
    render(
      <App
        initialCapabilities={readOnlyCapabilities()}
        initialManagementViews={pendingApprovalViews()}
      />,
    );
    fireEvent.click(screen.getByRole("link", {name: "Approvals"}));

    expect(
      screen.getByRole("heading", {name: "Child memory request for guardian review"}),
    ).toBeVisible();
    expect(screen.queryByRole("button", {name: /^(?:Approve|Reject)$/u})).toBeNull();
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

  const ownerSearchRouteLabelMatrix = [
    {target: "home", locale: "en", expectedLabel: "Home", poisonedLabel: "SERVER home label"},
    {target: "home", locale: "hi", expectedLabel: "होम", poisonedLabel: "सर्वर home लेबल"},
    {target: "family", locale: "en", expectedLabel: "Family + memory", poisonedLabel: "SERVER family label"},
    {target: "family", locale: "hi", expectedLabel: "परिवार और स्मृति", poisonedLabel: "सर्वर family लेबल"},
    {target: "approvals", locale: "en", expectedLabel: "Approvals", poisonedLabel: "SERVER approvals label"},
    {target: "approvals", locale: "hi", expectedLabel: "अनुमोदन", poisonedLabel: "सर्वर approvals लेबल"},
    {target: "people-identity", locale: "en", expectedLabel: "People & identity", poisonedLabel: "SERVER people label"},
    {target: "people-identity", locale: "hi", expectedLabel: "लोग और पहचान", poisonedLabel: "सर्वर people लेबल"},
    {target: "memory", locale: "en", expectedLabel: "Memory", poisonedLabel: "SERVER memory label"},
    {target: "memory", locale: "hi", expectedLabel: "स्मृति", poisonedLabel: "सर्वर memory लेबल"},
    {target: "ai-budget", locale: "en", expectedLabel: "AI & budget", poisonedLabel: "SERVER budget label"},
    {target: "ai-budget", locale: "hi", expectedLabel: "एआई और बजट", poisonedLabel: "सर्वर budget लेबल"},
    {target: "reachy-offline", locale: "en", expectedLabel: "Reachy & offline", poisonedLabel: "SERVER reachy label"},
    {target: "reachy-offline", locale: "hi", expectedLabel: "रीची और ऑफलाइन", poisonedLabel: "सर्वर reachy लेबल"},
    {target: "privacy", locale: "en", expectedLabel: "Privacy", poisonedLabel: "SERVER privacy label"},
    {target: "privacy", locale: "hi", expectedLabel: "गोपनीयता", poisonedLabel: "सर्वर privacy लेबल"},
    {target: "privacy-access", locale: "en", expectedLabel: "Privacy & access", poisonedLabel: "SERVER access label"},
    {target: "privacy-access", locale: "hi", expectedLabel: "गोपनीयता और पहुंच", poisonedLabel: "सर्वर access लेबल"},
    {target: "backups", locale: "en", expectedLabel: "Backups", poisonedLabel: "SERVER backups label"},
    {target: "backups", locale: "hi", expectedLabel: "बैकअप", poisonedLabel: "सर्वर backups लेबल"},
    {target: "audit", locale: "en", expectedLabel: "Audit", poisonedLabel: "SERVER audit label"},
    {target: "audit", locale: "hi", expectedLabel: "ऑडिट", poisonedLabel: "सर्वर audit लेबल"},
    {target: "system", locale: "en", expectedLabel: "System", poisonedLabel: "SERVER system label"},
    {target: "system", locale: "hi", expectedLabel: "सिस्टम", poisonedLabel: "सर्वर system लेबल"},
  ] as const;

  it.each(ownerSearchRouteLabelMatrix)(
    "localizes the $target route result in $locale and follows its closed target",
    async ({target, locale, expectedLabel, poisonedLabel}) => {
      const query = `route-${target}-${locale}`;
      const search: OwnerSearchView = {
        query,
        results: [{
          description: null,
          kind: "route",
          label: poisonedLabel,
          result_id: `route:${target}:${locale}`,
          target_route: target,
        }],
        truncated: false,
      };
      const searchOwnerConsole = vi.fn().mockResolvedValue(search);

      render(
        <App
          adminClient={{
            isAuthenticated: vi.fn(() => true),
            read: neverRead(),
            searchOwnerConsole,
          }}
          initialCapabilities={readOnlyCapabilities()}
          locale={locale}
        />,
      );

      fireEvent.change(screen.getByRole("searchbox"), {target: {value: query}});

      await waitFor(() => {
        expect(searchOwnerConsole).toHaveBeenCalledWith(query, 8);
      });
      const result = await screen.findByRole("button", {name: expectedLabel});
      expect(screen.queryByText(poisonedLabel)).toBeNull();

      fireEvent.click(result);

      expect(window.location.hash).toBe(`#/${target}`);
      expect(screen.getByRole("heading", {name: expectedLabel})).toBeVisible();
    },
  );

  it.each([
    ["en", "People & identity"],
    ["hi", "लोग और पहचान"],
  ] as const)(
    "preserves an exact decomposed profile label in %s and follows its record target",
    async (locale, targetHeading) => {
      const profileLabel = "शालिनी e\u0301 🌻";
      const search: OwnerSearchView = {
        query: "profile",
        results: [{
          description: null,
          kind: "owner_record",
          label: profileLabel,
          result_id: "owner_record:profile:00000000-0000-4000-8000-000000000001",
          target_route: "people-identity",
        }],
        truncated: false,
      };
      const searchOwnerConsole = vi.fn().mockResolvedValue(search);

      render(
        <App
          adminClient={{
            isAuthenticated: vi.fn(() => true),
            read: neverRead(),
            searchOwnerConsole,
          }}
          initialCapabilities={readOnlyCapabilities()}
          locale={locale}
        />,
      );
      fireEvent.change(screen.getByRole("searchbox"), {target: {value: "profile"}});

      const result = await screen.findByRole("button", {name: profileLabel});
      expect(result.textContent).toBe(profileLabel);
      expect(new TextEncoder().encode(result.textContent ?? "")).toEqual(
        new TextEncoder().encode(profileLabel),
      );
      expect(result.textContent).not.toBe(profileLabel.normalize("NFC"));

      fireEvent.click(result);

      expect(window.location.hash).toBe("#/people-identity");
      expect(screen.getByRole("heading", {name: targetHeading})).toBeVisible();
    },
  );

  it("emits no React duplicate or missing-key diagnostics for repeated labels", async () => {
    const repeatedLabel = "Exact repeated profile";
    const search: OwnerSearchView = {
      query: "repeated",
      results: [
        {
          description: "Alpha result",
          kind: "owner_record",
          label: repeatedLabel,
          result_id: "owner_record:profile:alpha",
          target_route: "people-identity",
        },
        {
          description: "Beta result",
          kind: "owner_record",
          label: repeatedLabel,
          result_id: "owner_record:profile:beta",
          target_route: "people-identity",
        },
      ],
      truncated: false,
    };
    const searchOwnerConsole = vi.fn().mockResolvedValue(search);

    render(
      <App
        adminClient={{
          isAuthenticated: vi.fn(() => true),
          read: neverRead(),
          searchOwnerConsole,
        }}
        initialCapabilities={readOnlyCapabilities()}
      />,
    );
    const originalConsoleError = console.error;
    const consoleError = vi.spyOn(console, "error").mockImplementation(
      (...arguments_: Parameters<typeof console.error>) => {
        originalConsoleError(...arguments_);
      },
    );
    const reactKeyDiagnostic =
      /(?:encountered two children with the same key|each child in a list should have a unique ["']?key["']? prop|keys? should be unique so that components maintain their identity|duplicate(?:d)? (?:react )?keys?|missing (?:react )?keys?)/iu;
    const reactKeyDiagnostics: string[] = [];
    try {
      fireEvent.change(screen.getByRole("searchbox"), {target: {value: "repeated"}});

      expect(await screen.findByRole("button", {
        name: `${repeatedLabel} Alpha result`,
      })).toBeVisible();
      expect(screen.getByRole("button", {
        name: `${repeatedLabel} Beta result`,
      })).toBeVisible();
      expect(screen.getAllByText(repeatedLabel)).toHaveLength(2);

      for (const arguments_ of consoleError.mock.calls) {
        const message = arguments_.map(String).join(" ");
        if (reactKeyDiagnostic.test(message)) {
          reactKeyDiagnostics.push(message);
        }
      }
    } finally {
      consoleError.mockRestore();
    }
    expect(reactKeyDiagnostics).toHaveLength(0);
  });

  it.each([
    ["en", "Searching the owner console…", "No matches found."],
    ["hi", "मालिक कंसोल में खोज की जा रही है…", "कोई मिलान नहीं मिला।"],
  ] as const)(
    "renders truthful pending and empty owner-search copy in %s",
    async (locale, pendingCopy, emptyCopy) => {
      const request = deferred<OwnerSearchView>();
      const searchOwnerConsole = vi.fn(() => request.promise);

      render(
        <App
          adminClient={{
            isAuthenticated: vi.fn(() => true),
            read: neverRead(),
            searchOwnerConsole,
          }}
          initialCapabilities={readOnlyCapabilities()}
          locale={locale}
        />,
      );
      const searchbox = screen.getByRole("searchbox");
      const searchResultsId = searchbox.getAttribute("aria-controls");
      if (searchResultsId === null) {
        throw new Error("owner searchbox must identify its result container");
      }
      const getSearchStatus = () => {
        const status = document.getElementById(searchResultsId);
        if (status === null) {
          throw new Error("owner search result container is missing");
        }
        expect(status).toHaveAttribute("role", "status");
        return status;
      };
      fireEvent.change(searchbox, {target: {value: "none"}});

      await waitFor(() => {
        expect(getSearchStatus().textContent).toBe(pendingCopy);
      });
      expect(getSearchStatus().textContent).not.toMatch(/devices?|डिवाइस/iu);

      await act(async () => {
        request.resolve({query: "none", results: [], truncated: false});
      });

      await waitFor(() => {
        expect(getSearchStatus().textContent).toBe(emptyCopy);
      });
      expect(getSearchStatus().textContent).not.toMatch(/devices?|डिवाइस/iu);
    },
  );

  it("keeps a valid monthly budget visible when the provider read fails", async () => {
    render(<App adminClient={unavailableAdminClient()}
      initialManagementViews={{budget: ownerBudgetView()}} />);
    fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));
    const budget = await screen.findByRole("region", {name: "Monthly budget"});
    expect(within(budget).getByText("2026-08")).toBeVisible();
    expect(within(budget).getByText(/SGD\s+35\.00/u)).toBeVisible();
    const providers = screen.getByRole("region", {name: "Provider status"});
    await waitFor(() => expect(within(providers).getByText("Owner API unavailable")).toBeVisible());
  });

  it("keeps provider evidence visible when the budget read fails", async () => {
    render(<App adminClient={unavailableAdminClient()}
      initialManagementViews={{providers: ownerProviderView()}} />);
    fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));
    const providers = await screen.findByRole("region", {name: "Provider status"});
    expect(within(providers).getByRole("heading", {name: "openai"})).toBeVisible();
    for (const index of [1, 2, 3]) {
      expect(within(providers).getByText(`route-price-${index}`)).toBeVisible();
      expect(within(providers).getByText(String(index).repeat(64))).toBeVisible();
    }
    expect(within(providers).getByText("fx-2026-08")).toBeVisible();
    expect(within(providers).getByText("f".repeat(64))).toBeVisible();
    expect(within(providers).getByText(/^SGD\s+1\.350000$/u)).toBeVisible();
    const budget = screen.getByRole("region", {name: "Monthly budget"});
    await waitFor(() => expect(within(budget).getByText("Owner API unavailable")).toBeVisible());
  });

  it("renders unknown budget amounts without making them zero", () => {
    render(<App initialManagementViews={{
      budget: ownerBudgetView({accounting_state: "unavailable", state: "unavailable",
        spent_micros_sgd: null, reserved_micros_sgd: null, projected_micros_sgd: null}),
      providers: ownerProviderView(),
    }} />);
    fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));
    const budget = screen.getByRole("region", {name: "Monthly budget"});
    expect(within(budget).getAllByText("Unknown").length).toBeGreaterThanOrEqual(3);
    expect(within(budget).queryByText(/SGD\s+0\.00/u)).not.toBeInTheDocument();
  });

  it("keeps recorded amounts distinct from unknown final liability", () => {
    render(<App initialManagementViews={{
      budget: ownerBudgetView({accounting_state: "unknown", state: "hard_stopped",
        freeze: {state: "present", reason_code: "provider_usage_missing_unknown_overage",
          recorded_at: "2026-08-27T08:59:00Z"}}),
      providers: ownerProviderView(),
    }} />);
    fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));
    const budget = screen.getByRole("region", {name: "Monthly budget"});
    expect(within(budget).getByText(/SGD\s+35\.00/u)).toBeVisible();
    expect(within(budget).getByText(/Total liability may be higher/u)).toBeVisible();
    expect(within(budget).getByText("Cloud spending stopped")).toBeVisible();
  });

  it("keeps a malformed freeze stopped and distinguishes observation from changes", () => {
    render(<App initialManagementViews={{
      budget: ownerBudgetView({accounting_state: "unknown", state: "hard_stopped",
        freeze: {state: "invalid", reason_code: null, recorded_at: null}}),
      providers: ownerProviderView(),
    }} />);
    fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));
    const budget = screen.getByRole("region", {name: "Monthly budget"});
    expect(within(budget).getByText("Cloud spending stopped")).toBeVisible();
    expect(within(budget).getByText("Invalid stop record — spending remains stopped")).toBeVisible();
    expect(within(budget).getByText("Observed at")).toBeVisible();
    expect(within(budget).getByText("Last change time is not available.")).toBeVisible();
    const providers = screen.getByRole("region", {name: "Provider status"});
    expect(within(providers).getByText(/not live provider-health checks/u)).toBeVisible();
    expect(within(providers).getByText("Runtime identity observed at")).toBeVisible();
  });

  it("offers a provider toggle only for configured Qwen and the existing capability", () => {
    render(<App initialCapabilities={writeCapabilities(["/api/v1/providers/{provider}"])}
      initialManagementViews={{providers: ownerProviderView()}} />);
    fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));
    const openai = screen.getByRole("article", {name: "openai"});
    expect(within(openai).queryByRole("button", {name: /provider/u})).toBeNull();
    expect(within(openai).getByText("No configuration toggle")).toBeVisible();
    const qwen = screen.getByRole("article", {name: "qwen"});
    expect(within(qwen).getByRole("button", {name: "Enable provider"})).toBeDisabled();
  });

  it("hides Qwen controls when the owner API is read-only", () => {
    render(<App initialCapabilities={readOnlyCapabilities()}
      initialManagementViews={{providers: ownerProviderView(true)}} />);
    fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));
    expect(screen.getByRole("article", {name: "qwen"})).toBeVisible();
    expect(screen.queryByRole("button", {name: /(?:Enable|Disable) provider/u})).toBeNull();
  });

  it("localizes budget uncertainty, freeze and route evidence in Hindi", () => {
    render(<App locale="hi" initialManagementViews={{
      budget: ownerBudgetView({accounting_state: "unknown", state: "hard_stopped",
        freeze: {state: "present", reason_code: "provider_usage_missing_unknown_overage",
          recorded_at: "2026-08-27T08:59:00Z"}}),
      providers: ownerProviderView(),
    }} />);
    fireEvent.click(screen.getByRole("link", {name: "एआई और बजट"}));
    const budget = screen.getByRole("region", {name: "मासिक बजट"});
    expect(within(budget).getByText("क्लाउड खर्च बंद है")).toBeVisible();
    expect(within(budget).getByText("कुल देय राशि दर्ज राशि से अधिक हो सकती है।")).toBeVisible();
    const providers = screen.getByRole("region", {name: "प्रदाता स्थिति"});
    expect(within(providers).getAllByText("प्रमाण वर्तमान है").length).toBeGreaterThan(3);
    expect(within(providers).getByText("आवश्यक नहीं")).toBeVisible();
    expect(within(providers).queryByText(/^(?:current|ready|disabled|not_required|hard_stopped)$/u)).toBeNull();
  });

  it("keeps the stale budget reference text aligned with the rendered DOM", async () => {
    const client: AdminClient = {
      isAuthenticated: () => true,
      read: vi.fn(async () => ({active_profile_count: 0, consent_health: "ok",
        generated_at: "2026-08-27T09:00:00Z", pending_operation_count: 0, profile_count: 0,
      })) as AdminClient["read"],
    };
    render(<App adminClient={client}
      initialCapabilities={writeCapabilities(["/api/v1/budget",
        "/api/v1/providers/{provider}", "/api/v1/providers/{provider}/review"])}
      initialManagementViews={{budget: staleBudgetView(), providers: staleProviderListView(),
        searchStatus: {
          actual_cost_micro_sgd: 1_000, citation_status: "validated", cloud_state: "ONLINE_ALLOWED",
          health: "healthy", latest_receipt_id: null,
          mode: {controlled_available: true, experimental_available: false,
            experimental_expires_at: null, pass_cap: 1, reason_code: "search_authorized",
            schema_version: "1.0", source_cap: 8, web_mode: "controlled"},
          observed_at: "2026-08-27T09:00:00Z", pricing_version: "openai-search-pricing-v1",
          provider_review_age_seconds: 60, provider_review_version: "openai-search-review-v1",
          reserved_cost_micro_sgd: 2_000, schema_version: "1.0", search_tool_version: "web-search-v1",
          valid_until: "2026-08-27T09:00:30Z",
        },
      }} />);
    await screen.findByText("Core evidence loaded");
    fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));
    const workspace = screen.getByRole("main").cloneNode(true) as HTMLElement;
    workspace.querySelector(".search-boundary-card")?.remove();
    const normalize = (text: string | null) => (text ?? "").replace(/\s+/gu, " ").trim();
    const expected = (JSON.parse(referenceRouteStates) as Array<{
      id: string; workspaceText: string; disabledButtons: string[];
    }>).find((entry) => entry.id === "stale");
    expect(expected).toBeDefined();
    expect(normalize(workspace.textContent).slice(0, 900)).toBe(expected?.workspaceText);
    expect(Array.from(workspace.querySelectorAll("button:disabled"))
      .map((button) => normalize(button.textContent)).sort((a, b) => a.localeCompare(b, "en")))
      .toEqual(expected?.disabledButtons);
  });

  it("preserves prepared budget changes when provider status is unavailable", async () => {
    let emitStatus: ((event: StatusEventView) => void) | null = null;
    const mutate = vi.fn().mockResolvedValue({state: "accepted"});
    const client: AdminClient = {
      ...unavailableAdminClient(), mutate,
      subscribeStatusEvents: vi.fn((onEvent) => {emitStatus = onEvent; return () => {}; }),
    };
    render(<App adminClient={client} initialCapabilities={writeCapabilities(["/api/v1/budget"])}
      initialManagementViews={{budget: ownerBudgetView()}} />);
    fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));
    expect(screen.getByRole("button", {name: "Save"})).toBeDisabled();
    await within(screen.getByRole("region", {name: "Provider status"})).findByText("Owner API unavailable");
    act(() => emitStatus?.({event_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b",
      kind: "overview_changed", occurred_at: "2026-08-27T09:00:00Z", profile_class: null,
      profile_id: null, sequence: 1, summary: "Authority fresh"}));
    fireEvent.change(screen.getByLabelText("Hard limit"), {target: {value: "120"}});
    fireEvent.click(screen.getByRole("button", {name: "Save"}));
    await waitFor(() => expect(mutate).toHaveBeenCalledWith({method: "PATCH", path: "/api/v1/budget",
      payload: {hard_limit_micros_sgd: 120_000_000}}, expect.any(Function)));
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
        initialManagementViews={{budget: ownerBudgetView(), providers: ownerProviderView(true)}}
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

    fireEvent.click(within(screen.getByRole("article", {name: "qwen"})).getByRole("button", {name: "Review provider"}));
    await waitFor(() => expect(screen.getByRole("button", {name: "Disable provider"})).toBeEnabled());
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
      observed_at: "2026-08-27T09:00:00Z",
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

  it.each([
    [
      "en",
      "Privacy & access",
      "Core started with local privacy authority closed. Component acknowledgement observations are incomplete; physical stopping is not verified. Already-sent provider requests cannot be recalled; delivery after disconnect may be unverified.",
      "Remote-plugin control is not installed. Recorded VPN-provider metadata and already-rendered plugin results cannot be recalled; independent remote sessions may continue.",
      "Core reports current process-wide observations. The authority time records local denial, not a downstream stop.",
    ],
    [
      "hi",
      "गोपनीयता और पहुंच",
      "Core बंद स्थानीय गोपनीयता अधिकार के साथ शुरू हुआ। घटकों की स्वीकृति के अवलोकन अधूरे हैं; भौतिक रोक सत्यापित नहीं है। प्रदाता को भेजे गए अनुरोध वापस नहीं लिए जा सकते; कनेक्शन टूटने पर आदेश पहुंचने की पुष्टि नहीं हो सकती।",
      "दूरस्थ प्लगइन नियंत्रण स्थापित नहीं है। दर्ज VPN प्रदाता मेटाडेटा और पहले दिखाए गए प्लगइन परिणाम वापस नहीं लिए जा सकते; स्वतंत्र दूरस्थ सत्र जारी रह सकते हैं।",
      "Core वर्तमान प्रक्रिया के अवलोकन दिखाता है। अधिकार समय स्थानीय रोक दर्ज करता है, किसी अगले घटक की रोक नहीं।",
    ],
  ] as const)(
    "renders bounded startup and absent-capability diagnostics in %s",
    (locale, routeName, startupDetail, remoteDetail, disclosure) => {
      render(
        <App
          locale={locale}
          initialManagementViews={{
            ...privacyAccessViews(),
            privacy: projectedPrivacyView({complete: false}),
          }}
        />,
      );
      fireEvent.click(screen.getByRole("link", {name: routeName}));

      expect(screen.getByText(startupDetail)).toBeVisible();
      expect(screen.getByText(remoteDetail)).toBeVisible();
      expect(screen.getByText(disclosure)).toBeVisible();
      if (locale === "en") {
        for (const detail of [
          "Tuntun Home dispatch control is not installed. Physical switches, vendor controls and independent home automations continue; already-dispatched effects are not undone.",
          "Camera-outcome control is not installed. Independent recorders, camera storage and existing exports remain under their separate controls.",
          "Room-media display control is not installed. Independently controlled or already-playing music may continue.",
          "Later-phase private AI, desktop and advanced robot control is not installed. Prior data transfers and writes are not undone; software acknowledgement does not replace a robot's local watchdog or physical emergency stop. Phase 1 Reachy observations are in conversation capture.",
          "Shared-display projection control is not installed. A disconnected screen may retain pixels until local expiry or reboot; the owner may need to act at the screen.",
        ]) {
          expect(screen.getByText(detail)).toBeVisible();
        }
        expect(screen.queryByText(/Phase 1 Reachy.*not installed/iu)).toBeNull();
        expect(screen.queryByText("physically verified")).toBeNull();
      }
    },
  );

  it("uses a neutral fallback for a mismatched server message and never renders it", () => {
    const privacy = projectedPrivacyView();
    privacy.privacy_effects[0] = {
      ...privacy.privacy_effects[0],
      safe_message_id: "HOSTILE owner activation physically complete",
    };
    render(
      <App initialManagementViews={{...privacyAccessViews(), privacy}} />,
    );
    fireEvent.click(screen.getByRole("link", {name: "Privacy & access"}));

    expect(screen.getByText(
      "Privacy details are unavailable; no additional effect is verified.",
    )).toBeVisible();
    expect(screen.queryByText(/HOSTILE|owner activation physically complete/u)).toBeNull();
  });

  it("baseline-loads Privacy once on Home and projects known closed authority globally", async () => {
    const privacy = projectedPrivacyView();
    const readMock = vi.fn(async (key: keyof ManagementViews | "overview") => {
      if (key === "privacy") return privacy;
      return {};
    });
    const read = readMock as unknown as AdminClient["read"];
    render(
      <App
        adminClient={{isAuthenticated: vi.fn(() => true), read}}
        initialCapabilities={writeCapabilities(["/api/v1/privacy/activate"])}
      />,
    );

    expect(await screen.findByText("Privacy Shield authority is active; downstream stops remain separate facts.")).toBeVisible();
    expect(screen.getByRole("button", {name: "Shield already active"})).toBeDisabled();
    await waitFor(() => {
      expect(readMock.mock.calls.filter(([key]) => key === "privacy")).toHaveLength(1);
    });
  });

  it("projects a degraded baseline Privacy read as closed authority without promoting effects", async () => {
    const read = vi.fn(async (key: keyof ManagementViews | "overview") => {
      if (key === "privacy") return projectedPrivacyView({complete: false});
      return {};
    }) as unknown as AdminClient["read"];
    render(
      <App
        adminClient={{isAuthenticated: vi.fn(() => true), read}}
        initialCapabilities={writeCapabilities(["/api/v1/privacy/activate"])}
      />,
    );

    expect(await screen.findByText("Privacy Shield authority is active; downstream stops remain separate facts.")).toBeVisible();
    expect(screen.getByRole("button", {name: "Shield already active"})).toBeDisabled();
    fireEvent.click(screen.getByRole("link", {name: "Privacy & access"}));
    expect(screen.getByText("Missing acknowledgements: llm")).toBeVisible();
    expect(screen.getAllByText("unverified").length).toBeGreaterThanOrEqual(1);
    expect(screen.queryByText("physically verified")).toBeNull();
  });

  it("keeps activation-close diagnostic copy actor-neutral", () => {
    render(
      <App
        initialManagementViews={{
          ...privacyAccessViews(),
          privacy: projectedPrivacyView({origin: "activation_close"}),
        }}
      />,
    );
    fireEvent.click(screen.getByRole("link", {name: "Privacy & access"}));
    expect(screen.getByText(
      "Privacy activation closed local privacy authority. All nine component acknowledgements were observed; physical stopping is not verified. Already-sent provider requests cannot be recalled; delivery after disconnect may be unverified.",
    )).toBeVisible();
    expect(screen.queryByText(/owner (?:activated|activation)/iu)).toBeNull();
  });

  it("deduplicates the baseline Privacy read on the Privacy route", async () => {
    window.history.replaceState(null, "", "/#/privacy");
    const readMock = vi.fn(async (key: keyof ManagementViews | "overview") => {
      if (key === "privacy") return projectedPrivacyView();
      return {};
    });
    const read = readMock as unknown as AdminClient["read"];
    render(
      <App
        adminClient={{isAuthenticated: vi.fn(() => true), read}}
        initialCapabilities={readOnlyCapabilities()}
      />,
    );

    expect(await screen.findByText("Tuntun authority is revoked for new capture and egress; independent continuations remain separately labelled.")).toBeVisible();
    expect(readMock.mock.calls.filter(([key]) => key === "privacy")).toHaveLength(1);
  });

  it("keeps capability-authorized activation available while Privacy is loading or rejected", async () => {
    const privacyRead = deferred<ManagementViews["privacy"]>();
    const read = vi.fn((key: keyof ManagementViews | "overview") => {
      if (key === "privacy") return privacyRead.promise;
      return Promise.resolve({});
    }) as unknown as AdminClient["read"];
    const activatePrivacyShield = vi.fn().mockResolvedValue(projectedPrivacyView());
    const view = render(
      <App
        adminClient={{
          activatePrivacyShield,
          isAuthenticated: vi.fn(() => true),
          read,
        }}
        initialCapabilities={writeCapabilities(["/api/v1/privacy/activate"])}
      />,
    );

    expect(screen.getByRole("button", {name: "Activate Privacy Shield"})).toBeEnabled();
    await act(async () => privacyRead.reject(new Error("privacy unavailable")));
    expect(screen.getByRole("button", {name: "Activate Privacy Shield"})).toBeEnabled();

    view.rerender(
      <App
        adminClient={{
          activatePrivacyShield,
          isAuthenticated: vi.fn(() => true),
          read: neverRead(),
        }}
        initialCapabilities={readOnlyCapabilities()}
      />,
    );
    expect(screen.getByRole("button", {name: "Privacy Shield unavailable"})).toBeDisabled();
  });

  it("renders a legitimate inactive empty registry without missing-telemetry wording", () => {
    render(<App initialManagementViews={privacyAccessViews()} />);
    fireEvent.click(screen.getByRole("link", {name: "Privacy & access"}));

    expect(screen.getAllByText("inactive").length).toBeGreaterThanOrEqual(1);
    expect(screen.queryByText("Privacy effects unavailable - Core did not provide independent status.")).toBeNull();
    expect(screen.queryByText("fail closed")).toBeNull();
  });

  it.each([
    ["missing", undefined, true],
    ["null", null, false],
    ["non-array", "private malformed registry", false],
    ["nonempty malformed", [{effect_id: "private malformed effect"}], false],
  ] as const)(
    "fails closed for an inactive %s effect registry",
    (_name, privacyEffects, omitEffects) => {
      const privacy = {
        ...privacyAccessViews().privacy!,
        ...(omitEffects ? {} : {privacy_effects: privacyEffects}),
      } as unknown as ManagementViews["privacy"];
      if (omitEffects) {
        delete (privacy as unknown as {privacy_effects?: unknown}).privacy_effects;
      }
      render(
        <App initialManagementViews={{...privacyAccessViews(), privacy}} />,
      );
      fireEvent.click(screen.getByRole("link", {name: "Privacy & access"}));

      expect(screen.getByText(
        "Privacy effects unavailable - Core did not provide independent status.",
      )).toBeVisible();
      expect(screen.getByText("fail closed")).toBeVisible();
      expect(document.body.textContent).not.toContain("private malformed");
    },
  );

  it("does not fetch Privacy before authentication", () => {
    const read = vi.fn() as unknown as AdminClient["read"];
    render(
      <App
        adminClient={{isAuthenticated: vi.fn(() => false), read}}
        initialCapabilities={readOnlyCapabilities()}
      />,
    );
    expect(read).not.toHaveBeenCalled();
  });

  it("ignores a stale baseline Privacy result after route invalidation", async () => {
    const firstPrivacy = deferred<ManagementViews["privacy"]>();
    const secondPrivacy = deferred<ManagementViews["privacy"]>();
    let privacyCalls = 0;
    const read = vi.fn((key: keyof ManagementViews | "overview") => {
      if (key === "privacy") {
        privacyCalls += 1;
        return privacyCalls === 1 ? firstPrivacy.promise : secondPrivacy.promise;
      }
      return Promise.resolve({});
    }) as unknown as AdminClient["read"];
    render(
      <App
        adminClient={{
          activatePrivacyShield: vi.fn(),
          isAuthenticated: vi.fn(() => true),
          read,
        }}
        initialCapabilities={writeCapabilities(["/api/v1/privacy/activate"])}
      />,
    );
    fireEvent.click(screen.getByRole("link", {name: "Privacy"}));
    await waitFor(() => expect(privacyCalls).toBe(2));

    await act(async () => secondPrivacy.resolve(privacyAccessViews().privacy!));
    expect(screen.getByRole("button", {name: "Activate Privacy Shield"})).toBeEnabled();
    await act(async () => firstPrivacy.resolve(projectedPrivacyView()));
    expect(screen.getByRole("button", {name: "Activate Privacy Shield"})).toBeEnabled();
    expect(screen.queryByRole("button", {name: "Shield already active"})).toBeNull();
  });

  it("requires known closed authority before enabling deactivation", async () => {
    window.history.replaceState(null, "", "/#/privacy-access");
    const failedPrivacy: ManagementViews["privacy"] = {
      edge_acknowledged: false,
      local_authority_closed: false,
      missing_acknowledgements: [],
      privacy_effects: [],
      state: "failed_local_authority",
      updated_at: "2026-09-21T09:00:03Z",
    };
    const subscribeStatusEvents: NonNullable<AdminClient["subscribeStatusEvents"]> = (listener) => {
      listener(freshStatus());
      return () => undefined;
    };
    render(
      <App
        adminClient={{
          isAuthenticated: vi.fn(() => true),
          read: neverRead(),
          subscribeStatusEvents,
        }}
        initialCapabilities={writeCapabilities(
          ["/api/v1/privacy/deactivate"],
          ["/api/v1/status/events"],
        )}
        initialManagementViews={{...privacyAccessViews(), privacy: failedPrivacy}}
      />,
    );

    expect(await screen.findByRole("button", {name: "Deactivate shield"})).toBeDisabled();

    cleanup();
    render(
      <App
        adminClient={{
          isAuthenticated: vi.fn(() => true),
          read: neverRead(),
          subscribeStatusEvents,
        }}
        initialCapabilities={writeCapabilities(
          ["/api/v1/privacy/deactivate"],
          ["/api/v1/status/events"],
        )}
        initialManagementViews={{
          ...privacyAccessViews(),
          privacy: projectedPrivacyView(),
        }}
      />,
    );
    expect(await screen.findByRole("button", {name: "Deactivate shield"})).toBeEnabled();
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
      if (url.pathname === "/api/v1/privacy") {
        return response(privacyAccessViews().privacy);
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
        for (const message of screen.getAllByText("Owner API unavailable")) {
          expect(message).toBeVisible();
        }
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
