// Pass a mono WAV saying "Who has a delivery tomorrow? Over." after the greeting.
import { chromium } from "playwright-core";
import { resolve } from "node:path";
import assert from "node:assert/strict";

const wav = resolve(process.argv[2]);
const browser = await chromium.launch({
  channel: "chrome",
  args: [
    "--use-fake-device-for-media-stream",
    "--use-fake-ui-for-media-stream",
    "--use-file-for-fake-audio-capture=" + wav,
    "--mute-audio",
  ],
});
try {
  const p = await browser.newPage();
  const events = [];
  p.on("websocket", (ws) =>
    ws.on("framereceived", (frame) => {
      if (typeof frame.payload === "string")
        events.push(JSON.parse(frame.payload));
    }),
  );
  await p.goto("http://localhost:5173");
  const health = await p.evaluate(async () =>
    (await fetch("/api/health")).json(),
  );
  assert.equal(health.provider, "whisper");
  await p.getByRole("button", { name: "Start speaking" }).click();
  for (let i = 0; i < 450 && !events.some((e) => e.done || e.fatal); i++)
    await p.waitForTimeout(200);
  console.log("Transcript", events.find((e) => e.user)?.user);
  if (process.argv[3] === "order") {
    const record = events.find((e) => e.preview)?.preview;
    assert.equal(record?.balance, "700");
    assert.equal(record.garments[0].measurements.chest, "38");
    await p.getByRole("button", { name: "Cancel", exact: true }).click();
    await p
      .getByRole("button", { name: "Confirm", exact: true })
      .waitFor({ state: "hidden" });
    console.log("Spoken order preview passed. No record saved.");
  } else {
    const report = events.find((e) => e.orders);
    assert.ok(report, "No delivery report received");
    const expected = await p.evaluate(async () =>
      (await fetch("/api/deliveries?period=tomorrow")).json(),
    );
    assert.deepEqual(
      report.orders.map((o) => o.order_id),
      expected.orders.map((o) => o.order_id),
    );
    assert.ok(events.some((e) => e.assistant));
    console.log("Chrome audio to local Whisper to SQLite passed");
  }
  await p.getByRole("button", { name: "End", exact: true }).first().click();
} finally {
  await browser.close();
}
