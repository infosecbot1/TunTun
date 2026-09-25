import {describe, expect, it} from "vitest";

import {
  createAdminApiClient,
  isCanonicalPrivacyEffectRegistry,
  type LoopbackSessionView,
} from "./owner-console-client";

const initialNonce = "n".repeat(43);
const responseNonce = "o".repeat(43);
const canonicalEffectIds = [
  "p1.conversation_capture",
  "p2.tuntun_home_dispatch",
  "p3.camera_outcomes",
  "p4.room_media_display",
  "p5.private_ai_desktop_robot",
  "p6.remote_plugin",
  "shared_display_projection",
] as const;
const canonicalAcknowledgements = [
  "reachy",
  "stt",
  "llm",
  "tts",
  "outputs",
  "graph",
  "ephemeral",
  "identity_buffers",
  "admin_cache",
] as const;

type JsonRecord = Record<string, unknown>;

function session(): LoopbackSessionView {
  return {
    absolute_expires_at: "2026-08-27T10:00:00Z",
    access_mode: "loopback",
    csrf_token: null,
    idle_expires_at: "2026-08-27T09:30:00Z",
    loopback_token: "t".repeat(43),
    proof_nonce: initialNonce,
  };
}

function canonicalJson(value: unknown): string {
  if (value === null || typeof value === "boolean" || typeof value === "number" || typeof value === "string") {
    return JSON.stringify(value);
  }
  if (Array.isArray(value)) return `[${value.map(canonicalJson).join(",")}]`;
  if (typeof value === "object") {
    const record = value as JsonRecord;
    return `{${Object.keys(record).sort().map(key =>
      `${JSON.stringify(key)}:${canonicalJson(record[key])}`).join(",")}}`;
  }
  throw new TypeError("test fixture must be JSON");
}

function clientReturning(value: unknown) {
  return createAdminApiClient({
    baseOrigin: "http://127.0.0.1:4173",
    fetch: async () => new Response(canonicalJson(value), {
      status: 200,
      headers: {
        "Cache-Control": "no-store",
        "Content-Type": "application/json",
        "DPoP-Nonce": responseNonce,
      },
    }),
    initialSession: session(),
    signProof: async () => "proof.signature",
  });
}

function canonicalEffect(effect_id: string): JsonRecord {
  return {
    acknowledged_at: "2026-08-27T09:00:02.123456Z",
    authority_revoked_at: "2026-08-27T09:00:00.123456Z",
    controller: "privacy_controller",
    deadline_at: "2026-08-27T09:00:05.123456Z",
    effect_id,
    physically_verified_at: "2026-08-27T09:00:03.123456Z",
    privacy_generation: 42,
    reason_code: "privacy_shield",
    safe_message_id: `privacy.effect.${effect_id}`,
    state: "physically_verified",
    stop_requested_at: "2026-08-27T09:00:01.123456Z",
  };
}

function canonicalEffects(): JsonRecord[] {
  return canonicalEffectIds.map(canonicalEffect);
}

function canonicalActivePrivacy(): JsonRecord {
  return {
    edge_acknowledged: true,
    local_authority_closed: true,
    missing_acknowledgements: [],
    privacy_effects: canonicalEffects(),
    state: "active",
    updated_at: "2026-08-27T09:00:04.123456Z",
  };
}

function withFirstEffect(change: (effect: JsonRecord) => void): JsonRecord[] {
  const effects = canonicalEffects();
  change(effects[0]);
  return effects;
}

async function expectReadRejected(value: unknown): Promise<void> {
  await expect(clientReturning(value).read("privacy")).rejects.toThrow(
    "privacy response is invalid",
  );
}

