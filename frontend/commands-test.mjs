import { chromium } from "playwright-core";
import assert from "node:assert/strict";
const browser = await chromium.launch({ channel: "msedge" });
try {
  const p = await browser.newPage();
  await p.route("**/api/health", (route) =>
    route.fulfill({ json: { voice: true, provider: "browser" } }),
  );
  p.setDefaultTimeout(65000);
  const failures = [];
  p.on("pageerror", (e) => failures.push(e.message));
  // Real WebSocket and SQLite, simulated speech events. Never commit to the shop.
  await p.addInitScript(() => {
    window.SpeechRecognition = class {
      start() {
        window.recognizer = this;
      }
      abort() {
        window.recognizer = null;
      }
    };
    Object.defineProperty(window, "speechSynthesis", {
      value: {
        getVoices: () => [],
        cancel() {},
        speak(u) {
          window.reply = u.text;
          u.onend();
        },
      },
    });
  });
  await p.goto("http://localhost:5173");
  await p.getByRole("button", { name: "Start speaking" }).click();
  const speak = async (text) => {
    await p.waitForFunction(() => !!window.recognizer);
    await p.evaluate((t) => {
      const phrase = [{ transcript: t }];
      phrase.isFinal = true;
      window.recognizer.onresult({ resultIndex: 0, results: [phrase] });
    }, text);
  };
  await speak(
    "New order for Demo Tester, one shirt, chest 38 inches, total 900, advance 200, delivery tomorrow",
  );
  await p
    .getByText(/New order for Demo Tester/)
    .first()
    .waitFor();
  await p.waitForTimeout(1500);
  assert.equal(await p.evaluate(() => window.reply), "Start talking.");
  assert.equal(
    await p.getByRole("button", { name: "Confirm", exact: true }).count(),
    0,
  );
  await speak("over");
  await p.getByRole("button", { name: "Confirm", exact: true }).waitFor();
  assert.match(await p.evaluate(() => window.reply), /700/);
  await p.getByRole("button", { name: "Speak again", exact: true }).click();
  await speak("cancel");
  await p.getByText("Cancelled", { exact: false }).waitFor();
  await p.getByLabel("Type a command").fill("Show Ravi’s measurements");
  await p.getByRole("button", { name: "Send" }).click();
  await p.getByText("38 in", { exact: true }).first().waitFor();
  await p.getByRole("button", { name: "End", exact: true }).first().click();
  assert.deepEqual(failures, []);
  console.log(
    "Recognition event, spoken reply, cancellation and typed lookup passed",
  );
} finally {
  await browser.close();
}
