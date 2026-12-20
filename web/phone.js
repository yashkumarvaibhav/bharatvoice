const $ = selector => document.querySelector(selector)
const labels = {
  idle: 'Try AU Voice Assist',
  access: 'Check your access code',
  limit: 'Demo limit reached',
  connecting: 'Connecting…',
  preparing: 'Preparing greeting…',
  speaking: 'Speaking',
  interrupted: 'Greeting stopped',
  ready: "Greeting options",
  fallback: 'Text only',
  denied: 'Microphone unavailable',
  unavailable: 'Audio unavailable',
  lost: 'Microphone disconnected',
  keypad: 'Keypad preview',
  ended: 'Call ended'
}
const prompts = {
  en: "Hello. I’m AU’s automated assistant. Choose English, Hindi or Hinglish.",
  hi: 'नमस्ते। मैं ए यू की स्वचालित सहायक हूँ। अंग्रेज़ी, हिंदी या हिंग्लिश चुनें।',
  mix: 'नमस्ते। मैं AU की automated assistant हूँ। English, Hindi या Hinglish select करें।'
}
const session = new VoiceSession(window.liveMode ? live : {
  open: openBrowserAudio,
  synthesize: language => window.stockGreeting(language)
}, render)

if (window.liveMode) {
  session.greet = function() {
    if (!this.endpoint || localPhone.current()) return
    this.cancel()
    this.show('preparing')
    this.endpoint.send('greet',this.language)
  }
}

for (const key of '123456789*0#') {
  const button = document.createElement('button')
  button.textContent = key
  button.disabled = true
  $('.keys').append(button)
}
for (const button of document.querySelectorAll('[data-lang]')) {
  button.onclick = () => session.select(button.dataset.lang)
}
$('#start').onclick = () => session.connect(true)
$('#mute').onclick = () => session.mute()
$('#end').onclick = () => session.close()
$('#pad').onclick = () => session.keypad()
window.addEventListener('pagehide', () => session.close())

const languages = {en: 'English', hi: 'Hindi', mix: 'Hinglish'}
let previous = {}
let origin = performance.now()
let connectedAt, timer

function elapsed(ms) {
  const seconds = Math.floor(ms / 1000)
  return [Math.floor(seconds / 60), seconds % 60].map(n => String(n).padStart(2, '0')).join(':')
}

function updateTimeline(state, language, active, mic, muted) {
  const now = performance.now()
  const feed = $('.feed')
  if (state === 'connecting' && previous.state !== state) {
    origin = now
    feed.replaceChildren()
  }
  function add(label) {
    const row = document.createElement('div')
    const time = document.createElement('time')
    time.textContent = elapsed(now - origin)
    row.append(time, label)
    feed.append(row)
    if (feed.childElementCount > 7) feed.firstElementChild.remove()
  }
  if (active && !previous.active) {
    connectedAt = now
    const tick = () => { $('#elapsed').textContent = elapsed(performance.now() - connectedAt) }
    tick()
    timer = setInterval(tick, 250)
    add(mic ? 'Connected · microphone on' : 'Connected · listen only')
  } else if (!active && previous.active) {
    clearInterval(timer)
  }
  const reply = window.localEvent && active ? localPhone.current() : null
  if (reply && reply !== previous.reply) add(localPhone.label(reply))
  else if (!reply && previous.state !== state) add(state === 'idle' ? 'Softphone ready' : labels[state])
  if (language !== previous.language || (active && !previous.active)) {
    add('Language · ' + (languages[language] || new Intl.DisplayNames(['en'], {type:'language'}).of(language)))
  }
  if (active && previous.active && muted !== previous.muted) {
    add(muted ? 'Microphone muted' : 'Microphone on')
  }
  previous = {state, language, active, muted, reply}
}

function render({state, language, endpoint, mic, muted}) {
  const pad = state === 'keypad'
  const playing = state === 'speaking' || state === 'preparing'
  const connecting = state === 'connecting'
  const active = !!endpoint
  document.body.dataset.state = state
  updateTimeline(state, language, active, mic, muted)
  $('.top').hidden = active
  $('.callbar').hidden = !active
  $('.status').textContent = labels[state]
  $('h1').hidden = active
  $('h1').textContent = labels[state]
  $('nav').hidden = pad
  for (const b of document.querySelectorAll('[data-lang]')) {
    b.setAttribute('aria-pressed', b.dataset.lang === language)
  }
  $('.orbx').hidden = pad
  $('.orbx').classList.toggle('calm', state !== 'speaking')
  $('.keys').hidden = !pad
  $('#prompt').lang = active && !pad && language !== 'en' ? 'hi' : 'en'
  $('#prompt').textContent = pad ? 'Microphone off. This preview does not accept digits.'
    : active ? prompts[language] || prompts.en
    : connecting ? 'Waiting for audio access. You can end the call at any time.'
    : 'Choose a language. Start a call with your microphone or listen without it.'
  const mode = !mic ? 'Listen only.' : muted ? 'Microphone muted.' : 'Make a sound to interrupt.'
  $('#detail').textContent = pad ? 'Verification is unavailable in this demo.'
    : active ? (state === 'fallback' ? 'Offline voice unavailable. ' : '') +
      (playing ? mode : !mic ? 'Listen only.' : muted ? 'Microphone muted.' : 'Microphone on.') +
      ' Speech recognition unavailable. Tap a language to switch.'
    : connecting ? 'No audio is saved.'
    : 'Start call requests microphone access for sound detection only. Use synthetic audio. Nothing is recorded.'
  const action = $('#action')
  action.hidden = connecting
  action.textContent = pad ? 'Close keypad' : playing ? 'Stop greeting' :
    active ? 'Play greeting' : 'Listen without microphone'
  action.onclick = () => {
    if (pad) session.keypad()
    else if (playing) session.interrupt()
    else if (active) session.greet()
    else session.connect(false)
  }
  $('#start').hidden = active || connecting
  if (!window.liveMode) $('#start span:last-child').textContent = state === 'idle' ? 'Start call' : 'Reconnect'
  $('#end').hidden = !active && !connecting
  $('#mute').hidden = !active || !mic || pad
  $('#mute').setAttribute('aria-pressed', muted)
  $('#mute span:last-child').textContent = muted ? 'Unmute' : 'Mute'
  $('#pad').hidden = !active || pad
  if (window.localEvent) localPhone.paint(session)
  if (window.liveMode) live.paint(session)
}
render(session)
