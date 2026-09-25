import {afterEach, beforeEach, describe, expect, it, vi} from "vitest";

import {
  PROFILE_DOWNLOAD_FILENAME,
  PROFILE_DOWNLOAD_MEDIA_TYPE,
  PROFILE_DOWNLOAD_MAX_BYTES,
  createProfileDownloadResource,
} from "./profile-download";

describe("profile download resource", () => {
  const createObjectURL = vi.fn(() => "blob:profile-export");
  const revokeObjectURL = vi.fn();

  beforeEach(() => {
    vi.useFakeTimers();
    createObjectURL.mockClear();
    revokeObjectURL.mockClear();
    Object.defineProperties(URL, {
      createObjectURL: {configurable: true, value: createObjectURL},
      revokeObjectURL: {configurable: true, value: revokeObjectURL},
    });
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it.each([
    {filename: "other.ttbk", mediaType: PROFILE_DOWNLOAD_MEDIA_TYPE},
    {filename: PROFILE_DOWNLOAD_FILENAME, mediaType: "application/json"},
  ])("rejects wrong artifact metadata before allocating a Blob", (metadata) => {
    const blob = vi.spyOn(globalThis, "Blob");

    expect(() =>
      createProfileDownloadResource({
        bytes: new Uint8Array([1]),
        filename: metadata.filename,
        mediaType: metadata.mediaType as "application/octet-stream",
      }),
    ).toThrow("profile export metadata is invalid");
    expect(blob).not.toHaveBeenCalled();
    expect(createObjectURL).not.toHaveBeenCalled();
  });

  it.each([0, PROFILE_DOWNLOAD_MAX_BYTES + 1])(
    "rejects %i artifact bytes before allocating a Blob",
    (size) => {
      const blob = vi.spyOn(globalThis, "Blob");

      expect(() =>
        createProfileDownloadResource({
          bytes: new Uint8Array(size),
          filename: PROFILE_DOWNLOAD_FILENAME,
          mediaType: PROFILE_DOWNLOAD_MEDIA_TYPE,
        }),
      ).toThrow("profile export bytes are invalid");
      expect(blob).not.toHaveBeenCalled();
      expect(createObjectURL).not.toHaveBeenCalled();
    },
  );

  it.each([1, PROFILE_DOWNLOAD_MAX_BYTES])(
    "accepts the %i-byte boundary and wipes the source after Blob ownership",
    (size) => {
      const bytes = new Uint8Array(size).fill(7);
      const resource = createProfileDownloadResource({
        bytes,
        filename: PROFILE_DOWNLOAD_FILENAME,
        mediaType: PROFILE_DOWNLOAD_MEDIA_TYPE,
      });

      expect(resource.url).toBe("blob:profile-export");
      expect(bytes.every((byte) => byte === 0)).toBe(true);
      expect(createObjectURL).toHaveBeenCalledOnce();

      resource.cancel();
    },
  );

  it("revokes once when cancelled and remains idempotent after expiry", () => {
    const resource = createProfileDownloadResource({
      bytes: new Uint8Array([1]),
      filename: PROFILE_DOWNLOAD_FILENAME,
      mediaType: PROFILE_DOWNLOAD_MEDIA_TYPE,
    });

    resource.cancel();
    resource.cancel();
    vi.advanceTimersByTime(60_000);

    expect(revokeObjectURL).toHaveBeenCalledOnce();
    expect(revokeObjectURL).toHaveBeenCalledWith("blob:profile-export");
  });

  it("expires after 60 seconds and reports invalidation", () => {
    const onInvalidated = vi.fn();
    createProfileDownloadResource(
      {
        bytes: new Uint8Array([1]),
        filename: PROFILE_DOWNLOAD_FILENAME,
        mediaType: PROFILE_DOWNLOAD_MEDIA_TYPE,
      },
      onInvalidated,
    );

    vi.advanceTimersByTime(59_999);
    expect(revokeObjectURL).not.toHaveBeenCalled();
    vi.advanceTimersByTime(1);

    expect(revokeObjectURL).toHaveBeenCalledOnce();
    expect(onInvalidated).toHaveBeenCalledWith("expired");
  });

  it("hands the fixed download to an anchor and revokes after the click task", () => {
    const click = vi
      .spyOn(HTMLAnchorElement.prototype, "click")
      .mockImplementation(() => undefined);
    const resource = createProfileDownloadResource({
      bytes: new Uint8Array([1]),
      filename: PROFILE_DOWNLOAD_FILENAME,
      mediaType: PROFILE_DOWNLOAD_MEDIA_TYPE,
    });

    resource.handoff();

    expect(click).toHaveBeenCalledOnce();
    const clickedAnchor = click.mock.instances[0] as unknown as HTMLAnchorElement;
    expect(clickedAnchor?.download).toBe(PROFILE_DOWNLOAD_FILENAME);
    expect(clickedAnchor?.href).toBe("blob:profile-export");
    expect(clickedAnchor?.target).toBe("");
    expect(vi.getTimerCount()).toBe(1);
    expect(revokeObjectURL).not.toHaveBeenCalled();
    vi.runOnlyPendingTimers();
    expect(revokeObjectURL).toHaveBeenCalledOnce();
  });

  it("cleans the URL when the browser click throws and never reports handoff", () => {
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {
      throw new Error("click failed");
    });
    const onInvalidated = vi.fn();
    const resource = createProfileDownloadResource(
      {
        bytes: new Uint8Array([1]),
        filename: PROFILE_DOWNLOAD_FILENAME,
        mediaType: PROFILE_DOWNLOAD_MEDIA_TYPE,
      },
      onInvalidated,
    );

    expect(() => resource.handoff()).toThrow("click failed");
    expect(revokeObjectURL).toHaveBeenCalledOnce();
    expect(onInvalidated).toHaveBeenCalledWith("error");
    expect(onInvalidated).not.toHaveBeenCalledWith("handed-off");
  });

  it("wipes source bytes and retains no URL when object URL creation throws", () => {
    createObjectURL.mockImplementationOnce(() => {
      throw new Error("URL failed");
    });
    const bytes = new Uint8Array([9, 8, 7]);

    expect(() =>
      createProfileDownloadResource({
        bytes,
        filename: PROFILE_DOWNLOAD_FILENAME,
        mediaType: PROFILE_DOWNLOAD_MEDIA_TYPE,
      }),
    ).toThrow("URL failed");
    expect([...bytes]).toEqual([0, 0, 0]);
    expect(revokeObjectURL).not.toHaveBeenCalled();
  });

  it("drops its retained URL and reports an error when revocation throws", () => {
    revokeObjectURL.mockImplementationOnce(() => {
      throw new Error("revoke failed");
    });
    const onInvalidated = vi.fn();
    const resource = createProfileDownloadResource(
      {
        bytes: new Uint8Array([1]),
        filename: PROFILE_DOWNLOAD_FILENAME,
        mediaType: PROFILE_DOWNLOAD_MEDIA_TYPE,
      },
      onInvalidated,
    );

    expect(() => resource.cancel()).not.toThrow();
    resource.cancel();
    expect(revokeObjectURL).toHaveBeenCalledOnce();
    expect(onInvalidated).toHaveBeenCalledOnce();
    expect(onInvalidated).toHaveBeenCalledWith("error");
  });
});
