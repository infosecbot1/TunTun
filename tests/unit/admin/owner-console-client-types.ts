import {
  type AdminReadViews,
  type AdminMutationRequest,
  createAdminApiClient,
  type OwnerDownloadArtifact,
} from "../../../apps/admin/src/api/owner-console-client";
import type {ConsentListView} from "../../../apps/admin/src/api/consent-contract";
import type {components} from "../../../apps/admin/src/api/generated/admin-v1";

declare const client: ReturnType<typeof createAdminApiClient>;
declare const stepUp: Parameters<typeof client.mutate>[1];

const profileId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f";
const profileConsents: Promise<ConsentListView> = client.profileConsents(profileId);
void profileConsents;
declare const consentList: Awaited<typeof profileConsents>;
const nullableDecisionTime: string | null = consentList.consents[0].updated_at;
const closedConsentState:
  | "authority_changed"
  | "expired"
  | "granted"
  | "missing"
  | "not_yet_valid"
  | "revoked" = consentList.consents[0].state;
void nullableDecisionTime;
void closedConsentState;
// @ts-expect-error The public facade projection omits generated schema definitions.
void consentList.$defs;

const exportRequest: AdminMutationRequest = {
  method: "POST",
  path: "/api/v1/profiles/{profile_id}/exports",
  pathParams: {profile_id: profileId},
  payload: {
    desired_export: {format: "ttbk", scope: "whole_profile"},
    exact_label: "Cafe\u0301",
  },
};
const deleteRequest: AdminMutationRequest = {
  method: "DELETE",
  path: "/api/v1/profiles/{profile_id}",
  pathParams: {profile_id: profileId},
  payload: {exact_label: "Cafe\u0301"},
};

void client.mutate(exportRequest, stepUp);
void client.mutate(deleteRequest, stepUp);
const downloadArtifact: Promise<OwnerDownloadArtifact> = client.downloadOneTime(
  "download-token-0000000000000000001",
);
void downloadArtifact;
const firstBackupPage = client.backupPage();
const nextBackupPage = client.backupPage("curh_v1_AAAAAAAAAAAAAAAA");
const nullBackupPage = client.backupPage(null);
void firstBackupPage;
void nextBackupPage;
void nullBackupPage;

declare const providerRead: AdminReadViews["providers"];
const nullableRuntimeIdentityObservation: string | null =
  providerRead.runtime_identity_observed_at;
const nullableProviderConfiguration: boolean | null =
  providerRead.providers[0].configuration_enabled;
const providerAggregateTimestamp: null = providerRead.providers[0].updated_at;
const closedReviewState:
  | "current"
  | "drifted"
  | "invalid"
  | "missing"
  | "not_covered"
  | "not_yet_valid"
  | "stale"
  | "unavailable" = providerRead.providers[0].routes[0].review_state;
void nullableRuntimeIdentityObservation;
void nullableProviderConfiguration;
void providerAggregateTimestamp;
void closedReviewState;
// @ts-expect-error GET provider projections do not expose the legacy mutable enabled field.
void providerRead.providers[0].enabled;

declare const budgetRead: AdminReadViews["budget"];
const nullableRecordedAmount: number | null = budgetRead.spent_micros_sgd;
const budgetAggregateTimestamp: null = budgetRead.updated_at;
void nullableRecordedAmount;
void budgetAggregateTimestamp;
const incompleteBudget: AdminReadViews["budget"] = {
  ...budgetRead,
  // @ts-expect-error GET budget projections require an accounting state.
  accounting_state: undefined,
};
void incompleteBudget;

type LegacyProviderMutationView = Omit<
  components["schemas"]["tuntun_core.api.owner_admin_dtos.ProviderView"],
  "$defs"
>;
type LegacyBudgetMutationView = Omit<
  components["schemas"]["tuntun_core.api.owner_admin_dtos.BudgetView"],
  "$defs"
>;
declare const legacyProviderMutation: LegacyProviderMutationView;
declare const legacyBudgetMutation: LegacyBudgetMutationView;
const preservedProviderEnabled: boolean = legacyProviderMutation.enabled;
const preservedBudgetUpdatedAt: string = legacyBudgetMutation.updated_at;
void preservedProviderEnabled;
void preservedBudgetUpdatedAt;

declare const backupPage: Awaited<typeof firstBackupPage>;
const nullableSummaryLabel: string | null = backupPage.items[0].confirmation_label;
void nullableSummaryLabel;
const sessionRevision: number = client.sessionRevision();
void sessionRevision;
const stopSessionChanges = client.subscribeSessionChanges((revision) => {
  const nextRevision: number = revision;
  void nextRevision;
});
stopSessionChanges();
// @ts-expect-error Nullable list labels are not valid restore payload labels.
const invalidRestoreRequest: AdminMutationRequest = {
  method: "POST",
  path: "/api/v1/backups/{backup_id}/restore",
  pathParams: {backup_id: backupPage.items[0].backup_handle},
  payload: {exact_label: backupPage.items[0].confirmation_label},
};
void invalidRestoreRequest;

// @ts-expect-error Profile export is a generated POST operation.
const wrongExportMethod: AdminMutationRequest = {
  method: "DELETE",
  path: "/api/v1/profiles/{profile_id}/exports",
  pathParams: {profile_id: profileId},
  payload: {
    desired_export: {format: "ttbk", scope: "whole_profile"},
    exact_label: "Adult profile",
  },
};
void wrongExportMethod;

// @ts-expect-error Generated profile exports only support the ttbk format.
const invalidExportIntent: AdminMutationRequest = {
  method: "POST",
  path: "/api/v1/profiles/{profile_id}/exports",
  pathParams: {profile_id: profileId},
  payload: {
    desired_export: {
      format: "json",
      scope: "whole_profile",
    },
    exact_label: "Adult profile",
  },
};
void invalidExportIntent;

const callerEnvelope: AdminMutationRequest = {
  method: "DELETE",
  path: "/api/v1/profiles/{profile_id}",
  pathParams: {profile_id: profileId},
  payload: {
    exact_label: "Adult profile",
    // @ts-expect-error Mutation envelope fields are owned by the low-level client.
    idempotency_key: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b",
  },
};
void callerEnvelope;
