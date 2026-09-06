import type {components} from "./generated/admin-v1";

export type StatusEventView = Omit<
  components["schemas"]["tuntun_core.api.profile_consent_dtos.StatusEventView"],
  "$defs"
>;

export type StatusEventFreshness = "fresh" | "stale" | "unknown";

const statusKinds = new Set([
  "approval_state_changed",
  "budget_changed",
  "consent_granted",
  "consent_revoked",
  "operation_state_changed",
  "overview_changed",
  "profile_created",
  "profile_deleted",
  "profile_export_ready",
  "profile_updated",
  "provider_review_changed",
  "provider_state_changed",
]);
const profileClasses = new Set(["adult", "guest", "k2", "n1", "owner"]);

export function isStatusEventView(value: unknown): value is StatusEventView {
  if (!isRecord(value)) return false;
  return (
    typeof value.event_id === "string" &&
    Number.isSafeInteger(value.sequence) &&
    typeof value.occurred_at === "string" &&
    statusKinds.has(String(value.kind)) &&
    (value.profile_id === null || typeof value.profile_id === "string") &&
    (value.profile_class === null || profileClasses.has(String(value.profile_class))) &&
    typeof value.summary === "string"
  );
}

export function createStatusEventAccumulator() {
  let lastSequence = 0;
  let status: StatusEventFreshness = "unknown";
  return {
    accept(event: StatusEventView): boolean {
      if (event.sequence !== lastSequence + 1) {
        status = "stale";
        return false;
      }
      lastSequence = event.sequence;
      status = "fresh";
      return true;
    },
    get lastSequence() {
      return lastSequence;
    },
    get status() {
      return status;
    },
  };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
