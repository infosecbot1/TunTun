# owner-consent-reader incremental review task-4-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/admin/src/profile-consents.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/profile-consents.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/profile-consents.tsx
index e69de29..c5acd29 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/profile-consents.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/profile-consents.tsx
@@ -0,0 +1,280 @@
+import {
+  useCallback,
+  useEffect,
+  useId,
+  useLayoutEffect,
+  useRef,
+  useState,
+} from "react";
+
+import type {AdminApiClient} from "./api/owner-console-client";
+import {
+  formatMessage,
+  formatTimestampForLocale,
+  type Locale,
+  type MessageKey,
+} from "./i18n";
+
+export type ProfileConsentClient = Pick<
+  AdminApiClient,
+  | "profileConsents"
+  | "isAuthenticated"
+  | "sessionRevision"
+  | "subscribeSessionChanges"
+>;
+
+export type ProfileConsentPanelProps = {
+  client: ProfileConsentClient | null;
+  profileId: string;
+  locale: Locale;
+  readAvailable: boolean;
+};
+
+type ConsentList = Awaited<ReturnType<ProfileConsentClient["profileConsents"]>>;
+type Consent = ConsentList["consents"][number];
+type Resource =
+  | {kind: "empty"}
+  | {kind: "failed"}
+  | {kind: "idle"}
+  | {kind: "loading"}
+  | {kind: "ready"; data: ConsentList};
+
+const purposeKeys = {
+  child_durable_memory_v1: "consents.purpose.childDurableMemory",
+  cloud_reasoning: "consents.purpose.cloudReasoning",
+  cloud_stt: "consents.purpose.cloudSpeechRecognition",
+  cloud_tts: "consents.purpose.cloudSpeechOutput",
+  face: "consents.purpose.face",
+  personalization: "consents.purpose.personalization",
+  private_beta_child_trial: "consents.purpose.privateBetaChildTrial",
+  voice: "consents.purpose.voice",
+  web_search: "consents.purpose.webSearch",
+} as const satisfies Record<Consent["purpose"], MessageKey>;
+
+const stateKeys = {
+  authority_changed: "consents.state.authorityChanged",
+  expired: "consents.state.expired",
+  granted: "consents.state.granted",
+  missing: "consents.state.missing",
+  not_yet_valid: "consents.state.notYetValid",
+  revoked: "consents.state.revoked",
+} as const satisfies Record<Consent["state"], MessageKey>;
+
+export function ProfileConsentPanel({
+  client,
+  locale,
+  profileId,
+  readAvailable,
+}: ProfileConsentPanelProps): React.ReactElement {
+  const generatedId = useId();
+  const regionId = `profile-consents-${generatedId}`;
+  const headingId = `${regionId}-heading`;
+  const [open, setOpen] = useState(false);
+  const [resource, setResource] = useState<Resource>({kind: "idle"});
+  const generationRef = useRef(0);
+  const mountedRef = useRef(true);
+  const currentRef = useRef({client, profileId, readAvailable});
+  const previousScopeRef = useRef({client, profileId, readAvailable});
+  currentRef.current = {client, profileId, readAvailable};
+
+  const invalidate = useCallback(() => {
+    generationRef.current += 1;
+    setOpen(false);
+    setResource({kind: "idle"});
+  }, []);
+
+  useLayoutEffect(() => {
+    const previous = previousScopeRef.current;
+    previousScopeRef.current = {client, profileId, readAvailable};
+    if (
+      previous.client !== client ||
+      previous.profileId !== profileId ||
+      previous.readAvailable !== readAvailable
+    ) {
+      invalidate();
+    }
+  }, [client, invalidate, profileId, readAvailable]);
+
+  useEffect(() => {
+    if (client === null) return;
+    let unsubscribe = () => {};
+    try {
+      unsubscribe = client.subscribeSessionChanges(() => invalidate());
+    } catch {
+      invalidate();
+    }
+    return () => {
+      generationRef.current += 1;
+      unsubscribe();
+    };
+  }, [client, invalidate]);
+
+  useEffect(() => {
+    mountedRef.current = true;
+    return () => {
+      mountedRef.current = false;
+      generationRef.current += 1;
+    };
+  }, []);
+
+  const available = client !== null && readAvailable && client.isAuthenticated();
+
+  const load = useCallback(() => {
+    const active = currentRef.current;
+    const activeClient = active.client;
+    if (
+      activeClient === null ||
+      !active.readAvailable ||
+      !activeClient.isAuthenticated()
+    ) {
+      invalidate();
+      return;
+    }
+    const generation = ++generationRef.current;
+    const revision = activeClient.sessionRevision();
+    const expectedProfile = active.profileId;
+    setResource({kind: "loading"});
+    void activeClient.profileConsents(expectedProfile).then((data) => {
+      const current = currentRef.current;
+      if (
+        !mountedRef.current ||
+        generation !== generationRef.current ||
+        current.client !== activeClient ||
+        current.profileId !== expectedProfile ||
+        !current.readAvailable ||
+        !activeClient.isAuthenticated() ||
+        activeClient.sessionRevision() !== revision
+      ) return;
+      setResource(data.consents.length === 0 ? {kind: "empty"} : {kind: "ready", data});
+    }).catch(() => {
+      const current = currentRef.current;
+      if (
+        !mountedRef.current ||
+        generation !== generationRef.current ||
+        current.client !== activeClient ||
+        current.profileId !== expectedProfile
+      ) return;
+      if (
+        !current.readAvailable ||
+        !activeClient.isAuthenticated() ||
+        activeClient.sessionRevision() !== revision
+      ) {
+        invalidate();
+        return;
+      }
+      setResource({kind: "failed"});
+    });
+  }, [invalidate]);
+
+  const toggle = () => {
+    if (open) {
+      invalidate();
+      return;
+    }
+    setOpen(true);
+    load();
+  };
+
+  if (!available) {
+    return (
+      <p className="profile-consents__unavailable" role="status">
+        {formatMessage(locale, "consents.unavailable")}
+      </p>
+    );
+  }
+
+  return (
+    <section className="profile-consents">
+      <button
+        aria-controls={regionId}
+        aria-expanded={open}
+        className="profile-consents__disclosure"
+        type="button"
+        onClick={toggle}
+      >
+        {formatMessage(locale, open ? "consents.hide" : "consents.show")}
+      </button>
+      {open && (
+        <div
+          aria-labelledby={headingId}
+          className="profile-consents__region"
+          id={regionId}
+          role="region"
+        >
+          <div className="profile-consents__heading">
+            <h4 id={headingId}>{formatMessage(locale, "consents.heading")}</h4>
+            <button type="button" onClick={load}>
+              {formatMessage(locale, "consents.refresh")}
+            </button>
+          </div>
+          {resource.kind === "loading" && (
+            <p aria-live="polite" role="status">
+              {formatMessage(locale, "consents.loading")}
+            </p>
+          )}
+          {resource.kind === "failed" && (
+            <div className="profile-consents__failure">
+              <p role="alert">{formatMessage(locale, "consents.loadFailed")}</p>
+              <button type="button" onClick={load}>
+                {formatMessage(locale, "consents.tryAgain")}
+              </button>
+            </div>
+          )}
+          {resource.kind === "empty" && (
+            <p role="status">{formatMessage(locale, "consents.empty")}</p>
+          )}
+          {resource.kind === "ready" && (
+            <ul className="profile-consents__list">
+              {resource.data.consents.map((item) => (
+                <ConsentRow
+                  consent={item}
+                  key={item.purpose}
+                  locale={locale}
+                />
+              ))}
+            </ul>
+          )}
+        </div>
+      )}
+    </section>
+  );
+}
+
+function ConsentRow({consent, locale}: {consent: Consent; locale: Locale}) {
+  const t = (key: MessageKey) => formatMessage(locale, key);
+  return (
+    <li className="profile-consents__row">
+      <div className="profile-consents__summary">
+        <strong>{t(purposeKeys[consent.purpose])}</strong>
+        <span>{t(stateKeys[consent.state])}</span>
+      </div>
+      <dl className="profile-consents__dates">
+        <div>
+          <dt>{t("consents.latestDecision")}</dt>
+          <dd>
+            {consent.updated_at === null
+              ? t("consents.state.missing")
+              : formatTimestampForLocale(locale, consent.updated_at)}
+          </dd>
+        </div>
+        {consent.granted_at !== null && (
+          <div>
+            <dt>{t("consents.grantedAt")}</dt>
+            <dd>{formatTimestampForLocale(locale, consent.granted_at)}</dd>
+          </div>
+        )}
+        {consent.granted_at !== null && (
+          <div>
+            <dt>{t("consents.expiresAt")}</dt>
+            <dd>
+              {consent.expires_at === null
+                ? t("common.doesNotExpire")
+                : formatTimestampForLocale(locale, consent.expires_at)}
+            </dd>
+          </div>
+        )}
+      </dl>
+      <p className="profile-consents__server-copy">{consent.display_text}</p>
+    </li>
+  );
+}

