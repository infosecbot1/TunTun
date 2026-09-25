# memory-read-contract incremental review final-v2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/admin/src/api/client.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/apps/admin/src/api/client.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/client.ts
index 417550c..9589535 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/apps/admin/src/api/client.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/client.ts
@@ -182,21 +182,21 @@ const OWNER_READ_QUERY_PARAMETERS = {
   "/api/v1/backups": {
     cursor: {kind: "cursor"},
   },
   "/api/v1/profiles": {
     active: {kind: "boolean"},
     cursor: {kind: "cursor"},
     limit: {kind: "limit", minimum: 1, maximum: 100},
     profile_class: {kind: "token", maximumLength: 64},
   },
   "/api/v1/memories": {
-    consent_health: {kind: "list", maximumItems: 4, itemMaximumLength: 64},
+    consent_health: {kind: "list", maximumItems: 5, itemMaximumLength: 64},
     created_after: {kind: "date_time"},
     created_before: {kind: "date_time"},
     cursor: {kind: "cursor"},
     expires_before: {kind: "date_time"},
     kinds: {kind: "list", maximumItems: 7, itemMaximumLength: 64},
     limit: {kind: "limit", minimum: 1, maximum: 100},
     profile_id: {kind: "uuid"},
     review_before: {kind: "date_time"},
     sensitivity_bands: {kind: "list", maximumItems: 3, itemMaximumLength: 64},
     states: {kind: "list", maximumItems: 4, itemMaximumLength: 64},
@@ -2029,21 +2029,27 @@ function requirePathSegment(
     throw new TuntunClientProtocolError(`path parameter is invalid: ${name}`);
   }
   return value;
 }
 
 function pathSegmentMatchesRule(value: string, rule: PathParameterRule | undefined): boolean {
   if (rule === undefined || rule === "slug") return /^[a-z][a-z0-9_]{0,63}$/.test(value);
   if (rule === "uuid") return UUID_VALUE.test(value);
   if (rule === "provider") return /^[a-z][a-z0-9_]{0,63}$/.test(value);
   if (rule === "gesture") return value === "nod";
-  if (rule === "memory_handle") return /^memh_v1_[A-Za-z0-9_]+$/.test(value) && value.length <= 128;
+  if (rule === "memory_handle") {
+    return (
+      /^memh_v1_[A-Za-z0-9_]+$/.test(value) &&
+      value.length >= 16 &&
+      value.length <= 128
+    );
+  }
   if (rule === "approval_handle") return /^appr_[A-Za-z0-9_-]{11,123}$/.test(value);
   if (rule === "backup_handle") {
     return /^backh_v1_[A-Za-z0-9_]+$/.test(value) && value.length <= 128;
   }
   if (rule === "one_time_token") return ONE_TIME_TOKEN_VALUE.test(value);
   return false;
 }
 
 function querySpecFor(routeTemplate: string): QueryParameterSpec | undefined {
   return OWNER_READ_QUERY_PARAMETER_LOOKUP[routeTemplate as OwnerJsonReadPath];

## apps/admin/src/api/generated/admin-v1.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/apps/admin/src/api/generated/admin-v1.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/generated/admin-v1.ts
index 9bc1701..56b3c13 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/apps/admin/src/api/generated/admin-v1.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/generated/admin-v1.ts
@@ -11279,44 +11279,44 @@ export interface components {
                      * Occurred At
                      * Format: date-time
                      */
                     occurred_at: string;
                     /** Participant Handles */
                     participant_handles: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"]["$defs"]["OpaqueParticipantHandle"][];
                 };
                 /** @enum {string} */
                 MemoryAudienceValue: "subject_private" | "guardian_child" | "household_adults" | "household_all";
                 /** @enum {string} */
-                MemoryConsentHealthState: "current" | "review_due" | "stale" | "blocked";
+                MemoryConsentHealthState: "current" | "review_due" | "stale" | "blocked" | "unavailable";
                 /** MemoryConsentHealthView */
                 MemoryConsentHealthView: {
                     state: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"]["$defs"]["MemoryConsentHealthState"];
                     /** Next Review At */
                     next_review_at: string | null;
                 };
                 MemoryContentView: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"]["$defs"]["WorkingMemoryContentView"] | components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"]["$defs"]["EpisodicMemoryContentView"] | components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"]["$defs"]["SemanticMemoryContentView"] | components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"]["$defs"]["PreferenceMemoryContentView"] | components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"]["$defs"]["ProceduralMemoryContentView"] | components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"]["$defs"]["RelationalMemoryContentView"] | components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"]["$defs"]["PolicyMemoryContentView"];
                 /** @enum {string} */
-                MemoryCountBand: "none" | "single" | "few" | "many";
+                MemoryCountBand: "none" | "single" | "few" | "many" | "unavailable";
                 /** MemoryCountImpactView */
                 MemoryCountImpactView: {
                     related_count_band: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"]["$defs"]["MemoryCountBand"];
                     /** Pending Lifecycle Actions */
                     pending_lifecycle_actions: number;
                 };
                 /** @enum {string} */
                 MemoryKindValue: "working" | "episodic" | "semantic" | "preference" | "procedural" | "relational" | "policy";
                 /** @enum {string} */
                 MemoryLifecycleState: "active" | "expired" | "suspended" | "pending_delete";
                 /** @enum {string} */
                 MemorySensitivityValue: "public" | "household" | "personal" | "sensitive" | "restricted";
                 /** @enum {string} */
-                MemoryStorageBand: "none" | "low" | "moderate" | "high";
+                MemoryStorageBand: "none" | "low" | "moderate" | "high" | "unavailable";
                 /** MemoryStorageImpactView */
                 MemoryStorageImpactView: {
                     storage_band: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"]["$defs"]["MemoryStorageBand"];
                     /** Pending Erasure */
                     pending_erasure: boolean;
                 };
                 OpaqueMemoryHandle: string;
                 OpaqueParticipantHandle: string;
                 OpaqueProfileHandle: string;
                 /** PolicyMemoryContentView */
@@ -11397,31 +11397,31 @@ export interface components {
                 };
             };
         };
         /** MemoryConsentHealthView */
         "tuntun_core.api.identity_memory_dtos.MemoryConsentHealthView": {
             state: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryConsentHealthView"]["$defs"]["MemoryConsentHealthState"];
             /** Next Review At */
             next_review_at: string | null;
             $defs: {
                 /** @enum {string} */
-                MemoryConsentHealthState: "current" | "review_due" | "stale" | "blocked";
+                MemoryConsentHealthState: "current" | "review_due" | "stale" | "blocked" | "unavailable";
             };
         };
         /** MemoryCountImpactView */
         "tuntun_core.api.identity_memory_dtos.MemoryCountImpactView": {
             related_count_band: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryCountImpactView"]["$defs"]["MemoryCountBand"];
             /** Pending Lifecycle Actions */
             pending_lifecycle_actions: number;
             $defs: {
                 /** @enum {string} */
-                MemoryCountBand: "none" | "single" | "few" | "many";
+                MemoryCountBand: "none" | "single" | "few" | "many" | "unavailable";
             };
         };
         /** MemoryDeleteRequest */
         "tuntun_core.api.identity_memory_dtos.MemoryDeleteRequest": {
             /**
              * Idempotency Key
              * Format: uuid
              */
             idempotency_key: string;
             /** Step Up Grant Id */
@@ -11526,228 +11526,102 @@ export interface components {
             expires_before: string | null;
             /**
              * Limit
              * @default 50
              */
             limit: number;
             /** @default null */
             cursor: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryFilter"]["$defs"]["OwnerApiCursor"] | null;
             $defs: {
                 /** @enum {string} */
-                MemoryConsentHealthState: "current" | "review_due" | "stale" | "blocked";
+                MemoryConsentHealthState: "current" | "review_due" | "stale" | "blocked" | "unavailable";
                 /** @enum {string} */
                 MemoryKindValue: "working" | "episodic" | "semantic" | "preference" | "procedural" | "relational" | "policy";
                 /** @enum {string} */
                 MemoryLifecycleState: "active" | "expired" | "suspended" | "pending_delete";
                 /** @enum {string} */
                 MemorySensitivityBand: "low" | "personal" | "high";
                 OwnerApiCursor: string;
             };
         };
         /** MemoryListView */
         "tuntun_core.api.identity_memory_dtos.MemoryListView": {
             /** Items */
-            items: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemoryView"][];
+            items: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["OpaqueAdminMemoryView"][];
             next_cursor: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["OwnerApiCursor"] | null;
             $defs: {
-                /** EpisodicMemoryContentView */
-                EpisodicMemoryContentView: {
-                    /**
-                     * @description discriminator enum property added by openapi-typescript (enum property replaced by openapi-typescript)
-                     * @enum {string}
-                     */
-                    kind: "episodic";
-                    event_summary: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["SafeMemoryText2000"];
-                    /**
-                     * Occurred At
-                     * Format: date-time
-                     */
-                    occurred_at: string;
-                    /** Participant Handles */
-                    participant_handles: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["OpaqueParticipantHandle"][];
-                };
                 /** @enum {string} */
-                MemoryAudienceValue: "subject_private" | "guardian_child" | "household_adults" | "household_all";
-                /** MemoryBodyView */
-                MemoryBodyView: {
-                    /**
-                     * @description discriminator enum property added by openapi-typescript (enum property replaced by openapi-typescript)
-                     * @enum {string}
-                     */
-                    projection_kind: "authorized_body";
-                    memory_handle: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["OpaqueMemoryHandle"];
-                    kind: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemoryKindValue"];
-                    state: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemoryLifecycleState"];
-                    audience: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemoryAudienceValue"];
-                    sensitivity: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemorySensitivityValue"];
-                    /**
-                     * Created At
-                     * Format: date-time
-                     */
-                    created_at: string;
-                    /** Review At */
-                    review_at: string | null;
-                    /** Expires At */
-                    expires_at: string | null;
-                    storage_impact: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemoryStorageImpactView"];
-                    count_impact: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemoryCountImpactView"];
-                    consent_health: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemoryConsentHealthView"];
-                    content: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemoryContentView"];
-                };
-                /** @enum {string} */
-                MemoryConsentHealthState: "current" | "review_due" | "stale" | "blocked";
+                MemoryConsentHealthState: "current" | "review_due" | "stale" | "blocked" | "unavailable";
                 /** MemoryConsentHealthView */
                 MemoryConsentHealthView: {
                     state: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemoryConsentHealthState"];
                     /** Next Review At */
                     next_review_at: string | null;
                 };
-                MemoryContentView: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["WorkingMemoryContentView"] | components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["EpisodicMemoryContentView"] | components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["SemanticMemoryContentView"] | components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["PreferenceMemoryContentView"] | components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["ProceduralMemoryContentView"] | components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["RelationalMemoryContentView"] | components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["PolicyMemoryContentView"];
                 /** @enum {string} */
-                MemoryCountBand: "none" | "single" | "few" | "many";
+                MemoryCountBand: "none" | "single" | "few" | "many" | "unavailable";
                 /** MemoryCountImpactView */
                 MemoryCountImpactView: {
                     related_count_band: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemoryCountBand"];
                     /** Pending Lifecycle Actions */
                     pending_lifecycle_actions: number;
                 };
                 /** @enum {string} */
                 MemoryKindValue: "working" | "episodic" | "semantic" | "preference" | "procedural" | "relational" | "policy";
                 /** @enum {string} */
                 MemoryLifecycleState: "active" | "expired" | "suspended" | "pending_delete";
                 /** @enum {string} */
                 MemorySensitivityBand: "low" | "personal" | "high";
                 /** @enum {string} */
-                MemorySensitivityValue: "public" | "household" | "personal" | "sensitive" | "restricted";
-                /** @enum {string} */
-                MemoryStorageBand: "none" | "low" | "moderate" | "high";
+                MemoryStorageBand: "none" | "low" | "moderate" | "high" | "unavailable";
                 /** MemoryStorageImpactView */
                 MemoryStorageImpactView: {
                     storage_band: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemoryStorageBand"];
                     /** Pending Erasure */
                     pending_erasure: boolean;
                 };
-                MemoryView: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["OpaqueAdminMemoryView"] | components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemoryBodyView"];
                 /** OpaqueAdminMemoryView */
                 OpaqueAdminMemoryView: {
                     /**
-                     * @description discriminator enum property added by openapi-typescript (enum property replaced by openapi-typescript)
-                     * @enum {string}
+                     * Projection Kind
+                     * @constant
                      */
                     projection_kind: "opaque_admin";
                     memory_handle: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["OpaqueMemoryHandle"];
                     kind: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemoryKindValue"];
                     state: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemoryLifecycleState"];
                     sensitivity_band: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemorySensitivityBand"];
                     /**
                      * Created At
                      * Format: date-time
                      */
                     created_at: string;
                     /** Review At */
                     review_at: string | null;
                     /** Expires At */
                     expires_at: string | null;
                     storage_impact: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemoryStorageImpactView"];
                     count_impact: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemoryCountImpactView"];
                     consent_health: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemoryConsentHealthView"];
                 };
                 OpaqueMemoryHandle: string;
-                OpaqueParticipantHandle: string;
-                OpaqueProfileHandle: string;
                 OwnerApiCursor: string;
-                /** PolicyMemoryContentView */
-                PolicyMemoryContentView: {
-                    /**
-                     * @description discriminator enum property added by openapi-typescript (enum property replaced by openapi-typescript)
-                     * @enum {string}
-                     */
-                    kind: "policy";
-                    key: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["SafeMemoryText128"];
-                    /** Value */
-                    value: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["SafeMemoryText2000"] | boolean | number;
-                };
-                /** PreferenceMemoryContentView */
-                PreferenceMemoryContentView: {
-                    /**
-                     * @description discriminator enum property added by openapi-typescript (enum property replaced by openapi-typescript)
-                     * @enum {string}
-                     */
-                    kind: "preference";
-                    category: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["SafeMemoryText128"];
-                    key: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["SafeMemoryText128"];
-                    value: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["SafeMemoryText2000"];
-                    /** Strength Micros */
-                    strength_micros: number;
-                };
-                /** ProceduralMemoryContentView */
-                ProceduralMemoryContentView: {
-                    /**
-                     * @description discriminator enum property added by openapi-typescript (enum property replaced by openapi-typescript)
-                     * @enum {string}
-                     */
-                    kind: "procedural";
-                    name: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["SafeMemoryText256"];
-                    /** Steps */
-                    steps: string[];
-                    /** @default null */
-                    tool_label: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["SafeMemoryText128"] | null;
-                };
-                /** RelationalMemoryContentView */
-                RelationalMemoryContentView: {
-                    /**
-                     * @description discriminator enum property added by openapi-typescript (enum property replaced by openapi-typescript)
-                     * @enum {string}
-                     */
-                    kind: "relational";
-                    subject_profile_handle: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["OpaqueProfileHandle"];
-                    relation: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["SafeMemoryText128"];
-                    object_profile_handle: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["OpaqueProfileHandle"];
-                    /** @default null */
-                    note: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["SafeMemoryText1000"] | null;
-                };
-                SafeMemoryText1000: string;
-                SafeMemoryText128: string;
-                SafeMemoryText2000: string;
-                SafeMemoryText256: string;
-                /** SemanticMemoryContentView */
-                SemanticMemoryContentView: {
-                    /**
-                     * @description discriminator enum property added by openapi-typescript (enum property replaced by openapi-typescript)
-                     * @enum {string}
-                     */
-                    kind: "semantic";
-                    subject: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["SafeMemoryText256"];
-                    predicate: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["SafeMemoryText128"];
-                    object: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["SafeMemoryText2000"];
-                };
-                /** WorkingMemoryContentView */
-                WorkingMemoryContentView: {
-                    /**
-                     * @description discriminator enum property added by openapi-typescript (enum property replaced by openapi-typescript)
-                     * @enum {string}
-                     */
-                    kind: "working";
-                    state_summary: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["SafeMemoryText2000"];
-                    /** Unresolved Intents */
-                    unresolved_intents: string[];
-                };
             };
         };
         /** MemoryStorageImpactView */
         "tuntun_core.api.identity_memory_dtos.MemoryStorageImpactView": {
             storage_band: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryStorageImpactView"]["$defs"]["MemoryStorageBand"];
             /** Pending Erasure */
             pending_erasure: boolean;
             $defs: {
                 /** @enum {string} */
-                MemoryStorageBand: "none" | "low" | "moderate" | "high";
+                MemoryStorageBand: "none" | "low" | "moderate" | "high" | "unavailable";
             };
         };
         "tuntun_core.api.identity_memory_dtos.MemoryView": components["schemas"]["tuntun_core.api.identity_memory_dtos.OpaqueAdminMemoryView"] | components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"];
         /** OpaqueAdminMemoryView */
         "tuntun_core.api.identity_memory_dtos.OpaqueAdminMemoryView": {
             /**
              * @description discriminator enum property added by openapi-typescript
              * @enum {string}
              */
             projection_kind: "opaque_admin";
@@ -11762,43 +11636,43 @@ export interface components {
             created_at: string;
             /** Review At */
             review_at: string | null;
             /** Expires At */
             expires_at: string | null;
             storage_impact: components["schemas"]["tuntun_core.api.identity_memory_dtos.OpaqueAdminMemoryView"]["$defs"]["MemoryStorageImpactView"];
             count_impact: components["schemas"]["tuntun_core.api.identity_memory_dtos.OpaqueAdminMemoryView"]["$defs"]["MemoryCountImpactView"];
             consent_health: components["schemas"]["tuntun_core.api.identity_memory_dtos.OpaqueAdminMemoryView"]["$defs"]["MemoryConsentHealthView"];
             $defs: {
                 /** @enum {string} */
-                MemoryConsentHealthState: "current" | "review_due" | "stale" | "blocked";
+                MemoryConsentHealthState: "current" | "review_due" | "stale" | "blocked" | "unavailable";
                 /** MemoryConsentHealthView */
                 MemoryConsentHealthView: {
                     state: components["schemas"]["tuntun_core.api.identity_memory_dtos.OpaqueAdminMemoryView"]["$defs"]["MemoryConsentHealthState"];
                     /** Next Review At */
                     next_review_at: string | null;
                 };
                 /** @enum {string} */
-                MemoryCountBand: "none" | "single" | "few" | "many";
+                MemoryCountBand: "none" | "single" | "few" | "many" | "unavailable";
                 /** MemoryCountImpactView */
                 MemoryCountImpactView: {
                     related_count_band: components["schemas"]["tuntun_core.api.identity_memory_dtos.OpaqueAdminMemoryView"]["$defs"]["MemoryCountBand"];
                     /** Pending Lifecycle Actions */
                     pending_lifecycle_actions: number;
                 };
                 /** @enum {string} */
                 MemoryKindValue: "working" | "episodic" | "semantic" | "preference" | "procedural" | "relational" | "policy";
                 /** @enum {string} */
                 MemoryLifecycleState: "active" | "expired" | "suspended" | "pending_delete";
                 /** @enum {string} */
                 MemorySensitivityBand: "low" | "personal" | "high";
                 /** @enum {string} */
-                MemoryStorageBand: "none" | "low" | "moderate" | "high";
+                MemoryStorageBand: "none" | "low" | "moderate" | "high" | "unavailable";
                 /** MemoryStorageImpactView */
                 MemoryStorageImpactView: {
                     storage_band: components["schemas"]["tuntun_core.api.identity_memory_dtos.OpaqueAdminMemoryView"]["$defs"]["MemoryStorageBand"];
                     /** Pending Erasure */
                     pending_erasure: boolean;
                 };
                 OpaqueMemoryHandle: string;
             };
         };
         /** PolicyMemoryContentView */
@@ -14009,235 +13883,97 @@ export interface components {
                     source_cap: number;
                     /** Pass Cap */
                     pass_cap: number;
                     /** Experimental Expires At */
                     experimental_expires_at: string | null;
                 };
             };
         };
         /** EpisodicMemoryContentView */
         EpisodicMemoryContentView: {
-            /**
-             * @description discriminator enum property added by openapi-typescript (enum property replaced by openapi-typescript)
-             * @enum {string}
-             */
-            kind: "episodic";
-            event_summary: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["SafeMemoryText2000"];
-            /**
-             * Occurred At
-             * Format: date-time
-             */
-            occurred_at: string;
-            /** Participant Handles */
-            participant_handles: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["OpaqueParticipantHandle"][];
-        };
-        /** PolicyMemoryContentView */
-        PolicyMemoryContentView: {
-            /**
-             * @description discriminator enum property added by openapi-typescript (enum property replaced by openapi-typescript)
-             * @enum {string}
-             */
-            kind: "policy";
-            key: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["SafeMemoryText128"];
-            /** Value */
-            value: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["SafeMemoryText2000"] | boolean | number;
-        };
-        /** PreferenceMemoryContentView */
-        PreferenceMemoryContentView: {
-            /**
-             * @description discriminator enum property added by openapi-typescript (enum property replaced by openapi-typescript)
-             * @enum {string}
-             */
-            kind: "preference";
-            category: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["SafeMemoryText128"];
-            key: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["SafeMemoryText128"];
-            value: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["SafeMemoryText2000"];
-            /** Strength Micros */
-            strength_micros: number;
-        };
-        /** ProceduralMemoryContentView */
-        ProceduralMemoryContentView: {
-            /**
-             * @description discriminator enum property added by openapi-typescript (enum property replaced by openapi-typescript)
-             * @enum {string}
-             */
-            kind: "procedural";
-            name: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["SafeMemoryText256"];
-            /** Steps */
-            steps: string[];
-            /** @default null */
-            tool_label: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["SafeMemoryText128"] | null;
-        };
-        /** RelationalMemoryContentView */
-        RelationalMemoryContentView: {
-            /**
-             * @description discriminator enum property added by openapi-typescript (enum property replaced by openapi-typescript)
-             * @enum {string}
-             */
-            kind: "relational";
-            subject_profile_handle: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["OpaqueProfileHandle"];
-            relation: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["SafeMemoryText128"];
-            object_profile_handle: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["OpaqueProfileHandle"];
-            /** @default null */
-            note: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["SafeMemoryText1000"] | null;
-        };
-        /** SemanticMemoryContentView */
-        SemanticMemoryContentView: {
-            /**
-             * @description discriminator enum property added by openapi-typescript (enum property replaced by openapi-typescript)
-             * @enum {string}
-             */
-            kind: "semantic";
-            subject: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["SafeMemoryText256"];
-            predicate: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["SafeMemoryText128"];
-            object: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["SafeMemoryText2000"];
-        };
-        /** WorkingMemoryContentView */
-        WorkingMemoryContentView: {
-            /**
-             * @description discriminator enum property added by openapi-typescript (enum property replaced by openapi-typescript)
-             * @enum {string}
-             */
-            kind: "working";
-            state_summary: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["SafeMemoryText2000"];
-            /** Unresolved Intents */
-            unresolved_intents: string[];
-        };
-        /** MemoryBodyView */
-        MemoryBodyView: {
-            /**
-             * @description discriminator enum property added by openapi-typescript (enum property replaced by openapi-typescript)
-             * @enum {string}
-             */
-            projection_kind: "authorized_body";
-            memory_handle: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["OpaqueMemoryHandle"];
-            kind: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemoryKindValue"];
-            state: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemoryLifecycleState"];
-            audience: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemoryAudienceValue"];
-            sensitivity: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemorySensitivityValue"];
-            /**
-             * Created At
-             * Format: date-time
-             */
-            created_at: string;
-            /** Review At */
-            review_at: string | null;
-            /** Expires At */
-            expires_at: string | null;
-            storage_impact: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemoryStorageImpactView"];
-            count_impact: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemoryCountImpactView"];
-            consent_health: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemoryConsentHealthView"];
-            content: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemoryContentView"];
-        };
-        /** OpaqueAdminMemoryView */
-        OpaqueAdminMemoryView: {
-            /**
-             * @description discriminator enum property added by openapi-typescript (enum property replaced by openapi-typescript)
-             * @enum {string}
-             */
-            projection_kind: "opaque_admin";
-            memory_handle: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["OpaqueMemoryHandle"];
-            kind: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemoryKindValue"];
-            state: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemoryLifecycleState"];
-            sensitivity_band: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemorySensitivityBand"];
-            /**
-             * Created At
-             * Format: date-time
-             */
-            created_at: string;
-            /** Review At */
-            review_at: string | null;
-            /** Expires At */
-            expires_at: string | null;
-            storage_impact: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemoryStorageImpactView"];
-            count_impact: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemoryCountImpactView"];
-            consent_health: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryListView"]["$defs"]["MemoryConsentHealthView"];
-        };
-        /** EpisodicMemoryContentView */
-        "$defs-EpisodicMemoryContentView": {
             /**
              * @description discriminator enum property added by openapi-typescript (enum property replaced by openapi-typescript)
              * @enum {string}
              */
             kind: "episodic";
             event_summary: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"]["$defs"]["SafeMemoryText2000"];
             /**
              * Occurred At
              * Format: date-time
              */
             occurred_at: string;
             /** Participant Handles */
             participant_handles: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"]["$defs"]["OpaqueParticipantHandle"][];
         };
         /** PolicyMemoryContentView */
