# Privacy evidence validation Task2 frozen diff v2

Base: exact dirty before-copy; HEAD f779ee813929fdcf142d4adc681d2704c83f3a09 unchanged. Includes sparse own-index guard and diagnostic DST-negative witness.


diff --git a/.superpowers/sdd/privacy-view-validation-before/apps/admin/src/api/owner-console-client.ts b/apps/admin/src/api/owner-console-client.ts
index 3f846d0..fe60314 100644
--- a/.superpowers/sdd/privacy-view-validation-before/apps/admin/src/api/owner-console-client.ts
+++ b/apps/admin/src/api/owner-console-client.ts
@@ -1228,80 +1228,91 @@ function encodeAssertion(
 
 function bufferSourceToBase64Url(value: unknown): string {
   if (value instanceof ArrayBuffer) return bytesToBase64Url(new Uint8Array(value));
   if (ArrayBuffer.isView(value)) {
     return bytesToBase64Url(
       new Uint8Array(value.buffer, value.byteOffset, value.byteLength),
     );
   }
   throw new TuntunClientProtocolError("passkey binary field is invalid");
 }
 
 function stringToBase64Url(value: string): string {
   return bytesToBase64Url(new TextEncoder().encode(value));
 }
 
 function bytesToBase64Url(bytes: Uint8Array): string {
   let binary = "";
   for (const byte of bytes) binary += String.fromCharCode(byte);
   return btoa(binary).replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/u, "");
 }
 
 function base64UrlToBytes(value: string): Uint8Array {
   const padded = value.replaceAll("-", "+").replaceAll("_", "/").padEnd(
     Math.ceil(value.length / 4) * 4,
     "=",
   );
   const binary = atob(padded);
   return Uint8Array.from(binary, (character) => character.charCodeAt(0));
 }
 
 const canonicalPrivacyEffectIds = [
   "p1.conversation_capture",
   "p2.tuntun_home_dispatch",
   "p3.camera_outcomes",
   "p4.room_media_display",
   "p5.private_ai_desktop_robot",
   "p6.remote_plugin",
   "shared_display_projection",
 ] as const;
 const privacyEffectIds = new Set<string>(canonicalPrivacyEffectIds);