describe("privacy effect evidence validation", () => {
  it("rejects contradictory active evidence through read and activation", async () => {
    const readValue = canonicalActivePrivacy();
    readValue.edge_acknowledged = false;
    await expectReadRejected(readValue);

    const activationValue = canonicalActivePrivacy();
    activationValue.local_authority_closed = false;
    await expect(clientReturning(activationValue).activatePrivacyShield()).rejects.toThrow(
      "privacy response is invalid",
    );
  });

  it("requires exact transition presence for positive states", () => {
    const states = [
      ["authority_revoked", 0],
      ["stop_requested", 1],
      ["acknowledged", 3],
      ["physically_verified", 7],
    ] as const;
    const names = ["stop_requested_at", "acknowledged_at", "physically_verified_at"] as const;
    const times = [
      "2026-08-27T09:00:01Z",
      "2026-08-27T09:00:02Z",
      "2026-08-27T09:00:03Z",
    ];

    for (const [state, requiredMask] of states) {
      for (let mask = 0; mask < 8; mask += 1) {
        const effects = withFirstEffect(effect => {
          effect.state = state;
          names.forEach((name, index) => {
            effect[name] = (mask & (1 << index)) === 0 ? null : times[index];
          });
        });
        expect(isCanonicalPrivacyEffectRegistry(effects), `${state} mask ${mask}`).toBe(
          mask === requiredMask,
        );
      }
    }
  });

  it("allows every chronological observed subset for unverified effects", () => {
    const names = ["stop_requested_at", "acknowledged_at", "physically_verified_at"] as const;
    const times = [
      "2026-08-27T09:00:01Z",
      "2026-08-27T09:00:02Z",
      "2026-08-27T09:00:03Z",
    ];
    for (let mask = 0; mask < 8; mask += 1) {
      const effects = withFirstEffect(effect => {
        effect.state = "unverified";
        names.forEach((name, index) => {
          effect[name] = (mask & (1 << index)) === 0 ? null : times[index];
        });
      });
      expect(isCanonicalPrivacyEffectRegistry(effects), `unverified mask ${mask}`).toBe(true);
    }
  });

  it("accepts ordered, equal, and offset-equivalent instants", () => {
    const ordered = canonicalEffects();
    expect(isCanonicalPrivacyEffectRegistry(ordered)).toBe(true);

    const equal = withFirstEffect(effect => {
      effect.authority_revoked_at = "2026-08-27T09:00:00.123456+02:00";
      effect.stop_requested_at = "2026-08-27T07:00:00.123456Z";
      effect.acknowledged_at = "2026-08-27T07:00:00.123456+00:00";
      effect.physically_verified_at = "2026-08-27T08:00:00.123456+01:00";
      effect.deadline_at = "2026-08-27T07:00:00.123456Z";
    });
    expect(isCanonicalPrivacyEffectRegistry(equal)).toBe(true);

    const fallBackOrdered = withFirstEffect(effect => {
      effect.authority_revoked_at = "2026-11-01T01:45:00-04:00";
      effect.stop_requested_at = "2026-11-01T01:30:00-05:00";
      effect.acknowledged_at = "2026-11-01T06:31:00Z";
      effect.physically_verified_at = "2026-11-01T06:32:00Z";
      effect.deadline_at = "2026-11-01T06:00:00Z";
    });
    expect(isCanonicalPrivacyEffectRegistry(fallBackOrdered)).toBe(true);

    const lateAcknowledgement = withFirstEffect(effect => {
      effect.deadline_at = "2026-08-27T09:00:01.500000Z";
    });
    expect(isCanonicalPrivacyEffectRegistry(lateAcknowledgement)).toBe(true);
  });

  it("rejects reversed transitions, microsecond reversals, and early deadlines", () => {
    const invalid = [
      withFirstEffect(effect => { effect.acknowledged_at = "2026-08-27T09:00:00Z"; }),
      withFirstEffect(effect => {
        effect.authority_revoked_at = "2026-08-27T09:00:00.123457Z";
        effect.stop_requested_at = "2026-08-27T09:00:00.123456Z";
      }),
      withFirstEffect(effect => { effect.deadline_at = "2026-08-27T08:59:59.999999Z"; }),
      withFirstEffect(effect => {
        effect.authority_revoked_at = "2026-11-01T01:30:00-05:00";
        effect.stop_requested_at = "2026-11-01T01:45:00-04:00";
        effect.acknowledged_at = "2026-11-01T06:31:00Z";
        effect.physically_verified_at = "2026-11-01T06:32:00Z";
        effect.deadline_at = "2026-11-01T06:33:00Z";
      }),
    ];
    for (const effects of invalid) expect(isCanonicalPrivacyEffectRegistry(effects)).toBe(false);
  });

  it("rejects malformed, impossible, and naive effect timestamps", () => {
    const invalidTimes = [
      "2026-08-27T09:00:00",
      "2026-02-30T09:00:00Z",
      "2026-08-27 09:00:00Z",
      "not-a-time",
    ];
    for (const timestamp of invalidTimes) {
      for (const field of [
        "authority_revoked_at",
        "stop_requested_at",
        "acknowledged_at",
        "physically_verified_at",
        "deadline_at",
      ]) {
        expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
          effect[field] = timestamp;
        })), `${field}: ${timestamp}`).toBe(false);
      }
    }
  });

  it("enforces generation, exact keys, and actual string enums", () => {
    expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
      effect.privacy_generation = 0;
    }))).toBe(true);
    expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
      effect.privacy_generation = 9_007_199_254_740_991;
    }))).toBe(true);

    for (const generation of [-1, 9_007_199_254_740_992, 1.5, "42"]) {
      expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
        effect.privacy_generation = generation;
      }))).toBe(false);
    }

    expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
      effect.extra = true;
    }))).toBe(false);
    expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
      delete effect.reason_code;
    }))).toBe(false);
    expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
      effect.effect_id = {toString: () => canonicalEffectIds[0]};
    }))).toBe(false);
    expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
      effect.state = {toString: () => "physically_verified"};
    }))).toBe(false);
  });

  it("requires the exact ordered seven-effect registry", () => {
    const reversed = canonicalEffects().reverse();
    const duplicate = canonicalEffects();
    duplicate[1].effect_id = canonicalEffectIds[0];
    const unknown = canonicalEffects();
    unknown[0].effect_id = "unknown.effect";
    expect(isCanonicalPrivacyEffectRegistry(reversed)).toBe(false);
    expect(isCanonicalPrivacyEffectRegistry(duplicate)).toBe(false);
    expect(isCanonicalPrivacyEffectRegistry(unknown)).toBe(false);
    expect(isCanonicalPrivacyEffectRegistry(canonicalEffects().slice(0, 6))).toBe(false);
    expect(isCanonicalPrivacyEffectRegistry([...canonicalEffects(), canonicalEffect("extra")])).toBe(false);
    expect(isCanonicalPrivacyEffectRegistry(Array(7))).toBe(false);

    const missingIndex = canonicalEffects();
    delete missingIndex[3];
    expect(isCanonicalPrivacyEffectRegistry(missingIndex)).toBe(false);

    const inheritedIndex = canonicalEffects();
    const inheritedEffect = inheritedIndex[3];
    delete inheritedIndex[3];
    const inheritedPrototype = Object.create(Array.prototype) as JsonRecord;
    inheritedPrototype[3] = inheritedEffect;
    Object.setPrototypeOf(inheritedIndex, inheritedPrototype);
    expect(isCanonicalPrivacyEffectRegistry(inheritedIndex)).toBe(false);
  });

  it("enforces Unicode-safe bounded display text", () => {
    const valid = ["x", "ok internal space", "😀".repeat(256)];
    for (const text of valid) {
      for (const field of ["controller", "reason_code", "safe_message_id"]) {
        expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
          effect[field] = text;
        })), `${field}: valid text`).toBe(true);
      }
    }

    const invalid = [
      "",
      " leading",
      "trailing ",
      "line\nfeed",
      "tab\ttext",
      "non\u00a0breaking",
      "zero\u200bwidth",
      "x".repeat(257),
    ];
    for (const text of invalid) {
      for (const field of ["controller", "reason_code", "safe_message_id"]) {
        expect(isCanonicalPrivacyEffectRegistry(withFirstEffect(effect => {
          effect[field] = text;
        })), `${field}: ${JSON.stringify(text)}`).toBe(false);
      }
    }
  });
});

