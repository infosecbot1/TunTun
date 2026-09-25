import {
  useCallback,
  useEffect,
  useId,
  useLayoutEffect,
  useRef,
  useState,
} from "react";

import type {AdminApiClient} from "./api/owner-console-client";
import {
  formatMessage,
  formatTimestampForLocale,
  type Locale,
  type MessageKey,
} from "./i18n";

export type ProfileConsentClient = Pick<
  AdminApiClient,
  | "profileConsents"
  | "isAuthenticated"
  | "sessionRevision"
  | "subscribeSessionChanges"
>;

export type ProfileConsentPanelProps = {
  client: ProfileConsentClient | null;
  profileId: string;
  locale: Locale;
  readAvailable: boolean;
};

type ConsentList = Awaited<ReturnType<ProfileConsentClient["profileConsents"]>>;
type Consent = ConsentList["consents"][number];
type Resource =
  | {kind: "empty"}
  | {kind: "failed"}
  | {kind: "idle"}
  | {kind: "loading"}
  | {kind: "ready"; data: ConsentList};

const purposeKeys = {
  child_durable_memory_v1: "consents.purpose.childDurableMemory",
  cloud_reasoning: "consents.purpose.cloudReasoning",
  cloud_stt: "consents.purpose.cloudSpeechRecognition",
  cloud_tts: "consents.purpose.cloudSpeechOutput",
  face: "consents.purpose.face",
  personalization: "consents.purpose.personalization",
  private_beta_child_trial: "consents.purpose.privateBetaChildTrial",
  voice: "consents.purpose.voice",
  web_search: "consents.purpose.webSearch",
} as const satisfies Record<Consent["purpose"], MessageKey>;

const stateKeys = {
  authority_changed: "consents.state.authorityChanged",
  expired: "consents.state.expired",
  granted: "consents.state.granted",
  missing: "consents.state.missing",
  not_yet_valid: "consents.state.notYetValid",
  revoked: "consents.state.revoked",
} as const satisfies Record<Consent["state"], MessageKey>;

