import {useEffect, useMemo, useRef, useState} from "react";

import {App} from "./app";
import {createAdminApiClient, type AdminApiClient} from "./api/owner-console-client";
import {
  chooseInitialLocale,
  formatMessage,
  type Locale,
} from "./i18n";
import {LanguageControl} from "./language-control";

type AdminRootProps = {
  client?: AdminApiClient;
  initialLocale?: Locale;
};

export function AdminRoot({
  client: providedClient,
  initialLocale,
}: AdminRootProps = {}) {
  const client = useMemo(
    () => providedClient ?? createAdminApiClient(),
    [providedClient],
  );
  const [locale, setLocale] = useState<Locale>(
    () => initialLocale ?? chooseInitialLocale(),
  );
  const clientOwner = useMemo(
    () => ({client, key: nextClientOwnerKey()}),
    [client],
  );

  useEffect(() => {
    document.documentElement.lang = locale;
  }, [locale]);

  return (
    <AdminSessionRoot
      key={clientOwner.key}
      client={clientOwner.client}
      locale={locale}
      onLocaleChange={setLocale}
    />
  );
}

let clientOwnerSequence = 0;

function nextClientOwnerKey(): number {
  clientOwnerSequence += 1;
  return clientOwnerSequence;
}

function AdminSessionRoot({
  client,
  locale,
  onLocaleChange,
}: {
  client: AdminApiClient;
  locale: Locale;
  onLocaleChange: (locale: Locale) => void;
}) {
  const [sessionRevision, setSessionRevision] = useState(() =>
    client.sessionRevision(),
  );
  const [authenticated, setAuthenticated] = useState(() =>
    client.isAuthenticated(),
  );
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const attemptRef = useRef(0);

  useEffect(() => {
    let active = true;
    const synchronizeSession = (revision: number) => {
      if (!active) return;
      setSessionRevision(revision);
      setAuthenticated(client.isAuthenticated());
    };
    const unsubscribe = client.subscribeSessionChanges(synchronizeSession);
    synchronizeSession(client.sessionRevision());
    return () => {
      active = false;
      attemptRef.current += 1;
      unsubscribe();
    };
  }, [client]);

  if (!authenticated) {
    return (
      <main className="login-shell">
        <section className="login-panel" aria-labelledby="login-title">
          <LanguageControl locale={locale} onLocaleChange={onLocaleChange} />
          <p className="eyebrow">{formatMessage(locale, "login.kicker")}</p>
          <h1 id="login-title">{formatMessage(locale, "login.title")}</h1>
          <p>{formatMessage(locale, "login.copy")}</p>
          {error !== "" && (
            <p className="unavailable-state" role="alert">
              {error}
            </p>
          )}
          <button
            type="button"
            disabled={pending}
            onClick={() => {
              setPending(true);
              setError("");
              const attempt = attemptRef.current + 1;
              attemptRef.current = attempt;
              void client
                .loginWithPasskey()
                .then(() => {
                  if (attemptRef.current !== attempt) return;
                  setSessionRevision(client.sessionRevision());
                  setAuthenticated(client.isAuthenticated());
                })
                .catch(() => {
                  if (attemptRef.current === attempt) {
                    setError(formatMessage(locale, "login.error"));
                  }
                })
                .finally(() => {
                  if (attemptRef.current === attempt) setPending(false);
                });
            }}
          >
            {formatMessage(locale, pending ? "login.pending" : "login.submit")}
          </button>
        </section>
      </main>
    );
  }

  return (
    <App
      key={sessionRevision}
      adminClient={client}
      locale={locale}
      onLocaleChange={onLocaleChange}
      onLogout={() => {
        attemptRef.current += 1;
        setPending(false);
        setAuthenticated(false);
        setError("");
        void Promise.resolve(client.logout()).catch(() => undefined);
      }}
    />
  );
}