describe("privacy view state and acknowledgement validation", () => {
  it("accepts each truthful shield state, including both degraded Reachy cases", async () => {
    const inactive = canonicalActivePrivacy();
    Object.assign(inactive, {
      edge_acknowledged: false,
      local_authority_closed: false,
      privacy_effects: [],
      state: "inactive",
    });
    const failed = structuredClone(inactive);
    failed.state = "failed_local_authority";

    const missingReachy = canonicalActivePrivacy();
    Object.assign(missingReachy, {
      edge_acknowledged: false,
      missing_acknowledgements: ["reachy"],
      state: "degraded_local_blocked",
    });
    const reachyPresent = canonicalActivePrivacy();
    Object.assign(reachyPresent, {
      missing_acknowledgements: ["stt", "outputs"],
      state: "degraded_local_blocked",
    });

    for (const value of [inactive, failed, canonicalActivePrivacy(), missingReachy, reachyPresent]) {
      await expect(clientReturning(value).read("privacy")).resolves.toEqual(value);
    }
  });

  it("requires the canonical unique ordered acknowledgement subset", async () => {
    const valid = canonicalActivePrivacy();
    Object.assign(valid, {
      edge_acknowledged: false,
      missing_acknowledgements: [...canonicalAcknowledgements],
      state: "degraded_local_blocked",
    });
    await expect(clientReturning(valid).read("privacy")).resolves.toEqual(valid);

    for (const missing of [
      ["unknown"],
      ["stt", "stt"],
      ["llm", "stt"],
      ["admin_cache", "reachy"],
    ]) {
      const value = canonicalActivePrivacy();
      Object.assign(value, {
        edge_acknowledged: !missing.includes("reachy"),
        missing_acknowledgements: missing,
        state: "degraded_local_blocked",
      });
      await expectReadRejected(value);
    }
  });

  it("rejects every shield-state flag and evidence contradiction", async () => {
    const invalid: JsonRecord[] = [];
    for (const state of ["inactive", "failed_local_authority"]) {
      for (const change of [
        {local_authority_closed: true},
        {edge_acknowledged: true},
        {missing_acknowledgements: ["stt"]},
        {privacy_effects: canonicalEffects()},
      ]) {
        invalid.push({
          ...canonicalActivePrivacy(),
          edge_acknowledged: false,
          local_authority_closed: false,
          missing_acknowledgements: [],
          privacy_effects: [],
          state,
          ...change,
        });
      }
    }
    invalid.push(
      {...canonicalActivePrivacy(), local_authority_closed: false},
      {...canonicalActivePrivacy(), edge_acknowledged: false},
      {...canonicalActivePrivacy(), missing_acknowledgements: ["stt"]},
      {...canonicalActivePrivacy(), privacy_effects: []},
      {...canonicalActivePrivacy(), state: "degraded_local_blocked"},
      {...canonicalActivePrivacy(), state: "degraded_local_blocked", missing_acknowledgements: ["reachy"]},
      {...canonicalActivePrivacy(), state: "degraded_local_blocked", edge_acknowledged: false,
        missing_acknowledgements: ["stt"]},
    );

    for (const value of invalid) await expectReadRejected(value);
  });

  it("validates updated_at without imposing effect chronology", async () => {
    const oldUpdate = canonicalActivePrivacy();
    oldUpdate.updated_at = "2020-01-01T00:00:00.000001-05:00";
    await expect(clientReturning(oldUpdate).read("privacy")).resolves.toEqual(oldUpdate);

    for (const updated_at of [
      "2026-08-27T09:00:04",
      "2026-02-30T09:00:04Z",
      "not-a-time",
    ]) {
      await expectReadRejected({...canonicalActivePrivacy(), updated_at});
    }
  });

  it("preserves exact PrivacyView object keys and state strings", async () => {
    await expectReadRejected({...canonicalActivePrivacy(), extra: true});
    const missing = canonicalActivePrivacy();
    delete missing.updated_at;
    await expectReadRejected(missing);
    await expectReadRejected({...canonicalActivePrivacy(), state: 1});
  });
});
