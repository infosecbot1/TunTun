import {useEffect, useMemo, useState} from "react";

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
  const [authenticated, setAuthenticated] = useState(() => client.isAuthenticated());
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);

  useEffect(() => {
    document.documentElement.lang = locale;
  }, [locale]);

  if (!authenticated) {
    return (
      <main className="login-shell">
        <section className="login-panel" aria-labelledby="login-title">
          <LanguageControl locale={locale} onLocaleChange={setLocale} />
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
              void client
                .loginWithPasskey()
                .then(() => setAuthenticated(true))
                .catch(() => setError(formatMessage(locale, "login.error")))
                .finally(() => setPending(false));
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
      adminClient={client}
      locale={locale}
      onLocaleChange={setLocale}
      onLogout={() => {
        void Promise.resolve(client.logout()).finally(() => setAuthenticated(false));
      }}
    />
  );
}
