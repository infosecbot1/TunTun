import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import {afterEach, describe, expect, it, vi} from "vitest";
import {App, type OwnerConsoleSnapshot} from "./app";

afterEach(() => {
  cleanup();
  window.history.replaceState(null, "", "/");
});

const connectedSnapshot: OwnerConsoleSnapshot = {
  observedAt: "2026-09-04T08:00:00Z",
  validUntil: "2026-09-04T08:01:00Z",
  microphone: "wake_phrase_only",
  reachy: "stop_all_ready",
  cloud: "outbound_only",
  privacy: "basic_guard",
  timer: "ready",
  system: "lan_only",
};

describe("App", () => {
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

  it("shows only backend-confirmed Privacy Shield state", async () => {
    const activatePrivacyShield = vi.fn().mockResolvedValue({
      ...connectedSnapshot,
      microphone: "muted",
      cloud: "blocked",
      privacy: "shield_active",
    } satisfies OwnerConsoleSnapshot);
    render(
      <App
        initialSnapshot={connectedSnapshot}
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
      ...connectedSnapshot,
      privacy: "shield_active",
    } satisfies OwnerConsoleSnapshot);
    render(
      <App
        initialSnapshot={connectedSnapshot}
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
