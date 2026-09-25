import {act, cleanup, fireEvent, render, screen, waitFor, within} from "@testing-library/react";
import {StrictMode} from "react";
import {afterEach, beforeEach, describe, expect, it, vi} from "vitest";

import type {StepUpRequired} from "./api/owner-console-client";
import {
  ProfileLifecyclePanel,
  type ProfileLifecycleClient,
  type ProfileLifecyclePanelProps,
} from "./profile-lifecycle";

const PROFILE_ID = "11111111-1111-4111-8111-111111111111";
const OPERATION_ID = "22222222-2222-4222-8222-222222222222";
const TOKEN = "download_token_000000000000000001";
const exactLabel = "Cafe\u0301  किरण";
const prepared = {
  code: "step_up_required" as const,
  display_text: "Delete <img src=x onerror=alert(1)> only after review",
  idempotency_key: "33333333-3333-4333-8333-333333333333",
  prepared_mutation_id: "44444444-4444-4444-8444-444444444444",
  required_assurance: "passkey_verified" as const,
};

const firstPage = {
  next_cursor: "cursor-two",
  profiles: [
    {
      active: true,
      consent_health: "ok" as const,
      display_label: exactLabel,
      profile_class: "adult" as const,
      profile_id: PROFILE_ID,
      updated_at: "2026-09-20T00:00:00Z",
    },
  ],
};

type Harness = {
  client: ProfileLifecycleClient;
  completeStepUp: ReturnType<typeof vi.fn>;
  downloadOneTime: ReturnType<typeof vi.fn>;
  mutate: ReturnType<typeof vi.fn>;
  profilePage: ReturnType<typeof vi.fn>;
  publishSession: () => void;
  setAuthenticated: (value: boolean) => void;
};

function deferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((resolvePromise, rejectPromise) => {
    resolve = resolvePromise;
    reject = rejectPromise;
  });
  return {promise, reject, resolve};
}

function createHarness(
  mutateImplementation: (
    request: unknown,
    stepUp: (required: StepUpRequired) => Promise<string>,
  ) => Promise<unknown>,
): Harness {
  let authenticated = true;
  let revision = 7;
  let sessionListener: ((revision: number) => void) | undefined;
  const completeStepUp = vi.fn(async () => "grant-for-this-operation");
  const downloadOneTime = vi.fn(async (_token: string, options?: {signal?: AbortSignal}) => {
    if (options?.signal?.aborted) throw options.signal.reason;
    return {
      bytes: new Uint8Array([9, 8, 7]),
      filename: "profile-export.ttbk",
      mediaType: "application/octet-stream" as const,
    };
  });
  const mutate = vi.fn(mutateImplementation);
  const profilePage = vi.fn(async () => firstPage);
  return {
    client: {
      completeStepUp,
      downloadOneTime,
      isAuthenticated: () => authenticated,
      mutate: mutate as ProfileLifecycleClient["mutate"],
      profilePage,
      sessionRevision: () => revision,
      subscribeSessionChanges: (listener) => {
        sessionListener = listener;
        return () => {
          if (sessionListener === listener) sessionListener = undefined;
        };
      },
    },
    completeStepUp,
    downloadOneTime,
    mutate,
    profilePage,
    publishSession: () => {
      revision += 1;
      sessionListener?.(revision);
    },
    setAuthenticated: (value) => {
      authenticated = value;
    },
  };
}

function props(
  harness: Harness,
  overrides: Partial<ProfileLifecyclePanelProps> = {},
): ProfileLifecyclePanelProps {
  return {
    actionAuthorityFresh: () => true,
    client: harness.client,
    deleteAvailable: true,
    exportAvailable: true,
    initialProfiles: firstPage,
    invalidationSignal: new AbortController().signal,
    locale: "en",
    onBusyChange: vi.fn(),
    onMutationComplete: vi.fn(),
    privacyBlocked: false,
    ...overrides,
  };
}

async function openAndConfirm(
  action: "Delete profile" | "Export encrypted copy",
  label = exactLabel,
) {
  fireEvent.click(screen.getByRole("button", {name: action}));
  const dialog = screen.getByRole("dialog");
  const input = within(dialog).getByRole("textbox", {
    name: "Type the exact profile label",
  });
  fireEvent.change(input, {target: {value: label}});
  return dialog;
}

