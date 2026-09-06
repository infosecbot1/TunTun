export type CanonicalJsonLimits = {
  maxBytes: number;
  maxContainers: number;
  maxDepth: number;
  maxStructureTokens: number;
};

export type BoundedJsonErrorCode =
  | "json_not_canonical"
  | "json_number_invalid"
  | "json_shape_invalid"
  | "json_size_invalid"
  | "json_syntax_invalid"
  | "json_unicode_invalid"
  | "json_value_invalid";

export class BoundedJsonError extends Error {
  constructor(
    public readonly code: BoundedJsonErrorCode,
    message: string,
  ) {
    super(message);
    this.name = "BoundedJsonError";
  }
}

const defaultLimits: CanonicalJsonLimits = {
  maxBytes: 16_384,
  maxContainers: 256,
  maxDepth: 32,
  maxStructureTokens: 1_024,
};

const limitCeilings: CanonicalJsonLimits = {
  maxBytes: 1_048_576,
  maxContainers: 4_096,
  maxDepth: 64,
  maxStructureTokens: 16_384,
};

function validateScalarUnicode(value: string): string {
  for (let index = 0; index < value.length; index += 1) {
    const current = value.charCodeAt(index);
    if (current >= 0xd800 && current <= 0xdbff) {
      const next = value.charCodeAt(index + 1);
      if (!(next >= 0xdc00 && next <= 0xdfff)) {
        throw new BoundedJsonError(
          "json_unicode_invalid",
          "browser JSON Unicode invalid",
        );
      }
      index += 1;
    } else if (current >= 0xdc00 && current <= 0xdfff) {
      throw new BoundedJsonError("json_unicode_invalid", "browser JSON Unicode invalid");
    }
  }
  return value;
}

function encodeScalar(value: string | number | boolean | null): string {
  const encoded = JSON.stringify(value);
  if (encoded === undefined) {
    throw new BoundedJsonError("json_value_invalid", "browser JSON value invalid");
  }
  return encoded;
}

function canonicalize(value: unknown): string {
  if (value === null || typeof value === "boolean") return encodeScalar(value);
  if (typeof value === "string") return encodeScalar(validateScalarUnicode(value));
  if (typeof value === "number") {
    if (!Number.isFinite(value) || Math.abs(value) > Number.MAX_SAFE_INTEGER) {
      throw new BoundedJsonError("json_number_invalid", "browser JSON number invalid");
    }
    return encodeScalar(value);
  }
  if (Array.isArray(value)) {
    return `[${value.map((item) => canonicalize(item)).join(",")}]`;
  }
  if (typeof value === "object" && value !== null) {
    const record = value as Record<string, unknown>;
    const entries = Object.keys(record)
      .map((key) => [validateScalarUnicode(key), record[key]] as const)
      .sort(([left], [right]) => compareUtf16CodeUnits(left, right));
    return `{${entries
      .map(([key, item]) => `${encodeScalar(key)}:${canonicalize(item)}`)
      .join(",")}}`;
  }
  throw new BoundedJsonError("json_value_invalid", "browser JSON value invalid");
}

function compareUtf16CodeUnits(left: string, right: string): number {
  if (left === right) return 0;
  return left < right ? -1 : 1;
}

export function parseCanonicalJson(
  data: string,
  overrides: Partial<CanonicalJsonLimits> = {},
): unknown {
  if (typeof data !== "string") throw new TypeError("browser JSON input must be text");
  for (const key of Object.keys(overrides)) {
    if (!Object.hasOwn(defaultLimits, key)) throw new TypeError("invalid browser JSON limits");
  }
  const limits = {...defaultLimits, ...overrides};
  for (const [key, value] of Object.entries(limits) as Array<
    [keyof CanonicalJsonLimits, number]
  >) {
    if (
      !Number.isSafeInteger(value) ||
      value < 1 ||
      value > limitCeilings[key]
    ) {
      throw new TypeError("invalid browser JSON limits");
    }
  }

  const byteLength = new TextEncoder().encode(data).length;
  if (byteLength < 1 || byteLength > limits.maxBytes) {
    throw new BoundedJsonError("json_size_invalid", "browser JSON size invalid");
  }

  let containers = 0;
  let depth = 0;
  let escaped = false;
  let inString = false;
  let tokens = 1;
  for (const character of data) {
    if (inString) {
      if (escaped) escaped = false;
      else if (character === "\\") escaped = true;
      else if (character === "\"") inString = false;
      continue;
    }
    if (character === "\"") inString = true;
    else if (character === "{" || character === "[") {
      containers += 1;
      depth += 1;
      if (containers > limits.maxContainers || depth > limits.maxDepth) {
        throw new BoundedJsonError("json_shape_invalid", "browser JSON shape invalid");
      }
    } else if (character === "}" || character === "]") {
      depth -= 1;
      if (depth < 0) {
        throw new BoundedJsonError("json_shape_invalid", "browser JSON shape invalid");
      }
    } else if (character === "," || character === ":") {
      tokens += 1;
      if (tokens > limits.maxStructureTokens) {
        throw new BoundedJsonError("json_shape_invalid", "browser JSON shape invalid");
      }
    }
  }
  if (inString || depth !== 0) {
    throw new BoundedJsonError("json_shape_invalid", "browser JSON shape invalid");
  }

  let value: unknown;
  try {
    value = JSON.parse(data);
  } catch (error) {
    if (error instanceof SyntaxError) {
      throw new BoundedJsonError("json_syntax_invalid", "browser JSON syntax invalid");
    }
    throw error;
  }
  if (canonicalize(value) !== data) {
    throw new BoundedJsonError("json_not_canonical", "browser JSON is not canonical");
  }
  return value;
}

