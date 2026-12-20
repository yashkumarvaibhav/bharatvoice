const fs = require('node:fs')
const assert = require('node:assert/strict')
const {launch} = require('./phone')
const records = require('./records_check')
const otp = require('./otp_check')
const {installMic} = require('../tests/voice-fixture')
const capture = process.env.CAPTURE === '1'
const fixtures = JSON.parse(fs.readFileSync(0,'utf8'))

async function evidence(page,width,name) {
  if (!capture || ![360,1280].includes(width)) return
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  const dir = 'docs/reports/12d-screens/'+width
  fs.mkdirSync(dir,{recursive:true})
  await otp.screenshot(page,{path:dir+'/'+name+'.jpg',quality:90,fullPage:true})
}

async function check(browser,width,lang) {
  const {mobile,number,code:digits} = fixtures.shift()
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
    await otp.screenshot(p,{path:dir+'/'+name+'.jpg',quality:85,fullPage:true})
  }
  const state = name=>p.waitForSelector('body[data-state="'+name+'"]')
  await shot('idle')
  await p.selectOption('#language',lang)
  assert.ok(await p.isDisabled('#start'))
  await p.locator('#dial button').first().click()
  await p.getByText('Delete',{exact:true}).click()
  for (const [index,d] of [...mobile].entries()) {
    await p.locator('#dial').getByText(d,{exact:true}).click()
    if (index===5) await evidence(p,width,'01-caller')
  }
  assert.equal(await p.evaluate(()=>fake.tracks.length),0)
  assert.ok(!(await p.content()).includes(mobile))
  assert.ok(!(await p.isDisabled('#start')))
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
  await otp.checkCard(p,mobile)
  await shot('verify')
  // Compare the same English call at both sizes. CI lacks Devanagari fonts.
  if (capture && width===360) {
    for (const [size,height] of [[390,844],[1440,960]]) {
      const dir = 'docs/reports/13a-screens/'+size
      fs.mkdirSync(dir,{recursive:true})
      await p.setViewportSize({width:size,height})
      assert.ok(await p.evaluate(()=>{
        const screen = document.querySelector('.screen')
        return screen.scrollHeight <= screen.clientHeight+1 &&
          document.querySelector('footer').getBoundingClientRect().bottom <= innerHeight
      }))
      await otp.screenshot(p,{path:dir+'/keypad.png',animations:'disabled'})
      fs.copyFileSync(dir+'/keypad.png','docs/reports/13a-'+size+'.png')
    }
    await p.setViewportSize({width,height:960})
  }
  assert.equal(await p.evaluate(()=>fake.tracks[0].enabled),false)
  await p.evaluate(()=>fake.volume.gain.value=.4)
  if (width===360) {
    for (const digit of digits) await p.evaluate(d=>[...document.querySelectorAll('.keys button')].find(b=>b.textContent===d).click(),digit)
  } else await otp.enterOtp(p)
  await shot('masked')
  await evidence(p,width,'02-verify')
  assert.ok(!(await p.content()).includes(digits))
  await p.getByRole('button',{name:'✓'}).click()
  await p.waitForSelector('body[data-reply=confirm]')
  await otp.cleared(p)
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
  await evidence(p,width,'03-confirm')
  let admin
  if ([360,1280].includes(width)) {
    admin = await records.openRecords(browser,process.argv[3],width,evidence)
    await records.choose(admin,number)
    await admin.locator('#changes').getByText('No committed changes.').waitFor()
  }
  await p.waitForFunction(()=>performance.getEntriesByName('end-of-speech-to-reply').length===2)
  const scheduledMs = await p.evaluate(()=>performance.getEntriesByName('end-of-speech-to-reply').map(e=>Math.round(e.duration)))
  await p.click('#action')
  await p.waitForSelector('body[data-reply=applied]')
  assert.equal(await p.evaluate(()=>fake.tracks[0].enabled),true)
  await shot('applied')
  await p.click('#end')
  await shot('ended')
  assert.ok(await p.isDisabled('#start'))
  if (admin) await records.checkRefresh(admin,number,width,evidence)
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
