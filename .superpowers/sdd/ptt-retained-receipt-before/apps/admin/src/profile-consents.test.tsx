import {act, cleanup, fireEvent, render, screen, within} from "@testing-library/react";
import {StrictMode} from "react";
import {afterEach, describe, expect, it, vi} from "vitest";

import {
  ProfileConsentPanel,
  type ProfileConsentClient,
} from "./profile-consents";

const PROFILE_A = "11111111-1111-4111-8111-111111111111";
const PROFILE_B = "22222222-2222-4222-8222-222222222222";

type ConsentList = Awaited<ReturnType<ProfileConsentClient["profileConsents"]>>;
type Consent = ConsentList["consents"][number];

function deferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((resolvePromise, rejectPromise) => {
    resolve = resolvePromise;
    reject = rejectPromise;
  });
  return {promise, reject, resolve};
}

function consent(
  purpose: Consent["purpose"],
  state: Consent["state"],
  overrides: Partial<Consent> = {},
): Consent {
  const decidedAt = "2026-09-21T09:00:00Z";
  const grantBearing = state === "granted" || state === "expired" ||
    state === "not_yet_valid" || state === "authority_changed";
  return {
    display_text: `${purpose}: ${state}.`,
    expires_at: grantBearing && state !== "authority_changed"
      ? "2026-10-21T09:00:00Z"
      : null,
    granted_at: grantBearing ? decidedAt : null,
    purpose,
    state,
    updated_at: state === "missing" ? null : decidedAt,
    ...overrides,
  };
}

function consentList(profileId: string, consents: Consent[]): ConsentList {
  return {consents, profile_id: profileId};
}

type Harness = {
  client: ProfileConsentClient;
  profileConsents: ReturnType<typeof vi.fn>;
  publishSession: () => void;
  setAuthenticated: (value: boolean) => void;
};

