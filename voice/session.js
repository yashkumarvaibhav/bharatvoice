// A transport opens one endpoint per connection. No DOM or device ownership here.
class VoiceSession {
  constructor(transport, render) {
    this.transport = transport
    this.render = render
    this.language = 'en'
    this.state = 'idle'
    this.turn = 0
  }

  show(state) {
    this.state = state
    this.render(this)
  }

  async connect(mic) {
    if (this.call) this.close()
    const call = this.call = new AbortController()
    this.mic = mic
    this.show('connecting')
    try {
      const endpoint = await this.transport.open(mic, () => {
        if (this.call === call) this.close('lost')
      }, call.signal)
      if (this.call !== call) return endpoint.close()
      this.endpoint = endpoint
      endpoint.capture(mic, () => {
        if (this.call === call && !this.muted) this.interrupt()
      })
      this.greet()
    } catch {
      if (this.call === call) this.close(mic ? 'denied' : 'unavailable')
    }
  }

  cancel() {
    this.turn++
    this.endpoint?.stop()
  }

  async greet() {
    if (!this.endpoint || this.state === 'keypad') return
    this.cancel()
    const current = this.turn
    this.show('preparing')
    try {
      const audio = await this.transport.synthesize(this.language)
      if (current !== this.turn) return
      this.show('speaking')
      await this.endpoint.play(audio)
      if (current === this.turn) this.show('ready')
    } catch {
      if (current === this.turn) {
        this.cancel()
        this.show('fallback')
      }
    }
  }

  select(language) {
    this.language = language
    if (this.endpoint) this.greet()
    else this.show(this.state)
  }

  interrupt() {
    if (!['speaking', 'preparing'].includes(this.state)) return
    this.cancel()
    this.show('interrupted')
  }

  mute() {
    if (!this.endpoint || !this.mic || this.state === 'keypad') return
    this.muted = !this.muted
    this.endpoint.capture(!this.muted)
    this.show(this.state)
  }

  keypad() {
    if (!this.endpoint) return
    const opening = this.state !== 'keypad'
    this.cancel()
    this.endpoint.capture(!opening && this.mic && !this.muted)
    this.show(opening ? 'keypad' : 'ready')
  }

  close(state = 'ended') {
    this.call?.abort()
    this.call = null
    this.cancel()
    this.endpoint?.close()
    this.endpoint = null
    this.muted = false
    this.mic = false
    this.show(state)
  }
}
