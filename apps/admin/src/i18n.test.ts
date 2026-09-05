import {describe, expect, it} from "vitest";

import {
  formatMessage,
  formatSgdMicrosForLocale,
  formatTimestampForLocale,
  messages,
  normalizeLocale,
  type Locale,
} from "./i18n";

const locales = Object.keys(messages) as Locale[];

describe("admin i18n catalog", () => {
  it("keeps every supported locale complete and placeholder-free", () => {
    const englishKeys = Object.keys(messages.en).sort();

    expect(englishKeys.length).toBeGreaterThan(80);
    for (const locale of locales) {
      const localizedKeys = Object.keys(messages[locale]).sort();
      expect(localizedKeys).toEqual(englishKeys);
      for (const [key, value] of Object.entries(messages[locale])) {
        expect(value, `${locale}.${key}`).toBeTruthy();
        expect(value, `${locale}.${key}`).not.toMatch(/\bTODO\b|\bTBD\b/u);
      }
    }
  });

  it("formats UI messages and follows supported browser language tags", () => {
    expect(normalizeLocale("hi-IN")).toBe("hi");
    expect(normalizeLocale("en-SG")).toBe("en");
    expect(normalizeLocale("fr-FR")).toBe("en");
    expect(formatMessage("hi", "login.submit")).toBe(
      "मालिक पासकी का उपयोग करें",
    );
    expect(
      formatMessage("en", "stepup.preparedMutation", {
        mutation: "prepared-123",
      }),
    ).toBe("Prepared mutation prepared-123");
  });

  it("uses Intl for locale-aware timestamps and Singapore-dollar values", () => {
    expect(formatTimestampForLocale("en", "2026-08-27T09:00:00Z")).toContain(
      "Aug",
    );
    expect(formatTimestampForLocale("hi", "2026-08-27T09:00:00Z")).toContain(
      "2026",
    );
    expect(formatSgdMicrosForLocale("en", 150_000_000)).toBe("SGD 150.00");
    expect(formatSgdMicrosForLocale("hi", 150_000_000)).toContain("150.00");
  });
});
