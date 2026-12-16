// The browser may use its own cloud recognition service. No Darzi API key is needed.
export function browserSpeech(lang, update, send) {
  const Recognition =
    window.SpeechRecognition || window.webkitSpeechRecognition;
  const locale = lang + "-IN";
  let mic,
    closed = false,
    muted = false,
    busy = false,
    disabled = !Recognition,
    timer,
    pending = "",
    silence,
    failures = 0,
    watchdog;
  const synth = window.speechSynthesis;
  function unavailable(reason) {
    disabled = true;
    update({ speechError: reason, state: "typing" });
  }
  function listen() {
    if (closed || muted || busy) return;
    if (disabled) return unavailable("voiceUnavailable");
    if (mic) return;
    const r = new Recognition();
    mic = r;
    r.lang = locale;
    r.continuous = true;
    r.interimResults = true;
    r.onresult = (e) => {
      if (closed || busy || muted || mic !== r) return;
      let interim = "";
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const result = e.results[i];
        if (result.isFinal) pending += " " + result[0].transcript;
        else interim += result[0].transcript;
      }
      failures = 0;
      update({ interim: pending + " " + interim });
      clearTimeout(silence);
      if (pending.trim() && !interim) silence = setTimeout(() => flush(), 800);
    };
    r.onerror = (e) => {
      if (closed || busy || muted || r !== mic) return;
      if (
        ["not-allowed", "service-not-allowed", "audio-capture"].includes(
          e.error,
        )
      )
        unavailable("permission");
      else if (!["aborted", "no-speech"].includes(e.error) && ++failures >= 2)
        unavailable("voiceUnavailable");
    };
    r.onend = () => {
      if (mic !== r) return;
      mic = null;
      if (!closed && !busy && !muted && !disabled)
        timer = setTimeout(listen, 300);
    };
    try {
      r.start();
      update({ state: "listening" });
    } catch {
      unavailable("voiceUnavailable");
    }
  }
  function flush() {
    if (pending.trim()) send({ fragment: pending.trim() });
    pending = "";
    update({ interim: "" });
  }
  function pause() {
    clearTimeout(timer);
    clearTimeout(silence);
    pending = "";
    const old = mic;
    mic = null;
    old?.abort();
    update({ interim: "" });
  }
  function resume() {
    if (closed) return;
    clearTimeout(watchdog);
    busy = false;
    timer = setTimeout(listen, 250);
  }
  function speak(text, language = lang) {
    busy = true;
    pause();
    if (!synth || !text) return resume();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = language + "-IN";
    const voice = synth
      .getVoices()
      .find((v) => v.lang.replace("_", "-").startsWith(language));
    if (voice) utterance.voice = voice;
    update({ state: "speaking" });
    utterance.onend = utterance.onerror = resume;
    watchdog = setTimeout(resume, 25000);
    synth.speak(utterance);
  }
  return {
    listen,
    flush,
    speak,
    wait() {
      busy = true;
      pause();
      synth?.cancel();
    },
    mute(v) {
      muted = v;
      if (v) pause();
      else listen();
    },
    stop() {
      closed = true;
      pause();
      clearTimeout(watchdog);
      synth?.cancel();
    },
  };
}

// Buffer 40 ms PCM frames with pre-roll, then send one WAV-ready utterance.
export function detector(send, stream, end) {
  let sent = 0;
  let frames = [],
    voiced = 0,
    quiet = 0;
  function reset() {
    sent = 0;
    frames = [];
    voiced = quiet = 0;
  }
  function push(frame) {
    const pcm = new Int16Array(frame);
    let energy = 0;
    for (const v of pcm) energy += v * v;
    frames.push(pcm);
    if (Math.sqrt(energy / pcm.length) > 450) {
      voiced++;
      quiet = 0;
    } else quiet++;
    if (voiced < 3 && frames.length > 9) frames.shift();
    if (quiet > 8 && voiced < 3) voiced = 0;
    if (stream && voiced >= 3 && frames.length - sent >= 3) {
      stream(combine(sent));
      sent = frames.length;
    }
    // Prefer a short pause near Whisper's 30-second limit over splitting a word.
    const nearLimit = frames.length >= 500 && quiet >= 5;
    if (
      voiced >= 3 &&
      (quiet >= (stream ? 14 : 21) || nearLimit || frames.length >= 740)
    ) {
      flush();
    }
  }
  function combine(start) {
    const audio = new Int16Array((frames.length - start) * frames[0].length);
    for (let i = start; i < frames.length; i++)
      audio.set(frames[i], (i - start) * frames[i].length);
    return audio.buffer;
  }
  function flush() {
    if (voiced >= 3) {
      if (stream) {
        if (sent < frames.length) stream(combine(sent));
        end();
      } else send(combine(0));
    }
    reset();
  }
  return { push, reset, flush };
}