export function ProfileConsentPanel({
  client,
  locale,
  profileId,
  readAvailable,
}: ProfileConsentPanelProps): React.ReactElement {
  const generatedId = useId();
  const regionId = `profile-consents-${generatedId}`;
  const headingId = `${regionId}-heading`;
  const [open, setOpen] = useState(false);
  const [resource, setResource] = useState<Resource>({kind: "idle"});
  const generationRef = useRef(0);
  const mountedRef = useRef(true);
  const currentRef = useRef({client, profileId, readAvailable});
  const previousScopeRef = useRef({client, profileId, readAvailable});
  currentRef.current = {client, profileId, readAvailable};

  const invalidate = useCallback(() => {
    generationRef.current += 1;
    setOpen(false);
    setResource({kind: "idle"});
  }, []);

  useLayoutEffect(() => {
    const previous = previousScopeRef.current;
    previousScopeRef.current = {client, profileId, readAvailable};
    if (
      previous.client !== client ||
      previous.profileId !== profileId ||
      previous.readAvailable !== readAvailable
    ) {
      invalidate();
    }
  }, [client, invalidate, profileId, readAvailable]);

  useEffect(() => {
    if (client === null) return;
    let unsubscribe = () => {};
    try {
      unsubscribe = client.subscribeSessionChanges(() => invalidate());
    } catch {
      invalidate();
    }
    return () => {
      generationRef.current += 1;
      unsubscribe();
    };
  }, [client, invalidate]);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      generationRef.current += 1;
    };
  }, []);

  const available = client !== null && readAvailable && client.isAuthenticated();

  const load = useCallback(() => {
    const active = currentRef.current;
    const activeClient = active.client;
    if (
      activeClient === null ||
      !active.readAvailable ||
      !activeClient.isAuthenticated()
    ) {
      invalidate();
      return;
    }
    const generation = ++generationRef.current;
    const revision = activeClient.sessionRevision();
    const expectedProfile = active.profileId;
    setResource({kind: "loading"});
    void activeClient.profileConsents(expectedProfile).then((data) => {
      const current = currentRef.current;
      if (
        !mountedRef.current ||
        generation !== generationRef.current ||
        current.client !== activeClient ||
        current.profileId !== expectedProfile ||
        !current.readAvailable ||
        !activeClient.isAuthenticated() ||
        activeClient.sessionRevision() !== revision
      ) return;
      setResource(data.consents.length === 0 ? {kind: "empty"} : {kind: "ready", data});
    }).catch(() => {
      const current = currentRef.current;
      if (
        !mountedRef.current ||
        generation !== generationRef.current ||
        current.client !== activeClient ||
        current.profileId !== expectedProfile
      ) return;
      if (
        !current.readAvailable ||
        !activeClient.isAuthenticated() ||
        activeClient.sessionRevision() !== revision
      ) {
        invalidate();
        return;
      }
      setResource({kind: "failed"});
    });
  }, [invalidate]);

  const toggle = () => {
    if (open) {
      invalidate();
      return;
    }
    setOpen(true);
    load();
  };

  if (!available) {
    return (
      <p className="profile-consents__unavailable" role="status">
        {formatMessage(locale, "consents.unavailable")}
      </p>
    );
  }

  return (
    <section className="profile-consents">
      <button
        aria-controls={regionId}
        aria-expanded={open}
        className="profile-consents__disclosure"
        type="button"
        onClick={toggle}
      >
        {formatMessage(locale, open ? "consents.hide" : "consents.show")}
      </button>
      {open && (
        <div
          aria-labelledby={headingId}
          className="profile-consents__region"
          id={regionId}
          role="region"
        >
          <div className="profile-consents__heading">
            <h4 id={headingId}>{formatMessage(locale, "consents.heading")}</h4>
            <button type="button" onClick={load}>
              {formatMessage(locale, "consents.refresh")}
            </button>
          </div>
          {resource.kind === "loading" && (
            <p aria-live="polite" role="status">
              {formatMessage(locale, "consents.loading")}
            </p>
          )}
          {resource.kind === "failed" && (
            <div className="profile-consents__failure">
              <p role="alert">{formatMessage(locale, "consents.loadFailed")}</p>
              <button type="button" onClick={load}>
                {formatMessage(locale, "consents.tryAgain")}
              </button>
            </div>
          )}
          {resource.kind === "empty" && (
            <p role="status">{formatMessage(locale, "consents.empty")}</p>
          )}
          {resource.kind === "ready" && (
            <ul className="profile-consents__list">
              {resource.data.consents.map((item) => (
                <ConsentRow
                  consent={item}
                  key={item.purpose}
                  locale={locale}
                />
              ))}
            </ul>
          )}
        </div>
      )}
    </section>
  );
}

function ConsentRow({consent, locale}: {consent: Consent; locale: Locale}) {
  const t = (key: MessageKey) => formatMessage(locale, key);
  return (
    <li className="profile-consents__row">
      <div className="profile-consents__summary">
        <strong>{t(purposeKeys[consent.purpose])}</strong>
        <span>{t(stateKeys[consent.state])}</span>
      </div>
      <dl className="profile-consents__dates">
        <div>
          <dt>{t("consents.latestDecision")}</dt>
          <dd>
            {consent.updated_at === null
              ? t("consents.state.missing")
              : formatTimestampForLocale(locale, consent.updated_at)}
          </dd>
        </div>
        {consent.granted_at !== null && (
          <div>
            <dt>{t("consents.grantedAt")}</dt>
            <dd>{formatTimestampForLocale(locale, consent.granted_at)}</dd>
          </div>
        )}
        {consent.granted_at !== null && (
          <div>
            <dt>{t("consents.expiresAt")}</dt>
            <dd>
              {consent.expires_at === null
                ? t("common.doesNotExpire")
                : formatTimestampForLocale(locale, consent.expires_at)}
            </dd>
          </div>
        )}
      </dl>
      <p className="profile-consents__server-copy">{consent.display_text}</p>
    </li>
  );
}
