import {act, cleanup, render, screen, waitFor, within} from "@testing-library/react";
import {afterEach, describe, expect, it, vi} from "vitest";

import {App, type AdminClient, type ManagementViews} from "./app";
import {formatTimestampForLocale} from "./i18n";
import referenceRouteStates from "../../../tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt?raw";

const observedAt = "2026-09-21T08:09:10Z";
const asrObservedAt = "2026-09-21T08:05:06Z";

function offline(overrides: Partial<ManagementViews["offline"]> = {}): ManagementViews["offline"] {
  return {
    state: "ready", initialization_state: "ready", offline_asr_available: true,
    privacy_closed: false, asr_observed_at: asrObservedAt, observed_at: observedAt,
    prompt_catalog_version: "guest-1",
    prompt_tests: [
      {prompt_id: "guest_cloud_stt", language: "en", catalog_version: "guest-1", display_text: "Cloud STT consent prompt."},
      {prompt_id: "guest_cloud_stt", language: "hi", catalog_version: "guest-1", display_text: "Cloud STT Hindi consent prompt."},
      {prompt_id: "guest_cloud_stt", language: "hinglish", catalog_version: "guest-1", display_text: "Cloud STT Hinglish consent prompt."},
      {prompt_id: "guest_cloud_reasoning", language: "en", catalog_version: "guest-1", display_text: "Cloud reasoning consent prompt."},
      {prompt_id: "guest_cloud_reasoning", language: "hi", catalog_version: "guest-1", display_text: "Cloud reasoning Hindi consent prompt."},
      {prompt_id: "guest_cloud_reasoning", language: "hinglish", catalog_version: "guest-1", display_text: "Cloud reasoning Hinglish consent prompt."},
      {prompt_id: "guest_cloud_tts", language: "en", catalog_version: "guest-1", display_text: "Cloud TTS consent prompt."},
      {prompt_id: "guest_cloud_tts", language: "hi", catalog_version: "guest-1", display_text: "Cloud TTS Hindi consent prompt."},
      {prompt_id: "guest_cloud_tts", language: "hinglish", catalog_version: "guest-1", display_text: "Cloud TTS Hinglish consent prompt."},
    ],
    ...overrides,
  };
}

function reachy(overrides: Partial<ManagementViews["reachy"]> = {}): ManagementViews["reachy"] {
  return {
    state: "degraded",
    transport_configured: true,
    transport_ready: false,
    authenticated_session_available: true,
    privacy_closed: true,
    gesture_tests: [{gesture: "nod", display_text: "Nod once."}],
    observed_at: observedAt,
    ...overrides,
  };
}

function fact(card: HTMLElement, label: string): HTMLElement {
  const term = within(card).getByText(label, {selector: "dt"});
  const definition = term.nextElementSibling;
  expect(definition?.tagName).toBe("DD");
  return definition as HTMLElement;
}

afterEach(() => {
  cleanup();
  window.history.replaceState(null, "", "/");
});

