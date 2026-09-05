import {cleanup, fireEvent, render, screen, waitFor} from "@testing-library/react";
import {afterEach, describe, expect, it, vi} from "vitest";

import {AdminRoot} from "./admin-root";
import type {AdminApiClient} from "./api/owner-console-client";

afterEach(() => {
  cleanup();
});

function rootClient(overrides: Partial<AdminApiClient> = {}): AdminApiClient {
  return {
    activatePrivacyShield: vi.fn(),
    clearSession: vi.fn(),
    completeStepUp: vi.fn(),
    downloadOneTime: vi.fn(),
    isAuthenticated: vi.fn(() => false),
    loginWithPasskey: vi.fn(),
    logout: vi.fn(),
    mutate: vi.fn(),
    read: vi.fn(),
    subscribeStatusEvents: vi.fn(() => () => {}),
    ...overrides,
  } as AdminApiClient;
}

describe("AdminRoot", () => {
  it("renders a memory-only sign-in shell before reading owner data", () => {
    const client = rootClient();

    render(<AdminRoot client={client} />);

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

    render(<AdminRoot client={client} />);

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
});
