import {defineConfig, devices} from "@playwright/test";

const useExternalServer = process.env.PLAYWRIGHT_EXTERNAL_SERVER === "1";
const baseURL = process.env.PLAYWRIGHT_BASE_URL ?? "http://127.0.0.1:4173";

export default defineConfig({
  testDir: "../../tests",
  testMatch: ["**/e2e/**/*.spec.ts", "**/ui/**/*.spec.ts", "**/performance/ui/**/*.spec.ts"],
  testIgnore: [
    "**/e2e/ui/subject-*.spec.ts",
    "**/ui/subject-*.spec.ts",
    "**/ui/display-*.spec.ts",
    "**/ui/e2e/display-agent-*.spec.ts",
  ],
  fullyParallel: false,
  workers: 1,
  retries: 0,
  use: {
    baseURL,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    video: "off",
  },
  projects: [{name: "chromium", use: {...devices["Desktop Chrome"]}}],
  ...(useExternalServer
    ? {}
    : {
        webServer: {
          command: "pnpm run dev",
          reuseExistingServer: false,
          timeout: 120_000,
          url: baseURL,
        },
      }),
});
