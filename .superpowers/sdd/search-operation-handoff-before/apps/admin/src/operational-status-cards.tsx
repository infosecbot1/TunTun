import type {ReactNode} from "react";

import type {ManagementViews} from "./api/owner-console-client";
import {formatTimestampForLocale, type Locale, type MessageKey} from "./i18n";

type Translate = (key: MessageKey) => string;
type Display = {locale: Locale; t: Translate};

const reachyStates = {
  not_configured: "reachyStatus.notConfigured",
  ready: "reachyStatus.ready",
  privacy_blocked: "reachyStatus.privacyBlocked",
  unavailable: "reachyStatus.unavailable",
  degraded: "reachyStatus.degraded",
} as const satisfies Record<ManagementViews["reachy"]["state"], MessageKey>;

const offlineStates = {
  ready: "offlineStatus.ready",
  privacy_blocked: "offlineStatus.privacyBlocked",
  unavailable: "offlineStatus.unavailable",
} as const satisfies Record<ManagementViews["offline"]["state"], MessageKey>;

const initializationStates = {
  not_configured: "offlineStatus.notConfigured",
  unverified: "offlineStatus.unverified",
  checking: "offlineStatus.checking",
  ready: "offlineStatus.initialized",
  unavailable: "offlineStatus.initializationUnavailable",
  stale: "offlineStatus.stale",
  stopped: "offlineStatus.stopped",
} as const satisfies Record<ManagementViews["offline"]["initialization_state"], MessageKey>;

function Field({label, children}: {label: string; children: ReactNode}) {
  return <div><dt>{label}</dt><dd>{children}</dd></div>;
}

function observedBoolean(value: boolean | null, t: Translate): string {
  return t(value === null ? "evidence.unknown" : value ? "common.yes" : "common.no");
}

export function ReachyStatusCard({reachy, locale, t}: Display & {
  reachy: ManagementViews["reachy"];
}) {
  return (
    <article className="management-card" aria-label={t("reachyStatus.heading")}>
      <h3>{t("reachyStatus.heading")}</h3>
      <p className={`state-pill ${reachy.state}`}>{t(reachyStates[reachy.state])}</p>
      <dl className="detail-grid">
        <Field label={t("reachyStatus.configured")}>{observedBoolean(reachy.transport_configured, t)}</Field>
        <Field label={t("reachyStatus.transport")}>{observedBoolean(reachy.transport_ready, t)}</Field>
        <Field label={t("reachyStatus.session")}>{observedBoolean(reachy.authenticated_session_available, t)}</Field>
        <Field label={t("reachyStatus.privacy")}>{observedBoolean(reachy.privacy_closed, t)}</Field>
        <Field label={t("evidence.observed")}>{formatTimestampForLocale(locale, reachy.observed_at)}</Field>
      </dl>
      <p className="muted-copy">{t("reachyStatus.disclaimer")}</p>
      <p className="muted-copy">{t("evidence.lastChangeUnknown")}</p>
    </article>
  );
}

export function OfflineStatusCard({view, locale, t}: Display & {
  view: ManagementViews["offline"];
}) {
  return (
    <article className="management-card" aria-label={t("offlineStatus.heading")}>
      <h3>{t("offlineStatus.heading")}</h3>
      <p className={`state-pill ${view.state}`}>{t(offlineStates[view.state])}</p>
      <dl className="detail-grid">
        <Field label={t("offlineStatus.initialization")}>{t(initializationStates[view.initialization_state])}</Field>
        <Field label={t("offlineStatus.available")}>{observedBoolean(view.offline_asr_available, t)}</Field>
        <Field label={t("offlineStatus.privacy")}>{observedBoolean(view.privacy_closed, t)}</Field>
        <Field label={t("offlineStatus.asrObserved")}>{formatTimestampForLocale(locale, view.asr_observed_at)}</Field>
        <Field label={t("offlineStatus.observed")}>{formatTimestampForLocale(locale, view.observed_at)}</Field>
        <Field label={t("common.catalog")}>{view.prompt_catalog_version}</Field>
      </dl>
      <p className="muted-copy">{t("offlineStatus.disclaimer")}</p>
    </article>
  );
}

export function AccessStatusCard({access, locale, t}: Display & {
  access: ManagementViews["access"];
}) {
  return (
    <article className="management-card" aria-label={t("accessStatus.heading")}>
      <h3>{t("accessStatus.heading")}</h3>
      <dl className="detail-grid">
        <Field label={t("accessStatus.mode")}>{t("accessStatus.loopback")}</Field>
        <Field label={t("evidence.observed")}>{formatTimestampForLocale(locale, access.observed_at)}</Field>
      </dl>
      <p className="muted-copy">{t("accessStatus.disclaimer")}</p>
      <p className="muted-copy">{t("evidence.lastChangeUnknown")}</p>
    </article>
  );
}
