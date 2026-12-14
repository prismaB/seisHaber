import { chromium, expect } from "@playwright/test";
import { randomBytes } from "node:crypto";
const { ADMIN_EMAIL, ADMIN_PASSWORD } = process.env;
if (!ADMIN_EMAIL || !ADMIN_PASSWORD)
  throw Error("Use an isolated test database with an existing admin");
const browser = await chromium.launch({ channel: "chrome" });
const name = "test" + Date.now(),
  initial = randomBytes(16).toString("hex"),
  next = randomBytes(16).toString("hex");
const url = "http://127.0.0.1:5173";
async function login(page, id, password) {
  await page.goto(url);
  await page.locator("[name=username]").fill(id);
  await page.locator("[name=password]").fill(password);
  await page.getByText("Giriş yap", { exact: true }).click();
}
try {
  const admin = await browser.newPage();
  admin.setDefaultTimeout(5000);
  await login(admin, ADMIN_EMAIL, ADMIN_PASSWORD);
  await admin.locator(".row").first().click();
  await expect(admin.getByText("Haberi aç")).toHaveAttribute(
    "href",
    /^https:\/\/arstechnica.com\//,
  );
  await admin.keyboard.press("Escape");
  await admin.getByText("Kullanıcılar").click();
  await admin.getByText("Ekle").click();
  for (const [key, value] of Object.entries({
    name,
    username: name,
    password: initial,
    clubPosition: "Test",
  }))
    await admin.locator("[name=" + key + "]").fill(value);
  await admin.getByText("Kaydet", { exact: true }).click();
  const row = admin.locator(".row").filter({ hasText: name });
  await row.waitFor();
  const viewer = await browser.newPage();
  viewer.setDefaultTimeout(5000);
  await login(viewer, name, initial);
  await viewer.locator("[name=currentPassword]").fill(initial);
  expect((await viewer.request.get(url + "/api/news")).status()).toBe(403);
  await viewer.locator("[name=newPassword]").fill(next);
  await viewer.getByText("Parolayı kaydet").click();
  await viewer.locator("[name=username]").waitFor();
  await login(viewer, name, next);
  await viewer.locator(".row").first().waitFor();
  expect((await viewer.request.get(url + "/api/users")).status()).toBe(403);
  await row.click();
  admin.once("dialog", (dialog) => dialog.accept());
  await admin.getByText("Devre dışı bırak", { exact: true }).click();
  await expect(row).toContainText("Devre dışı");
  expect((await viewer.request.get(url + "/api/auth/me")).status()).toBe(401);
  console.log(
    "PASS legacy login, article, create, password gate, role, deactivate, revoke",
  );
} finally {
  await browser.close();
}
