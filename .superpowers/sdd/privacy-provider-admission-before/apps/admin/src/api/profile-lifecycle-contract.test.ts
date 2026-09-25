import {describe, expect, expectTypeOf, it} from "vitest";
import {requireProfileDeleteResult, requireProfileExportResult, type ProfileDeleteResult} from "./profile-lifecycle-contract";

const operationId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b";
const exported = {one_time_token: "t".repeat(32), expires_in_seconds: 60};
const deleted = {operation_id: operationId, state: "executed"};

describe("exact profile lifecycle results", () => {
  it("returns an executed-only deletion type", () => {
    const result = requireProfileDeleteResult(deleted);
    expectTypeOf(result.state).toEqualTypeOf<"executed">();
    const executed: "executed" = result.state;
    // @ts-expect-error Validated deletion results cannot represent pending execution.
    const pending: ProfileDeleteResult = {operation_id: operationId, state: "pending"};
    expect(executed).toBe("executed");
    expect(pending.state).toBe("pending");
  });
  it("rejects legacy and coerced result fixtures", () => {
    expect(() => requireProfileExportResult({state: "accepted"})).toThrow();
    expect(() => requireProfileExportResult({one_time_token: "t".repeat(32), expires_in_seconds: true})).toThrow();
    expect(() => requireProfileDeleteResult({operation_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b", state: "pending"})).toThrow();
  });
  it.each([
    null, [], true, 1, "export", {},
    {one_time_token: exported.one_time_token}, {expires_in_seconds: 60},
    {...exported, extra: true},
    ...[null, 123, "t".repeat(31), "t".repeat(513), "t".repeat(31) + "=", "t".repeat(31) + "/", "t".repeat(32) + "\n"].map(one_time_token => ({...exported, one_time_token})),
    ...[null, true, "60", 0, 61, 1.5, Infinity, NaN].map(expires_in_seconds => ({...exported, expires_in_seconds})),
  ])("rejects invalid export %#", value => {
    expect(() => requireProfileExportResult(value)).toThrow("profile export response is invalid");
  });
  it.each([
    null, [], true, 1, "delete", {}, {operation_id: operationId}, {state: "executed"},
    {...deleted, extra: true},
    ...["pending", "accepted", "confirmed", null, true].map(state => ({...deleted, state})),
    ...[null, 123, "bad", operationId.toUpperCase(), operationId + "\n", operationId.replaceAll("-", "")].map(operation_id => ({...deleted, operation_id})),
  ])("rejects invalid deletion %#", value => {
    expect(() => requireProfileDeleteResult(value)).toThrow("profile delete response is invalid");
  });
  it("accepts exact generated results and inclusive token/expiry bounds", () => {
    for (const length of [32, 512]) for (const expiry of [1, 60]) {
      const value = {one_time_token: "a_-0".repeat(128).slice(0, length), expires_in_seconds: expiry};
      expect(requireProfileExportResult(value)).toEqual(value);
    }
    expect(requireProfileDeleteResult(deleted)).toEqual(deleted);
  });
});
