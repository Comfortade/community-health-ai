import { expect, test, type Page } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import { join } from "node:path";

const api = process.env.CHAI_TEST_API_URL ?? "http://127.0.0.1:8765";
const screenshotDir = "../docs/images";

async function savePublicDemoScreenshot(
  page: Page,
  projectName: string,
  filename: string,
  fullPage = true,
) {
  if (projectName !== "desktop-chrome") return;
  await mkdir(screenshotDir, { recursive: true });
  await page.screenshot({ path: join(screenshotDir, filename), fullPage });
}

async function signIn(page: Page, role: "patient" | "clinician" | "facility") {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Welcome" })).toBeVisible();
  if (role === "patient") {
    await page.getByLabel("First name or preferred name (required)").fill("Ama");
    await page.getByLabel("Age range or preference (required)").selectOption("age_30_39");
    await page.getByLabel("Preferred language").selectOption("pcm");
    await page.getByRole("button", { name: "Continue", exact: true }).click();
    await expect(page.getByRole("heading", { name: "How we fit help you today?" })).toBeVisible();
    return;
  }
  await page.getByRole("button", { name: "Healthcare professional sign in" }).click();
  await page.getByLabel("Professional portal").selectOption(role);
  const credential = role === "clinician"
    ? process.env.CHAI_TEST_CLINICIAN_TOKEN
    : process.env.CHAI_TEST_FACILITY_TOKEN;
  if (!credential) throw new Error(`CHAI_TEST_${role.toUpperCase()}_TOKEN is required for browser tests`);
  await page.getByLabel("Professional demo credential").fill(credential);
  await page.getByRole("button", { name: "Continue", exact: true }).click();
}

function syntheticWav(): Buffer {
  const samples = 16_000;
  const dataSize = samples * 2;
  const wav = Buffer.alloc(44 + dataSize);
  wav.write("RIFF", 0); wav.writeUInt32LE(36 + dataSize, 4); wav.write("WAVEfmt ", 8);
  wav.writeUInt32LE(16, 16); wav.writeUInt16LE(1, 20); wav.writeUInt16LE(1, 22);
  wav.writeUInt32LE(16_000, 24); wav.writeUInt32LE(32_000, 28);
  wav.writeUInt16LE(2, 32); wav.writeUInt16LE(16, 34); wav.write("data", 36);
  wav.writeUInt32LE(dataSize, 40);
  for (let index = 0; index < samples; index += 1) {
    wav.writeInt16LE(Math.round(Math.sin((2 * Math.PI * 220 * index) / 16_000) * 500), 44 + index * 2);
  }
  return wav;
}

function syntheticPng(): Buffer {
  return Buffer.from(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/l8sAAAAASUVORK5CYII=",
    "base64",
  );
}

