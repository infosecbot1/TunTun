# owner-reachy-access incremental review task-3-followup-v2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/admin/src/operational-status-cards.test.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/operational-status-cards.test.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/operational-status-cards.test.tsx
index e69de29..a9ca361 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/operational-status-cards.test.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/operational-status-cards.test.tsx
@@ -0,0 +1,188 @@
+import {act, cleanup, render, screen, waitFor, within} from "@testing-library/react";
+import {afterEach, describe, expect, it, vi} from "vitest";
+
+import {App, type AdminClient, type ManagementViews} from "./app";
+import {formatTimestampForLocale} from "./i18n";
+import referenceRouteStates from "../../../tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt?raw";
+
+const observedAt = "2026-09-21T08:09:10Z";
+
+function reachy(overrides: Partial<ManagementViews["reachy"]> = {}): ManagementViews["reachy"] {
+  return {
+    state: "degraded",
+    transport_configured: true,
+    transport_ready: false,
+    authenticated_session_available: true,
+    privacy_closed: true,
+    gesture_tests: [{gesture: "nod", display_text: "Nod once."}],
+    observed_at: observedAt,
+    ...overrides,
+  };
+}
+
+function fact(card: HTMLElement, label: string): HTMLElement {
+  const term = within(card).getByText(label, {selector: "dt"});
+  const definition = term.nextElementSibling;
+  expect(definition?.tagName).toBe("DD");
+  return definition as HTMLElement;
+}
+
+afterEach(() => {
+  cleanup();
+  window.history.replaceState(null, "", "/");
+});
+
+describe("independent operational status observations", () => {
+  it("keeps degraded Reachy and closed privacy visible without an offline response", () => {
+    window.history.replaceState(null, "", "/#/reachy-offline");
+    render(<App initialManagementViews={{reachy: reachy()}} />);
+
+    const card = screen.getByRole("article", {name: "Reachy transport observation"});
+    expect(within(card).getByText("Transport degraded")).toBeVisible();
+    expect(fact(card, "Transport configured")).toHaveTextContent(/^yes$/u);
+    expect(fact(card, "Transport ready")).toHaveTextContent(/^no$/u);
+    expect(fact(card, "Authenticated session available")).toHaveTextContent(/^yes$/u);
+    expect(fact(card, "Privacy authority closed")).toHaveTextContent(/^yes$/u);
+    expect(fact(card, "Observed at")).toHaveTextContent(formatTimestampForLocale("en", observedAt));
+    expect(within(card).getByText(/does not verify audio, movement or a physical stop/u)).toBeVisible();
+    expect(screen.queryByRole("button", {name: "Test safe gesture"})).not.toBeInTheDocument();
+  });
+
+  it("shows unknown Reachy facts in Hindi without treating them as negative or ready", () => {
+    window.history.replaceState(null, "", "/#/reachy-offline");
+    render(<App locale="hi" initialManagementViews={{reachy: reachy({
+      state: "unavailable", transport_ready: true,
+      authenticated_session_available: null, privacy_closed: null,
+    })}} />);
+
+    const card = screen.getByRole("article", {name: "रीची कनेक्शन का अवलोकन"});
+    expect(within(card).getByText("तैयारी अपुष्ट है")).toBeVisible();
+    expect(fact(card, "प्रमाणित सत्र उपलब्ध")).toHaveTextContent(/^अज्ञात$/u);
+    expect(fact(card, "गोपनीयता अधिकार बंद")).toHaveTextContent(/^अज्ञात$/u);
+    expect(within(card).getByText(formatTimestampForLocale("hi", observedAt))).toBeVisible();
+  });
+
+  it("retains a successful Reachy read when the offline endpoint fails", async () => {
+    window.history.replaceState(null, "", "/#/reachy-offline");
+    const client: AdminClient = {
+      isAuthenticated: () => true,
+      read: vi.fn(async (key: string) => {
+        if (key === "reachy") return reachy();
+        throw new Error("Owner API unavailable");
+      }) as AdminClient["read"],
+    };
+    render(<App adminClient={client} />);
+    const card = await screen.findByRole("article", {name: "Reachy transport observation"});
+    await waitFor(() => expect(screen.getAllByText("Owner API unavailable").length).toBeGreaterThan(0));
+    expect(within(card).getByText("Transport degraded")).toBeVisible();
+  });
+
+  it("keeps an advertised gesture disabled without fresh owner authority", () => {
+    window.history.replaceState(null, "", "/#/reachy-offline");
+    render(<App initialCapabilities={{
+      access_mode: "loopback", event_stream_paths: [], feature_manifest_available: false,
+      generated_at: observedAt, lan_https_available: false,
+      mutation_paths: ["/api/v1/reachy/gestures/{gesture}/test"],
+      owner_search_available: false, read_paths: ["/api/v1/reachy", "/api/v1/offline"],
+    }} initialManagementViews={{reachy: reachy(), offline: {
+      offline_asr_available: true, prompt_catalog_version: "guest-1",
+      prompt_tests: [{catalog_version: "guest-1", display_text: "Cloud STT consent prompt.",
+        language: "en", prompt_id: "guest_cloud_stt"}],
+      state: "ready", updated_at: observedAt,
+    }}} />);
+    expect(screen.getByRole("button", {name: "Test safe gesture"})).toBeDisabled();
+  });
+
+  it.each([
+    ["en", "Owner access configuration", "Loopback only", "Observed at"],
+    ["hi", "मालिक पहुंच कॉन्फिगरेशन", "केवल इसी मशीन से पहुंच", "अवलोकन का समय"],
+  ] as const)("shows %s access independently of unavailable privacy status", (locale, heading, mode, observed) => {
+    window.history.replaceState(null, "", "/#/privacy-access");
+    render(<App locale={locale} initialManagementViews={{access: {
+      access_mode: "loopback", lan_https: null, observed_at: observedAt,
+    }}} />);
+
+    const card = screen.getByRole("article", {name: heading});
+    expect(within(card).getByText(mode)).toBeVisible();
+    expect(fact(card, observed)).toHaveTextContent(formatTimestampForLocale(locale, observedAt));
+    expect(screen.queryByRole("button", {name: /Enable LAN HTTPS/u})).not.toBeInTheDocument();
+  });
+
+  it("retains a successful access read after the privacy request rejects", async () => {
+    window.history.replaceState(null, "", "/#/privacy-access");
+    let rejectPrivacy!: (error: Error) => void;
+    const privacy = new Promise<never>((_resolve, reject) => { rejectPrivacy = reject; });
+    const client: AdminClient = {
+      isAuthenticated: () => true,
+      read: vi.fn(async (key: string) => {
+        if (key === "access") return {
+          access_mode: "loopback", lan_https: null, observed_at: observedAt,
+        };
+        if (key === "privacy") return privacy;
+        return new Promise(() => {});
+      }) as AdminClient["read"],
+    };
+    render(<App adminClient={client} />);
+
+    const card = await screen.findByRole("article", {name: "Owner access configuration"});
+    expect(within(card).getByText("Loopback only")).toBeVisible();
+    expect(screen.queryByText("Owner API unavailable")).not.toBeInTheDocument();
+    await act(async () => { rejectPrivacy(new Error("Privacy status unavailable")); });
+    expect(await screen.findByText("Owner API unavailable")).toBeVisible();
+    expect(screen.queryByText("Privacy status unavailable")).not.toBeInTheDocument();
+    expect(within(card).getByText("Loopback only")).toBeVisible();
+    expect(fact(card, "Observed at")).toHaveTextContent(formatTimestampForLocale("en", observedAt));
+    expect(screen.queryByRole("button", {name: /Enable LAN HTTPS/u})).not.toBeInTheDocument();
+  });
+
+  it("keeps the degraded privacy/access reference aligned with normalized DOM", async () => {
+    window.history.replaceState(null, "", "/#/privacy-access");
+    const effects = ["p1.conversation_capture", "p2.tuntun_home_dispatch", "p3.camera_outcomes",
+      "p4.room_media_display", "p5.private_ai_desktop_robot", "p6.remote_plugin",
+      "shared_display_projection"] as const;
+    const client: AdminClient = {
+      isAuthenticated: () => true,
+      read: vi.fn(async (key: string) => {
+        if (key !== "overview") return new Promise(() => {});
+        return {active_profile_count: 0, consent_health: "ok",
+          generated_at: "2026-08-27T09:00:00Z", pending_operation_count: 0, profile_count: 0};
+      }) as AdminClient["read"],
+    };
+    render(<App adminClient={client} initialCapabilities={{
+      access_mode: "loopback", event_stream_paths: [], feature_manifest_available: false,
+      generated_at: "2026-08-27T09:00:00Z", lan_https_available: true,
+      mutation_paths: ["/api/v1/privacy/deactivate", "/api/v1/access"],
+      owner_search_available: true, read_paths: ["/api/v1/capabilities", "/api/v1/overview", "/api/v1/search"],
+    }} initialManagementViews={{
+      access: {access_mode: "loopback", lan_https: null, observed_at: "2026-08-27T09:00:00Z"},
+      privacy: {
+        edge_acknowledged: true, local_authority_closed: true,
+        missing_acknowledgements: ["outputs"], state: "degraded_local_blocked",
+        updated_at: "2026-08-27T09:00:03Z",
+        privacy_effects: effects.map((effect_id) => ({
+          acknowledged_at: effect_id === "shared_display_projection" ? null : "2026-08-27T09:00:02Z",
+          authority_revoked_at: "2026-08-27T09:00:00Z",
+          controller: effect_id === "shared_display_projection" ? "outputs" : "privacy_controller",
+          deadline_at: "2026-08-27T09:00:05Z", effect_id,
+          physically_verified_at: effect_id === "shared_display_projection" ? null : "2026-08-27T09:00:03Z",
+          privacy_generation: 42,
+          reason_code: effect_id === "shared_display_projection" ? "privacy_timeout" : "privacy_shield",
+          safe_message_id: `privacy.effect.${effect_id}`,
+          state: effect_id === "shared_display_projection" ? "unverified" : "physically_verified",
+          stop_requested_at: "2026-08-27T09:00:01Z",
+        })),
+      },
+    }} />);
+    await screen.findByText("Core evidence loaded");
+    const normalize = (text: string | null) => (text ?? "").replace(/\s+/gu, " ").trim();
+    const expected = (JSON.parse(referenceRouteStates) as Array<{
+      id: string; workspaceText: string; disabledButtons: string[];
+    }>).find((entry) => entry.id === "degraded");
+    const workspace = screen.getByRole("main");
+    expect(expected).toBeDefined();
+    expect(normalize(workspace.textContent).slice(0, 900)).toBe(expected?.workspaceText);
+    expect(Array.from(workspace.querySelectorAll("button:disabled"))
+      .map((button) => normalize(button.textContent)).sort((a, b) => a.localeCompare(b, "en")))
+      .toEqual(expected?.disabledButtons);
+  });
+});
