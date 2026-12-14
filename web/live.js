window.liveMode = true
// Loaded only on the loopback page. The file replay never opens a socket.
const live = {
  async open(mic, lost, signal) {
    const context = new AudioContext({sampleRate:16000})
    const socket = new WebSocket('ws://' + location.host + '/call')
    socket.binaryType = 'arraybuffer'
    const sources = new Set()
    let lastSpeech, meaningful = false
    let stream, input, node, next = 0, accepting = false, finished = false
    function send(action, value, cursor) {
      if (socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify({action,value,cursor}))
    }
    function stop() {
      accepting = false
      next = 0
      for (const s of sources) {
        s.stop()
        s.disconnect()
      }
      sources.clear()
    }
    function close() {
      stop()
      node?.disconnect()
      input?.disconnect()
      for (const t of stream?.getTracks() || []) t.stop()
      socket.close()
      if (context.state !== 'closed') context.close()
    }
    signal.addEventListener('abort', close, {once:true})
    const ready = new Promise((resolve,reject) => {
      socket.onopen = resolve
      socket.onerror = reject
    })
    socket.onclose = () => { if (!signal.aborted) session.close('unavailable') }
    await Promise.all([context.resume(),ready,context.audioWorklet.addModule('/web/pcm.js')])
    if (mic) {
      stream = await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,channelCount:1}})
      if (signal.aborted) {close(); throw Error()}
      stream.getAudioTracks()[0].onended = lost
      input = context.createMediaStreamSource(stream)
    }
    function settled() {
      if (finished && !sources.size && accepting && session.state === 'speaking') session.show('ready')
    }
    socket.onmessage = ({data}) => {
      if (signal.aborted) return
      if (data instanceof ArrayBuffer) {
        if (!accepting) return
        const pcm = new Int16Array(data)
        const buffer = context.createBuffer(1,pcm.length,16000)
        buffer.copyToChannel(Float32Array.from(pcm,x=>x/32768),0)
        const source = context.createBufferSource()
        source.buffer = buffer
        source.connect(context.destination)
        sources.add(source)
        source.onended = () => { sources.delete(source); source.disconnect(); settled() }
        next = Math.max(next,context.currentTime)
        if (meaningful && lastSpeech) {
          performance.measure('end-of-speech-to-reply', {start:lastSpeech, end:performance.now()+1000*(next-context.currentTime)})
          meaningful = false
          lastSpeech = null
        }
        source.start(next)
        next += buffer.duration
        if (session.state !== 'keypad' && session.state !== 'speaking') session.show('speaking')
        return
      }
      const event = JSON.parse(data)
      if (event.type === 'stop') {
        stop()
        if (session.state === 'speaking') session.show('interrupted')
      } else if (event.type === 'partial') {
        if (session.state !== 'keypad' && !session.muted) $('#detail').textContent = event.text ? event.text + '…' : 'Listening…'
      } else if (event.type === 'ack') {
        accepting = true
        finished = meaningful = false
      } else if (event.type === 'done') {
        finished = true
        settled()
      } else if (event.type === 'reply' || event.type === 'start') {
        meaningful = !!event.view
        if (event.view) localPhone.apply(event.view)
        accepting = true
        finished = false
      }
    }
    return {
      close, send,
      stop() { stop(); send('stop') },
      capture(enabled) {
        if (!input) return
        input.disconnect()
        if (node) { node.port.onmessage = null; node.disconnect(); node = null }
        for (const t of stream.getTracks()) t.enabled = enabled
        if (!enabled) {send('mute'); return}
        const current = node = new AudioWorkletNode(context, 'pcm16')
        current.port.onmessage = ({data}) => {
          if (node !== current || signal.aborted || session.state === 'keypad' || session.muted) return
          if (data.reduce((sum,x)=>sum+x*x,0) > data.length*400*400) { lastSpeech = performance.now(); session.interrupt() }
          // Preserve the entire PCM sequence under temporary backpressure.
          // Fail the call on a full turn of backlog instead of decoding gaps.
          if (socket.readyState !== WebSocket.OPEN || socket.bufferedAmount >= 3200*300) {
            session.close('unavailable')
            return
          }
          socket.send(data.buffer)
        }
        input.connect(node).connect(context.destination)
      }
    }
  },
  paint(current) {
    const active = !!current.endpoint
    const paused = current.state === 'keypad' || current.muted || !current.mic
    const ended = ['acknowledged','receipt_pending'].includes(localPhone.current()?.kind)
    const chips = document.querySelectorAll('.chips .chip')
    chips[0].textContent = 'Live demo'
    chips[2].textContent = !active ? 'Ready for speech' : paused || ended ? 'Listening paused' : 'Listening'
    if (!active && current.state !== 'connecting') $('#detail').textContent = 'Use synthetic examples only. Never speak private details.'
    if (!active) return
    if (!localPhone.current()) {
      $('#detail').textContent = !current.mic ? 'Listen only.' : current.muted ? 'Muted.' : 'Listening · Speak to interrupt.'
      if (['ready','interrupted'].includes(current.state)) $('.status').textContent = chips[2].textContent
    }
    $('#pad').hidden = true
  }
}
window.localEvent = async (action,value,cursor) => {
  if (action !== 'end') session.endpoint?.send(action,value,cursor)
}