export async function readBoundedJson(
  response: Response,
  maxBytes = 262_144,
  signal?: AbortSignal,
): Promise<unknown> {
  const bytes = await readBoundedBytes(response, maxBytes, signal);
  let text: string;
  try {
    text = new TextDecoder("utf-8", {fatal: true}).decode(bytes);
  } catch {
    throw new BoundedJsonError("json_unicode_invalid", "browser JSON Unicode invalid");
  }
  return parseCanonicalJson(text, {maxBytes});
}

async function readBoundedBytes(
  response: Response,
  maxBytes: number,
  signal?: AbortSignal,
): Promise<Uint8Array> {
  if (!Number.isSafeInteger(maxBytes) || maxBytes < 1) {
    throw new TypeError("invalid browser JSON limits");
  }
  const declaredLength = response.headers.get("Content-Length");
  if (declaredLength !== null) {
    if (!/^(0|[1-9][0-9]*)$/u.test(declaredLength)) {
      throw new BoundedJsonError("json_size_invalid", "browser JSON size invalid");
    }
    if (Number(declaredLength) > maxBytes) {
      throw new BoundedJsonError("json_size_invalid", "browser JSON size invalid");
    }
  }
  if (response.body === null) {
    throw new BoundedJsonError("json_size_invalid", "browser JSON body is absent");
  }

  const reader = response.body.getReader();
  const chunks: Uint8Array[] = [];
  let total = 0;
  const cancelOnAbort = (): void => {
    void reader.cancel(abortedReadError(signal)).catch(() => undefined);
  };
  if (signal?.aborted) {
    cancelOnAbort();
    throw abortedReadError(signal);
  }
  signal?.addEventListener("abort", cancelOnAbort, {once: true});
  try {
    while (true) {
      const result = await readBodyChunk(reader, signal);
      if (result.done) break;
      total += result.value.byteLength;
      if (total > maxBytes) {
        await reader.cancel();
        throw new BoundedJsonError("json_size_invalid", "browser JSON size invalid");
      }
      chunks.push(result.value);
    }
  } finally {
    signal?.removeEventListener("abort", cancelOnAbort);
  }
  if (declaredLength !== null && Number(declaredLength) !== total) {
    throw new BoundedJsonError("json_size_invalid", "browser JSON size invalid");
  }
  const bytes = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return bytes;
}

function readBodyChunk(
  reader: ReadableStreamDefaultReader<Uint8Array>,
  signal?: AbortSignal,
): Promise<ReadableStreamReadResult<Uint8Array>> {
  if (signal?.aborted) throw abortedReadError(signal);
  return new Promise<ReadableStreamReadResult<Uint8Array>>((resolve, reject) => {
    let settled = false;
    const abort = (): void => {
      if (settled) return;
      settled = true;
      reject(abortedReadError(signal));
    };
    signal?.addEventListener("abort", abort, {once: true});
    reader.read().then(
      (result) => {
        if (settled) return;
        settled = true;
        signal?.removeEventListener("abort", abort);
        resolve(result);
      },
      (error: unknown) => {
        if (settled) return;
        settled = true;
        signal?.removeEventListener("abort", abort);
        reject(error);
      },
    );
  });
}

function abortedReadError(signal?: AbortSignal): Error {
  if (signal?.reason instanceof Error) return signal.reason;
  return new BoundedJsonError("json_size_invalid", "browser JSON read aborted");
}
