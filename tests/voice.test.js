const {test, before, after} = require('node:test')
const assert = require('node:assert/strict')
const {launch, phone} = require('../scripts/phone')
const {installMic, tone} = require('./voice-fixture')

let browser
before(async () => { browser = await launch() })
after(async () => browser.close())

async function setup(t, provider = tone) {
  const page = await phone(browser, provider)
  t.after(() => page.close())
  page.setDefaultTimeout(5000)
  await installMic(page)
  return {
    page,
    click: selector => page.click(selector),
    state: name => page.waitForSelector('body[data-state="' + name + '"]'),
    tracks: () => page.evaluate(() => fake.tracks.map(t => [t.readyState,t.enabled]))
  }
}

test('synthetic mic interrupts actual Web Audio output, keypad and mute suspend input', async t => {
  const {page, click, state, tracks} = await setup(t)
  await click('#start')
  await state('speaking')
  await page.evaluate(() => {
    const stop = AudioBufferSourceNode.prototype.stop
    window.stops = 0
    AudioBufferSourceNode.prototype.stop = function() {
      stops++
      return stop.call(this)
    }
    fake.volume.gain.value = 0.5
  })
  await state('interrupted')
  assert.equal(await page.evaluate(() => stops), 1)
  await click('#mute')
  await click('#action')
  await state('speaking')
  await click('#pad')
  await state('keypad')
  assert.deepEqual(await tracks(), [['live',false]])
  await click('#action')
  assert.deepEqual(await tracks(), [['live',false]])
  await click('#mute')
  assert.deepEqual(await tracks(), [['live',true]])
  await click('#pad')
  assert.deepEqual(await tracks(), [['live',false]])
  await click('#action')
  assert.deepEqual(await tracks(), [['live',true]])
  await click('#end')
  assert.equal((await tracks())[0][0], 'ended')
})

test('denied mic, listen-only fallback, disconnect and fresh reconnect', async t => {
  const {page, click, state, tracks} = await setup(t)
  await page.evaluate(() => fake.mode = 'deny')
  await click('#start')
  await state('denied')
  await click('#action')
  await state('speaking')
  assert.deepEqual(await tracks(), [])
  await click('#end')
  await page.evaluate(() => fake.mode = 'allow')
  await click('#start')
  await state('speaking')
  await page.evaluate(() => fake.tracks[0].dispatchEvent(new Event('ended')))
  await state('lost')
  await click('#start')
  await state('speaking')
  await page.evaluate(() => window.dispatchEvent(new Event('pagehide')))
  await state('ended')
  assert.deepEqual((await tracks()).map(t => t[0]), ['ended','ended'])
})

test('abandoned permission cannot revive an old call', async t => {
  const {page, click, state} = await setup(t)
  await page.evaluate(() => fake.mode = 'pending')
  await click('#start')
  await page.waitForFunction(() => !!fake.release)
  await click('#end')
  await click('#action')
  await state('speaking')
  await page.evaluate(() => fake.release())
  await page.waitForFunction(() => fake.tracks[0].readyState === 'ended')
  await state('speaking')
})

test('switching language discards stale synthesis and stale playback completions', async t => {
  const {page, click, state} = await setup(t)
  await page.evaluate(() => {
    window.starts = 0
    const start = AudioBufferSourceNode.prototype.start
    AudioBufferSourceNode.prototype.start = function() {
      starts++
      return start.call(this)
    }
    const original = session.transport.synthesize
    session.transport.synthesize = async lang => {
      if (lang === 'en') await new Promise(resolve => window.release = resolve)
      return original(lang)
    }
  })
  await click('#start')
  await state('preparing')
  await click('[data-lang=hi]')
  await state('speaking')
  await page.evaluate(() => window.release())
  await click('[data-lang=mix]')
  await state('speaking')
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))))
  assert.deepEqual(await page.evaluate(() => [starts, session.language, session.state]), [2,'mix','speaking'])
  await click('#action')
  await state('interrupted')
})

test('missing offline voice offers text without requesting microphone', async t => {
  const {click, state, tracks} = await setup(t, null)
  await click('#action')
  await state('fallback')
  assert.deepEqual(await tracks(), [])
})

test('Chrome permission denial and retry use native getUserMedia with a synthetic device', async t => {
  const {chromium} = require('playwright-core')
  const chrome = await chromium.launch({channel:'chrome', args:['--use-fake-device-for-media-stream']})
  t.after(() => chrome.close())
  const page = await phone(chrome, tone)
  page.setDefaultTimeout(5000)
  await page.context().grantPermissions([])
  await page.click('#start')
  await page.waitForSelector('[data-state=denied]')
  await page.context().grantPermissions(['microphone'])
  await page.click('#start')
  await page.waitForFunction(() => !!session.endpoint)
  await page.click('#end')
  await page.waitForSelector('[data-state=ended]')
})