test("guest patient journey, professional review, consented referral and updates", async ({ browser }, testInfo) => {
  const patient = await browser.newPage();
  const clinician = await browser.newPage();
  const facility = await browser.newPage();
  const complaint = `Synthetic demo wrist report ${testInfo.project.name}`;
  const browserErrors: string[] = [];
  for (const page of [patient, clinician, facility]) {
    page.on("pageerror", (error) => browserErrors.push(error.message));
    await page.route("https://*.tile.openstreetmap.org/**", (route) => route.abort());
  }
  try {
    await patient.goto("/");
    await expect(patient.getByRole("heading", { name: "Welcome" })).toBeVisible();
    await savePublicDemoScreenshot(patient, testInfo.project.name, "patient-welcome.png");
    await signIn(patient, "patient");
    await patient.getByLabel("Tell us wetin dey worry you.").fill(complaint);
    await patient.getByLabel("Choose photo or audio").setInputFiles([
      { name: "synthetic-speech.wav", mimeType: "audio/wav", buffer: syntheticWav() },
      { name: "synthetic-shape.png", mimeType: "image/png", buffer: syntheticPng() },
    ]);
    await savePublicDemoScreenshot(patient, testInfo.project.name, "multimodal-intake.png");
    await patient.getByText("Show where you feel it (optional)").click();
    await expect(patient.getByRole("img", { name: "Original front view of a human body" })).toBeVisible();
    await expect(patient.getByRole("img", { name: "Original back view of a human body" })).toBeVisible();
    await patient.locator("#body-selector").getByRole("checkbox", { name: "Left wrist" }).check();

    const caseResponse = patient.waitForResponse((response) =>
      response.url() === `${api}/api/v1/cases` && response.request().method() === "POST",
    );
    await patient.getByRole("button", { name: "Continue", exact: true }).click();
    const caseId = (await (await caseResponse).json()).id as string;
    await expect(patient.getByRole("status")).toContainText("Mock transcript");
    await expect(patient.getByLabel("Review and correct the transcript")).toBeVisible();
    await patient.getByLabel("Review and correct the transcript").fill("My wrist dey pain me after I fall.");
    await patient.getByRole("button", { name: "Confirm transcript and continue" }).click();

    await expect(patient.getByLabel(/Which body part/)).toHaveCount(0);
    await patient.getByLabel(/When did this begin/).fill("this morning");
    await patient.getByRole("button", { name: "Save clarification" }).click();
    await expect(patient.getByRole("heading", { name: "Your summary" })).toBeVisible();
    await expect(patient.getByText("Clinical urgency: Unassessed")).toBeVisible();
    await expect(patient.getByRole("heading", { name: "Photo observations" })).toBeVisible();
    await savePublicDemoScreenshot(patient, testInfo.project.name, "assessment-summary.png");

    const unauthorized = await patient.request.get(`${api}/api/v1/professional/cases/${caseId}`);
    expect(unauthorized.status()).toBe(403);
    await patient.getByLabel(/I consent to sharing this case/).check();
    await patient.getByLabel(/I consent to using this location/).check();
    await patient.getByLabel("Latitude").fill("6.5244");
    await patient.getByLabel("Longitude").fill("3.3792");
    await patient.getByLabel("This is a synthetic demonstration location.").check();
    await patient.getByRole("button", { name: "Find a demonstration facility" }).click();
    await expect(patient.getByRole("heading", { name: "Places to get care" })).toBeVisible();
    await expect(patient.getByText("Fictional Mainland Community Clinic")).toBeVisible();
    await savePublicDemoScreenshot(patient, testInfo.project.name, "facility-map.png");

    const referralAction = patient.getByRole("button", { name: "Create simulated referral" }).first();
    await expect(referralAction).toBeDisabled();
    await signIn(clinician, "clinician");
    await expect(clinician.getByRole("heading", { name: "Case dashboard" })).toBeVisible();
    await expect(clinician.getByRole("button", { name: new RegExp(complaint) })).toBeVisible();
    await savePublicDemoScreenshot(clinician, testInfo.project.name, "professional-dashboard.png");
    await clinician.getByRole("button", { name: new RegExp(complaint) }).click();
    await expect(clinician.getByRole("heading", { name: "Evidence and source provenance" })).toBeVisible();
    await clinician.getByLabel("Confirmed clinical urgency").selectOption("urgent");
    await clinician.getByRole("button", { name: "Save clinical review" }).click();
    await expect(clinician.getByRole("status")).toContainText("Professional review saved");
    await patient.getByRole("button", { name: "Refresh professional review" }).click();
    await expect(referralAction).toBeEnabled();

    const referralResponse = patient.waitForResponse((response) =>
      response.url() === `${api}/api/v1/cases/${caseId}/referrals` && response.request().method() === "POST",
    );
    await patient.getByRole("button", { name: "Create simulated referral" }).first().click();
    const referral = await (await referralResponse).json() as { id: string };
    await expect(patient.getByText(/Referral: pending/)).toBeVisible();

    await signIn(facility, "facility");
    await expect(facility.getByRole("heading", { name: "Case dashboard" })).toBeVisible();
    await facility.getByRole("button", { name: new RegExp(complaint) }).click();
    await facility.getByRole("button", { name: "Accept referral" }).click();
    await expect(facility.getByText(/Referral status: accepted/)).toBeVisible();
    await patient.getByRole("button", { name: "Confirm I am en route" }).click();
    await expect(facility.getByRole("button", { name: "Confirm patient arrived" })).toBeVisible();
    await facility.getByRole("button", { name: "Confirm patient arrived" }).click();
    await expect(patient.getByText(/Journey: arrived/)).toBeVisible();
    await facility.getByRole("button", { name: "Confirm admission" }).click();
    await expect(patient.getByText(/Journey: admitted/)).toBeVisible();
    expect(browserErrors).toEqual([]);
    expect(await patient.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  } finally {
    await Promise.all([patient.close(), clinician.close(), facility.close()]);
  }
});

test("guest intake reports backend errors accessibly", async ({ page }) => {
  await page.goto("/");
  await page.route(`${api}/api/v1/guest-sessions`, (route) => route.abort());
  await page.getByRole("heading", { name: "Welcome" }).waitFor();
  await page.getByRole("button", { name: "Continue", exact: true }).click();
  await expect(page.getByRole("alert")).toBeVisible();
});

test("professional login requires an explicitly configured credential", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("heading", { name: "Welcome" }).waitFor();
  await page.getByRole("button", { name: "Healthcare professional sign in" }).click();
  const credential = page.getByLabel("Professional demo credential");
  await expect(credential).toHaveValue("");
  await expect(credential).toHaveAttribute("type", "password");
  await page.getByRole("button", { name: "Continue", exact: true }).click();
  await expect(page.getByRole("alert")).toContainText("Enter a professional demo credential");
  await expect(page.getByRole("heading", { name: "Welcome" })).toBeVisible();
});

test("guest intake exposes its pending session state", async ({ page }) => {
  await page.goto("/");
  await page.route(`${api}/api/v1/guest-sessions`, async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 700));
    await route.continue();
  });
  await page.getByRole("heading", { name: "Welcome" }).waitFor();
  await page.getByLabel("First name or preferred name (required)").fill("Synthetic guest");
  await page.getByLabel("Age range or preference (required)").selectOption("age_30_39");
  await page.getByRole("button", { name: "Continue", exact: true }).click();
  await expect(page.getByRole("button", { name: "Starting…" })).toBeDisabled();
  await expect(page.getByRole("heading", { name: "How can we help you today?" })).toBeVisible();
});
