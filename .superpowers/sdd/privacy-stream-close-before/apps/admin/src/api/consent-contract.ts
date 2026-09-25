import {TuntunClientProtocolError} from "./client";
import type {components} from "./generated/admin-v1";

export type ConsentListView = Omit<
  components["schemas"]["tuntun_core.api.profile_consent_dtos.ConsentListView"],
  "$defs"
>;

const canonicalUuidPattern =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/u;
const awareRfc3339TimestampPattern =
  /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.(\d+))?(Z|[+-]\d{2}:\d{2})$/u;
const unpairedSurrogatePattern = /[\uD800-\uDFFF]/u;
const consentPurposes = new Set([
  "face",
  "voice",
  "personalization",
  "cloud_stt",
  "cloud_reasoning",
  "cloud_tts",
  "web_search",
  "child_durable_memory_v1",
  "private_beta_child_trial",
]);
const consentStates = new Set([
  "granted",
  "revoked",
  "expired",
  "missing",
  "not_yet_valid",
  "authority_changed",
]);

export function requireConsentListView(
  value: unknown,
  profileId: string,
): ConsentListView {
  if (
    !canonicalUuidPattern.test(profileId) ||
    !exactPlainRecord(value, ["profile_id", "consents"]) ||
    value.profile_id !== profileId ||
    typeof value.profile_id !== "string" ||
    !canonicalUuidPattern.test(value.profile_id) ||
    !Array.isArray(value.consents) ||
    value.consents.length > 8
  ) {
    throw invalidConsentResponse();
  }

  const purposes = new Set<string>();
  for (const consent of value.consents) {
    if (!isConsentView(consent) || purposes.has(consent.purpose as string)) {
      throw invalidConsentResponse();
    }
    purposes.add(consent.purpose as string);
  }
  return value as ConsentListView;
}

function isConsentView(value: unknown): value is Record<string, unknown> {
  if (
    !exactPlainRecord(value, [
      "purpose",
      "state",
      "display_text",
      "granted_at",
      "expires_at",
      "updated_at",
    ]) ||
    typeof value.purpose !== "string" ||
    !consentPurposes.has(value.purpose) ||
    typeof value.state !== "string" ||
    !consentStates.has(value.state) ||
    !isSafeDisplayText(value.display_text) ||
    !isNullableAwareTimestamp(value.granted_at) ||
    !isNullableAwareTimestamp(value.expires_at) ||
    !isNullableAwareTimestamp(value.updated_at)
  ) {
    return false;
  }

  const {expires_at: expiresAt, granted_at: grantedAt, state, updated_at: updatedAt} = value;
  if (state === "missing") {
    return grantedAt === null && expiresAt === null && updatedAt === null;
  }
  if (updatedAt === null) return false;
  if (state === "revoked") return grantedAt === null && expiresAt === null;
  if (state === "authority_changed" && grantedAt === null) {
    return expiresAt === null;
  }
  if (grantedAt === null || compareAwareTimestamps(grantedAt, updatedAt) !== 0) {
    return false;
  }
  if (expiresAt !== null && compareAwareTimestamps(expiresAt, grantedAt) <= 0) {
    return false;
  }
  return state !== "expired" || expiresAt !== null;
}

function exactPlainRecord(
  value: unknown,
  expectedKeys: readonly string[],
): value is Record<string, unknown> {
  if (
    typeof value !== "object" ||
    value === null ||
    Array.isArray(value) ||
    Object.getPrototypeOf(value) !== Object.prototype
  ) {
    return false;
  }
  const actualKeys = Object.keys(value).sort();
  const sortedExpected = [...expectedKeys].sort();
  return (
    actualKeys.length === sortedExpected.length &&
    actualKeys.every((key, index) => key === sortedExpected[index])
  );
}

function isSafeDisplayText(value: unknown): value is string {
  if (typeof value !== "string" || unpairedSurrogatePattern.test(value)) return false;
  const characters = Array.from(value);
  return (
    characters.length >= 1 &&
    characters.length <= 256 &&
    characters.every(character => {
      const point = character.codePointAt(0)!;
      return point >= 32 && point !== 127;
    })
  );
}

function isNullableAwareTimestamp(value: unknown): value is string | null {
  return value === null || isAwareTimestamp(value);
}

function isAwareTimestamp(value: unknown): value is string {
  if (typeof value !== "string" || value.length > 64) return false;
  const match = awareRfc3339TimestampPattern.exec(value);
  if (match === null) return false;
  const [, yearText, monthText, dayText, hourText, minuteText, secondText] = match;
  const year = Number(yearText);
  const month = Number(monthText);
  const day = Number(dayText);
  const hour = Number(hourText);
  const minute = Number(minuteText);
  const second = Number(secondText);
  if (year < 1 || month < 1 || month > 12) return false;
  if (day < 1 || day > new Date(Date.UTC(year, month, 0)).getUTCDate()) return false;
  if (hour > 23 || minute > 59 || second > 59) return false;
  return Number.isFinite(Date.parse(value));
}

function compareAwareTimestamps(left: string, right: string): number {
  const leftMatch = awareRfc3339TimestampPattern.exec(left)!;
  const rightMatch = awareRfc3339TimestampPattern.exec(right)!;
  const leftSeconds = Date.parse(`${left.slice(0, 19)}${leftMatch[8]}`) / 1_000;
  const rightSeconds = Date.parse(`${right.slice(0, 19)}${rightMatch[8]}`) / 1_000;
  if (leftSeconds !== rightSeconds) return leftSeconds < rightSeconds ? -1 : 1;

  const leftFraction = leftMatch[7] ?? "";
  const rightFraction = rightMatch[7] ?? "";
  const width = Math.max(leftFraction.length, rightFraction.length);
  const normalizedLeft = leftFraction.padEnd(width, "0");
  const normalizedRight = rightFraction.padEnd(width, "0");
  if (normalizedLeft === normalizedRight) return 0;
  return normalizedLeft < normalizedRight ? -1 : 1;
}

function invalidConsentResponse(): TuntunClientProtocolError {
  return new TuntunClientProtocolError("consent response is invalid");
}