describe("independent operational status observations", () => {
  it.each([
    ["not_configured", "Not configured", "कॉन्फिगर नहीं है"],
    ["unverified", "Initialization not yet verified", "आरंभीकरण अभी सत्यापित नहीं है"],
    ["checking", "Checking initialization", "आरंभीकरण की जांच जारी है"],
    ["ready", "Initialization observed ready", "आरंभीकरण तैयार देखा गया"],
    ["unavailable", "Initialization unavailable", "आरंभीकरण अनुपलब्ध है"],
    ["stale", "Initialization observation expired", "आरंभीकरण का अवलोकन पुराना हो गया है"],
    ["stopped", "Initialization checks stopped", "आरंभीकरण की जांच बंद है"],
  ] as const)("shows %s initialization in EN/HI without Reachy or action authority", (state, en, hi) => {
    for (const [locale, heading, label, expected, availability, available, unavailable] of [
      ["en", "Offline speech initialization observation", "Initialization state", en, "ASR initialization available", "yes", "no"],
      ["hi", "ऑफलाइन वाक् आरंभीकरण का अवलोकन", "आरंभीकरण की स्थिति", hi, "ASR आरंभीकरण उपलब्ध", "हां", "नहीं"],
    ] as const) {
      window.history.replaceState(null, "", "/#/reachy-offline");
      render(<App locale={locale} initialManagementViews={{offline: offline({
        initialization_state: state,
        state: state === "ready" ? "ready" : "unavailable",
        offline_asr_available: state === "ready",
      })}} />);
      const card = screen.getByRole("article", {name: heading});
      expect(fact(card, label)).toHaveTextContent(expected);
      expect(fact(card, availability)).toHaveTextContent(state === "ready" ? available : unavailable);
      expect(within(card).getByText(state === "ready"
        ? locale === "en" ? "Offline initialization observed ready" : "ऑफलाइन आरंभीकरण तैयार देखा गया"
        : locale === "en" ? "Offline readiness unavailable" : "ऑफलाइन तैयारी अनुपलब्ध है"))
        .toBeVisible();
      for (const prompt of offline().prompt_tests) {
        expect(screen.getByRole("heading", {name: prompt.display_text})).toBeVisible();
      }
      expect(within(card).queryByRole("button")).not.toBeInTheDocument();
      expect(screen.queryByRole("button", {name: "Test offline prompt"})).not.toBeInTheDocument();
      cleanup();
    }
  });

  it.each([
    ["en", "Offline speech initialization observation", "Privacy authority closed", "Unknown", "ASR status observed at", "Response observed at", "Offline readiness unavailable",
      "This is an initialization-only observation. It does not verify microphone or wake-word readiness, guarantee a future turn, or authorize prompt execution."],
    ["hi", "ऑफलाइन वाक् आरंभीकरण का अवलोकन", "गोपनीयता अधिकार बंद", "अज्ञात", "ASR स्थिति के अवलोकन का समय", "प्रतिक्रिया के अवलोकन का समय", "ऑफलाइन तैयारी अनुपलब्ध है",
      "यह केवल आरंभीकरण का अवलोकन है। यह माइक्रोफोन या सक्रियण शब्द की तैयारी सत्यापित नहीं करता, अगली बारी की गारंटी नहीं देता और प्रॉम्प्ट चलाने की अनुमति नहीं देता।"],
  ] as const)("shows unknown privacy, distinct observation times and limits in %s", (locale, heading, privacy, unknown, checked, observed, unavailable, disclaimer) => {
    window.history.replaceState(null, "", "/#/reachy-offline");
    render(<App locale={locale} initialManagementViews={{offline: offline({
      state: "unavailable", offline_asr_available: false, privacy_closed: null,
    })}} />);
    const card = screen.getByRole("article", {name: heading});
    expect(within(card).getByText(unavailable)).toBeVisible();
    expect(fact(card, privacy)).toHaveTextContent(unknown);
    expect(fact(card, checked)).toHaveTextContent(formatTimestampForLocale(locale, asrObservedAt));
    expect(fact(card, observed)).toHaveTextContent(formatTimestampForLocale(locale, observedAt));
    expect(within(card).getByText(disclaimer)).toBeVisible();
  });

  it("shows privacy blocking independently of successful initialization", () => {
    window.history.replaceState(null, "", "/#/reachy-offline");
    render(<App initialManagementViews={{offline: offline({
      state: "privacy_blocked", privacy_closed: true,
    })}} />);
    const card = screen.getByRole("article", {name: "Offline speech initialization observation"});
    expect(within(card).getByText("Blocked by privacy authority")).toBeVisible();
    expect(fact(card, "Initialization state")).toHaveTextContent("Initialization observed ready");
    expect(fact(card, "Privacy authority closed")).toHaveTextContent(/^yes$/u);
    expect(fact(card, "ASR initialization available")).toHaveTextContent(/^yes$/u);
  });

  it.each(["reachy", "offline"] as const)("keeps %s visible while the other read is pending, then fails", async (successful) => {
    window.history.replaceState(null, "", "/#/reachy-offline");
    const failed = successful === "reachy" ? "offline" : "reachy";
    let rejectOther!: (error: Error) => void;
    const other = new Promise<never>((_resolve, reject) => { rejectOther = reject; });
    const client: AdminClient = {
      isAuthenticated: () => true,
      read: vi.fn(async (key: string) => {
        if (key === successful) return successful === "reachy" ? reachy() : offline();
        if (key === failed) return other;
        return new Promise(() => {});
      }) as AdminClient["read"],
    };
    render(<App adminClient={client} initialCapabilities={{
      access_mode: "loopback", event_stream_paths: [], feature_manifest_available: false,
      generated_at: observedAt, lan_https_available: false,
      mutation_paths: ["/api/v1/reachy/gestures/{gesture}/test", "/api/v1/offline/prompts/test"],
      owner_search_available: false, read_paths: ["/api/v1/reachy", "/api/v1/offline"],
    }} />);
    const heading = successful === "reachy" ? "Reachy transport observation" : "Offline speech initialization observation";
    const card = await screen.findByRole("article", {name: heading});
    expect(card).toBeVisible();
    expect(screen.queryByText("Owner API unavailable")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", {name: "Test safe gesture"})).not.toBeInTheDocument();
    expect(screen.queryByRole("button", {name: "Test offline prompt"})).not.toBeInTheDocument();
    await act(async () => { rejectOther(new Error("Private endpoint failure")); });
    expect(await screen.findByText("Owner API unavailable")).toBeVisible();
    expect(screen.queryByText("Private endpoint failure")).not.toBeInTheDocument();
    expect(card).toBeVisible();
    expect(screen.queryByRole("button", {name: "Test safe gesture"})).not.toBeInTheDocument();
    expect(screen.queryByRole("button", {name: "Test offline prompt"})).not.toBeInTheDocument();
  });

  it("keeps degraded Reachy and closed privacy visible without an offline response", () => {
    window.history.replaceState(null, "", "/#/reachy-offline");
    render(<App initialManagementViews={{reachy: reachy()}} />);

    const card = screen.getByRole("article", {name: "Reachy transport observation"});
    expect(within(card).getByText("Transport degraded")).toBeVisible();
    expect(fact(card, "Transport configured")).toHaveTextContent(/^yes$/u);
    expect(fact(card, "Transport ready")).toHaveTextContent(/^no$/u);
    expect(fact(card, "Authenticated session available")).toHaveTextContent(/^yes$/u);
    expect(fact(card, "Privacy authority closed")).toHaveTextContent(/^yes$/u);
    expect(fact(card, "Observed at")).toHaveTextContent(formatTimestampForLocale("en", observedAt));
    expect(within(card).getByText(/does not verify audio, movement or a physical stop/u)).toBeVisible();
    expect(screen.queryByRole("button", {name: "Test safe gesture"})).not.toBeInTheDocument();
  });

  it("shows unknown Reachy facts in Hindi without treating them as negative or ready", () => {
    window.history.replaceState(null, "", "/#/reachy-offline");
    render(<App locale="hi" initialManagementViews={{reachy: reachy({
      state: "unavailable", transport_ready: true,
      authenticated_session_available: null, privacy_closed: null,
    })}} />);

    const card = screen.getByRole("article", {name: "रीची कनेक्शन का अवलोकन"});
    expect(within(card).getByText("तैयारी अपुष्ट है")).toBeVisible();
    expect(fact(card, "प्रमाणित सत्र उपलब्ध")).toHaveTextContent(/^अज्ञात$/u);
    expect(fact(card, "गोपनीयता अधिकार बंद")).toHaveTextContent(/^अज्ञात$/u);
    expect(within(card).getByText(formatTimestampForLocale("hi", observedAt))).toBeVisible();
  });

  it("retains a successful Reachy read when the offline endpoint fails", async () => {
    window.history.replaceState(null, "", "/#/reachy-offline");
    const client: AdminClient = {
      isAuthenticated: () => true,
      read: vi.fn(async (key: string) => {
        if (key === "reachy") return reachy();
        throw new Error("Owner API unavailable");
      }) as AdminClient["read"],
    };
    render(<App adminClient={client} />);
    const card = await screen.findByRole("article", {name: "Reachy transport observation"});
    await waitFor(() => expect(screen.getAllByText("Owner API unavailable").length).toBeGreaterThan(0));
    expect(within(card).getByText("Transport degraded")).toBeVisible();
  });

  it("keeps advertised gesture and prompt tests disabled without fresh owner authority", () => {
    window.history.replaceState(null, "", "/#/reachy-offline");
    render(<App initialCapabilities={{
      access_mode: "loopback", event_stream_paths: [], feature_manifest_available: false,
      generated_at: observedAt, lan_https_available: false,
      mutation_paths: ["/api/v1/reachy/gestures/{gesture}/test", "/api/v1/offline/prompts/test"],
      owner_search_available: false, read_paths: ["/api/v1/reachy", "/api/v1/offline"],
    }} initialManagementViews={{reachy: reachy(), offline: offline()}} />);
    expect(screen.getByRole("button", {name: "Test safe gesture"})).toBeDisabled();
    expect(screen.getByRole("button", {name: "Test offline prompt"})).toBeDisabled();
  });

  it.each([
    ["en", "Owner access configuration", "Loopback only", "Observed at"],
    ["hi", "मालिक पहुंच कॉन्फिगरेशन", "केवल इसी मशीन से पहुंच", "अवलोकन का समय"],
  ] as const)("shows %s access independently of unavailable privacy status", (locale, heading, mode, observed) => {
    window.history.replaceState(null, "", "/#/privacy-access");
    render(<App locale={locale} initialManagementViews={{access: {
      access_mode: "loopback", lan_https: null, observed_at: observedAt,
    }}} />);

    const card = screen.getByRole("article", {name: heading});
    expect(within(card).getByText(mode)).toBeVisible();
    expect(fact(card, observed)).toHaveTextContent(formatTimestampForLocale(locale, observedAt));
    expect(screen.queryByRole("button", {name: /Enable LAN HTTPS/u})).not.toBeInTheDocument();
  });

  it("retains a successful access read after the privacy request rejects", async () => {
    window.history.replaceState(null, "", "/#/privacy-access");
    let rejectPrivacy!: (error: Error) => void;
    const privacy = new Promise<never>((_resolve, reject) => { rejectPrivacy = reject; });
    const client: AdminClient = {
      isAuthenticated: () => true,
      read: vi.fn(async (key: string) => {
        if (key === "access") return {
          access_mode: "loopback", lan_https: null, observed_at: observedAt,
        };
        if (key === "privacy") return privacy;
        return new Promise(() => {});
      }) as AdminClient["read"],
    };
    render(<App adminClient={client} />);

    const card = await screen.findByRole("article", {name: "Owner access configuration"});
    expect(within(card).getByText("Loopback only")).toBeVisible();
    expect(screen.queryByText("Owner API unavailable")).not.toBeInTheDocument();
    await act(async () => { rejectPrivacy(new Error("Privacy status unavailable")); });
    expect(await screen.findByText("Owner API unavailable")).toBeVisible();
    expect(screen.queryByText("Privacy status unavailable")).not.toBeInTheDocument();
    expect(within(card).getByText("Loopback only")).toBeVisible();
    expect(fact(card, "Observed at")).toHaveTextContent(formatTimestampForLocale("en", observedAt));
    expect(screen.queryByRole("button", {name: /Enable LAN HTTPS/u})).not.toBeInTheDocument();
  });

  it("keeps the degraded privacy/access reference aligned with normalized DOM", async () => {
    window.history.replaceState(null, "", "/#/privacy-access");
    const effects = ["p1.conversation_capture", "p2.tuntun_home_dispatch", "p3.camera_outcomes",
      "p4.room_media_display", "p5.private_ai_desktop_robot", "p6.remote_plugin",
      "shared_display_projection"] as const;
    const client: AdminClient = {
      isAuthenticated: () => true,
      read: vi.fn(async (key: string) => {
        if (key !== "overview") return new Promise(() => {});
        return {active_profile_count: 0, consent_health: "ok",
          generated_at: "2026-08-27T09:00:00Z", pending_operation_count: 0, profile_count: 0};
      }) as AdminClient["read"],
    };
    render(<App adminClient={client} initialCapabilities={{
      access_mode: "loopback", event_stream_paths: [], feature_manifest_available: false,
      generated_at: "2026-08-27T09:00:00Z", lan_https_available: true,
      mutation_paths: ["/api/v1/privacy/deactivate", "/api/v1/access"],
      owner_search_available: true, read_paths: ["/api/v1/capabilities", "/api/v1/overview", "/api/v1/search"],
    }} initialManagementViews={{
      access: {access_mode: "loopback", lan_https: null, observed_at: "2026-08-27T09:00:00Z"},
      privacy: {
        edge_acknowledged: true, local_authority_closed: true,
        missing_acknowledgements: ["outputs"], state: "degraded_local_blocked",
        updated_at: "2026-08-27T09:00:03Z",
        privacy_effects: effects.map((effect_id) => ({
          acknowledged_at: effect_id === "shared_display_projection" ? null : "2026-08-27T09:00:02Z",
          authority_revoked_at: "2026-08-27T09:00:00Z",
          controller: effect_id === "shared_display_projection" ? "outputs" : "privacy_controller",
          deadline_at: "2026-08-27T09:00:05Z", effect_id,
          physically_verified_at: effect_id === "shared_display_projection" ? null : "2026-08-27T09:00:03Z",
          privacy_generation: 42,
          reason_code: effect_id === "shared_display_projection" ? "privacy_timeout" : "privacy_shield",
          safe_message_id: `privacy.effect.${effect_id}`,
          state: effect_id === "shared_display_projection" ? "unverified" : "physically_verified",
          stop_requested_at: "2026-08-27T09:00:01Z",
        })),
      },
    }} />);
    await screen.findByText("Core evidence loaded");
    const normalize = (text: string | null) => (text ?? "").replace(/\s+/gu, " ").trim();
    const expected = (JSON.parse(referenceRouteStates) as Array<{
      id: string; workspaceText: string; disabledButtons: string[];
    }>).find((entry) => entry.id === "degraded");
    const workspace = screen.getByRole("main");
    expect(expected).toBeDefined();
    expect(normalize(workspace.textContent).slice(0, 900)).toBe(expected?.workspaceText);
    expect(Array.from(workspace.querySelectorAll("button:disabled"))
      .map((button) => normalize(button.textContent)).sort((a, b) => a.localeCompare(b, "en")))
      .toEqual(expected?.disabledButtons);
  });
});
