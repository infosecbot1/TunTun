import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import {afterEach, describe, expect, it, vi} from "vitest";

import {AdminRoot} from "./admin-root";
import {
  createAdminApiClient,
  type AdminApiClient,
  type FetchLike,
  type LoopbackSessionView,
} from "./api/owner-console-client";

afterEach(() => {
  cleanup();
});

function rootClient(overrides: Partial<AdminApiClient> = {}): AdminApiClient {
  return {
    activatePrivacyShield: vi.fn(),
    authorityFreshMs: vi.fn(() => 60_000),
    backupPage: vi.fn(),
    capabilities: vi.fn().mockRejectedValue(new Error("unavailable")),
    clearSession: vi.fn(),
    completeStepUp: vi.fn(),
    downloadOneTime: vi.fn(),
    isAuthenticated: vi.fn(() => false),
    loginWithPasskey: vi.fn(),
    logout: vi.fn(),
    mutate: vi.fn(),
    read: vi.fn(),
    searchOwnerConsole: vi.fn(),
    sessionRevision: vi.fn(() => 0),
    subscribeSessionChanges: vi.fn(() => () => {}),
    subscribeStatusEvents: vi.fn(() => () => {}),
    ...overrides,
  } as AdminApiClient;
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

function jsonResponse(status: number, value: unknown, nonce?: string): Response {
  return new Response(canonicalJson(value), {
    status,
    headers: {
      "Cache-Control": "no-store",
      "Content-Type": "application/json",
      ...(nonce === undefined ? {} : {"DPoP-Nonce": nonce}),
    },
  });
}

function session(marker = "t"): LoopbackSessionView {
  return {
    absolute_expires_at: "2026-09-20T10:00:00Z",
    access_mode: "loopback",
    csrf_token: null,
    idle_expires_at: "2026-09-20T09:30:00Z",
    loopback_token: marker.repeat(43),
    proof_nonce: "n".repeat(43),
  };
}

function passkeyOptions() {
  return {
    expires_at: "2026-09-20T09:05:00Z",
    public_key_options_json_b64: btoa(
      JSON.stringify({
        allowCredentials: [{id: "AQIDBA", type: "public-key"}],
        challenge: "BQYHCA",
        rpId: "127.0.0.1",
        userVerification: "required",
      }),
    )
      .replaceAll("+", "-")
      .replaceAll("/", "_")
      .replace(/=+$/u, ""),
  };
}

function credential(): PublicKeyCredential {
  const bytes = (values: number[]) => new Uint8Array(values).buffer;
  return {
    rawId: bytes([1, 2, 3, 4]),
    response: {
      authenticatorData: bytes([5, 6, 7]),
      clientDataJSON: bytes([8, 9, 10]),
      signature: bytes([11, 12, 13]),
      userHandle: null,
    },
    type: "public-key",
  } as unknown as PublicKeyCredential;
}

function syntheticFetch(
  overrides: (url: string) => Response | Promise<Response> | undefined = () =>
    undefined,
): FetchLike {
  let nonceIndex = 0;
  return vi.fn(async (input) => {
    const url = String(input);
    const overridden = overrides(url);
    if (overridden !== undefined) return overridden;
    nonceIndex += 1;
    const nonce = String.fromCharCode(111 + (nonceIndex % 10)).repeat(43);
    if (url.endsWith("/api/v1/capabilities")) {
      return jsonResponse(
        200,
        {
          access_mode: "loopback",
          event_stream_paths: [],
          feature_manifest_available: false,
          generated_at: "2026-09-20T09:00:00Z",
          lan_https_available: false,
          mutation_paths: [],
          owner_search_available: false,
          read_paths: [
            "/api/v1/capabilities",
            "/api/v1/overview",
            "/api/v1/privacy",
          ],
        },
        nonce,
      );
    }
    if (url.endsWith("/api/v1/overview")) {
      return jsonResponse(
        200,
        {
          active_profile_count: 0,
          consent_health: "current",
          generated_at: "2026-09-20T09:00:00Z",
          pending_operation_count: 0,
          profile_count: 0,
        },
        nonce,
      );
    }
    if (url.endsWith("/api/v1/privacy")) {
      return jsonResponse(
        200,
        {
          edge_acknowledged: false,
          local_authority_closed: false,
          missing_acknowledgements: [],
          privacy_effects: [],
          state: "inactive",
          updated_at: "2026-09-20T09:00:00Z",
        },
        nonce,
      );
    }
    throw new Error(`unexpected URL ${url}`);
  });
}

function realClient(options: {
  fetch?: FetchLike;
  initialSession?: LoopbackSessionView;
} = {}) {
  return createAdminApiClient({
    baseOrigin: "http://127.0.0.1:4173",
    fetch: options.fetch ?? syntheticFetch(),
    initialSession: options.initialSession,
    signProof: async () => "proof.signature",
  });
}

describe("AdminRoot", () => {
  it("renders a memory-only sign-in shell before reading owner data", () => {
    const client = rootClient();

    render(<AdminRoot client={client} initialLocale="en" />);

    expect(screen.getByRole("heading", {name: "Sign in"})).toBeVisible();
    expect(screen.getByRole("button", {name: "Use owner passkey"})).toBeVisible();
    expect(client.read).not.toHaveBeenCalled();
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);
  });

  it("logs out by clearing the memory session and returning to sign-in", async () => {
    const client = rootClient({
      isAuthenticated: vi.fn(() => true),
      read: vi.fn().mockRejectedValue(new Error("unavailable")),
    });

    render(<AdminRoot client={client} initialLocale="en" />);

    await screen.findByRole("heading", {name: "Tuntun owner console"});
    screen.getByRole("button", {name: "Log out"}).click();

    await waitFor(() => {
      expect(client.logout).toHaveBeenCalledOnce();
    });
    expect(screen.getByRole("heading", {name: "Sign in"})).toBeVisible();
  });

  it("follows browser language and lets the owner switch languages without storage", async () => {
    let authenticated = false;
    const client = rootClient({
      isAuthenticated: vi.fn(() => authenticated),
      loginWithPasskey: vi.fn().mockImplementation(async () => {
        authenticated = true;
      }),
      read: vi.fn().mockRejectedValue(new Error("unavailable")),
    });

    Object.defineProperty(window.navigator, "language", {
      configurable: true,
      value: "hi-IN",
    });
    Object.defineProperty(window.navigator, "languages", {
      configurable: true,
      value: ["hi-IN", "en-US"],
    });

    render(<AdminRoot client={client} />);

    expect(document.documentElement.lang).toBe("hi");
    expect(
      screen.getByRole("button", {name: "मालिक पासकी का उपयोग करें"}),
    ).toBeVisible();

    fireEvent.change(screen.getByLabelText("भाषा"), {target: {value: "en"}});
    expect(document.documentElement.lang).toBe("en");
    expect(screen.getByRole("button", {name: "Use owner passkey"})).toBeVisible();

    fireEvent.change(screen.getByLabelText("Language"), {target: {value: "hi"}});
    screen.getByRole("button", {name: "मालिक पासकी का उपयोग करें"}).click();

    await screen.findByRole("heading", {name: "टुनटुन मालिक कंसोल"});
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);
  });

  it("unmounts protected state when the real client publishes authentication loss", async () => {
    const client = realClient({initialSession: session()});

    render(<AdminRoot client={client} initialLocale="en" />);

    expect(
      await screen.findByRole("heading", {name: "Tuntun owner console"}),
    ).toBeVisible();
    await act(async () => client.clearSession());

    expect(screen.getByRole("heading", {name: "Sign in"})).toBeVisible();
    expect(
      screen.queryByRole("heading", {name: "Tuntun owner console"}),
    ).toBeNull();
  });

  it("remounts protected state on a same-facade real session replacement", async () => {
    Object.defineProperty(window.navigator, "credentials", {
      configurable: true,
      value: {get: vi.fn().mockResolvedValue(credential())},
    });
    const fetchImpl = syntheticFetch((url) => {
      if (url.endsWith("/api/v1/auth/login/passkey/options")) {
        return jsonResponse(200, passkeyOptions());
      }
      if (url.endsWith("/api/v1/auth/login/passkey/verify")) {
        return jsonResponse(200, session("u"));
      }
      return undefined;
    });
    const client = realClient({fetch: fetchImpl, initialSession: session()});

    render(<AdminRoot client={client} initialLocale="en" />);

    const search = await screen.findByRole("searchbox");
    fireEvent.change(search, {target: {value: "private query"}});
    expect(search).toHaveValue("private query");

    await act(async () => client.loginWithPasskey());

    expect(await screen.findByRole("searchbox")).toHaveValue("");
    expect(client.sessionRevision()).toBe(1);
  });

  it("keeps late same-facade login A signed out after B logs out and permits login C", async () => {
    Object.defineProperty(window.navigator, "credentials", {
      configurable: true,
      value: {get: vi.fn().mockResolvedValue(credential())},
    });
    const loginAVerification = deferred<Response>();
    const loginAVerificationDispatched = deferred<void>();
    let verificationCount = 0;
    const fetchImpl = syntheticFetch((url) => {
      if (url.endsWith("/api/v1/auth/login/passkey/options")) {
        return jsonResponse(200, passkeyOptions());
      }
      if (url.endsWith("/api/v1/auth/login/passkey/verify")) {
        verificationCount += 1;
        if (verificationCount === 1) {
          loginAVerificationDispatched.resolve();
          return loginAVerification.promise;
        }
        return jsonResponse(200, session(verificationCount === 2 ? "u" : "v"));
      }
      if (url.endsWith("/api/v1/auth/logout")) {
        return new Response(null, {
          status: 204,
          headers: {
            "Cache-Control": "no-store",
            "DPoP-Nonce": "z".repeat(43),
          },
        });
      }
      return undefined;
    });
    const client = realClient({fetch: fetchImpl});

    render(<AdminRoot client={client} initialLocale="en" />);

    fireEvent.click(screen.getByRole("button", {name: "Use owner passkey"}));
    await loginAVerificationDispatched.promise;
    await act(async () => client.loginWithPasskey());
    expect(
      await screen.findByRole("heading", {name: "Tuntun owner console"}),
    ).toBeVisible();

    fireEvent.click(screen.getByRole("button", {name: "Log out"}));
    expect(screen.getByRole("heading", {name: "Sign in"})).toBeVisible();
    await waitFor(() => expect(client.isAuthenticated()).toBe(false));

    loginAVerification.resolve(jsonResponse(200, session()));
    await waitFor(() => {
      expect(client.isAuthenticated()).toBe(false);
      expect(
        screen.getByRole("button", {name: "Use owner passkey"}),
      ).toBeEnabled();
    });

    fireEvent.click(screen.getByRole("button", {name: "Use owner passkey"}));
    expect(
      await screen.findByRole("heading", {name: "Tuntun owner console"}),
    ).toBeVisible();
    expect(client.isAuthenticated()).toBe(true);
  });

  it("does not let an obsolete real-client login completion revive a replacement client", async () => {
    Object.defineProperty(window.navigator, "credentials", {
      configurable: true,
      value: {get: vi.fn().mockResolvedValue(credential())},
    });
    const oldVerify = deferred<Response>();
    const oldFetch = syntheticFetch((url) => {
      if (url.endsWith("/api/v1/auth/login/passkey/options")) {
        return jsonResponse(200, passkeyOptions());
      }
      if (url.endsWith("/api/v1/auth/login/passkey/verify")) {
        return oldVerify.promise;
      }
      return undefined;
    });
    const oldClient = realClient({fetch: oldFetch});
    const replacementClient = realClient();
    const view = render(<AdminRoot client={oldClient} initialLocale="en" />);

    screen.getByRole("button", {name: "Use owner passkey"}).click();
    await waitFor(() => expect(oldFetch).toHaveBeenCalledTimes(2));
    view.rerender(
      <AdminRoot client={replacementClient} initialLocale="en" />,
    );
    oldVerify.resolve(jsonResponse(200, session("u")));
    await waitFor(() => expect(oldClient.isAuthenticated()).toBe(true));

    expect(screen.getByRole("heading", {name: "Sign in"})).toBeVisible();
    expect(replacementClient.isAuthenticated()).toBe(false);
  });

  it("hides protected state before logout settles and ignores its obsolete completion", async () => {
    const oldLogout = deferred<Response>();
    const oldClient = realClient({
      fetch: syntheticFetch((url) => {
        if (url.endsWith("/api/v1/auth/logout")) return oldLogout.promise;
        return undefined;
      }),
      initialSession: session(),
    });
    const replacementClient = realClient({
      initialSession: session("u"),
    });
    const view = render(<AdminRoot client={oldClient} initialLocale="en" />);

    await screen.findByRole("heading", {name: "Tuntun owner console"});
    fireEvent.click(screen.getByRole("button", {name: "Log out"}));
    expect(screen.getByRole("heading", {name: "Sign in"})).toBeVisible();

    view.rerender(
      <AdminRoot client={replacementClient} initialLocale="en" />,
    );
    expect(
      await screen.findByRole("heading", {name: "Tuntun owner console"}),
    ).toBeVisible();

    oldLogout.resolve(
      new Response(null, {
        status: 204,
        headers: {
          "Cache-Control": "no-store",
          "DPoP-Nonce": "z".repeat(43),
        },
      }),
    );
    await waitFor(() => expect(oldClient.isAuthenticated()).toBe(false));

    expect(
      screen.getByRole("heading", {name: "Tuntun owner console"}),
    ).toBeVisible();
    expect(replacementClient.isAuthenticated()).toBe(true);
  });
});
