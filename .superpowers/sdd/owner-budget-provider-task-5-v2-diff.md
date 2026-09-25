# owner-budget-provider incremental review task-5-v2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/admin/src/app.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/admin/src/app.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.tsx
index 52ffc9d..0951132 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/admin/src/app.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.tsx
@@ -20,26 +20,26 @@ import {
   type ManagementViews,
   type OwnerConsoleCapabilitiesView,
   type OwnerSearchView,
   type PrivacyView as ApiPrivacyView,
   type StepUpRequired,
 } from "./api/owner-console-client";
 import {isPrivateLanHost} from "./api/client";
 import {
   formatMessage,
   formatSgdMicrosExactForLocale,
-  formatSgdMicrosForLocale,
   formatTimestampForLocale,
   type Locale,
   type MessageKey,
 } from "./i18n";
 import {LanguageControl} from "./language-control";
+import {BudgetStatusCard, ProviderStatusCards} from "./provider-budget-cards";
 import {
   BackupPagingController,
   type BackupPagingView,
 } from "./backup-paging";
 import {ProfileLifecyclePanel, type ProfileLifecycleClient} from "./profile-lifecycle";
 import {ProfileConsentPanel, type ProfileConsentClient} from "./profile-consents";
 import "./styles/global.css";
 
 export type {ManagementViews} from "./api/owner-console-client";
 
