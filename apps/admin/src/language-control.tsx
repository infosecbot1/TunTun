import {
  formatMessage,
  supportedLocales,
  type Locale,
  type MessageKey,
} from "./i18n";

type LanguageControlProps = {
  locale: Locale;
  onLocaleChange: (locale: Locale) => void;
};

const localeNameKeys = {
  en: "language.english",
  hi: "language.hindi",
} as const satisfies Record<Locale, MessageKey>;

export function LanguageControl({
  locale,
  onLocaleChange,
}: LanguageControlProps) {
  return (
    <label className="language-control">
      <span>{formatMessage(locale, "language.label")}</span>
      <select
        aria-label={formatMessage(locale, "language.label")}
        value={locale}
        onChange={(event) => onLocaleChange(event.currentTarget.value as Locale)}
      >
        {supportedLocales.map((supportedLocale) => (
          <option key={supportedLocale} value={supportedLocale}>
            {formatMessage(locale, localeNameKeys[supportedLocale])}
          </option>
        ))}
      </select>
    </label>
  );
}
