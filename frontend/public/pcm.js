class Mic extends AudioWorkletProcessor {
  buffer = new Int16Array(640);
  index = 0;
  process(inputs) {
    for (const v of inputs[0][0] || []) {
      this.buffer[this.index++] = Math.round(
        Math.max(-1, Math.min(1, v)) * 32767,
      );
      if (this.index === 640) {
        this.port.postMessage(this.buffer.slice().buffer);
        this.index = 0;
      }
    }
    return true;
  }
}
registerProcessor("pcm", Mic);
