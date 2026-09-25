# Owner Search Task 5 before-relative review packet

Date: 2026-09-22

This packet is a direct five-file comparison against the frozen copies in
`.superpowers/sdd/owner-search-before/`. It excludes task reports/evidence and
makes no browser/a11y or broader acceptance claim.

## apps/admin/src/app.tsx

```diff
--- .superpowers/sdd/owner-search-before/apps/admin/src/app.tsx	2026-09-22 20:42:55
+++ apps/admin/src/app.tsx	2026-09-22 21:20:29
@@ -179,6 +179,14 @@
   {id: "audit", labelKey: "route.audit"},
   {id: "system", labelKey: "route.system"},
 ];
+
+function routeForSearchTarget(targetRoute: RouteId) {
+  const route = routes.find(({id}) => id === targetRoute);
+  if (route === undefined) {
+    throw new Error(`Missing closed route: ${targetRoute}`);
+  }
+  return route;
+}
 
 const ownerConsoleSnapshotKeys = [
   "observedAt",
@@ -1186,17 +1194,22 @@
       id="owner-console-search-results"
       role="listbox"
     >
-      {searchResource.data.results.map((result) => (
-        <li key={`${result.kind}-${result.target_route}-${result.label}`} role="option">
-          <button
-            type="button"
-            onClick={() => onSelect(result.target_route)}
-          >
-            <span>{result.label}</span>
-            {result.description !== null && <span>{result.description}</span>}
-          </button>
-        </li>
-      ))}
+      {searchResource.data.results.map((result) => {
+        const displayLabel = result.kind === "route"
+          ? t(routeForSearchTarget(result.target_route).labelKey)
+          : result.label;
+        return (
+          <li key={result.result_id} role="option">
+            <button
+              type="button"
+              onClick={() => onSelect(result.target_route)}
+            >
+              <span>{displayLabel}</span>
+              {result.description !== null && <span>{result.description}</span>}
+            </button>
+          </li>
+        );
+      })}
     </ul>
   );
 }
```

## apps/admin/src/app.test.tsx

