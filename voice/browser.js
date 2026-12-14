// Hold only the current analyser window. Never record or forward mic samples.
async function openBrowserAudio(mic, lost, signal) {
  const context = new AudioContext()
  let stream, input, frame, output, onVoice
  function stop() {
    if (!output) return
    output.stop()
    output.disconnect()
    output = null
  }
  function close() {
    signal.removeEventListener("abort", close)
    cancelAnimationFrame(frame)
    input?.disconnect()
    for (const track of stream?.getTracks() ?? []) track.stop()
    stop()
    if (context.state !== "closed") context.close()
  }
  try {
    signal.addEventListener("abort", close)
    await context.resume()
    signal.throwIfAborted()
    const meter = context.createAnalyser()
    meter.fftSize = 1024
    const samples = new Float32Array(meter.fftSize)
    let loud = 0
    function listen() {
      meter.getFloatTimeDomainData(samples)
      const power = samples.reduce((sum, x) => sum + x*x, 0) / samples.length
      loud = power > 0.0025 ? loud + 1 : 0
      if (loud === 2) onVoice()
      frame = requestAnimationFrame(listen)
    }
    if (mic) {
      stream = await navigator.mediaDevices.getUserMedia({audio: {echoCancellation: true}})
      signal.throwIfAborted()
      stream.getAudioTracks()[0].onended = lost
      input = context.createMediaStreamSource(stream)
    }
    return {
      stop, close,
      capture(enabled, handler = onVoice) {
        onVoice = handler
        if (!input) return
        cancelAnimationFrame(frame)
        input.disconnect()
        loud = 0
        for (const track of stream.getTracks()) track.enabled = enabled
        if (enabled) {
          input.connect(meter)
          frame = requestAnimationFrame(listen)
        }
      },
      play({pcm, rate}) {
        const bytes = Uint8Array.from(atob(pcm), c => c.charCodeAt(0))
        const data = new Int16Array(bytes.buffer)
        const buffer = context.createBuffer(1, data.length, rate)
        buffer.copyToChannel(Float32Array.from(data, x => x / 32768), 0)
        const source = output = context.createBufferSource()
        source.buffer = buffer
        source.connect(context.destination)
        return new Promise(resolve => {
          source.onended = () => {
            if (output === source) output = null
            source.disconnect()
            resolve()
          }
          source.start()
        })
      }
    }
  } catch (error) {
    close()
    throw error
  }
}