## apps/admin/src/profile-consents.test.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/profile-consents.test.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/profile-consents.test.tsx
index e69de29..e0e5b9e 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/profile-consents.test.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/profile-consents.test.tsx
@@ -0,0 +1,374 @@
+import {act, cleanup, fireEvent, render, screen, within} from "@testing-library/react";
+import {StrictMode} from "react";
+import {afterEach, describe, expect, it, vi} from "vitest";
+
+import {
+  ProfileConsentPanel,
+  type ProfileConsentClient,
+} from "./profile-consents";
+
+const PROFILE_A = "11111111-1111-4111-8111-111111111111";
+const PROFILE_B = "22222222-2222-4222-8222-222222222222";
+
+type ConsentList = Awaited<ReturnType<ProfileConsentClient["profileConsents"]>>;
+type Consent = ConsentList["consents"][number];
+
+function deferred<T>() {
+  let resolve!: (value: T | PromiseLike<T>) => void;
+  let reject!: (reason?: unknown) => void;
+  const promise = new Promise<T>((resolvePromise, rejectPromise) => {
+    resolve = resolvePromise;
+    reject = rejectPromise;
+  });
+  return {promise, reject, resolve};
+}
+
+function consent(
+  purpose: Consent["purpose"],
+  state: Consent["state"],
+  overrides: Partial<Consent> = {},
+): Consent {
+  const decidedAt = "2026-09-21T09:00:00Z";
+  const grantBearing = state === "granted" || state === "expired" ||
+    state === "not_yet_valid" || state === "authority_changed";
+  return {
+    display_text: `${purpose}: ${state}.`,
+    expires_at: grantBearing && state !== "authority_changed"
+      ? "2026-10-21T09:00:00Z"
+      : null,
+    granted_at: grantBearing ? decidedAt : null,
+    purpose,
+    state,
+    updated_at: state === "missing" ? null : decidedAt,
+    ...overrides,
+  };
+}
+
+function consentList(profileId: string, consents: Consent[]): ConsentList {
+  return {consents, profile_id: profileId};
+}
+
+type Harness = {
+  client: ProfileConsentClient;
+  profileConsents: ReturnType<typeof vi.fn>;
+  publishSession: () => void;
+  setAuthenticated: (value: boolean) => void;
+};
+
+function harness(
+  implementation: (profileId: string) => Promise<ConsentList>,
+): Harness {
+  let authenticated = true;
+  let revision = 3;
+  const listeners = new Set<(revision: number) => void>();
+  const profileConsents = vi.fn(implementation);
+  return {
+    client: {
+      isAuthenticated: () => authenticated,
+      profileConsents: profileConsents as ProfileConsentClient["profileConsents"],
+      sessionRevision: () => revision,
+      subscribeSessionChanges: (listener) => {
+        listeners.add(listener);
+        return () => listeners.delete(listener);
+      },
+    },
+    profileConsents,
+    publishSession: () => {
+      revision += 1;
+      for (const listener of listeners) listener(revision);
+    },
+    setAuthenticated: (value) => {
+      authenticated = value;
+    },
+  };
+}
+
+afterEach(() => {
+  cleanup();
+  vi.restoreAllMocks();
+});
+
+describe("ProfileConsentPanel", () => {
+  it("loads the exact profile on disclosure and renders truthful English state and date meanings", async () => {
+    const pending = deferred<ConsentList>();
+    const owner = harness(async () => pending.promise);
+    render(
+      <ProfileConsentPanel
+        client={owner.client}
+        locale="en"
+        profileId={PROFILE_A}
+        readAvailable
+      />,
+    );
+
+    const disclosure = screen.getByRole("button", {name: "Show consent status"});
+    expect(disclosure.tagName).toBe("BUTTON");
+    expect(disclosure).toHaveAttribute("type", "button");
+    expect(disclosure).toHaveAttribute("aria-expanded", "false");
+    fireEvent.click(disclosure);
+
+    expect(disclosure).toHaveAttribute("aria-expanded", "true");
+    expect(disclosure).toHaveAttribute("aria-controls");
+    expect(screen.getByRole("status")).toHaveTextContent("Loading consent status");
+    expect(owner.profileConsents).toHaveBeenCalledExactlyOnceWith(PROFILE_A);
+
+    pending.resolve(consentList(PROFILE_A, [
+      consent("face", "granted", {expires_at: null}),
+      consent("voice", "revoked"),
+      consent("personalization", "expired"),
+      consent("cloud_stt", "missing"),
+      consent("cloud_reasoning", "not_yet_valid"),
+      consent("cloud_tts", "authority_changed"),
+      consent("web_search", "granted"),
+      consent("child_durable_memory_v1", "authority_changed", {
+        expires_at: null,
+        granted_at: null,
+      }),
+    ]));
+
+    const region = await screen.findByRole("region", {name: "Consent status"});
+    expect(disclosure).toHaveAttribute("aria-controls", region.id);
+    expect(within(region).getByText("Face recognition")).toBeVisible();
+    expect(within(region).getAllByText("Consent is current")).toHaveLength(2);
+    expect(within(region).getByText("Consent was revoked")).toBeVisible();
+    expect(within(region).getByText("Consent has expired")).toBeVisible();
+    expect(within(region).getAllByText("No decision recorded")).toHaveLength(2);
+    expect(within(region).getByText("Consent is not yet valid")).toBeVisible();
+    expect(within(region).getAllByText("Guardian authority has changed")).toHaveLength(2);
+    expect(within(region).getAllByText("Does not expire")).toHaveLength(2);
+    expect(within(region).getAllByText("Latest decision").length).toBeGreaterThan(0);
+    expect(within(region).getAllByText("Granted at").length).toBeGreaterThan(0);
+    expect(within(region).getAllByText("Expires at").length).toBeGreaterThan(0);
+    expect(region.textContent).not.toContain("Unavailable");
+  });
+
+  it("renders Hindi purpose, state, action, and date labels as text", async () => {
+    const owner = harness(async () => consentList(PROFILE_A, [
+      consent("private_beta_child_trial", "missing", {
+        display_text: "<img src=x onerror=alert(1)>",
+      }),
+    ]));
+    render(
+      <ProfileConsentPanel
+        client={owner.client}
+        locale="hi"
+        profileId={PROFILE_A}
+        readAvailable
+      />,
+    );
+
+    fireEvent.click(screen.getByRole("button", {name: "सहमति स्थिति दिखाएं"}));
+    const region = await screen.findByRole("region", {name: "सहमति स्थिति"});
+    expect(within(region).getByText("निजी-बीटा बाल परीक्षण")).toBeVisible();
+    expect(within(region).getAllByText("कोई निर्णय दर्ज नहीं है")).toHaveLength(2);
+    expect(within(region).getByText("नवीनतम निर्णय")).toBeVisible();
+    expect(within(region).getByRole("button", {name: "फिर से लोड करें"})).toBeVisible();
+    expect(within(region).getByText("<img src=x onerror=alert(1)>")).toBeVisible();
+    expect(within(region).queryByRole("img")).not.toBeInTheDocument();
+  });
+
+  it("remains usable after React Strict Mode effect replay", async () => {
+    const owner = harness(async () => consentList(PROFILE_A, [consent("face", "granted")]));
+    render(
+      <StrictMode>
+        <ProfileConsentPanel
+          client={owner.client}
+          locale="en"
+          profileId={PROFILE_A}
+          readAvailable
+        />
+      </StrictMode>,
+    );
+
+    fireEvent.click(screen.getByRole("button", {name: "Show consent status"}));
+    expect(await screen.findByText("Face recognition")).toBeVisible();
+  });
+
+  it("distinguishes empty, failure, and explicit refresh while clearing stale rows", async () => {
+    const first = deferred<ConsentList>();
+    const second = deferred<ConsentList>();
+    const third = deferred<ConsentList>();
+    const owner = harness(vi.fn()
+      .mockImplementationOnce(async () => first.promise)
+      .mockImplementationOnce(async () => second.promise)
+      .mockImplementationOnce(async () => third.promise));
+    render(
+      <ProfileConsentPanel
+        client={owner.client}
+        locale="en"
+        profileId={PROFILE_A}
+        readAvailable
+      />,
+    );
+
+    fireEvent.click(screen.getByRole("button", {name: "Show consent status"}));
+    first.resolve(consentList(PROFILE_A, []));
+    expect(await screen.findByText("No consent purposes returned by Core.")).toBeVisible();
+
+    fireEvent.click(screen.getByRole("button", {name: "Refresh consent status"}));
+    expect(screen.getByText("Loading consent status…")).toBeVisible();
+    second.reject(new Error("private backend detail"));
+    expect(await screen.findByRole("alert")).toHaveTextContent(
+      "Consent status could not be loaded.",
+    );
+    expect(document.body.textContent).not.toContain("private backend detail");
+
+    fireEvent.click(screen.getByRole("button", {name: "Try again"}));
+    third.resolve(consentList(PROFILE_A, [consent("face", "granted")]));
+    expect(await screen.findByText("Face recognition")).toBeVisible();
+  });
+
+  it("fences close/reopen and out-of-order refresh results", async () => {
+    const closedRequest = deferred<ConsentList>();
+    const reopenedRequest = deferred<ConsentList>();
+    const oldRefresh = deferred<ConsentList>();
+    const newRefresh = deferred<ConsentList>();
+    const owner = harness(vi.fn()
+      .mockImplementationOnce(async () => closedRequest.promise)
+      .mockImplementationOnce(async () => reopenedRequest.promise)
+      .mockImplementationOnce(async () => oldRefresh.promise)
+      .mockImplementationOnce(async () => newRefresh.promise));
+    render(
+      <ProfileConsentPanel
+        client={owner.client}
+        locale="en"
+        profileId={PROFILE_A}
+        readAvailable
+      />,
+    );
+
+    const disclosure = screen.getByRole("button", {name: "Show consent status"});
+    fireEvent.click(disclosure);
+    fireEvent.click(disclosure);
+    expect(disclosure).toHaveAttribute("aria-expanded", "false");
+    closedRequest.resolve(consentList(PROFILE_A, [consent("face", "granted")]));
+    await act(async () => undefined);
+    expect(screen.queryByText("Face recognition")).not.toBeInTheDocument();
+
+    fireEvent.click(disclosure);
+    expect(owner.profileConsents).toHaveBeenCalledTimes(2);
+    reopenedRequest.resolve(consentList(PROFILE_A, [consent("voice", "granted")]));
+    expect(await screen.findByText("Voice recognition")).toBeVisible();
+
+    const refresh = screen.getByRole("button", {name: "Refresh consent status"});
+    fireEvent.click(refresh);
+    expect(screen.queryByText("Voice recognition")).not.toBeInTheDocument();
+    fireEvent.click(refresh);
+    newRefresh.resolve(consentList(PROFILE_A, [consent("web_search", "granted")]));
+    expect(await screen.findByText("Web search")).toBeVisible();
+    oldRefresh.resolve(consentList(PROFILE_A, [consent("personalization", "granted")]));
+    await act(async () => undefined);
+    expect(screen.queryByText("Personalization")).not.toBeInTheDocument();
+    expect(screen.getByText("Web search")).toBeVisible();
+  });
+
+  it("clears protected state across profile, client, session, logout, and unmount changes", async () => {
+    const oldProfile = deferred<ConsentList>();
+    const newProfile = deferred<ConsentList>();
+    const oldOwner = harness(async () => oldProfile.promise);
+    const newOwner = harness(async () => newProfile.promise);
+    const view = render(
+      <ProfileConsentPanel
+        client={oldOwner.client}
+        locale="en"
+        profileId={PROFILE_A}
+        readAvailable
+      />,
+    );
+    fireEvent.click(screen.getByRole("button", {name: "Show consent status"}));
+
+    view.rerender(
+      <ProfileConsentPanel
+        client={newOwner.client}
+        locale="en"
+        profileId={PROFILE_B}
+        readAvailable
+      />,
+    );
+    expect(screen.getByRole("button", {name: "Show consent status"})).toHaveAttribute(
+      "aria-expanded",
+      "false",
+    );
+    oldProfile.resolve(consentList(PROFILE_A, [consent("face", "granted")]));
+    await act(async () => undefined);
+    expect(screen.queryByText("Face recognition")).not.toBeInTheDocument();
+
+    fireEvent.click(screen.getByRole("button", {name: "Show consent status"}));
+    newProfile.resolve(consentList(PROFILE_B, [consent("voice", "granted")]));
+    expect(await screen.findByText("Voice recognition")).toBeVisible();
+
+    act(() => newOwner.publishSession());
+    expect(screen.queryByText("Voice recognition")).not.toBeInTheDocument();
+    expect(screen.getByRole("button", {name: "Show consent status"})).toHaveAttribute(
+      "aria-expanded",
+      "false",
+    );
+
+    newOwner.setAuthenticated(false);
+    act(() => newOwner.publishSession());
+    expect(screen.getByText("Consent status is unavailable for this profile.")).toBeVisible();
+    view.unmount();
+    expect(document.body.textContent).not.toContain("Voice recognition");
+  });
+
+  it("does not invoke unsupported or unauthenticated readers", async () => {
+    const owner = harness(async () => consentList(PROFILE_A, []));
+    const first = render(
+      <ProfileConsentPanel
+        client={owner.client}
+        locale="en"
+        profileId={PROFILE_A}
+        readAvailable={false}
+      />,
+    );
+    expect(screen.getByText("Consent status is unavailable for this profile.")).toBeVisible();
+    expect(owner.profileConsents).not.toHaveBeenCalled();
+    first.unmount();
+
+    const missingMethod = render(
+      <ProfileConsentPanel
+        client={null}
+        locale="en"
+        profileId={PROFILE_A}
+        readAvailable
+      />,
+    );
+    expect(screen.getByText("Consent status is unavailable for this profile.")).toBeVisible();
+    expect(owner.profileConsents).not.toHaveBeenCalled();
+    missingMethod.unmount();
+
+    owner.setAuthenticated(false);
+    render(
+      <ProfileConsentPanel
+        client={owner.client}
+        locale="en"
+        profileId={PROFILE_A}
+        readAvailable
+      />,
+    );
+    expect(screen.getByText("Consent status is unavailable for this profile.")).toBeVisible();
+    expect(owner.profileConsents).not.toHaveBeenCalled();
+  });
+
+  it("does not publish a pending result after unmount", async () => {
+    const pending = deferred<ConsentList>();
+    const owner = harness(async () => pending.promise);
+    const view = render(
+      <ProfileConsentPanel
+        client={owner.client}
+        locale="en"
+        profileId={PROFILE_A}
+        readAvailable
+      />,
+    );
+    fireEvent.click(screen.getByRole("button", {name: "Show consent status"}));
+    view.unmount();
+
+    await act(async () => {
+      pending.resolve(consentList(PROFILE_A, [consent("face", "granted")]));
+      await pending.promise;
+      await Promise.resolve();
+    });
+    expect(document.body.textContent).not.toContain("Face recognition");
+  });
+});

