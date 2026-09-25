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
