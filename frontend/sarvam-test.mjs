// Opt in to live service usage with fictional audio. Never confirm a preview.
import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { resolve } from "node:path";
const [file, speech = "tenglish", finish = "voice"] = process.argv.slice(2);
if (!file)
  throw Error("Pass a fictional WAV with leading and trailing silence");
const browser = await chromium.launch({
  channel: "chrome",
  args: [
    "--use-fake-device-for-media-stream",
    "--use-fake-ui-for-media-stream",
    "--use-file-for-fake-audio-capture=" + resolve(file),
    "--mute-audio",
  ],
});
try {
  const p = await browser.newPage();
  p.setDefaultTimeout(35000);
  await p.addInitScript(() => {
    const get = navigator.mediaDevices.getUserMedia.bind(
      navigator.mediaDevices,
    );
    navigator.mediaDevices.getUserMedia = async (options) => {
      const stream = await get(options);
      window.track = stream.getAudioTracks()[0];
      return stream;
    };
  });
  const events = [];
  p.on("websocket", (ws) =>
    ws.on("framereceived", (frame) => {
      if (typeof frame.payload === "string")
        events.push(JSON.parse(frame.payload));
      else events.push({ audio: frame.payload.length });
    }),
  );
  await p.goto("http://localhost:5173");
  assert.equal(
    await p.evaluate(
      async () => (await (await fetch("/api/health")).json()).provider,
    ),
    "sarvam",
  );
  await p.getByLabel("Speech", { exact: true }).selectOption(speech);
  const click = (name) => p.getByRole("button", { name, exact: true }).click();
  await click("Start speaking");
  if (finish === "button") {
    await p.waitForTimeout(7200);
    await click("Finish");
  }
  for (let i = 0; i < 250 && !events.some((e) => e.done || e.fatal); i++)
    await p.waitForTimeout(200);
  console.log(
    events.map((e) => e.user || e.speechError || e.fatal || Object.keys(e)[0]),
  );
  assert.equal(await p.evaluate(() => window.track.readyState), "ended");
  assert.equal(events.filter((e) => e.assistant).length, 1);
  assert(events.some((e) => e.audio));
  if (speech === "tenglish") {
    assert(
      !/[\u0900-\u097f\u0c00-\u0c7f]/.test(events.find((e) => e.user).user),
    );
    const o = events.find((e) => e.preview)?.preview;
    assert.equal(o?.balance, "700");
    assert.equal(o.garments[0].measurements.chest, "38");
    assert.equal(events.find((e) => e.assistant).language, "te");
  } else assert(events.some((e) => e.orders));
  await click("Speak again");
  await p.waitForFunction(() => window.track.readyState === "live");
  await click("End");
  assert.equal(await p.evaluate(() => window.track.readyState), "ended");
  console.log("Live speech test passed");
} finally {
  await browser.close();
}