## apps/admin/src/app.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/app.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.tsx
index 5cf86be..52ffc9d 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/app.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.tsx
@@ -31,20 +31,21 @@ import {
   formatTimestampForLocale,
   type Locale,
   type MessageKey,
 } from "./i18n";
 import {LanguageControl} from "./language-control";
 import {
   BackupPagingController,
   type BackupPagingView,
 } from "./backup-paging";
 import {ProfileLifecyclePanel, type ProfileLifecycleClient} from "./profile-lifecycle";
+import {ProfileConsentPanel, type ProfileConsentClient} from "./profile-consents";
 import "./styles/global.css";
 
 export type {ManagementViews} from "./api/owner-console-client";
 
 type RouteId =
   | "home"
   | "family"
   | "approvals"
   | "people-identity"
   | "memory"
@@ -133,20 +134,21 @@ export type AdminClient = Pick<AdminApiClient, "read"> &
       AdminApiClient,
       | "activatePrivacyShield"
       | "authorityFreshMs"
       | "backupPage"
       | "capabilities"
       | "completeStepUp"
       | "downloadOneTime"
       | "isAuthenticated"
       | "mutate"
       | "profilePage"
+      | "profileConsents"
       | "searchOwnerConsole"
       | "sessionRevision"
       | "subscribeSessionChanges"
       | "subscribeStatusEvents"
     >
   >;
 
 type AppProps = {
   activatePrivacyShield?: () => Promise<OwnerConsoleSnapshot>;
   initialSnapshot?: OwnerConsoleSnapshot;
@@ -338,20 +340,26 @@ function AppSession({
   const mutationAvailable = (path: string) =>
     capabilityData !== null && hasCapabilityPath(capabilityData.mutation_paths, path);
   const statusEventsAvailable =
     capabilityData !== null &&
     hasCapabilityPath(capabilityData.event_stream_paths, "/api/v1/status/events");
   const ownerSearchAvailable =
     capabilityData !== null &&
     capabilityData.owner_search_available &&
     hasCapabilityPath(capabilityData.read_paths, "/api/v1/search") &&
     adminClient.searchOwnerConsole !== undefined;
+  const profileConsentReadAvailable =
+    capabilityData !== null &&
+    hasCapabilityPath(
+      capabilityData.read_paths,
+      "/api/v1/profiles/{profile_id}/consents",
+    );
   const apiPrivacy = management.privacy.data;
   const privacyShieldActive =
     (apiPrivacy !== null && privacyAuthorityRevoked(apiPrivacy)) ||
     (snapshot !== null && privacyEffectsConfirmed(snapshot));
   const canActivate =
     connected &&
     (activatePrivacyShield !== undefined ||
       adminClient.activatePrivacyShield !== undefined) &&
     mutationAvailable("/api/v1/privacy/activate") &&
     !privacyShieldActive &&
@@ -367,20 +375,27 @@ function AppSession({
   const attentionCount = countAttentionItems(management);
   const routeOrigin = classifyRouteOrigin();
   const lifecycleClient = useMemo(() => (
     [adminClient.profilePage, adminClient.mutate, adminClient.completeStepUp,
       adminClient.downloadOneTime, adminClient.isAuthenticated,
       adminClient.sessionRevision, adminClient.subscribeSessionChanges]
       .every((method) => typeof method === "function")
       ? adminClient as ProfileLifecycleClient
       : null
   ), [adminClient]);
+  const profileConsentClient = useMemo(() => (
+    [adminClient.profileConsents, adminClient.isAuthenticated,
+      adminClient.sessionRevision, adminClient.subscribeSessionChanges]
+      .every((method) => typeof method === "function")
+      ? adminClient as ProfileConsentClient
+      : null
+  ), [adminClient]);
   const currentLifecycleFreshness = useRef<() => boolean>(() => false);
   currentLifecycleFreshness.current = () =>
     (adminClient.isAuthenticated?.() ?? false) &&
     genericMutationRef.current === null &&
     pendingStepUpRef.current === null &&
     !activationPending &&
     authorityValidUntilMs !== null && authorityValidUntilMs > Date.now();
   const lifecycleAuthorityFresh = useCallback(() => currentLifecycleFreshness.current(), []);
   const handleProfileBusy = useCallback((busy: boolean) => {
     profileBusyRef.current = busy;
@@ -848,20 +863,22 @@ function AppSession({
             actionAuthorityFresh={actionAuthorityFresh}
             mutationAvailable={mutationAvailable}
             onRunMutation={runPreparedMutation}
             resource={management.approvals}
             t={t}
           />
         )}
         {route === "people-identity" && (
           <PeopleIdentityView
             actionAuthorityFresh={actionAuthorityFresh}
+            consentClient={profileConsentClient}
+            consentReadAvailable={profileConsentReadAvailable}
             locale={locale}
             mutationAvailable={mutationAvailable}
             onRunMutation={runPreparedMutation}
             resource={management.profiles}
             t={t}
           />
         )}
         {route === "memory" && (
           <MemoryView
             actionAuthorityFresh={actionAuthorityFresh}
@@ -1641,27 +1658,31 @@ function ApprovalsView({
             ))
           )}
         </div>
       )}
     </section>
   );
 }
 
 function PeopleIdentityView({
   actionAuthorityFresh,
+  consentClient,
+  consentReadAvailable,
   locale,
   mutationAvailable,
   onRunMutation,
   resource,
   t,
 }: {
   actionAuthorityFresh: boolean;
+  consentClient: ProfileConsentClient | null;
+  consentReadAvailable: boolean;
   locale: Locale;
   mutationAvailable: (path: AdminMutationRequest["path"]) => boolean;
   onRunMutation: RunPreparedMutation;
   resource: ManagementResource<"profiles">;
   t: Translate;
 }) {
   const firstActiveProfile =
     resource.status === "ready" && resource.data !== null
       ? resource.data.profiles.find((profile) => profile.active)
       : undefined;
@@ -1721,20 +1742,26 @@ function PeopleIdentityView({
                 <dl className="detail-grid">
                   <div>
                     <dt>{t("common.status")}</dt>
                     <dd>{profile.active ? "active" : "inactive"}</dd>
                   </div>
                   <div>
                     <dt>{t("common.updated")}</dt>
                     <dd>{formatTimestamp(locale, profile.updated_at)}</dd>
                   </div>
                 </dl>
+                <ProfileConsentPanel
+                  client={consentClient}
+                  locale={locale}
+                  profileId={profile.profile_id}
+                  readAvailable={consentReadAvailable}
+                />
               </article>
             ))
           )}
         </div>
       )}
     </section>
   );
 }
 
 function MemoryView({

## apps/admin/src/app.test.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/app.test.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.test.tsx
index d9a4432..ac1faad 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/app.test.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.test.tsx
@@ -328,30 +328,183 @@ function profileTransport(options: {
         })).replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/u, ""),
       });
       if (path === "/api/v1/auth/step-up/passkey/verify") return json({step_up_grant_id: grantId});
       if (path === `/api/v1/downloads/${token}`) return options.download?.() ?? downloadResponse();
       return json({status: "unavailable"}, 503);
     },
   });
   return {client, calls, label, profileId, idempotency, grantId, token, getCredential, downloadResponse, assertion};
 }
 