```diff
--- .superpowers/sdd/owner-search-before/apps/admin/src/app.test.tsx	2026-09-22 20:42:56
+++ apps/admin/src/app.test.tsx	2026-09-22 21:18:56
@@ -1733,47 +1733,241 @@
     expect(screen.getByText("Owner API write controls are not available.")).toBeVisible();
   });
 
-  it("renders bounded server search results and navigates to returned targets", async () => {
+  const ownerSearchRouteLabelMatrix = [
+    {target: "home", locale: "en", expectedLabel: "Home", poisonedLabel: "SERVER home label"},
+    {target: "home", locale: "hi", expectedLabel: "होम", poisonedLabel: "सर्वर home लेबल"},
+    {target: "family", locale: "en", expectedLabel: "Family + memory", poisonedLabel: "SERVER family label"},
+    {target: "family", locale: "hi", expectedLabel: "परिवार और स्मृति", poisonedLabel: "सर्वर family लेबल"},
+    {target: "approvals", locale: "en", expectedLabel: "Approvals", poisonedLabel: "SERVER approvals label"},
+    {target: "approvals", locale: "hi", expectedLabel: "अनुमोदन", poisonedLabel: "सर्वर approvals लेबल"},
+    {target: "people-identity", locale: "en", expectedLabel: "People & identity", poisonedLabel: "SERVER people label"},
+    {target: "people-identity", locale: "hi", expectedLabel: "लोग और पहचान", poisonedLabel: "सर्वर people लेबल"},
+    {target: "memory", locale: "en", expectedLabel: "Memory", poisonedLabel: "SERVER memory label"},
+    {target: "memory", locale: "hi", expectedLabel: "स्मृति", poisonedLabel: "सर्वर memory लेबल"},
+    {target: "ai-budget", locale: "en", expectedLabel: "AI & budget", poisonedLabel: "SERVER budget label"},
+    {target: "ai-budget", locale: "hi", expectedLabel: "एआई और बजट", poisonedLabel: "सर्वर budget लेबल"},
+    {target: "reachy-offline", locale: "en", expectedLabel: "Reachy & offline", poisonedLabel: "SERVER reachy label"},
+    {target: "reachy-offline", locale: "hi", expectedLabel: "रीची और ऑफलाइन", poisonedLabel: "सर्वर reachy लेबल"},
+    {target: "privacy", locale: "en", expectedLabel: "Privacy", poisonedLabel: "SERVER privacy label"},
+    {target: "privacy", locale: "hi", expectedLabel: "गोपनीयता", poisonedLabel: "सर्वर privacy लेबल"},
+    {target: "privacy-access", locale: "en", expectedLabel: "Privacy & access", poisonedLabel: "SERVER access label"},
+    {target: "privacy-access", locale: "hi", expectedLabel: "गोपनीयता और पहुंच", poisonedLabel: "सर्वर access लेबल"},
+    {target: "backups", locale: "en", expectedLabel: "Backups", poisonedLabel: "SERVER backups label"},
+    {target: "backups", locale: "hi", expectedLabel: "बैकअप", poisonedLabel: "सर्वर backups लेबल"},
+    {target: "audit", locale: "en", expectedLabel: "Audit", poisonedLabel: "SERVER audit label"},
+    {target: "audit", locale: "hi", expectedLabel: "ऑडिट", poisonedLabel: "सर्वर audit लेबल"},
+    {target: "system", locale: "en", expectedLabel: "System", poisonedLabel: "SERVER system label"},
+    {target: "system", locale: "hi", expectedLabel: "सिस्टम", poisonedLabel: "सर्वर system लेबल"},
+  ] as const;
+
+  it.each(ownerSearchRouteLabelMatrix)(
+    "localizes the $target route result in $locale and follows its closed target",
+    async ({target, locale, expectedLabel, poisonedLabel}) => {
+      const query = `route-${target}-${locale}`;
+      const search: OwnerSearchView = {
+        query,
+        results: [{
+          description: null,
+          kind: "route",
+          label: poisonedLabel,
+          result_id: `route:${target}:${locale}`,
+          target_route: target,
+        }],
+        truncated: false,
+      };
+      const searchOwnerConsole = vi.fn().mockResolvedValue(search);
+
+      render(
+        <App
+          adminClient={{
+            isAuthenticated: vi.fn(() => true),
+            read: neverRead(),
+            searchOwnerConsole,
+          }}
+          initialCapabilities={readOnlyCapabilities()}
+          locale={locale}
+        />,
+      );
+
+      fireEvent.change(screen.getByRole("searchbox"), {target: {value: query}});
+
+      await waitFor(() => {
+        expect(searchOwnerConsole).toHaveBeenCalledWith(query, 8);
+      });
+      const result = await screen.findByRole("button", {name: expectedLabel});
+      expect(screen.queryByText(poisonedLabel)).toBeNull();
+
+      fireEvent.click(result);
+
+      expect(window.location.hash).toBe(`#/${target}`);
+      expect(screen.getByRole("heading", {name: expectedLabel})).toBeVisible();
+    },
+  );
+
+  it.each([
+    ["en", "People & identity"],
+    ["hi", "लोग और पहचान"],
+  ] as const)(
+    "preserves an exact decomposed profile label in %s and follows its record target",
+    async (locale, targetHeading) => {
+      const profileLabel = "शालिनी e\u0301 🌻";
+      const search: OwnerSearchView = {
+        query: "profile",
+        results: [{
+          description: null,
+          kind: "owner_record",
+          label: profileLabel,
+          result_id: "owner_record:profile:00000000-0000-4000-8000-000000000001",
+          target_route: "people-identity",
+        }],
+        truncated: false,
+      };
+      const searchOwnerConsole = vi.fn().mockResolvedValue(search);
+
+      render(
+        <App
+          adminClient={{
+            isAuthenticated: vi.fn(() => true),
+            read: neverRead(),
+            searchOwnerConsole,
+          }}
+          initialCapabilities={readOnlyCapabilities()}
+          locale={locale}
+        />,
+      );
+      fireEvent.change(screen.getByRole("searchbox"), {target: {value: "profile"}});
+
+      const result = await screen.findByRole("button", {name: profileLabel});
+      expect(result.textContent).toBe(profileLabel);
+      expect(new TextEncoder().encode(result.textContent ?? "")).toEqual(
+        new TextEncoder().encode(profileLabel),
+      );
+      expect(result.textContent).not.toBe(profileLabel.normalize("NFC"));
+
+      fireEvent.click(result);
+
+      expect(window.location.hash).toBe("#/people-identity");
+      expect(screen.getByRole("heading", {name: targetHeading})).toBeVisible();
+    },
+  );
+
+  it("emits no React duplicate or missing-key diagnostics for repeated labels", async () => {
+    const repeatedLabel = "Exact repeated profile";
     const search: OwnerSearchView = {
-      query: "Front",
+      query: "repeated",
       results: [
         {
-          description: "Recorder status",
-          kind: "device",
-          label: "Front camera",
-          result_id: "device:camera:front",
-          target_route: "privacy-access",
+          description: "Alpha result",
+          kind: "owner_record",
+          label: repeatedLabel,
+          result_id: "owner_record:profile:alpha",
+          target_route: "people-identity",
         },
+        {
+          description: "Beta result",
+          kind: "owner_record",
+          label: repeatedLabel,
+          result_id: "owner_record:profile:beta",
+          target_route: "people-identity",
+        },
       ],
       truncated: false,
     };
     const searchOwnerConsole = vi.fn().mockResolvedValue(search);
-    const client: AdminClient = {
-      isAuthenticated: vi.fn(() => true),
-      read: neverRead(),
-      searchOwnerConsole,
-    };
 
     render(
       <App
-        adminClient={client}
+        adminClient={{
+          isAuthenticated: vi.fn(() => true),
+          read: neverRead(),
+          searchOwnerConsole,
+        }}
         initialCapabilities={readOnlyCapabilities()}
-        initialManagementViews={privacyAccessViews()}
       />,
     );
+    const originalConsoleError = console.error;
+    const consoleError = vi.spyOn(console, "error").mockImplementation(
+      (...arguments_: Parameters<typeof console.error>) => {
+        originalConsoleError(...arguments_);
+      },
+    );
+    const reactKeyDiagnostic =
+      /(?:encountered two children with the same key|each child in a list should have a unique ["']?key["']? prop|keys? should be unique so that components maintain their identity|duplicate(?:d)? (?:react )?keys?|missing (?:react )?keys?)/iu;
+    const reactKeyDiagnostics: string[] = [];
+    try {
+      fireEvent.change(screen.getByRole("searchbox"), {target: {value: "repeated"}});
 
-    fireEvent.change(screen.getByRole("searchbox", {name: "Search owner console"}), {
-      target: {value: "Front"},
-    });
+      expect(await screen.findByRole("button", {
+        name: `${repeatedLabel} Alpha result`,
+      })).toBeVisible();
+      expect(screen.getByRole("button", {
+        name: `${repeatedLabel} Beta result`,
+      })).toBeVisible();
+      expect(screen.getAllByText(repeatedLabel)).toHaveLength(2);
 
-    await waitFor(() => {
-      expect(searchOwnerConsole).toHaveBeenCalledWith("Front", 8);
-    });
-    expect(await screen.findByText("Front camera")).toBeVisible();
-    fireEvent.click(screen.getByRole("button", {name: "Front camera Recorder status"}));
-    expect(screen.getByRole("heading", {name: "Privacy & access"})).toBeVisible();
+      for (const arguments_ of consoleError.mock.calls) {
+        const message = arguments_.map(String).join(" ");
+        if (reactKeyDiagnostic.test(message)) {
+          reactKeyDiagnostics.push(message);
+        }
+      }
+    } finally {
+      consoleError.mockRestore();
+    }
+    expect(reactKeyDiagnostics).toHaveLength(0);
   });
 
+  it.each([
+    ["en", "Searching the owner console…", "No matches found."],
+    ["hi", "मालिक कंसोल में खोज की जा रही है…", "कोई मिलान नहीं मिला।"],
+  ] as const)(
+    "renders truthful pending and empty owner-search copy in %s",
+    async (locale, pendingCopy, emptyCopy) => {
+      const request = deferred<OwnerSearchView>();
+      const searchOwnerConsole = vi.fn(() => request.promise);
+
+      render(
+        <App
+          adminClient={{
+            isAuthenticated: vi.fn(() => true),
+            read: neverRead(),
+            searchOwnerConsole,
+          }}
+          initialCapabilities={readOnlyCapabilities()}
+          locale={locale}
+        />,
+      );
+      const searchbox = screen.getByRole("searchbox");
+      const searchResultsId = searchbox.getAttribute("aria-controls");
+      if (searchResultsId === null) {
+        throw new Error("owner searchbox must identify its result container");
+      }
+      const getSearchStatus = () => {
+        const status = document.getElementById(searchResultsId);
+        if (status === null) {
+          throw new Error("owner search result container is missing");
+        }
+        expect(status).toHaveAttribute("role", "status");
+        return status;
+      };
+      fireEvent.change(searchbox, {target: {value: "none"}});
+
+      await waitFor(() => {
+        expect(getSearchStatus().textContent).toBe(pendingCopy);
+      });
+      expect(getSearchStatus().textContent).not.toMatch(/devices?|डिवाइस/iu);
+
+      await act(async () => {
+        request.resolve({query: "none", results: [], truncated: false});
+      });
+
+      await waitFor(() => {
+        expect(getSearchStatus().textContent).toBe(emptyCopy);
+      });
+      expect(getSearchStatus().textContent).not.toMatch(/devices?|डिवाइस/iu);
+    },
+  );
+
   it("keeps a valid monthly budget visible when the provider read fails", async () => {
     render(<App adminClient={unavailableAdminClient()}
       initialManagementViews={{budget: ownerBudgetView()}} />);
```

## apps/admin/src/i18n.ts

```diff
--- .superpowers/sdd/owner-search-before/apps/admin/src/i18n.ts	2026-09-22 20:42:56
+++ apps/admin/src/i18n.ts	2026-09-22 21:20:29
@@ -504,8 +504,8 @@
   "shell.route": "Route",
   "shell.routeOrigin": "Route origin",
   "shell.search": "Search owner console",
-  "shell.searchEmpty": "No owner records or devices matched.",
-  "shell.searchPending": "Searching owner records and devices...",
+  "shell.searchEmpty": "No matches found.",
+  "shell.searchPending": "Searching the owner console…",
   "shell.searchResults": "Owner search results",
   "shell.searchUnavailable": "Owner search is unavailable.",
   "shell.session": "Session",
@@ -1058,8 +1058,8 @@
   "shell.route": "रूट",
   "shell.routeOrigin": "रूट origin",
   "shell.search": "मालिक कंसोल खोजें",
-  "shell.searchEmpty": "कोई मालिक रिकॉर्ड या डिवाइस मेल नहीं हुआ।",
-  "shell.searchPending": "मालिक रिकॉर्ड और डिवाइस खोजे जा रहे हैं...",
+  "shell.searchEmpty": "कोई मिलान नहीं मिला।",
+  "shell.searchPending": "मालिक कंसोल में खोज की जा रही है…",
   "shell.searchResults": "मालिक खोज परिणाम",
   "shell.searchUnavailable": "मालिक खोज अनुपलब्ध है।",
   "shell.session": "सत्र",
```

## apps/admin/src/i18n.test.ts

```diff
--- .superpowers/sdd/owner-search-before/apps/admin/src/i18n.test.ts	2026-09-22 20:42:57
+++ apps/admin/src/i18n.test.ts	2026-09-22 21:18:56
@@ -209,6 +209,41 @@
     );
   });
 
+  it("provides exact corpus-neutral owner-search state copy with locale parity", () => {
+    const searchStateKeys = [
+      "shell.searchEmpty",
+      "shell.searchPending",
+    ] as const;
+    const expected = {
+      en: {
+        "shell.searchEmpty": "No matches found.",
+        "shell.searchPending": "Searching the owner console…",
+      },
+      hi: {
+        "shell.searchEmpty": "कोई मिलान नहीं मिला।",
+        "shell.searchPending": "मालिक कंसोल में खोज की जा रही है…",
+      },
+    } as const satisfies Record<
+      Locale,
+      Record<(typeof searchStateKeys)[number], string>
+    >;
+
+    expect(Object.keys(expected.hi).sort()).toEqual([...searchStateKeys].sort());
+    for (const locale of locales) {
+      expect(
+        searchStateKeys.filter((key) => Object.hasOwn(messages[locale], key)),
+        `${locale} owner-search state key parity`,
+      ).toEqual(searchStateKeys);
+      for (const key of searchStateKeys) {
+        const value = messages[locale][key];
+        expect(value, `${locale}.${key}`).toBe(
+          expected[locale][key],
+        );
+        expect(value, `${locale}.${key}`).not.toMatch(/devices?|डिवाइस/iu);
+      }
+    }
+  });
+
   it("provides truthful English and Hindi consent disclosure language", () => {
     const expected = {
       en: {
```

## tests/e2e/admin-a11y-localization.spec.ts

```diff
--- .superpowers/sdd/owner-search-before/tests/e2e/admin-a11y-localization.spec.ts	2026-09-22 20:42:58
+++ tests/e2e/admin-a11y-localization.spec.ts	2026-09-22 21:21:36
@@ -191,12 +191,19 @@
         query,
         results: [
           {
-            description: "Shared display projection",
-            kind: "device",
-            label: "Reachy कैमरा",
-            result_id: "device:shared-display",
+            description: null,
+            kind: "route",
+            label: "Privacy & access",
+            result_id: "route:privacy-access",
             target_route: "privacy-access",
           },
+          {
+            description: null,
+            kind: "owner_record",
+            label: "शालिनी e\u0301 🌻",
+            result_id: "owner_record:profile:00000000-0000-4000-8000-000000000001",
+            target_route: "people-identity",
+          },
         ],
         truncated: false,
       }) satisfies OwnerSearchView,
@@ -208,17 +215,25 @@
   const searchBox = page.getByRole("searchbox", {
     name: /Search owner console|मालिक कंसोल खोजें/u,
   });
-  await searchBox.fill("Reachy कैमरा");
+  await searchBox.fill("गोपनीयता");
   const resultButton = page.getByRole("button", {
-    name: /Reachy कैमरा\s*Shared display projection/u,
+    exact: true,
+    name: labels.hi.routeHeadings["privacy-access"],
   });
+  const profileLabel = "शालिनी e\u0301 🌻";
+  const profileResultButton = page.getByRole("button", {
+    exact: true,
+    name: profileLabel,
+  });
 
   await expect(resultButton).toBeVisible();
+  await expect(profileResultButton).toBeVisible();
+  await expect(profileResultButton).toHaveText(profileLabel);
+  expect(await profileResultButton.textContent()).toBe(profileLabel);
+  expect(await profileResultButton.textContent()).not.toBe(profileLabel.normalize("NFC"));
+  await expect(page.getByText("Privacy & access", {exact: true})).toHaveCount(0);
   await expectNoHorizontalPageOverflow(page);
-  await expect(page.locator(".owner-workspace")).toContainText("Reachy कैमरा");
-  await expect(page.locator(".owner-workspace")).toContainText(
-    "Shared display projection",
-  );
+  await expectNoAxeViolations(page);
   await page.keyboard.press("Tab");
   await expect(resultButton).toBeFocused();
   await page.keyboard.press("Enter");
```