test('active timer, bounded event feed and desktop controls follow the call', async t => {
  const {page, click, state} = await setup(t)
  await page.setViewportSize({width:1280, height:720})
  await click('#start')
  await state('speaking')
  await page.waitForFunction(() => document.querySelector('#elapsed').textContent !== '00:00')
  for (const [width,height] of [[1280,720],[1440,900]]) {
    await page.setViewportSize({width,height})
    const fits = await page.evaluate(() => {
      const bounds = selector => document.querySelector(selector).getBoundingClientRect()
      return bounds('.bar').bottom <= bounds('.device').top &&
        bounds('.hood').left > bounds('.device').right &&
        bounds('footer').bottom <= Math.min(innerHeight, bounds('.screen').bottom)
    })
    assert.ok(fits)
  }
  await click('[data-lang=hi]')
  await state('speaking')
  await click('#mute')
  await click('#pad')
  await state('keypad')
  const feed = page.locator('.feed')
  assert.equal(await feed.locator('div').count(), 7)
  assert.match(await feed.innerText(), /Language · Hindi/)
  assert.match(await feed.innerText(), /Microphone muted/)
  assert.match(await feed.innerText(), /Keypad preview/)
  assert.equal(await feed.locator('time').count(), 7)
  assert.doesNotMatch(await feed.innerText(), /नमस्ते|Choose English/)
  await click('#end')
  assert.ok(await page.locator('.callbar').isHidden())
  await click('#action')
  await state('speaking')
  assert.doesNotMatch(await feed.innerText(), /Keypad preview|Call ended|Microphone muted/)
  assert.match(await feed.innerText(), /Connected · listen only/)
})

test('live player cuts queued and playing cues before reply PCM and on barge-in', async t => {
  const page = await browser.newPage()
  t.after(() => page.close())
  await page.route('https://phone.test/**', route => route.fulfill({
    contentType:route.request().url().endsWith('.js') ? 'text/javascript' : 'text/html',
    body:''
  }))
  await page.goto('https://phone.test/')
  await page.setContent(require('node:fs').readFileSync('web/caller.html','utf8')+'<button id="start"></button>')
  await page.addScriptTag({path:'web/live.js'})
  await page.evaluate(()=>{for(let n=0;n<10;n++) document.querySelector('#dial button').click()})
  const result = await page.evaluate(async () => {
    let wire
    // No microphone in this playback test. Keep the real AudioContext and sources.
    AudioWorklet.prototype.addModule = async () => {}
    window.WebSocket = class {
      constructor() { wire = this; queueMicrotask(() => this.onopen()) }
      send() { queueMicrotask(()=>this.onmessage({data:JSON.stringify({type:'admitted'})})) }
      close() {}
    }
    window.session = {state:'ready', show(state) { this.state = state }}
    const starts = [], stops = []
    const proto = AudioBufferSourceNode.prototype
    const {start, stop} = proto
    proto.start = function(when) {
      starts.push([this.buffer.length, when - this.context.currentTime, stops.length])
      return start.call(this, when)
    }
    proto.stop = function() {
      stops.push(performance.now())
      return stop.call(this)
    }
    const endpoint = await live.open(false, null, new AbortController().signal)
    const event = (type, fields) => wire.onmessage({data:JSON.stringify({type,...fields})})
    const audio = size => wire.onmessage({data:new Int16Array(size).buffer})
    const cue = () => { event('ack'); audio(32000) }
    event('stop', {listening:true})
    cue()
    cue()
    await new Promise(resolve => setTimeout(resolve, 30))
    const reply = performance.now()
    event('reply') // Even if the preceding stop is missing.
    audio(1600)
    cue()
    event('reply') // Final view after streamed claim.
    audio(800)
    event('stop', {listening:true})
    cue()
    const cut = performance.now()
    endpoint.stop()
    cue()
    endpoint.close()
    return {starts, stops, reply, cut}
  })
  assert.deepEqual(result.starts.map(([n,,count]) => [n,count]),
    [[32000,0],[32000,0],[1600,2],[800,2],[32000,4]])
  assert.ok(result.starts[2][1] <= 0.05)
  assert.ok(result.stops[1] - result.reply <= 50)
  assert.ok(result.stops[4] - result.cut <= 50)
})
