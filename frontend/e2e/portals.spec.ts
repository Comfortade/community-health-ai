import { expect, test, type Page } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import { join } from "node:path";

const api = process.env.CHAI_TEST_API_URL ?? "http://127.0.0.1:8765";
const screenshotDir = "./test-results/screenshots";

async function signIn(page: Page, role: "patient" | "clinician" | "facility") {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Welcome" })).toBeVisible();
  await expect(page.getByLabel("Portal")).toBeVisible();
  await page.getByLabel("Portal").selectOption(role);
  await page.getByRole("button", { name: "Continue to demo" }).click();
}

function syntheticWav(): Buffer {
  const samples = 1_600;
  const dataSize = samples * 2;
  const wav = Buffer.alloc(44 + dataSize);
  wav.write("RIFF", 0);
  wav.writeUInt32LE(36 + dataSize, 4);
  wav.write("WAVEfmt ", 8);
  wav.writeUInt32LE(16, 16);
  wav.writeUInt16LE(1, 20);
  wav.writeUInt16LE(1, 22);
  wav.writeUInt32LE(16_000, 24);
  wav.writeUInt32LE(32_000, 28);
  wav.writeUInt16LE(2, 32);
  wav.writeUInt16LE(16, 34);
  wav.write("data", 36);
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

test("patient, clinician and facility portals complete a simulated referral", async ({ browser }, testInfo) => {
  const patient = await browser.newPage();
  const clinician = await browser.newPage();
  const facility = await browser.newPage();
  const complaint = `Synthetic browser wrist report ${testInfo.project.name} ${Date.now()}`;
  const browserErrors: string[] = [];
  for (const page of [patient, clinician, facility]) {
    page.on("pageerror", (error) => browserErrors.push(error.message));
    await page.route("https://*.tile.openstreetmap.org/**", (route) => route.abort());
  }

  try {
    await signIn(patient, "patient");
    await patient.getByRole("button", { name: /Nigerian Pidgin/ }).click();
    await patient.getByRole("button", { name: "Continue", exact: true }).click();
    await expect(patient.getByRole("heading", { name: "Tell us wetin happen" })).toBeVisible();
    await patient.getByLabel("How body dey, and wetin happen?").fill(complaint);
    await patient.getByLabel("Add optional audio or photographs").setInputFiles([
      { name: "synthetic-speech.wav", mimeType: "audio/wav", buffer: syntheticWav() },
      { name: "synthetic-shape.png", mimeType: "image/png", buffer: syntheticPng() },
    ]);
    await expect(patient.getByText("2 file(s) ready for private upload.")).toBeVisible();
    await patient.getByLabel(/Optional transcript text or correction/).fill(
      "My wrist dey pain me after I fall.",
    );
    await expect(patient.getByText("does not run the speech or vision models")).toBeVisible();

    const caseResponse = patient.waitForResponse((response) =>
      response.url() === `${api}/api/v1/cases` && response.request().method() === "POST",
    );
    await patient.getByRole("button", { name: "Save and continue" }).click();
    const caseId = (await (await caseResponse).json()).id as string;
    await expect(patient.getByRole("heading", { name: "Make we clarify" })).toBeVisible();
    await patient.getByLabel("Which body part is affected?").fill("right wrist");
    await patient.getByLabel("What happened just before it began?").fill("I fell while walking");
    await patient.getByLabel("When did it begin?").fill("this morning");
    await patient.getByRole("button", { name: "Save clarification" }).click();
    await expect(patient.getByRole("heading", { name: "Your summary" })).toBeVisible();
    await expect(patient.getByText("Clinical urgency: Unassessed")).toBeVisible();

    const unauthorizedPatientDetail = await patient.request.get(
      `${api}/api/v1/professional/cases/${caseId}`,
      { headers: { Authorization: "Bearer REMOVED_STATIC_DEMO_CREDENTIAL" } },
    );
    expect(unauthorizedPatientDetail.status()).toBe(403);

    await mkdir(screenshotDir, { recursive: true });
    await patient.screenshot({ path: join(screenshotDir, `${testInfo.project.name}-patient-summary.png`), fullPage: true });
    if (testInfo.project.name === "mobile-chrome") {
      const overflow = await patient.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
      expect(overflow).toBe(false);
    }

    await patient.getByLabel(/I consent to sharing this case/).check();
    await patient.getByLabel(/I consent to using the displayed fictional Lagos location/).check();
    await patient.getByRole("button", { name: "Find a demonstration facility" }).click();
    await expect(patient.getByRole("heading", { name: "Find a demo facility" })).toBeVisible();
    await expect(patient.getByText("Fictional Mainland Community Clinic")).toBeVisible();
    const referralResponse = patient.waitForResponse((response) =>
      response.url() === `${api}/api/v1/cases/${caseId}/referrals` && response.request().method() === "POST",
    );
    await patient.getByRole("button", { name: "Create simulated referral" }).first().click();
    const referral = await (await referralResponse).json() as { id: string };
    await expect(patient.getByText(/Referral: pending/)).toBeVisible();

    await signIn(clinician, "clinician");
    await expect(clinician.getByRole("heading", { name: "Case dashboard" })).toBeVisible();
    await expect(clinician.getByText("synthetic case ready for review", { exact: false }).first()).toBeVisible();
    await clinician.getByRole("button", { name: new RegExp(complaint) }).click();
    await expect(clinician.getByRole("heading", { name: "Evidence and source provenance" })).toBeVisible();
    await clinician.screenshot({ path: join(screenshotDir, `${testInfo.project.name}-clinician-case.png`), fullPage: true });
    await expect(clinician.getByText("audio evidence", { exact: false })).toBeVisible();
    await expect(clinician.getByText("image evidence", { exact: false })).toBeVisible();
    await clinician.getByLabel("Confirmed clinical urgency").selectOption("urgent");
    await clinician.getByRole("button", { name: "Save clinical review" }).click();
    await expect(clinician.getByRole("status")).toContainText("Professional review saved");

    await signIn(facility, "facility");
    await expect(facility.getByRole("heading", { name: "Case dashboard" })).toBeVisible();
    await expect(facility.getByText("referral pending", { exact: false }).first()).toBeVisible();
    await facility.getByRole("button", { name: new RegExp(complaint) }).click();
    await facility.getByRole("button", { name: "Accept referral" }).click();
    await expect(facility.getByText(/Referral status: accepted/)).toBeVisible();
    await facility.screenshot({ path: join(screenshotDir, `${testInfo.project.name}-facility-referral.png`), fullPage: true });

    await expect(patient.getByRole("button", { name: "Confirm I am en route" })).toBeVisible();
    await patient.getByRole("button", { name: "Confirm I am en route" }).click();
    await expect(facility.getByRole("button", { name: "Confirm patient arrived" })).toBeVisible();
    await facility.getByRole("button", { name: "Confirm patient arrived" }).click();
    await expect(patient.getByText(/Journey: arrived/)).toBeVisible();
    await facility.getByRole("button", { name: "Confirm admission" }).click();
    await expect(patient.getByText(/Journey: admitted/)).toBeVisible();

    const patientDetailAsFacility = await facility.request.get(`${api}/api/v1/cases/${caseId}`, {
      headers: { Authorization: "Bearer REMOVED_STATIC_DEMO_CREDENTIAL" },
    });
    expect(patientDetailAsFacility.status()).toBe(403);
    expect(browserErrors).toEqual([]);
    expect(await patient.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    expect(await clinician.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  } finally {
    await Promise.all([patient.close(), clinician.close(), facility.close()]);
  }
});

test("patient intake reports failed backend requests accessibly", async ({ page }) => {
  await signIn(page, "patient");
  await page.getByRole("button", { name: "Continue", exact: true }).click();
  await page.getByLabel("How are you feeling, and what happened?").fill("Synthetic test complaint.");
  await page.route(`${api}/api/v1/patients`, (route) => route.abort());
  await page.getByRole("button", { name: "Save and continue" }).click();
  await expect(page.getByRole("alert")).toContainText("Failed to fetch");
});

test("patient intake exposes its pending submission state", async ({ page }) => {
  await signIn(page, "patient");
  await page.getByRole("button", { name: "Continue", exact: true }).click();
  await page.getByLabel("How are you feeling, and what happened?").fill(
    "Synthetic loading-state wrist report.",
  );
  await page.route(`${api}/api/v1/patients`, async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 800));
    await route.continue();
  });
  const save = page.getByRole("button", { name: "Save and continue" });
  await save.click();
  await expect(page.getByRole("button", { name: "Saving…" })).toBeDisabled();
  await expect(page.getByText("Saving your patient-reported text and checking which details you chose to provide.")).toBeVisible();
});
