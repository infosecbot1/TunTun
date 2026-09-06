import {describe, expect, it} from "vitest";

import {createStatusEventAccumulator} from "../../../apps/admin/src/api/status-events";

describe("status event freshness", () => {
  it("accepts strict sequence events and rejects stale or skipped updates", () => {
    const accumulator = createStatusEventAccumulator();

    expect(
      accumulator.accept({
        event_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b",
        kind: "overview_changed",
        occurred_at: "2026-08-27T09:00:00Z",
        profile_class: null,
        profile_id: null,
        sequence: 1,
        summary: "Overview updated",
      }),
    ).toBe(true);

    expect(
      accumulator.accept({
        event_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588c",
        kind: "budget_changed",
        occurred_at: "2026-08-27T09:01:00Z",
        profile_class: null,
        profile_id: null,
        sequence: 2,
        summary: "Budget updated",
      }),
    ).toBe(true);

    expect(
      accumulator.accept({
        event_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588d",
        kind: "budget_changed",
        occurred_at: "2026-08-27T09:02:00Z",
        profile_class: null,
        profile_id: null,
        sequence: 2,
        summary: "Replay",
      }),
    ).toBe(false);

    expect(accumulator.status).toBe("stale");
  });
});
