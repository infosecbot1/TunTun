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

function normalizedScalar(value: string): string {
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
  return value.normalize("NFC");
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
  if (typeof value === "string") return encodeScalar(normalizedScalar(value));
  if (typeof value === "number") {
    if (!Number.isSafeInteger(value)) {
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
      .map((key) => [normalizedScalar(key), record[key]] as const)
      .sort(([left], [right]) => left.localeCompare(right));
    if (new Set(entries.map(([key]) => key)).size !== entries.length) {
      throw new BoundedJsonError(
        "json_unicode_invalid",
        "browser JSON key normalization collision",
      );
    }
    return `{${entries
      .map(([key, item]) => `${encodeScalar(key)}:${canonicalize(item)}`)
      .join(",")}}`;
  }
  throw new BoundedJsonError("json_value_invalid", "browser JSON value invalid");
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

export async function readBoundedJson(response: Response, maxBytes = 262_144): Promise<unknown> {
  const text = await response.text();
  if (new TextEncoder().encode(text).length > maxBytes) {
    throw new BoundedJsonError("json_size_invalid", "browser JSON size invalid");
  }
  try {
    return JSON.parse(text);
  } catch (error) {
    if (error instanceof SyntaxError) {
      throw new BoundedJsonError("json_syntax_invalid", "browser JSON syntax invalid");
    }
    throw error;
  }
}
