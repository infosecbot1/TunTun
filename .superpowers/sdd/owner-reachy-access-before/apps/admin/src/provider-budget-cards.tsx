import type {ReactNode} from "react";

import type {ManagementViews} from "./api/owner-console-client";
import {
  formatSgdMicrosForLocale,
  formatSgdMicrosExactForLocale,
  formatTimestampForLocale,
  type Locale,
  type MessageKey,
} from "./i18n";

type Budget = ManagementViews["budget"];
type Providers = ManagementViews["providers"];
type Provider = Providers["providers"][number];
type Route = Provider["routes"][number];
type Translate = (key: MessageKey) => string;
type Display = {locale: Locale; t: Translate};
type EvidenceState = NonNullable<Provider["review"]>["state"] |
  Route["pricing"]["state"] | Route["activation"]["state"];

const evidenceMessages = {
  current: "evidence.current",
  missing: "evidence.missing",
  stale: "evidence.stale",
  not_yet_valid: "evidence.not_yet_valid",
  invalid: "evidence.invalid",
  unavailable: "evidence.unavailable",
  drifted: "evidence.drifted",
  not_covered: "evidence.not_covered",
  ambiguous: "evidence.ambiguous",
  not_required: "evidence.not_required",
} as const satisfies Record<EvidenceState, MessageKey>;

function Field({label, children}: {label: string; children: ReactNode}) {
  return <div><dt>{label}</dt><dd>{children}</dd></div>;
}

function observed(value: string | null, {locale, t}: Display): string {
  return value === null ? t("evidence.unknown") : formatTimestampForLocale(locale, value);
}

export function BudgetStatusCard({budget, locale, t, children}: Display & {
  budget: Budget;
  children?: ReactNode;
}) {
  const amount = (value: number | null) => value === null
    ? t("evidence.unknown") : formatSgdMicrosForLocale(locale, value);
  return (
    <article className="management-card">
      <p className={`state-pill ${budget.state}`}>{t(`budgetState.${budget.state}`)}</p>
      <dl className="detail-grid">
        <Field label={t("common.month")}><span>{budget.month_key}</span> ({budget.timezone})</Field>
        <Field label={t("budget.spent")}>{amount(budget.spent_micros_sgd)}</Field>
        <Field label={t("budget.reserved")}>{amount(budget.reserved_micros_sgd)}</Field>
        <Field label={t("budget.committed")}>{amount(budget.projected_micros_sgd)}</Field>
        <Field label={t("budget.softLimit")}>{amount(budget.soft_limit_micros_sgd)}</Field>
        <Field label={t("budget.hardLimit")}>{amount(budget.hard_limit_micros_sgd)}</Field>
        <Field label={t("budget.accounting")}>{t(`accounting.${budget.accounting_state}`)}</Field>
        <Field label={t("common.review")}>{t(evidenceMessages[budget.provider_review_state])}</Field>
        <Field label={t("common.pricing")}>{t(evidenceMessages[budget.pricing_state])}</Field>
        <Field label={t("budget.freeze")}>{t(`freeze.${budget.freeze.state}`)}</Field>
        {budget.freeze.reason_code !== null && (
          <Field label={t("budget.freezeReason")}>{t(`freezeReason.${budget.freeze.reason_code}`)}</Field>
        )}
        {budget.freeze.recorded_at !== null && (
          <Field label={t("budget.freezeTime")}>{observed(budget.freeze.recorded_at, {locale, t})}</Field>
        )}
        <Field label={t("evidence.observed")}>{observed(budget.generated_at, {locale, t})}</Field>
      </dl>
      <p>{t("evidence.lastChangeUnknown")}</p>
      <p>{t("budget.recordedOnly")}</p>
      {budget.accounting_state === "unknown" && <p role="note">{t("budget.unknownLiability")}</p>}
      {children}
    </article>
  );
}

function PriceEvidence({pricing, locale, t}: Display & {pricing: Route["pricing"]}) {
  return (
    <dl className="detail-grid">
      <Field label={t("common.pricing")}>{t(evidenceMessages[pricing.state])}</Field>
      <Field label={t("search.pricingVersion")}>{pricing.pricing_version ?? t("evidence.unknown")}</Field>
      <Field label={t("evidence.effective")}>{observed(pricing.effective_at, {locale, t})}</Field>
      <Field label={t("common.expires")}>{observed(pricing.expires_at, {locale, t})}</Field>
      <Field label={t("evidence.sourceHash")}><code>{pricing.source_sha256 ?? t("evidence.unknown")}</code></Field>
    </dl>
  );
}

