// AudioWorklet: downsample mic input to 16 kHz mono PCM16, post ~40 ms frames (640 samples).
class LiveMic extends AudioWorkletProcessor {
  constructor() {
    super()
    this.ratio = sampleRate / 16000
    this.pos = 0 // fractional read position within the pending input buffer
    this.buf = []
    this.out = new Int16Array(640)
    this.n = 0
    this.level = 0
  }
  process(inputs) {
    const ch = inputs[0] && inputs[0][0]
    if (!ch) return true
    for (let i = 0; i < ch.length; i++) this.buf.push(ch[i])
    // linear interpolation resample
    while (this.pos + 1 < this.buf.length) {
      const i = Math.floor(this.pos), f = this.pos - i
      let s = this.buf[i] * (1 - f) + this.buf[i + 1] * f
      s = Math.max(-1, Math.min(1, s))
      this.out[this.n++] = s < 0 ? s * 0x8000 : s * 0x7fff
      this.pos += this.ratio
      if (this.n === 640) {
        const copy = this.out.slice().buffer
        this.port.postMessage(copy, [copy])
        this.n = 0
      }
    }
    const drop = Math.floor(this.pos)
    if (drop > 0) { this.buf.splice(0, drop); this.pos -= drop }
    return true
  }
}
registerProcessor('live-mic', LiveMic)