@@ -1896,198 +1896,114 @@ function MemoryView({
               </article>
             ))
           )}
         </div>
       )}
     </section>
   );
 }
 
 function AiBudgetView({
-  actionAuthorityFresh,
-  budget,
-  providers,
-  searchStatus,
-  draft,
-  locale,
-  mutationAvailable,
-  onDraftChange,
-  onRunMutation,
-  t,
+  actionAuthorityFresh, budget, providers, searchStatus, draft, locale,
+  mutationAvailable, onDraftChange, onRunMutation, t,
 }: {
   actionAuthorityFresh: boolean;
   budget: ManagementResource<"budget">;
   providers: ManagementResource<"providers">;
   searchStatus: ManagementResource<"searchStatus">;
   draft: string;
   locale: Locale;
   mutationAvailable: (path: AdminMutationRequest["path"]) => boolean;
   onDraftChange: (value: string) => void;
   onRunMutation: RunPreparedMutation;
   t: Translate;
 }) {
-  const ready = budget.status === "ready" && providers.status === "ready";
+  const budgetReady = budget.status === "ready" && budget.data !== null;
   const budgetWriteAvailable = mutationAvailable("/api/v1/budget");
-  const providerReviewAvailable = mutationAvailable(
-    "/api/v1/providers/{provider}/review",
-  );
+  const providerReviewAvailable = mutationAvailable("/api/v1/providers/{provider}/review");
   const providerToggleAvailable = mutationAvailable("/api/v1/providers/{provider}");
-  const writeControlsAvailable =
-    budgetWriteAvailable || providerReviewAvailable || providerToggleAvailable;
   const hardLimit = budget.data?.hard_limit_micros_sgd ?? 0;
   const hardLimitDisplay = draft || microsToSgdDollars(hardLimit);
   const parsedDraft = Number(draft || microsToSgdDollars(hardLimit));
-  const canStage =
-    budgetWriteAvailable &&
-    actionAuthorityFresh &&
-    ready &&
-    Number.isFinite(parsedDraft) &&
-    parsedDraft > 0;
+  const canStage = budgetWriteAvailable && actionAuthorityFresh && budgetReady &&
+    Number.isFinite(parsedDraft) && parsedDraft > 0;
 
   return (
     <section className="owner-page">
       <div className="page-kicker">{t("common.pricing")}</div>
       <h2>{t("route.aiBudget")}</h2>
       <SearchBoundaryCard locale={locale} resource={searchStatus} t={t} />
-      <ResourceMessage resources={[budget, providers, searchStatus]} t={t} />
-      {ready && budget.data !== null && providers.data !== null && (
-        <div className="management-stack">
-          {!writeControlsAvailable && (
-            <p className="unavailable-state">{t("shell.writeUnavailable")}</p>
-          )}
-          {budgetWriteAvailable && (
-            <div className="form-strip">
-              <label htmlFor="hard-limit">{t("form.hardLimit")}</label>
-              <input
-                id="hard-limit"
-                inputMode="decimal"
-                min="0"
-                step="1"
-                type="number"
-                value={hardLimitDisplay}
-                onChange={(event) => onDraftChange(event.currentTarget.value)}
-              />
-              <button
-                type="button"
-                disabled={!canStage}
-                onClick={() => {
-                  void onRunMutation({
-                    action: t("action.saveBudget"),
-                    method: "PATCH",
-                    path: "/api/v1/budget",
-                    payload: {
-                      hard_limit_micros_sgd: Math.round(parsedDraft * 1_000_000),
-                    },
-                  });
-                }}
-              >
-                {t("action.save")}
-              </button>
-            </div>
+      <ResourceMessage resources={[searchStatus]} t={t} />
+      <div className="management-stack">
+        <section aria-labelledby="monthly-budget-heading">
+          <h3 id="monthly-budget-heading">{t("budget.heading")}</h3>
+          <ResourceMessage resources={[budget]} t={t} />
+          {budgetReady && budget.data !== null && (
+            <BudgetStatusCard budget={budget.data} locale={locale} t={t}>
+              {!budgetWriteAvailable && <p className="unavailable-state">{t("shell.writeUnavailable")}</p>}
+              {budgetWriteAvailable && (
+                <div className="form-strip">
+                  <label htmlFor="hard-limit">{t("form.hardLimit")}</label>
+                  <input id="hard-limit" inputMode="decimal" min="0" step="1" type="number"
+                    value={hardLimitDisplay}
+                    onChange={(event) => onDraftChange(event.currentTarget.value)} />
+                  <button type="button" disabled={!canStage} onClick={() => {
+                    void onRunMutation({
+                      action: t("action.saveBudget"), method: "PATCH", path: "/api/v1/budget",
+                      payload: {hard_limit_micros_sgd: Math.round(parsedDraft * 1_000_000)},
+                    });
+                  }}>{t("action.save")}</button>
+                </div>
+              )}
+            </BudgetStatusCard>
           )}
-          <dl className="detail-grid">
-            <div>
-              <dt>{t("common.month")}</dt>
-              <dd>{budget.data.month_key}</dd>
-            </div>
-            <div>
-              <dt>{t("common.spent")}</dt>
-              <dd>{formatSgdMicros(locale, budget.data.spent_micros_sgd)}</dd>
-            </div>
-            <div>
-              <dt>{t("common.projected")}</dt>
-              <dd>{formatSgdMicros(locale, budget.data.projected_micros_sgd)}</dd>
-            </div>
-            <div>
-              <dt>{t("common.pricing")}</dt>
-              <dd>{budget.data.pricing_state}</dd>
-            </div>
-          </dl>
-          <div className="management-grid">
-            {providers.data.providers.map((provider) => (
-              <article className="management-card" key={provider.provider}>
-                <div className="card-head">
-                  <div>
-                    <p className="eyebrow">{provider.availability}</p>
-                    <h3>{provider.provider}</h3>
-                  </div>
-                  <span className={`state-pill ${provider.review.state}`}>
-                    {provider.review.state}
-                  </span>
+        </section>
+        <section aria-labelledby="provider-status-heading">
+          <h3 id="provider-status-heading">{t("providers.heading")}</h3>
+          <ResourceMessage resources={[providers]} t={t} />
+          {providers.status === "ready" && providers.data !== null && (
+            <ProviderStatusCards providers={providers.data} locale={locale} t={t}
+              renderActions={(provider) => (
+                <div className="action-row">
+                  {providerReviewAvailable && (
+                    <button type="button" disabled={!actionAuthorityFresh} onClick={() => {
+                      void onRunMutation({
+                        action: t("action.reviewProvider"), method: "POST",
+                        path: "/api/v1/providers/{provider}/review",
+                        pathParams: {provider: provider.provider},
+                        payload: {desired_review: {
+                          accept_current_evidence: true,
+                          acknowledge_non_zdr_processing: true,
+                          acknowledge_provider_limit_is_defense_in_depth: true,
+                        }},
+                      });
+                    }}>{t("action.reviewProvider")}</button>
+                  )}
+                  {providerToggleAvailable && provider.toggle_supported && (
+                    <button type="button" disabled={!actionAuthorityFresh} onClick={() => {
+                      void onRunMutation({
+                        action: provider.configuration_enabled
+                          ? t("action.disableProvider") : t("action.enableProvider"),
+                        method: "PATCH", path: "/api/v1/providers/{provider}",
+                        pathParams: {provider: provider.provider},
+                        payload: {desired_provider: {enabled: !provider.configuration_enabled}},
+                      });
+                    }}>{provider.configuration_enabled ? t("action.disableProvider") : t("action.enableProvider")}</button>
+                  )}
+                  {!providerReviewAvailable && !(providerToggleAvailable && provider.toggle_supported) && (
+                    <p className="unavailable-state">{t("shell.writeUnavailable")}</p>
+                  )}
                 </div>
-                <dl className="detail-grid">
-                  <div>
-                    <dt>{t("common.enabled")}</dt>
-                    <dd>{provider.enabled ? t("common.yes") : t("common.no")}</dd>
-                  </div>
-                  <div>
-                    <dt>{t("common.pricing")}</dt>
-                    <dd>{provider.pricing.state}</dd>
-                  </div>
-                  <div>
-                    <dt>{t("common.routes")}</dt>
-                    <dd>{provider.routes.length}</dd>
-                  </div>
-                </dl>
-                {(providerReviewAvailable || providerToggleAvailable) && (
-                  <div className="action-row">
-                    {providerReviewAvailable && (
-                      <button
-                        type="button"
-                        disabled={!actionAuthorityFresh}
-                        onClick={() => {
-                          void onRunMutation({
-                            action: t("action.reviewProvider"),
-                            method: "POST",
-                            path: "/api/v1/providers/{provider}/review",
-                            pathParams: {provider: provider.provider},
-                            payload: {
-                              desired_review: {
-                                accept_current_evidence: true,
-                                acknowledge_non_zdr_processing: true,
-                                acknowledge_provider_limit_is_defense_in_depth: true,
-                              },
-                            },
-                          });
-                        }}
-                      >
-                        {t("action.reviewProvider")}
-                      </button>
-                    )}
-                    {providerToggleAvailable && (
-                      <button
-                        type="button"
-                        disabled={!actionAuthorityFresh}
-                        onClick={() => {
-                          void onRunMutation({
-                            action: provider.enabled
-                              ? t("action.disableProvider")
-                              : t("action.enableProvider"),
-                            method: "PATCH",
-                            path: "/api/v1/providers/{provider}",
-                            pathParams: {provider: provider.provider},
-                            payload: {desired_provider: {enabled: !provider.enabled}},
-                          });
-                        }}
-                      >
-                        {provider.enabled
-                          ? t("action.disableProvider")
-                          : t("action.enableProvider")}
-                      </button>
-                    )}
-                  </div>
-                )}
-              </article>
-            ))}
-          </div>
-        </div>
-      )}
+              )} />
+          )}
+        </section>
+      </div>
     </section>
   );
 }
 
 function SearchBoundaryCard({
   locale,
   resource,
   t,
 }: {
   locale: Locale;
@@ -3109,24 +3025,20 @@ function ResourceMessage({
 }
 
 function formatTimestamp(locale: Locale, value: string): string {
   return formatTimestampForLocale(locale, value);
 }
 
 function microsToSgdDollars(value: number): string {
   return Number.isFinite(value) ? String(value / 1_000_000) : "";
 }
 
-function formatSgdMicros(locale: Locale, value: number): string {
-  return formatSgdMicrosForLocale(locale, value);
-}
-
 function privacyEffectsConfirmed(snapshot: OwnerConsoleSnapshot): boolean {
   return (
     snapshot.privacy === "shield_active" &&
     snapshot.microphone === "muted" &&
     snapshot.cloud === "blocked"
   );
 }
 
 function isOwnerConsoleSnapshot(value: unknown): value is OwnerConsoleSnapshot {
   if (typeof value !== "object" || value === null) return false;

## apps/admin/src/app.test.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/admin/src/app.test.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.test.tsx
index ac1faad..76ee7cd 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/admin/src/app.test.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.test.tsx
@@ -17,20 +17,22 @@ import {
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
+import {ownerBudgetView, ownerProviderView, staleBudgetView, staleProviderListView} from "../../../tests/unit/admin/provider-budget-fixtures";
+import referenceRouteStates from "../../../tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt?raw";
 
 const originalCredentials = Object.getOwnPropertyDescriptor(window.navigator, "credentials");
 const originalCreateURL = Object.getOwnPropertyDescriptor(URL, "createObjectURL");
 const originalRevokeURL = Object.getOwnPropertyDescriptor(URL, "revokeObjectURL");
 
 afterEach(() => {
   cleanup();
   vi.restoreAllMocks();
   vi.useRealTimers();
   for (const [target, key, descriptor] of [
@@ -109,20 +111,21 @@ function backupPage(
         integrity_state: metadataAvailable ? "not_verified" : "unavailable",
         manifest_hash_hex: null,
         size_band: metadataAvailable ? "small" : null,
         state: metadataAvailable ? "available" : "creating",
       },
     ],
     next_cursor: nextCursor,
   };
 }
 
+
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
@@ -1563,110 +1566,224 @@ describe("App", () => {
     });
 
     await waitFor(() => {
       expect(searchOwnerConsole).toHaveBeenCalledWith("Front", 8);
     });
     expect(await screen.findByText("Front camera")).toBeVisible();
     fireEvent.click(screen.getByRole("button", {name: "Front camera Recorder status"}));
     expect(screen.getByRole("heading", {name: "Privacy & access"})).toBeVisible();
   });
 
+  it("keeps a valid monthly budget visible when the provider read fails", async () => {
+    render(<App adminClient={unavailableAdminClient()}
+      initialManagementViews={{budget: ownerBudgetView()}} />);
+    fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));
+    const budget = await screen.findByRole("region", {name: "Monthly budget"});
+    expect(within(budget).getByText("2026-08")).toBeVisible();
+    expect(within(budget).getByText(/SGD\s+35\.00/u)).toBeVisible();
+    const providers = screen.getByRole("region", {name: "Provider status"});
+    await waitFor(() => expect(within(providers).getByText("Owner API unavailable")).toBeVisible());
+  });
+
+  it("keeps provider evidence visible when the budget read fails", async () => {
+    render(<App adminClient={unavailableAdminClient()}
+      initialManagementViews={{providers: ownerProviderView()}} />);
+    fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));
+    const providers = await screen.findByRole("region", {name: "Provider status"});
+    expect(within(providers).getByRole("heading", {name: "openai"})).toBeVisible();
+    for (const index of [1, 2, 3]) {
+      expect(within(providers).getByText(`route-price-${index}`)).toBeVisible();
+      expect(within(providers).getByText(String(index).repeat(64))).toBeVisible();
+    }
+    expect(within(providers).getByText("fx-2026-08")).toBeVisible();
+    expect(within(providers).getByText("f".repeat(64))).toBeVisible();
+    expect(within(providers).getByText(/^SGD\s+1\.350000$/u)).toBeVisible();
+    const budget = screen.getByRole("region", {name: "Monthly budget"});
+    await waitFor(() => expect(within(budget).getByText("Owner API unavailable")).toBeVisible());
+  });
+
+  it("renders unknown budget amounts without making them zero", () => {
+    render(<App initialManagementViews={{
+      budget: ownerBudgetView({accounting_state: "unavailable", state: "unavailable",
+        spent_micros_sgd: null, reserved_micros_sgd: null, projected_micros_sgd: null}),
+      providers: ownerProviderView(),
+    }} />);
+    fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));
+    const budget = screen.getByRole("region", {name: "Monthly budget"});
+    expect(within(budget).getAllByText("Unknown").length).toBeGreaterThanOrEqual(3);
+    expect(within(budget).queryByText(/SGD\s+0\.00/u)).not.toBeInTheDocument();
+  });
+
+  it("keeps recorded amounts distinct from unknown final liability", () => {
+    render(<App initialManagementViews={{
+      budget: ownerBudgetView({accounting_state: "unknown", state: "hard_stopped",
+        freeze: {state: "present", reason_code: "provider_usage_missing_unknown_overage",
+          recorded_at: "2026-08-27T08:59:00Z"}}),
+      providers: ownerProviderView(),
+    }} />);
+    fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));
+    const budget = screen.getByRole("region", {name: "Monthly budget"});
+    expect(within(budget).getByText(/SGD\s+35\.00/u)).toBeVisible();
+    expect(within(budget).getByText(/Total liability may be higher/u)).toBeVisible();
+    expect(within(budget).getByText("Cloud spending stopped")).toBeVisible();
+  });
+
+  it("keeps a malformed freeze stopped and distinguishes observation from changes", () => {
+    render(<App initialManagementViews={{
+      budget: ownerBudgetView({accounting_state: "unknown", state: "hard_stopped",
+        freeze: {state: "invalid", reason_code: null, recorded_at: null}}),
+      providers: ownerProviderView(),
+    }} />);
+    fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));
+    const budget = screen.getByRole("region", {name: "Monthly budget"});
+    expect(within(budget).getByText("Cloud spending stopped")).toBeVisible();
+    expect(within(budget).getByText("Invalid stop record — spending remains stopped")).toBeVisible();
+    expect(within(budget).getByText("Observed at")).toBeVisible();
+    expect(within(budget).getByText("Last change time is not available.")).toBeVisible();
+    const providers = screen.getByRole("region", {name: "Provider status"});
+    expect(within(providers).getByText(/not live provider-health checks/u)).toBeVisible();
+    expect(within(providers).getByText("Runtime identity observed at")).toBeVisible();
+  });
+
+  it("offers a provider toggle only for configured Qwen and the existing capability", () => {
+    render(<App initialCapabilities={writeCapabilities(["/api/v1/providers/{provider}"])}
+      initialManagementViews={{providers: ownerProviderView()}} />);
+    fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));
+    const openai = screen.getByRole("article", {name: "openai"});
+    expect(within(openai).queryByRole("button", {name: /provider/u})).toBeNull();
+    expect(within(openai).getByText("No configuration toggle")).toBeVisible();
+    const qwen = screen.getByRole("article", {name: "qwen"});
+    expect(within(qwen).getByRole("button", {name: "Enable provider"})).toBeDisabled();
+  });
+
+  it("hides Qwen controls when the owner API is read-only", () => {
+    render(<App initialCapabilities={readOnlyCapabilities()}
+      initialManagementViews={{providers: ownerProviderView(true)}} />);
+    fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));
+    expect(screen.getByRole("article", {name: "qwen"})).toBeVisible();
+    expect(screen.queryByRole("button", {name: /(?:Enable|Disable) provider/u})).toBeNull();
+  });
+
+  it("localizes budget uncertainty, freeze and route evidence in Hindi", () => {
+    render(<App locale="hi" initialManagementViews={{
+      budget: ownerBudgetView({accounting_state: "unknown", state: "hard_stopped",
+        freeze: {state: "present", reason_code: "provider_usage_missing_unknown_overage",
+          recorded_at: "2026-08-27T08:59:00Z"}}),
+      providers: ownerProviderView(),
+    }} />);
+    fireEvent.click(screen.getByRole("link", {name: "एआई और बजट"}));
+    const budget = screen.getByRole("region", {name: "मासिक बजट"});
+    expect(within(budget).getByText("क्लाउड खर्च बंद है")).toBeVisible();
+    expect(within(budget).getByText("कुल देय राशि दर्ज राशि से अधिक हो सकती है।")).toBeVisible();
+    const providers = screen.getByRole("region", {name: "प्रदाता स्थिति"});
+    expect(within(providers).getAllByText("प्रमाण वर्तमान है").length).toBeGreaterThan(3);
+    expect(within(providers).getByText("आवश्यक नहीं")).toBeVisible();
+    expect(within(providers).queryByText(/^(?:current|ready|disabled|not_required|hard_stopped)$/u)).toBeNull();
+  });
+
+  it("keeps the stale budget reference text aligned with the rendered DOM", async () => {
+    const client: AdminClient = {
+      isAuthenticated: () => true,
+      read: vi.fn(async () => ({active_profile_count: 0, consent_health: "ok",
+        generated_at: "2026-08-27T09:00:00Z", pending_operation_count: 0, profile_count: 0,
+      })) as AdminClient["read"],
+    };
+    render(<App adminClient={client}
+      initialCapabilities={writeCapabilities(["/api/v1/budget",
+        "/api/v1/providers/{provider}", "/api/v1/providers/{provider}/review"])}
+      initialManagementViews={{budget: staleBudgetView(), providers: staleProviderListView(),
+        searchStatus: {
+          actual_cost_micro_sgd: 1_000, citation_status: "validated", cloud_state: "ONLINE_ALLOWED",
+          health: "healthy", latest_receipt_id: null,
+          mode: {controlled_available: true, experimental_available: false,
+            experimental_expires_at: null, pass_cap: 1, reason_code: "search_authorized",
+            schema_version: "1.0", source_cap: 8, web_mode: "controlled"},
+          observed_at: "2026-08-27T09:00:00Z", pricing_version: "openai-search-pricing-v1",
+          provider_review_age_seconds: 60, provider_review_version: "openai-search-review-v1",
+          reserved_cost_micro_sgd: 2_000, schema_version: "1.0", search_tool_version: "web-search-v1",
+          valid_until: "2026-08-27T09:00:30Z",
+        },
+      }} />);
+    await screen.findByText("Core evidence loaded");
+    fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));
+    const workspace = screen.getByRole("main").cloneNode(true) as HTMLElement;
+    workspace.querySelector(".search-boundary-card")?.remove();
+    const normalize = (text: string | null) => (text ?? "").replace(/\s+/gu, " ").trim();
+    const expected = (JSON.parse(referenceRouteStates) as Array<{
+      id: string; workspaceText: string; disabledButtons: string[];
+    }>).find((entry) => entry.id === "stale");
+    expect(expected).toBeDefined();
+    expect(normalize(workspace.textContent).slice(0, 900)).toBe(expected?.workspaceText);
+    expect(Array.from(workspace.querySelectorAll("button:disabled"))
+      .map((button) => normalize(button.textContent)).sort((a, b) => a.localeCompare(b, "en")))
+      .toEqual(expected?.disabledButtons);
+  });
+
+  it("preserves prepared budget changes when provider status is unavailable", async () => {
+    let emitStatus: ((event: StatusEventView) => void) | null = null;
+    const mutate = vi.fn().mockResolvedValue({state: "accepted"});
+    const client: AdminClient = {
+      ...unavailableAdminClient(), mutate,
+      subscribeStatusEvents: vi.fn((onEvent) => {emitStatus = onEvent; return () => {}; }),
+    };
+    render(<App adminClient={client} initialCapabilities={writeCapabilities(["/api/v1/budget"])}
+      initialManagementViews={{budget: ownerBudgetView()}} />);
+    fireEvent.click(screen.getByRole("link", {name: "AI & budget"}));
+    expect(screen.getByRole("button", {name: "Save"})).toBeDisabled();
+    await within(screen.getByRole("region", {name: "Provider status"})).findByText("Owner API unavailable");
+    act(() => emitStatus?.({event_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b",
+      kind: "overview_changed", occurred_at: "2026-08-27T09:00:00Z", profile_class: null,
+      profile_id: null, sequence: 1, summary: "Authority fresh"}));
+    fireEvent.change(screen.getByLabelText("Hard limit"), {target: {value: "120"}});
+    fireEvent.click(screen.getByRole("button", {name: "Save"}));
+    await waitFor(() => expect(mutate).toHaveBeenCalledWith({method: "PATCH", path: "/api/v1/budget",
+      payload: {hard_limit_micros_sgd: 120_000_000}}, expect.any(Function)));
+  });
+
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
-        initialManagementViews={{
-          budget: {
-            generated_at: "2026-08-27T09:00:00Z",
-            hard_limit_micros_sgd: 100_000_000,
-            month_key: "2026-08",
-            pricing_state: "current",
-            projected_micros_sgd: 48_000_000,
-            provider_review_state: "current",
-            reserved_micros_sgd: 5_000_000,
-            soft_limit_micros_sgd: 100_000_000,
-            spent_micros_sgd: 30_000_000,
-            state: "ok",
-            timezone: "Asia/Singapore",
-            updated_at: "2026-08-27T09:01:00Z",
-          },
-          providers: {
-            providers: [
-              {
-                availability: "enabled",
-                enabled: true,
-                hard_limit: {
-                  currency: "USD",
-                  enforcement_status: "enforcing",
-                  interval: "provider_month",
-                  project_identity_state: "bound",
-                  runtime_admin_key_present: false,
-                  runtime_credential_kind: "project_service_account",
-                  threshold_micros_usd: 20_000_000,
-                },
-                pricing: {
-                  effective_at: "2026-08-27T00:00:00Z",
-                  expires_at: "2026-09-26T00:00:00Z",
-                  fx_source_sha256: null,
-                  fx_version: "sgd-usd-2026-08-27",
-                  price_source_sha256: null,
-                  pricing_version: "qwen-plus-2026-08-27",
-                  state: "current",
-                },
-                provider: "qwen",
-                review: {
-                  accepted: false,
-                  dashboard_sha256: null,
-                  expires_at: "2026-09-26T00:00:00Z",
-                  reviewed_at: "2026-08-27T00:00:00Z",
-                  source_sha256: null,
-                  state: "stale",
-                },
-                routes: [],
-                updated_at: "2026-08-27T09:00:00Z",
-              },
-            ],
-          },
-        }}
+        initialManagementViews={{budget: ownerBudgetView(), providers: ownerProviderView(true)}}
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
 
