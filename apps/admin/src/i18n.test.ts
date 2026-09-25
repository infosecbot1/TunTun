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

  it("provides finite approval display vocabulary in English and Hindi", () => {
    const expected = {
      "approval.summary.memoryGuardianReview": [
        "Child memory request for guardian review",
        "अभिभावक की समीक्षा के लिए बच्चे की स्मृति का अनुरोध",
      ],
      "approval.summary.closedUnknown": [
        "Request closed; decision unavailable",
        "अनुरोध बंद है; निर्णय उपलब्ध नहीं है",
      ],
      "approval.summary.fallback": [
        "Approval request details unavailable",
        "अनुमोदन अनुरोध का विवरण उपलब्ध नहीं है",
      ],
      "approval.value.unavailable": ["Not recorded", "दर्ज नहीं है"],
      "approvals.directTargets": ["Direct targets", "सीधे लक्ष्य"],
      "approvals.reviewTime": ["Review time", "समीक्षा का समय"],
      "approvals.reviewTimeMissing": [
        "Review time not recorded",
        "समीक्षा का समय दर्ज नहीं है",
      ],
      "approvals.readOnly": ["Read-only request", "केवल देखने के लिए अनुरोध"],
    } as const;

    for (const [key, [english, hindi]] of Object.entries(expected)) {
      expect(messages.en[key as keyof typeof messages.en]).toBe(english);
      expect(messages.hi[key as keyof typeof messages.hi]).toBe(hindi);
    }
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

  it("provides exact bounded privacy-effect diagnostics in English and Hindi", () => {
    const expected = {
      en: {
        "privacyEffect.initialClosedAcknowledged": "Core started with local privacy authority closed. All nine component acknowledgements were observed; physical stopping is not verified. Already-sent provider requests cannot be recalled; delivery after disconnect may be unverified.",
        "privacyEffect.initialClosedIncomplete": "Core started with local privacy authority closed. Component acknowledgement observations are incomplete; physical stopping is not verified. Already-sent provider requests cannot be recalled; delivery after disconnect may be unverified.",
        "privacyEffect.activationCloseAcknowledged": "Privacy activation closed local privacy authority. All nine component acknowledgements were observed; physical stopping is not verified. Already-sent provider requests cannot be recalled; delivery after disconnect may be unverified.",
        "privacyEffect.activationCloseIncomplete": "Privacy activation closed local privacy authority. Component acknowledgement observations are incomplete; physical stopping is not verified. Already-sent provider requests cannot be recalled; delivery after disconnect may be unverified.",
        "privacyEffect.homeDispatchNotInstalled": "Tuntun Home dispatch control is not installed. Physical switches, vendor controls and independent home automations continue; already-dispatched effects are not undone.",
        "privacyEffect.cameraOutcomesNotInstalled": "Camera-outcome control is not installed. Independent recorders, camera storage and existing exports remain under their separate controls.",
        "privacyEffect.roomMediaNotInstalled": "Room-media display control is not installed. Independently controlled or already-playing music may continue.",
        "privacyEffect.privateAiDesktopRobotNotInstalled": "Later-phase private AI, desktop and advanced robot control is not installed. Prior data transfers and writes are not undone; software acknowledgement does not replace a robot's local watchdog or physical emergency stop. Phase 1 Reachy observations are in conversation capture.",
        "privacyEffect.remotePluginNotInstalled": "Remote-plugin control is not installed. Recorded VPN-provider metadata and already-rendered plugin results cannot be recalled; independent remote sessions may continue.",
        "privacyEffect.sharedDisplayNotInstalled": "Shared-display projection control is not installed. A disconnected screen may retain pixels until local expiry or reboot; the owner may need to act at the screen.",
        "privacyEffect.detailsUnavailable": "Privacy details are unavailable; no additional effect is verified.",
        "privacyEffect.currentProcessDisclosure": "Core reports current process-wide observations. The authority time records local denial, not a downstream stop.",
      },
      hi: {
        "privacyEffect.initialClosedAcknowledged": "Core बंद स्थानीय गोपनीयता अधिकार के साथ शुरू हुआ। सभी नौ घटकों की स्वीकृति देखी गई; भौतिक रोक सत्यापित नहीं है। प्रदाता को भेजे गए अनुरोध वापस नहीं लिए जा सकते; कनेक्शन टूटने पर आदेश पहुंचने की पुष्टि नहीं हो सकती।",
        "privacyEffect.initialClosedIncomplete": "Core बंद स्थानीय गोपनीयता अधिकार के साथ शुरू हुआ। घटकों की स्वीकृति के अवलोकन अधूरे हैं; भौतिक रोक सत्यापित नहीं है। प्रदाता को भेजे गए अनुरोध वापस नहीं लिए जा सकते; कनेक्शन टूटने पर आदेश पहुंचने की पुष्टि नहीं हो सकती।",
        "privacyEffect.activationCloseAcknowledged": "गोपनीयता सक्रियण ने स्थानीय गोपनीयता अधिकार बंद किया। सभी नौ घटकों की स्वीकृति देखी गई; भौतिक रोक सत्यापित नहीं है। प्रदाता को भेजे गए अनुरोध वापस नहीं लिए जा सकते; कनेक्शन टूटने पर आदेश पहुंचने की पुष्टि नहीं हो सकती।",
        "privacyEffect.activationCloseIncomplete": "गोपनीयता सक्रियण ने स्थानीय गोपनीयता अधिकार बंद किया। घटकों की स्वीकृति के अवलोकन अधूरे हैं; भौतिक रोक सत्यापित नहीं है। प्रदाता को भेजे गए अनुरोध वापस नहीं लिए जा सकते; कनेक्शन टूटने पर आदेश पहुंचने की पुष्टि नहीं हो सकती।",
        "privacyEffect.homeDispatchNotInstalled": "Tuntun Home प्रेषण नियंत्रण स्थापित नहीं है। भौतिक स्विच, विक्रेता नियंत्रण और स्वतंत्र घरेलू स्वचालन जारी रहते हैं; पहले भेजी गई कार्रवाइयों के प्रभाव पलटे नहीं जाते।",
        "privacyEffect.cameraOutcomesNotInstalled": "कैमरा परिणाम नियंत्रण स्थापित नहीं है। स्वतंत्र रिकॉर्डर, कैमरा संग्रहण और मौजूदा निर्यात अपने अलग नियंत्रणों के अधीन रहते हैं।",
        "privacyEffect.roomMediaNotInstalled": "कमरे के मीडिया प्रदर्शन का नियंत्रण स्थापित नहीं है। स्वतंत्र रूप से नियंत्रित या पहले से चल रहा संगीत जारी रह सकता है।",
        "privacyEffect.privateAiDesktopRobotNotInstalled": "बाद के चरण का निजी एआई, डेस्कटॉप और उन्नत रोबोट नियंत्रण स्थापित नहीं है। पहले भेजा या लिखा गया डेटा वापस नहीं होता; सॉफ्टवेयर स्वीकृति रोबोट के स्थानीय वॉचडॉग या भौतिक आपात रोक का विकल्प नहीं है। चरण 1 के Reachy अवलोकन बातचीत ग्रहण में हैं।",
        "privacyEffect.remotePluginNotInstalled": "दूरस्थ प्लगइन नियंत्रण स्थापित नहीं है। दर्ज VPN प्रदाता मेटाडेटा और पहले दिखाए गए प्लगइन परिणाम वापस नहीं लिए जा सकते; स्वतंत्र दूरस्थ सत्र जारी रह सकते हैं।",
        "privacyEffect.sharedDisplayNotInstalled": "साझा स्क्रीन प्रक्षेपण नियंत्रण स्थापित नहीं है। कनेक्शन टूटी स्क्रीन पर स्थानीय समय-सीमा या रीबूट तक चित्र रह सकता है; स्वामी को स्क्रीन पर जाकर कार्रवाई करनी पड़ सकती है।",
        "privacyEffect.detailsUnavailable": "गोपनीयता विवरण अनुपलब्ध हैं; कोई अतिरिक्त प्रभाव सत्यापित नहीं है।",
        "privacyEffect.currentProcessDisclosure": "Core वर्तमान प्रक्रिया के अवलोकन दिखाता है। अधिकार समय स्थानीय रोक दर्ज करता है, किसी अगले घटक की रोक नहीं।",
      },
    } as const;

    for (const locale of locales) {
      for (const [key, value] of Object.entries(expected[locale])) {
        expect(Reflect.get(messages[locale], key), `${locale}.${key}`).toBe(value);
      }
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

  it("provides exact corpus-neutral owner-search state copy with locale parity", () => {
    const searchStateKeys = [
      "shell.searchEmpty",
      "shell.searchPending",
    ] as const;
    const expected = {
      en: {
        "shell.searchEmpty": "No matches found.",
        "shell.searchPending": "Searching the owner console…",
      },
      hi: {
        "shell.searchEmpty": "कोई मिलान नहीं मिला।",
        "shell.searchPending": "मालिक कंसोल में खोज की जा रही है…",
      },
    } as const satisfies Record<
      Locale,
      Record<(typeof searchStateKeys)[number], string>
    >;

    expect(Object.keys(expected.hi).sort()).toEqual([...searchStateKeys].sort());
    for (const locale of locales) {
      expect(
        searchStateKeys.filter((key) => Object.hasOwn(messages[locale], key)),
        `${locale} owner-search state key parity`,
      ).toEqual(searchStateKeys);
      for (const key of searchStateKeys) {
        const value = messages[locale][key];
        expect(value, `${locale}.${key}`).toBe(
          expected[locale][key],
        );
        expect(value, `${locale}.${key}`).not.toMatch(/devices?|डिवाइस/iu);
      }
    }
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
