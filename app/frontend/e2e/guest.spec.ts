// The public proof's front door (2026-11-25): one click per role, no password, and the password form still there.
import { expect, test } from "@playwright/test";

const ROLES: [string, RegExp][] = [
  ["Coordinator", /\/ops\/coordinator$/],
  ["Dispatch", /\/ops\/dispatch$/],
  ["Tech", /\/ops\/tech$/],
  ["Controller", /\/ops\/controller$/],
  ["Overview", /\/ops$/],
];

for (const [name, url] of ROLES) {
  test(`a guest signs in as ${name} with one click`, async ({ page }) => {
    await page.goto("/login");
    await expect(page.getByRole("heading", { name: "Choose a role" })).toBeVisible();
    await page.getByRole("button", { name: new RegExp(`^${name}`) }).click();
    await expect(page).toHaveURL(url);
  });
}

test("the password form stays under the guest roles", async ({ page }) => {
  await page.goto("/login");
  await expect(page.getByRole("heading", { name: "Or sign in with a password" })).toBeVisible();
  await expect(page.getByLabel("Email")).toBeVisible();
});

test("two guests in two windows: a request the coordinator sends in reaches the overview live", async ({ browser }) => {
  const coord = await (await browser.newContext()).newPage();
  const exec = await (await browser.newContext()).newPage();
  for (const [p, name] of [[coord, "Coordinator"], [exec, "Overview"]] as const) {
    await p.goto("/login");
    await p.getByRole("button", { name: new RegExp(`^${name}`) }).click();
  }
  await expect(exec).toHaveURL(/\/ops$/);
  await expect(coord).toHaveURL(/\/ops\/coordinator$/);
  await expect(exec.locator(".live")).toHaveText("Live");
  const showing = exec.locator(".showing");
  await expect(showing).toHaveText(/^(\d+) of \1 jobs$/);
  const before = Number((await showing.textContent())?.split(" ")[0]);
  await coord.getByRole("button", { name: "New request" }).click();
  await expect(showing).toHaveText(`${before + 1} of ${before + 1} jobs`, { timeout: 15_000 });
});
