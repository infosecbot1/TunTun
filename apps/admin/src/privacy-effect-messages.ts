import type {PrivacyView} from "./api/owner-console-client";
import type {MessageKey} from "./i18n";

const privacyMessages = [
  {effectId: "p1.conversation_capture", code: "privacy_initial_closed_acknowledged", key: "privacyEffect.initialClosedAcknowledged"},
  {effectId: "p1.conversation_capture", code: "privacy_initial_closed_ack_incomplete", key: "privacyEffect.initialClosedIncomplete"},
  {effectId: "p1.conversation_capture", code: "privacy_activation_close_acknowledged", key: "privacyEffect.activationCloseAcknowledged"},
  {effectId: "p1.conversation_capture", code: "privacy_activation_close_ack_incomplete", key: "privacyEffect.activationCloseIncomplete"},
  {effectId: "p2.tuntun_home_dispatch", code: "privacy_home_dispatch_not_installed", key: "privacyEffect.homeDispatchNotInstalled"},
  {effectId: "p3.camera_outcomes", code: "privacy_camera_outcomes_not_installed", key: "privacyEffect.cameraOutcomesNotInstalled"},
  {effectId: "p4.room_media_display", code: "privacy_room_media_not_installed", key: "privacyEffect.roomMediaNotInstalled"},
  {effectId: "p5.private_ai_desktop_robot", code: "privacy_private_ai_desktop_robot_not_installed", key: "privacyEffect.privateAiDesktopRobotNotInstalled"},
  {effectId: "p6.remote_plugin", code: "privacy_remote_plugin_not_installed", key: "privacyEffect.remotePluginNotInstalled"},
  {effectId: "shared_display_projection", code: "privacy_shared_display_not_installed", key: "privacyEffect.sharedDisplayNotInstalled"},
] as const satisfies ReadonlyArray<{
  effectId: PrivacyView["privacy_effects"][number]["effect_id"];
  code: string;
  key: MessageKey;
}>;

export function privacyEffectMessageKey(
  effect: PrivacyView["privacy_effects"][number],
): MessageKey {
  const entry = privacyMessages.find((candidate) =>
    candidate.effectId === effect.effect_id &&
    candidate.code === effect.reason_code &&
    candidate.code === effect.safe_message_id
  );
  return entry?.key ?? "privacyEffect.detailsUnavailable";
}
