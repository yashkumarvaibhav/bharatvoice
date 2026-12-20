window.liveMode = true
// The hosted page sends the invitation once, before opening the microphone.
const demoMode = document.body.dataset.demo
const invitation = document.createElement('input')
if (demoMode) {
  invitation.type = 'password'
  invitation.id = 'access'
  invitation.placeholder = 'Demo access code'
  invitation.setAttribute('aria-label', invitation.placeholder)
  invitation.autocomplete = 'off'
  invitation.maxLength = 256
  document.querySelector('#notice').before(invitation)
  invitation.onkeydown = event => {
    if (event.key === 'Enter') document.querySelector('#start').click()
  }
  invitation.focus({preventScroll:true})
}
// The raw value lives only in this closure until its single socket send.
// No form field, browser storage, event feed or audio channel receives it.
const caller = (() => {
  const panel = document.querySelector('#caller')
  const mask = document.querySelector('#mobile-mask')
  const start = document.querySelector('#start')
  const language = document.querySelector('#language')
  const notice = document.querySelector('#notice')
  start.textContent = 'Start call'
  panel.append(start)
  let mobile = ''
  function paint() {
    mask.textContent = Array.from({length:10}, (_,i) => i < mobile.length ? '•' : '_').join(' ')
    mask.setAttribute('aria-label', mobile.length + ' of 10 digits entered')
    start.disabled = mobile.length !== 10
  }
  for (const key of [...'123456789','Clear','0','Delete']) {
    const button = document.createElement('button')
    button.textContent = key
    button.onclick = () => {
      if (panel.hidden) return
      if (key === 'Delete') mobile = mobile.slice(0,-1)
      else if (key === 'Clear') mobile = ''
      else if (mobile.length < 10) mobile += key
      paint()
    }
    panel.querySelector('#dial').append(button)
  }
  language.onchange = () => session.select(language.value)
  function clear() { mobile = ''; paint() }
  window.addEventListener('pagehide', clear)
  return {
    send(socket) {
      if (mobile.length !== 10) throw Error()
      try { socket.send(mobile) } finally { clear() }
    },
    show(current) {
      const hidden = !!current.endpoint || current.state === 'connecting'
      if (panel.hidden && !hidden) clear()
      panel.hidden = hidden
      if (hidden) return
      language.value = current.language
      start.textContent = current.state === 'idle' ? 'Start call' : 'Reconnect'
      const message = {
        idle:'', ended:'Call ended.', denied:'Microphone unavailable. Check browser permissions.',
        lost:'Microphone disconnected.', access:'Check your invitation code.',
        limit:'Demo limit reached. Please try again later.'
      }[current.state] ?? 'Call interrupted. Please try again.'
      notice.textContent = [message, demoMode ? document.querySelector('#detail').textContent : ''].filter(Boolean).join(' ')
      paint()
    }
  }
})()
const live = {
  async open(mic, lost, signal) {
    if (demoMode && !invitation.value) {
      session.close('access')
      invitation.focus()
      throw Error()
    }
    const context = new AudioContext({sampleRate:16000})
    const url = new URL('/call', location.origin)
    url.protocol = location.protocol === 'https:' ? 'wss:' : 'ws:'
    const socket = new WebSocket(url)
    socket.binaryType = 'arraybuffer'
    const sources = new Set()
    let lastSpeech, meaningful = false
    let waiting = false, filler = false, discardCue = false
    let stream, input, node, next = 0, accepting = false, finished = false
    function send(action, value, cursor) {
      if (socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify({action,value,cursor}))
    }
    function stop() {
      accepting = waiting = filler = discardCue = false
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
      socket.onopen = () => {
        if (signal.aborted) return close()
        if (demoMode) {
          socket.send(invitation.value)
          invitation.value = ''
        }
        caller.send(socket)
      }
      socket.onmessage = ({data}) => {
        if (JSON.parse(data).type === 'admitted') resolve()
      }
      socket.onclose = ({code}) => {
        if (!signal.aborted) session.close(code === 4429 ? 'limit' : code === 4403 ? 'access' : 'unavailable')
        reject(Error())
      }
    })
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
        // Each ack owns exactly one binary frame. Ignore a late pair without
        // interrupting a streaming answer.
        if (discardCue) { discardCue = false; return }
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
      if (event.type === 'simulated_otp') {
        localPhone.showOtp(event)
      } else if (event.type === 'stop') {
        stop()
        waiting = !!event.listening
        if (session.state === 'speaking') session.show('interrupted')
      } else if (event.type === 'partial') {
        if (session.state !== 'keypad' && !session.muted) $('#detail').textContent = event.text ? event.text + '…' : 'Listening…'
      } else if (event.type === 'ack') {
        if (!waiting) { discardCue = true; return }
        filler = accepting = true
        finished = meaningful = false
      } else if (event.type === 'done') {
        finished = true
        settled()
      } else if (event.type === 'reply' || event.type === 'start') {
        // Flush both playing and scheduled cues synchronously. A final view
        // following streamed claims must leave those claims playing.
        if (filler) stop()
        waiting = discardCue = false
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
          if (socket.readyState !== WebSocket.OPEN) return // onclose carries the limit state
          if (socket.bufferedAmount >= 3200*300) {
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
    const chips = document.querySelectorAll('.chips .chip')
    chips[0].textContent = 'Live demo'
    chips[2].textContent = !active ? 'Ready for speech' : paused ? 'Listening paused' : 'Listening'
    if (!active && current.state !== 'connecting') $('#detail').textContent = 'Use synthetic examples only. Never speak private details.'
    if (demoMode) {
      invitation.hidden = active || current.state === 'connecting'
      if (!invitation.hidden) {
        const disclosure = demoMode === 'fake'
          ? 'Offline rehearsal. Any speech simulates a permanent debit block request.'
          : 'Gnani processes microphone audio and speech; OpenAI and Meta models write replies. Use synthetic examples only. Never speak private details.'
        $('#detail').textContent = disclosure
        $('#prompt').textContent = ({
          limit: 'Thanks for trying the demo. Please try again later or ask the team for access.',
          access: 'Enter the demo access code from your invitation and try again.',
          unavailable: 'The call was interrupted. Please reconnect or try again later.'
        })[current.state] || 'Enter your demo access code. Choose a language and start a call.'
      }
    }
    caller.show(current)
    if (!active) return
    if (!localPhone.current()) {
      $('#prompt').textContent = ({
        en: 'Hello. I’m AU’s automated assistant. How can I help?',
        hi: 'नमस्ते। मैं ए यू की स्वचालित सहायक हूँ। मैं आपकी क्या मदद कर सकती हूँ?',
        mix: 'नमस्ते। मैं AU की automated assistant हूँ। मैं आपकी क्या help कर सकती हूँ?'
      })[current.language] || 'AU Voice Assist'
    }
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