+const canonicalPrivacyAcknowledgements = [
+  "reachy",
+  "stt",
+  "llm",
+  "tts",
+  "outputs",
+  "graph",
+  "ephemeral",
+  "identity_buffers",
+  "admin_cache",
+] as const;
 const privacyEffectStates = new Set([
   "acknowledged",
   "authority_revoked",
   "physically_verified",
   "stop_requested",
   "unverified",
 ]);
 const privacyStates = new Set([
   "active",
   "degraded_local_blocked",
   "failed_local_authority",
   "inactive",
 ]);
 const ownerCredentialCapabilities = new Set([
   "adult_self_consent",
   "owner_admin",
   "profile_persona",
 ]);
 const canonicalUuidPattern =
   /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/u;
 const consentHealthStates = new Set(["ok", "needs_attention", "unavailable"]);
 const approvalKinds = new Set([
   "budget",
   "identity_enrollment",
   "memory",
   "provider",
   "sensitive_change",
 ]);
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
 const memoryStorageImpactBands = new Set([
   "high",
@@ -2536,146 +2547,219 @@ function isOwnerSearchResultView(value: unknown): boolean {
   if (!isRecord(value)) return false;
   return (
     hasExactKeys(value, [
       "description",
       "kind",
       "label",
       "result_id",
       "target_route",
     ]) &&
     isString(value.result_id) &&
     value.result_id.length >= 8 &&
     value.result_id.length <= 128 &&
     /^[A-Za-z0-9_.:-]+$/u.test(value.result_id) &&
     enumHas(ownerSearchResultKinds, value.kind) &&
     isString(value.label) &&
     enumHas(ownerConsoleRouteIds, value.target_route) &&
     isNullableString(value.description)
   );
 }
 
 function isOwnerSearchQuery(value: unknown): value is string {
   return (
     typeof value === "string" &&
     value.length >= 1 &&
     value.length <= 64 &&
     !hasControlCharacter(value)
   );
 }
 
 function isOwnerApiSurfacePath(value: unknown): value is string {
   return (
     typeof value === "string" &&
     value.length >= 7 &&
     value.length <= 128 &&
     /^\/api\/v1(?:\/[A-Za-z0-9{}_-]+)+$/u.test(value)
   );
 }
 
 function isPrivacyEffectStatusView(value: unknown): boolean {
   if (!isRecord(value)) return false;
-  return (
-    hasExactKeys(value, [
+  if (
+    !hasExactKeys(value, [
       "acknowledged_at",
       "authority_revoked_at",
       "controller",
       "deadline_at",
       "effect_id",
       "physically_verified_at",
       "privacy_generation",
       "reason_code",
       "safe_message_id",
       "state",
       "stop_requested_at",
-    ]) &&
-    privacyEffectIds.has(String(value.effect_id)) &&
-    Number.isSafeInteger(value.privacy_generation) &&
-    Number(value.privacy_generation) >= 0 &&
-    privacyEffectStates.has(String(value.state)) &&
-    typeof value.authority_revoked_at === "string" &&
-    (value.stop_requested_at === null || typeof value.stop_requested_at === "string") &&
-    (value.acknowledged_at === null || typeof value.acknowledged_at === "string") &&
-    (value.physically_verified_at === null || typeof value.physically_verified_at === "string") &&
-    (value.deadline_at === null || typeof value.deadline_at === "string") &&
-    typeof value.controller === "string" &&
-    typeof value.reason_code === "string" &&
-    typeof value.safe_message_id === "string"
-  );
+    ]) ||
+    !enumHas(privacyEffectIds, value.effect_id) ||
+    !Number.isSafeInteger(value.privacy_generation) ||
+    Number(value.privacy_generation) < 0 ||
+    !enumHas(privacyEffectStates, value.state) ||
+    !isAwareRfc3339Timestamp(value.authority_revoked_at) ||
+    (value.stop_requested_at !== null && !isAwareRfc3339Timestamp(value.stop_requested_at)) ||
+    (value.acknowledged_at !== null && !isAwareRfc3339Timestamp(value.acknowledged_at)) ||
+    (value.physically_verified_at !== null &&
+      !isAwareRfc3339Timestamp(value.physically_verified_at)) ||
+    (value.deadline_at !== null && !isAwareRfc3339Timestamp(value.deadline_at)) ||
+    !isPrivacyDisplayText(value.controller) ||
+    !isPrivacyDisplayText(value.reason_code) ||
+    !isPrivacyDisplayText(value.safe_message_id)
+  ) {
+    return false;
+  }
+
+  const present = [
+    value.stop_requested_at !== null,
+    value.acknowledged_at !== null,
+    value.physically_verified_at !== null,
+  ];
+  const patterns: Record<string, readonly boolean[]> = {
+    authority_revoked: [false, false, false],
+    stop_requested: [true, false, false],
+    acknowledged: [true, true, false],
+    physically_verified: [true, true, true],
+  };
+  const required = typeof value.state === "string" ? patterns[value.state] : undefined;
+  if (required && present.some((item, index) => item !== required[index])) {
+    return false;
+  }
+
+  const ordered = [
+    value.authority_revoked_at,
+    value.stop_requested_at,
+    value.acknowledged_at,
+    value.physically_verified_at,
+  ].filter((item): item is string => typeof item === "string");
+  if (ordered.some((item, index) => index > 0 &&
+    compareAwareRfc3339Timestamps(ordered[index - 1], item) > 0)) {
+    return false;
+  }
+  return !(typeof value.deadline_at === "string" &&
+    compareAwareRfc3339Timestamps(value.deadline_at, ordered[0]) < 0);
+}
+
+function isPrivacyDisplayText(value: unknown): value is string {
+  if (typeof value !== "string" || value !== value.trim()) return false;
+  const points = Array.from(value);
+  return points.length >= 1 && points.length <= 256 && points.every(character =>
+    !/\p{C}/u.test(character) &&
+    (character === " " || !/\p{White_Space}/u.test(character)));
 }
 
 export function isCanonicalPrivacyEffectRegistry(
   value: unknown,
 ): value is PrivacyView["privacy_effects"] {
   return (
     Array.isArray(value) &&
     value.length === canonicalPrivacyEffectIds.length &&
-    value.every(
-      (effect, index) =>
-        isPrivacyEffectStatusView(effect) &&
-        isRecord(effect) &&
-        effect.effect_id === canonicalPrivacyEffectIds[index],
+    canonicalPrivacyEffectIds.every(
+      (effectId, index) => {
+        if (!Object.hasOwn(value, index)) return false;
+        const effect = value[index];
+        return (
+          isPrivacyEffectStatusView(effect) &&
+          isRecord(effect) &&
+          effect.effect_id === effectId
+        );
+      },
     )
   );
 }
 
 function isOwnerSessionView(value: unknown): value is LoopbackSessionView {
   if (!isRecord(value)) return false;
   if (
     typeof value.idle_expires_at !== "string" ||
     typeof value.absolute_expires_at !== "string"
   ) {
     return false;
   }
   if (value.access_mode === "loopback") {
     return (
       typeof value.loopback_token === "string" &&
       typeof value.proof_nonce === "string" &&
       value.csrf_token === null
     );
   }
   if (value.access_mode === "lan_https") {
     return (
       value.loopback_token === null &&
       value.proof_nonce === null &&
       typeof value.csrf_token === "string"
     );
   }
   return false;
 }
 
 function isPasskeyOptionsView(value: unknown): value is PasskeyOptionsView {
   return (
     isRecord(value) &&
     typeof value.public_key_options_json_b64 === "string" &&
     typeof value.expires_at === "string"
   );
 }
 
 function isStepUpGrantView(value: unknown): value is StepUpGrantView {
   return isRecord(value) && typeof value.step_up_grant_id === "string";
 }
 
 function isPrivacyView(value: unknown): value is PrivacyView {
-  return (
-    isRecord(value) &&
-    hasExactKeys(value, [
+  if (
+    !isRecord(value) ||
+    !hasExactKeys(value, [
       "edge_acknowledged",
       "local_authority_closed",
       "missing_acknowledgements",
       "privacy_effects",
       "state",
       "updated_at",
-    ]) &&
-    privacyStates.has(String(value.state)) &&
-    typeof value.local_authority_closed === "boolean" &&
-    typeof value.edge_acknowledged === "boolean" &&
-    Array.isArray(value.missing_acknowledgements) &&
-    (value.state === "active" || value.state === "degraded_local_blocked"
-      ? isCanonicalPrivacyEffectRegistry(value.privacy_effects)
-      : Array.isArray(value.privacy_effects) && value.privacy_effects.length === 0) &&
-    typeof value.updated_at === "string"
-  );
+    ]) ||
+    !enumHas(privacyStates, value.state) ||
+    typeof value.local_authority_closed !== "boolean" ||
+    typeof value.edge_acknowledged !== "boolean" ||
+    !isCanonicalPrivacyAcknowledgementSubset(value.missing_acknowledgements) ||
+    !isAwareRfc3339Timestamp(value.updated_at)
+  ) {
+    return false;
+  }
+
+  const missing = value.missing_acknowledgements;
+  if (value.state === "inactive" || value.state === "failed_local_authority") {
+    return !value.local_authority_closed &&
+      !value.edge_acknowledged &&
+      missing.length === 0 &&
+      Array.isArray(value.privacy_effects) &&
+      value.privacy_effects.length === 0;
+  }
+  if (!value.local_authority_closed ||
+    !isCanonicalPrivacyEffectRegistry(value.privacy_effects)) {
+    return false;
+  }
+  if (value.state === "active") {
+    return value.edge_acknowledged && missing.length === 0;
+  }
+  return missing.length > 0 &&
+    value.edge_acknowledged === !missing.includes("reachy");
+}
+
+function isCanonicalPrivacyAcknowledgementSubset(value: unknown): value is string[] {
+  if (!Array.isArray(value) ||
+    !value.every(item => typeof item === "string")) {
+    return false;
+  }
+  const selected = new Set(value);
+  const canonical = canonicalPrivacyAcknowledgements.filter(name => selected.has(name));
+  return canonical.length === value.length &&
+    canonical.every((name, index) => name === value[index]);
 }
 
 function isRecord(value: unknown): value is Record<string, unknown> {
   return typeof value === "object" && value !== null && !Array.isArray(value);
 }

diff --git a/apps/admin/src/api/privacy-evidence-validation.test.ts b/apps/admin/src/api/privacy-evidence-validation.test.ts
new file mode 100644
index 0000000..5d82346
--- /dev/null
+++ b/apps/admin/src/api/privacy-evidence-validation.test.ts
@@ -0,0 +1,439 @@
+import {describe, expect, it} from "vitest";
+
+import {
+  createAdminApiClient,
+  isCanonicalPrivacyEffectRegistry,
+  type LoopbackSessionView,
+} from "./owner-console-client";
+
+const initialNonce = "n".repeat(43);
+const responseNonce = "o".repeat(43);
+const canonicalEffectIds = [
+  "p1.conversation_capture",
+  "p2.tuntun_home_dispatch",
+  "p3.camera_outcomes",
+  "p4.room_media_display",
+  "p5.private_ai_desktop_robot",
+  "p6.remote_plugin",
+  "shared_display_projection",
+] as const;
+const canonicalAcknowledgements = [
+  "reachy",
+  "stt",
+  "llm",
+  "tts",
+  "outputs",
+  "graph",
+  "ephemeral",
+  "identity_buffers",
+  "admin_cache",
+] as const;
+
+type JsonRecord = Record<string, unknown>;
+
+function session(): LoopbackSessionView {
+  return {
+    absolute_expires_at: "2026-08-27T10:00:00Z",
+    access_mode: "loopback",
+    csrf_token: null,
+    idle_expires_at: "2026-08-27T09:30:00Z",
+    loopback_token: "t".repeat(43),
+    proof_nonce: initialNonce,
+  };
+}
+
+function canonicalJson(value: unknown): string {
+  if (value === null || typeof value === "boolean" || typeof value === "number" || typeof value === "string") {
+    return JSON.stringify(value);
+  }
+  if (Array.isArray(value)) return `[${value.map(canonicalJson).join(",")}]`;
+  if (typeof value === "object") {
+    const record = value as JsonRecord;
+    return `{${Object.keys(record).sort().map(key =>
+      `${JSON.stringify(key)}:${canonicalJson(record[key])}`).join(",")}}`;
+  }
+  throw new TypeError("test fixture must be JSON");
+}
+
+function clientReturning(value: unknown) {
+  return createAdminApiClient({
+    baseOrigin: "http://127.0.0.1:4173",
+    fetch: async () => new Response(canonicalJson(value), {
+      status: 200,
+      headers: {
+        "Cache-Control": "no-store",
+        "Content-Type": "application/json",
+        "DPoP-Nonce": responseNonce,
+      },
+    }),
+    initialSession: session(),
+    signProof: async () => "proof.signature",
+  });
+}
+
+function canonicalEffect(effect_id: string): JsonRecord {
+  return {
+    acknowledged_at: "2026-08-27T09:00:02.123456Z",
+    authority_revoked_at: "2026-08-27T09:00:00.123456Z",
+    controller: "privacy_controller",
+    deadline_at: "2026-08-27T09:00:05.123456Z",
+    effect_id,
+    physically_verified_at: "2026-08-27T09:00:03.123456Z",
+    privacy_generation: 42,
+    reason_code: "privacy_shield",
+    safe_message_id: `privacy.effect.${effect_id}`,
+    state: "physically_verified",
+    stop_requested_at: "2026-08-27T09:00:01.123456Z",
+  };
+}
+
+function canonicalEffects(): JsonRecord[] {
+  return canonicalEffectIds.map(canonicalEffect);
+}
+
+function canonicalActivePrivacy(): JsonRecord {
+  return {
+    edge_acknowledged: true,
+    local_authority_closed: true,
+    missing_acknowledgements: [],
+    privacy_effects: canonicalEffects(),
+    state: "active",
+    updated_at: "2026-08-27T09:00:04.123456Z",
+  };
+}
+
+function withFirstEffect(change: (effect: JsonRecord) => void): JsonRecord[] {
+  const effects = canonicalEffects();
+  change(effects[0]);
+  return effects;
+}
+
+async function expectReadRejected(value: unknown): Promise<void> {
+  await expect(clientReturning(value).read("privacy")).rejects.toThrow(
+    "privacy response is invalid",
+  );
+}
+
+describe("privacy effect evidence validation", () => {
+  it("rejects contradictory active evidence through read and activation", async () => {
+    const readValue = canonicalActivePrivacy();
+    readValue.edge_acknowledged = false;
+    await expectReadRejected(readValue);
+
+    const activationValue = canonicalActivePrivacy();
+    activationValue.local_authority_closed = false;
+    await expect(clientReturning(activationValue).activatePrivacyShield()).rejects.toThrow(
+      "privacy response is invalid",
+    );
+  });
+
+  it("requires exact transition presence for positive states", () => {
+    const states = [
+      ["authority_revoked", 0],
+      ["stop_requested", 1],
+      ["acknowledged", 3],
+      ["physically_verified", 7],
+    ] as const;
+    const names = ["stop_requested_at", "acknowledged_at", "physically_verified_at"] as const;
+    const times = [
+      "2026-08-27T09:00:01Z",
+      "2026-08-27T09:00:02Z",
+      "2026-08-27T09:00:03Z",
+    ];
+
+    for (const [state, requiredMask] of states) {
+      for (let mask = 0; mask < 8; mask += 1) {
+        const effects = withFirstEffect(effect => {
+          effect.state = state;
+          names.forEach((name, index) => {
+            effect[name] = (mask & (1 << index)) === 0 ? null : times[index];
+          });
+        });
+        expect(isCanonicalPrivacyEffectRegistry(effects), `${state} mask ${mask}`).toBe(
+          mask === requiredMask,
+        );
+      }
+    }
+  });
+
+  it("allows every chronological observed subset for unverified effects", () => {
+    const names = ["stop_requested_at", "acknowledged_at", "physically_verified_at"] as const;
+    const times = [
+      "2026-08-27T09:00:01Z",
+      "2026-08-27T09:00:02Z",
+      "2026-08-27T09:00:03Z",
+    ];
+    for (let mask = 0; mask < 8; mask += 1) {
+      const effects = withFirstEffect(effect => {
+        effect.state = "unverified";
+        names.forEach((name, index) => {
+          effect[name] = (mask & (1 << index)) === 0 ? null : times[index];
+        });
+      });
+      expect(isCanonicalPrivacyEffectRegistry(effects), `unverified mask ${mask}`).toBe(true);
+    }
+  });
+
+  it("accepts ordered, equal, and offset-equivalent instants", () => {
+    const ordered = canonicalEffects();
+    expect(isCanonicalPrivacyEffectRegistry(ordered)).toBe(true);
+
+    const equal = withFirstEffect(effect => {
+      effect.authority_revoked_at = "2026-08-27T09:00:00.123456+02:00";
+      effect.stop_requested_at = "2026-08-27T07:00:00.123456Z";
+      effect.acknowledged_at = "2026-08-27T07:00:00.123456+00:00";
+      effect.physically_verified_at = "2026-08-27T08:00:00.123456+01:00";
+      effect.deadline_at = "2026-08-27T07:00:00.123456Z";
+    });
+    expect(isCanonicalPrivacyEffectRegistry(equal)).toBe(true);
+
+    const fallBackOrdered = withFirstEffect(effect => {
+      effect.authority_revoked_at = "2026-11-01T01:45:00-04:00";
+      effect.stop_requested_at = "2026-11-01T01:30:00-05:00";
+      effect.acknowledged_at = "2026-11-01T06:31:00Z";
+      effect.physically_verified_at = "2026-11-01T06:32:00Z";
+      effect.deadline_at = "2026-11-01T06:00:00Z";
+    });
+    expect(isCanonicalPrivacyEffectRegistry(fallBackOrdered)).toBe(true);
+
+    const lateAcknowledgement = withFirstEffect(effect => {
+      effect.deadline_at = "2026-08-27T09:00:01.500000Z";
+    });
+    expect(isCanonicalPrivacyEffectRegistry(lateAcknowledgement)).toBe(true);
+  });
+
+  it("rejects reversed transitions, microsecond reversals, and early deadlines", () => {
+    const invalid = [
+      withFirstEffect(effect => { effect.acknowledged_at = "2026-08-27T09:00:00Z"; }),
+      withFirstEffect(effect => {
+        effect.authority_revoked_at = "2026-08-27T09:00:00.123457Z";
+        effect.stop_requested_at = "2026-08-27T09:00:00.123456Z";
+      }),
+      withFirstEffect(effect => { effect.deadline_at = "2026-08-27T08:59:59.999999Z"; }),
+      withFirstEffect(effect => {
+        effect.authority_revoked_at = "2026-11-01T01:30:00-05:00";
+        effect.stop_requested_at = "2026-11-01T01:45:00-04:00";
+        effect.acknowledged_at = "2026-11-01T06:31:00Z";
+        effect.physically_verified_at = "2026-11-01T06:32:00Z";
+        effect.deadline_at = "2026-11-01T06:33:00Z";
+      }),
+    ];
+    for (const effects of invalid) expect(isCanonicalPrivacyEffectRegistry(effects)).toBe(false);
+  });
+
+  it("rejects malformed, impossible, and naive effect timestamps", () => {
+    const invalidTimes = [
+      "2026-08-27T09:00:00",
+      "2026-02-30T09:00:00Z",
+      "2026-08-27 09:00:00Z",
+      "not-a-time",
+    ];
+    for (const timestamp of invalidTimes) {
+      for (const field of [
+        "authority_revoked_at",
+        "stop_requested_at",
+        "acknowledged_at",
+        "physically_verified_at",
+        "deadline_at",
+      ]) {
+        expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
+          effect[field] = timestamp;
+        })), `${field}: ${timestamp}`).toBe(false);
+      }
+    }
+  });
+
+  it("enforces generation, exact keys, and actual string enums", () => {
+    expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
+      effect.privacy_generation = 0;
+    }))).toBe(true);
+    expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
+      effect.privacy_generation = 9_007_199_254_740_991;
+    }))).toBe(true);
+
+    for (const generation of [-1, 9_007_199_254_740_992, 1.5, "42"]) {
+      expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
+        effect.privacy_generation = generation;
+      }))).toBe(false);
+    }
+
+    expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
+      effect.extra = true;
+    }))).toBe(false);
+    expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
+      delete effect.reason_code;
+    }))).toBe(false);
+    expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
+      effect.effect_id = {toString: () => canonicalEffectIds[0]};
+    }))).toBe(false);
+    expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
+      effect.state = {toString: () => "physically_verified"};
+    }))).toBe(false);
+  });
+
+  it("requires the exact ordered seven-effect registry", () => {
+    const reversed = canonicalEffects().reverse();
+    const duplicate = canonicalEffects();
+    duplicate[1].effect_id = canonicalEffectIds[0];
+    const unknown = canonicalEffects();
+    unknown[0].effect_id = "unknown.effect";
+    expect(isCanonicalPrivacyEffectRegistry(reversed)).toBe(false);
+    expect(isCanonicalPrivacyEffectRegistry(duplicate)).toBe(false);
+    expect(isCanonicalPrivacyEffectRegistry(unknown)).toBe(false);
+    expect(isCanonicalPrivacyEffectRegistry(canonicalEffects().slice(0, 6))).toBe(false);
+    expect(isCanonicalPrivacyEffectRegistry([...canonicalEffects(), canonicalEffect("extra")])).toBe(false);
+    expect(isCanonicalPrivacyEffectRegistry(Array(7))).toBe(false);
+
+    const missingIndex = canonicalEffects();
+    delete missingIndex[3];
+    expect(isCanonicalPrivacyEffectRegistry(missingIndex)).toBe(false);
+
+    const inheritedIndex = canonicalEffects();
+    const inheritedEffect = inheritedIndex[3];
+    delete inheritedIndex[3];
+    const inheritedPrototype = Object.create(Array.prototype) as JsonRecord;
+    inheritedPrototype[3] = inheritedEffect;
+    Object.setPrototypeOf(inheritedIndex, inheritedPrototype);
+    expect(isCanonicalPrivacyEffectRegistry(inheritedIndex)).toBe(false);
+  });
+
+  it("enforces Unicode-safe bounded display text", () => {
+    const valid = ["x", "ok internal space", "😀".repeat(256)];
+    for (const text of valid) {
+      for (const field of ["controller", "reason_code", "safe_message_id"]) {
+        expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
+          effect[field] = text;
+        })), `${field}: valid text`).toBe(true);
+      }
+    }
+
+    const invalid = [
+      "",
+      " leading",
+      "trailing ",
+      "line\nfeed",
+      "tab\ttext",
+      "non\u00a0breaking",
+      "zero\u200bwidth",
+      "x".repeat(257),
+    ];
+    for (const text of invalid) {
+      for (const field of ["controller", "reason_code", "safe_message_id"]) {
+        expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
+          effect[field] = text;
+        })), `${field}: ${JSON.stringify(text)}`).toBe(false);
+      }
+    }
+  });
+});
+
+describe("privacy view state and acknowledgement validation", () => {
+  it("accepts each truthful shield state, including both degraded Reachy cases", async () => {
+    const inactive = canonicalActivePrivacy();
+    Object.assign(inactive, {
+      edge_acknowledged: false,
+      local_authority_closed: false,
+      privacy_effects: [],
+      state: "inactive",
+    });
+    const failed = structuredClone(inactive);
+    failed.state = "failed_local_authority";
+
+    const missingReachy = canonicalActivePrivacy();
+    Object.assign(missingReachy, {
+      edge_acknowledged: false,
+      missing_acknowledgements: ["reachy"],
+      state: "degraded_local_blocked",
+    });
+    const reachyPresent = canonicalActivePrivacy();
+    Object.assign(reachyPresent, {
+      missing_acknowledgements: ["stt", "outputs"],
+      state: "degraded_local_blocked",
+    });
+
+    for (const value of [inactive, failed, canonicalActivePrivacy(), missingReachy, reachyPresent]) {
+      await expect(clientReturning(value).read("privacy")).resolves.toEqual(value);
+    }
+  });
+
+  it("requires the canonical unique ordered acknowledgement subset", async () => {
+    const valid = canonicalActivePrivacy();
+    Object.assign(valid, {
+      edge_acknowledged: false,
+      missing_acknowledgements: [...canonicalAcknowledgements],
+      state: "degraded_local_blocked",
+    });
+    await expect(clientReturning(valid).read("privacy")).resolves.toEqual(valid);
+
+    for (const missing of [
+      ["unknown"],
+      ["stt", "stt"],
+      ["llm", "stt"],
+      ["admin_cache", "reachy"],
+    ]) {
+      const value = canonicalActivePrivacy();
+      Object.assign(value, {
+        edge_acknowledged: !missing.includes("reachy"),
+        missing_acknowledgements: missing,
+        state: "degraded_local_blocked",
+      });
+      await expectReadRejected(value);
+    }
+  });
+
+  it("rejects every shield-state flag and evidence contradiction", async () => {
+    const invalid: JsonRecord[] = [];
+    for (const state of ["inactive", "failed_local_authority"]) {
+      for (const change of [
+        {local_authority_closed: true},
+        {edge_acknowledged: true},
+        {missing_acknowledgements: ["stt"]},
+        {privacy_effects: canonicalEffects()},
+      ]) {
+        invalid.push({
+          ...canonicalActivePrivacy(),
+          edge_acknowledged: false,
+          local_authority_closed: false,
+          missing_acknowledgements: [],
+          privacy_effects: [],
+          state,
+          ...change,
+        });
+      }
+    }
+    invalid.push(
+      {...canonicalActivePrivacy(), local_authority_closed: false},
+      {...canonicalActivePrivacy(), edge_acknowledged: false},
+      {...canonicalActivePrivacy(), missing_acknowledgements: ["stt"]},
+      {...canonicalActivePrivacy(), privacy_effects: []},
+      {...canonicalActivePrivacy(), state: "degraded_local_blocked"},
+      {...canonicalActivePrivacy(), state: "degraded_local_blocked", missing_acknowledgements: ["reachy"]},
+      {...canonicalActivePrivacy(), state: "degraded_local_blocked", edge_acknowledged: false,
+        missing_acknowledgements: ["stt"]},
+    );
+
+    for (const value of invalid) await expectReadRejected(value);
+  });
+
+  it("validates updated_at without imposing effect chronology", async () => {
+    const oldUpdate = canonicalActivePrivacy();
+    oldUpdate.updated_at = "2020-01-01T00:00:00.000001-05:00";
+    await expect(clientReturning(oldUpdate).read("privacy")).resolves.toEqual(oldUpdate);
+
+    for (const updated_at of [
+      "2026-08-27T09:00:04",
+      "2026-02-30T09:00:04Z",
+      "not-a-time",
+    ]) {
+      await expectReadRejected({...canonicalActivePrivacy(), updated_at});
+    }
+  });
+
+  it("preserves exact PrivacyView object keys and state strings", async () => {
+    await expectReadRejected({...canonicalActivePrivacy(), extra: true});
+    const missing = canonicalActivePrivacy();
+    delete missing.updated_at;
+    await expectReadRejected(missing);
+    await expectReadRejected({...canonicalActivePrivacy(), state: 1});
+  });
+});
