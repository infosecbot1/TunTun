import {TuntunClientProtocolError, type OwnerMutationResponse} from "./client";

export type ProfileExportResult = OwnerMutationResponse<"POST", "/api/v1/profiles/{profile_id}/exports">;
export type ProfileDeleteResult = OwnerMutationResponse<"DELETE", "/api/v1/profiles/{profile_id}"> & {state: "executed"};

export function requireProfileExportResult(value: unknown): ProfileExportResult {
  if (!exactRecord(value, ["one_time_token", "expires_in_seconds"]) ||
      typeof value.one_time_token !== "string" ||
      !/^[A-Za-z0-9_-]{32,512}$/u.test(value.one_time_token) ||
      typeof value.expires_in_seconds !== "number" ||
      !Number.isInteger(value.expires_in_seconds) ||
      value.expires_in_seconds < 1 || value.expires_in_seconds > 60) {
    throw new TuntunClientProtocolError("profile export response is invalid");
  }
  return value as ProfileExportResult;
}

export function requireProfileDeleteResult(value: unknown): ProfileDeleteResult {
  if (!exactRecord(value, ["operation_id", "state"]) ||
      typeof value.operation_id !== "string" ||
      !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/u.test(value.operation_id) ||
      value.state !== "executed") {
    throw new TuntunClientProtocolError("profile delete response is invalid");
  }
  return value as ProfileDeleteResult;
}

function exactRecord(value: unknown, keys: readonly string[]): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value) &&
    Object.keys(value).length === keys.length &&
    keys.every(key => Object.prototype.hasOwnProperty.call(value, key));
}
