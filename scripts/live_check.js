const fs = require('node:fs')
const assert = require('node:assert/strict')
const {launch} = require('./phone')
const {installMic} = require('../tests/voice-fixture')
const capture = process.env.CAPTURE === '1'
const digits = fs.readFileSync(0,'utf8')

async function check(browser,width,lang) {
  const p = await browser.newPage({viewport:{width,height:960},reducedMotion:'reduce'})
  p.setDefaultTimeout(12000)
  p.on('pageerror', e=>console.error(e.message))
  await p.goto('http://127.0.0.1:'+process.argv[2])
  await installMic(p)
  async function shot(name) {
    if (!capture) return
    const dir = 'docs/reports/04c-screens/'+width
    fs.mkdirSync(dir,{recursive:true})
    assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth &&
      document.querySelector('.screen').scrollHeight<=document.querySelector('.screen').clientHeight+1),name)
    await p.screenshot({path:dir+'/'+name+'.jpg',quality:85,fullPage:true})
  }
  const state = name=>p.waitForSelector('body[data-state="'+name+'"]')
  await shot('idle')
  await p.click('[data-lang='+lang+']')
  await p.evaluate(()=>fake.mode='pending')
  await p.click('#start')
  await state('connecting')
  await shot('connecting')
  await p.waitForFunction(()=>fake.release)
  await p.evaluate(()=>fake.release())
  await state('speaking')
  await shot('listening')
  await p.click('#mute')
  await shot('muted')
  await p.click('#mute')
  await p.evaluate(()=>{
    // A backlog of two seconds used to silently discard the microphone.
    Object.defineProperty(WebSocket.prototype, 'bufferedAmount', {get:()=>64000})
    const original = AudioBufferSourceNode.prototype.stop
    AudioBufferSourceNode.prototype.stop = function() {
      window.stopMs ??= performance.now()-window.onset
      return original.call(this)
    }
    window.onset = performance.now()
    fake.volume.gain.value = .4
  })
  await p.waitForFunction(()=>document.querySelector('#detail').textContent.includes('Listening…'))
  await shot('partial')
  const stopMs = await p.evaluate(()=>{fake.volume.gain.value=0;return window.stopMs})
  assert.ok(stopMs>0)
  await p.waitForSelector('body[data-reply=verify]')
  await shot('verify')
  assert.equal(await p.evaluate(()=>fake.tracks[0].enabled),false)
  await p.evaluate(()=>fake.volume.gain.value=.4)
  for (const digit of digits) await p.evaluate(d=>[...document.querySelectorAll('.keys button')].find(b=>b.textContent===d).click(),digit)
  await shot('masked')
  await p.getByRole('button',{name:'✓'}).click()
  await p.waitForSelector('body[data-reply=confirm]')
  assert.equal(await p.evaluate(()=>fake.tracks[0].enabled),false)
  await shot('confirm')
  await p.evaluate(()=>fake.volume.gain.value=0)
  await p.click('#cancel')
  await p.waitForSelector('body[data-reply=cancelled]')
  await shot('resumed')
  assert.equal(await p.evaluate(()=>fake.tracks[0].enabled),true)
  await p.evaluate(()=>{fake.volume.gain.value=.4})
  await p.waitForFunction(()=>document.querySelector('#detail').textContent.includes('Listening…'))
  await p.evaluate(()=>{fake.volume.gain.value=0})
  await p.waitForSelector('body[data-reply=confirm]')
  assert.equal(await p.evaluate(()=>fake.tracks[0].enabled),false)
  await shot('online-only')
  await p.waitForFunction(()=>performance.getEntriesByName('end-of-speech-to-reply').length===2)
  const scheduledMs = await p.evaluate(()=>performance.getEntriesByName('end-of-speech-to-reply').map(e=>Math.round(e.duration)))
  await p.click('#action')
  await p.waitForSelector('body[data-reply=applied]')
  assert.equal(await p.evaluate(()=>fake.tracks[0].enabled),true)
  await shot('applied')
  await p.click('#end')
  await shot('ended')
  await p.close()
  return {width,lang,stopMs,scheduledMs}
}

;(async()=>{
  const browser=await launch()
  try {
    const timings=[]
    for (const w of capture?[360,390,768,1024,1280,1440,1920]:[390]) {
      timings.push(await check(browser,w,['en','hi','mix'][timings.length%3]))
    }
    console.log(JSON.stringify(timings))
  } finally { await browser.close() }
})()
