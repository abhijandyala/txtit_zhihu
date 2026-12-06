// A "talk now" call from the browser: microphone -> backend -> the voice agent -> speakers.
// Audio is 16-bit PCM at 24 kHz both ways over one WebSocket to our own backend (no outside requests).
//
// Barge-in is two-step: the moment your microphone gets loud while the agent is talking, playback stops here
// (instant); the backend's voice detection then confirms it and cuts the agent's turn to what you heard.
import { API, api } from "./api";
import { translate } from "../i18n";

const LOUD = 0.045; // microphone level (RMS, 0..1) that counts as you talking
const LOUD_FRAMES = 3; // ... for 60 ms in a row

function wsUrl(path) {
  const base = API.startsWith("http") ? API.replace(/\/api$/, "") : window.location.origin;
  return base.replace(/^http/, "ws") + path;
}

export class BrowserCall {
  constructor({ onEvent, onState, onLevel } = {}) {
    this.onEvent = onEvent || (() => {});
    this.onState = onState || (() => {});
    this.onLevel = onLevel || (() => {});
    this.state = "idle";
    this.muted = false;
    this.agentPlaying = false;
    this.loudFrames = 0;
  }

  setState(s) {
    this.state = s;
    this.onState(s);
  }

  async start(contactId) {
    this.setState("connecting");
    // Ask for the microphone and start audio inside the click that started the call.
    this.ctx = new AudioContext({ sampleRate: 24000 });
    await this.ctx.resume();
    this.stream = await navigator.mediaDevices.getUserMedia({
      audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
    });
    await this.ctx.audioWorklet.addModule("/worklets/pcm-capture.js");
    await this.ctx.audioWorklet.addModule("/worklets/pcm-player.js");

    const { data: call } = await api.post("/calls", { contact_id: contactId, channel: "browser" });
    this.call = call;

    this.player = new AudioWorkletNode(this.ctx, "pcm-player", { outputChannelCount: [1] });
    this.player.connect(this.ctx.destination);
    this.player.port.onmessage = (e) => {
      if (e.data?.type === "playing") {
        this.agentPlaying = e.data.value;
        this.onEvent({ type: "agent_playing", value: e.data.value });
      }
    };

    this.ws = new WebSocket(wsUrl(call.stream_path));
    this.ws.binaryType = "arraybuffer";
    this.ws.onopen = () => this.setState("live");
    this.ws.onclose = () => this.cleanup("ended");
    this.ws.onerror = () => this.onEvent({ type: "error", message: translate(localStorage.getItem("bridge.lang") || "en", "calls.live.connFailed") });
    this.ws.onmessage = (e) => {
      if (e.data instanceof ArrayBuffer) {
        this.player.port.postMessage({ type: "audio", data: e.data }, [e.data]);
        return;
      }
      let msg;
      try {
        msg = JSON.parse(e.data);
      } catch {
        return;
      }
      if (msg.type === "clear") this.flush();
      if (msg.type === "bye") this.cleanup("ended");
      this.onEvent(msg);
    };

    this.mic = this.ctx.createMediaStreamSource(this.stream);
    this.capture = new AudioWorkletNode(this.ctx, "pcm-capture", { numberOfInputs: 1, numberOfOutputs: 1 });
    const sink = this.ctx.createGain();
    sink.gain.value = 0; // keeps the capture node running without echoing the microphone
    this.mic.connect(this.capture).connect(sink).connect(this.ctx.destination);
    this.capture.port.onmessage = (e) => {
      const { pcm, level } = e.data;
      this.onLevel(this.muted ? 0 : level);
      if (!this.muted && this.agentPlaying) {
        this.loudFrames = level > LOUD ? this.loudFrames + 1 : 0;
        if (this.loudFrames >= LOUD_FRAMES) {
          this.flush();
          this.loudFrames = 0;
        }
      }
      if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(pcm);
    };
    return call;
  }

  flush() {
    this.player?.port.postMessage({ type: "clear" });
  }

  setMuted(value) {
    this.muted = value;
    this.capture?.port.postMessage({ type: "mute", value });
  }

  end() {
    if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify({ type: "end" }));
    // the backend saves the call and closes the socket; close ourselves if it doesn't within 5 s
    setTimeout(() => this.cleanup("ended"), 5000);
  }

  cleanup(state) {
    if (this.state === "ended") return;
    this.stream?.getTracks().forEach((t) => t.stop());
    try {
      this.ws?.close();
    } catch {}
    this.ctx?.close().catch(() => {});
    this.setState(state);
  }
}
