// The AudioContext resamples the microphone to 16 kHz.
class Mic extends AudioWorkletProcessor {
  constructor() {
    super()
    this.samples = new Int16Array(1600)
    this.pos = 0
  }
  process(inputs) {
    for (const value of inputs[0][0] || []) {
      this.samples[this.pos++] = Math.min(32767, Math.max(-32768, value * 32768))
      if (this.pos === this.samples.length) {
        this.port.postMessage(this.samples)
        this.pos = 0
      }
    }
    return true
  }
}
registerProcessor('pcm16', Mic)