+function consentTransport(options: {consentResponse?: Promise<unknown> | unknown} = {}) {
+  const profileId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f";
+  const calls: {path: string; init: RequestInit | undefined}[] = [];
+  let nonceIndex = 0;
+  const json = (value: unknown, status = 200) => new Response(canonicalJson(value), {
+    status,
+    headers: {
+      "Cache-Control": "no-store",
+      "Content-Type": "application/json",
+      "DPoP-Nonce": `nonce-${String(++nonceIndex).padStart(37, "0")}`,
+    },
+  });
+  const consentResponse = options.consentResponse ?? {
+    consents: [{
+      display_text: "Face recognition: No consent decision is recorded.",
+      expires_at: null,
+      granted_at: null,
+      purpose: "face",
+      state: "missing",
+      updated_at: null,
+    }],
+    profile_id: profileId,
+  };
+  const client = createAdminApiClient({
+    baseOrigin: "http://127.0.0.1:4173",
+    fetch: async (input, init) => {
+      const path = new URL(String(input)).pathname;
+      calls.push({path, init});
+      if (path === `/api/v1/profiles/${profileId}/consents`) {
+        return json(await consentResponse);
+      }
+      if (path === "/api/v1/overview") {
+        return json({
+          active_profile_count: 1,
+          consent_health: "ok",
+          generated_at: "2026-09-21T09:00:00Z",
+          pending_operation_count: 0,
+          profile_count: 1,
+        });
+      }
+      return json({status: "unavailable"}, 503);
+    },
+    initialSession: authenticatedSession(),
+    signProof: async () => "proof.signature",
+  });
+  return {calls, client, profileId};
+}
+
 async function prepareProfileExport(fixture: ReturnType<typeof profileTransport>) {
   const action = await screen.findByRole("button", {name: "Export encrypted copy"});
   await waitFor(() => expect(action).toBeEnabled());
   fireEvent.click(action);
   const dialog = screen.getByRole("dialog");
   fireEvent.change(within(dialog).getByLabelText("Type the exact profile label"), {target: {value: fixture.label}});
   fireEvent.click(within(dialog).getByRole("button", {name: "Prepare encrypted export"}));
 }
 
 describe("App", () => {
+  it("reads profile consent through the real facade and synthetic nonce transport without mutation or SSE capability", async () => {
+    window.history.replaceState(null, "", "/#/people-identity");
+    const fixture = consentTransport();
+    render(
+      <App
+        adminClient={fixture.client}
+        initialCapabilities={readOnlyCapabilities({
+          read_paths: [
+            "/api/v1/capabilities",
+            "/api/v1/overview",
+            "/api/v1/profiles/{profile_id}/consents",
+          ],
+        })}
+        initialManagementViews={{profiles: profileList()}}
+      />,
+    );
+
+    fireEvent.click(await screen.findByRole("button", {name: "Show consent status"}));
+    expect(await screen.findAllByText("No decision recorded")).toHaveLength(2);
+    const request = fixture.calls.find(
+      ({path}) => path === `/api/v1/profiles/${fixture.profileId}/consents`,
+    );
+    expect(request).toBeDefined();
+    expect(request?.init?.method).toBe("GET");
+    expect(new Headers(request?.init?.headers).get("DPoP")).toBeTruthy();
+    expect(window.localStorage.length).toBe(0);
+    expect(window.sessionStorage.length).toBe(0);
+  });
+
+  it("fails closed on a malformed real-facade consent response", async () => {
+    window.history.replaceState(null, "", "/#/people-identity");
+    const fixture = consentTransport({
+      consentResponse: {
+        consents: [{
+          display_text: "private malformed detail",
+          expires_at: null,
+          granted_at: null,
+          purpose: "face",
+          state: "missing",
+          updated_at: "2026-09-21T09:00:00Z",
+        }],
+        profile_id: "33333333-3333-4333-8333-333333333333",
+      },
+    });
+    render(
+      <App
+        adminClient={fixture.client}
+        initialCapabilities={readOnlyCapabilities({
+          read_paths: [
+            "/api/v1/capabilities",
+            "/api/v1/overview",
+            "/api/v1/profiles/{profile_id}/consents",
+          ],
+        })}
+        initialManagementViews={{profiles: profileList()}}
+      />,
+    );
+
+    fireEvent.click(await screen.findByRole("button", {name: "Show consent status"}));
+    expect(await screen.findByRole("alert")).toHaveTextContent(
+      "Consent status could not be loaded.",
+    );
+    expect(document.body.textContent).not.toContain("private malformed detail");
+  });
+
+  it("does not publish a pending real-facade consent response after session loss", async () => {
+    window.history.replaceState(null, "", "/#/people-identity");
+    const response = deferred<unknown>();
+    const fixture = consentTransport({consentResponse: response.promise});
+    render(
+      <App
+        adminClient={fixture.client}
+        initialCapabilities={readOnlyCapabilities({
+          read_paths: [
+            "/api/v1/capabilities",
+            "/api/v1/overview",
+            "/api/v1/profiles/{profile_id}/consents",
+          ],
+        })}
+        initialManagementViews={{profiles: profileList()}}
+      />,
+    );
+
+    fireEvent.click(await screen.findByRole("button", {name: "Show consent status"}));
+    act(() => fixture.client.clearSession());
+    await act(async () => {
+      response.resolve({
+        consents: [{
+          display_text: "late private value",
+          expires_at: null,
+          granted_at: null,
+          purpose: "face",
+          state: "missing",
+          updated_at: null,
+        }],
+        profile_id: fixture.profileId,
+      });
+      await response.promise;
+      await Promise.resolve();
+    });
+
+    expect(screen.queryByText("late private value")).not.toBeInTheDocument();
+    expect(screen.queryByText("Face recognition")).not.toBeInTheDocument();
+  });
+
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

## apps/admin/src/i18n.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/i18n.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.ts
index ab02d5d..c8b6579 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/i18n.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.ts
@@ -83,20 +83,47 @@ const englishMessages = {
   "common.sensitivity": "Sensitivity",
   "common.size": "Size",
   "common.spent": "Spent",
   "common.state": "State",
   "common.status": "Status",
   "common.storage": "Storage",
   "common.updated": "Updated",
   "common.unavailable": "Unavailable",
   "common.valid": "Valid",
   "common.yes": "yes",
+  "consents.empty": "No consent purposes returned by Core.",
+  "consents.expiresAt": "Expires at",
+  "consents.grantedAt": "Granted at",
+  "consents.heading": "Consent status",
+  "consents.hide": "Hide consent status",
+  "consents.latestDecision": "Latest decision",
+  "consents.loadFailed": "Consent status could not be loaded.",
+  "consents.loading": "Loading consent status…",
+  "consents.purpose.childDurableMemory": "Child durable memory",
+  "consents.purpose.cloudReasoning": "Cloud reasoning",
+  "consents.purpose.cloudSpeechOutput": "Cloud speech output",
+  "consents.purpose.cloudSpeechRecognition": "Cloud speech recognition",
+  "consents.purpose.face": "Face recognition",
+  "consents.purpose.personalization": "Personalization",
+  "consents.purpose.privateBetaChildTrial": "Private-beta child trial",
+  "consents.purpose.voice": "Voice recognition",
+  "consents.purpose.webSearch": "Web search",
+  "consents.refresh": "Refresh consent status",
+  "consents.show": "Show consent status",
+  "consents.state.authorityChanged": "Guardian authority has changed",
+  "consents.state.expired": "Consent has expired",
+  "consents.state.granted": "Consent is current",
+  "consents.state.missing": "No decision recorded",
+  "consents.state.notYetValid": "Consent is not yet valid",
+  "consents.state.revoked": "Consent was revoked",
+  "consents.tryAgain": "Try again",
+  "consents.unavailable": "Consent status is unavailable for this profile.",
   "family.memoryReview": "Memory review",
   "family.noProfileData": "No profile data loaded",
   "family.noSynthetic": "Family and memory records load only from Core.",
   "family.pendingMemories": "Pending memories stay proposals until approved.",
   "form.hardLimit": "Hard limit",
   "home.conversationHeading": "Conversation loop",
   "home.conversationMissing": "Conversation state is not verified in preview mode.",
   "home.conversationReady": "Runtime state is sourced from Core.",
   "home.kicker": "Phase 1",
   "home.privacyActive": "Privacy Shield authority is active; downstream stops remain separate facts.",
@@ -447,20 +474,47 @@ const hindiMessages: Record<MessageKey, string> = {
   "common.sensitivity": "संवेदनशीलता",
   "common.size": "आकार",
   "common.spent": "खर्च",
   "common.state": "स्थिति",
   "common.status": "स्थिति",
   "common.storage": "संग्रहण",
   "common.updated": "अपडेट",
   "common.unavailable": "अनुपलब्ध",
   "common.valid": "मान्य",
   "common.yes": "हां",
+  "consents.empty": "Core ने कोई सहमति उद्देश्य नहीं लौटाया।",
+  "consents.expiresAt": "समाप्ति का समय",
+  "consents.grantedAt": "स्वीकृति का समय",
+  "consents.heading": "सहमति स्थिति",
+  "consents.hide": "सहमति स्थिति छिपाएं",
+  "consents.latestDecision": "नवीनतम निर्णय",
+  "consents.loadFailed": "सहमति स्थिति लोड नहीं हो सकी।",
+  "consents.loading": "सहमति स्थिति लोड हो रही है…",
+  "consents.purpose.childDurableMemory": "बाल टिकाऊ स्मृति",
+  "consents.purpose.cloudReasoning": "क्लाउड तर्क",
+  "consents.purpose.cloudSpeechOutput": "क्लाउड वाणी आउटपुट",
+  "consents.purpose.cloudSpeechRecognition": "क्लाउड वाणी पहचान",
+  "consents.purpose.face": "चेहरा पहचान",
+  "consents.purpose.personalization": "वैयक्तिकरण",
+  "consents.purpose.privateBetaChildTrial": "निजी-बीटा बाल परीक्षण",
+  "consents.purpose.voice": "आवाज़ पहचान",
+  "consents.purpose.webSearch": "वेब खोज",
+  "consents.refresh": "फिर से लोड करें",
+  "consents.show": "सहमति स्थिति दिखाएं",
+  "consents.state.authorityChanged": "अभिभावक का अधिकार बदल गया है",
+  "consents.state.expired": "सहमति समाप्त हो चुकी है",
+  "consents.state.granted": "सहमति वर्तमान है",
+  "consents.state.missing": "कोई निर्णय दर्ज नहीं है",
+  "consents.state.notYetValid": "सहमति अभी मान्य नहीं है",
+  "consents.state.revoked": "सहमति रद्द कर दी गई थी",
+  "consents.tryAgain": "फिर प्रयास करें",
+  "consents.unavailable": "इस प्रोफ़ाइल के लिए सहमति स्थिति उपलब्ध नहीं है।",
   "family.memoryReview": "स्मृति समीक्षा",
   "family.noProfileData": "कोई प्रोफाइल डेटा लोड नहीं हुआ",
   "family.noSynthetic": "परिवार और स्मृति रिकॉर्ड केवल Core से लोड होते हैं।",
   "family.pendingMemories": "लंबित स्मृतियां अनुमोदन तक प्रस्ताव रहती हैं।",
   "form.hardLimit": "कठोर सीमा",
   "home.conversationHeading": "बातचीत लूप",
   "home.conversationMissing": "पूर्वावलोकन मोड में बातचीत स्थिति सत्यापित नहीं है।",
   "home.conversationReady": "रनटाइम स्थिति Core से ली गई है।",
   "home.kicker": "चरण 1",
   "home.privacyActive": "Privacy Shield अधिकार सक्रिय है; डाउनस्ट्रीम रोक अलग तथ्य हैं।",

## apps/admin/src/i18n.test.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/i18n.test.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.test.ts
index f311008..d0b6e17 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/i18n.test.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.test.ts
@@ -133,20 +133,57 @@ describe("admin i18n catalog", () => {
       "डाउनलोड का अनुरोध किया गया — अपना ब्राउज़र देखें।",
     );
     expect(messages.en["profiles.outcomeUnconfirmed"]).toContain(
       "outcome is unconfirmed",
     );
     expect(messages.hi["profiles.cancelledBeforeExecution"]).toContain(
       "निष्पादन से पहले",
     );
   });
 
+  it("provides truthful English and Hindi consent disclosure language", () => {
+    const expected = {
+      en: {
+        "consents.heading": "Consent status",
+        "consents.state.missing": "No decision recorded",
+        "consents.state.notYetValid": "Consent is not yet valid",
+        "consents.state.authorityChanged": "Guardian authority has changed",
+        "consents.latestDecision": "Latest decision",
+        "consents.grantedAt": "Granted at",
+        "consents.expiresAt": "Expires at",
+        "consents.purpose.privateBetaChildTrial": "Private-beta child trial",
+      },
+      hi: {
+        "consents.heading": "सहमति स्थिति",
+        "consents.state.missing": "कोई निर्णय दर्ज नहीं है",
+        "consents.state.notYetValid": "सहमति अभी मान्य नहीं है",
+        "consents.state.authorityChanged": "अभिभावक का अधिकार बदल गया है",
+        "consents.latestDecision": "नवीनतम निर्णय",
+        "consents.grantedAt": "स्वीकृति का समय",
+        "consents.expiresAt": "समाप्ति का समय",
+        "consents.purpose.privateBetaChildTrial": "निजी-बीटा बाल परीक्षण",
+      },
+    } as const;
+
+    for (const locale of locales) {
+      for (const [key, value] of Object.entries(expected[locale])) {
+        expect(messages[locale][key as keyof typeof messages.en], `${locale}.${key}`).toBe(value);
+      }
+    }
+    expect(messages.en["consents.unavailable"]).not.toBe(
+      messages.en["consents.state.missing"],
+    );
+    expect(messages.hi["consents.unavailable"]).not.toBe(
+      messages.hi["consents.state.missing"],
+    );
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

## apps/admin/src/styles/global.css

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/styles/global.css b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/styles/global.css
index 17e0c8e..3353668 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/admin/src/styles/global.css
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/styles/global.css
@@ -928,20 +928,152 @@ input:focus-visible {
 }
 
 .profile-lifecycle__preemptive-controls .privacy-control button {
   background: var(--danger-kumkum);
 }
 
 .profile-lifecycle__preemptive-controls > .logout-button {
   width: 100%;
 }
 
+.profile-consents {
+  min-width: 0;
+  padding-top: 14px;
+  margin-top: 14px;
+  border-top: 1px solid var(--line);
+}
+
+.profile-consents button {
+  min-height: 44px;
+  padding: 8px 14px;
+  font-weight: 800;
+  color: #fff;
+  overflow-wrap: anywhere;
+  cursor: pointer;
+  background: var(--privacy-teal);
+  border: 0;
+  border-radius: 8px;
+}
+
+.profile-consents button:focus-visible {
+  outline: 3px solid color-mix(in srgb, var(--privacy-teal), white 55%);
+  outline-offset: 2px;
+}
+
+.profile-consents__unavailable {
+  padding-top: 14px;
+  margin: 14px 0 0;
+  color: var(--unknown-slate);
+  overflow-wrap: anywhere;
+  border-top: 1px solid var(--line);
+}
+
+.profile-consents__region {
+  min-width: 0;
+  margin-top: 12px;
+}
+
+.profile-consents__heading {
+  display: flex;
+  flex-wrap: wrap;
+  gap: 10px;
+  align-items: center;
+  justify-content: space-between;
+}
+
+.profile-consents__heading h4 {
+  margin: 0;
+  font-size: 1rem;
+}
+
+.profile-consents__heading button,
+.profile-consents__failure button {
+  color: var(--owner-ink);
+  background: var(--owner-surface);
+  border: 1px solid var(--line);
+}
+
+.profile-consents__list {
+  padding: 0;
+  margin: 12px 0 0;
+  list-style: none;
+  border-top: 1px solid var(--line);
+}
+
+.profile-consents__row {
+  display: grid;
+  gap: 10px;
+  min-width: 0;
+  padding: 14px 0;
+  border-bottom: 1px solid var(--line);
+}
+
+.profile-consents__summary {
+  display: grid;
+  gap: 3px;
+  min-width: 0;
+}
+
+.profile-consents__summary strong,
+.profile-consents__summary span,
+.profile-consents__dates dd,
+.profile-consents__server-copy {
+  overflow-wrap: anywhere;
+}
+
+.profile-consents__summary span,
+.profile-consents__dates dt,
+.profile-consents__server-copy,
+.profile-consents__region > p {
+  color: var(--unknown-slate);
+}
+
+.profile-consents__dates {
+  display: grid;
+  grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
+  gap: 8px 14px;
+  margin: 0;
+}
+
+.profile-consents__dates div {
+  min-width: 0;
+}
+
+.profile-consents__dates dt {
+  font-size: 0.78rem;
+  font-weight: 800;
+  text-transform: uppercase;
+}
+
+.profile-consents__dates dd {
+  margin: 3px 0 0;
+}
+
+.profile-consents__server-copy {
+  margin: 0;
+  font-size: 0.82rem;
+  white-space: normal;
+}
+
+.profile-consents__failure {
+  display: flex;
+  flex-wrap: wrap;
+  gap: 10px;
+  align-items: center;
+  margin-top: 10px;
+}
+
+.profile-consents__failure p {
+  margin: 0;
+  color: var(--danger-kumkum);
+}
+
 @media (width <= 1050px) {
   .owner-console {
     grid-template-columns: 1fr;
     overflow-x: clip;
     background: var(--owner-surface);
   }
 
   .owner-rail {
     position: static;
     border-right: 0;
@@ -1010,20 +1142,30 @@ input:focus-visible {
   .profile-lifecycle__preemptive-controls,
   .profile-lifecycle__dialog-actions {
     display: grid;
     grid-template-columns: 1fr;
   }
 
   .profile-lifecycle__actions button,
   .profile-lifecycle__dialog-actions button {
     width: 100%;
   }
+
+  .profile-consents__heading,
+  .profile-consents__failure {
+    align-items: stretch;
+    flex-direction: column;
+  }
+
+  .profile-consents button {
+    width: 100%;
+  }
 }
 
 @media (prefers-reduced-motion: no-preference) {
   .route-button,
     .global-shell-context button,
     .privacy-control button,
     .privacy-panel button,
     .login-panel button,
     .logout-button,
     .toolbar-row button,
@@ -1067,21 +1209,23 @@ input:focus-visible {
   .global-shell-context,
   .login-panel,
   .management-card,
   .modal-panel,
   .plane-fact,
   .privacy-control,
   .privacy-panel,
   .profile-lifecycle,
   .profile-lifecycle__dialog,
   .profile-lifecycle__review,
-  .profile-lifecycle__row {
+  .profile-lifecycle__row,
+  .profile-consents__list,
+  .profile-consents__row {
     border: 1px solid CanvasText;
     box-shadow: none;
   }
 
   .context-grid div,
   .home-grid article,
   .family-layout article,
   .private-row,
   .system-list div,
   .unavailable-state {
@@ -1093,20 +1237,27 @@ input:focus-visible {
   .profile-lifecycle__confirmation input,
   .profile-lifecycle__paging button,
   .profile-lifecycle__review,
   .profile-lifecycle__row,
   .profile-lifecycle__unavailable,
   .profile-lifecycle__warning {
     color: CanvasText;
     background: Canvas;
   }
 
+  .profile-consents__unavailable,
+  .profile-consents__region,
+  .profile-consents__server-copy {
+    color: CanvasText;
+    background: Canvas;
+  }
+
   .route-button {
     color: LinkText;
     background: Canvas;
   }
 
   .route-button[aria-current="page"] {
     color: CanvasText;
     background: Canvas;
   }
 
@@ -1149,20 +1300,26 @@ input:focus-visible {
     background: ButtonFace;
     border: 1px solid ButtonText;
   }
 
   .profile-lifecycle button {
     color: ButtonText;
     background: ButtonFace;
     border: 1px solid ButtonText;
   }
 
+  .profile-consents button {
+    color: ButtonText;
+    background: ButtonFace;
+    border: 1px solid ButtonText;
+  }
+
   .state-pill {
     color: Canvas;
     background: CanvasText;
     border: 1px solid CanvasText;
   }
 
   .route-button[aria-current="page"] {
     outline: 2px solid CanvasText;
   }
 }
