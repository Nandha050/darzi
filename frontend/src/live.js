import { browserSpeech, detector } from "./speech";
export function start(lang, update) {
  let browser,
    segmented = false,
    local = false,
    waiting = false;
  const vad = detector((audio) => {
    socket.send(audio);
  });
  function send(data) {
    if (closed || socket?.readyState !== 1) return;
    if (data.fragment) {
      socket.send(JSON.stringify(data));
      return;
    }
    if (data.finish) {
      browser?.flush();
      vad.flush();
    }
    browser?.wait();
    waiting = true;
    update({ state: "working" });
    socket.send(JSON.stringify(data));
  }
  let socket,
    ctx,
    stream,
    node,
    next = 0,
    closed = false,
    muted = false;
  const playing = new Set();
  function clear() {
    for (const s of playing) s.stop();
    playing.clear();
    next = 0;
  }
  function stop(error) {
    if (closed) return;
    closed = true;
    browser?.stop();
    if (segmented) window.speechSynthesis?.cancel();
    clear();
    stream?.getTracks().forEach((t) => t.stop());
    node?.disconnect();
    socket?.close();
    ctx?.close();
    update({ state: "idle", fatal: error });
  }
  async function run() {
    try {
      update({ state: "connecting" });
      const health = await fetch("/api/health").then((r) => r.json());
      if (closed) return;
      if (!health.voice) return stop("key");
      local = health.provider === "whisper";
      segmented = local || health.provider === "sarvam";
      if (segmented) update({ browser: true });
      if (health.provider === "browser") {
        browser = browserSpeech(lang, update, send);
        update({ browser: true });
      } else {
        ctx = new AudioContext({ sampleRate: 16000 });
        await ctx.resume();
        try {
          stream = await navigator.mediaDevices.getUserMedia({
            audio: {
              channelCount: 1,
              echoCancellation: true,
              noiseSuppression: true,
            },
          });
        } catch (error) {
          if (!segmented) throw error;
          update({ speechError: "permission", state: "typing" });
        }
        if (closed) {
          stream?.getTracks().forEach((t) => t.stop());
          return;
        }
        if (stream) await ctx.audioWorklet.addModule("/pcm.js");
        if (closed) return;
        if (stream) node = new AudioWorkletNode(ctx, "pcm");
      }
      socket = new WebSocket(
        (location.protocol === "https:" ? "wss://" : "ws://") +
          location.host +
          (browser || segmented ? "/api/assistant?lang=" : "/api/live?lang=") +
          lang,
      );
      socket.binaryType = "arraybuffer";
      socket.onclose = () => stop("connection");
      socket.onerror = () => stop("connection");
      socket.onmessage = ({ data }) => {
        if (closed) return;
        if (typeof data === "string") {
          const event = JSON.parse(data);
          if (event.fatal) return stop(event.fatal);
          if (browser) {
            if (event.empty) browser.speak("");
            if (event.ready) browser.speak(event.greeting, event.language);
            if (event.working) browser.wait();
            update(event);
            if (event.assistant) browser.speak(event.assistant, event.language);
            return;
          }
          if (event.working) {
            waiting = true;
            vad.reset();
          }
          if (
            (event.greeting ||
              event.synthesize ||
              (local && event.assistant)) &&
            window.speechSynthesis
          ) {
            const u = new SpeechSynthesisUtterance(
              event.greeting || event.synthesize || event.assistant,
            );
            u.lang = (event.language || lang) + "-IN";
            const voices = window.speechSynthesis.getVoices();
            const voice =
              voices.find((v) => v.lang.replace("_", "-") === u.lang) ||
              voices.find((v) =>
                v.lang.startsWith((event.language || lang) + "-"),
              );
            if (voice) u.voice = voice;
            update({ state: "speaking" });
            u.onend = u.onerror = () => {
              if (!closed) update({ state: stream ? "listening" : "typing" });
            };
            window.speechSynthesis.speak(u);
          }
          if (event.ready) {
            if (!stream) {
              update({ state: "typing" });
              return;
            }
            ctx.createMediaStreamSource(stream).connect(node);
            node.connect(ctx.destination);
            node.port.onmessage = (e) => {
              if (!muted && socket.readyState === 1) {
                if (!segmented) socket.send(e.data);
                else if (
                  !waiting &&
                  !playing.size &&
                  !window.speechSynthesis?.speaking
                )
                  vad.push(e.data);
              }
            };
            if (!event.greeting || !window.speechSynthesis)
              update({ state: "listening" });
          }
          if (event.interrupt) {
            clear();
            update({ state: "listening" });
          }
          if (event.done) waiting = false;
          if (event.done && !playing.size && !window.speechSynthesis?.speaking)
            update({ state: stream ? "listening" : "typing" });
          update(event);
          return;
        }
        const pcm = new Int16Array(data);
        const b = ctx.createBuffer(1, pcm.length, 24000);
        b.copyToChannel(
          Float32Array.from(pcm, (v) => v / 32768),
          0,
        );
        const s = ctx.createBufferSource();
        s.buffer = b;
        s.connect(ctx.destination);
        next = Math.max(next, ctx.currentTime + 0.025);
        s.start(next);
        next += b.duration;
        playing.add(s);
        update({ state: "speaking" });
        s.onended = () => {
          if (playing.delete(s) && !playing.size && !closed)
            update({ state: "listening" });
        };
      };
    } catch (e) {
      stop(
        ["NotAllowedError", "NotFoundError", "NotReadableError"].includes(
          e.name,
        )
          ? "permission"
          : "connection",
      );
    }
  }
  run();
  return {
    stop: () => stop(),
    mute(value) {
      muted = value;
      browser?.mute(value);
      vad.reset();
      stream?.getAudioTracks().forEach((t) => (t.enabled = !value));
    },
    send,
  };
}
