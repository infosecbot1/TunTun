import {
  type AdminMutationRequest,
  createAdminApiClient,
  type OwnerDownloadArtifact,
} from "../../../apps/admin/src/api/owner-console-client";

declare const client: ReturnType<typeof createAdminApiClient>;
declare const stepUp: Parameters<typeof client.mutate>[1];

const profileId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f";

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
