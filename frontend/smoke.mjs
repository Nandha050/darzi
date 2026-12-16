import { chromium } from "playwright-core";
import assert from "node:assert/strict";
const browser = await chromium.launch({ channel: "msedge" });
try {
  const p = await browser.newPage();
  p.setDefaultTimeout(4500);
  p.on("pageerror", (e) => console.error(e));
  await p.route("**/api/**", async (route) => {
    const url = new URL(route.request().url());
    url.host = "127.0.0.1:8011";
    await route.fulfill({ response: await route.fetch({ url: url.href }) });
  });
  const button = (name) => p.getByRole("button", { name, exact: true }).click();
  const field = (name, val) => p.getByLabel(name, { exact: true }).fill(val);
  const name = "Test " + Date.now();
  await p.goto("http://localhost:5173");
  await button("Start speaking");
  await p.getByText(/GEMINI_API_KEY/).waitFor();
  await button("New order");
  await field("Name", name);
  await field("Delivery", "2027-01-05");
  await field("Total", "1500");
  await field("Advance", "500");
  await button("Add measurement");
  await p.getByLabel("Unit").selectOption("in");
  await p.getByPlaceholder("Measurement").fill("chest");
  await p.getByPlaceholder("0", { exact: true }).fill("38");
  await button("Add garment");
  await p.getByLabel("Garment").last().selectOption("pant");
  await button("Review");
  await button("Confirm");
  await p.getByText("Saved").waitFor();
  await p.reload();
  await p.locator(".row").filter({ hasText: name }).first().click();
  await button("Edit");
  await p.getByPlaceholder("0", { exact: true }).fill("40");
  await button("Review");
  await button("Confirm");
  await p.getByText("40 in").waitFor();
  await button("Record payment");
  await field("Record payment", "300");
  await button("Review");
  await button("Confirm");
  await p.getByText("Saved").waitFor();
  await p.locator("article").getByText("₹700", { exact: true }).waitFor();
  await p.reload();
  await p.setViewportSize({ width: 375, height: 812 });
  await p.getByLabel("Language").selectOption("te");
  await p.getByText("కొత్త ఆర్డర్", { exact: true }).waitFor();
  assert(
    await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
  );
  console.log("Browser rehearsal passed");
} finally {
  await browser.close();
}
