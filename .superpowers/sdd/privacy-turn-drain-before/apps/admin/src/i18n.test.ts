import {describe, expect, it} from "vitest";

import {
  formatMessage,
  formatSgdMicrosExactForLocale,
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
    expect(formatMessage("en", "common.doesNotExpire")).toBe(
      "Does not expire",
    );
    expect(formatMessage("hi", "common.doesNotExpire")).toBe(
      "समाप्ति तिथि नहीं है",
    );
  });

  it("uses Hindi privacy and access copy and rejects known Hinglish tokens", () => {
    const expectedHindiCopy = {
      "help.privacyAccess": "गोपनीयता प्रभाव Core से मिले स्वतंत्र तथ्य हैं।",
      "help.backups":
        "बैकअप के लिए सटीक लेबल पुष्टि और अतिरिक्त सत्यापन चाहिए।",
      "approvals.stepUpRequired": "सर्वर-तैयार अतिरिक्त सत्यापन आवश्यक",
      "privacy.activationExact":
        "Privacy Shield अधिकार सक्रिय है; पंजीकृत स्वीकृतियां वर्तमान हैं।",
      "privacy.activationFailed":
        "Privacy Shield सुरक्षित बंद अवस्था में विफल हुआ; अधिकार अपुष्ट है।",
      "privacy.activationPartial":
        "Privacy Shield अधिकार सक्रिय है, लेकिन कुछ अनुवर्ती रोक अभी अपुष्ट हैं।",
      "privacy.activeBody":
        "नए ग्रहण और निर्गमन के लिए Tuntun अधिकार रद्द है; स्वतंत्र निरंतरताएं अलग से चिह्नित रहती हैं।",
      "privacyAccess.edge": "एज स्वीकृति",
      "privacyAccess.failClosed": "सुरक्षित बंद अवस्था",
      "privacyAccess.planeCamera": "रीची कैमरा प्रसंस्करण",
      "privacyAccess.planeCloud": "क्लाउड निर्गमन",
      "privacyAccess.planeMicrophone": "माइक्रोफोन ग्रहण",
      "privacyAccess.planeRecorder": "रिकॉर्डिंग उपकरण की निरंतरता",
      "privacyAccess.planeRetention": "टिकाऊ संग्रहण",
      "privacyAccess.planeShieldMode": "Privacy Shield स्थिति",
      "privacyAccess.valueCameraBlocked":
        "Tuntun कैमरा प्रसंस्करण अधिकार रद्द",
      "privacyAccess.valueCameraUnverified": "रीची पर रोक अपुष्ट",
      "privacyAccess.valueCloudBlocked":
        "स्थानीय अधिकार से नया क्लाउड निर्गमन बंद",
      "privacyAccess.valueMicrophoneBlocked":
        "स्थानीय अधिकार से नया माइक्रोफोन ग्रहण बंद",
      "privacyAccess.valueNotBlocked": "Privacy Shield द्वारा बंद नहीं",
      "privacyAccess.valueRecorder": "स्वतंत्र रिकॉर्डिंग उपकरण चालू रह सकता है",
      "privacyAccess.valueRetention":
        "संग्रहण नीति के अंतर्गत जारी रहता है",
      "privacyEffect.p1": "बातचीत ग्रहण",
      "privacyEffect.p2": "Tuntun Home कार्रवाई प्रेषण",
      "privacyEffect.p3": "कैमरा परिणाम",
      "privacyEffect.p4": "कमरे का मीडिया प्रदर्शन",
      "privacyEffect.p5": "निजी एआई, डेस्कटॉप और रोबोट",
      "privacyEffect.p6": "दूरस्थ प्लगइन",
      "privacyEffect.sharedDisplayProjection": "साझा स्क्रीन प्रक्षेपण",
      "shell.writeUnavailable":
        "मालिक API के लिखने वाले नियंत्रण उपलब्ध नहीं हैं।",
      "status.preparedFailed": "तैयार कार्रवाई सुरक्षित बंद अवस्था में विफल हुई।",
      "status.privacyActivationFailed":
        "Privacy Shield सक्रियण विफल; सुरक्षा की पुष्टि नहीं हुई है।",
      "status.privacyActivationFailedClosed":
        "Privacy Shield सुरक्षित बंद अवस्था में विफल हुआ।",
      "status.stepUpFailed":
        "अतिरिक्त सत्यापन विफल; कार्रवाई दोबारा नहीं चलाई गई।",
      "status.writeControlsUnavailable":
        "मालिक API के लिखने वाले नियंत्रण उपलब्ध नहीं हैं।",
      "stepup.localRecoveryBody":
        "इस ब्राउजर संवाद में पुनर्प्राप्ति पूरी नहीं की जा सकती।",
      "stepup.localRecoveryTitle": "स्थानीय पुनर्प्राप्ति आवश्यक",
      "stepup.pinLabel": "अतिरिक्त सत्यापन PIN",
      "stepup.preparedMutation": "तैयार परिवर्तन {mutation}",
      "stepup.verifyRecovery": "पुनर्प्राप्ति सत्यापित कर जारी रखें",
    } as const satisfies Partial<typeof messages.hi>;
    const rejectedHinglishTokens =
      /\b(?:capture|egress|continuations|retention|outcomes|dispatch|desktop|robot|Remote|plugin|Shared|display|projection|processing|modal|mutation|Step-up|step-up|write controls)\b/u;

    for (const [key, expected] of Object.entries(expectedHindiCopy)) {
      const actual = messages.hi[key as keyof typeof messages.hi];
      expect(actual, key).toBe(expected);
      expect(actual.replace(/\{[^}]+\}/gu, ""), key).not.toMatch(
        rejectedHinglishTokens,
      );
    }
  });

  it("provides matching English and Hindi profile lifecycle language", () => {
    expect(messages.en["profiles.heading"]).toBe("Encrypted profile lifecycle");
    expect(messages.hi["profiles.heading"]).toBe("एन्क्रिप्टेड प्रोफ़ाइल जीवनचक्र");
    expect(messages.en["profiles.exportWarning"]).toContain(
      "cannot be remotely revoked",
    );
    expect(messages.hi["profiles.exportWarning"]).toContain(
      "दूर से रद्द नहीं",
    );
    expect(messages.en["profiles.downloadRequested"]).toBe(
      "Download requested — check your browser.",
    );
    expect(messages.hi["profiles.downloadRequested"]).toBe(
      "डाउनलोड का अनुरोध किया गया — अपना ब्राउज़र देखें।",
    );
    expect(messages.en["profiles.outcomeUnconfirmed"]).toContain(
      "outcome is unconfirmed",
    );
    expect(messages.hi["profiles.cancelledBeforeExecution"]).toContain(
      "निष्पादन से पहले",
    );
  });

  it("provides truthful English and Hindi consent disclosure language", () => {
    const expected = {
      en: {
        "consents.heading": "Consent status",
        "consents.state.missing": "No decision recorded",
        "consents.state.notYetValid": "Consent is not yet valid",
        "consents.state.authorityChanged": "Guardian authority has changed",
        "consents.latestDecision": "Latest decision",
        "consents.grantedAt": "Granted at",
        "consents.expiresAt": "Expires at",
        "consents.purpose.privateBetaChildTrial": "Private-beta child trial",
      },
      hi: {
        "consents.heading": "सहमति स्थिति",
        "consents.state.missing": "कोई निर्णय दर्ज नहीं है",
        "consents.state.notYetValid": "सहमति अभी मान्य नहीं है",
        "consents.state.authorityChanged": "अभिभावक का अधिकार बदल गया है",
        "consents.latestDecision": "नवीनतम निर्णय",
        "consents.grantedAt": "स्वीकृति का समय",
        "consents.expiresAt": "समाप्ति का समय",
        "consents.purpose.privateBetaChildTrial": "निजी-बीटा बाल परीक्षण",
      },
    } as const;

    for (const locale of locales) {
      for (const [key, value] of Object.entries(expected[locale])) {
        expect(messages[locale][key as keyof typeof messages.en], `${locale}.${key}`).toBe(value);
      }
    }
    expect(messages.en["consents.unavailable"]).not.toBe(
      messages.en["consents.state.missing"],
    );
    expect(messages.hi["consents.unavailable"]).not.toBe(
      messages.hi["consents.state.missing"],
    );
  });

  it("localizes every budget and provider evidence state and stop reason", () => {
    const keys = [
      ...["current", "missing", "stale", "not_yet_valid", "invalid", "unavailable",
        "drifted", "not_covered", "ambiguous", "not_required"].map((state) => `evidence.${state}`),
      ...["ready", "blocked", "disabled", "unavailable"].map((state) => `providerState.${state}`),
      ...["ok", "soft_warning", "hard_stopped", "unavailable"].map((state) => `budgetState.${state}`),
      ...["recorded", "unknown", "unavailable"].map((state) => `accounting.${state}`),
      ...["none", "present", "invalid", "unavailable"].map((state) => `freeze.${state}`),
      ...["provider_usage_partial_unknown_overage", "provider_usage_missing_unknown_overage",
        "provider_usage_out_of_range_unknown_overage", "budget_total_missing_unknown_overage",
        "budget_total_invalid_unknown_overage", "hard_cap_actual_exceeded", "estimate_overrun",
        "privacy_shield", "deployment_lifecycle"].map((reason) => `freezeReason.${reason}`),
    ];
    for (const key of keys) {
      expect(Reflect.get(messages.en, key), key).toBeTruthy();
      expect(Reflect.get(messages.hi, key), key).toMatch(/[\u0900-\u097f]/u);
      expect(Reflect.get(messages.hi, key), key).not.toBe(Reflect.get(messages.en, key));
    }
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
    expect(formatSgdMicrosExactForLocale("en", 2_000)).toBe("SGD 0.002000");
    expect(formatSgdMicrosExactForLocale("en", 1_000)).toBe("SGD 0.001000");
  });
});
