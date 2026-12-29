import { defineConfig } from "@playwright/test";

const desktop = { width: 1365, height: 900 };
const mobile = { width: 390, height: 844 };
const extraBrowserProjects = process.env.PLAYWRIGHT_EXTRA_BROWSERS === "1"
  ? [
      { name: "firefox-desktop", use: { browserName: "firefox" as const, viewport: desktop } },
      { name: "webkit-desktop", use: { browserName: "webkit" as const, viewport: desktop } },
    ]
  : [];

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  timeout: 45_000,
  expect: { timeout: 8_000 },
  reporter: [["list"], ["html", { open: "never" }]],
  outputDir: "./test-results",
  use: {
    baseURL: process.env.PLAYWRIGHT_BASE_URL ?? "http://127.0.0.1:5173",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    { name: "desktop-chrome", use: { browserName: "chromium", channel: "chrome", viewport: desktop } },
    { name: "mobile-chrome", use: { browserName: "chromium", channel: "chrome", viewport: mobile, isMobile: true, hasTouch: true } },
    ...extraBrowserProjects,
  ],
});
