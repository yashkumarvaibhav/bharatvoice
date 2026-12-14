// Probe actual Web Audio output, not UI state or a scheduled start time.
const {launch, phone} = require('./phone')
const {installMic} = require('../tests/voice-fixture')
const {execFileSync} = require('node:child_process')
const fs = require('node:fs')

async function measure(page, language, noise) {
  const caller = JSON.parse(execFileSync('python3', ['voice/speak.py', 'caller-' + language]))
  return page.evaluate(async ({caller, language, noise}) => {
    const {context, destination} = fake
    await context.resume()
    const input = context.createBufferSource()
    const pcm = new Int16Array(Uint8Array.from(atob(caller.pcm), c => c.charCodeAt(0)).buffer)
    input.buffer = context.createBuffer(1, pcm.length, caller.rate)
    let seed = 101
    input.buffer.copyToChannel(Float32Array.from(pcm, value => {
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0
      return Math.max(-1, Math.min(1, value / 8192 + noise * (seed / 2**31 - 1)))
    }), 0)
    input.connect(destination)
    let tap, stopTime
    const start = AudioBufferSourceNode.prototype.start
    const stop = AudioBufferSourceNode.prototype.stop
    AudioBufferSourceNode.prototype.start = function(...args) {
      if (this !== input) {
        tap = this.context.createAnalyser()
        tap.fftSize = 256
        this.connect(tap)
        const silent = this.context.createGain()
        silent.gain.value = 0
        tap.connect(silent).connect(this.context.destination)
      }
      return start.apply(this, args)
    }
    AudioBufferSourceNode.prototype.stop = function(...args) {
      stopTime = performance.now()
      return stop.apply(this, args)
    }
    const samples = new Float32Array(256)
    function audible() {
      if (!tap) return false
      tap.getFloatTimeDomainData(samples)
      return samples.some(x => Math.abs(x) > 0.001)
    }
    const sleep = ms => new Promise(resolve => setTimeout(resolve, ms))
    session.select(language)
    const connect = performance.now()
    async function until(predicate) {
      while (!predicate()) {
        if (performance.now() - connect > 5000) throw Error('Replay timeout in ' + session.state)
        await sleep(4)
      }
      return performance.now()
    }
    document.querySelector('#start').click()
    const first = await until(audible)
    await sleep(350)
    await until(audible)
    const onset = performance.now()
    input.start()
    await until(() => stopTime && session.state === 'interrupted')
    const quiet = await until(() => !audible())
    for (let i = 0; i < 20; i++) {
      await sleep(5)
      if (audible()) throw Error('Stale audio')
    }
    session.close()
    const ms = value => +value.toFixed(1)
    return {language, noise, firstMs: ms(first-connect), stopMs: ms(stopTime-onset),
      quietMs: ms(quiet-onset), sampleRate: tap.context.sampleRate}
  }, {caller, language, noise})
}

async function run() {
  const browser = await launch()
  const rows = []
  const languages = ['en','hi','mix']
  try {
    for (let i = 0; i < 10; i++) {
      for (const language of languages) {
        const page = await phone(browser)
        await installMic(page)
        rows.push(await measure(page, language, i%2 ? 0.025 : 0))
        await page.close()
      }
    }
    const summary = languages.map(language => {
      const samples = rows.filter(r => r.language === language)
      const stats = field => {
        const v = samples.map(r => r[field]).sort((a,b) => a-b)
        return {p50: v[Math.ceil(v.length/2)-1], p95: v[Math.ceil(v.length*.95)-1]}
      }
      return {language, n: samples.length, firstMs: stats('firstMs'), quietMs: stats('quietMs')}
    })
    console.table(summary.map(s => [s.language,s.n,s.firstMs.p50,s.firstMs.p95,s.quietMs.p50,s.quietMs.p95]))
    fs.writeFileSync('docs/reports/02-replay.json', JSON.stringify({
      browser: browser.version(), source: 'SIMULATED mic, eSpeak NG', summary, rows
    }, null, 2) + '\n')
  } finally {
    await browser.close()
  }
}
run()
