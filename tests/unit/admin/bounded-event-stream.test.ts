import {describe, expect, it, vi} from "vitest";

import {
  BoundedEventStreamError,
  parseBoundedEventStream,
} from "../../../apps/admin/src/api/bounded-event-stream";
import {parseCanonicalJson} from "../../../apps/admin/src/api/bounded-json";

function streamChunks(chunks: Uint8Array[], onCancel: () => void = () => {}) {
  let index = 0;
  return new ReadableStream<Uint8Array>({
    cancel() {
      onCancel();
    },
    pull(controller) {
      if (index < chunks.length) {
        controller.enqueue(chunks[index]);
        index += 1;
      } else {
        controller.close();
      }
    },
  });
}

function hostileSseFixture(kind: string) {
  const encoder = new TextEncoder();
  let bytes: Uint8Array;
  if (kind === "oversized_event") bytes = encoder.encode(`data: ${"x".repeat(20)}\n\n`);
  else if (kind === "oversized_unterminated_line") bytes = encoder.encode(`data: ${"x".repeat(20)}`);
  else if (kind === "invalid_utf8") bytes = new Uint8Array([0x64, 0x61, 0x74, 0x61, 0x3a, 0x20, 0xff, 0x0a, 0x0a]);
  else if (kind === "cross_line_utf8") bytes = new Uint8Array([0x64, 0x61, 0x74, 0x61, 0x3a, 0x20, 0xe2, 0x0a, 0x64, 0x61, 0x74, 0x61, 0x3a, 0x20, 0x82, 0xac, 0x0a, 0x0a]);
  else if (kind === "duplicate_id") bytes = encoder.encode("id: 1\nid: 2\n\n");
  else if (kind === "empty_id") bytes = encoder.encode("id:\n\n");
  else if (kind === "id_without_data") bytes = encoder.encode("id: 1\n\n");
  else if (kind === "bare_cr") bytes = encoder.encode("data: a\rb\n\n");
  else bytes = encoder.encode("event: x\n\n");
  let wasCancelled = false;
  return {
    cancelled: () => wasCancelled,
    stream: new ReadableStream<Uint8Array>({
      cancel() {
        wasCancelled = true;
      },
      start(controller) {
        controller.enqueue(bytes);
      },
    }),
  };
}

function pendingSseFixture() {
  let wasCancelled = false;
  return {
    cancelled: () => wasCancelled,
    stream: new ReadableStream<Uint8Array>({
      cancel() {
        wasCancelled = true;
      },
    }),
  };
}

describe("bounded SSE and canonical browser JSON", () => {
  it("handles split UTF-8, CRLF, multiline data, and the exact event id", async () => {
    const encoder = new TextEncoder();
    const raw = encoder.encode("id: 7\r\ndata: {\"text\":\"न\r\ndata: मस्ते\"}\r\n\r\n");
    const stream = streamChunks([raw.slice(0, 31), raw.slice(31, 33), raw.slice(33)]);
    const seen = vi.fn();

    await parseBoundedEventStream(stream, {maxEventBytes: 256, onMessage: seen});

    expect(seen).toHaveBeenCalledWith("{\"text\":\"न\nमस्ते\"}", "7");
  });

  it.each([
    "oversized_event",
    "oversized_unterminated_line",
    "invalid_utf8",
    "cross_line_utf8",
    "unknown_field",
    "duplicate_id",
    "empty_id",
    "id_without_data",
    "bare_cr",
  ])("cancels and emits nothing for %s", async (mutation) => {
    const fixture = hostileSseFixture(mutation);
    const seen = vi.fn();

    await expect(
      parseBoundedEventStream(fixture.stream, {maxEventBytes: 16, onMessage: seen}),
    ).rejects.toThrow();

    expect(seen).not.toHaveBeenCalled();
    expect(fixture.cancelled()).toBe(true);
  });

  it("reports the stable max-plus-one code", async () => {
    const fixture = hostileSseFixture("oversized_event");

    await expect(
      parseBoundedEventStream(fixture.stream, {maxEventBytes: 16, onMessage: vi.fn()}),
    ).rejects.toEqual(expect.objectContaining({code: "sse_event_too_large"}));
    expect(BoundedEventStreamError).toBeDefined();
  });

  it("rejects duplicate, noncanonical, or overdeep status JSON before projection", () => {
    expect(parseCanonicalJson("{\"a\":1,\"b\":[\"é\",true]}")).toEqual({
      a: 1,
      b: ["é", true],
    });
    expect(() => parseCanonicalJson("{\"a\":1,\"a\":2}")).toThrow(
      "browser JSON is not canonical",
    );
    expect(() => parseCanonicalJson("{\"b\":1,\"a\":2}")).toThrow(
      "browser JSON is not canonical",
    );
    expect(() => parseCanonicalJson(`${"[".repeat(33)}0${"]".repeat(33)}`)).toThrow(
      "browser JSON shape invalid",
    );
    expect(() => parseCanonicalJson("{\"n\":9007199254740992}")).toThrow(
      "browser JSON number invalid",
    );
    expect(() => parseCanonicalJson("{\"n\":1.5}")).toThrow(
      "browser JSON number invalid",
    );
    expect(() => parseCanonicalJson("{\"n\":[1,{\"m\":-0.25}]}")).toThrow(
      "browser JSON number invalid",
    );
    expect(() => parseCanonicalJson("{\"n\":1.0}")).toThrow(
      "browser JSON is not canonical",
    );
    expect(() => parseCanonicalJson("{\"s\":\"\\ud800\"}")).toThrow(
      "browser JSON Unicode invalid",
    );
  });

  it("uses RFC8785/JCS UTF-16 code-unit ordering for object names", () => {
    expect(parseCanonicalJson("{\"z\":1,\"ä\":2}")).toEqual({z: 1, ä: 2});
    expect(() => parseCanonicalJson("{\"ä\":2,\"z\":1}")).toThrow(
      "browser JSON is not canonical",
    );
  });

  it("cancels a pending read on abort", async () => {
    const fixture = pendingSseFixture();
    const controller = new AbortController();

    const task = parseBoundedEventStream(fixture.stream, {
      maxEventBytes: 64,
      onMessage: vi.fn(),
      signal: controller.signal,
    });
    controller.abort();

    await expect(task).resolves.toBeUndefined();
    expect(fixture.cancelled()).toBe(true);
  });
});
