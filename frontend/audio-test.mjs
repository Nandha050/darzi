// Offline transport test only. Never uses a physical microphone or a cloud key.
import { chromium } from "playwright-core";
import assert from "node:assert/strict";
const browser = await chromium.launch({
  channel: "msedge",
  args: [
    "--use-fake-device-for-media-stream",
    "--use-fake-ui-for-media-stream",
  ],
});
try {
  const p = await browser.newPage();
  p.setDefaultTimeout(6000);
  await p.addInitScript(() => {
    const get = navigator.mediaDevices.getUserMedia.bind(
      navigator.mediaDevices,
    );
    navigator.mediaDevices.getUserMedia = async (opts) => {
      const s = await get(opts);
      window.track = s.getAudioTracks()[0];
      return s;
    };
  });
  await p.route("**/api/health", (r) => r.fulfill({ json: { voice: true } }));
  let count = 0,
    socket;
  await p.routeWebSocket("**/api/live*", (ws) => {
    socket = ws;
    ws.onMessage((data) => {
      assert.equal(data.length, 1280);
      if (++count === 1) ws.send(Buffer.alloc(96000));
    });
    ws.send(JSON.stringify({ ready: true }));
  });
  await p.goto("http://localhost:5173");
  const click = (name) =>
    p.getByRole("button", { name, exact: true }).first().click();
  await click("Start speaking");
  await p.getByRole("heading", { name: /speaking/i }).waitFor();
  socket.send(JSON.stringify({ interrupt: true }));
  await p.getByRole("heading", { name: /listening/i }).waitFor();
  await click("Mute");
  await p.waitForTimeout(200);
  const paused = count;
  await p.waitForTimeout(250);
  assert.equal(paused, count);
  await click("Unmute");
  await p.waitForTimeout(350);
  assert(count > paused);
  await click("End");
  assert.equal(await p.evaluate(() => window.track.readyState), "ended");
  console.log(
    "AudioWorklet, playback, interrupt, mute, resume and shutdown passed",
  );
} finally {
  await browser.close();
}