-        "$defs-PolicyMemoryContentView": {
+        PolicyMemoryContentView: {
             /**
              * @description discriminator enum property added by openapi-typescript (enum property replaced by openapi-typescript)
              * @enum {string}
              */
             kind: "policy";
             key: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"]["$defs"]["SafeMemoryText128"];
             /** Value */
             value: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"]["$defs"]["SafeMemoryText2000"] | boolean | number;
         };
         /** PreferenceMemoryContentView */
-        "$defs-PreferenceMemoryContentView": {
+        PreferenceMemoryContentView: {
             /**
              * @description discriminator enum property added by openapi-typescript (enum property replaced by openapi-typescript)
              * @enum {string}
              */
             kind: "preference";
             category: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"]["$defs"]["SafeMemoryText128"];
             key: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"]["$defs"]["SafeMemoryText128"];
             value: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"]["$defs"]["SafeMemoryText2000"];
             /** Strength Micros */
             strength_micros: number;
         };
         /** ProceduralMemoryContentView */
-        "$defs-ProceduralMemoryContentView": {
+        ProceduralMemoryContentView: {
             /**
              * @description discriminator enum property added by openapi-typescript (enum property replaced by openapi-typescript)
              * @enum {string}
              */
             kind: "procedural";
             name: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"]["$defs"]["SafeMemoryText256"];
             /** Steps */
             steps: string[];
             /** @default null */
             tool_label: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"]["$defs"]["SafeMemoryText128"] | null;
         };
         /** RelationalMemoryContentView */
-        "$defs-RelationalMemoryContentView": {
+        RelationalMemoryContentView: {
             /**
              * @description discriminator enum property added by openapi-typescript (enum property replaced by openapi-typescript)
              * @enum {string}
              */
             kind: "relational";
             subject_profile_handle: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"]["$defs"]["OpaqueProfileHandle"];
             relation: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"]["$defs"]["SafeMemoryText128"];
             object_profile_handle: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"]["$defs"]["OpaqueProfileHandle"];
             /** @default null */
             note: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"]["$defs"]["SafeMemoryText1000"] | null;
         };
         /** SemanticMemoryContentView */
-        "$defs-SemanticMemoryContentView": {
+        SemanticMemoryContentView: {
             /**
              * @description discriminator enum property added by openapi-typescript (enum property replaced by openapi-typescript)
              * @enum {string}
              */
             kind: "semantic";
             subject: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"]["$defs"]["SafeMemoryText256"];
             predicate: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"]["$defs"]["SafeMemoryText128"];
             object: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"]["$defs"]["SafeMemoryText2000"];
         };
         /** WorkingMemoryContentView */
-        "$defs-WorkingMemoryContentView": {
+        WorkingMemoryContentView: {
             /**
              * @description discriminator enum property added by openapi-typescript (enum property replaced by openapi-typescript)
              * @enum {string}
              */
             kind: "working";
             state_summary: components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"]["$defs"]["SafeMemoryText2000"];
             /** Unresolved Intents */
             unresolved_intents: string[];
         };
         /** EpisodicContent */

## apps/admin/src/api/owner-console-client.test.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/apps/admin/src/api/owner-console-client.test.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.test.ts
index 4c1f458..72a1dd5 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/apps/admin/src/api/owner-console-client.test.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.test.ts
@@ -1,27 +1,32 @@
 import {afterEach, describe, expect, it, vi} from "vitest";
 
 import type {LoopbackProofInput} from "./client";
+import type {components} from "./generated/admin-v1";
 import {
   createAdminApiClient,
   type FetchLike,
   type LoopbackSessionView,
 } from "./owner-console-client";
 
 const token = "t".repeat(43);
 const csrfToken = "c".repeat(43);
 const initialNonce = "n".repeat(43);
 const secondNonce = "o".repeat(43);
 const thirdNonce = "p".repeat(43);
 const fourthNonce = "q".repeat(43);
 const fifthNonce = "r".repeat(43);
 const backupCursor = `curh_v1_${"A".repeat(116)}`;
+type AuthorizedBodyMemoryView = Omit<
+  components["schemas"]["tuntun_core.api.identity_memory_dtos.MemoryBodyView"],
+  "$defs"
+>;
 
 function deferred<T>() {
   let resolve!: (value: T | PromiseLike<T>) => void;
   let reject!: (reason?: unknown) => void;
   const promise = new Promise<T>((resolvePromise, rejectPromise) => {
     resolve = resolvePromise;
     reject = rejectPromise;
   });
   return {promise, reject, resolve};
 }
@@ -35,20 +40,60 @@ function backupSummary(overrides: Record<string, unknown> = {}) {
     created_at: "2026-09-20T09:00:00Z",
     expires_at: null,
     integrity_state: "not_verified",
     manifest_hash_hex: null,
     size_band: "small",
     state: "available",
     ...overrides,
   };
 }
 
+function memorySummary(overrides: Record<string, unknown> = {}) {
+  return {
+    consent_health: {next_review_at: null, state: "current"},
+    count_impact: {pending_lifecycle_actions: 0, related_count_band: "single"},
+    created_at: "2026-08-27T09:00:00Z",
+    expires_at: null,
+    kind: "semantic",
+    memory_handle: "memh_v1_memory_0001",
+    projection_kind: "opaque_admin",
+    review_at: null,
+    sensitivity_band: "personal",
+    state: "active",
+    storage_impact: {pending_erasure: false, storage_band: "low"},
+    ...overrides,
+  };
+}
+
+function authorizedBodyMemory(): AuthorizedBodyMemoryView {
+  return {
+    audience: "subject_private",
+    consent_health: {next_review_at: null, state: "current"},
+    content: {
+      kind: "semantic",
+      object: "mangoes",
+      predicate: "likes",
+      subject: "speaker",
+    },
+    count_impact: {pending_lifecycle_actions: 0, related_count_band: "single"},
+    created_at: "2026-08-27T09:00:00Z",
+    expires_at: null,
+    kind: "semantic",
+    memory_handle: "memh_v1_memory_body_0001",
+    projection_kind: "authorized_body",
+    review_at: null,
+    sensitivity: "personal",
+    state: "active",
+    storage_impact: {pending_erasure: false, storage_band: "low"},
+  };
+}
+
 function jsonResponse(status: number, value: unknown, nonce?: string): Response {
   return new Response(canonicalJson(value), {
     status,
     headers: {
       "Cache-Control": "no-store",
       "Content-Type": "application/json",
       ...(nonce === undefined ? {} : {"DPoP-Nonce": nonce}),
     },
   });
 }
@@ -537,20 +582,226 @@ describe("owner console browser client", () => {
     vi.spyOn(globalThis, "fetch").mockImplementation(fetchImpl);
     const client = createAdminApiClient({
       baseOrigin: "http://127.0.0.1:4173",
       initialSession: session(),
       signProof: async () => "proof.signature",
     });
 
     await expect(client.read("profiles")).resolves.toEqual(profileList);
   });
 
+  it("accepts only truthful opaque memory list projections", async () => {
+    Object.defineProperty(window, "location", {
+      configurable: true,
+      value: new URL("http://127.0.0.1:4173/"),
+    });
+    const currentWithoutReview = memorySummary();
+    const unavailable = memorySummary({
+      consent_health: {next_review_at: null, state: "unavailable"},
+      count_impact: {
+        pending_lifecycle_actions: 0,
+        related_count_band: "unavailable",
+      },
+      storage_impact: {pending_erasure: false, storage_band: "unavailable"},
+    });
+    const equivalentOffsetInstants = memorySummary({
+      consent_health: {
+        next_review_at: "2026-08-27T08:00:00.000500Z",
+        state: "current",
+      },
+      created_at: "2026-08-27T09:00:00.000500+01:00",
+      review_at: "2026-08-27T08:00:00.000500Z",
+    });
+    const pendingDeleteWithAction = memorySummary({
+      count_impact: {pending_lifecycle_actions: 1, related_count_band: "single"},
+      state: "pending_delete",
+    });
+    const maximumPendingActions = memorySummary({
+      count_impact: {pending_lifecycle_actions: 64, related_count_band: "single"},
+    });
+    const validPages = [
+      currentWithoutReview,
+      unavailable,
+      equivalentOffsetInstants,
+      pendingDeleteWithAction,
+      maximumPendingActions,
+    ].map((item) => ({items: [item], next_cursor: null}));
+    const responseRejectedItems = [
+      authorizedBodyMemory(),
+      memorySummary({
+        content: {
+          kind: "semantic",
+          object: "mangoes",
+          predicate: "likes",
+          subject: "speaker",
+        },
+      }),
+      memorySummary({audience: "subject_private"}),
+      memorySummary({sensitivity: "personal"}),
+    ];
+    const malformedItems = [
+      memorySummary({memory_handle: "memh_v1_short"}),
+      memorySummary({memory_handle: `memh_v1_${"a".repeat(121)}`}),
+      memorySummary({memory_handle: "memh_v1_bad-handle"}),
+      memorySummary({created_at: "2026-08-27T09:00:00"}),
+      memorySummary({review_at: "not-a-date"}),
+      memorySummary({expires_at: "2026-08-27"}),
+      memorySummary({review_at: "2026-08-27T08:59:59Z"}),
+      memorySummary({expires_at: "2026-08-27T08:59:59Z"}),
+      memorySummary({
+        expires_at: "2026-08-27T09:30:00Z",
+        review_at: "2026-08-27T10:00:00Z",
+      }),
+      memorySummary({state: "expired"}),
+      memorySummary({
+        storage_impact: {pending_erasure: true, storage_band: "low"},
+      }),
+      memorySummary({state: "pending_delete"}),
+      memorySummary({
+        consent_health: {next_review_at: null, state: "review_due"},
+      }),
+      memorySummary({consent_health: {next_review_at: null, state: "stale"}}),
+      memorySummary({
+        consent_health: {
+          next_review_at: "2026-09-27T09:00:00Z",
+          state: "blocked",
+        },
+      }),
+      memorySummary({
+        consent_health: {
+          next_review_at: "2026-09-27T09:00:00Z",
+          state: "unavailable",
+        },
+      }),
+      memorySummary({
+        consent_health: {
+          next_review_at: "2026-08-27T08:59:59Z",
+          state: "current",
+        },
+      }),
+      memorySummary({
+        consent_health: {
+          next_review_at: "2026-08-27T09:00:00.0008Z",
+          state: "current",
+        },
+        created_at: "2026-08-27T09:00:00.0009Z",
+      }),
+      memorySummary({
+        count_impact: {pending_lifecycle_actions: -1, related_count_band: "single"},
+      }),
+      memorySummary({
+        count_impact: {pending_lifecycle_actions: 65, related_count_band: "single"},
+      }),
+      memorySummary({
+        count_impact: {pending_lifecycle_actions: 1.5, related_count_band: "single"},
+      }),
+      memorySummary({
+        storage_impact: {
+          pending_erasure: false,
+          private_value: "must-not-pass",
+          storage_band: "low",
+        },
+      }),
+      memorySummary({
+        count_impact: {
+          pending_lifecycle_actions: 0,
+          private_value: "must-not-pass",
+          related_count_band: "single",
+        },
+      }),
+      memorySummary({
+        consent_health: {
+          next_review_at: null,
+          private_value: "must-not-pass",
+          state: "current",
+        },
+      }),
+    ];
+    const pages = [
+      ...validPages,
+      ...responseRejectedItems.map((item) => ({items: [item], next_cursor: null})),
+      ...malformedItems.map((item) => ({items: [item], next_cursor: null})),
+    ];
+    let responseIndex = 0;
+    const fetchImpl: FetchLike = vi.fn(async () => {
+      const index = responseIndex;
+      responseIndex += 1;
+      return jsonResponse(
+        200,
+        pages[index],
+        `${String(index).padStart(2, "0")}${"z".repeat(41)}`,
+      );
+    });
+    vi.spyOn(globalThis, "fetch").mockImplementation(fetchImpl);
+    const client = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      initialSession: session(),
+      signProof: async () => "proof.signature",
+    });
+
+    for (const page of validPages) {
+      await expect(client.read("memories")).resolves.toEqual(page);
+    }
+    for (let index = 0; index < responseRejectedItems.length; index += 1) {
+      await expect(client.read("memories")).rejects.toThrow(
+        "memories response is invalid",
+      );
+    }
+    for (let index = 0; index < malformedItems.length; index += 1) {
+      await expect(client.read("memories")).rejects.toThrow();
+    }
+  });
+
+  it("keeps approval impact bands narrower than memory-only unavailable bands", async () => {
+    Object.defineProperty(window, "location", {
+      configurable: true,
+      value: new URL("http://127.0.0.1:4173/"),
+    });
+    const approval = {
+      approval_id: "appr_unit_test_00001",
+      consent_health: "ok",
+      count_impact: "single",
+      created_at: "2026-08-27T09:00:00Z",
+      expires_at: "2026-08-27T10:00:00Z",
+      kind: "memory",
+      requires_step_up: true,
+      reviewed_at: null,
+      risk: "low",
+      sensitivity: "low",
+      state: "pending",
+      storage_impact: "low",
+      summary: "Approve server-prepared unit test action",
+    };
+    const pages = [
+      {items: [{...approval, storage_impact: "unavailable"}], next_cursor: null},
+      {items: [{...approval, count_impact: "unavailable"}], next_cursor: null},
+    ];
+    let responseIndex = 0;
+    vi.spyOn(globalThis, "fetch").mockImplementation(async () => {
+      const index = responseIndex;
+      responseIndex += 1;
+      return jsonResponse(200, pages[index], `${index}${"y".repeat(42)}`);
+    });
+    const client = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      initialSession: session(),
+      signProof: async () => "proof.signature",
+    });
+
+    await expect(client.read("approvals")).rejects.toThrow(
+      "approvals response is invalid",
+    );
+    await expect(client.read("approvals")).rejects.toThrow(
+      "approvals response is invalid",
+    );
+  });
+
   it("loads first and cursor backup pages through exact signed URLs", async () => {
     const calls: Array<Readonly<{url: string; init: RequestInit | undefined}>> = [];
     const signedUrls: string[] = [];
     const firstPage = {items: [backupSummary()], next_cursor: backupCursor};
     const nextPage = {
       items: [
         backupSummary({
           backup_handle: "backh_v1_backup_0002",
           confirmation_label: "post-deletion-0123456789ab-cdef01234567",
         }),

## apps/admin/src/api/owner-console-client.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/apps/admin/src/api/owner-console-client.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.ts
index f332f91..1ed99f0 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/apps/admin/src/api/owner-console-client.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.ts
@@ -1184,20 +1184,34 @@ const approvalKinds = new Set([
 const approvalStates = new Set(["approved", "expired", "pending", "rejected"]);
 const approvalRisks = new Set(["critical", "high", "low", "medium"]);
 const approvalSensitivityBands = new Set([
   "high",
   "low",
   "moderate",
   "restricted",
 ]);
 const storageImpactBands = new Set(["high", "low", "moderate", "none"]);
 const countImpactBands = new Set(["few", "many", "none", "single"]);
+const memoryStorageImpactBands = new Set([
+  "high",
+  "low",
+  "moderate",
+  "none",
+  "unavailable",
+]);
+const memoryCountImpactBands = new Set([
+  "few",
+  "many",
+  "none",
+  "single",
+  "unavailable",
+]);
 const auditCategories = new Set([
   "access",
   "auth",
   "backup",
   "budget",
   "consent",
   "download",
   "memory",
   "privacy",
   "profile",
@@ -1279,51 +1293,44 @@ const memoryKinds = new Set([
   "semantic",
   "working",
 ]);
 const memoryStates = new Set([
   "active",
   "expired",
   "pending_delete",
   "suspended",
 ]);
 const memorySensitivityBands = new Set(["high", "low", "personal"]);
-const memorySensitivityValues = new Set([
-  "household",
-  "personal",
-  "public",
-  "restricted",
-  "sensitive",
-]);
-const memoryAudienceValues = new Set([
-  "guardian_child",
-  "household_adults",
-  "household_all",
-  "subject_private",
+const memoryConsentStates = new Set([
+  "blocked",
+  "current",
+  "review_due",
+  "stale",
+  "unavailable",
 ]);
-const memoryConsentStates = new Set(["blocked", "current", "review_due", "stale"]);
 const ownerSearchResultKinds = new Set(["device", "owner_record", "route"]);
 const searchCitationStates = new Set([
   "not_started",
   "partial",
   "rejected",
   "validated",
 ]);
 const searchCloudStates = new Set(["OFFLINE_ONLY", "ONLINE_ALLOWED"]);
 const searchHealthStates = new Set(["disabled", "healthy", "unavailable"]);
 const searchWebModes = new Set([
   "controlled",
   "experimental_multi_pass",
   "no_web",
 ]);
 const searchReasonCodePattern = /^[a-z0-9][a-z0-9._-]{0,127}$/u;
 const awareRfc3339TimestampPattern =
-  /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$/u;
+  /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.(\d+))?(Z|[+-]\d{2}:\d{2})$/u;
 const ownerConsoleRouteIds = new Set([
   "ai-budget",
   "approvals",
   "audit",
   "backups",
   "family",
   "home",
   "memory",
   "people-identity",
   "privacy",
@@ -1360,21 +1367,21 @@ function isValidAdminRead(key: AdminReadKey, value: unknown): boolean {
       return (
         hasExactKeys(value, ["items", "next_cursor"]) &&
         (value.next_cursor === null ||
           (typeof value.next_cursor === "string" &&
             value.next_cursor.length >= 16 &&
             value.next_cursor.length <= 512 &&
             lifecycleCursorPattern.test(value.next_cursor))) &&
         isArrayOf(value.items, isBackupSummaryView)
       );
     case "memories":
-      return isPagedItemsView(value, isMemoryView);
+      return isPagedItemsView(value, isOpaqueMemoryView);
     case "profiles":
       return (
         hasExactKeys(value, ["next_cursor", "profiles"]) &&
         isNullableString(value.next_cursor) &&
         isArrayOf(value.profiles, isProfileSummaryView)
       );
     case "budget":
       return (
         hasExactKeys(value, [
           "generated_at",
@@ -1548,20 +1555,39 @@ function isAwareRfc3339Timestamp(value: unknown): value is string {
   const second = Number(secondText);
   if (year < 1) return false;
   if (month < 1 || month > 12) return false;
   if (day < 1 || day > new Date(Date.UTC(year, month, 0)).getUTCDate()) {
     return false;
   }
   if (hour > 23 || minute > 59 || second > 59) return false;
   return Number.isFinite(Date.parse(value));
 }
 
+function compareAwareRfc3339Timestamps(left: string, right: string): number {
+  const leftMatch = awareRfc3339TimestampPattern.exec(left);
+  const rightMatch = awareRfc3339TimestampPattern.exec(right);
+  if (leftMatch === null || rightMatch === null) {
+    throw new TypeError("timestamp comparison requires aware RFC3339 values");
+  }
+  const leftSeconds = Date.parse(`${left.slice(0, 19)}${leftMatch[8]}`) / 1_000;
+  const rightSeconds = Date.parse(`${right.slice(0, 19)}${rightMatch[8]}`) / 1_000;
+  if (leftSeconds !== rightSeconds) return leftSeconds < rightSeconds ? -1 : 1;
+
+  const leftFraction = leftMatch[7] ?? "";
+  const rightFraction = rightMatch[7] ?? "";
+  const width = Math.max(leftFraction.length, rightFraction.length);
+  const normalizedLeft = leftFraction.padEnd(width, "0");
+  const normalizedRight = rightFraction.padEnd(width, "0");
+  if (normalizedLeft === normalizedRight) return 0;
+  return normalizedLeft < normalizedRight ? -1 : 1;
+}
+
 function isBoundedSafeInteger(value: unknown, minimum: number, maximum: number): boolean {
   return Number.isSafeInteger(value) && Number(value) >= minimum && Number(value) <= maximum;
 }
 
 function isNonNegativeSafeInteger(value: unknown): boolean {
   return Number.isSafeInteger(value) && Number(value) >= 0;
 }
 
 function isNullableNonNegativeSafeInteger(value: unknown): boolean {
   return value === null || isNonNegativeSafeInteger(value);
@@ -1642,24 +1668,20 @@ function isNullableString(value: unknown): boolean {
 }
 
 function isString(value: unknown): value is string {
   return typeof value === "string";
 }
 
 function enumHas(values: ReadonlySet<string>, value: unknown): boolean {
   return typeof value === "string" && values.has(value);
 }
 
-function isStringArray(value: unknown): boolean {
-  return isArrayOf(value, isString);
-}
-
 function isApprovalSummaryView(value: unknown): boolean {
   if (!isRecord(value)) return false;
   return (
     hasExactKeys(value, [
       "approval_id",
       "consent_health",
       "count_impact",
       "created_at",
       "expires_at",
       "kind",
@@ -1921,180 +1943,148 @@ function isProviderRouteView(value: unknown): boolean {
     ]) &&
     enumHas(providerPurposes, value.purpose) &&
     enumHas(providerCategories, value.category) &&
     isString(value.configured_model) &&
     enumHas(providerAvailabilities, value.availability) &&
     enumHas(providerReviewStates, value.review_state) &&
     enumHas(providerFreshnessStates, value.pricing_state)
   );
 }
 
-function isMemoryView(value: unknown): boolean {
-  if (!isRecord(value)) return false;
-  if (value.projection_kind === "opaque_admin") return isOpaqueMemoryView(value);
-  if (value.projection_kind === "authorized_body") return isMemoryBodyView(value);
-  return false;
-}
-
 function hasCommonMemoryKeys(value: Record<string, unknown>): boolean {
   return (
-    isString(value.memory_handle) &&
+    typeof value.memory_handle === "string" &&
+    value.memory_handle.length >= 16 &&
+    value.memory_handle.length <= 128 &&
+    /^memh_v1_[A-Za-z0-9_]+$/u.test(value.memory_handle) &&
     enumHas(memoryKinds, value.kind) &&
     enumHas(memoryStates, value.state) &&
-    isString(value.created_at) &&
-    isNullableString(value.review_at) &&
-    isNullableString(value.expires_at) &&
+    isAwareRfc3339Timestamp(value.created_at) &&
+    (value.review_at === null || isAwareRfc3339Timestamp(value.review_at)) &&
+    (value.expires_at === null || isAwareRfc3339Timestamp(value.expires_at)) &&
     isMemoryStorageImpactView(value.storage_impact) &&
     isMemoryCountImpactView(value.count_impact) &&
     isMemoryConsentHealthView(value.consent_health)
   );
 }
 
-function isOpaqueMemoryView(value: Record<string, unknown>): boolean {
+function isOpaqueMemoryView(value: unknown): boolean {
+  if (!isRecord(value)) return false;
   return (
     hasExactKeys(value, [
       "consent_health",
       "count_impact",
       "created_at",
       "expires_at",
       "kind",
       "memory_handle",
       "projection_kind",
       "review_at",
       "sensitivity_band",
       "state",
       "storage_impact",
     ]) &&
+    value.projection_kind === "opaque_admin" &&
     hasCommonMemoryKeys(value) &&
-    enumHas(memorySensitivityBands, value.sensitivity_band)
-  );
-}
-
-function isMemoryBodyView(value: Record<string, unknown>): boolean {
-  return (
-    hasExactKeys(value, [
-      "audience",
-      "consent_health",
-      "content",
-      "count_impact",
-      "created_at",
-      "expires_at",
-      "kind",
-      "memory_handle",
-      "projection_kind",
-      "review_at",
-      "sensitivity",
-      "state",
-      "storage_impact",
-    ]) &&
-    hasCommonMemoryKeys(value) &&
-    enumHas(memoryAudienceValues, value.audience) &&
-    enumHas(memorySensitivityValues, value.sensitivity) &&
-    isMemoryContentView(value.content)
+    enumHas(memorySensitivityBands, value.sensitivity_band) &&
+    hasCoherentMemoryLifecycle(value)
   );
 }
 
 function isMemoryStorageImpactView(value: unknown): boolean {
   if (!isRecord(value)) return false;
   return (
     hasExactKeys(value, ["pending_erasure", "storage_band"]) &&
     typeof value.pending_erasure === "boolean" &&
-    enumHas(storageImpactBands, value.storage_band)
+    enumHas(memoryStorageImpactBands, value.storage_band)
   );
 }
 
 function isMemoryCountImpactView(value: unknown): boolean {
   if (!isRecord(value)) return false;
   return (
     hasExactKeys(value, ["pending_lifecycle_actions", "related_count_band"]) &&
-    Number.isSafeInteger(value.pending_lifecycle_actions) &&
-    enumHas(countImpactBands, value.related_count_band)
+    isBoundedSafeInteger(value.pending_lifecycle_actions, 0, 64) &&
+    enumHas(memoryCountImpactBands, value.related_count_band)
   );
 }
 
 function isMemoryConsentHealthView(value: unknown): boolean {
   if (!isRecord(value)) return false;
   return (
     hasExactKeys(value, ["next_review_at", "state"]) &&
     enumHas(memoryConsentStates, value.state) &&
-    isNullableString(value.next_review_at)
+    (value.next_review_at === null || isAwareRfc3339Timestamp(value.next_review_at))
   );
 }
 
-function isMemoryContentView(value: unknown): boolean {
-  if (!isRecord(value) || typeof value.kind !== "string") return false;
-  switch (value.kind) {
-    case "working":
-      return (
-        hasExactKeys(value, ["kind", "state_summary", "unresolved_intents"]) &&
-        isString(value.state_summary) &&
-        isStringArray(value.unresolved_intents)
-      );
-    case "episodic":
-      return (
-        hasExactKeys(value, [
-          "event_summary",
-          "kind",
-          "occurred_at",
-          "participant_handles",
-        ]) &&
-        isString(value.event_summary) &&
-        isString(value.occurred_at) &&
-        isStringArray(value.participant_handles)
-      );
-    case "semantic":
-      return (
-        hasExactKeys(value, ["kind", "object", "predicate", "subject"]) &&
-        isString(value.subject) &&
-        isString(value.predicate) &&
-        isString(value.object)
-      );
-    case "preference":
-      return (
-        hasExactKeys(value, ["category", "key", "kind", "strength_micros", "value"]) &&
-        isString(value.category) &&
-        isString(value.key) &&
-        isString(value.value) &&
-        Number.isSafeInteger(value.strength_micros)
-      );
-    case "procedural":
-      return (
-        hasExactKeys(value, ["kind", "name", "steps", "tool_label"]) &&
-        isString(value.name) &&
-        isStringArray(value.steps) &&
-        isNullableString(value.tool_label)
-      );
-    case "relational":
-      return (
-        hasExactKeys(value, [
-          "kind",
-          "note",
-          "object_profile_handle",
-          "relation",
-          "subject_profile_handle",
-        ]) &&
-        isString(value.subject_profile_handle) &&
-        isString(value.relation) &&
-        isString(value.object_profile_handle) &&
-        isNullableString(value.note)
-      );
-    case "policy":
-      return (
-        hasExactKeys(value, ["key", "kind", "value"]) &&
-        isString(value.key) &&
-        (isString(value.value) ||
-          typeof value.value === "boolean" ||
-          Number.isSafeInteger(value.value))
-      );
-    default:
-      return false;
+function hasCoherentMemoryLifecycle(value: Record<string, unknown>): boolean {
+  if (
+    typeof value.created_at !== "string" ||
+    (value.review_at !== null && typeof value.review_at !== "string") ||
+    (value.expires_at !== null && typeof value.expires_at !== "string") ||
+    !isRecord(value.storage_impact) ||
+    !isRecord(value.count_impact) ||
+    !isRecord(value.consent_health)
+  ) {
+    return false;
+  }
+  if (
+    value.review_at !== null &&
+    compareAwareRfc3339Timestamps(value.review_at, value.created_at) < 0
+  ) {
+    return false;
+  }
+  if (
+    value.expires_at !== null &&
+    compareAwareRfc3339Timestamps(value.expires_at, value.created_at) < 0
+  ) {
+    return false;
+  }
+  if (
+    value.review_at !== null &&
+    value.expires_at !== null &&
+    compareAwareRfc3339Timestamps(value.expires_at, value.review_at) < 0
+  ) {
+    return false;
+  }
+  if (value.state === "expired" && value.expires_at === null) return false;
+  if (value.state !== "pending_delete" && value.storage_impact.pending_erasure) {
+    return false;
   }
+  if (
+    value.state === "pending_delete" &&
+    value.storage_impact.pending_erasure === false &&
+    value.count_impact.pending_lifecycle_actions === 0
+  ) {
+    return false;
+  }
+
+  const nextReviewAt = value.consent_health.next_review_at;
+  if (
+    (value.consent_health.state === "review_due" ||
+      value.consent_health.state === "stale") &&
+    nextReviewAt === null
+  ) {
+    return false;
+  }
+  if (
+    (value.consent_health.state === "blocked" ||
+      value.consent_health.state === "unavailable") &&
+    nextReviewAt !== null
+  ) {
+    return false;
+  }
+  return !(
+    typeof nextReviewAt === "string" &&
+    compareAwareRfc3339Timestamps(nextReviewAt, value.created_at) < 0
+  );
 }
 
 function isOwnerConsoleCapabilitiesView(
   value: unknown,
 ): value is OwnerConsoleCapabilitiesView {
   if (!isRecord(value)) return false;
   const readPaths = value.read_paths;
   const mutationPaths = value.mutation_paths;
   const eventStreamPaths = value.event_stream_paths;
   return (

## apps/admin/src/app.test.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/apps/admin/src/app.test.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.test.tsx
index d7fafcb..81b2062 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/apps/admin/src/app.test.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.test.tsx
@@ -841,21 +841,21 @@ describe("App", () => {
     render(
       <App
         initialCapabilities={writeCapabilities([
           "/api/v1/backups/{backup_id}/restore",
         ])}
         initialManagementViews={{
           memories: {
             items: [
               {
                 projection_kind: "opaque_admin",
-                memory_handle: "memory_opaque_test",
+                memory_handle: "memh_v1_memory_opaque_test",
                 kind: "semantic",
                 state: "active",
                 sensitivity_band: "personal",
                 created_at: "2026-08-27T08:00:00Z",
                 review_at: "2026-09-26T08:00:00Z",
                 expires_at: "2026-11-25T08:00:00Z",
                 storage_impact: {storage_band: "low", pending_erasure: false},
                 count_impact: {
                   related_count_band: "single",
                   pending_lifecycle_actions: 0,
@@ -876,20 +876,71 @@ describe("App", () => {
 
     expect(screen.getByRole("heading", {name: "Memory"})).toBeVisible();
     expect(screen.getByText("Body hidden - subject access required")).toBeVisible();
     expect(screen.queryByText("Private body sentinel")).not.toBeInTheDocument();
     expect(screen.queryByTestId("memory-content-length")).not.toBeInTheDocument();
     expect(screen.queryByTestId("memory-content-commitment")).not.toBeInTheDocument();
     expect(screen.queryByTestId("memory-source-provenance")).not.toBeInTheDocument();
     expect(screen.queryByTestId("memory-audience-detail")).not.toBeInTheDocument();
   });
 
+  it.each([
+    ["en", "Memory", "Unavailable", "Does not expire"],
+    ["hi", "स्मृति", "अनुपलब्ध", "समाप्ति तिथि नहीं है"],
+  ] as const)(
+    "renders truthful missing memory metadata in %s",
+    (locale, routeName, unavailable, doesNotExpire) => {
+      const memoryHandle = `memh_v1_memory_${locale}_0001`;
+      render(
+        <App
+          locale={locale}
+          initialManagementViews={{
+            memories: {
+              items: [
+                {
+                  projection_kind: "opaque_admin",
+                  memory_handle: memoryHandle,
+                  kind: "semantic",
+                  state: "active",
+                  sensitivity_band: "personal",
+                  created_at: "2026-08-27T08:00:00Z",
+                  review_at: null,
+                  expires_at: null,
+                  storage_impact: {
+                    storage_band: "unavailable",
+                    pending_erasure: false,
+                  },
+                  count_impact: {
+                    related_count_band: "unavailable",
+                    pending_lifecycle_actions: 0,
+                  },
+                  consent_health: {
+                    state: "unavailable",
+                    next_review_at: null,
+                  },
+                },
+              ],
+              next_cursor: null,
+            },
+          } satisfies Partial<ManagementViews>}
+        />,
+      );
+
+      fireEvent.click(screen.getByRole("link", {name: routeName}));
+      const card = screen.getByText(memoryHandle).closest("article");
+      expect(card).not.toBeNull();
+      expect(within(card as HTMLElement).getAllByText(unavailable)).toHaveLength(4);
+      expect(within(card as HTMLElement).getByText(doesNotExpire)).toBeVisible();
+      cleanup();
+    },
+  );
+
   it("renders independent privacy effect statuses and fails closed without them", () => {
     const privacyWithEffects = {
       edge_acknowledged: false,
       local_authority_closed: true,
       missing_acknowledgements: ["reachy"],
       privacy_effects: [
         {
           acknowledged_at: "2026-08-27T09:00:02Z",
           authority_revoked_at: "2026-08-27T09:00:00Z",
           controller: "reachy_core",

## apps/admin/src/app.tsx

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/apps/admin/src/app.tsx b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.tsx
index 2a60753..987873e 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/apps/admin/src/app.tsx
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/app.tsx
@@ -1600,41 +1600,61 @@ function MemoryView({
                     <p className="eyebrow">{memory.kind}</p>
                     <h3>{t("memory.lifecycleRecord")}</h3>
                     <p className="record-handle">{memory.memory_handle}</p>
                   </div>
                   <span className={`state-pill ${memory.state}`}>{memory.state}</span>
                 </div>
                 <p className="private-row">{t("memory.bodyHidden")}</p>
                 <dl className="detail-grid">
                   <div>
                     <dt>{t("common.sensitivity")}</dt>
-                    <dd>{memorySensitivity(memory)}</dd>
+                    <dd>{memory.sensitivity_band}</dd>
                   </div>
                   <div>
                     <dt>{t("common.storage")}</dt>
-                    <dd>{memory.storage_impact.storage_band}</dd>
+                    <dd>
+                      {memory.storage_impact.storage_band === "unavailable"
+                        ? t("common.unavailable")
+                        : memory.storage_impact.storage_band}
+                    </dd>
                   </div>
                   <div>
                     <dt>{t("common.relatedCount")}</dt>
-                    <dd>{memory.count_impact.related_count_band}</dd>
+                    <dd>
+                      {memory.count_impact.related_count_band === "unavailable"
+                        ? t("common.unavailable")
+                        : memory.count_impact.related_count_band}
+                    </dd>
                   </div>
                   <div>
                     <dt>{t("common.consent")}</dt>
-                    <dd>{memory.consent_health.state}</dd>
+                    <dd>
+                      {memory.consent_health.state === "unavailable"
+                        ? t("common.unavailable")
+                        : memory.consent_health.state}
+                    </dd>
                   </div>
                   <div>
                     <dt>{t("common.review")}</dt>
-                    <dd>{formatOptionalTimestamp(locale, memory.review_at, t)}</dd>
+                    <dd>
+                      {memory.review_at === null
+                        ? t("common.unavailable")
+                        : formatTimestamp(locale, memory.review_at)}
+                    </dd>
                   </div>
                   <div>
                     <dt>{t("common.expires")}</dt>
-                    <dd>{formatOptionalTimestamp(locale, memory.expires_at, t)}</dd>
+                    <dd>
+                      {memory.expires_at === null
+                        ? t("common.doesNotExpire")
+                        : formatTimestamp(locale, memory.expires_at)}
+                    </dd>
                   </div>
                 </dl>
                 {writeControlsAvailable && (
                   <div className="action-row">
                     {expireAvailable && (
                       <button
                         type="button"
                         disabled={!actionAuthorityFresh}
                         onClick={() => {
                           void onRunMutation({
@@ -2879,36 +2899,20 @@ function ResourceMessage({
   if (resources.some(({status}) => status === "loading")) {
     return (
       <p className="muted-copy" role="status">
         {t("common.loadingOwnerApi")}
       </p>
     );
   }
   return null;
 }
 
-function memorySensitivity(
-  memory: ManagementViews["memories"]["items"][number],
-): string {
-  return "sensitivity_band" in memory ? memory.sensitivity_band : memory.sensitivity;
-}
-
-function formatOptionalTimestamp(
-  locale: Locale,
-  value: string | null,
-  t: Translate,
-): string {
-  return value === null
-    ? t("common.notScheduled")
-    : formatTimestamp(locale, value);
-}
-
 function formatTimestamp(locale: Locale, value: string): string {
   return formatTimestampForLocale(locale, value);
 }
 
 function microsToSgdDollars(value: number): string {
   return Number.isFinite(value) ? String(value / 1_000_000) : "";
 }
 
 function formatSgdMicros(locale: Locale, value: number): string {
   return formatSgdMicrosForLocale(locale, value);

## apps/admin/src/i18n.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/apps/admin/src/i18n.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.ts
index 1499446..6238279 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/apps/admin/src/i18n.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.ts
@@ -51,20 +51,21 @@ const englishMessages = {
   "backups.retry": "Retry",
   "backups.typeLabel": "Type {label}",
   "brand.beta": "Local beta",
   "brand.mark": "T",
   "brand.ownerConsole": "Tuntun owner console",
   "common.available": "available",
   "common.catalog": "Catalog",
   "common.chunks": "Chunks",
   "common.consent": "Consent",
   "common.created": "Created",
+  "common.doesNotExpire": "Does not expire",
   "common.enabled": "Enabled",
   "common.expires": "Expires",
   "common.hash": "Hash",
   "common.loadingOwnerApi": "Loading owner API",
   "common.month": "Month",
   "common.no": "no",
   "common.noEvidence": "No evidence",
   "common.none": "none",
   "common.notApplicable": "Not applicable",
   "common.notScheduled": "not scheduled",
@@ -379,20 +380,21 @@ const hindiMessages: Record<MessageKey, string> = {
   "backups.retry": "फिर प्रयास करें",
   "backups.typeLabel": "{label} टाइप करें",
   "brand.beta": "स्थानीय बीटा",
   "brand.mark": "T",
   "brand.ownerConsole": "टुनटुन मालिक कंसोल",
   "common.available": "उपलब्ध",
   "common.catalog": "कैटलॉग",
   "common.chunks": "खंड",
   "common.consent": "सहमति",
   "common.created": "बनाया गया",
+  "common.doesNotExpire": "समाप्ति तिथि नहीं है",
   "common.enabled": "चालू",
   "common.expires": "समाप्ति",
   "common.hash": "हैश",
   "common.loadingOwnerApi": "मालिक API लोड हो रही है",
   "common.month": "माह",
   "common.no": "नहीं",
   "common.noEvidence": "कोई प्रमाण नहीं",
   "common.none": "कोई नहीं",
   "common.notApplicable": "लागू नहीं",
   "common.notScheduled": "निर्धारित नहीं",

## apps/admin/src/i18n.test.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/apps/admin/src/i18n.test.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.test.ts
index e636306..e6785b9 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/apps/admin/src/i18n.test.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/i18n.test.ts
@@ -32,20 +32,26 @@ describe("admin i18n catalog", () => {
     expect(normalizeLocale("en-SG")).toBe("en");
     expect(normalizeLocale("fr-FR")).toBe("en");
     expect(formatMessage("hi", "login.submit")).toBe(
       "मालिक पासकी का उपयोग करें",
     );
     expect(
       formatMessage("en", "stepup.preparedMutation", {
         mutation: "prepared-123",
       }),
     ).toBe("Prepared mutation prepared-123");
+    expect(formatMessage("en", "common.doesNotExpire")).toBe(
+      "Does not expire",
+    );
+    expect(formatMessage("hi", "common.doesNotExpire")).toBe(
+      "समाप्ति तिथि नहीं है",
+    );
   });
 
   it("uses Hindi privacy and access copy and rejects known Hinglish tokens", () => {
     const expectedHindiCopy = {
       "help.privacyAccess": "गोपनीयता प्रभाव Core से मिले स्वतंत्र तथ्य हैं।",
       "help.backups":
         "बैकअप के लिए सटीक लेबल पुष्टि और अतिरिक्त सत्यापन चाहिए।",
       "approvals.stepUpRequired": "सर्वर-तैयार अतिरिक्त सत्यापन आवश्यक",
       "privacy.activationExact":
         "Privacy Shield अधिकार सक्रिय है; पंजीकृत स्वीकृतियां वर्तमान हैं।",

## apps/core/src/tuntun_core/api/routes/owner_reads.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/apps/core/src/tuntun_core/api/routes/owner_reads.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/routes/owner_reads.py
index 18786e1..bb26f8f 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/apps/core/src/tuntun_core/api/routes/owner_reads.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/routes/owner_reads.py
@@ -1,20 +1,19 @@
 from __future__ import annotations
 
 from typing import Annotated
 
 from fastapi import Depends, FastAPI, Query, Request
 from pydantic import ConfigDict
 from tuntun_core.api.auth_dtos import PasskeyListView
 from tuntun_core.api.identity_memory_dtos import (
     EnrollmentView,
-    MemoryBodyView,
     MemoryFilter,
     MemoryListView,
     MemoryView,
     OpaqueAdminMemoryView,
 )
 from tuntun_core.api.lifecycle_dtos import (
     AuditEventSummaryView,
     AuditFilter,
     AuditListView,
     BackupFilter,
@@ -321,21 +320,21 @@ def register_owner_read_routes(app: FastAPI) -> None:
     ) -> MemoryListView:
         filters = await require_exact_owner_filter_query(request, query, MemoryFilter)
         ports = owner_read_ports_from_request(request)
         return await require_exact_owner_filtered_read_model(
             request,
             ports.memories,
             context,
             filters,
             MemoryListView,
             lambda result: result.items,
-            (OpaqueAdminMemoryView, MemoryBodyView),
+            (OpaqueAdminMemoryView,),
         )
 
     async def approvals(
         request: Request,
         query: _ApprovalFilterQueryParameter,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
     ) -> ApprovalListView:
         filters = await require_exact_owner_filter_query(request, query, ApprovalFilter)
         ports = owner_read_ports_from_request(request)
         return await require_exact_owner_filtered_read_model(

## apps/core/src/tuntun_core/api/identity_memory_dtos.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/apps/core/src/tuntun_core/api/identity_memory_dtos.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/identity_memory_dtos.py
index 19e6c01..6dc505e 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/apps/core/src/tuntun_core/api/identity_memory_dtos.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/identity_memory_dtos.py
@@ -28,23 +28,29 @@ type MemoryKindValue = Literal[
 ]
 type MemoryLifecycleState = Literal["active", "expired", "suspended", "pending_delete"]
 type MemoryAudienceValue = Literal[
     "subject_private",
     "guardian_child",
     "household_adults",
     "household_all",
 ]
 type MemorySensitivityBand = Literal["low", "personal", "high"]
 type MemorySensitivityValue = Literal["public", "household", "personal", "sensitive", "restricted"]
-type MemoryConsentHealthState = Literal["current", "review_due", "stale", "blocked"]
-type MemoryStorageBand = Literal["none", "low", "moderate", "high"]
-type MemoryCountBand = Literal["none", "single", "few", "many"]
+type MemoryConsentHealthState = Literal[
+    "current",
+    "review_due",
+    "stale",
+    "blocked",
+    "unavailable",
+]
+type MemoryStorageBand = Literal["none", "low", "moderate", "high", "unavailable"]
+type MemoryCountBand = Literal["none", "single", "few", "many", "unavailable"]
 type SafeMemoryText128 = Annotated[
     str,
     Field(min_length=1, max_length=128, pattern=_NO_CONTROL_CHARS_PATTERN),
 ]
 type SafeMemoryText256 = Annotated[
     str,
     Field(min_length=1, max_length=256, pattern=_NO_CONTROL_CHARS_PATTERN),
 ]
 type SafeMemoryText512 = Annotated[
     str,
@@ -171,21 +177,21 @@ class EnrollmentView(IdentityMemoryOwnerApiModel):
 class MemoryFilter(IdentityMemoryOwnerApiModel):
     profile_id: UUID | None = None
     kinds: Annotated[tuple[MemoryKindValue, ...], Field(min_length=0, max_length=7)] = ()
     states: Annotated[tuple[MemoryLifecycleState, ...], Field(min_length=0, max_length=4)] = ()
     sensitivity_bands: Annotated[
         tuple[MemorySensitivityBand, ...],
         Field(min_length=0, max_length=3),
     ] = ()
     consent_health: Annotated[
         tuple[MemoryConsentHealthState, ...],
-        Field(min_length=0, max_length=4),
+        Field(min_length=0, max_length=5),
     ] = ()
     created_after: AwareDatetime | None = None
     created_before: AwareDatetime | None = None
     review_before: AwareDatetime | None = None
     expires_before: AwareDatetime | None = None
     limit: Annotated[int, Field(ge=1, le=100)] = 50
     cursor: OwnerApiCursor | None = None
 
     @field_validator("kinds", "states", "sensitivity_bands", "consent_health")
     @classmethod
@@ -365,25 +371,27 @@ def _validate_memory_lifecycle(
     if state == "expired" and expires_at is None:
         raise ValueError("expired memory requires expiry time")
     if state != "pending_delete" and storage_impact.pending_erasure:
         raise ValueError("pending erasure requires pending-delete state")
     if (
         state == "pending_delete"
         and not storage_impact.pending_erasure
         and count_impact.pending_lifecycle_actions == 0
     ):
         raise ValueError("pending-delete memory requires a pending erasure or lifecycle action")
-    if consent_health.state in {"current", "review_due", "stale"}:
-        if consent_health.next_review_at is None:
-            raise ValueError("non-blocked consent health requires next review time")
-        if consent_health.next_review_at < created_at:
-            raise ValueError("consent review time must not precede memory creation")
+    next_review_at = consent_health.next_review_at
+    if consent_health.state in {"review_due", "stale"} and next_review_at is None:
+        raise ValueError("review-due or stale consent requires next review time")
+    if consent_health.state in {"blocked", "unavailable"} and next_review_at is not None:
+        raise ValueError("blocked or unavailable consent cannot carry next review time")
+    if next_review_at is not None and next_review_at < created_at:
+        raise ValueError("consent review time must not precede memory creation")
 
 
 class OpaqueAdminMemoryView(IdentityMemoryOwnerApiModel):
     projection_kind: Literal["opaque_admin"]
     memory_handle: OpaqueMemoryHandle
     kind: MemoryKindValue
     state: MemoryLifecycleState
     sensitivity_band: MemorySensitivityBand
     created_at: AwareDatetime
     review_at: AwareDatetime | None
@@ -437,21 +445,21 @@ class MemoryBodyView(IdentityMemoryOwnerApiModel):
         return self
 
 
 type MemoryView = Annotated[
     OpaqueAdminMemoryView | MemoryBodyView,
     Field(discriminator="projection_kind"),
 ]
 
 
 class MemoryListView(IdentityMemoryOwnerApiModel):
-    items: Annotated[tuple[MemoryView, ...], Field(min_length=0, max_length=100)]
+    items: Annotated[tuple[OpaqueAdminMemoryView, ...], Field(min_length=0, max_length=100)]
     next_cursor: OwnerApiCursor | None
 
 
 IDENTITY_MEMORY_DOMAIN_MUTATION_REQUEST_MODELS: Final[
     tuple[type[IdentityMemoryBoundMutationRequest], ...]
 ] = (
     EnrollmentCreateRequest,
     EnrollmentCancelRequest,
     MemoryEditRequest,
     MemoryExpireRequest,

## packages/contracts/openapi/admin-v1.yaml

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/packages/contracts/openapi/admin-v1.yaml b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/openapi/admin-v1.yaml
index df4e378..6a24b25 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/packages/contracts/openapi/admin-v1.yaml
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/openapi/admin-v1.yaml
@@ -904,21 +904,21 @@ paths:
           type: array
         style: form
         explode: true
       - name: consent_health
         in: query
         required: false
         schema:
           default: []
           items:
             $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryFilter/$defs/MemoryConsentHealthState'
-          maxItems: 4
+          maxItems: 5
           minItems: 0
           title: Consent Health
           type: array
         style: form
         explode: true
       - name: created_after
         in: query
         required: false
         schema:
           anyOf:
@@ -20111,20 +20111,21 @@ components:
           - guardian_child
           - household_adults
           - household_all
           type: string
         MemoryConsentHealthState:
           enum:
           - current
           - review_due
           - stale
           - blocked
+          - unavailable
           type: string
         MemoryConsentHealthView:
           additionalProperties: false
           properties:
             state:
               $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryBodyView/$defs/MemoryConsentHealthState'
             next_review_at:
               anyOf:
               - format: date-time
                 type: string
@@ -20153,20 +20154,21 @@ components:
           - $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryBodyView/$defs/PreferenceMemoryContentView'
           - $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryBodyView/$defs/ProceduralMemoryContentView'
           - $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryBodyView/$defs/RelationalMemoryContentView'
           - $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryBodyView/$defs/PolicyMemoryContentView'
         MemoryCountBand:
           enum:
           - none
           - single
           - few
           - many
+          - unavailable
           type: string
         MemoryCountImpactView:
           additionalProperties: false
           properties:
             related_count_band:
               $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryBodyView/$defs/MemoryCountBand'
             pending_lifecycle_actions:
               maximum: 64
               minimum: 0
               title: Pending Lifecycle Actions
@@ -20200,20 +20202,21 @@ components:
           - personal
           - sensitive
           - restricted
           type: string
         MemoryStorageBand:
           enum:
           - none
           - low
           - moderate
           - high
+          - unavailable
           type: string
         MemoryStorageImpactView:
           additionalProperties: false
           properties:
             storage_band:
               $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryBodyView/$defs/MemoryStorageBand'
             pending_erasure:
               title: Pending Erasure
               type: boolean
           required:
@@ -20460,20 +20463,21 @@ components:
       title: MemoryBodyView
       type: object
     tuntun_core.api.identity_memory_dtos.MemoryConsentHealthView:
       $defs:
         MemoryConsentHealthState:
           enum:
           - current
           - review_due
           - stale
           - blocked
+          - unavailable
           type: string
       additionalProperties: false
       properties:
         state:
           $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryConsentHealthView/$defs/MemoryConsentHealthState'
         next_review_at:
           anyOf:
           - format: date-time
             type: string
           - type: 'null'
@@ -20484,20 +20488,21 @@ components:
       title: MemoryConsentHealthView
       type: object
     tuntun_core.api.identity_memory_dtos.MemoryCountImpactView:
       $defs:
         MemoryCountBand:
           enum:
           - none
           - single
           - few
           - many
+          - unavailable
           type: string
       additionalProperties: false
       properties:
         related_count_band:
           $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryCountImpactView/$defs/MemoryCountBand'
         pending_lifecycle_actions:
           maximum: 64
           minimum: 0
           title: Pending Lifecycle Actions
           type: integer
@@ -20607,20 +20612,21 @@ components:
       title: MemoryExportRequest
       type: object
     tuntun_core.api.identity_memory_dtos.MemoryFilter:
       $defs:
         MemoryConsentHealthState:
           enum:
           - current
           - review_due
           - stale
           - blocked
+          - unavailable
           type: string
         MemoryKindValue:
           enum:
           - working
           - episodic
           - semantic
           - preference
           - procedural
           - relational
           - policy
@@ -20673,21 +20679,21 @@ components:
           items:
             $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryFilter/$defs/MemorySensitivityBand'
           maxItems: 3
           minItems: 0
           title: Sensitivity Bands
           type: array
         consent_health:
           default: []
           items:
             $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryFilter/$defs/MemoryConsentHealthState'
-          maxItems: 4
+          maxItems: 5
           minItems: 0
           title: Consent Health
           type: array
         created_after:
           anyOf:
           - format: date-time
             type: string
           - type: 'null'
           default: null
           title: Created After
@@ -20720,159 +20726,51 @@ components:
           type: integer
         cursor:
           anyOf:
           - $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryFilter/$defs/OwnerApiCursor'
           - type: 'null'
           default: null
       title: MemoryFilter
       type: object
     tuntun_core.api.identity_memory_dtos.MemoryListView:
       $defs:
-        EpisodicMemoryContentView:
-          additionalProperties: false
-          properties:
-            kind:
-              const: episodic
-              title: Kind
-              type: string
-            event_summary:
-              $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/SafeMemoryText2000'
-            occurred_at:
-              format: date-time
-              title: Occurred At
-              type: string
-            participant_handles:
-              items:
-                $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/OpaqueParticipantHandle'
-              maxItems: 16
-              minItems: 0
-              title: Participant Handles
-              type: array
-          required:
-          - kind
-          - event_summary
-          - occurred_at
-          - participant_handles
-          title: EpisodicMemoryContentView
-          type: object
-        MemoryAudienceValue:
-          enum:
-          - subject_private
-          - guardian_child
-          - household_adults
-          - household_all
-          type: string
-        MemoryBodyView:
-          additionalProperties: false
-          properties:
-            projection_kind:
-              const: authorized_body
-              title: Projection Kind
-              type: string
-            memory_handle:
-              $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/OpaqueMemoryHandle'
-            kind:
-              $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/MemoryKindValue'
-            state:
-              $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/MemoryLifecycleState'
-            audience:
-              $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/MemoryAudienceValue'
-            sensitivity:
-              $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/MemorySensitivityValue'
-            created_at:
-              format: date-time
-              title: Created At
-              type: string
-            review_at:
-              anyOf:
-              - format: date-time
-                type: string
-              - type: 'null'
-              title: Review At
-            expires_at:
-              anyOf:
-              - format: date-time
-                type: string
-              - type: 'null'
-              title: Expires At
-            storage_impact:
-              $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/MemoryStorageImpactView'
-            count_impact:
-              $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/MemoryCountImpactView'
-            consent_health:
-              $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/MemoryConsentHealthView'
-            content:
-              $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/MemoryContentView'
-          required:
-          - projection_kind
-          - memory_handle
-          - kind
-          - state
-          - audience
-          - sensitivity
-          - created_at
-          - review_at
-          - expires_at
-          - storage_impact
-          - count_impact
-          - consent_health
-          - content
-          title: MemoryBodyView
-          type: object
         MemoryConsentHealthState:
           enum:
           - current
           - review_due
           - stale
           - blocked
+          - unavailable
           type: string
         MemoryConsentHealthView:
           additionalProperties: false
           properties:
             state:
               $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/MemoryConsentHealthState'
             next_review_at:
               anyOf:
               - format: date-time
                 type: string
               - type: 'null'
               title: Next Review At
           required:
           - state
           - next_review_at
           title: MemoryConsentHealthView
           type: object
-        MemoryContentView:
-          discriminator:
-            mapping:
-              episodic: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/EpisodicMemoryContentView'
-              policy: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/PolicyMemoryContentView'
-              preference: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/PreferenceMemoryContentView'
-              procedural: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/ProceduralMemoryContentView'
-              relational: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/RelationalMemoryContentView'
-              semantic: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/SemanticMemoryContentView'
-              working: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/WorkingMemoryContentView'
-            propertyName: kind
-          oneOf:
-          - $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/WorkingMemoryContentView'
-          - $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/EpisodicMemoryContentView'
-          - $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/SemanticMemoryContentView'
-          - $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/PreferenceMemoryContentView'
-          - $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/ProceduralMemoryContentView'
-          - $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/RelationalMemoryContentView'
-          - $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/PolicyMemoryContentView'
         MemoryCountBand:
           enum:
           - none
           - single
           - few
           - many
+          - unavailable
           type: string
         MemoryCountImpactView:
           additionalProperties: false
           properties:
             related_count_band:
               $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/MemoryCountBand'
             pending_lifecycle_actions:
               maximum: 64
               minimum: 0
               title: Pending Lifecycle Actions
@@ -20898,57 +20796,41 @@ components:
           - expired
           - suspended
           - pending_delete
           type: string
         MemorySensitivityBand:
           enum:
           - low
           - personal
           - high
           type: string
-        MemorySensitivityValue:
-          enum:
-          - public
-          - household
-          - personal
-          - sensitive
-          - restricted
-          type: string
         MemoryStorageBand:
           enum:
           - none
           - low
           - moderate
           - high
+          - unavailable
           type: string
         MemoryStorageImpactView:
           additionalProperties: false
           properties:
             storage_band:
               $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/MemoryStorageBand'
             pending_erasure:
               title: Pending Erasure
               type: boolean
           required:
           - storage_band
           - pending_erasure
           title: MemoryStorageImpactView
           type: object
-        MemoryView:
-          discriminator:
-            mapping:
-              authorized_body: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/MemoryBodyView'
-              opaque_admin: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/OpaqueAdminMemoryView'
-            propertyName: projection_kind
-          oneOf:
-          - $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/OpaqueAdminMemoryView'
-          - $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/MemoryBodyView'
         OpaqueAdminMemoryView:
           additionalProperties: false
           properties:
             projection_kind:
               const: opaque_admin
               title: Projection Kind
               type: string
             memory_handle:
               $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/OpaqueMemoryHandle'
             kind:
@@ -20991,207 +20873,30 @@ components:
           - storage_impact
           - count_impact
           - consent_health
           title: OpaqueAdminMemoryView
           type: object
         OpaqueMemoryHandle:
           maxLength: 128
           minLength: 16
           pattern: ^memh_v1_[A-Za-z0-9_]+$
           type: string
-        OpaqueParticipantHandle:
-          maxLength: 128
-          minLength: 16
-          pattern: ^parth_v1_[A-Za-z0-9_]+$
-          type: string
-        OpaqueProfileHandle:
-          maxLength: 128
-          minLength: 16
-          pattern: ^profh_v1_[A-Za-z0-9_]+$
-          type: string
         OwnerApiCursor:
           maxLength: 512
           minLength: 1
           pattern: ^[A-Za-z0-9._~:/?#\[\]@!$&'()*+,;=%-]+$
           type: string
-        PolicyMemoryContentView:
-          additionalProperties: false
-          properties:
-            kind:
-              const: policy
-              title: Kind
-              type: string
-            key:
-              $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/SafeMemoryText128'
-            value:
-              anyOf:
-              - $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/SafeMemoryText2000'
-              - type: boolean
-              - type: integer
-              title: Value
-          required:
-          - kind
-          - key
-          - value
-          title: PolicyMemoryContentView
-          type: object
-        PreferenceMemoryContentView:
-          additionalProperties: false
-          properties:
-            kind:
-              const: preference
-              title: Kind
-              type: string
-            category:
-              $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/SafeMemoryText128'
-            key:
-              $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/SafeMemoryText128'
-            value:
-              $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/SafeMemoryText2000'
-            strength_micros:
-              maximum: 1000000
-              minimum: 0
-              title: Strength Micros
-              type: integer
-          required:
-          - kind
-          - category
-          - key
-          - value
-          - strength_micros
-          title: PreferenceMemoryContentView
-          type: object
-        ProceduralMemoryContentView:
-          additionalProperties: false
-          properties:
-            kind:
-              const: procedural
-              title: Kind
-              type: string
-            name:
-              $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/SafeMemoryText256'
-            steps:
-              items:
-                maxLength: 512
-                minLength: 1
-                pattern: ^[^\x00-\x1F\x7F]*$
-                type: string
-              maxItems: 32
-              minItems: 1
-              title: Steps
-              type: array
-            tool_label:
-              anyOf:
-              - $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/SafeMemoryText128'
-              - type: 'null'
-              default: null
-          required:
-          - kind
-          - name
-          - steps
-          title: ProceduralMemoryContentView
-          type: object
-        RelationalMemoryContentView:
-          additionalProperties: false
-          properties:
-            kind:
-              const: relational
-              title: Kind
-              type: string
-            subject_profile_handle:
-              $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/OpaqueProfileHandle'
-            relation:
-              $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/SafeMemoryText128'
-            object_profile_handle:
-              $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/OpaqueProfileHandle'
-            note:
-              anyOf:
-              - $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/SafeMemoryText1000'
-              - type: 'null'
-              default: null
-          required:
-          - kind
-          - subject_profile_handle
-          - relation
-          - object_profile_handle
-          title: RelationalMemoryContentView
-          type: object
-        SafeMemoryText1000:
-          maxLength: 1000
-          minLength: 1
-          pattern: ^[^\x00-\x1F\x7F]*$
-          type: string
-        SafeMemoryText128:
-          maxLength: 128
-          minLength: 1
-          pattern: ^[^\x00-\x1F\x7F]*$
-          type: string
-        SafeMemoryText2000:
-          maxLength: 2000
-          minLength: 1
-          pattern: ^[^\x00-\x1F\x7F]*$
-          type: string
-        SafeMemoryText256:
-          maxLength: 256
-          minLength: 1
-          pattern: ^[^\x00-\x1F\x7F]*$
-          type: string
-        SemanticMemoryContentView:
-          additionalProperties: false
-          properties:
-            kind:
-              const: semantic
-              title: Kind
-              type: string
-            subject:
-              $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/SafeMemoryText256'
-            predicate:
-              $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/SafeMemoryText128'
-            object:
-              $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/SafeMemoryText2000'
-          required:
-          - kind
-          - subject
-          - predicate
-          - object
-          title: SemanticMemoryContentView
-          type: object
-        WorkingMemoryContentView:
-          additionalProperties: false
-          properties:
-            kind:
-              const: working
-              title: Kind
-              type: string
-            state_summary:
-              $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/SafeMemoryText2000'
-            unresolved_intents:
-              items:
-                maxLength: 256
-                minLength: 1
-                pattern: ^[^\x00-\x1F\x7F]*$
-                type: string
-              maxItems: 8
-              minItems: 0
-              title: Unresolved Intents
-              type: array
-          required:
-          - kind
-          - state_summary
-          - unresolved_intents
-          title: WorkingMemoryContentView
-          type: object
       additionalProperties: false
       properties:
         items:
           items:
-            $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/MemoryView'
+            $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/OpaqueAdminMemoryView'
           maxItems: 100
           minItems: 0
           title: Items
           type: array
         next_cursor:
           anyOf:
           - $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryListView/$defs/OwnerApiCursor'
           - type: 'null'
       required:
       - items
@@ -21199,20 +20904,21 @@ components:
       title: MemoryListView
       type: object
     tuntun_core.api.identity_memory_dtos.MemoryStorageImpactView:
       $defs:
         MemoryStorageBand:
           enum:
           - none
           - low
           - moderate
           - high
+          - unavailable
           type: string
       additionalProperties: false
       properties:
         storage_band:
           $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryStorageImpactView/$defs/MemoryStorageBand'
         pending_erasure:
           title: Pending Erasure
           type: boolean
       required:
       - storage_band
@@ -21229,20 +20935,21 @@ components:
           opaque_admin: '#/components/schemas/tuntun_core.api.identity_memory_dtos.OpaqueAdminMemoryView'
           authorized_body: '#/components/schemas/tuntun_core.api.identity_memory_dtos.MemoryBodyView'
     tuntun_core.api.identity_memory_dtos.OpaqueAdminMemoryView:
       $defs:
         MemoryConsentHealthState:
           enum:
           - current
           - review_due
           - stale
           - blocked
+          - unavailable
           type: string
         MemoryConsentHealthView:
           additionalProperties: false
           properties:
             state:
               $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.OpaqueAdminMemoryView/$defs/MemoryConsentHealthState'
             next_review_at:
               anyOf:
               - format: date-time
                 type: string
@@ -21252,20 +20959,21 @@ components:
           - state
           - next_review_at
           title: MemoryConsentHealthView
           type: object
         MemoryCountBand:
           enum:
           - none
           - single
           - few
           - many
+          - unavailable
           type: string
         MemoryCountImpactView:
           additionalProperties: false
           properties:
             related_count_band:
               $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.OpaqueAdminMemoryView/$defs/MemoryCountBand'
             pending_lifecycle_actions:
               maximum: 64
               minimum: 0
               title: Pending Lifecycle Actions
@@ -21297,20 +21005,21 @@ components:
           - low
           - personal
           - high
           type: string
         MemoryStorageBand:
           enum:
           - none
           - low
           - moderate
           - high
+          - unavailable
           type: string
         MemoryStorageImpactView:
           additionalProperties: false
           properties:
             storage_band:
               $ref: '#/components/schemas/tuntun_core.api.identity_memory_dtos.OpaqueAdminMemoryView/$defs/MemoryStorageBand'
             pending_erasure:
               title: Pending Erasure
               type: boolean
           required:

## tests/contract/test_owner_api_openapi.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/tests/contract/test_owner_api_openapi.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_api_openapi.py
index cbde9c9..c3240f0 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/tests/contract/test_owner_api_openapi.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_api_openapi.py
@@ -203,20 +203,48 @@ def test_owner_openapi_pins_array_query_serialization() -> None:
         parameters = {
             item["name"]: item for item in operation.get("parameters", []) if item["in"] == "query"
         }
         for name in names:
             parameter = parameters[name]
             assert parameter["schema"]["type"] == "array"
             assert parameter["style"] == "form"
             assert parameter["explode"] is True
 
 
+def test_memory_list_schema_is_opaque_only_while_detail_keeps_both_projections() -> None:
+    document = _document()
+    schemas = document["components"]["schemas"]
+    list_schema = schemas["tuntun_core.api.identity_memory_dtos.MemoryListView"]
+    list_item = list_schema["properties"]["items"]["items"]
+
+    assert list_item["$ref"].endswith("MemoryListView/$defs/OpaqueAdminMemoryView")
+    assert list_schema["properties"]["items"]["maxItems"] == 100
+    assert "MemoryBodyView" not in list_schema["$defs"]
+
+    detail_schema = schemas["tuntun_core.api.identity_memory_dtos.MemoryView"]
+    assert {item["$ref"].rsplit(".", maxsplit=1)[-1] for item in detail_schema["oneOf"]} == {
+        "MemoryBodyView",
+        "OpaqueAdminMemoryView",
+    }
+
+    opaque_schema = schemas["tuntun_core.api.identity_memory_dtos.OpaqueAdminMemoryView"]
+    assert set(opaque_schema["$defs"]["MemoryConsentHealthState"]["enum"]) == {
+        "blocked",
+        "current",
+        "review_due",
+        "stale",
+        "unavailable",
+    }
+    assert "unavailable" in opaque_schema["$defs"]["MemoryStorageBand"]["enum"]
+    assert "unavailable" in opaque_schema["$defs"]["MemoryCountBand"]["enum"]
+
+
 def test_owner_backup_list_openapi_exposes_only_optional_cursor_query() -> None:
     document = _document()
     operation = document["paths"]["/api/v1/backups"]["get"]
 
     assert "requestBody" not in operation
     parameters = operation["parameters"]
     assert len(parameters) == 1
     assert parameters[0]["name"] == "cursor"
     assert parameters[0]["in"] == "query"
     assert parameters[0]["required"] is False

## tests/contract/test_owner_api_identity_memory_dtos.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/tests/contract/test_owner_api_identity_memory_dtos.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_api_identity_memory_dtos.py
index aac771f..98bfdec 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/tests/contract/test_owner_api_identity_memory_dtos.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_api_identity_memory_dtos.py
@@ -330,21 +330,21 @@ def _valid_payloads() -> Mapping[str, dict[str, object]]:
             "note": None,
         },
         "PolicyMemoryContentView": {
             "kind": "policy",
             "key": "web_mode",
             "value": "no_web",
         },
         "OpaqueAdminMemoryView": _opaque_memory_view_payload(),
         "MemoryBodyView": _body_memory_view_payload(),
         "MemoryListView": {
-            "items": (_opaque_memory_view_payload(), _body_memory_view_payload()),
+            "items": (_opaque_memory_view_payload(),),
             "next_cursor": None,
         },
     }
 
 
 def _assert_rejects_payload(model: type[ContractModel], payload: dict[str, object]) -> None:
     with pytest.raises(ValidationError):
         model.model_validate(payload)
 
 
@@ -523,27 +523,104 @@ def test_memory_view_is_a_closed_discriminated_safe_projection_union() -> None:
         adapter.validate_python({**_opaque_memory_view_payload(), "content": _semantic_content()})
     with pytest.raises(ValidationError):
         adapter.validate_python(
             {
                 **_body_memory_view_payload(),
                 "kind": "preference",
             }
         )
 
     list_view = dtos.MemoryListView.model_validate(
-        {
-            "items": (_opaque_memory_view_payload(), _body_memory_view_payload()),
-            "next_cursor": "cursor_0123456789abcdef",
-        }
+        {"items": (_opaque_memory_view_payload(),), "next_cursor": "cursor_0123456789abcdef"}
     )
     assert isinstance(list_view.items[0], dtos.OpaqueAdminMemoryView)
-    assert isinstance(list_view.items[1], dtos.MemoryBodyView)
+    with pytest.raises(ValidationError):
+        dtos.MemoryListView.model_validate(
+            {"items": (_body_memory_view_payload(),), "next_cursor": None}
+        )
+
+
+@pytest.mark.parametrize("projection", ("opaque", "body"))
+@pytest.mark.parametrize(
+    ("consent_state", "next_review_at", "accepted"),
+    (
+        ("current", None, True),
+        ("current", _aware(86_400), True),
+        ("current", _aware(-1), False),
+        ("review_due", None, False),
+        ("review_due", _aware(86_400), True),
+        ("review_due", _aware(-1), False),
+        ("stale", None, False),
+        ("stale", _aware(86_400), True),
+        ("stale", _aware(-1), False),
+        ("blocked", None, True),
+        ("blocked", _aware(86_400), False),
+        ("unavailable", None, True),
+        ("unavailable", _aware(86_400), False),
+    ),
+)
+def test_memory_projection_consent_schedule_matches_truthful_state(
+    projection: str,
+    consent_state: str,
+    next_review_at: datetime | None,
+    accepted: bool,
+) -> None:
+    dtos = _identity_memory_dtos()
+    model = dtos.OpaqueAdminMemoryView if projection == "opaque" else dtos.MemoryBodyView
+    payload = (
+        _opaque_memory_view_payload() if projection == "opaque" else _body_memory_view_payload()
+    )
+    payload["consent_health"] = {
+        "state": consent_state,
+        "next_review_at": next_review_at,
+    }
+
+    if accepted:
+        assert model.model_validate(payload).consent_health.next_review_at == next_review_at
+    else:
+        with pytest.raises(ValidationError):
+            model.model_validate(payload)
+
+
+def test_memory_list_is_opaque_only_and_memory_unavailable_metadata_is_honest() -> None:
+    dtos = _identity_memory_dtos()
+    payload = _opaque_memory_view_payload()
+    payload["consent_health"] = {"state": "current", "next_review_at": None}
+    assert dtos.OpaqueAdminMemoryView.model_validate(payload).consent_health.next_review_at is None
+
+    payload["consent_health"] = {"state": "unavailable", "next_review_at": None}
+    payload["storage_impact"] = {"storage_band": "unavailable", "pending_erasure": False}
+    payload["count_impact"] = {
+        "related_count_band": "unavailable",
+        "pending_lifecycle_actions": 0,
+    }
+    unavailable = dtos.OpaqueAdminMemoryView.model_validate(payload)
+    assert unavailable.consent_health.state == "unavailable"
+    assert unavailable.storage_impact.storage_band == "unavailable"
+    assert unavailable.count_impact.related_count_band == "unavailable"
+
+    for size in (0, 100):
+        assert (
+            len(
+                dtos.MemoryListView.model_validate(
+                    {
+                        "items": tuple(_opaque_memory_view_payload() for _ in range(size)),
+                        "next_cursor": None,
+                    }
+                ).items
+            )
+            == size
+        )
+    with pytest.raises(ValidationError):
+        dtos.MemoryListView.model_validate(
+            {"items": tuple(_opaque_memory_view_payload() for _ in range(101)), "next_cursor": None}
+        )
 
 
 def test_identity_memory_read_views_reject_inconsistent_lifecycle_state() -> None:
     dtos = _identity_memory_dtos()
     payloads = _valid_payloads()
 
     assert dtos.EnrollmentView.model_validate(payloads["EnrollmentView"])
     assert dtos.EnrollmentView.model_validate(
         {
             **payloads["EnrollmentView"],
@@ -683,24 +760,20 @@ def test_identity_memory_read_views_reject_inconsistent_lifecycle_state() -> Non
             **_opaque_memory_view_payload(),
             "state": "active",
             "storage_impact": {**_storage_impact(), "pending_erasure": True},
         },
         {
             **_opaque_memory_view_payload(),
             "state": "pending_delete",
             "storage_impact": {**_storage_impact(), "pending_erasure": False},
             "count_impact": {**_count_impact(), "pending_lifecycle_actions": 0},
         },
-        {
-            **_opaque_memory_view_payload(),
-            "consent_health": {"state": "current", "next_review_at": None},
-        },
         {
             **_opaque_memory_view_payload(),
             "consent_health": {"state": "current", "next_review_at": _aware(-1)},
         },
     ):
         _assert_rejects_payload(dtos.OpaqueAdminMemoryView, inconsistent)
 
 
 def test_identity_memory_dtos_bound_enums_strings_collections_and_aware_times() -> None:
     dtos = _identity_memory_dtos()
@@ -726,20 +799,37 @@ def test_identity_memory_dtos_bound_enums_strings_collections_and_aware_times()
     for kind in (
         "working",
         "episodic",
         "semantic",
         "preference",
         "procedural",
         "relational",
         "policy",
     ):
         assert dtos.MemoryFilter.model_validate({**payloads["MemoryFilter"], "kinds": (kind,)})
+
+    all_consent_states = ("blocked", "current", "review_due", "stale", "unavailable")
+    assert (
+        dtos.MemoryFilter.model_validate(
+            {**payloads["MemoryFilter"], "consent_health": all_consent_states}
+        ).consent_health
+        == all_consent_states
+    )
+    for invalid_consent_health in (
+        ("current", "current"),
+        ("unknown",),
+        (*all_consent_states, "current"),
+    ):
+        _assert_rejects_payload(
+            dtos.MemoryFilter,
+            {**payloads["MemoryFilter"], "consent_health": invalid_consent_health},
+        )
     _assert_rejects_payload(dtos.MemoryFilter, {**payloads["MemoryFilter"], "kinds": ("face",)})
     _assert_rejects_payload(
         dtos.MemoryFilter,
         {**payloads["MemoryFilter"], "kinds": ("working", "working")},
     )
 
     for unsafe_filter in ("audience", "title", "source", "provenance", "content_hash", "body"):
         _assert_rejects_payload(
             dtos.MemoryFilter,
             {**payloads["MemoryFilter"], unsafe_filter: "private-oracle"},

## tests/integration/api/test_owner_app_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/tests/integration/api/test_owner_app_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_owner_app_composition.py
index bc87a66..0bd69d5 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/tests/integration/api/test_owner_app_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_owner_app_composition.py
@@ -11,26 +11,28 @@ import pytest
 from tuntun_contracts.policy import AdminSessionPrincipal
 from tuntun_core.api.auth_dtos import (
     LoopbackOrLanSessionView,
     PasskeyAssertionRequest,
     PasskeyListView,
     PasskeyOptionsRequest,
     PasskeyOptionsView,
 )
 from tuntun_core.api.identity_memory_dtos import (
     EnrollmentView,
+    MemoryBodyView,
     MemoryConsentHealthView,
     MemoryCountImpactView,
     MemoryFilter,
     MemoryListView,
     MemoryStorageImpactView,
     OpaqueAdminMemoryView,
+    SemanticMemoryContentView,
 )
 from tuntun_core.api.lifecycle_dtos import (
     AuditEventSummaryView,
     AuditFilter,
     AuditListView,
     BackupFilter,
     BackupListView,
 )
 from tuntun_core.api.middleware import OwnerApiBoundaryConfig
 from tuntun_core.api.operational_dtos import (
@@ -839,20 +841,39 @@ async def test_owner_filtered_reads_delegate_exact_canonical_filter(
 ) -> None:
     app, _login, _sessions, reads = _app()
 
     response = await _request(app, "GET", path, headers=_owner_headers())
 
     assert response.status_code == 200
     assert type(reads.arguments[name]) is type(expected)
     assert reads.arguments[name] == expected
 
 
+@pytest.mark.asyncio
+async def test_owner_memory_filter_accepts_all_five_unique_consent_states() -> None:
+    app, _login, _sessions, reads = _app()
+    consent_states = ("blocked", "current", "review_due", "stale", "unavailable")
+    query = "&".join(f"consent_health={state}" for state in consent_states)
+
+    response = await _request(
+        app,
+        "GET",
+        f"/api/v1/memories?{query}",
+        headers=_owner_headers(),
+    )
+
+    assert response.status_code == 200
+    filters = cast(MemoryFilter, reads.arguments["memories"])
+    assert type(filters) is MemoryFilter
+    assert filters.consent_health == consent_states
+
+
 @pytest.mark.asyncio
 async def test_owner_app_exposes_fail_closed_capabilities_and_delegates_server_search() -> None:
     app, _login, _sessions, reads = _app()
 
     capabilities_response = await _request(
         app,
         "GET",
         "/api/v1/capabilities",
         headers=_owner_headers(),
     )
@@ -884,20 +905,26 @@ async def test_owner_app_exposes_fail_closed_capabilities_and_delegates_server_s
     (
         ("profiles", "/api/v1/profiles?limit=050"),
         ("profiles", "/api/v1/profiles?active=1"),
         ("profiles", "/api/v1/profiles?limit=10&limit=20"),
         ("profiles", "/api/v1/profiles?unknown=private-query-sentinel"),
         (
             "memories",
             "/api/v1/memories?profile_id=AAAAAAAA-0000-4000-8000-000000000001",
         ),
         ("memories", "/api/v1/memories?kinds=semantic&kinds=semantic"),
+        (
+            "memories",
+            "/api/v1/memories?consent_health=blocked&consent_health=current"
+            "&consent_health=review_due&consent_health=stale"
+            "&consent_health=unavailable&consent_health=current",
+        ),
         ("memories", "/api/v1/memories?created_after=2026-09-01"),
         (
             "memories",
             "/api/v1/memories?created_after=2026-09-02T00:00:00Z"
             "&created_before=2026-09-01T00:00:00Z",
         ),
         ("approvals", "/api/v1/approvals?state=unknown"),
         ("audit", "/api/v1/audit?categories=auth&categories=auth"),
         (
             "audit",
@@ -1093,20 +1120,98 @@ async def test_owner_filtered_reads_accept_exact_nonempty_item_models() -> None:
         response = await _request(
             _app_with_read_ports(ports),
             "GET",
             path,
             headers=_owner_headers(),
         )
 
         assert response.status_code == 200
 
 
+def _body_memory_projection(memory_handle: str, private_value: str) -> MemoryBodyView:
+    return MemoryBodyView(
+        projection_kind="authorized_body",
+        memory_handle=memory_handle,
+        kind="semantic",
+        state="active",
+        audience="subject_private",
+        sensitivity="personal",
+        created_at=_NOW,
+        review_at=None,
+        expires_at=None,
+        storage_impact=MemoryStorageImpactView(storage_band="low", pending_erasure=False),
+        count_impact=MemoryCountImpactView(
+            related_count_band="single",
+            pending_lifecycle_actions=0,
+        ),
+        consent_health=MemoryConsentHealthView(
+            state="current",
+            next_review_at=_NOW + timedelta(days=30),
+        ),
+        content=SemanticMemoryContentView(
+            kind="semantic",
+            subject="owner",
+            predicate="remembers",
+            object=private_value,
+        ),
+    )
+
+
+@pytest.mark.asyncio
+async def test_owner_memory_list_rejects_bypass_constructed_body_without_leakage() -> None:
+    reads = _Reads()
+    private_value = "memory-list-private-sentinel"
+
+    async def body_memories(
+        context: OwnerRequestContext,
+        filters: MemoryFilter,
+    ) -> MemoryListView:
+        await reads.memories(context, filters)
+        body = _body_memory_projection(_MEMORY_HANDLE, private_value)
+        return MemoryListView.model_construct(items=(body,), next_cursor=None)
+
+    app = _app_with_read_ports(replace(_read_ports(reads), memory_list_reader=body_memories))
+    response = await _request(app, "GET", "/api/v1/memories", headers=_owner_headers())
+
+    assert response.status_code == 503
+    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
+    assert response.headers["cache-control"] == "no-store"
+    assert response.headers["dpop-nonce"] == _NEXT_NONCE
+    assert private_value not in response.text
+
+
+@pytest.mark.asyncio
+async def test_owner_memory_detail_still_returns_an_authorized_body_projection() -> None:
+    reads = _Reads()
+    private_value = "memory-detail-private-sentinel"
+
+    async def body_memory(
+        context: OwnerRequestContext,
+        memory_handle: str,
+    ) -> MemoryBodyView:
+        reads._record("memory", context)
+        reads.arguments["memory"] = memory_handle
+        return _body_memory_projection(memory_handle, private_value)
+
+    app = _app_with_read_ports(replace(_read_ports(reads), memory_reader=body_memory))
+    response = await _request(
+        app,
+        "GET",
+        f"/api/v1/memories/{_MEMORY_HANDLE}",
+        headers=_owner_headers(),
+    )
+
+    assert response.status_code == 200
+    assert response.json()["projection_kind"] == "authorized_body"
+    assert response.json()["content"]["object"] == private_value
+
+
 @pytest.mark.asyncio
 async def test_owner_filtered_read_rejects_subclassed_list_item() -> None:
     reads = _Reads()
 
     class _ProfileSummarySubclass(ProfileSummaryView):
         private_detail: str
 
     async def wrong_profiles(
         context: OwnerRequestContext,
         filters: ProfileFilter,

## tests/unit/admin/client-types.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/tests/unit/admin/client-types.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/admin/client-types.ts
index 11c3bf7..3656dbb 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/tests/unit/admin/client-types.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/admin/client-types.ts
@@ -9,20 +9,41 @@ declare const stepUp: (required: StepUpRequired) => Promise<string>;
 
 const preparedMutationId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588c";
 const idempotencyKey = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b";
 
 void client.request("GET", "/api/v1/overview");
 void client.request("GET", "/api/v1/audit", {query: {limit: 25}});
 void client.request("GET", "/api/v1/backups", {
   query: {cursor: "curh_v1_AAAAAAAAAAAAAAAA"},
 });
 void client.request("GET", "/api/v1/backups", {query: {cursor: null}});
+void client.request("GET", "/api/v1/memories", {
+  query: {
+    consent_health: [
+      "blocked",
+      "current",
+      "review_due",
+      "stale",
+      "unavailable",
+    ],
+    created_after: "2026-08-27T08:00:00Z",
+    created_before: "2026-08-28T08:00:00Z",
+    cursor: "cursor_0123456789abcdef",
+    expires_before: "2027-08-27T08:00:00Z",
+    kinds: ["episodic", "working"],
+    limit: 10,
+    profile_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f",
+    review_before: "2026-09-27T08:00:00Z",
+    sensitivity_bands: ["low", "personal"],
+    states: ["active", "expired"],
+  },
+});
 // @ts-expect-error Backup pages have a fixed server-side limit.
 void client.request("GET", "/api/v1/backups", {query: {limit: 100}});
 void client.request("POST", "/api/v1/auth/step-up/pin", {
   body: {
     prepared_mutation_id: preparedMutationId,
     idempotency_key: idempotencyKey,
     pin: "12345678",
   },
 });
 void client.mutate(

## tests/unit/admin/client.test.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/tests/unit/admin/client.test.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/admin/client.test.ts
index 9a8e975..195b8ea 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/tests/unit/admin/client.test.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/admin/client.test.ts
@@ -953,33 +953,45 @@ describe("TuntunClient", () => {
           categories: ["download", "auth"],
           cursor: null,
           limit: 25,
           outcomes: ["redacted", "allowed"],
         },
       }),
     ).resolves.toEqual({items: []});
     await expect(
       request("GET", "/api/v1/memories", {
         query: {
-          consent_health: ["stale", "current"],
+          consent_health: [
+            "unavailable",
+            "stale",
+            "review_due",
+            "current",
+            "blocked",
+          ],
+          created_after: "2026-08-27T08:00:00Z",
+          created_before: "2026-08-28T08:00:00Z",
+          cursor: "cursor_0123456789abcdef",
+          expires_before: "2027-08-27T08:00:00Z",
           kinds: ["working", "episodic"],
           limit: 10,
+          profile_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f",
+          review_before: "2026-09-27T08:00:00Z",
           sensitivity_bands: ["personal", "low"],
           states: ["expired", "active"],
         },
       }),
     ).resolves.toEqual({items: []});
 
     expect(calls.map(({url}) => url)).toEqual([
       `${baseOrigin}/api/v1/profiles/018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f`,
       `${baseOrigin}/api/v1/audit?categories=auth&categories=download&limit=25&outcomes=allowed&outcomes=redacted`,
-      `${baseOrigin}/api/v1/memories?consent_health=current&consent_health=stale&kinds=episodic&kinds=working&limit=10&sensitivity_bands=low&sensitivity_bands=personal&states=active&states=expired`,
+      `${baseOrigin}/api/v1/memories?consent_health=blocked&consent_health=current&consent_health=review_due&consent_health=stale&consent_health=unavailable&created_after=2026-08-27T08%3A00%3A00Z&created_before=2026-08-28T08%3A00%3A00Z&cursor=cursor_0123456789abcdef&expires_before=2027-08-27T08%3A00%3A00Z&kinds=episodic&kinds=working&limit=10&profile_id=018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f&review_before=2026-09-27T08%3A00%3A00Z&sensitivity_bands=low&sensitivity_bands=personal&states=active&states=expired`,
     ]);
     expect(proofs.map(({url}) => url)).toEqual(calls.map(({url}) => url));
   });
 
   it("round-trips BackupView handles in backup routes and rejects confirmation labels", async () => {
     const calls: LoopbackTransportRequest[] = [];
     const proofs: LoopbackProofInput[] = [];
     const client = clientFor(
       [
         jsonResponse(200, {state: "verified"}, secondNonce),
@@ -1115,20 +1127,34 @@ describe("TuntunClient", () => {
     ).rejects.toThrow("query parameter is invalid");
     await expect(
       request("GET", "/api/v1/audit", {query: {categories: ["auth%2Cdownload"]}}),
     ).rejects.toThrow("query parameter is invalid");
     await expect(
       request("GET", "/api/v1/memories", {query: {kinds: ["episodic,working"]}}),
     ).rejects.toThrow("query parameter is invalid");
     await expect(
       request("GET", "/api/v1/memories", {query: {kinds: ["episodic%2Cworking"]}}),
     ).rejects.toThrow("query parameter is invalid");
+    await expect(
+      request("GET", "/api/v1/memories", {
+        query: {
+          consent_health: [
+            "blocked",
+            "current",
+            "review_due",
+            "stale",
+            "unavailable",
+            "current",
+          ],
+        },
+      }),
+    ).rejects.toThrow("query parameter is invalid");
     expect(proofs).toEqual([]);
     expect(calls).toEqual([]);
   });
 
   it("rejects oversized URLs and request bodies before proof signing", async () => {
     const calls: LoopbackTransportRequest[] = [];
     const proofs: LoopbackProofInput[] = [];
     const client = clientFor([], calls, proofs);
     const request = client.request.bind(client) as unknown as UnsafeRequest;
     const mutate = client.mutate.bind(client) as unknown as UnsafeMutate;
@@ -2312,21 +2338,21 @@ describe("TuntunClient", () => {
 
     const deleteMemory = clientFor(
       [jsonResponse(200, {deleted: true}, secondNonce)],
       [],
       [],
     );
     await expect(
       deleteMemory.mutate(
         "DELETE",
         "/api/v1/memories/{memory_id}",
-        {path: {memory_id: "memh_v1_alpha"}, body: {}},
+        {path: {memory_id: "memh_v1_alpha000"}, body: {}},
         async () => stepUpGrantId,
       ),
     ).rejects.toThrow("response status does not match generated contract");
 
     const sse = clientFor(
       [
         new Response("{}", {
           status: 200,
           headers: {
             "Content-Type": "application/json",

## tests/e2e/memory.spec.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/tests/e2e/memory.spec.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/memory.spec.ts
index 79c71c0..4a87af6 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/tests/e2e/memory.spec.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/e2e/memory.spec.ts
@@ -15,21 +15,21 @@ test("owner administration exposes only the non-oracular lifecycle projection",
           next_review_at: "2026-09-26T08:00:00Z",
           state: "current",
         },
         count_impact: {
           pending_lifecycle_actions: 0,
           related_count_band: "single",
         },
         created_at: "2026-08-27T08:00:00Z",
         expires_at: "2026-11-25T08:00:00Z",
         kind: "semantic",
-        memory_handle: "memory_opaque_e2e",
+        memory_handle: "memh_v1_memory_opaque_e2e",
         projection_kind: "opaque_admin",
         review_at: "2026-09-26T08:00:00Z",
         sensitivity_band: "personal",
         state: "active",
         storage_impact: {pending_erasure: false, storage_band: "low"},
       },
     ],
     next_cursor: null,
   } satisfies MemoryListView);
 

## docs/superpowers/plans/2026-09-20-memory-read-contract.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/docs/superpowers/plans/2026-09-20-memory-read-contract.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-20-memory-read-contract.md
index e69de29..74e4c42 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/docs/superpowers/plans/2026-09-20-memory-read-contract.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-20-memory-read-contract.md
@@ -0,0 +1,126 @@
+# Memory Read Contract Implementation Plan
+
+> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
+
+**Goal:** Make the existing memory list contract metadata-only and represent unavailable facts truthfully from DTO through existing cards.
+
+**Architecture:** Keep the existing routes and DTOs; narrow only list items and repair memory-specific enums and invariants. Regenerate existing artifacts and align the current browser boundary and card labels. No new reader or permission mechanism is introduced.
+
+**Tech Stack:** Python/Pydantic/FastAPI, generated OpenAPI/TypeScript, React, pytest and Vitest/jsdom using installed dependencies.
+
+## Global Constraints
+
+- Memory lists contain only opaque metadata; detail retains the existing body-or-opaque union.
+- Add `unavailable` only to memory consent/storage/count states; approval enums are unchanged.
+- `current` accepts null next review; `review_due`/`stale` require a date; `blocked`/`unavailable` require null; any present next review is not before creation.
+- Null review means unavailable; null expiry means does not expire; no synthetic dates, bands, counts or authority.
+- Memory handles remain `memh_v1_` plus `[A-Za-z0-9_]+`, total length 16..128; list maximum 100; pending actions 0..64; consent filter maximum five unique states.
+- No new dependencies, installs, live app/listener/browser/robot/provider/credentials/installed-database access, VPN changes, git staging, commits, merges or pushes.
+- Preserve the 200-path dirty baseline and all accepted prior repairs; use `apply_patch` for authored edits and existing generators for generated artifacts.
+
+---
+
+### Task 1: Repair memory list contract through the existing console
+
+**Files:**
+- Modify: `apps/core/src/tuntun_core/api/identity_memory_dtos.py`
+- Modify: `apps/core/src/tuntun_core/api/routes/owner_reads.py`
+- Generate: `packages/contracts/openapi/admin-v1.yaml`, `apps/admin/src/api/generated/admin-v1.ts`
+- Modify: `apps/admin/src/api/client.ts`, `apps/admin/src/api/owner-console-client.ts`
+- Modify: `apps/admin/src/app.tsx`, `apps/admin/src/i18n.ts`
+- Test: `tests/contract/test_owner_api_identity_memory_dtos.py`, `tests/contract/test_owner_api_openapi.py`, `tests/integration/api/test_owner_app_composition.py`
+- Test: `tests/unit/admin/client.test.ts`, `tests/unit/admin/client-types.ts`, `apps/admin/src/api/owner-console-client.test.ts`, `apps/admin/src/app.test.tsx`, `apps/admin/src/i18n.test.ts`
+- Update an existing in-scope fixture only where the tightened list contract exposes an invalid memory handle/body list. Report every such file; do not weaken the contract to preserve a bad fixture.
+
+**Interfaces:**
+- Consumes: existing `MemoryListView`, `MemoryView`, `MemoryFilter`, `require_exact_owner_read_model`, generated management resource types and generic `read("memories")`.
+- Produces: same route/client interfaces, with `MemoryListView.items: tuple[OpaqueAdminMemoryView, ...]` and truthful memory-only states. No new API method, source, mutation or UI flow.
+
+- [x] **Step 1: Add focused failing DTO, route and client regression tests.** Use existing fixture builders, not an alternate DTO. The key behavioral assertions are:
+
+```python
+payload = _opaque_memory_view_payload()
+payload["consent_health"] = {"state": "current", "next_review_at": None}
+assert dtos.OpaqueAdminMemoryView.model_validate(payload).consent_health.next_review_at is None
+payload["consent_health"] = {"state": "unavailable", "next_review_at": None}
+payload["storage_impact"]["storage_band"] = "unavailable"
+payload["count_impact"]["related_count_band"] = "unavailable"
+assert dtos.OpaqueAdminMemoryView.model_validate(payload).consent_health.state == "unavailable"
+with pytest.raises(ValidationError):
+    dtos.MemoryListView.model_validate({"items": [_body_memory_view_payload()], "next_cursor": None})
+```
+
+Parameterize both opaque and body DTOs over current/null and valid date, review_due/stale null/date, blocked/unavailable null/date, and before-creation dates. Preserve explicit detail body success. For route tests use a bypass-constructed `MemoryListView` containing a real `MemoryBodyView`, assert the existing uniform unavailable response and no private value; retain a successful body detail test. Test list sizes 0,100,101 and full five-state unique filter versus duplicates/unknown/six elements.
+
+At the existing browser `read("memories")` boundary, assert valid unavailable/current-null opaque responses succeed, body-bearing lists and each malformed invariant reject. Test the approval response still rejects unavailable storage/count. Add canonical encoder regression carrying all five consent values, sorted repeated query keys, and unchanged other filters/cursor. Add card assertions for null review versus null expiry and memory unavailable bands, in both supported locales.
+
+Run focused new tests before implementation; record expected failure output and command in the task report. No test may succeed merely because an import or unrelated fixture fails.
+
+- [x] **Step 2: Implement the closed DTO/route changes and regenerate published artifacts.**
+
+```python
+type MemoryConsentHealthState = Literal["current", "review_due", "stale", "blocked", "unavailable"]
+type MemoryStorageBand = Literal["none", "low", "moderate", "high", "unavailable"]
+type MemoryCountBand = Literal["none", "single", "few", "many", "unavailable"]
+# MemoryFilter.consent_health: Field(min_length=0, max_length=5)
+# MemoryListView.items:
+items: Annotated[tuple[OpaqueAdminMemoryView, ...], Field(min_length=0, max_length=100)]
+```
+
+Replace only the consent block of `_validate_memory_lifecycle`, preserving its other guards:
+
+```python
+next_review_at = consent_health.next_review_at
+if consent_health.state in {"review_due", "stale"} and next_review_at is None:
+    raise ValueError("review-due or stale consent requires next review time")
+if consent_health.state in {"blocked", "unavailable"} and next_review_at is not None:
+    raise ValueError("blocked or unavailable consent cannot carry next review time")
+if next_review_at is not None and next_review_at < created_at:
+    raise ValueError("consent review time must not precede memory creation")
+```
+
+The memories route exact item type tuple becomes `(OpaqueAdminMemoryView,)`; keep detail handling unchanged. Update published-schema assertions to prove list items reference only the opaque DTO and the separate detail union still includes both variants. Generate with the installed runtime:
+
+```sh
+.venv/bin/python scripts/generate_openapi.py --write
+pnpm --filter @tuntun/admin generate:openapi
+```
+
+- [x] **Step 3: Align browser validation and current card rendering.**
+
+Keep the existing approval band sets narrow. Add separate memory storage/count sets containing unavailable; add unavailable to `memoryConsentStates`. Raise only the memory consent encoder maximum to five. Validate list items only as exact opaque objects (including literal `projection_kind`), not as the body-or-opaque union. Remove body-only validator helpers only if this leaves them truly unused; do not introduce an unused detail validator or detail method.
+
+```ts
+const memoryStorageImpactBands = new Set(["high", "low", "moderate", "none", "unavailable"]);
+const memoryCountImpactBands = new Set(["few", "many", "none", "single", "unavailable"]);
+const memoryConsentStates = new Set(["blocked", "current", "review_due", "stale", "unavailable"]);
+```
+
+Use existing `isAwareRfc3339Timestamp` for all present memory dates and exact keys for nested values. After structural validation, enforce the same lifecycle predicates as Python: review/expiry >= creation; expiry >= review when both present; expired requires expiry; pending_erasure only pending_delete; pending_delete needs pending_erasure or positive action count; consent rules in Step 2; pending actions safe integer 0..64. Validate the exact memory handle regex and length. Preserve the existing generic page cursor/size constraints.
+
+Timestamp ordering must retain Python's microsecond precision: a review at `.000001` before creation at `.000002` must reject, even though `Date.parse` alone rounds both to the same millisecond. Normalize offset instants before comparison; equivalent `Z` and offset representations are equal. Cover both cases without changing unrelated backup timestamp behavior.
+
+Narrow the card sensitivity helper to `memory.sensitivity_band` after list type generation, eliminating the now-unreachable body branch. Use the existing `common.unavailable` key for missing summary values and null review. Add paired `common.doesNotExpire` values `Does not expire` and `समाप्ति तिथि नहीं है` for null expiry. Replace the shared optional date formatter with direct field-specific branches or two meaningfully named formatters; no generic formatter may conflate those nulls.
+
+```tsx
+<dd>{memory.review_at === null ? t("common.unavailable") : formatTimestamp(locale, memory.review_at)}</dd>
+<dd>{memory.expires_at === null ? t("common.doesNotExpire") : formatTimestamp(locale, memory.expires_at)}</dd>
+<dd>{memory.storage_impact.storage_band === "unavailable" ? t("common.unavailable") : memory.storage_impact.storage_band}</dd>
+```
+
+Apply the same unavailable-only localization to count and consent. Keep existing list body-hidden text, controls, routes and permissions; this task does not add reveal or pretend the source is available.
+
+- [x] **Step 4: Verify the complete bounded change and self-review.**
+
+```sh
+.venv/bin/python -m pytest -q tests/contract/test_owner_api_identity_memory_dtos.py tests/contract/test_owner_api_openapi.py tests/integration/api/test_owner_app_composition.py tests/unit/api/test_owner_read_composition.py --tb=short
+pnpm --filter @tuntun/admin exec vitest run apps/admin/src/api/owner-console-client.test.ts tests/unit/admin/client.test.ts apps/admin/src/app.test.tsx apps/admin/src/i18n.test.ts
+pnpm --filter @tuntun/admin typecheck
+pnpm --filter @tuntun/admin lint
+.venv/bin/python scripts/generate_openapi.py --check
+git diff --check
+```
+
+Use existing generator CLI help if its check flag differs, and report the actual command. Run Ruff check/format-check on changed Python files. Do not run package installation or browser/e2e/app-server commands. Report TDD evidence, all changed files, generated drift checks and any inherited warnings precisely; do not claim full project or child memory support.
+
+- [ ] **Step 5: Independent acceptance and preservation gate (controller).** Generate unique incremental task/final review packages against `memory-read-contract-baseline.json`; obtain task spec/quality and final integrated review approval; resolve findings with covering tests. Re-run bounded integration gates, compare all untouched baseline hashes and HEAD/index, then update checkpoint/progress. No commit because user authority excludes it.

## docs/superpowers/specs/2026-09-20-memory-read-contract-design.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/docs/superpowers/specs/2026-09-20-memory-read-contract-design.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-20-memory-read-contract-design.md
index e69de29..26278e3 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/memory-read-contract-review-before/docs/superpowers/specs/2026-09-20-memory-read-contract-design.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-20-memory-read-contract-design.md
@@ -0,0 +1,25 @@
+# Truthful, metadata-only memory list contract
+
+## Scope and decision
+
+This is a bounded prerequisite to the owner memory reader, not delivery of that reader. Repair the already-published API/client contract and existing memory cards so missing metadata has an honest representation and list requests cannot transport memory bodies. The user authorized small design changes without another approval. These changes implement the accepted owner-safe, reveal-on-demand memory design; they do not change privacy authority.
+
+Production memory readers remain unavailable until their actual storage/authorization source is wired. Child record consent/guardian/approval bindings are a separate required writer and projection prerequisite; this change supplies no substitute for them. Detail remains the existing body-or-opaque contract; adding a detail client, reader, filters UI or pagination UI is not in this slice.
+
+## Contract
+
+- Add `unavailable` to memory-only consent, storage, and related-count states. Approval impact enums remain unchanged.
+- Memory consent filters accept at most five unique values, matching the five states. Existing canonical repeated-parameter transport remains unchanged except for this bound.
+- `current` consent accepts a nullable `next_review_at`: a trusted source may have proved non-expiring consent. `review_due` and `stale` require an aware timestamp. `blocked` and `unavailable` require null. Any present consent review timestamp must not precede memory creation. The DTO validates shape, not consent authority.
+- `review_at=null` means no authoritative review date is available. `expires_at=null` means the stored record has no expiry. Never synthesize dates or use either null meaning for the other.
+- `MemoryListView.items` contains only `OpaqueAdminMemoryView`, at most 100 items. The exact route guard and browser runtime validator reject body-bearing list items, including bypass-constructed DTO values. Detail retains `MemoryView` as a discriminated body/opaque union.
+- Opaque list runtime validation matches its published handle, timestamp, nested keys, enum, lifecycle and count bounds. A memory handle has prefix `memh_v1_`, total length 16..128, and suffix `[A-Za-z0-9_]+`. Pending action counts are safe integers 0..64. No body/audience/exact-sensitivity or extra field enters an opaque item. Preserve the existing cursor contract and generic list validation.
+- Existing memory cards localize unavailable consent/storage/count values using the existing unavailable label. Null review displays `Unavailable`; null expiry displays `Does not expire`, with matching English/Hindi keys. Other existing values retain their presentation.
+
+## Validation
+
+Test both DTO projections for every consent state/null/date combination, nested unavailable bands and old values, unknown values, duplicate/oversized filters, list limits and body rejection. Verify generated OpenAPI and TypeScript, with the detail union unchanged. Exercise the actual route's closed error boundary for a body-bearing list and detail success separately. Browser unit tests cover exact opaque shape, invalid handles/times, timestamp ordering, count 0/64/-1/65/fraction, current/null, blocked/unavailable/date rejection, unavailable bands, approval non-widening, five-value canonical query encoding, and truthful English/Hindi memory-card labels. Run in-process ASGI, Python and jsdom tests only; no app server, listener, browser or hardware.
+
+## Preservation
+
+Baseline `memory-read-contract` captures 200 dirty paths at HEAD `f779ee813929fdcf142d4adc681d2704c83f3a09`. Incremental reviews compare overlaps with that baseline, not HEAD. Preserve all prior async, expiry, backup, identity and PTT work. No installation, dependency change, live database, credentials, provider, robot, VPN change, git staging or commits.
