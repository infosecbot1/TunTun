export type BoundedEventStreamOptions = {
  maxEventBytes: number;
  onMessage: (data: string, eventId: string | null) => void | Promise<void>;
  signal?: AbortSignal;
};

export type BoundedEventStreamErrorCode =
  | "sse_duplicate_id"
  | "sse_event_too_large"
  | "sse_id_without_data"
  | "sse_incomplete_frame"
  | "sse_invalid_chunk"
  | "sse_invalid_id"
  | "sse_invalid_line_ending"
  | "sse_invalid_utf8"
  | "sse_unknown_field";

export class BoundedEventStreamError extends Error {
  constructor(
    public readonly code: BoundedEventStreamErrorCode,
    message: string,
  ) {
    super(message);
    this.name = "BoundedEventStreamError";
  }
}

export async function parseBoundedEventStream(
  stream: ReadableStream<Uint8Array>,
  options: BoundedEventStreamOptions,
): Promise<void> {
  if (
    !Number.isSafeInteger(options.maxEventBytes) ||
    options.maxEventBytes < 1 ||
    options.maxEventBytes > 1_048_576
  ) {
    throw new TypeError("invalid SSE byte limit");
  }

  const reader = stream.getReader();
  const frame = new Uint8Array(options.maxEventBytes + 1);
  const decoder = new TextDecoder("utf-8", {fatal: true});
  let dataLines: string[] = [];
  let eventId: string | null = null;
  let frameLength = 0;
  let lineStart = 0;
  let sawId = false;

  const cancelReader = async (reason: unknown) => {
    try {
      await reader.cancel(reason);
    } catch {
      // Best-effort cancellation. The caller receives the primary parse error.
    }
  };
  const abort = () => {
    void cancelReader("aborted");
  };

  options.signal?.addEventListener("abort", abort, {once: true});
  try {
    while (!options.signal?.aborted) {
      const {done, value} = await reader.read();
      if (done) break;
      const bytes = toUint8Array(value);
      if (bytes === null) {
        throw new BoundedEventStreamError(
          "sse_invalid_chunk",
          "SSE chunk must be bytes",
        );
      }

      for (const octet of bytes) {
        frame[frameLength] = octet;
        frameLength += 1;
        if (frameLength > options.maxEventBytes) {
          throw new BoundedEventStreamError(
            "sse_event_too_large",
            "SSE event byte cap exceeded",
          );
        }
        if (frameLength >= 2 && frame[frameLength - 2] === 0x0d && octet !== 0x0a) {
          throw new BoundedEventStreamError(
            "sse_invalid_line_ending",
            "bare CR is forbidden",
          );
        }
        if (octet !== 0x0a) continue;

        let lineEnd = frameLength - 1;
        if (lineEnd > lineStart && frame[lineEnd - 1] === 0x0d) {
          lineEnd -= 1;
        }
        let text: string;
        try {
          text = decoder.decode(frame.subarray(lineStart, lineEnd));
        } catch {
          throw new BoundedEventStreamError(
            "sse_invalid_utf8",
            "SSE line is not UTF-8",
          );
        }
        lineStart = frameLength;

        if (text === "") {
          if (dataLines.length === 0 && sawId) {
            throw new BoundedEventStreamError(
              "sse_id_without_data",
              "SSE id requires data",
            );
          }
          if (dataLines.length > 0) {
            await options.onMessage(dataLines.join("\n"), eventId);
          }
          dataLines = [];
          eventId = null;
          frameLength = 0;
          lineStart = 0;
          sawId = false;
          continue;
        }
        if (text.startsWith(":")) continue;

        const separator = text.indexOf(":");
        const field = separator < 0 ? text : text.slice(0, separator);
        let payload = separator < 0 ? "" : text.slice(separator + 1);
        if (payload.startsWith(" ")) payload = payload.slice(1);

        if (field === "data") {
          dataLines.push(payload);
        } else if (field === "id") {
          if (sawId) {
            throw new BoundedEventStreamError("sse_duplicate_id", "duplicate SSE id");
          }
          if (
            payload.length === 0 ||
            payload.includes("\u0000") ||
            new TextEncoder().encode(payload).length > 256
          ) {
            throw new BoundedEventStreamError("sse_invalid_id", "SSE id invalid");
          }
          eventId = payload;
          sawId = true;
        } else {
          throw new BoundedEventStreamError(
            "sse_unknown_field",
            "unsupported SSE field",
          );
        }
      }
    }

    if (options.signal?.aborted) {
      await cancelReader("aborted");
      return;
    }
    if (frameLength > 0 && frame[frameLength - 1] === 0x0d) {
      throw new BoundedEventStreamError(
        "sse_invalid_line_ending",
        "bare CR is forbidden",
      );
    }
    if (frameLength !== 0 || dataLines.length > 0 || eventId !== null) {
      throw new BoundedEventStreamError(
        "sse_incomplete_frame",
        "truncated SSE event",
      );
    }
  } catch (error) {
    await cancelReader(error);
    throw error;
  } finally {
    options.signal?.removeEventListener("abort", abort);
    reader.releaseLock();
  }
}

export function abortableDelay(delayMs: number, signal: AbortSignal): Promise<void> {
  if (!Number.isSafeInteger(delayMs) || delayMs < 0 || delayMs > 30_000) {
    throw new TypeError("invalid delay");
  }
  return new Promise((resolve) => {
    if (signal.aborted) {
      resolve();
      return;
    }
    const done = () => {
      clearTimeout(timer);
      signal.removeEventListener("abort", done);
      resolve();
    };
    const timer = setTimeout(done, delayMs);
    signal.addEventListener("abort", done, {once: true});
  });
}

function toUint8Array(value: unknown): Uint8Array | null {
  if (value instanceof Uint8Array) return value;
  if (value instanceof ArrayBuffer) return new Uint8Array(value);
  if (ArrayBuffer.isView(value)) {
    return new Uint8Array(value.buffer, value.byteOffset, value.byteLength);
  }
  return null;
}
