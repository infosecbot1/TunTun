# owner-offline-readiness incremental review task-5-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/admin/src/operational-status-cards.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/admin/src/operational-status-cards.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/operational-status-cards.tsx
index a95e1bb..5d5a2f1 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/admin/src/operational-status-cards.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/operational-status-cards.tsx
@@ -7,20 +7,36 @@ type Translate = (key: MessageKey) => string;
 type Display = {locale: Locale; t: Translate};
 
 const reachyStates = {
   not_configured: "reachyStatus.notConfigured",
   ready: "reachyStatus.ready",
   privacy_blocked: "reachyStatus.privacyBlocked",
   unavailable: "reachyStatus.unavailable",
   degraded: "reachyStatus.degraded",
 } as const satisfies Record<ManagementViews["reachy"]["state"], MessageKey>;
 
+const offlineStates = {
+  ready: "offlineStatus.ready",
+  privacy_blocked: "offlineStatus.privacyBlocked",
+  unavailable: "offlineStatus.unavailable",
+} as const satisfies Record<ManagementViews["offline"]["state"], MessageKey>;
+
+const initializationStates = {
+  not_configured: "offlineStatus.notConfigured",
+  unverified: "offlineStatus.unverified",
+  checking: "offlineStatus.checking",
+  ready: "offlineStatus.initialized",
+  unavailable: "offlineStatus.initializationUnavailable",
+  stale: "offlineStatus.stale",
+  stopped: "offlineStatus.stopped",
+} as const satisfies Record<ManagementViews["offline"]["initialization_state"], MessageKey>;
+
 function Field({label, children}: {label: string; children: ReactNode}) {
   return <div><dt>{label}</dt><dd>{children}</dd></div>;
 }
 
 function observedBoolean(value: boolean | null, t: Translate): string {
   return t(value === null ? "evidence.unknown" : value ? "common.yes" : "common.no");
 }
 
 export function ReachyStatusCard({reachy, locale, t}: Display & {
   reachy: ManagementViews["reachy"];
@@ -35,20 +51,40 @@ export function ReachyStatusCard({reachy, locale, t}: Display & {
         <Field label={t("reachyStatus.session")}>{observedBoolean(reachy.authenticated_session_available, t)}</Field>
         <Field label={t("reachyStatus.privacy")}>{observedBoolean(reachy.privacy_closed, t)}</Field>
         <Field label={t("evidence.observed")}>{formatTimestampForLocale(locale, reachy.observed_at)}</Field>
       </dl>
       <p className="muted-copy">{t("reachyStatus.disclaimer")}</p>
       <p className="muted-copy">{t("evidence.lastChangeUnknown")}</p>
     </article>
   );
 }
 
+export function OfflineStatusCard({view, locale, t}: Display & {
+  view: ManagementViews["offline"];
+}) {
+  return (
+    <article className="management-card" aria-label={t("offlineStatus.heading")}>
+      <h3>{t("offlineStatus.heading")}</h3>
+      <p className={`state-pill ${view.state}`}>{t(offlineStates[view.state])}</p>
+      <dl className="detail-grid">
+        <Field label={t("offlineStatus.initialization")}>{t(initializationStates[view.initialization_state])}</Field>
+        <Field label={t("offlineStatus.available")}>{observedBoolean(view.offline_asr_available, t)}</Field>
+        <Field label={t("offlineStatus.privacy")}>{observedBoolean(view.privacy_closed, t)}</Field>
+        <Field label={t("offlineStatus.asrObserved")}>{formatTimestampForLocale(locale, view.asr_observed_at)}</Field>
+        <Field label={t("offlineStatus.observed")}>{formatTimestampForLocale(locale, view.observed_at)}</Field>
+        <Field label={t("common.catalog")}>{view.prompt_catalog_version}</Field>
+      </dl>
+      <p className="muted-copy">{t("offlineStatus.disclaimer")}</p>
+    </article>
+  );
+}
+
 export function AccessStatusCard({access, locale, t}: Display & {
   access: ManagementViews["access"];
 }) {
   return (
     <article className="management-card" aria-label={t("accessStatus.heading")}>
       <h3>{t("accessStatus.heading")}</h3>
       <dl className="detail-grid">
         <Field label={t("accessStatus.mode")}>{t("accessStatus.loopback")}</Field>
         <Field label={t("evidence.observed")}>{formatTimestampForLocale(locale, access.observed_at)}</Field>
       </dl>

## apps/admin/src/operational-status-cards.test.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/admin/src/operational-status-cards.test.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/operational-status-cards.test.tsx
index a9ca361..4ee8348 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/admin/src/operational-status-cards.test.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/operational-status-cards.test.tsx
@@ -1,18 +1,39 @@
 import {act, cleanup, render, screen, waitFor, within} from "@testing-library/react";
 import {afterEach, describe, expect, it, vi} from "vitest";
 
 import {App, type AdminClient, type ManagementViews} from "./app";
 import {formatTimestampForLocale} from "./i18n";
 import referenceRouteStates from "../../../tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt?raw";
 
 const observedAt = "2026-09-21T08:09:10Z";
+const asrObservedAt = "2026-09-21T08:05:06Z";
+
+function offline(overrides: Partial<ManagementViews["offline"]> = {}): ManagementViews["offline"] {
+  return {
+    state: "ready", initialization_state: "ready", offline_asr_available: true,
+    privacy_closed: false, asr_observed_at: asrObservedAt, observed_at: observedAt,
+    prompt_catalog_version: "guest-1",
+    prompt_tests: [
+      {prompt_id: "guest_cloud_stt", language: "en", catalog_version: "guest-1", display_text: "Cloud STT consent prompt."},
+      {prompt_id: "guest_cloud_stt", language: "hi", catalog_version: "guest-1", display_text: "Cloud STT Hindi consent prompt."},
+      {prompt_id: "guest_cloud_stt", language: "hinglish", catalog_version: "guest-1", display_text: "Cloud STT Hinglish consent prompt."},
+      {prompt_id: "guest_cloud_reasoning", language: "en", catalog_version: "guest-1", display_text: "Cloud reasoning consent prompt."},
+      {prompt_id: "guest_cloud_reasoning", language: "hi", catalog_version: "guest-1", display_text: "Cloud reasoning Hindi consent prompt."},
+      {prompt_id: "guest_cloud_reasoning", language: "hinglish", catalog_version: "guest-1", display_text: "Cloud reasoning Hinglish consent prompt."},
+      {prompt_id: "guest_cloud_tts", language: "en", catalog_version: "guest-1", display_text: "Cloud TTS consent prompt."},
+      {prompt_id: "guest_cloud_tts", language: "hi", catalog_version: "guest-1", display_text: "Cloud TTS Hindi consent prompt."},
+      {prompt_id: "guest_cloud_tts", language: "hinglish", catalog_version: "guest-1", display_text: "Cloud TTS Hinglish consent prompt."},
+    ],
+    ...overrides,
+  };
+}
 
 function reachy(overrides: Partial<ManagementViews["reachy"]> = {}): ManagementViews["reachy"] {
   return {
     state: "degraded",
     transport_configured: true,
     transport_ready: false,
     authenticated_session_available: true,
     privacy_closed: true,
     gesture_tests: [{gesture: "nod", display_text: "Nod once."}],
     observed_at: observedAt,
@@ -26,20 +47,118 @@ function fact(card: HTMLElement, label: string): HTMLElement {
   expect(definition?.tagName).toBe("DD");
   return definition as HTMLElement;
 }
 
 afterEach(() => {
   cleanup();
   window.history.replaceState(null, "", "/");
 });
 
 describe("independent operational status observations", () => {
+  it.each([
+    ["not_configured", "Not configured", "कॉन्फिगर नहीं है"],
+    ["unverified", "Unsupported recognizer — initialization unverified", "असमर्थित वाक् पहचानकर्ता — आरंभीकरण अपुष्ट है"],
+    ["checking", "Checking initialization", "आरंभीकरण की जांच जारी है"],
+    ["ready", "Initialization observed ready", "आरंभीकरण तैयार देखा गया"],
+    ["unavailable", "Initialization unavailable", "आरंभीकरण अनुपलब्ध है"],
+    ["stale", "Initialization observation expired", "आरंभीकरण का अवलोकन पुराना हो गया है"],
+    ["stopped", "Initialization checks stopped", "आरंभीकरण की जांच बंद है"],
+  ] as const)("shows %s initialization in EN/HI without Reachy or action authority", (state, en, hi) => {
+    for (const [locale, heading, label, expected, availability, available, unavailable] of [
+      ["en", "Offline speech initialization observation", "Initialization state", en, "ASR initialization available", "yes", "no"],
+      ["hi", "ऑफलाइन वाक् आरंभीकरण का अवलोकन", "आरंभीकरण की स्थिति", hi, "ASR आरंभीकरण उपलब्ध", "हां", "नहीं"],
+    ] as const) {
+      window.history.replaceState(null, "", "/#/reachy-offline");
+      render(<App locale={locale} initialManagementViews={{offline: offline({
+        initialization_state: state,
+        state: state === "ready" ? "ready" : "unavailable",
+        offline_asr_available: state === "ready",
+      })}} />);
+      const card = screen.getByRole("article", {name: heading});
+      expect(fact(card, label)).toHaveTextContent(expected);
+      expect(fact(card, availability)).toHaveTextContent(state === "ready" ? available : unavailable);
+      expect(within(card).getByText(state === "ready"
+        ? locale === "en" ? "Offline initialization observed ready" : "ऑफलाइन आरंभीकरण तैयार देखा गया"
+        : locale === "en" ? "Offline readiness unavailable" : "ऑफलाइन तैयारी अनुपलब्ध है"))
+        .toBeVisible();
+      for (const prompt of offline().prompt_tests) {
+        expect(screen.getByRole("heading", {name: prompt.display_text})).toBeVisible();
+      }
+      expect(within(card).queryByRole("button")).not.toBeInTheDocument();
+      expect(screen.queryByRole("button", {name: "Test offline prompt"})).not.toBeInTheDocument();
+      cleanup();
+    }
+  });
+
+  it.each([
+    ["en", "Offline speech initialization observation", "Privacy authority closed", "Unknown", "ASR checked at", "Response observed at", "Offline readiness unavailable",
+      "This is an initialization-only observation. It does not verify microphone or wake-word readiness, guarantee a future turn, or authorize prompt execution."],
+    ["hi", "ऑफलाइन वाक् आरंभीकरण का अवलोकन", "गोपनीयता अधिकार बंद", "अज्ञात", "ASR जांच का समय", "प्रतिक्रिया के अवलोकन का समय", "ऑफलाइन तैयारी अनुपलब्ध है",
+      "यह केवल आरंभीकरण का अवलोकन है। यह माइक्रोफोन या सक्रियण शब्द की तैयारी सत्यापित नहीं करता, अगली बारी की गारंटी नहीं देता और प्रॉम्प्ट चलाने की अनुमति नहीं देता।"],
+  ] as const)("shows unknown privacy, distinct observation times and limits in %s", (locale, heading, privacy, unknown, checked, observed, unavailable, disclaimer) => {
+    window.history.replaceState(null, "", "/#/reachy-offline");
+    render(<App locale={locale} initialManagementViews={{offline: offline({
+      state: "unavailable", offline_asr_available: false, privacy_closed: null,
+    })}} />);
+    const card = screen.getByRole("article", {name: heading});
+    expect(within(card).getByText(unavailable)).toBeVisible();
+    expect(fact(card, privacy)).toHaveTextContent(unknown);
+    expect(fact(card, checked)).toHaveTextContent(formatTimestampForLocale(locale, asrObservedAt));
+    expect(fact(card, observed)).toHaveTextContent(formatTimestampForLocale(locale, observedAt));
+    expect(within(card).getByText(disclaimer)).toBeVisible();
+  });
+
+  it("shows privacy blocking independently of successful initialization", () => {
+    window.history.replaceState(null, "", "/#/reachy-offline");
+    render(<App initialManagementViews={{offline: offline({
+      state: "privacy_blocked", privacy_closed: true,
+    })}} />);
+    const card = screen.getByRole("article", {name: "Offline speech initialization observation"});
+    expect(within(card).getByText("Blocked by privacy authority")).toBeVisible();
+    expect(fact(card, "Initialization state")).toHaveTextContent("Initialization observed ready");
+    expect(fact(card, "Privacy authority closed")).toHaveTextContent(/^yes$/u);
+    expect(fact(card, "ASR initialization available")).toHaveTextContent(/^yes$/u);
+  });
+
+  it.each(["reachy", "offline"] as const)("keeps %s visible while the other read is pending, then fails", async (successful) => {
+    window.history.replaceState(null, "", "/#/reachy-offline");
+    const failed = successful === "reachy" ? "offline" : "reachy";
+    let rejectOther!: (error: Error) => void;
+    const other = new Promise<never>((_resolve, reject) => { rejectOther = reject; });
+    const client: AdminClient = {
+      isAuthenticated: () => true,
+      read: vi.fn(async (key: string) => {
+        if (key === successful) return successful === "reachy" ? reachy() : offline();
+        if (key === failed) return other;
+        return new Promise(() => {});
+      }) as AdminClient["read"],
+    };
+    render(<App adminClient={client} initialCapabilities={{
+      access_mode: "loopback", event_stream_paths: [], feature_manifest_available: false,
+      generated_at: observedAt, lan_https_available: false,
+      mutation_paths: ["/api/v1/reachy/gestures/{gesture}/test", "/api/v1/offline/prompts/test"],
+      owner_search_available: false, read_paths: ["/api/v1/reachy", "/api/v1/offline"],
+    }} />);
+    const heading = successful === "reachy" ? "Reachy transport observation" : "Offline speech initialization observation";
+    const card = await screen.findByRole("article", {name: heading});
+    expect(card).toBeVisible();
+    expect(screen.queryByText("Owner API unavailable")).not.toBeInTheDocument();
+    expect(screen.queryByRole("button", {name: "Test safe gesture"})).not.toBeInTheDocument();
+    expect(screen.queryByRole("button", {name: "Test offline prompt"})).not.toBeInTheDocument();
+    await act(async () => { rejectOther(new Error("Private endpoint failure")); });
+    expect(await screen.findByText("Owner API unavailable")).toBeVisible();
+    expect(screen.queryByText("Private endpoint failure")).not.toBeInTheDocument();
+    expect(card).toBeVisible();
+    expect(screen.queryByRole("button", {name: "Test safe gesture"})).not.toBeInTheDocument();
+    expect(screen.queryByRole("button", {name: "Test offline prompt"})).not.toBeInTheDocument();
+  });
+
   it("keeps degraded Reachy and closed privacy visible without an offline response", () => {
     window.history.replaceState(null, "", "/#/reachy-offline");
     render(<App initialManagementViews={{reachy: reachy()}} />);
 
     const card = screen.getByRole("article", {name: "Reachy transport observation"});
     expect(within(card).getByText("Transport degraded")).toBeVisible();
     expect(fact(card, "Transport configured")).toHaveTextContent(/^yes$/u);
     expect(fact(card, "Transport ready")).toHaveTextContent(/^no$/u);
     expect(fact(card, "Authenticated session available")).toHaveTextContent(/^yes$/u);
     expect(fact(card, "Privacy authority closed")).toHaveTextContent(/^yes$/u);
@@ -70,34 +189,30 @@ describe("independent operational status observations", () => {
         if (key === "reachy") return reachy();
         throw new Error("Owner API unavailable");
       }) as AdminClient["read"],
     };
     render(<App adminClient={client} />);
     const card = await screen.findByRole("article", {name: "Reachy transport observation"});
     await waitFor(() => expect(screen.getAllByText("Owner API unavailable").length).toBeGreaterThan(0));
     expect(within(card).getByText("Transport degraded")).toBeVisible();
   });
 
-  it("keeps an advertised gesture disabled without fresh owner authority", () => {
+  it("keeps advertised gesture and prompt tests disabled without fresh owner authority", () => {
     window.history.replaceState(null, "", "/#/reachy-offline");
     render(<App initialCapabilities={{
       access_mode: "loopback", event_stream_paths: [], feature_manifest_available: false,
       generated_at: observedAt, lan_https_available: false,
-      mutation_paths: ["/api/v1/reachy/gestures/{gesture}/test"],
+      mutation_paths: ["/api/v1/reachy/gestures/{gesture}/test", "/api/v1/offline/prompts/test"],
       owner_search_available: false, read_paths: ["/api/v1/reachy", "/api/v1/offline"],
-    }} initialManagementViews={{reachy: reachy(), offline: {
-      offline_asr_available: true, prompt_catalog_version: "guest-1",
-      prompt_tests: [{catalog_version: "guest-1", display_text: "Cloud STT consent prompt.",
-        language: "en", prompt_id: "guest_cloud_stt"}],
-      state: "ready", updated_at: observedAt,
-    }}} />);
+    }} initialManagementViews={{reachy: reachy(), offline: offline()}} />);
     expect(screen.getByRole("button", {name: "Test safe gesture"})).toBeDisabled();
+    expect(screen.getByRole("button", {name: "Test offline prompt"})).toBeDisabled();
   });
 
   it.each([
     ["en", "Owner access configuration", "Loopback only", "Observed at"],
     ["hi", "मालिक पहुंच कॉन्फिगरेशन", "केवल इसी मशीन से पहुंच", "अवलोकन का समय"],
   ] as const)("shows %s access independently of unavailable privacy status", (locale, heading, mode, observed) => {
     window.history.replaceState(null, "", "/#/privacy-access");
     render(<App locale={locale} initialManagementViews={{access: {
       access_mode: "loopback", lan_https: null, observed_at: observedAt,
     }}} />);

## apps/admin/src/app.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/admin/src/app.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.tsx
index cccffa8..514c33d 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/admin/src/app.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.tsx
@@ -26,21 +26,21 @@ import {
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
-import {AccessStatusCard, ReachyStatusCard} from "./operational-status-cards";
+import {AccessStatusCard, OfflineStatusCard, ReachyStatusCard} from "./operational-status-cards";
 import {
   BackupPagingController,
   type BackupPagingView,
 } from "./backup-paging";
 import {ProfileLifecyclePanel, type ProfileLifecycleClient} from "./profile-lifecycle";
 import {ProfileConsentPanel, type ProfileConsentClient} from "./profile-consents";
 import "./styles/global.css";
 
 export type {ManagementViews} from "./api/owner-console-client";
 
@@ -2236,34 +2236,21 @@ function ReachyOfflineView({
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
-          <dl className="detail-grid">
-            <div>
-              <dt>{t("reachy.offlineAsr")}</dt>
-              <dd>
-                {offline.data.offline_asr_available
-                  ? t("common.available")
-                  : t("common.unavailable")}
-              </dd>
-            </div>
-            <div>
-              <dt>{t("common.catalog")}</dt>
-              <dd>{offline.data.prompt_catalog_version}</dd>
-            </div>
-          </dl>
+          <OfflineStatusCard view={offline.data} locale={locale} t={t} />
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

## apps/admin/src/i18n.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/admin/src/i18n.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.ts
index 9c6b221..785b6d8 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/admin/src/i18n.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.ts
@@ -360,20 +360,37 @@ const englishMessages = {
   "reachyStatus.configured": "Transport configured",
   "reachyStatus.transport": "Transport ready",
   "reachyStatus.session": "Authenticated session available",
   "reachyStatus.privacy": "Privacy authority closed",
   "reachyStatus.notConfigured": "Transport not configured",
   "reachyStatus.ready": "Transport and session observed ready",
   "reachyStatus.privacyBlocked": "Blocked by privacy authority",
   "reachyStatus.unavailable": "Readiness unverified",
   "reachyStatus.degraded": "Transport degraded",
   "reachyStatus.disclaimer": "This is an as-of Core observation. It does not verify audio, movement or a physical stop, and it does not authorize a gesture.",
+  "offlineStatus.heading": "Offline speech initialization observation",
+  "offlineStatus.ready": "Offline initialization observed ready",
+  "offlineStatus.privacyBlocked": "Blocked by privacy authority",
+  "offlineStatus.unavailable": "Offline readiness unavailable",
+  "offlineStatus.initialization": "Initialization state",
+  "offlineStatus.available": "ASR initialization available",
+  "offlineStatus.privacy": "Privacy authority closed",
+  "offlineStatus.asrObserved": "ASR checked at",
+  "offlineStatus.observed": "Response observed at",
+  "offlineStatus.notConfigured": "Not configured",
+  "offlineStatus.unverified": "Unsupported recognizer — initialization unverified",
+  "offlineStatus.checking": "Checking initialization",
+  "offlineStatus.initialized": "Initialization observed ready",
+  "offlineStatus.initializationUnavailable": "Initialization unavailable",
+  "offlineStatus.stale": "Initialization observation expired",
+  "offlineStatus.stopped": "Initialization checks stopped",
+  "offlineStatus.disclaimer": "This is an initialization-only observation. It does not verify microphone or wake-word readiness, guarantee a future turn, or authorize prompt execution.",
   "accessStatus.heading": "Owner access configuration",
   "accessStatus.mode": "Access mode",
   "accessStatus.loopback": "Loopback only",
   "accessStatus.disclaimer": "This describes the composed owner app configuration, not a running-listener or network-reachability check. LAN access is not enabled.",
   "route.aiBudget": "AI & budget",
   "route.approvals": "Approvals",
   "route.audit": "Audit",
   "route.backups": "Backups",
   "route.family": "Family + memory",
   "route.home": "Home",
@@ -836,20 +853,37 @@ const hindiMessages: Record<MessageKey, string> = {
   "reachyStatus.configured": "कनेक्शन कॉन्फिगर किया गया",
   "reachyStatus.transport": "कनेक्शन तैयार",
   "reachyStatus.session": "प्रमाणित सत्र उपलब्ध",
   "reachyStatus.privacy": "गोपनीयता अधिकार बंद",
   "reachyStatus.notConfigured": "कनेक्शन कॉन्फिगर नहीं है",
   "reachyStatus.ready": "कनेक्शन और सत्र तैयार देखे गए",
   "reachyStatus.privacyBlocked": "गोपनीयता अधिकार द्वारा बंद",
   "reachyStatus.unavailable": "तैयारी अपुष्ट है",
   "reachyStatus.degraded": "कनेक्शन में समस्या है",
   "reachyStatus.disclaimer": "यह उस समय Core का अवलोकन है। यह आवाज, गति या भौतिक रोक सत्यापित नहीं करता और किसी इशारे की अनुमति नहीं देता।",
+  "offlineStatus.heading": "ऑफलाइन वाक् आरंभीकरण का अवलोकन",
+  "offlineStatus.ready": "ऑफलाइन आरंभीकरण तैयार देखा गया",
+  "offlineStatus.privacyBlocked": "गोपनीयता अधिकार द्वारा बंद",
+  "offlineStatus.unavailable": "ऑफलाइन तैयारी अनुपलब्ध है",
+  "offlineStatus.initialization": "आरंभीकरण की स्थिति",
+  "offlineStatus.available": "ASR आरंभीकरण उपलब्ध",
+  "offlineStatus.privacy": "गोपनीयता अधिकार बंद",
+  "offlineStatus.asrObserved": "ASR जांच का समय",
+  "offlineStatus.observed": "प्रतिक्रिया के अवलोकन का समय",
+  "offlineStatus.notConfigured": "कॉन्फिगर नहीं है",
+  "offlineStatus.unverified": "असमर्थित वाक् पहचानकर्ता — आरंभीकरण अपुष्ट है",
+  "offlineStatus.checking": "आरंभीकरण की जांच जारी है",
+  "offlineStatus.initialized": "आरंभीकरण तैयार देखा गया",
+  "offlineStatus.initializationUnavailable": "आरंभीकरण अनुपलब्ध है",
+  "offlineStatus.stale": "आरंभीकरण का अवलोकन पुराना हो गया है",
+  "offlineStatus.stopped": "आरंभीकरण की जांच बंद है",
+  "offlineStatus.disclaimer": "यह केवल आरंभीकरण का अवलोकन है। यह माइक्रोफोन या सक्रियण शब्द की तैयारी सत्यापित नहीं करता, अगली बारी की गारंटी नहीं देता और प्रॉम्प्ट चलाने की अनुमति नहीं देता।",
   "accessStatus.heading": "मालिक पहुंच कॉन्फिगरेशन",
   "accessStatus.mode": "पहुंच का तरीका",
   "accessStatus.loopback": "केवल इसी मशीन से पहुंच",
   "accessStatus.disclaimer": "यह तैयार मालिक ऐप का कॉन्फिगरेशन बताता है, चालू नेटवर्क सेवा या नेटवर्क पहुंच की जांच नहीं। LAN पहुंच चालू नहीं है।",
   "route.aiBudget": "एआई और बजट",
   "route.approvals": "अनुमोदन",
   "route.audit": "ऑडिट",
   "route.backups": "बैकअप",
   "route.family": "परिवार और स्मृति",
   "route.home": "होम",

## tests/e2e/phase1-management.spec.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/e2e/phase1-management.spec.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/phase1-management.spec.ts
index 029e948..584bec0 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/e2e/phase1-management.spec.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/phase1-management.spec.ts
@@ -3,21 +3,21 @@ import {expect, test} from "@playwright/test";
 import type {ManagementViews} from "../../apps/admin/src/app";
 import {
   completePrivacyEffects,
   loginWithMockPasskey,
   mockAdminGet,
 } from "./admin-api-fixtures";
 
 type AccessConfigView = ManagementViews["access"];
 type ApprovalListView = ManagementViews["approvals"];
 type AuditListView = ManagementViews["audit"];
-type OfflineCapabilityView = ManagementViews["offline"];
+type OwnerOfflineStatusView = ManagementViews["offline"];
 type PrivacyApiView = ManagementViews["privacy"];
 type ReachyView = ManagementViews["reachy"];
 
 test("remaining Phase 1 management routes are privacy-safe and storage-free", async ({
   context,
   page,
 }) => {
   await mockAdminGet(page, "/api/v1/approvals", {
     items: [],
     next_cursor: null,
@@ -26,32 +26,38 @@ test("remaining Phase 1 management routes are privacy-safe and storage-free", as
     gesture_tests: [{display_text: "Nod once.", gesture: "nod"}],
     privacy_closed: false,
     transport_configured: true,
     transport_ready: true,
     authenticated_session_available: true,
     state: "ready",
     observed_at: "2026-08-27T09:00:00Z",
   } satisfies ReachyView);
   await mockAdminGet(page, "/api/v1/offline", {
     offline_asr_available: true,
+    initialization_state: "ready",
+    privacy_closed: false,
+    asr_observed_at: "2026-08-27T08:59:00Z",
     prompt_catalog_version: "guest-1",
     prompt_tests: [
-      {
-        catalog_version: "guest-1",
-        display_text: "Cloud STT remains disabled in offline test",
-        language: "en",
-        prompt_id: "guest_cloud_stt",
-      },
+      {prompt_id: "guest_cloud_stt", language: "en", catalog_version: "guest-1", display_text: "Cloud STT consent prompt."},
+      {prompt_id: "guest_cloud_stt", language: "hi", catalog_version: "guest-1", display_text: "Cloud STT Hindi consent prompt."},
+      {prompt_id: "guest_cloud_stt", language: "hinglish", catalog_version: "guest-1", display_text: "Cloud STT Hinglish consent prompt."},
+      {prompt_id: "guest_cloud_reasoning", language: "en", catalog_version: "guest-1", display_text: "Cloud reasoning consent prompt."},
+      {prompt_id: "guest_cloud_reasoning", language: "hi", catalog_version: "guest-1", display_text: "Cloud reasoning Hindi consent prompt."},
+      {prompt_id: "guest_cloud_reasoning", language: "hinglish", catalog_version: "guest-1", display_text: "Cloud reasoning Hinglish consent prompt."},
+      {prompt_id: "guest_cloud_tts", language: "en", catalog_version: "guest-1", display_text: "Cloud TTS consent prompt."},
+      {prompt_id: "guest_cloud_tts", language: "hi", catalog_version: "guest-1", display_text: "Cloud TTS Hindi consent prompt."},
+      {prompt_id: "guest_cloud_tts", language: "hinglish", catalog_version: "guest-1", display_text: "Cloud TTS Hinglish consent prompt."},
     ],
     state: "ready",
-    updated_at: "2026-08-27T09:00:00Z",
-  } satisfies OfflineCapabilityView);
+    observed_at: "2026-08-27T09:00:00Z",
+  } satisfies OwnerOfflineStatusView);
   await mockAdminGet(page, "/api/v1/privacy", {
     edge_acknowledged: true,
     local_authority_closed: true,
     missing_acknowledgements: [],
     privacy_effects: completePrivacyEffects(),
     state: "active",
     updated_at: "2026-08-27T09:00:00Z",
   } satisfies PrivacyApiView);
   await mockAdminGet(page, "/api/v1/access", {
     access_mode: "loopback",