describe("ProfileLifecyclePanel", () => {
  const createObjectURL = vi.fn(() => "blob:profile-export");
  const revokeObjectURL = vi.fn();

  beforeEach(() => {
    createObjectURL.mockClear();
    revokeObjectURL.mockClear();
    Object.defineProperties(URL, {
      createObjectURL: {configurable: true, value: createObjectURL},
      revokeObjectURL: {configurable: true, value: revokeObjectURL},
    });
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("runs one prepared passkey export and reports browser handoff without retaining the token", async () => {
    const bytes = new Uint8Array([9, 8, 7]);
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    const harness = createHarness(async (_request, stepUp) => {
      await stepUp(prepared);
      return {expires_in_seconds: 60, one_time_token: TOKEN};
    });
    harness.downloadOneTime.mockResolvedValueOnce({
      bytes,
      filename: "profile-export.ttbk",
      mediaType: "application/octet-stream",
    });
    const onMutationComplete = vi.fn();
    const view = props(harness, {onMutationComplete});
    render(<ProfileLifecyclePanel {...view} />);

    expect(screen.getByRole("heading", {name: "Profile data"})).toBeVisible();
    const dialog = await openAndConfirm("Export encrypted copy");
    const prepare = within(dialog).getByRole("button", {name: "Prepare encrypted export"});
    fireEvent.click(prepare);
    fireEvent.click(prepare);

    expect(harness.mutate).toHaveBeenCalledOnce();
    expect(await within(dialog).findByText(prepared.display_text)).toBeVisible();
    expect(within(dialog).queryByRole("img")).not.toBeInTheDocument();
    fireEvent.click(within(dialog).getByRole("button", {name: "Verify passkey and continue"}));

    await waitFor(() => expect(harness.completeStepUp).toHaveBeenCalledOnce());
    await waitFor(() => expect(harness.downloadOneTime).toHaveBeenCalledOnce());
    expect(harness.downloadOneTime).toHaveBeenCalledWith(
      TOKEN,
      expect.objectContaining({signal: expect.any(AbortSignal)}),
    );
    expect(bytes).toEqual(new Uint8Array([0, 0, 0]));
    expect(onMutationComplete).toHaveBeenCalledWith("export");
    expect(document.body.textContent).not.toContain(TOKEN);

    fireEvent.click(await within(dialog).findByRole("button", {name: "Save encrypted copy"}));
    expect(click).toHaveBeenCalledOnce();
    await waitFor(() =>
      expect(screen.getByRole("status")).toHaveTextContent(
        "Download requested — check your browser.",
      ),
    );
    expect(screen.queryByText(/Saved/u)).not.toBeInTheDocument();
  });

  it("publishes deletion only after this operation releases its prepared passkey grant", async () => {
    const harness = createHarness(async (_request, stepUp) => {
      await stepUp(prepared);
      return {operation_id: OPERATION_ID, state: "executed"};
    });
    const onMutationComplete = vi.fn();
    render(<ProfileLifecyclePanel {...props(harness, {onMutationComplete})} />);

    const dialog = await openAndConfirm("Delete profile");
    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare profile deletion"}));
    fireEvent.click(await within(dialog).findByRole("button", {name: "Verify passkey and continue"}));

    await waitFor(() => expect(onMutationComplete).toHaveBeenCalledWith("delete"));
    expect(screen.getByRole("status")).toHaveTextContent("Profile deletion completed.");
  });

  it("rejects a direct result that bypasses the operation challenge and grant release", async () => {
    const harness = createHarness(async () => ({
      operation_id: OPERATION_ID,
      state: "executed",
    }));
    const onMutationComplete = vi.fn();
    render(<ProfileLifecyclePanel {...props(harness, {onMutationComplete})} />);

    const dialog = await openAndConfirm("Delete profile");
    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare profile deletion"}));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "failed before execution",
    );
    expect(onMutationComplete).not.toHaveBeenCalled();
    expect(harness.completeStepUp).not.toHaveBeenCalled();
  });

  it("rejects weaker-than-passkey prepared assurance", async () => {
    const harness = createHarness(async (_request, stepUp) => {
      await stepUp({...prepared, required_assurance: "confirmed"});
      return {operation_id: OPERATION_ID, state: "executed"};
    });
    render(<ProfileLifecyclePanel {...props(harness)} />);

    const dialog = await openAndConfirm("Delete profile");
    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare profile deletion"}));

    expect(await screen.findByRole("alert")).toHaveTextContent("failed before execution");
    expect(harness.completeStepUp).not.toHaveBeenCalled();
  });

  it("requires byte-for-byte labels including combining characters and whitespace", async () => {
    const harness = createHarness(async () => ({}));
    render(<ProfileLifecyclePanel {...props(harness)} />);
    const dialog = await openAndConfirm("Delete profile");
    const input = within(dialog).getByRole("textbox", {name: "Type the exact profile label"});
    const prepare = within(dialog).getByRole("button", {name: "Prepare profile deletion"});

    fireEvent.change(input, {target: {value: "Café किरण"}});
    expect(prepare).toBeDisabled();
    fireEvent.change(input, {target: {value: ` ${exactLabel} `}});
    expect(prepare).toBeDisabled();
    fireEvent.change(input, {target: {value: exactLabel}});
    expect(prepare).toBeEnabled();
  });

  it("pages with cursor fidelity and clears an open selection on First, Back, and Next", async () => {
    const secondPage = {
      next_cursor: null,
      profiles: [{...firstPage.profiles[0], display_label: "दूसरा", profile_id: OPERATION_ID}],
    };
    const harness = createHarness(async () => ({}));
    harness.profilePage
      .mockResolvedValueOnce(secondPage)
      .mockResolvedValueOnce(firstPage)
      .mockResolvedValueOnce(secondPage)
      .mockResolvedValueOnce(firstPage);
    render(<ProfileLifecyclePanel {...props(harness)} />);

    await openAndConfirm("Export encrypted copy");
    fireEvent.click(screen.getByRole("button", {name: "Next"}));
    await waitFor(() => expect(harness.profilePage).toHaveBeenCalledWith("cursor-two"));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(await screen.findByText("दूसरा")).toBeVisible();
    fireEvent.click(screen.getByRole("button", {name: "Back"}));
    await waitFor(() => expect(harness.profilePage).toHaveBeenCalledWith(null));
    fireEvent.click(screen.getByRole("button", {name: "Next"}));
    await screen.findByText("दूसरा");
    fireEvent.click(screen.getByRole("button", {name: "First"}));
    await waitFor(() => expect(harness.profilePage).toHaveBeenLastCalledWith(null));
  });

  it("distinguishes an unavailable profile source from an empty household", () => {
    const harness = createHarness(async () => ({}));
    const {unmount} = render(
      <ProfileLifecyclePanel {...props(harness, {client: null, initialProfiles: undefined})} />,
    );
    expect(screen.getByText(/Profile data is unavailable/u)).toBeVisible();

    unmount();
    render(
      <ProfileLifecyclePanel
        {...props(harness, {initialProfiles: {next_cursor: null, profiles: []}})}
      />,
    );
    expect(screen.getByText("No profiles returned by Core.")).toBeVisible();
  });

  it("bounds opaque previous cursor history to 32 entries", async () => {
    const harness = createHarness(async () => ({}));
    harness.profilePage.mockImplementation(async (cursor?: string | null) => {
      const current = cursor === null || cursor === undefined
        ? 0
        : Number(cursor.replace("cursor-", ""));
      return {
        next_cursor: current < 33 ? `cursor-${current + 1}` : null,
        profiles: [{
          ...firstPage.profiles[0],
          display_label: `page-${current}`,
          profile_id: `${String(current).padStart(8, "0")}-1111-4111-8111-111111111111`,
        }],
      };
    });
    render(
      <ProfileLifecyclePanel
        {...props(harness, {
          initialProfiles: {...firstPage, next_cursor: "cursor-1"},
        })}
      />,
    );

    for (let index = 1; index <= 33; index += 1) {
      fireEvent.click(screen.getByRole("button", {name: "Next"}));
      await screen.findByText(`page-${index}`);
    }
    for (let index = 32; index >= 1; index -= 1) {
      fireEvent.click(screen.getByRole("button", {name: "Back"}));
      await screen.findByText(`page-${index}`);
    }

    expect(screen.getByRole("button", {name: "Back"})).toBeDisabled();
    expect(screen.getByRole("button", {name: "First"})).toBeEnabled();
  });

  it("invalidates stale work on same-facade session replacement and parent abort", async () => {
    let resolvePage: ((page: typeof firstPage) => void) | undefined;
    const harness = createHarness(async () => ({}));
    harness.profilePage.mockImplementationOnce(
      () => new Promise((resolve) => { resolvePage = resolve; }),
    );
    const controller = new AbortController();
    render(
      <ProfileLifecyclePanel
        {...props(harness, {initialProfiles: undefined, invalidationSignal: controller.signal})}
      />,
    );
    act(() => {
      harness.setAuthenticated(false);
      harness.publishSession();
      controller.abort();
      resolvePage?.(firstPage);
    });

    await waitFor(() => expect(screen.getByText(/unavailable/u)).toBeVisible());
    expect(screen.queryByText(exactLabel)).not.toBeInTheDocument();
  });

  it("aborts a scoped download and wipes a late artifact after freshness is lost", async () => {
    let fresh = true;
    let resolveDownload: ((artifact: {bytes: Uint8Array; filename: string; mediaType: "application/octet-stream"}) => void) | undefined;
    const bytes = new Uint8Array([4, 5, 6]);
    const harness = createHarness(async (_request, stepUp) => {
      await stepUp(prepared);
      return {expires_in_seconds: 60, one_time_token: TOKEN};
    });
    harness.downloadOneTime.mockImplementationOnce(
      () => new Promise((resolve) => { resolveDownload = resolve; }),
    );
    const initial = props(harness, {actionAuthorityFresh: () => fresh});
    const {rerender} = render(<ProfileLifecyclePanel {...initial} />);
    const dialog = await openAndConfirm("Export encrypted copy");
    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare encrypted export"}));
    fireEvent.click(await within(dialog).findByRole("button", {name: "Verify passkey and continue"}));
    await waitFor(() => expect(harness.downloadOneTime).toHaveBeenCalledOnce());
    const downloadSignal = harness.downloadOneTime.mock.calls[0][1].signal as AbortSignal;

    fresh = false;
    rerender(<ProfileLifecyclePanel {...initial} />);
    expect(downloadSignal.aborted).toBe(true);
    await act(async () => {
      resolveDownload?.({bytes, filename: "profile-export.ttbk", mediaType: "application/octet-stream"});
      await Promise.resolve();
    });
    expect(bytes).toEqual(new Uint8Array([0, 0, 0]));
    expect(createObjectURL).not.toHaveBeenCalled();
  });

  it("suppresses a passkey completion after freshness is lost", async () => {
    let fresh = true;
    let resolvePasskey: ((grant: string) => void) | undefined;
    const harness = createHarness(async (_request, stepUp) => {
      await stepUp(prepared);
      return {operation_id: OPERATION_ID, state: "executed"};
    });
    harness.completeStepUp.mockImplementationOnce(
      () => new Promise((resolve) => { resolvePasskey = resolve; }),
    );
    const onMutationComplete = vi.fn();
    const initial = props(harness, {
      actionAuthorityFresh: () => fresh,
      onMutationComplete,
    });
    const {rerender} = render(<ProfileLifecyclePanel {...initial} />);
    const dialog = await openAndConfirm("Delete profile");
    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare profile deletion"}));
    fireEvent.click(await within(dialog).findByRole("button", {name: "Verify passkey and continue"}));
    await waitFor(() => expect(harness.completeStepUp).toHaveBeenCalledOnce());

    fresh = false;
    rerender(<ProfileLifecyclePanel {...initial} />);
    await act(async () => {
      resolvePasskey?.("late-grant");
      await Promise.resolve();
    });

    expect(onMutationComplete).not.toHaveBeenCalled();
    expect(screen.queryByText("Profile deletion completed.")).not.toBeInTheDocument();
  });

  it("rejects the prepared promise promptly when cancelled during an unresolved passkey", async () => {
    let preparedRejected = false;
    const neverSettles = new Promise<string>(() => undefined);
    const harness = createHarness(async (_request, stepUp) => {
      try {
        await stepUp(prepared);
      } catch {
        preparedRejected = true;
        throw new Error("prepared gate rejected");
      }
      return {operation_id: OPERATION_ID, state: "executed"};
    });
    harness.completeStepUp.mockReturnValueOnce(neverSettles);
    const onBusyChange = vi.fn();
    render(<ProfileLifecyclePanel {...props(harness, {onBusyChange})} />);
    const dialog = await openAndConfirm("Delete profile");
    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare profile deletion"}));
    fireEvent.click(await within(dialog).findByRole("button", {name: "Verify passkey and continue"}));
    await waitFor(() => expect(harness.completeStepUp).toHaveBeenCalledOnce());

    fireEvent.click(within(dialog).getByRole("button", {name: "Cancel"}));

    await waitFor(() => expect(preparedRejected).toBe(true));
    expect(onBusyChange).toHaveBeenNthCalledWith(1, true);
    expect(onBusyChange).toHaveBeenLastCalledWith(false);
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("revokes ready export instead of handing off after freshness expires without rerender", async () => {
    let fresh = true;
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    const harness = createHarness(async (_request, stepUp) => {
      await stepUp(prepared);
      return {expires_in_seconds: 60, one_time_token: TOKEN};
    });
    render(
      <ProfileLifecyclePanel
        {...props(harness, {actionAuthorityFresh: () => fresh})}
      />,
    );
    const dialog = await openAndConfirm("Export encrypted copy");
    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare encrypted export"}));
    fireEvent.click(await within(dialog).findByRole("button", {name: "Verify passkey and continue"}));
    const save = await within(dialog).findByRole("button", {name: "Save encrypted copy"});

    fresh = false;
    fireEvent.click(save);

    expect(click).not.toHaveBeenCalled();
    expect(revokeObjectURL).toHaveBeenCalledOnce();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("revokes ready export when its capability is removed", async () => {
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    const harness = createHarness(async (_request, stepUp) => {
      await stepUp(prepared);
      return {expires_in_seconds: 60, one_time_token: TOKEN};
    });
    const initial = props(harness);
    const {rerender} = render(<ProfileLifecyclePanel {...initial} />);
    const dialog = await openAndConfirm("Export encrypted copy");
    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare encrypted export"}));
    fireEvent.click(await within(dialog).findByRole("button", {name: "Verify passkey and continue"}));
    await within(dialog).findByRole("button", {name: "Save encrypted copy"});

    rerender(<ProfileLifecyclePanel {...initial} exportAvailable={false} />);

    expect(click).not.toHaveBeenCalled();
    expect(revokeObjectURL).toHaveBeenCalledOnce();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("settles the current delete when freshness is lost before its result", async () => {
    let fresh = true;
    let resolveMutation: ((result: unknown) => void) | undefined;
    const harness = createHarness(async (_request, stepUp) => {
      await stepUp(prepared);
      return new Promise((resolve) => { resolveMutation = resolve; });
    });
    const onBusyChange = vi.fn();
    const onMutationComplete = vi.fn();
    render(
      <ProfileLifecyclePanel
        {...props(harness, {
          actionAuthorityFresh: () => fresh,
          onBusyChange,
          onMutationComplete,
        })}
      />,
    );
    const dialog = await openAndConfirm("Delete profile");
    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare profile deletion"}));
    fireEvent.click(await within(dialog).findByRole("button", {name: "Verify passkey and continue"}));
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Executing"));

    fresh = false;
    await act(async () => {
      resolveMutation?.({operation_id: OPERATION_ID, state: "executed"});
      await Promise.resolve();
    });

    expect(onMutationComplete).not.toHaveBeenCalled();
    expect(onBusyChange).toHaveBeenLastCalledWith(false);
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("outcome is unconfirmed");
  });

  it("settles the current download and wipes late bytes after freshness loss without rerender", async () => {
    let fresh = true;
    let resolveDownload: ((artifact: {bytes: Uint8Array; filename: string; mediaType: "application/octet-stream"}) => void) | undefined;
    const bytes = new Uint8Array([7, 7, 7]);
    const harness = createHarness(async (_request, stepUp) => {
      await stepUp(prepared);
      return {expires_in_seconds: 60, one_time_token: TOKEN};
    });
    harness.downloadOneTime.mockImplementationOnce(
      () => new Promise((resolve) => { resolveDownload = resolve; }),
    );
    const onBusyChange = vi.fn();
    render(
      <ProfileLifecyclePanel
        {...props(harness, {
          actionAuthorityFresh: () => fresh,
          onBusyChange,
        })}
      />,
    );
    const dialog = await openAndConfirm("Export encrypted copy");
    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare encrypted export"}));
    fireEvent.click(await within(dialog).findByRole("button", {name: "Verify passkey and continue"}));
    await waitFor(() => expect(harness.downloadOneTime).toHaveBeenCalledOnce());

    fresh = false;
    await act(async () => {
      resolveDownload?.({bytes, filename: "profile-export.ttbk", mediaType: "application/octet-stream"});
      await Promise.resolve();
    });

    expect(bytes).toEqual(new Uint8Array([0, 0, 0]));
    expect(createObjectURL).not.toHaveBeenCalled();
    expect(onBusyChange).toHaveBeenLastCalledWith(false);
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("delivery did not complete");
  });

  it("does not publish delete completion after its callback invalidates ownership", async () => {
    const controller = new AbortController();
    const harness = createHarness(async (_request, stepUp) => {
      await stepUp(prepared);
      return {operation_id: OPERATION_ID, state: "executed"};
    });
    const onMutationComplete = vi.fn(() => controller.abort());
    render(
      <ProfileLifecyclePanel
        {...props(harness, {
          invalidationSignal: controller.signal,
          onMutationComplete,
        })}
      />,
    );
    const dialog = await openAndConfirm("Delete profile");
    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare profile deletion"}));
    fireEvent.click(await within(dialog).findByRole("button", {name: "Verify passkey and continue"}));

    await waitFor(() => expect(onMutationComplete).toHaveBeenCalledOnce());
    expect(screen.queryByText("Profile deletion completed.")).not.toBeInTheDocument();
    expect(harness.profilePage).not.toHaveBeenCalled();
  });

  it("reports an unconfirmed outcome when cancelled after grant release", async () => {
    let resolveMutation: ((result: unknown) => void) | undefined;
    const harness = createHarness(async (_request, stepUp) => {
      await stepUp(prepared);
      return new Promise((resolve) => { resolveMutation = resolve; });
    });
    const onMutationComplete = vi.fn();
    render(<ProfileLifecyclePanel {...props(harness, {onMutationComplete})} />);
    const dialog = await openAndConfirm("Delete profile");
    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare profile deletion"}));
    fireEvent.click(await within(dialog).findByRole("button", {name: "Verify passkey and continue"}));
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Executing"));
    fireEvent.click(within(dialog).getByRole("button", {name: "Cancel"}));

    expect(screen.getByRole("status")).toHaveTextContent("outcome is unconfirmed");
    await act(async () => {
      resolveMutation?.({operation_id: OPERATION_ID, state: "executed"});
      await Promise.resolve();
    });
    expect(onMutationComplete).not.toHaveBeenCalled();
  });

  it("does not let an obsolete delete completion clear a newer operation", async () => {
    let resolveMutation: ((result: unknown) => void) | undefined;
    const harness = createHarness(async (_request, stepUp) => {
      await stepUp(prepared);
      return new Promise((resolve) => { resolveMutation = resolve; });
    });
    const onMutationComplete = vi.fn();
    render(<ProfileLifecyclePanel {...props(harness, {onMutationComplete})} />);

    const deleteDialog = await openAndConfirm("Delete profile");
    fireEvent.click(within(deleteDialog).getByRole("button", {name: "Prepare profile deletion"}));
    fireEvent.click(await within(deleteDialog).findByRole("button", {name: "Verify passkey and continue"}));
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Executing"));
    fireEvent.click(within(deleteDialog).getByRole("button", {name: "Cancel"}));

    const exportDialog = await openAndConfirm("Export encrypted copy");
    await act(async () => {
      resolveMutation?.({operation_id: OPERATION_ID, state: "executed"});
      await Promise.resolve();
    });

    expect(exportDialog).toBeInTheDocument();
    expect(within(exportDialog).getByRole("textbox", {
      name: "Type the exact profile label",
    })).toHaveValue(exactLabel);
    expect(onMutationComplete).not.toHaveBeenCalled();
  });

  it("aborts the download and wipes late bytes on unmount", async () => {
    let resolveDownload: ((artifact: {bytes: Uint8Array; filename: string; mediaType: "application/octet-stream"}) => void) | undefined;
    const bytes = new Uint8Array([6, 6, 6]);
    const harness = createHarness(async (_request, stepUp) => {
      await stepUp(prepared);
      return {expires_in_seconds: 60, one_time_token: TOKEN};
    });
    harness.downloadOneTime.mockImplementationOnce(
      () => new Promise((resolve) => { resolveDownload = resolve; }),
    );
    const {unmount} = render(<ProfileLifecyclePanel {...props(harness)} />);
    const dialog = await openAndConfirm("Export encrypted copy");
    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare encrypted export"}));
    fireEvent.click(await within(dialog).findByRole("button", {name: "Verify passkey and continue"}));
    await waitFor(() => expect(harness.downloadOneTime).toHaveBeenCalledOnce());
    const signal = harness.downloadOneTime.mock.calls[0][1].signal as AbortSignal;

    unmount();
    expect(signal.aborted).toBe(true);
    await act(async () => {
      resolveDownload?.({bytes, filename: "profile-export.ttbk", mediaType: "application/octet-stream"});
      await Promise.resolve();
    });
    expect(bytes).toEqual(new Uint8Array([0, 0, 0]));
    expect(createObjectURL).not.toHaveBeenCalled();
  });

  it("revokes a ready link immediately when privacy state changes", async () => {
    const harness = createHarness(async (_request, stepUp) => {
      await stepUp(prepared);
      return {expires_in_seconds: 60, one_time_token: TOKEN};
    });
    const initial = props(harness);
    const {rerender} = render(<ProfileLifecyclePanel {...initial} />);
    const dialog = await openAndConfirm("Export encrypted copy");
    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare encrypted export"}));
    fireEvent.click(await within(dialog).findByRole("button", {name: "Verify passkey and continue"}));
    await within(dialog).findByRole("button", {name: "Save encrypted copy"});

    rerender(<ProfileLifecyclePanel {...initial} privacyBlocked />);
    expect(revokeObjectURL).toHaveBeenCalledOnce();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("never writes profile data to browser storage, history, or logs", async () => {
    const setItem = vi.spyOn(Storage.prototype, "setItem");
    const pushState = vi.spyOn(history, "pushState");
    const replaceState = vi.spyOn(history, "replaceState");
    const log = vi.spyOn(console, "log").mockImplementation(() => undefined);
    const harness = createHarness(async () => ({}));
    render(<ProfileLifecyclePanel {...props(harness)} />);

    const dialog = await openAndConfirm("Export encrypted copy");
    fireEvent.keyDown(dialog, {key: "Escape"});

    expect(setItem).not.toHaveBeenCalled();
    expect(pushState).not.toHaveBeenCalled();
    expect(replaceState).not.toHaveBeenCalled();
    expect(log).not.toHaveBeenCalled();
  });

  it("cancels before grant release, traps focus, restores focus, and supports Escape", async () => {
    const harness = createHarness(async (_request, stepUp) => {
      await stepUp(prepared);
      return {operation_id: OPERATION_ID, state: "executed"};
    });
    render(<ProfileLifecyclePanel {...props(harness)} />);
    const opener = screen.getByRole("button", {name: "Delete profile"});
    fireEvent.click(opener);
    const dialog = screen.getByRole("dialog");
    const input = within(dialog).getByRole("textbox", {name: "Type the exact profile label"});
    expect(input).toHaveFocus();
    fireEvent.keyDown(dialog, {key: "Tab", shiftKey: true});
    expect(within(dialog).getByRole("button", {name: "Cancel"})).toHaveFocus();
    fireEvent.keyDown(dialog, {key: "Tab"});
    expect(input).toHaveFocus();
    fireEvent.keyDown(dialog, {key: "Escape"});
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    await waitFor(() => expect(opener).toHaveFocus());

    const nextDialog = await openAndConfirm("Delete profile");
    fireEvent.click(within(nextDialog).getByRole("button", {name: "Prepare profile deletion"}));
    await within(nextDialog).findByText(prepared.display_text);
    fireEvent.click(within(nextDialog).getByRole("button", {name: "Cancel"}));
    expect(await screen.findByRole("status")).toHaveTextContent("Cancelled before execution.");
  });

  it("keeps actual focus inside the dialog through every operation stage", async () => {
    let beginPreparation: (() => void) | undefined;
    let resolvePasskey: ((grant: string) => void) | undefined;
    let resolveDownload: ((artifact: {bytes: Uint8Array; filename: string; mediaType: "application/octet-stream"}) => void) | undefined;
    const preparation = new Promise<void>((resolve) => { beginPreparation = resolve; });
    const harness = createHarness(async (_request, stepUp) => {
      await preparation;
      await stepUp(prepared);
      return {expires_in_seconds: 60, one_time_token: TOKEN};
    });
    harness.completeStepUp.mockImplementationOnce(
      () => new Promise((resolve) => { resolvePasskey = resolve; }),
    );
    harness.downloadOneTime.mockImplementationOnce(
      () => new Promise((resolve) => { resolveDownload = resolve; }),
    );
    render(<ProfileLifecyclePanel {...props(harness)} />);
    const dialog = await openAndConfirm("Export encrypted copy");
    const prepare = within(dialog).getByRole("button", {name: "Prepare encrypted export"});
    prepare.focus();
    fireEvent.click(prepare);
    await waitFor(() => expect(within(dialog).getByRole("button", {name: "Cancel"})).toHaveFocus());

    await act(async () => {
      beginPreparation?.();
      await Promise.resolve();
    });
    const verify = await within(dialog).findByRole("button", {name: "Verify passkey and continue"});
    expect(verify).toHaveFocus();
    fireEvent.click(verify);
    await waitFor(() => expect(within(dialog).getByRole("button", {name: "Cancel"})).toHaveFocus());

    await act(async () => {
      resolvePasskey?.("grant-for-this-operation");
      await Promise.resolve();
    });
    await waitFor(() => expect(harness.downloadOneTime).toHaveBeenCalledOnce());
    expect(within(dialog).getByRole("button", {name: "Cancel"})).toHaveFocus();

    await act(async () => {
      resolveDownload?.({
        bytes: new Uint8Array([1]),
        filename: "profile-export.ttbk",
        mediaType: "application/octet-stream",
      });
      await Promise.resolve();
    });
    const save = await within(dialog).findByRole("button", {name: "Save encrypted copy"});
    expect(save).toHaveFocus();
    fireEvent.keyDown(save, {key: "Tab"});
    expect(within(dialog).getByRole("button", {name: "Cancel"})).toHaveFocus();
    fireEvent.keyDown(document.activeElement as Element, {key: "Tab", shiftKey: true});
    expect(save).toHaveFocus();
    fireEvent.keyDown(save, {key: "Escape"});
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it.each(["empty", "failure"] as const)(
    "clears a continuation page and focuses its heading while the post-delete refresh ends in %s",
    async (outcome) => {
      const continuationLabel = "Continuation target";
      const continuationPage = {
        next_cursor: "cursor-three",
        profiles: [{
          ...firstPage.profiles[0],
          display_label: continuationLabel,
          profile_id: OPERATION_ID,
        }],
      };
      const oldFirstRequest = deferred<typeof firstPage>();
      const refresh = deferred<{next_cursor: null; profiles: []}>();
      const harness = createHarness(async (_request, stepUp) => {
        await stepUp(prepared);
        return {operation_id: OPERATION_ID, state: "executed"};
      });
      harness.profilePage
        .mockResolvedValueOnce(continuationPage)
        .mockImplementationOnce(() => oldFirstRequest.promise)
        .mockImplementationOnce(() => refresh.promise);
      render(<ProfileLifecyclePanel {...props(harness)} />);

      fireEvent.click(screen.getByRole("button", {name: "Next"}));
      expect(await screen.findByText(continuationLabel)).toBeVisible();
      fireEvent.click(screen.getByRole("button", {name: "First"}));
      await waitFor(() => expect(harness.profilePage).toHaveBeenCalledTimes(2));

      const dialog = await openAndConfirm("Delete profile", continuationLabel);
      fireEvent.click(within(dialog).getByRole("button", {name: "Prepare profile deletion"}));
      fireEvent.click(await within(dialog).findByRole("button", {name: "Verify passkey and continue"}));

      expect(await screen.findByText("Profile deletion completed.")).toBeVisible();
      await waitFor(() => expect(harness.profilePage).toHaveBeenCalledTimes(3));
      expect(harness.profilePage.mock.calls.map(([cursor]) => cursor)).toEqual([
        "cursor-two",
        null,
        null,
      ]);
      const heading = screen.getByRole("heading", {name: "Profile data"});
      expect(heading).toHaveFocus();
      expect(screen.queryByText(continuationLabel)).not.toBeInTheDocument();
      expect(screen.queryByRole("button", {name: "Delete profile"})).not.toBeInTheDocument();
      expect(screen.queryByRole("navigation", {name: "Profile pages"})).not.toBeInTheDocument();

      await act(async () => {
        oldFirstRequest.resolve(firstPage);
        await oldFirstRequest.promise;
      });
      expect(screen.queryByText(exactLabel)).not.toBeInTheDocument();
      expect(heading).toHaveFocus();

      await act(async () => {
        if (outcome === "empty") refresh.resolve({next_cursor: null, profiles: []});
        else refresh.reject(new Error("synthetic post-delete refresh failure"));
        await refresh.promise.catch(() => undefined);
      });
      if (outcome === "empty") {
        expect(screen.getByText("No profiles returned by Core.")).toBeVisible();
        const paging = screen.getByRole("navigation", {name: "Profile pages"});
        expect(within(paging).getByRole("button", {name: "First"})).toBeDisabled();
        expect(within(paging).getByRole("button", {name: "Back"})).toBeDisabled();
        expect(within(paging).getByRole("button", {name: "Next"})).toBeDisabled();
      } else {
        expect(screen.getByText(/Profile data is unavailable/u)).toBeVisible();
        expect(screen.queryByRole("navigation", {name: "Profile pages"})).not.toBeInTheDocument();
      }
      expect(screen.queryByText(continuationLabel)).not.toBeInTheDocument();
      expect(screen.queryByText(exactLabel)).not.toBeInTheDocument();
      expect(screen.queryByRole("button", {name: "Delete profile"})).not.toBeInTheDocument();
      expect(heading).toHaveFocus();
    },
  );

  it("restores focus after commit when cancelling while the opener is disabled", async () => {
    const preparation = deferred<void>();
    const harness = createHarness(async (_request, stepUp) => {
      await preparation.promise;
      await stepUp(prepared);
      return {operation_id: OPERATION_ID, state: "executed"};
    });
    render(<ProfileLifecyclePanel {...props(harness)} />);
    const opener = screen.getByRole("button", {name: "Delete profile"});
    const dialog = await openAndConfirm("Delete profile");
    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare profile deletion"}));
    expect(opener).toBeDisabled();
    fireEvent.click(within(dialog).getByRole("button", {name: "Cancel"}));

    await waitFor(() => expect(opener).toBeEnabled());
    expect(opener).toHaveFocus();
    await act(async () => preparation.resolve());
  });

  it("does not let a stale restoration steal focus from a newer dialog or user-selected control", async () => {
    const harness = createHarness(async () => ({}));
    render(<ProfileLifecyclePanel {...props(harness)} />);

    const firstDialog = await openAndConfirm("Delete profile");
    fireEvent.click(within(firstDialog).getByRole("button", {name: "Cancel"}));
    const exportOpener = screen.getByRole("button", {name: "Export encrypted copy"});
    fireEvent.click(exportOpener);
    const secondDialog = screen.getByRole("dialog");
    const input = within(secondDialog).getByRole("textbox", {
      name: "Type the exact profile label",
    });
    await act(async () => Promise.resolve());
    expect(input).toHaveFocus();

    const selectedControl = screen.getByRole("button", {name: "Next"});
    selectedControl.focus();
    fireEvent.click(within(secondDialog).getByRole("button", {name: "Cancel"}));
    expect(selectedControl).toHaveFocus();
    await act(async () => Promise.resolve());
    expect(selectedControl).toHaveFocus();
  });

  it("consumes the initial seed once when parent invalidation removes it after deletion", async () => {
    const refreshedPage = {
      next_cursor: null,
      profiles: [{...firstPage.profiles[0], display_label: "refreshed profile"}],
    };
    const harness = createHarness(async (_request, stepUp) => {
      await stepUp(prepared);
      return {operation_id: OPERATION_ID, state: "executed"};
    });
    harness.profilePage.mockResolvedValue(refreshedPage);
    const firstSignal = new AbortController();
    const base = props(harness, {invalidationSignal: firstSignal.signal});
    const view = {
      rerender: undefined as ReturnType<typeof render>["rerender"] | undefined,
    };
    const onMutationComplete = vi.fn(() => {
      view.rerender?.(
        <ProfileLifecyclePanel
          {...base}
          initialProfiles={undefined}
          onMutationComplete={onMutationComplete}
        />,
      );
    });
    const rendered = render(
      <ProfileLifecyclePanel {...base} onMutationComplete={onMutationComplete} />,
    );
    view.rerender = rendered.rerender;
    const dialog = await openAndConfirm("Delete profile");
    fireEvent.click(within(dialog).getByRole("button", {name: "Prepare profile deletion"}));
    fireEvent.click(await within(dialog).findByRole("button", {name: "Verify passkey and continue"}));

    expect(await screen.findByText("refreshed profile")).toBeVisible();
    expect(harness.profilePage).toHaveBeenCalledOnce();
    expect(harness.profilePage).toHaveBeenCalledWith(null);

    act(() => firstSignal.abort());
    const nextSignal = new AbortController();
    rendered.rerender(
      <ProfileLifecyclePanel
        {...base}
        initialProfiles={undefined}
        invalidationSignal={nextSignal.signal}
        onMutationComplete={onMutationComplete}
      />,
    );
    expect(await screen.findByText("refreshed profile")).toBeVisible();
    expect(harness.profilePage).toHaveBeenCalledTimes(2);
    expect(screen.queryByText(exactLabel)).not.toBeInTheDocument();
  });

  it("does not turn an initial seed into a live page request during Strict Mode replay", () => {
    const harness = createHarness(async () => ({}));

    render(
      <StrictMode>
        <ProfileLifecyclePanel {...props(harness)} />
      </StrictMode>,
    );

    expect(screen.getByText((_content, element) =>
      element?.tagName === "STRONG" && element.textContent === exactLabel,
    )).toBeVisible();
    expect(harness.profilePage).not.toHaveBeenCalled();
  });

  it("hides unavailable mutations and disables current controls when authority is blocked", () => {
    const harness = createHarness(async () => ({}));
    const {rerender} = render(
      <ProfileLifecyclePanel
        {...props(harness, {deleteAvailable: false, exportAvailable: false})}
      />,
    );
    expect(screen.queryByRole("button", {name: "Delete profile"})).not.toBeInTheDocument();
    expect(screen.queryByRole("button", {name: "Export encrypted copy"})).not.toBeInTheDocument();

    rerender(
      <ProfileLifecyclePanel
        {...props(harness, {actionAuthorityFresh: () => false, privacyBlocked: true})}
      />,
    );
    expect(screen.getByRole("button", {name: "Delete profile"})).toBeDisabled();
    expect(screen.getByRole("button", {name: "Export encrypted copy"})).toBeDisabled();
  });
});
