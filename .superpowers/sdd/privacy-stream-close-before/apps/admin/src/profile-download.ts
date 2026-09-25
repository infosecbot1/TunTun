import type {OwnerDownloadArtifact} from "./api/owner-console-client";

export const PROFILE_DOWNLOAD_FILENAME = "profile-export.ttbk";
export const PROFILE_DOWNLOAD_MEDIA_TYPE = "application/octet-stream";
export const PROFILE_DOWNLOAD_MAX_BYTES = 2_097_152;
export const PROFILE_DOWNLOAD_LIFETIME_MS = 60_000;

export type ProfileDownloadInvalidationReason =
  | "cancelled"
  | "error"
  | "expired"
  | "handed-off";

export type ProfileDownloadResource = Readonly<{
  filename: typeof PROFILE_DOWNLOAD_FILENAME;
  handoff: () => void;
  mediaType: typeof PROFILE_DOWNLOAD_MEDIA_TYPE;
  cancel: () => void;
  url: string;
}>;

export function createProfileDownloadResource(
  artifact: OwnerDownloadArtifact,
  onInvalidated: (reason: ProfileDownloadInvalidationReason) => void =
    () => undefined,
): ProfileDownloadResource {
  if (
    artifact.filename !== PROFILE_DOWNLOAD_FILENAME ||
    artifact.mediaType !== PROFILE_DOWNLOAD_MEDIA_TYPE
  ) {
    throw new Error("profile export metadata is invalid");
  }
  if (
    !(artifact.bytes instanceof Uint8Array) ||
    artifact.bytes.byteLength < 1 ||
    artifact.bytes.byteLength > PROFILE_DOWNLOAD_MAX_BYTES
  ) {
    throw new Error("profile export bytes are invalid");
  }

  const blobBytes = new Uint8Array(artifact.bytes.byteLength);
  blobBytes.set(artifact.bytes);
  const blob = new Blob([blobBytes.buffer], {type: PROFILE_DOWNLOAD_MEDIA_TYPE});
  artifact.bytes.fill(0);
  blobBytes.fill(0);
  const url = URL.createObjectURL(blob);
  let active = true;
  let timer: ReturnType<typeof setTimeout> | null = null;

  const cleanup = (reason: ProfileDownloadInvalidationReason) => {
    if (!active) return;
    active = false;
    if (timer !== null) {
      clearTimeout(timer);
      timer = null;
    }
    try {
      URL.revokeObjectURL(url);
      onInvalidated(reason);
    } catch {
      onInvalidated("error");
    }
  };

  timer = setTimeout(() => cleanup("expired"), PROFILE_DOWNLOAD_LIFETIME_MS);

  return {
    cancel: () => cleanup("cancelled"),
    filename: PROFILE_DOWNLOAD_FILENAME,
    handoff() {
      if (!active) throw new Error("profile export download is no longer ready");
      const anchor = document.createElement("a");
      anchor.download = PROFILE_DOWNLOAD_FILENAME;
      anchor.href = url;
      anchor.rel = "noopener";
      try {
        anchor.click();
      } catch (error) {
        cleanup("error");
        throw error;
      }
      if (timer !== null) clearTimeout(timer);
      timer = setTimeout(() => cleanup("handed-off"), 0);
    },
    mediaType: PROFILE_DOWNLOAD_MEDIA_TYPE,
    url,
  };
}
