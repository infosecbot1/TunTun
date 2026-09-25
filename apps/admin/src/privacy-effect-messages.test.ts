import {describe, expect, it} from "vitest";

import type {PrivacyView} from "./api/owner-console-client";
import {privacyEffectMessageKey} from "./privacy-effect-messages";

type Effect = PrivacyView["privacy_effects"][number];

function effect(
  effect_id: Effect["effect_id"],
  reason_code: string,
  safe_message_id = reason_code,
): Effect {
  return {
    acknowledged_at: null,
    authority_revoked_at: "2026-09-21T09:00:00Z",
    controller: "core",
    deadline_at: null,
    effect_id,
    physically_verified_at: null,
    privacy_generation: 42,
    reason_code,
    safe_message_id,
    state: "unverified",
    stop_requested_at: null,
  };
}

describe("privacyEffectMessageKey", () => {
  it.each([
    ["p1.conversation_capture", "privacy_initial_closed_acknowledged", "privacyEffect.initialClosedAcknowledged"],
    ["p1.conversation_capture", "privacy_initial_closed_ack_incomplete", "privacyEffect.initialClosedIncomplete"],
    ["p1.conversation_capture", "privacy_activation_close_acknowledged", "privacyEffect.activationCloseAcknowledged"],
    ["p1.conversation_capture", "privacy_activation_close_ack_incomplete", "privacyEffect.activationCloseIncomplete"],
    ["p2.tuntun_home_dispatch", "privacy_home_dispatch_not_installed", "privacyEffect.homeDispatchNotInstalled"],
    ["p3.camera_outcomes", "privacy_camera_outcomes_not_installed", "privacyEffect.cameraOutcomesNotInstalled"],
    ["p4.room_media_display", "privacy_room_media_not_installed", "privacyEffect.roomMediaNotInstalled"],
    ["p5.private_ai_desktop_robot", "privacy_private_ai_desktop_robot_not_installed", "privacyEffect.privateAiDesktopRobotNotInstalled"],
    ["p6.remote_plugin", "privacy_remote_plugin_not_installed", "privacyEffect.remotePluginNotInstalled"],
    ["shared_display_projection", "privacy_shared_display_not_installed", "privacyEffect.sharedDisplayNotInstalled"],
  ] as const)("maps the bounded %s / %s triple", (effectId, code, expected) => {
    expect(privacyEffectMessageKey(effect(effectId, code))).toBe(expected);
  });

  it.each([
    effect("p1.conversation_capture", "unknown_server_code"),
    effect(
      "p1.conversation_capture",
      "privacy_initial_closed_acknowledged",
      "privacy_activation_close_acknowledged",
    ),
    effect("p2.tuntun_home_dispatch", "privacy_camera_outcomes_not_installed"),
  ])("maps unknown or mismatched server strings to the neutral fallback", (value) => {
    expect(privacyEffectMessageKey(value)).toBe("privacyEffect.detailsUnavailable");
  });
});
