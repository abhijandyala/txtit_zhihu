// Plays the agent's 16-bit PCM (24 kHz) smoothly from a queue. {type:"clear"} empties it at once
// (barge-in). Tells the page when it starts and stops playing.
class PcmPlayer extends AudioWorkletProcessor {
  constructor() {
    super();
    this.queue = [];
    this.offset = 0;
    this.playing = false;
    this.port.onmessage = (e) => {
      const d = e.data || {};
      if (d.type === "audio") {
        const pcm = new Int16Array(d.data);
        const f = new Float32Array(pcm.length);
        for (let i = 0; i < pcm.length; i++) f[i] = pcm[i] / 0x8000;
        this.queue.push(f);
      } else if (d.type === "clear") {
        this.queue = [];
        this.offset = 0;
      }
    };
  }

  process(_inputs, outputs) {
    const out = outputs[0][0];
    let i = 0;
    while (i < out.length && this.queue.length) {
      const head = this.queue[0];
      const take = Math.min(out.length - i, head.length - this.offset);
      out.set(head.subarray(this.offset, this.offset + take), i);
      i += take;
      this.offset += take;
      if (this.offset >= head.length) {
        this.queue.shift();
        this.offset = 0;
      }
    }
    for (; i < out.length; i++) out[i] = 0;
    for (let c = 1; c < outputs[0].length; c++) outputs[0][c].set(out);
    const now = this.queue.length > 0;
    if (now !== this.playing) {
      this.playing = now;
      this.port.postMessage({ type: "playing", value: now });
    }
    return true;
  }
}
registerProcessor("pcm-player", PcmPlayer);