function ProviderEvidence({provider, locale, t, actions}: Display & {
  provider: Provider;
  actions: ReactNode;
}) {
  const review = provider.review;
  return (
    <article aria-label={provider.provider} className="management-card">
      <div className="card-head">
        <h4>{provider.provider}</h4>
        <span className={`state-pill ${provider.availability}`}>{t(`providerState.${provider.availability}`)}</span>
      </div>
      <dl className="detail-grid">
        <Field label={t("providers.configuration")}>
          {provider.configuration_enabled === null ? t("providers.noToggle")
            : t(provider.configuration_enabled ? "common.yes" : "common.no")}
        </Field>
        <Field label={t("common.review")}>{review === null ? t("common.notApplicable") : t(evidenceMessages[review.state])}</Field>
        {review !== null && <>
          <Field label={t("evidence.reviewed")}>{observed(review.reviewed_at, {locale, t})}</Field>
          <Field label={t("common.expires")}>{observed(review.expires_at, {locale, t})}</Field>
          <Field label={t("evidence.sourceHash")}><code>{review.source_sha256 ?? t("evidence.unknown")}</code></Field>
          <Field label={t("providers.dashboardHash")}><code>{review.dashboard_sha256 ?? t("evidence.unknown")}</code></Field>
          <Field label={t("providers.reviewLimit")}>
            {review.hard_limit_micros_usd === null ? t("evidence.unknown") : new Intl.NumberFormat(
              locale === "hi" ? "hi-IN" : "en-SG", {maximumFractionDigits: 6},
            ).format(review.hard_limit_micros_usd / 1_000_000)}
          </Field>
        </>}
      </dl>
      <p>{t("evidence.lastChangeUnknown")}</p>
      {provider.routes.length === 0 && <p>{t("providers.noRoutes")}</p>}
      {provider.routes.map((route) => (
        <section aria-label={route.model} key={route.purpose}>
          <h5>{route.model}</h5>
          <p>{t(route.purpose === "cloud_stt" ? "consents.purpose.cloudSpeechRecognition"
            : route.purpose === "cloud_tts" ? "consents.purpose.cloudSpeechOutput"
              : "consents.purpose.cloudReasoning")}</p>
          <p className={`state-pill ${route.availability}`}>{t(`providerState.${route.availability}`)}</p>
          <dl className="detail-grid">
            <Field label={t("common.review")}>{t(evidenceMessages[route.review_state])}</Field>
            <Field label={t("providers.activation")}>{t(evidenceMessages[route.activation.state])}</Field>
            {route.activation.state === "current" && <>
              <Field label={t("evidence.issued")}>{observed(route.activation.issued_at, {locale, t})}</Field>
              <Field label={t("common.expires")}>{observed(route.activation.expires_at, {locale, t})}</Field>
            </>}
          </dl>
          <PriceEvidence pricing={route.pricing} locale={locale} t={t} />
        </section>
      ))}
      {actions}
    </article>
  );
}

export function ProviderStatusCards({providers, locale, t, renderActions}: Display & {
  providers: Providers;
  renderActions: (provider: Provider) => ReactNode;
}) {
  const fx = providers.fx;
  return (
    <div className="management-stack">
      <p>{t("providers.disclaimer")}</p>
      <dl className="detail-grid">
        <Field label={t("evidence.observed")}>{observed(providers.generated_at, {locale, t})}</Field>
        <Field label={t("providers.identityObserved")}>{observed(providers.runtime_identity_observed_at, {locale, t})}</Field>
      </dl>
      <article aria-label={t("providers.fx")} className="management-card">
        <h4>{t("providers.fx")}</h4>
        <dl className="detail-grid">
          <Field label={t("common.state")}>{t(evidenceMessages[fx.state])}</Field>
          <Field label={t("providers.fxVersion")}>{fx.fx_version ?? t("evidence.unknown")}</Field>
          <Field label={t("providers.fxRate")}>{fx.micros_sgd_per_usd === null ? t("evidence.unknown")
            : formatSgdMicrosExactForLocale(locale, fx.micros_sgd_per_usd)}</Field>
          <Field label={t("evidence.effective")}>{observed(fx.effective_at, {locale, t})}</Field>
          <Field label={t("common.expires")}>{observed(fx.expires_at, {locale, t})}</Field>
          <Field label={t("evidence.sourceHash")}><code>{fx.source_sha256 ?? t("evidence.unknown")}</code></Field>
        </dl>
      </article>
      {providers.providers.map((provider) => <ProviderEvidence key={provider.provider}
        provider={provider} locale={locale} t={t} actions={renderActions(provider)} />)}
    </div>
  );
}
