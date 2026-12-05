// Microphone -> 16-bit PCM frames of 20 ms (480 samples at 24 kHz; the AudioContext runs at 24 kHz).
// Posts each frame's ArrayBuffer to the page, plus a rough level for the "you're speaking" light.
class PcmCapture extends AudioWorkletProcessor {
  constructor() {
    super();
    this.frame = 480;
    this.buf = new Int16Array(this.frame);
    this.n = 0;
    this.muted = false;
    this.sum = 0;
    this.port.onmessage = (e) => {
      if (e.data && e.data.type === "mute") this.muted = !!e.data.value;
    };
  }

  process(inputs) {
    const ch = inputs[0] && inputs[0][0];
    if (!ch) return true;
    for (let i = 0; i < ch.length; i++) {
      const s = this.muted ? 0 : Math.max(-1, Math.min(1, ch[i]));
      this.sum += s * s;
      this.buf[this.n++] = s < 0 ? s * 0x8000 : s * 0x7fff;
      if (this.n === this.frame) {
        const level = Math.sqrt(this.sum / this.frame);
        this.port.postMessage({ pcm: this.buf.buffer, level }, [this.buf.buffer]);
        this.buf = new Int16Array(this.frame);
        this.n = 0;
        this.sum = 0;
      }
    }
    return true;
  }
}
registerProcessor("pcm-capture", PcmCapture);