function harness(
  implementation: (profileId: string) => Promise<ConsentList>,
): Harness {
  let authenticated = true;
  let revision = 3;
  const listeners = new Set<(revision: number) => void>();
  const profileConsents = vi.fn(implementation);
  return {
    client: {
      isAuthenticated: () => authenticated,
      profileConsents: profileConsents as ProfileConsentClient["profileConsents"],
      sessionRevision: () => revision,
      subscribeSessionChanges: (listener) => {
        listeners.add(listener);
        return () => listeners.delete(listener);
      },
    },
    profileConsents,
    publishSession: () => {
      revision += 1;
      for (const listener of listeners) listener(revision);
    },
    setAuthenticated: (value) => {
      authenticated = value;
    },
  };
}

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("ProfileConsentPanel", () => {
  it("loads the exact profile on disclosure and renders truthful English state and date meanings", async () => {
    const pending = deferred<ConsentList>();
    const owner = harness(async () => pending.promise);
    render(
      <ProfileConsentPanel
        client={owner.client}
        locale="en"
        profileId={PROFILE_A}
        readAvailable
      />,
    );

    const disclosure = screen.getByRole("button", {name: "Show consent status"});
    expect(disclosure.tagName).toBe("BUTTON");
    expect(disclosure).toHaveAttribute("type", "button");
    expect(disclosure).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(disclosure);

    expect(disclosure).toHaveAttribute("aria-expanded", "true");
    expect(disclosure).toHaveAttribute("aria-controls");
    expect(screen.getByRole("status")).toHaveTextContent("Loading consent status");
    expect(owner.profileConsents).toHaveBeenCalledExactlyOnceWith(PROFILE_A);

    pending.resolve(consentList(PROFILE_A, [
      consent("face", "granted", {expires_at: null}),
      consent("voice", "revoked"),
      consent("personalization", "expired"),
      consent("cloud_stt", "missing"),
      consent("cloud_reasoning", "not_yet_valid"),
      consent("cloud_tts", "authority_changed"),
      consent("web_search", "granted"),
      consent("child_durable_memory_v1", "authority_changed", {
        expires_at: null,
        granted_at: null,
      }),
    ]));

    const region = await screen.findByRole("region", {name: "Consent status"});
    expect(disclosure).toHaveAttribute("aria-controls", region.id);
    expect(within(region).getByText("Face recognition")).toBeVisible();
    expect(within(region).getAllByText("Consent is current")).toHaveLength(2);
    expect(within(region).getByText("Consent was revoked")).toBeVisible();
    expect(within(region).getByText("Consent has expired")).toBeVisible();
    expect(within(region).getAllByText("No decision recorded")).toHaveLength(2);
    expect(within(region).getByText("Consent is not yet valid")).toBeVisible();
    expect(within(region).getAllByText("Guardian authority has changed")).toHaveLength(2);
    expect(within(region).getAllByText("Does not expire")).toHaveLength(2);
    expect(within(region).getAllByText("Latest decision").length).toBeGreaterThan(0);
    expect(within(region).getAllByText("Granted at").length).toBeGreaterThan(0);
    expect(within(region).getAllByText("Expires at").length).toBeGreaterThan(0);
    expect(region.textContent).not.toContain("Unavailable");
  });

  it("renders Hindi purpose, state, action, and date labels as text", async () => {
    const owner = harness(async () => consentList(PROFILE_A, [
      consent("private_beta_child_trial", "missing", {
        display_text: "<img src=x onerror=alert(1)>",
      }),
    ]));
    render(
      <ProfileConsentPanel
        client={owner.client}
        locale="hi"
        profileId={PROFILE_A}
        readAvailable
      />,
    );

    fireEvent.click(screen.getByRole("button", {name: "सहमति स्थिति दिखाएं"}));
    const region = await screen.findByRole("region", {name: "सहमति स्थिति"});
    expect(within(region).getByText("निजी-बीटा बाल परीक्षण")).toBeVisible();
    expect(within(region).getAllByText("कोई निर्णय दर्ज नहीं है")).toHaveLength(2);
    expect(within(region).getByText("नवीनतम निर्णय")).toBeVisible();
    expect(within(region).getByRole("button", {name: "फिर से लोड करें"})).toBeVisible();
    expect(within(region).getByText("<img src=x onerror=alert(1)>")).toBeVisible();
    expect(within(region).queryByRole("img")).not.toBeInTheDocument();
  });

  it("remains usable after React Strict Mode effect replay", async () => {
    const owner = harness(async () => consentList(PROFILE_A, [consent("face", "granted")]));
    render(
      <StrictMode>
        <ProfileConsentPanel
          client={owner.client}
          locale="en"
          profileId={PROFILE_A}
          readAvailable
        />
      </StrictMode>,
    );

    fireEvent.click(screen.getByRole("button", {name: "Show consent status"}));
    expect(await screen.findByText("Face recognition")).toBeVisible();
  });

  it("distinguishes empty, failure, and explicit refresh while clearing stale rows", async () => {
    const first = deferred<ConsentList>();
    const second = deferred<ConsentList>();
    const third = deferred<ConsentList>();
    const owner = harness(vi.fn()
      .mockImplementationOnce(async () => first.promise)
      .mockImplementationOnce(async () => second.promise)
      .mockImplementationOnce(async () => third.promise));
    render(
      <ProfileConsentPanel
        client={owner.client}
        locale="en"
        profileId={PROFILE_A}
        readAvailable
      />,
    );

    fireEvent.click(screen.getByRole("button", {name: "Show consent status"}));
    first.resolve(consentList(PROFILE_A, []));
    expect(await screen.findByText("No consent purposes returned by Core.")).toBeVisible();

    fireEvent.click(screen.getByRole("button", {name: "Refresh consent status"}));
    expect(screen.getByText("Loading consent status…")).toBeVisible();
    second.reject(new Error("private backend detail"));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Consent status could not be loaded.",
    );
    expect(document.body.textContent).not.toContain("private backend detail");

    fireEvent.click(screen.getByRole("button", {name: "Try again"}));
    third.resolve(consentList(PROFILE_A, [consent("face", "granted")]));
    expect(await screen.findByText("Face recognition")).toBeVisible();
  });

  it("fences close/reopen and out-of-order refresh results", async () => {
    const closedRequest = deferred<ConsentList>();
    const reopenedRequest = deferred<ConsentList>();
    const oldRefresh = deferred<ConsentList>();
    const newRefresh = deferred<ConsentList>();
    const owner = harness(vi.fn()
      .mockImplementationOnce(async () => closedRequest.promise)
      .mockImplementationOnce(async () => reopenedRequest.promise)
      .mockImplementationOnce(async () => oldRefresh.promise)
      .mockImplementationOnce(async () => newRefresh.promise));
    render(
      <ProfileConsentPanel
        client={owner.client}
        locale="en"
        profileId={PROFILE_A}
        readAvailable
      />,
    );

    const disclosure = screen.getByRole("button", {name: "Show consent status"});
    fireEvent.click(disclosure);
    fireEvent.click(disclosure);
    expect(disclosure).toHaveAttribute("aria-expanded", "false");
    closedRequest.resolve(consentList(PROFILE_A, [consent("face", "granted")]));
    await act(async () => undefined);
    expect(screen.queryByText("Face recognition")).not.toBeInTheDocument();

    fireEvent.click(disclosure);
    expect(owner.profileConsents).toHaveBeenCalledTimes(2);
    reopenedRequest.resolve(consentList(PROFILE_A, [consent("voice", "granted")]));
    expect(await screen.findByText("Voice recognition")).toBeVisible();

    const refresh = screen.getByRole("button", {name: "Refresh consent status"});
    fireEvent.click(refresh);
    expect(screen.queryByText("Voice recognition")).not.toBeInTheDocument();
    fireEvent.click(refresh);
    newRefresh.resolve(consentList(PROFILE_A, [consent("web_search", "granted")]));
    expect(await screen.findByText("Web search")).toBeVisible();
    oldRefresh.resolve(consentList(PROFILE_A, [consent("personalization", "granted")]));
    await act(async () => undefined);
    expect(screen.queryByText("Personalization")).not.toBeInTheDocument();
    expect(screen.getByText("Web search")).toBeVisible();
  });

  it("clears protected state across profile, client, session, logout, and unmount changes", async () => {
    const oldProfile = deferred<ConsentList>();
    const newProfile = deferred<ConsentList>();
    const oldOwner = harness(async () => oldProfile.promise);
    const newOwner = harness(async () => newProfile.promise);
    const view = render(
      <ProfileConsentPanel
        client={oldOwner.client}
        locale="en"
        profileId={PROFILE_A}
        readAvailable
      />,
    );
    fireEvent.click(screen.getByRole("button", {name: "Show consent status"}));

    view.rerender(
      <ProfileConsentPanel
        client={newOwner.client}
        locale="en"
        profileId={PROFILE_B}
        readAvailable
      />,
    );
    expect(screen.getByRole("button", {name: "Show consent status"})).toHaveAttribute(
      "aria-expanded",
      "false",
    );
    oldProfile.resolve(consentList(PROFILE_A, [consent("face", "granted")]));
    await act(async () => undefined);
    expect(screen.queryByText("Face recognition")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", {name: "Show consent status"}));
    newProfile.resolve(consentList(PROFILE_B, [consent("voice", "granted")]));
    expect(await screen.findByText("Voice recognition")).toBeVisible();

    act(() => newOwner.publishSession());
    expect(screen.queryByText("Voice recognition")).not.toBeInTheDocument();
    expect(screen.getByRole("button", {name: "Show consent status"})).toHaveAttribute(
      "aria-expanded",
      "false",
    );

    newOwner.setAuthenticated(false);
    act(() => newOwner.publishSession());
    expect(screen.getByText("Consent status is unavailable for this profile.")).toBeVisible();
    view.unmount();
    expect(document.body.textContent).not.toContain("Voice recognition");
  });

  it("does not invoke unsupported or unauthenticated readers", async () => {
    const owner = harness(async () => consentList(PROFILE_A, []));
    const first = render(
      <ProfileConsentPanel
        client={owner.client}
        locale="en"
        profileId={PROFILE_A}
        readAvailable={false}
      />,
    );
    expect(screen.getByText("Consent status is unavailable for this profile.")).toBeVisible();
    expect(owner.profileConsents).not.toHaveBeenCalled();
    first.unmount();

    const missingMethod = render(
      <ProfileConsentPanel
        client={null}
        locale="en"
        profileId={PROFILE_A}
        readAvailable
      />,
    );
    expect(screen.getByText("Consent status is unavailable for this profile.")).toBeVisible();
    expect(owner.profileConsents).not.toHaveBeenCalled();
    missingMethod.unmount();

    owner.setAuthenticated(false);
    render(
      <ProfileConsentPanel
        client={owner.client}
        locale="en"
        profileId={PROFILE_A}
        readAvailable
      />,
    );
    expect(screen.getByText("Consent status is unavailable for this profile.")).toBeVisible();
    expect(owner.profileConsents).not.toHaveBeenCalled();
  });

  it("does not publish a pending result after unmount", async () => {
    const pending = deferred<ConsentList>();
    const owner = harness(async () => pending.promise);
    const view = render(
      <ProfileConsentPanel
        client={owner.client}
        locale="en"
        profileId={PROFILE_A}
        readAvailable
      />,
    );
    fireEvent.click(screen.getByRole("button", {name: "Show consent status"}));
    view.unmount();

    await act(async () => {
      pending.resolve(consentList(PROFILE_A, [consent("face", "granted")]));
      await pending.promise;
      await Promise.resolve();
    });
    expect(document.body.textContent).not.toContain("Face recognition");
  });
});