-    fireEvent.click(screen.getByRole("button", {name: "Review provider"}));
+    fireEvent.click(within(screen.getByRole("article", {name: "qwen"})).getByRole("button", {name: "Review provider"}));
     await waitFor(() => expect(screen.getByRole("button", {name: "Disable provider"})).toBeEnabled());
     fireEvent.click(screen.getByRole("button", {name: "Disable provider"}));
 
     await waitFor(() => {
       expect(mutate).toHaveBeenCalledWith(
         {
           method: "POST",
           path: "/api/v1/providers/{provider}/review",
           pathParams: {provider: "qwen"},
           payload: {
@@ -2631,21 +2748,23 @@ describe("App", () => {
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
-        expect(screen.getByText("Owner API unavailable")).toBeVisible();
+        for (const message of screen.getAllByText("Owner API unavailable")) {
+          expect(message).toBeVisible();
+        }
       });
     }
 
     for (const forbidden of [
       "Adult subject A",
       "Child subject A",
       "memory-proposal-2026-08-27-a",
       "backup-2026-08-27",
       "Private body sentinel",
       "eligible-generation-p1-r0",

## apps/admin/src/provider-budget-cards.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/admin/src/provider-budget-cards.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/provider-budget-cards.tsx
index e69de29..66e9636 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/admin/src/provider-budget-cards.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/provider-budget-cards.tsx
@@ -0,0 +1,172 @@
+import type {ReactNode} from "react";
+
+import type {ManagementViews} from "./api/owner-console-client";
+import {
+  formatSgdMicrosForLocale,
+  formatSgdMicrosExactForLocale,
+  formatTimestampForLocale,
+  type Locale,
+  type MessageKey,
+} from "./i18n";
+
+type Budget = ManagementViews["budget"];
+type Providers = ManagementViews["providers"];
+type Provider = Providers["providers"][number];
+type Route = Provider["routes"][number];
+type Translate = (key: MessageKey) => string;
+type Display = {locale: Locale; t: Translate};
+type EvidenceState = NonNullable<Provider["review"]>["state"] |
+  Route["pricing"]["state"] | Route["activation"]["state"];
+
+const evidenceMessages = {
+  current: "evidence.current",
+  missing: "evidence.missing",
+  stale: "evidence.stale",
+  not_yet_valid: "evidence.not_yet_valid",
+  invalid: "evidence.invalid",
+  unavailable: "evidence.unavailable",
+  drifted: "evidence.drifted",
+  not_covered: "evidence.not_covered",
+  ambiguous: "evidence.ambiguous",
+  not_required: "evidence.not_required",
+} as const satisfies Record<EvidenceState, MessageKey>;
+
+function Field({label, children}: {label: string; children: ReactNode}) {
+  return <div><dt>{label}</dt><dd>{children}</dd></div>;
+}
+
+function observed(value: string | null, {locale, t}: Display): string {
+  return value === null ? t("evidence.unknown") : formatTimestampForLocale(locale, value);
+}
+
+export function BudgetStatusCard({budget, locale, t, children}: Display & {
+  budget: Budget;
+  children?: ReactNode;
+}) {
+  const amount = (value: number | null) => value === null
+    ? t("evidence.unknown") : formatSgdMicrosForLocale(locale, value);
+  return (
+    <article className="management-card">
+      <p className={`state-pill ${budget.state}`}>{t(`budgetState.${budget.state}`)}</p>
+      <dl className="detail-grid">
+        <Field label={t("common.month")}><span>{budget.month_key}</span> ({budget.timezone})</Field>
+        <Field label={t("budget.spent")}>{amount(budget.spent_micros_sgd)}</Field>
+        <Field label={t("budget.reserved")}>{amount(budget.reserved_micros_sgd)}</Field>
+        <Field label={t("budget.committed")}>{amount(budget.projected_micros_sgd)}</Field>
+        <Field label={t("budget.softLimit")}>{amount(budget.soft_limit_micros_sgd)}</Field>
+        <Field label={t("budget.hardLimit")}>{amount(budget.hard_limit_micros_sgd)}</Field>
+        <Field label={t("budget.accounting")}>{t(`accounting.${budget.accounting_state}`)}</Field>
+        <Field label={t("common.review")}>{t(evidenceMessages[budget.provider_review_state])}</Field>
+        <Field label={t("common.pricing")}>{t(evidenceMessages[budget.pricing_state])}</Field>
+        <Field label={t("budget.freeze")}>{t(`freeze.${budget.freeze.state}`)}</Field>
+        {budget.freeze.reason_code !== null && (
+          <Field label={t("budget.freezeReason")}>{t(`freezeReason.${budget.freeze.reason_code}`)}</Field>
+        )}
+        {budget.freeze.recorded_at !== null && (
+          <Field label={t("budget.freezeTime")}>{observed(budget.freeze.recorded_at, {locale, t})}</Field>
+        )}
+        <Field label={t("evidence.observed")}>{observed(budget.generated_at, {locale, t})}</Field>
+      </dl>
+      <p>{t("evidence.lastChangeUnknown")}</p>
+      <p>{t("budget.recordedOnly")}</p>
+      {budget.accounting_state === "unknown" && <p role="note">{t("budget.unknownLiability")}</p>}
+      {children}
+    </article>
+  );
+}
+
+function PriceEvidence({pricing, locale, t}: Display & {pricing: Route["pricing"]}) {
+  return (
+    <dl className="detail-grid">
+      <Field label={t("common.pricing")}>{t(evidenceMessages[pricing.state])}</Field>
+      <Field label={t("search.pricingVersion")}>{pricing.pricing_version ?? t("evidence.unknown")}</Field>
+      <Field label={t("evidence.effective")}>{observed(pricing.effective_at, {locale, t})}</Field>
+      <Field label={t("common.expires")}>{observed(pricing.expires_at, {locale, t})}</Field>
+      <Field label={t("evidence.sourceHash")}><code>{pricing.source_sha256 ?? t("evidence.unknown")}</code></Field>
+    </dl>
+  );
+}
+
+function ProviderEvidence({provider, locale, t, actions}: Display & {
+  provider: Provider;
+  actions: ReactNode;
+}) {
+  const review = provider.review;
+  return (
+    <article aria-label={provider.provider} className="management-card">
+      <div className="card-head">
+        <h4>{provider.provider}</h4>
+        <span className={`state-pill ${provider.availability}`}>{t(`providerState.${provider.availability}`)}</span>
+      </div>
+      <dl className="detail-grid">
+        <Field label={t("providers.configuration")}>
+          {provider.configuration_enabled === null ? t("providers.noToggle")
+            : t(provider.configuration_enabled ? "common.yes" : "common.no")}
+        </Field>
+        <Field label={t("common.review")}>{review === null ? t("common.notApplicable") : t(evidenceMessages[review.state])}</Field>
+        {review !== null && <>
+          <Field label={t("evidence.reviewed")}>{observed(review.reviewed_at, {locale, t})}</Field>
+          <Field label={t("common.expires")}>{observed(review.expires_at, {locale, t})}</Field>
+          <Field label={t("evidence.sourceHash")}><code>{review.source_sha256 ?? t("evidence.unknown")}</code></Field>
+          <Field label={t("providers.dashboardHash")}><code>{review.dashboard_sha256 ?? t("evidence.unknown")}</code></Field>
+          <Field label={t("providers.reviewLimit")}>
+            {review.hard_limit_micros_usd === null ? t("evidence.unknown") : new Intl.NumberFormat(
+              locale === "hi" ? "hi-IN" : "en-SG", {maximumFractionDigits: 6},
+            ).format(review.hard_limit_micros_usd / 1_000_000)}
+          </Field>
+        </>}
+      </dl>
+      <p>{t("evidence.lastChangeUnknown")}</p>
+      {provider.routes.length === 0 && <p>{t("providers.noRoutes")}</p>}
+      {provider.routes.map((route) => (
+        <section aria-label={route.model} key={route.purpose}>
+          <h5>{route.model}</h5>
+          <p>{t(route.purpose === "cloud_stt" ? "consents.purpose.cloudSpeechRecognition"
+            : route.purpose === "cloud_tts" ? "consents.purpose.cloudSpeechOutput"
+              : "consents.purpose.cloudReasoning")}</p>
+          <p className={`state-pill ${route.availability}`}>{t(`providerState.${route.availability}`)}</p>
+          <dl className="detail-grid">
+            <Field label={t("common.review")}>{t(evidenceMessages[route.review_state])}</Field>
+            <Field label={t("providers.activation")}>{t(evidenceMessages[route.activation.state])}</Field>
+            {route.activation.state === "current" && <>
+              <Field label={t("evidence.issued")}>{observed(route.activation.issued_at, {locale, t})}</Field>
+              <Field label={t("common.expires")}>{observed(route.activation.expires_at, {locale, t})}</Field>
+            </>}
+          </dl>
+          <PriceEvidence pricing={route.pricing} locale={locale} t={t} />
+        </section>
+      ))}
+      {actions}
+    </article>
+  );
+}
+
+export function ProviderStatusCards({providers, locale, t, renderActions}: Display & {
+  providers: Providers;
+  renderActions: (provider: Provider) => ReactNode;
+}) {
+  const fx = providers.fx;
+  return (
+    <div className="management-stack">
+      <p>{t("providers.disclaimer")}</p>
+      <dl className="detail-grid">
+        <Field label={t("evidence.observed")}>{observed(providers.generated_at, {locale, t})}</Field>
+        <Field label={t("providers.identityObserved")}>{observed(providers.runtime_identity_observed_at, {locale, t})}</Field>
+      </dl>
+      <article aria-label={t("providers.fx")} className="management-card">
+        <h4>{t("providers.fx")}</h4>
+        <dl className="detail-grid">
+          <Field label={t("common.state")}>{t(evidenceMessages[fx.state])}</Field>
+          <Field label={t("providers.fxVersion")}>{fx.fx_version ?? t("evidence.unknown")}</Field>
+          <Field label={t("providers.fxRate")}>{fx.micros_sgd_per_usd === null ? t("evidence.unknown")
+            : formatSgdMicrosExactForLocale(locale, fx.micros_sgd_per_usd)}</Field>
+          <Field label={t("evidence.effective")}>{observed(fx.effective_at, {locale, t})}</Field>
+          <Field label={t("common.expires")}>{observed(fx.expires_at, {locale, t})}</Field>
+          <Field label={t("evidence.sourceHash")}><code>{fx.source_sha256 ?? t("evidence.unknown")}</code></Field>
+        </dl>
+      </article>
+      {providers.providers.map((provider) => <ProviderEvidence key={provider.provider}
+        provider={provider} locale={locale} t={t} actions={renderActions(provider)} />)}
+    </div>
+  );
+}

## apps/admin/src/i18n.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/admin/src/i18n.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.ts
index c8b6579..da60893 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/admin/src/i18n.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.ts
@@ -46,20 +46,85 @@ const englishMessages = {
   "backups.kicker": "Lifecycle",
   "backups.next": "Next",
   "backups.pageLoadFailed":
     "Could not load this backup page. The current page is still shown.",
   "backups.pagination": "Backup pages",
   "backups.retry": "Retry",
   "backups.typeLabel": "Type {label}",
   "brand.beta": "Local beta",
   "brand.mark": "T",
   "brand.ownerConsole": "Tuntun owner console",
+  "budget.heading": "Monthly budget",
+  "budget.spent": "Recorded settled charges",
+  "budget.reserved": "Outstanding reservations",
+  "budget.committed": "Recorded total commitments",
+  "budget.softLimit": "Soft limit",
+  "budget.hardLimit": "Hard limit (SGD)",
+  "budget.accounting": "Accounting status",
+  "budget.recordedOnly": "Recorded commitments are not a final provider invoice.",
+  "budget.unknownLiability": "Total liability may be higher than the recorded amounts.",
+  "budgetState.ok": "Within recorded limits",
+  "budgetState.soft_warning": "Soft limit exceeded",
+  "budgetState.hard_stopped": "Cloud spending stopped",
+  "budgetState.unavailable": "Spending readiness unavailable",
+  "accounting.recorded": "Recorded amounts available",
+  "accounting.unknown": "Total liability is unknown",
+  "accounting.unavailable": "Recorded amounts unavailable",
+  "budget.freeze": "Spending stop record",
+  "budget.freezeReason": "Recorded stop reason",
+  "budget.freezeTime": "Stop recorded at",
+  "freeze.none": "No stop record",
+  "freeze.present": "Stop record present",
+  "freeze.invalid": "Invalid stop record — spending remains stopped",
+  "freeze.unavailable": "Stop record unavailable",
+  "freezeReason.provider_usage_partial_unknown_overage": "Provider usage is partial; overage is unknown",
+  "freezeReason.provider_usage_missing_unknown_overage": "Provider usage is missing; overage is unknown",
+  "freezeReason.provider_usage_out_of_range_unknown_overage": "Provider usage is outside valid bounds; overage is unknown",
+  "freezeReason.budget_total_missing_unknown_overage": "Budget total is missing; overage is unknown",
+  "freezeReason.budget_total_invalid_unknown_overage": "Budget total is invalid; overage is unknown",
+  "freezeReason.hard_cap_actual_exceeded": "Recorded actual charges exceeded the recorded hard limit",
+  "freezeReason.estimate_overrun": "Actual charges exceeded the estimate",
+  "freezeReason.privacy_shield": "Privacy Shield stopped spending",
+  "freezeReason.deployment_lifecycle": "Deployment lifecycle stopped spending",
+  "providers.heading": "Provider status",
+  "providers.disclaimer": "These are stored administrative evidence observations, not live provider-health checks or permission to make a request.",
+  "providers.configuration": "Configuration enabled",
+  "providers.noToggle": "No configuration toggle",
+  "providers.noRoutes": "No conversation routes configured",
+  "providers.identityObserved": "Runtime identity observed at",
+  "providers.activation": "Speech activation evidence",
+  "providers.fx": "Currency conversion evidence",
+  "providers.fxVersion": "FX version",
+  "providers.fxRate": "SGD per USD",
+  "providers.dashboardHash": "Dashboard evidence hash",
+  "providers.reviewLimit": "Reviewed hard limit (USD)",
+  "providerState.ready": "Stored evidence ready",
+  "providerState.blocked": "Evidence requirements not met",
+  "providerState.disabled": "Disabled by configuration",
+  "providerState.unavailable": "Readiness unavailable",
+  "evidence.current": "Evidence current",
+  "evidence.missing": "Evidence missing",
+  "evidence.stale": "Evidence expired",
+  "evidence.not_yet_valid": "Evidence not yet valid",
+  "evidence.invalid": "Evidence invalid",
+  "evidence.unavailable": "Evidence could not be verified",
+  "evidence.drifted": "Runtime identity has changed",
+  "evidence.not_covered": "Route not covered by review",
+  "evidence.ambiguous": "Pricing evidence is ambiguous",
+  "evidence.not_required": "Not required",
+  "evidence.observed": "Observed at",
+  "evidence.lastChangeUnknown": "Last change time is not available.",
+  "evidence.unknown": "Unknown",
+  "evidence.effective": "Effective at",
+  "evidence.issued": "Issued at",
+  "evidence.reviewed": "Reviewed at",
+  "evidence.sourceHash": "Source evidence hash",
   "common.available": "available",
   "common.catalog": "Catalog",
   "common.chunks": "Chunks",
   "common.consent": "Consent",
   "common.created": "Created",
   "common.doesNotExpire": "Does not expire",
   "common.enabled": "Enabled",
   "common.expires": "Expires",
   "common.hash": "Hash",
   "common.loadingOwnerApi": "Loading owner API",
@@ -391,20 +456,85 @@ const englishMessages = {
   "system.localHost": "Local service host",
   "system.notEvidence": "Expected deployment shape - not runtime evidence.",
   "system.routerBoundary": "Router boundary",
   "system.runtimeEvidence": "Values below are confirmed by Core.",
   "system.storage": "Storage",
 } as const;
 
 export type MessageKey = keyof typeof englishMessages;
 
 const hindiMessages: Record<MessageKey, string> = {
+  "budget.heading": "मासिक बजट",
+  "budget.spent": "दर्ज निपटाए गए शुल्क",
+  "budget.reserved": "बाकी आरक्षित राशि",
+  "budget.committed": "दर्ज कुल प्रतिबद्ध राशि",
+  "budget.softLimit": "चेतावनी सीमा",
+  "budget.hardLimit": "अधिकतम सीमा (SGD)",
+  "budget.accounting": "लेखा स्थिति",
+  "budget.recordedOnly": "दर्ज प्रतिबद्ध राशि प्रदाता का अंतिम बिल नहीं है।",
+  "budget.unknownLiability": "कुल देय राशि दर्ज राशि से अधिक हो सकती है।",
+  "budgetState.ok": "दर्ज सीमाओं के भीतर",
+  "budgetState.soft_warning": "चेतावनी सीमा पार हो गई है",
+  "budgetState.hard_stopped": "क्लाउड खर्च बंद है",
+  "budgetState.unavailable": "खर्च की तैयारी की स्थिति उपलब्ध नहीं है",
+  "accounting.recorded": "दर्ज राशि उपलब्ध है",
+  "accounting.unknown": "कुल देय राशि अज्ञात है",
+  "accounting.unavailable": "दर्ज राशि उपलब्ध नहीं है",
+  "budget.freeze": "खर्च रोकने का अभिलेख",
+  "budget.freezeReason": "दर्ज रोक का कारण",
+  "budget.freezeTime": "रोक दर्ज होने का समय",
+  "freeze.none": "रोक का कोई अभिलेख नहीं",
+  "freeze.present": "रोक का अभिलेख मौजूद है",
+  "freeze.invalid": "रोक का अभिलेख अमान्य है — खर्च बंद रहेगा",
+  "freeze.unavailable": "रोक का अभिलेख उपलब्ध नहीं है",
+  "freezeReason.provider_usage_partial_unknown_overage": "प्रदाता उपयोग अधूरा है; अतिरिक्त खर्च अज्ञात है",
+  "freezeReason.provider_usage_missing_unknown_overage": "प्रदाता उपयोग उपलब्ध नहीं है; अतिरिक्त खर्च अज्ञात है",
+  "freezeReason.provider_usage_out_of_range_unknown_overage": "प्रदाता उपयोग मान्य सीमा से बाहर है; अतिरिक्त खर्च अज्ञात है",
+  "freezeReason.budget_total_missing_unknown_overage": "बजट का कुल योग उपलब्ध नहीं है; अतिरिक्त खर्च अज्ञात है",
+  "freezeReason.budget_total_invalid_unknown_overage": "बजट का कुल योग अमान्य है; अतिरिक्त खर्च अज्ञात है",
+  "freezeReason.hard_cap_actual_exceeded": "दर्ज वास्तविक शुल्क ने दर्ज अधिकतम सीमा पार कर दी",
+  "freezeReason.estimate_overrun": "वास्तविक शुल्क अनुमान से अधिक है",
+  "freezeReason.privacy_shield": "Privacy Shield ने खर्च रोका",
+  "freezeReason.deployment_lifecycle": "परिनियोजन जीवनचक्र ने खर्च रोका",
+  "providers.heading": "प्रदाता स्थिति",
+  "providers.disclaimer": "ये संग्रहीत प्रशासनिक प्रमाण के अवलोकन हैं, प्रदाता की वर्तमान सेवा-जाँच या अनुरोध करने की अनुमति नहीं।",
+  "providers.configuration": "विन्यास में चालू",
+  "providers.noToggle": "विन्यास चालू या बंद करने का नियंत्रण नहीं",
+  "providers.noRoutes": "बातचीत का कोई मार्ग विन्यस्त नहीं है",
+  "providers.identityObserved": "रनटाइम पहचान के अवलोकन का समय",
+  "providers.activation": "वाणी सक्रियण प्रमाण",
+  "providers.fx": "मुद्रा रूपांतरण प्रमाण",
+  "providers.fxVersion": "विनिमय दर संस्करण",
+  "providers.fxRate": "प्रति USD की SGD राशि",
+  "providers.dashboardHash": "प्रदाता डैशबोर्ड प्रमाण हैश",
+  "providers.reviewLimit": "समीक्षित अधिकतम सीमा (USD)",
+  "providerState.ready": "संग्रहीत प्रमाण तैयार है",
+  "providerState.blocked": "प्रमाण की आवश्यकताएँ पूरी नहीं हैं",
+  "providerState.disabled": "विन्यास द्वारा बंद",
+  "providerState.unavailable": "तैयारी की स्थिति उपलब्ध नहीं है",
+  "evidence.current": "प्रमाण वर्तमान है",
+  "evidence.missing": "प्रमाण उपलब्ध नहीं है",
+  "evidence.stale": "प्रमाण की अवधि समाप्त हो गई है",
+  "evidence.not_yet_valid": "प्रमाण अभी मान्य नहीं है",
+  "evidence.invalid": "प्रमाण अमान्य है",
+  "evidence.unavailable": "प्रमाण सत्यापित नहीं किया जा सका",
+  "evidence.drifted": "रनटाइम पहचान बदल गई है",
+  "evidence.not_covered": "मार्ग समीक्षा में शामिल नहीं है",
+  "evidence.ambiguous": "मूल्य प्रमाण अस्पष्ट है",
+  "evidence.not_required": "आवश्यक नहीं",
+  "evidence.observed": "अवलोकन का समय",
+  "evidence.lastChangeUnknown": "अंतिम बदलाव का समय उपलब्ध नहीं है।",
+  "evidence.unknown": "अज्ञात",
+  "evidence.effective": "प्रभावी होने का समय",
+  "evidence.issued": "जारी होने का समय",
+  "evidence.reviewed": "समीक्षा का समय",
+  "evidence.sourceHash": "स्रोत प्रमाण हैश",
   "action.approve": "अनुमोदित करें",
   "action.approveRequest": "अनुमोदन अनुरोध",
   "action.cancel": "रद्द करें",
   "action.close": "बंद करें",
   "action.createBackup": "बैकअप बनाएं",
   "action.deactivateShield": "शील्ड निष्क्रिय करें",
   "action.delete": "मिटाएं",
   "action.disableProvider": "प्रदाता बंद करें",
   "action.enableProvider": "प्रदाता चालू करें",
   "action.enableLanHttps": "LAN HTTPS चालू करें",

## apps/admin/src/i18n.test.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/admin/src/i18n.test.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.test.ts
index d0b6e17..fb7e88f 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/admin/src/i18n.test.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.test.ts
@@ -170,20 +170,40 @@ describe("admin i18n catalog", () => {
       }
     }
     expect(messages.en["consents.unavailable"]).not.toBe(
       messages.en["consents.state.missing"],
     );
     expect(messages.hi["consents.unavailable"]).not.toBe(
       messages.hi["consents.state.missing"],
     );
   });
 
+  it("localizes every budget and provider evidence state and stop reason", () => {
+    const keys = [
+      ...["current", "missing", "stale", "not_yet_valid", "invalid", "unavailable",
+        "drifted", "not_covered", "ambiguous", "not_required"].map((state) => `evidence.${state}`),
+      ...["ready", "blocked", "disabled", "unavailable"].map((state) => `providerState.${state}`),
+      ...["ok", "soft_warning", "hard_stopped", "unavailable"].map((state) => `budgetState.${state}`),
+      ...["recorded", "unknown", "unavailable"].map((state) => `accounting.${state}`),
+      ...["none", "present", "invalid", "unavailable"].map((state) => `freeze.${state}`),
+      ...["provider_usage_partial_unknown_overage", "provider_usage_missing_unknown_overage",
+        "provider_usage_out_of_range_unknown_overage", "budget_total_missing_unknown_overage",
+        "budget_total_invalid_unknown_overage", "hard_cap_actual_exceeded", "estimate_overrun",
+        "privacy_shield", "deployment_lifecycle"].map((reason) => `freezeReason.${reason}`),
+    ];
+    for (const key of keys) {
+      expect(Reflect.get(messages.en, key), key).toBeTruthy();
+      expect(Reflect.get(messages.hi, key), key).toMatch(/[\u0900-\u097f]/u);
+      expect(Reflect.get(messages.hi, key), key).not.toBe(Reflect.get(messages.en, key));
+    }
+  });
+
   it("uses Intl for locale-aware timestamps and Singapore-dollar values", () => {
     expect(formatTimestampForLocale("en", "2026-08-27T09:00:00Z")).toContain(
       "Aug",
     );
     expect(formatTimestampForLocale("hi", "2026-08-27T09:00:00Z")).toContain(
       "2026",
     );
     expect(formatSgdMicrosForLocale("en", 150_000_000)).toBe("SGD 150.00");
     expect(formatSgdMicrosForLocale("hi", 150_000_000)).toContain("150.00");
     expect(formatSgdMicrosExactForLocale("en", 2_000)).toBe("SGD 0.002000");

## tests/unit/admin/provider-budget-fixtures.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/unit/admin/provider-budget-fixtures.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/admin/provider-budget-fixtures.ts
index e69de29..e619d5a 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/unit/admin/provider-budget-fixtures.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/admin/provider-budget-fixtures.ts
@@ -0,0 +1,114 @@
+import type {ManagementViews} from "../../../apps/admin/src/api/owner-console-client";
+
+export function staleBudgetView(): ManagementViews["budget"] {
+  return ownerBudgetView({
+    spent_micros_sgd: 80_000_000, reserved_micros_sgd: 5_000_000,
+    projected_micros_sgd: 85_000_000, pricing_state: "stale",
+    provider_review_state: "stale", state: "unavailable",
+  });
+}
+
+export function staleProviderListView(): ManagementViews["providers"] {
+  const data = ownerProviderView();
+  const expired = "2026-08-27T08:00:00Z";
+  data.providers = data.providers.map((provider) => provider.provider === "qwen" ? provider : {
+    ...provider, availability: "blocked",
+    review: provider.review === null ? null : {...provider.review, state: "stale", expires_at: expired},
+    routes: provider.routes.map((route) => ({
+      ...route, availability: "blocked", review_state: "stale",
+      pricing: {...route.pricing, state: "stale", expires_at: expired},
+      activation: route.purpose === "cloud_reasoning" ? route.activation
+        : {state: "missing", issued_at: null, expires_at: null},
+    })),
+  });
+  return data;
+}
+
+export function ownerBudgetView(
+  overrides: Partial<ManagementViews["budget"]> = {},
+): ManagementViews["budget"] {
+  return {
+    generated_at: "2026-08-27T09:00:00Z",
+    month_key: "2026-08",
+    timezone: "Asia/Singapore",
+    soft_limit_micros_sgd: 100_000_000,
+    hard_limit_micros_sgd: 150_000_000,
+    spent_micros_sgd: 30_000_000,
+    reserved_micros_sgd: 5_000_000,
+    projected_micros_sgd: 35_000_000,
+    accounting_state: "recorded",
+    freeze: {state: "none", reason_code: null, recorded_at: null},
+    state: "ok",
+    provider_review_state: "current",
+    pricing_state: "current",
+    updated_at: null,
+    ...overrides,
+  };
+}
+
+export function ownerProviderView(qwenEnabled = false): ManagementViews["providers"] {
+  const routes = [
+    ["cloud_stt", "stt", "gpt-transcribe"],
+    ["cloud_reasoning", "llm", "gpt-5.6-sol"],
+    ["cloud_tts", "tts", "tts-1"],
+  ] as const;
+  return {
+    generated_at: "2026-08-27T09:00:00Z",
+    runtime_identity_observed_at: "2026-08-27T09:00:00Z",
+    fx: {
+      state: "current",
+      fx_version: "fx-2026-08",
+      effective_at: "2026-08-27T00:00:00Z",
+      expires_at: "2026-09-26T00:00:00Z",
+      source_sha256: "f".repeat(64),
+      micros_sgd_per_usd: 1_350_000,
+    },
+    providers: [
+      {
+        provider: "openai",
+        configuration_enabled: null,
+        toggle_supported: false,
+        availability: "ready",
+        review: {
+          state: "current",
+          reviewed_at: "2026-08-27T00:00:00Z",
+          expires_at: "2026-09-26T00:00:00Z",
+          source_sha256: "d".repeat(64),
+          dashboard_sha256: "e".repeat(64),
+          hard_limit_micros_usd: 100_000_000,
+        },
+        routes: routes.map(([purpose, category, model], index) => ({
+          purpose,
+          category,
+          model,
+          availability: "ready" as const,
+          review_state: "current" as const,
+          pricing: {
+            state: "current" as const,
+            pricing_version: `route-price-${index + 1}`,
+            effective_at: "2026-08-27T00:00:00Z",
+            expires_at: "2026-09-26T00:00:00Z",
+            source_sha256: String(index + 1).repeat(64),
+          },
+          activation: purpose === "cloud_reasoning"
+            ? {state: "not_required" as const, issued_at: null, expires_at: null}
+            : {
+                state: "current" as const,
+                issued_at: "2026-08-27T08:59:00Z",
+                expires_at: "2026-08-27T09:04:00Z",
+              },
+        })),
+        updated_at: null,
+      },
+      {
+        provider: "qwen",
+        configuration_enabled: qwenEnabled,
+        toggle_supported: true,
+        availability: qwenEnabled ? "unavailable" : "disabled",
+        review: null,
+        routes: [],
+        updated_at: null,
+      },
+    ],
+  };
+}

## tests/e2e/providers-budget.spec.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/e2e/providers-budget.spec.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/providers-budget.spec.ts
index ed3613a..98cb135 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/e2e/providers-budget.spec.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/providers-budget.spec.ts
@@ -1,83 +1,22 @@
 import {expect, test} from "@playwright/test";
 
-import type {ManagementViews} from "../../apps/admin/src/app";
+import {ownerBudgetView, ownerProviderView} from "../unit/admin/provider-budget-fixtures";
 import {
   freshDpopNonceHeaders,
   loginWithMockPasskey,
   mockAdminGet,
 } from "./admin-api-fixtures";
 
-type BudgetView = ManagementViews["budget"];
-type ProviderListView = ManagementViews["providers"];
-
 test("hard-cap and Qwen changes require bound passkey", async ({page}) => {
-  await mockAdminGet(page, "/api/v1/budget", {
-    generated_at: "2026-08-27T09:00:00Z",
-    hard_limit_micros_sgd: 100_000_000,
-    month_key: "2026-08",
-    pricing_state: "current",
-    projected_micros_sgd: 48_000_000,
-    provider_review_state: "current",
-    reserved_micros_sgd: 5_000_000,
-    soft_limit_micros_sgd: 100_000_000,
-    spent_micros_sgd: 30_000_000,
-    state: "ok",
-    timezone: "Asia/Singapore",
-    updated_at: "2026-08-27T09:01:00Z",
-  } satisfies BudgetView);
-  await mockAdminGet(page, "/api/v1/providers", {
-    providers: [
-      {
-        availability: "enabled",
-        enabled: true,
-        hard_limit: {
-          currency: "USD",
-          enforcement_status: "enforcing",
-          interval: "provider_month",
-          project_identity_state: "bound",
-          runtime_admin_key_present: false,
-          runtime_credential_kind: "project_service_account",
-          threshold_micros_usd: 20_000_000,
-        },
-        pricing: {
-          effective_at: "2026-08-27T00:00:00Z",
-          expires_at: "2026-09-26T00:00:00Z",
-          fx_source_sha256: null,
-          fx_version: "sgd-usd-2026-08-27",
-          price_source_sha256: null,
-          pricing_version: "qwen-plus-2026-08-27",
-          state: "current",
-        },
-        provider: "qwen",
-        review: {
-          accepted: true,
-          dashboard_sha256: null,
-          expires_at: "2026-09-26T00:00:00Z",
-          reviewed_at: "2026-08-27T00:00:00Z",
-          source_sha256: null,
-          state: "current",
-        },
-        routes: [
-          {
-            availability: "enabled",
-            category: "llm",
-            configured_model: "qwen-plus",
-            pricing_state: "current",
-            purpose: "cloud_reasoning",
-            review_state: "current",
-          },
-        ],
-        updated_at: "2026-08-27T09:00:00Z",
-      },
-    ],
-  } satisfies ProviderListView);
+  await mockAdminGet(page, "/api/v1/budget", ownerBudgetView({hard_limit_micros_sgd: 100_000_000}));
+  await mockAdminGet(page, "/api/v1/providers", ownerProviderView(true));
   await page.route("**/api/v1/budget", async (route) => {
     if (route.request().method() !== "PATCH") {
       await route.fallback();
       return;
     }
     const idempotencyKey = route.request().headers()["idempotency-key"] ?? "";
     await route.fulfill({
       body: JSON.stringify({
         code: "step_up_required",
         display_text: "Change AI hard limit to S$150.00",

## tests/e2e/admin-a11y-localization.spec.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/e2e/admin-a11y-localization.spec.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/admin-a11y-localization.spec.ts
index 7c198d7..c50b3b5 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/e2e/admin-a11y-localization.spec.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/admin-a11y-localization.spec.ts
@@ -1,14 +1,15 @@
 import AxeBuilder from "@axe-core/playwright";
 import {expect, test, type Page} from "@playwright/test";
 
 import type {ManagementViews} from "../../apps/admin/src/app";
+import {staleBudgetView, staleProviderListView} from "../unit/admin/provider-budget-fixtures";
 import type {OwnerSearchView} from "../../apps/admin/src/api/owner-console-client";
 import {
   completePrivacyEffects,
   defaultOwnerCapabilities,
   installMockPasskeyLogin,
   mockAdminGet,
   mockAdminGetFailure,
 } from "./admin-api-fixtures";
 
 const labels = {
@@ -273,21 +274,21 @@ test("captures reference route states without private data", async ({page}) => {
 
   await page.goto("/#/backups");
   await expect(page.getByText("No backups returned by Core.")).toBeVisible();
   referenceStates.push(await captureReferenceState(page, "empty"));
 
   await page.goto("/#/people-identity");
   await expect(page.getByText("Owner API unavailable")).toBeVisible();
   referenceStates.push(await captureReferenceState(page, "error"));
 
   await page.goto("/#/ai-budget");
-  await expect(page.getByText("stale").first()).toBeVisible();
+  await expect(page.getByText("Evidence expired").first()).toBeVisible();
   referenceStates.push(await captureReferenceState(page, "stale"));
 
   await page.goto("/#/privacy-access");
   await expect(page.getByText("Shared display projection")).toBeVisible();
   await expect(page.getByText("unverified")).toBeVisible();
   referenceStates.push(await captureReferenceState(page, "degraded"));
 
   await page.goto("/#/privacy");
   await expect(
     page.getByRole("heading", {exact: true, name: "Privacy Shield active"}),
@@ -314,76 +315,20 @@ type ReferenceState = {
   disabledButtons: string[];
   hash: string;
   id: string;
   mainHeading: string;
   routeLinkText: string;
   searchBoundaryText?: string;
   searchResultText: string;
   workspaceText: string;
 };
 
-function staleBudgetView(): ManagementViews["budget"] {
-  return {
-    generated_at: "2026-08-27T09:00:00Z",
-    hard_limit_micros_sgd: 100_000_000,
-    month_key: "2026-08",
-    pricing_state: "stale",
-    projected_micros_sgd: 89_000_000,
-    provider_review_state: "stale",
-    reserved_micros_sgd: 5_000_000,
-    soft_limit_micros_sgd: 100_000_000,
-    spent_micros_sgd: 80_000_000,
-    state: "soft_warning",
-    timezone: "Asia/Singapore",
-    updated_at: "2026-08-27T09:01:00Z",
-  };
-}
-
-function staleProviderListView(): ManagementViews["providers"] {
-  return {
-    providers: [
-      {
-        availability: "review_required",
-        enabled: false,
-        hard_limit: {
-          currency: "USD",
-          enforcement_status: "enforcing",
-          interval: "provider_month",
-          project_identity_state: "bound",
-          runtime_admin_key_present: false,
-          runtime_credential_kind: "project_service_account",
-          threshold_micros_usd: 20_000_000,
-        },
-        pricing: {
-          effective_at: "2026-08-27T00:00:00Z",
-          expires_at: "2026-09-26T00:00:00Z",
-          fx_source_sha256: null,
-          fx_version: "sgd-usd-2026-08-27",
-          price_source_sha256: null,
-          pricing_version: "qwen-plus-2026-08-27",
-          state: "stale",
-        },
-        provider: "qwen",
-        review: {
-          accepted: false,
-          dashboard_sha256: null,
-          expires_at: "2026-09-26T00:00:00Z",
-          reviewed_at: "2026-08-27T00:00:00Z",
-          source_sha256: null,
-          state: "stale",
-        },
-        routes: [],
-        updated_at: "2026-08-27T09:00:00Z",
-      },
-    ],
-  };
-}
 
 function degradedPrivacyView(): ManagementViews["privacy"] {
   return {
     edge_acknowledged: true,
     local_authority_closed: true,
     missing_acknowledgements: ["outputs"],
     privacy_effects: completePrivacyEffects({
       shared_display_projection: {
         acknowledged_at: null,
         controller: "outputs",

## tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt
index e547b7a..73f0433 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt
@@ -28,28 +28,29 @@
     "mainHeading": "People & identity",
     "routeLinkText": "People & identity",
     "searchResultText": "",
     "workspaceText": "EnvironmentLocal betaRoutePeople & identitySessionactiveRoute originlocalhostAttention0ShieldPrivacy Shield not confirmedFeature manifest and freshnessSearch owner consoleHelp: Identity enrollment never opens a browser camera stream.Core evidence loadedMicrophoneNot verifiedSeenNo evidenceValidNot applicableNo microphone evidence loadedReachyNot verifiedSeenNo evidenceValidNot applicableNo robot evidence loadedCloudNot verifiedSeenNo evidenceValidNot applicableNo route evidence loadedPrivacy modeNot verifiedSeenNo evidenceValidNot applicableNo privacy receipt loadedTimerNot verifiedSeenNo evidenceValidNot applicableNo action evidence loadedSystem healthNot verifiedSeenNo evidenceValidNot applicableNo runtime evidence loadedIdentityPeople & identityOwner passkey plus physical Reachy presenceStart face enrollmentEnrollment disabled until owner authority is fresh.Owner API unavailable"
   },
   {
     "id": "stale",
     "disabledButtons": [
       "Enable provider",
       "Review provider",
+      "Review provider",
       "Save"
     ],
     "hash": "#/ai-budget",
     "mainHeading": "AI & budget",
     "routeLinkText": "AI & budget",
     "searchBoundaryText": "Web boundaryControlled searchHealthyCloud routeOnline allowedWeb modeControlled search8 sources / 1 passProvider reviewopenai-search-review-v1Review age60 secondsPricing versionopenai-search-pricing-v1Search toolweb-search-v1Reserved costSGD 0.002000Actual costSGD 0.001000CitationsValidatedReasonsearch_authorizedSeen27 Aug 2026, 9:00 amValid27 Aug 2026, 9:00 amQueries and page content stay ephemeral. store=false is not Zero Data Retention.Experimental research is not included in this build.",
     "searchResultText": "",
-    "workspaceText": "EnvironmentLocal betaRouteAI & budgetSessionactiveRoute originlocalhostAttention0ShieldPrivacy Shield not confirmedFeature manifest and freshnessSearch owner consoleHelp: AI budgets show only Core-priced provider posture.Core evidence loadedMicrophoneNot verifiedSeenNo evidenceValidNot applicableNo microphone evidence loadedReachyNot verifiedSeenNo evidenceValidNot applicableNo robot evidence loadedCloudNot verifiedSeenNo evidenceValidNot applicableNo route evidence loadedPrivacy modeNot verifiedSeenNo evidenceValidNot applicableNo privacy receipt loadedTimerNot verifiedSeenNo evidenceValidNot applicableNo action evidence loadedSystem healthNot verifiedSeenNo evidenceValidNot applicableNo runtime evidence loadedPricingAI & budgetHard limitSaveMonth2026-08SpentSGD 80.00ProjectedSGD 89.00Pricingstalereview_requiredqwenstaleEnablednoPricingstaleRoutes0Review providerEnable provider"
+    "workspaceText": "EnvironmentLocal betaRouteAI & budgetSessionactiveRoute originlocalhostAttention0ShieldPrivacy Shield not confirmedFeature manifest and freshnessSearch owner consoleHelp: AI budgets show only Core-priced provider posture.Core evidence loadedMicrophoneNot verifiedSeenNo evidenceValidNot applicableNo microphone evidence loadedReachyNot verifiedSeenNo evidenceValidNot applicableNo robot evidence loadedCloudNot verifiedSeenNo evidenceValidNot applicableNo route evidence loadedPrivacy modeNot verifiedSeenNo evidenceValidNot applicableNo privacy receipt loadedTimerNot verifiedSeenNo evidenceValidNot applicableNo action evidence loadedSystem healthNot verifiedSeenNo evidenceValidNot applicableNo runtime evidence loadedPricingAI & budgetMonthly budgetSpending readiness unavailableMonth2026-08 (Asia/Singapore)Recorded settled chargesSGD 80.00Outstanding reservationsSGD 5.00Recorded total commitme"
   },
   {
     "id": "degraded",
     "disabledButtons": [
       "Deactivate shield",
       "Enable LAN HTTPS"
     ],
     "hash": "#/privacy-access",
     "mainHeading": "Privacy & access",
     "routeLinkText": "Privacy & access",
