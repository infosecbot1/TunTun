# owner-reachy-access incremental review task-3-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/admin/src/app.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/app.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.tsx
index 0951132..cccffa8 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/app.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.tsx
@@ -26,20 +26,21 @@ import {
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
+import {AccessStatusCard, ReachyStatusCard} from "./operational-status-cards";
 import {
   BackupPagingController,
   type BackupPagingView,
 } from "./backup-paging";
 import {ProfileLifecyclePanel, type ProfileLifecycleClient} from "./profile-lifecycle";
 import {ProfileConsentPanel, type ProfileConsentClient} from "./profile-consents";
 import "./styles/global.css";
 
 export type {ManagementViews} from "./api/owner-console-client";
 
@@ -899,20 +900,21 @@ function AppSession({
             locale={locale}
             mutationAvailable={mutationAvailable}
             onDraftChange={setBudgetDraft}
             onRunMutation={runPreparedMutation}
             t={t}
           />
         )}
         {route === "reachy-offline" && (
           <ReachyOfflineView
             actionAuthorityFresh={actionAuthorityFresh}
+            locale={locale}
             mutationAvailable={mutationAvailable}
             onRunMutation={runPreparedMutation}
             reachy={management.reachy}
             offline={management.offline}
             t={t}
           />
         )}
         {route === "privacy" && (
           <PrivacyView
             active={privacyShieldActive}
@@ -2156,44 +2158,51 @@ function searchCitationMessageKey(
       return "search.citationRejected";
     case "partial":
       return "search.citationPartial";
     case "not_started":
       return "search.citationNotStarted";
   }
 }
 
 function ReachyOfflineView({
   actionAuthorityFresh,
+  locale,
   mutationAvailable,
   onRunMutation,
   reachy,
   offline,
   t,
 }: {
   actionAuthorityFresh: boolean;
+  locale: Locale;
   mutationAvailable: (path: AdminMutationRequest["path"]) => boolean;
   onRunMutation: RunPreparedMutation;
   reachy: ManagementResource<"reachy">;
   offline: ManagementResource<"offline">;
   t: Translate;
 }) {
   const ready = reachy.status === "ready" && offline.status === "ready";
   const gestureTestAvailable = mutationAvailable(
     "/api/v1/reachy/gestures/{gesture}/test",
   );
   const promptTestAvailable = mutationAvailable("/api/v1/offline/prompts/test");
   const writeControlsAvailable = gestureTestAvailable || promptTestAvailable;
   return (
     <section className="owner-page">
       <div className="page-kicker">{t("reachy.kicker")}</div>
       <h2>{t("route.reachyOffline")}</h2>
-      <ResourceMessage resources={[reachy, offline]} t={t} />
+      <ResourceMessage resources={[reachy]} t={t} />
+      {reachy.status === "ready" && reachy.data !== null && (
+        <ReachyStatusCard reachy={reachy.data} locale={locale} t={t} />
+      )}
+      <h3>{t("reachy.offlineAsr")}</h3>
+      <ResourceMessage resources={[offline]} t={t} />
       {ready && reachy.data !== null && offline.data !== null && (
         <div className="management-stack">
           <p className="private-row">{t("reachy.noVoiceAdmin")}</p>
           {!writeControlsAvailable && (
             <p className="unavailable-state">{t("shell.writeUnavailable")}</p>
           )}
           {writeControlsAvailable && (
             <div className="toolbar-row">
               {gestureTestAvailable && (
                 <button
@@ -2223,29 +2232,25 @@ function ReachyOfflineView({
                       path: "/api/v1/offline/prompts/test",
                       payload: {},
                     });
                   }}
                 >
                   {t("action.testOfflinePrompt")}
                 </button>
               )}
             </div>
           )}
+        </div>
+      )}
+      {offline.status === "ready" && offline.data !== null && (
+        <div className="management-stack">
           <dl className="detail-grid">
-            <div>
-              <dt>{t("ledger.reachy.label")}</dt>
-              <dd>{reachy.data.state}</dd>
-            </div>
-            <div>
-              <dt>{t("common.ready")}</dt>
-              <dd>{reachy.data.ready ? t("common.yes") : t("common.no")}</dd>
-            </div>
             <div>
               <dt>{t("reachy.offlineAsr")}</dt>
               <dd>
                 {offline.data.offline_asr_available
                   ? t("common.available")
                   : t("common.unavailable")}
               </dd>
             </div>
             <div>
               <dt>{t("common.catalog")}</dt>
@@ -2286,71 +2291,75 @@ function PrivacyAccessView({
   onRunMutation: RunPreparedMutation;
   passkeys: ManagementResource<"passkeys">;
   t: Translate;
 }) {
   const ready = privacy.status === "ready" && access.status === "ready";
   const deactivateAvailable = mutationAvailable("/api/v1/privacy/deactivate");
   const accessMutationAvailable =
     lanHttpsAvailable && mutationAvailable("/api/v1/access");
   const writeControlsAvailable = deactivateAvailable || accessMutationAvailable;
   const planes =
-    ready && privacy.data !== null && access.data !== null
-      ? privacyPlaneRows(privacy.data, access.data, locale, t)
+    privacy.status === "ready" && privacy.data !== null
+      ? privacyPlaneRows(privacy.data, locale, t)
       : [];
   return (
     <section className="owner-page">
       <div className="page-kicker">{t("privacyAccess.kicker")}</div>
       <h2>{t("route.privacyAccess")}</h2>
-      <ResourceMessage resources={[privacy, access]} t={t} />
-      {ready && privacy.data !== null && access.data !== null && (
+      <ResourceMessage resources={[access]} t={t} />
+      {access.status === "ready" && access.data !== null && (
+        <AccessStatusCard access={access.data} locale={locale} t={t} />
+      )}
+      <ResourceMessage resources={[privacy]} t={t} />
+      {privacy.status === "ready" && privacy.data !== null && (
         <div className="management-stack">
           <div className="system-list">
             {planes.map((plane) => (
               <div key={plane.label}>
                 <span>{plane.label}</span>
                 <strong>{plane.value}</strong>
               </div>
             ))}
           </div>
           <p className="muted-copy">
             {t("privacyAccess.missing", {
               items:
                 privacy.data.missing_acknowledgements.length === 0
                   ? t("common.none")
                   : privacy.data.missing_acknowledgements.join(", "),
             })}
           </p>
           {!writeControlsAvailable && (
             <p className="unavailable-state">{t("shell.writeUnavailable")}</p>
           )}
-          {writeControlsAvailable && (
+          {ready && writeControlsAvailable && (
             <div className="action-row">
               {deactivateAvailable && (
                 <button
                   type="button"
                   disabled={!actionAuthorityFresh || privacy.data.state === "inactive"}
                   onClick={() => {
                     void onRunMutation({
                       action: t("action.deactivateShield"),
                       method: "POST",
                       path: "/api/v1/privacy/deactivate",
                       payload: {},
                     });
                   }}
                 >
                   {t("action.deactivateShield")}
                 </button>
               )}
               {accessMutationAvailable && (
                 <button
                   type="button"
-                  disabled={!actionAuthorityFresh || access.data.access_mode === "lan_https"}
+                  disabled={!actionAuthorityFresh}
                   onClick={() => {
                     void onRunMutation({
                       action: t("action.enableLanHttps"),
                       method: "PATCH",
                       path: "/api/v1/access",
                       payload: {desired_access: {access_mode: "lan_https"}},
                     });
                   }}
                 >
                   {t("action.enableLanHttps")}
@@ -2869,21 +2878,20 @@ function privacyActivationStatusKey(privacy: ApiPrivacyView): MessageKey {
     return "privacy.activationPartial";
   }
   if (privacy.state === "failed_local_authority") {
     return "privacy.activationFailed";
   }
   return "privacy.activationInactive";
 }
 
 function privacyPlaneRows(
   privacy: ApiPrivacyView,
-  access: ManagementViews["access"],
   locale: Locale,
   t: Translate,
 ): Array<{label: string; value: string}> {
   const privacyWithOptionalEffects = privacy as ApiPrivacyView & {
     privacy_effects?: unknown;
   };
   const effects = isCanonicalPrivacyEffectRegistry(
     privacyWithOptionalEffects.privacy_effects,
   )
     ? privacy.privacy_effects
@@ -2894,24 +2902,20 @@ function privacyPlaneRows(
         label: t("privacyAccess.effectsUnavailable"),
         value: t("privacyAccess.failClosed"),
       },
     ];
   }
   return [
     ...effects.map((effect) => ({
       label: privacyEffectLabel(effect.effect_id, t),
       value: privacyEffectStateLabel(effect.state, t),
     })),
-    {
-      label: t("privacyAccess.planeRemote"),
-      value: access.access_mode,
-    },
     {
       label: t("privacyAccess.planeShieldMode"),
       value: privacy.state,
     },
     {
       label: t("privacyAccess.planeTimer"),
       value: formatTimestamp(locale, privacy.updated_at),
     },
   ];
 }

## apps/admin/src/app.test.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/app.test.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.test.tsx
index 76ee7cd..e434929 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/app.test.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.test.tsx
@@ -204,21 +204,21 @@ function pendingApprovalViews(): Partial<ManagementViews> {
       next_cursor: null,
     },
   };
 }
 
 function privacyAccessViews(): Partial<ManagementViews> {
   return {
     access: {
       access_mode: "loopback",
       lan_https: null,
-      updated_at: "2026-08-27T09:00:00Z",
+      observed_at: "2026-08-27T09:00:00Z",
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
@@ -2067,21 +2067,21 @@ describe("App", () => {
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
-      updated_at: "2026-08-27T09:00:00Z",
+      observed_at: "2026-08-27T09:00:00Z",
     } satisfies ManagementViews["access"];
 
     render(
       <App
         initialManagementViews={{
           access,
           privacy: privacyWithEffects,
         }}
       />,
     );

## apps/admin/src/i18n.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/i18n.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.ts
index da60893..9c6b221 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/i18n.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.ts
@@ -349,20 +349,35 @@ const englishMessages = {
   "profiles.ready": "Encrypted export ready for browser handoff.",
   "profiles.retry": "Retry",
   "profiles.saveEncryptedCopy": "Save encrypted copy",
   "profiles.sectionCopy": "Choose an exact profile, review the prepared server text, then verify with a passkey.",
   "profiles.unavailable": "Profile data is unavailable until an authenticated Core session is current.",
   "profiles.verifyPasskey": "Verify passkey and continue",
   "profiles.verifying": "Verifying the passkey…",
   "reachy.noVoiceAdmin": "No administrative configuration by voice",
   "reachy.offlineAsr": "Offline ASR",
   "reachy.kicker": "Robot safety",
+  "reachyStatus.heading": "Reachy transport observation",
+  "reachyStatus.configured": "Transport configured",
+  "reachyStatus.transport": "Transport ready",
+  "reachyStatus.session": "Authenticated session available",
+  "reachyStatus.privacy": "Privacy authority closed",
+  "reachyStatus.notConfigured": "Transport not configured",
+  "reachyStatus.ready": "Transport and session observed ready",
+  "reachyStatus.privacyBlocked": "Blocked by privacy authority",
+  "reachyStatus.unavailable": "Readiness unverified",
+  "reachyStatus.degraded": "Transport degraded",
+  "reachyStatus.disclaimer": "This is an as-of Core observation. It does not verify audio, movement or a physical stop, and it does not authorize a gesture.",
+  "accessStatus.heading": "Owner access configuration",
+  "accessStatus.mode": "Access mode",
+  "accessStatus.loopback": "Loopback only",
+  "accessStatus.disclaimer": "This describes the composed owner app configuration, not a running-listener or network-reachability check. LAN access is not enabled.",
   "route.aiBudget": "AI & budget",
   "route.approvals": "Approvals",
   "route.audit": "Audit",
   "route.backups": "Backups",
   "route.family": "Family + memory",
   "route.home": "Home",
   "route.memory": "Memory",
   "route.peopleIdentity": "People & identity",
   "route.privacy": "Privacy",
   "route.privacyAccess": "Privacy & access",
@@ -810,20 +825,35 @@ const hindiMessages: Record<MessageKey, string> = {
   "profiles.ready": "एन्क्रिप्टेड निर्यात ब्राउज़र को सौंपने के लिए तैयार है।",
   "profiles.retry": "फिर प्रयास करें",
   "profiles.saveEncryptedCopy": "एन्क्रिप्टेड प्रति सहेजें",
   "profiles.sectionCopy": "सटीक प्रोफ़ाइल चुनें, सर्वर का तैयार पाठ देखें, फिर पासकी से सत्यापित करें।",
   "profiles.unavailable": "प्रमाणित Core सत्र वर्तमान होने तक प्रोफ़ाइल डेटा अनुपलब्ध है।",
   "profiles.verifyPasskey": "पासकी सत्यापित कर जारी रखें",
   "profiles.verifying": "पासकी सत्यापित हो रही है…",
   "reachy.noVoiceAdmin": "आवाज से कोई प्रशासनिक कॉन्फिगरेशन नहीं",
   "reachy.offlineAsr": "ऑफलाइन ASR",
   "reachy.kicker": "रोबोट सुरक्षा",
+  "reachyStatus.heading": "रीची कनेक्शन का अवलोकन",
+  "reachyStatus.configured": "कनेक्शन कॉन्फिगर किया गया",
+  "reachyStatus.transport": "कनेक्शन तैयार",
+  "reachyStatus.session": "प्रमाणित सत्र उपलब्ध",
+  "reachyStatus.privacy": "गोपनीयता अधिकार बंद",
+  "reachyStatus.notConfigured": "कनेक्शन कॉन्फिगर नहीं है",
+  "reachyStatus.ready": "कनेक्शन और सत्र तैयार देखे गए",
+  "reachyStatus.privacyBlocked": "गोपनीयता अधिकार द्वारा बंद",
+  "reachyStatus.unavailable": "तैयारी अपुष्ट है",
+  "reachyStatus.degraded": "कनेक्शन में समस्या है",
+  "reachyStatus.disclaimer": "यह उस समय Core का अवलोकन है। यह आवाज, गति या भौतिक रोक सत्यापित नहीं करता और किसी इशारे की अनुमति नहीं देता।",
+  "accessStatus.heading": "मालिक पहुंच कॉन्फिगरेशन",
+  "accessStatus.mode": "पहुंच का तरीका",
+  "accessStatus.loopback": "केवल इसी मशीन से पहुंच",
+  "accessStatus.disclaimer": "यह तैयार मालिक ऐप का कॉन्फिगरेशन बताता है, चालू नेटवर्क सेवा या नेटवर्क पहुंच की जांच नहीं। LAN पहुंच चालू नहीं है।",
   "route.aiBudget": "एआई और बजट",
   "route.approvals": "अनुमोदन",
   "route.audit": "ऑडिट",
   "route.backups": "बैकअप",
   "route.family": "परिवार और स्मृति",
   "route.home": "होम",
   "route.memory": "स्मृति",
   "route.peopleIdentity": "लोग और पहचान",
   "route.privacy": "गोपनीयता",
   "route.privacyAccess": "गोपनीयता और पहुंच",

## apps/admin/src/operational-status-cards.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/operational-status-cards.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/operational-status-cards.tsx
index e69de29..a95e1bb 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/operational-status-cards.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/operational-status-cards.tsx
@@ -0,0 +1,59 @@
+import type {ReactNode} from "react";
+
+import type {ManagementViews} from "./api/owner-console-client";
+import {formatTimestampForLocale, type Locale, type MessageKey} from "./i18n";
+
+type Translate = (key: MessageKey) => string;
+type Display = {locale: Locale; t: Translate};
+
+const reachyStates = {
+  not_configured: "reachyStatus.notConfigured",
+  ready: "reachyStatus.ready",
+  privacy_blocked: "reachyStatus.privacyBlocked",
+  unavailable: "reachyStatus.unavailable",
+  degraded: "reachyStatus.degraded",
+} as const satisfies Record<ManagementViews["reachy"]["state"], MessageKey>;
+
+function Field({label, children}: {label: string; children: ReactNode}) {
+  return <div><dt>{label}</dt><dd>{children}</dd></div>;
+}
+
+function observedBoolean(value: boolean | null, t: Translate): string {
+  return t(value === null ? "evidence.unknown" : value ? "common.yes" : "common.no");
+}
+
+export function ReachyStatusCard({reachy, locale, t}: Display & {
+  reachy: ManagementViews["reachy"];
+}) {
+  return (
+    <article className="management-card" aria-label={t("reachyStatus.heading")}>
+      <h3>{t("reachyStatus.heading")}</h3>
+      <p className={`state-pill ${reachy.state}`}>{t(reachyStates[reachy.state])}</p>
+      <dl className="detail-grid">
+        <Field label={t("reachyStatus.configured")}>{observedBoolean(reachy.transport_configured, t)}</Field>
+        <Field label={t("reachyStatus.transport")}>{observedBoolean(reachy.transport_ready, t)}</Field>
+        <Field label={t("reachyStatus.session")}>{observedBoolean(reachy.authenticated_session_available, t)}</Field>
+        <Field label={t("reachyStatus.privacy")}>{observedBoolean(reachy.privacy_closed, t)}</Field>
+        <Field label={t("evidence.observed")}>{formatTimestampForLocale(locale, reachy.observed_at)}</Field>
+      </dl>
+      <p className="muted-copy">{t("reachyStatus.disclaimer")}</p>
+      <p className="muted-copy">{t("evidence.lastChangeUnknown")}</p>
+    </article>
+  );
+}
+
+export function AccessStatusCard({access, locale, t}: Display & {
+  access: ManagementViews["access"];
+}) {
+  return (
+    <article className="management-card" aria-label={t("accessStatus.heading")}>
+      <h3>{t("accessStatus.heading")}</h3>
+      <dl className="detail-grid">
+        <Field label={t("accessStatus.mode")}>{t("accessStatus.loopback")}</Field>
+        <Field label={t("evidence.observed")}>{formatTimestampForLocale(locale, access.observed_at)}</Field>
+      </dl>
+      <p className="muted-copy">{t("accessStatus.disclaimer")}</p>
+      <p className="muted-copy">{t("evidence.lastChangeUnknown")}</p>
+    </article>
+  );
+}

## apps/admin/src/operational-status-cards.test.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/operational-status-cards.test.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/operational-status-cards.test.tsx
index e69de29..f37a23b 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/operational-status-cards.test.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/operational-status-cards.test.tsx
@@ -0,0 +1,161 @@
+import {cleanup, render, screen, waitFor, within} from "@testing-library/react";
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

## tests/e2e/phase1-management.spec.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/e2e/phase1-management.spec.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/phase1-management.spec.ts
index 12de6e9..029e948 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/e2e/phase1-management.spec.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/phase1-management.spec.ts
@@ -16,25 +16,27 @@ type ReachyView = ManagementViews["reachy"];
 
 test("remaining Phase 1 management routes are privacy-safe and storage-free", async ({
   context,
   page,
 }) => {
   await mockAdminGet(page, "/api/v1/approvals", {
     items: [],
     next_cursor: null,
   } satisfies ApprovalListView);
   await mockAdminGet(page, "/api/v1/reachy", {
-    gesture_tests: [{display_text: "Nod readiness check", gesture: "nod"}],
-    privacy_blocked: false,
-    ready: true,
+    gesture_tests: [{display_text: "Nod once.", gesture: "nod"}],
+    privacy_closed: false,
+    transport_configured: true,
+    transport_ready: true,
+    authenticated_session_available: true,
     state: "ready",
-    updated_at: "2026-08-27T09:00:00Z",
+    observed_at: "2026-08-27T09:00:00Z",
   } satisfies ReachyView);
   await mockAdminGet(page, "/api/v1/offline", {
     offline_asr_available: true,
     prompt_catalog_version: "guest-1",
     prompt_tests: [
       {
         catalog_version: "guest-1",
         display_text: "Cloud STT remains disabled in offline test",
         language: "en",
         prompt_id: "guest_cloud_stt",
@@ -45,27 +47,23 @@ test("remaining Phase 1 management routes are privacy-safe and storage-free", as
   } satisfies OfflineCapabilityView);
   await mockAdminGet(page, "/api/v1/privacy", {
     edge_acknowledged: true,
     local_authority_closed: true,
     missing_acknowledgements: [],
     privacy_effects: completePrivacyEffects(),
     state: "active",
     updated_at: "2026-08-27T09:00:00Z",
   } satisfies PrivacyApiView);
   await mockAdminGet(page, "/api/v1/access", {
-    access_mode: "lan_https",
-    lan_https: {
-      csrf_required: true,
-      https_required: true,
-      passkey_required: true,
-    },
-    updated_at: "2026-08-27T09:00:00Z",
+    access_mode: "loopback",
+    lan_https: null,
+    observed_at: "2026-08-27T09:00:00Z",
   } satisfies AccessConfigView);
   await mockAdminGet(page, "/api/v1/audit", {
     items: [
       {
         audit_handle: "audit_e2e_01",
         category: "privacy",
         integrity_state: "verified",
         occurred_at: "2026-08-27T09:00:00Z",
         outcome: "executed",
         public_hash_hex:
@@ -100,21 +98,22 @@ test("remaining Phase 1 management routes are privacy-safe and storage-free", as
     "Conversation capture",
     "Tuntun Home dispatch",
     "Camera outcomes",
     "Room media display",
     "Private AI, desktop, robot",
     "Remote plugin",
     "Shared display projection",
   ] as const) {
     await expect(page.getByText(label, {exact: true})).toBeVisible();
   }
-  await expect(page.getByText("Remote sessions")).toBeVisible();
+  await expect(page.getByRole("article", {name: "Owner access configuration"})).toBeVisible();
+  await expect(page.getByText("Loopback only")).toBeVisible();
 
   expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([
     0,
     0,
   ]);
   expect(await context.cookies()).toEqual([]);
 });
 
 test("production default does not render synthetic records without API data", async ({
   context,

## tests/e2e/privacy-access.spec.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/e2e/privacy-access.spec.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/privacy-access.spec.ts
index 4d243d2..b9cff2b 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/e2e/privacy-access.spec.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/privacy-access.spec.ts
@@ -105,21 +105,21 @@ test("privacy planes render independent Core effect statuses", async ({
         state: "authority_revoked",
         stop_requested_at: null,
       },
     ],
     state: "degraded_local_blocked",
     updated_at: "2026-08-27T09:00:00Z",
   } satisfies PrivacyApiView);
   await mockAdminGet(page, "/api/v1/access", {
     access_mode: "loopback",
     lan_https: null,
-    updated_at: "2026-08-27T09:00:00Z",
+    observed_at: "2026-08-27T09:00:00Z",
   } satisfies AccessConfigView);
 
   await loginWithMockPasskey(page, {
     passkeys: {
       passkeys: [
         {
           capability: "owner_admin",
           created_at: "2026-08-27T08:00:00Z",
           credential_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f",
           factor: "passkey",

## tests/e2e/admin-a11y-localization.spec.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/e2e/admin-a11y-localization.spec.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/admin-a11y-localization.spec.ts
index c50b3b5..8eb99b5 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/e2e/admin-a11y-localization.spec.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/admin-a11y-localization.spec.ts
@@ -339,21 +339,21 @@ function degradedPrivacyView(): ManagementViews["privacy"] {
     }),
     state: "degraded_local_blocked",
     updated_at: "2026-08-27T09:00:03Z",
   };
 }
 
 function loopbackAccessView(): ManagementViews["access"] {
   return {
     access_mode: "loopback",
     lan_https: null,
-    updated_at: "2026-08-27T09:00:00Z",
+    observed_at: "2026-08-27T09:00:00Z",
   };
 }
 
 function pendingApprovalListView(): ManagementViews["approvals"] {
   return {
     items: [
       {
         approval_id: "appr_visual_test_00001",
         consent_health: "ok",
         count_impact: "single",

## tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt
index 73f0433..d7f43a7 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt
@@ -48,21 +48,21 @@
   {
     "id": "degraded",
     "disabledButtons": [
       "Deactivate shield",
       "Enable LAN HTTPS"
     ],
     "hash": "#/privacy-access",
     "mainHeading": "Privacy & access",
     "routeLinkText": "Privacy & access",
     "searchResultText": "",
-    "workspaceText": "EnvironmentLocal betaRoutePrivacy & accessSessionactiveRoute originlocalhostAttention0ShieldPrivacy Shield activeFeature manifest and freshnessSearch owner consoleHelp: Privacy effects are independent Core-reported facts.Core evidence loadedMicrophoneNot verifiedSeenNo evidenceValidNot applicableNo microphone evidence loadedReachyNot verifiedSeenNo evidenceValidNot applicableNo robot evidence loadedCloudNot verifiedSeenNo evidenceValidNot applicableNo route evidence loadedPrivacy modeNot verifiedSeenNo evidenceValidNot applicableNo privacy receipt loadedTimerNot verifiedSeenNo evidenceValidNot applicableNo action evidence loadedSystem healthNot verifiedSeenNo evidenceValidNot applicableNo runtime evidence loadedPrivacy & accessPrivacy & accessConversation capturephysically verifiedTuntun Home dispatchphysically verifiedCamera outcomesphysically verifiedRoom media displayphysically verifi"
+    "workspaceText": "EnvironmentLocal betaRoutePrivacy & accessSessionactiveRoute originlocalhostAttention0ShieldPrivacy Shield activeFeature manifest and freshnessSearch owner consoleHelp: Privacy effects are independent Core-reported facts.Core evidence loadedMicrophoneNot verifiedSeenNo evidenceValidNot applicableNo microphone evidence loadedReachyNot verifiedSeenNo evidenceValidNot applicableNo robot evidence loadedCloudNot verifiedSeenNo evidenceValidNot applicableNo route evidence loadedPrivacy modeNot verifiedSeenNo evidenceValidNot applicableNo privacy receipt loadedTimerNot verifiedSeenNo evidenceValidNot applicableNo action evidence loadedSystem healthNot verifiedSeenNo evidenceValidNot applicableNo runtime evidence loadedPrivacy & accessPrivacy & accessOwner access configurationAccess modeLoopback onlyObserved at27 Aug 2026, 9:00 amThis describes the composed owner app configuration, not a running"
   },
   {
     "id": "privacy-on",
     "disabledButtons": [],
     "hash": "#/privacy",
     "mainHeading": "Privacy",
     "routeLinkText": "Privacy",
     "searchResultText": "",
     "workspaceText": "EnvironmentLocal betaRoutePrivacySessionactiveRoute originlocalhostAttention0ShieldPrivacy Shield activeFeature manifest and freshnessSearch owner consoleHelp: Privacy shows server-confirmed shield state only.Core evidence loadedMicrophoneNot verifiedSeenNo evidenceValidNot applicableNo microphone evidence loadedReachyNot verifiedSeenNo evidenceValidNot applicableNo robot evidence loadedCloudNot verifiedSeenNo evidenceValidNot applicableNo route evidence loadedPrivacy modeNot verifiedSeenNo evidenceValidNot applicableNo privacy receipt loadedTimerNot verifiedSeenNo evidenceValidNot applicableNo action evidence loadedSystem healthNot verifiedSeenNo evidenceValidNot applicableNo runtime evidence loadedPrivacyPrivacyPrivacy Shield activeTuntun authority is revoked for new capture and egress; independent continuations remain separately labelled."
   },
