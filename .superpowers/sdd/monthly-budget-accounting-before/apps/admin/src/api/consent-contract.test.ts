import {describe, expect, it} from "vitest";

import {requireConsentListView} from "./consent-contract";

const profileId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588f";
const decisionAt = "2026-09-21T03:04:05.123456+08:00";
const laterAt = "2026-09-22T03:04:05.123456+08:00";

function consent(overrides: Record<string, unknown> = {}) {
  return {
    display_text: "Face recognition: Consent is current.",
    expires_at: laterAt,
    granted_at: decisionAt,
    purpose: "face",
    state: "granted",
    updated_at: decisionAt,
    ...overrides,
  };
}

function list(overrides: Record<string, unknown> = {}) {
  return {consents: [consent()], profile_id: profileId, ...overrides};
}

describe("requireConsentListView", () => {
  it.each([
    consent({
      display_text: "Face recognition: No consent decision is recorded.",
      expires_at: null,
      granted_at: null,
      state: "missing",
      updated_at: null,
    }),
    consent({
      display_text: "Face recognition: Consent was revoked.",
      expires_at: null,
      granted_at: null,
      state: "revoked",
    }),
    consent(),
    consent({
      display_text: "Face recognition: Consent has expired.",
      state: "expired",
    }),
    consent({
      display_text: "Face recognition: Consent is not yet valid.",
      state: "not_yet_valid",
    }),
    consent({
      display_text: "Face recognition: Guardian authority has changed.",
      expires_at: null,
      granted_at: null,
      state: "authority_changed",
    }),
    consent({
      display_text: "Face recognition: Guardian authority has changed.",
      state: "authority_changed",
    }),
  ])("accepts a valid closed state/date projection %#", entry => {
    expect(requireConsentListView(list({consents: [entry]}), profileId)).toEqual(
      list({consents: [entry]}),
    );
  });

  it("accepts one through eight unique purposes including the child trial", () => {
    const purposes = [
      "face",
      "voice",
      "personalization",
      "cloud_stt",
      "cloud_reasoning",
      "cloud_tts",
      "child_durable_memory_v1",
      "private_beta_child_trial",
    ];

    for (let count = 1; count <= purposes.length; count += 1) {
      const entries = purposes.slice(0, count).map(purpose =>
        consent({
          display_text: `${purpose}: No consent decision is recorded.`,
          expires_at: null,
          granted_at: null,
          purpose,
          state: "missing",
          updated_at: null,
        }),
      );
      expect(requireConsentListView(list({consents: entries}), profileId).consents)
        .toHaveLength(count);
    }
  });

  it.each([
    null,
    [],
    {},
    {consents: [], profile_id: profileId, extra: true},
    {profile_id: profileId},
    {consents: null, profile_id: profileId},
    {consents: [null], profile_id: profileId},
    {consents: [consent({extra: true})], profile_id: profileId},
    {consents: [{...consent(), display_text: undefined}], profile_id: profileId},
  ])("rejects malformed or non-exact structures %#", value => {
    expect(() => requireConsentListView(value, profileId)).toThrow(
      "consent response is invalid",
    );
  });

  it("rejects wrong or noncanonical profile bindings", () => {
    const otherProfileId = "018f6d41-7b0d-7bb7-8c2a-64e7cbf25880";
    expect(() => requireConsentListView(list(), otherProfileId)).toThrow();
    expect(() =>
      requireConsentListView(
        list({profile_id: profileId.toUpperCase()}),
        profileId,
      ),
    ).toThrow();
    expect(() => requireConsentListView(list(), profileId.toUpperCase())).toThrow();
  });

  it.each([
    consent({purpose: "unknown"}),
    consent({state: "unknown"}),
    consent({updated_at: null}),
    consent({updated_at: "2026-09-21T03:04:06+08:00"}),
    consent({expires_at: decisionAt}),
    consent({expires_at: "2026-09-20T03:04:05+08:00"}),
    consent({expires_at: null, state: "expired"}),
    consent({granted_at: null}),
    consent({granted_at: "2026-09-21T03:04:05"}),
    consent({updated_at: "2026-02-30T03:04:05Z"}),
    consent({
      expires_at: null,
      granted_at: null,
      state: "missing",
      updated_at: decisionAt,
    }),
    consent({
      expires_at: null,
      granted_at: decisionAt,
      state: "revoked",
    }),
    consent({
      expires_at: laterAt,
      granted_at: null,
      state: "authority_changed",
    }),
    consent({
      expires_at: null,
      granted_at: null,
      state: "authority_changed",
      updated_at: null,
    }),
  ])("rejects unknown or incoherent entry %#", entry => {
    expect(() => requireConsentListView(list({consents: [entry]}), profileId)).toThrow();
  });

  it("rejects duplicate purposes and more than eight entries", () => {
    const allPurposes = [
      "face",
      "voice",
      "personalization",
      "cloud_stt",
      "cloud_reasoning",
      "cloud_tts",
      "web_search",
      "child_durable_memory_v1",
      "private_beta_child_trial",
    ];
    expect(() =>
      requireConsentListView(list({consents: [consent(), consent()]}), profileId),
    ).toThrow();
    expect(() =>
      requireConsentListView(
        list({
          consents: allPurposes.map(purpose => consent({purpose})),
        }),
        profileId,
      ),
    ).toThrow();
  });

  it.each(["", "x".repeat(257), "line\nfeed", "delete\u007f", "bad\ud800"])(
    "rejects unsafe or oversized display copy %#",
    displayText => {
      expect(() =>
        requireConsentListView(
          list({consents: [consent({display_text: displayText})]}),
          profileId,
        ),
      ).toThrow();
    },
  );

  it("rejects non-plain outer and nested objects", () => {
    const outer = list();
    Object.setPrototypeOf(outer, {custom: true});
    expect(() => requireConsentListView(outer, profileId)).toThrow();

    const entry = consent();
    Object.setPrototypeOf(entry, {custom: true});
    expect(() =>
      requireConsentListView(list({consents: [entry]}), profileId),
    ).toThrow();
  });
});
