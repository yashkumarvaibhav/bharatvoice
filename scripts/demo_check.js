// Exercise the real TLS edge. The test certificate is pinned for this browser only.
const {chromium} = require('playwright-core')
const fs = require('node:fs')
const assert = require('node:assert/strict')
const otp = require('./otp_check')
const records = require('./records_check')
const {installMic} = require('../tests/voice-fixture')
const fixtures = JSON.parse(fs.readFileSync(0,'utf8'))
let digits, mobile
const {DEMO_ACCESS_CODE:code,DEMO_ORIGINS:origin,DEMO_PIN:pin} = process.env
const widths = process.env.CAPTURE ? [360,390,768,1024,1280,1440,1920] : [390]
const errors = []

async function page(browser,width) {
  const p = await browser.newPage({viewport:{width,height:960},reducedMotion:'reduce'})
  p.setDefaultTimeout(7000)
  p.on('pageerror',()=>errors.push('page error'))
  p.on('console',m=>{
    if (m.text().includes('Content Security Policy')) errors.push('CSP')
  })
  p.on('websocket', ws=>{if (ws.url() !== origin.replace('https:', 'wss:')+'/call') errors.push('WSS')})
  return p
}

async function shot(p,name,fullPage=true) {
  const width = p.viewportSize().width
  assert.ok(await p.evaluate(()=>{
    const screen = document.querySelector('.screen')
    return document.documentElement.scrollWidth <= innerWidth &&
      (!screen || screen.scrollHeight <= screen.clientHeight+1)
  }),name+' overflow at '+width)
  if (!process.env.CAPTURE) return
  const dir = 'docs/reports/06a-screens/'+width
  fs.mkdirSync(dir,{recursive:true})
  await otp.screenshot(p,{path:dir+'/'+name+'.jpg',quality:85,fullPage})
}

async function dial(p,key=code) {
  await p.fill('#access',key)
  for (const d of mobile) await p.locator('#dial').getByText(d,{exact:true}).click()
  await p.click('#start')
}
const state = (p,name)=>p.waitForSelector('body[data-state="'+name+'"]')
const reply = (p,name)=>p.waitForSelector('body[data-reply="'+name+'"]')

async function speak(p) {
  await p.evaluate(()=>{fake.volume.gain.value=.4})
  await p.waitForFunction(()=>document.querySelector('#detail').textContent.includes('Listening…'))
  await p.evaluate(()=>{fake.volume.gain.value=0})
}
async function verify(p,operator=false) {
  await otp.checkCard(p,mobile)
  assert.equal(await p.evaluate(()=>fake.tracks.at(-1).enabled),false)
  if (operator) {
    for (const digit of digits) await p.evaluate(d=>[...document.querySelectorAll('.keys button')].find(b=>b.textContent===d).click(),digit)
  } else await otp.enterOtp(p)
  await p.getByRole('button',{name:'✓'}).click()
  await reply(p,'confirm')
  await otp.cleared(p)
}

async function check(browser,width) {
  ;({mobile,code:digits}=fixtures.shift())
  if ([390,1440].includes(width)) {
    const admin = await page(browser,width)
    await records.signIn(admin,origin+'/admin',true)
    await records.signOut(admin)
    await admin.close()
  }
  const p = await page(browser,width)
  const response = await p.goto(origin)
  assert.equal(response.status(),200)
  assert.ok(response.headers()['content-security-policy'].includes("default-src 'none'"))
  await p.frameLocator('.win iframe').locator('article h1').waitFor({state:'attached'})
  await p.frameLocator('.phone iframe').locator('#prompt').waitFor()
  await p.waitForFunction(()=>document.querySelector('#say').textContent.length>0)
  await shot(p,'01-landing',false)
  await shot(p,'02-landing-full')
  await p.click('.hero .btn-primary')
  await installMic(p)
  await shot(p,'03-access')
  await dial(p,'incorrect')
  await state(p,'access')
  assert.equal(await p.evaluate(()=>fake.tracks.length),0)
  await shot(p,'04-denied')
  await p.evaluate(()=>{fake.mode='pending'})
  await dial(p)
  await p.waitForFunction(()=>fake.release)
  await shot(p,'05-connecting')
  await p.evaluate(()=>{fake.mode='allow';fake.release()})
  await state(p,'ready')
  await shot(p,'06-listening')
  let second
  if (width===390) {
    second = await page(browser,width)
    await second.goto(origin+'/softphone')
    await installMic(second)
    await dial(second)
    await state(second,'ready')
    const third = await page(browser,width)
    await third.goto(origin+'/softphone')
    await dial(third)
    await state(third,'limit')
    await third.close()
  }
  await speak(p)
  await reply(p,'verify')
  await otp.checkCard(p,mobile)
  await shot(p,'07-keypad')
  await verify(p)
  await shot(p,'08-confirm')
  await p.click('#action')
  await reply(p,'applied')
  await shot(p,'09-applied')
  if (second) {
    await speak(second)
    await reply(second,'verify')
    await verify(second,true)
    await second.click('#action')
    await reply(second,'pending')
    await second.close()
  }
  await p.click('#end')
  await shot(p,'10-ended')
  await dial(p)
  await state(p,'ready')
  await speak(p)
  await reply(p,'verify')
  await verify(p)
  await p.click('#action')
  await reply(p,'pending')
  await p.evaluate(()=>{fake.volume.gain.value=.4})
  await state(p,'limit')
  assert.equal(await p.evaluate(()=>fake.tracks.at(-1).readyState),'ended')
  await shot(p,'11-limit')
  if (width===390) {
    await p.evaluate(()=>{fake.volume.gain.value=0})
    await dial(p)
    await state(p,'ready')
    await speak(p)
    await otp.checkCard(p,mobile)
    await p.click('#action')
    await reply(p,'cancelled')
    await otp.cleared(p)
    await speak(p)
    await otp.checkCard(p,mobile)
    await p.click('#end')
    await otp.cleared(p)
  }
  await p.close()
  assert.deepEqual(errors,[])
  console.log('SIMULATED HTTPS/WSS passed at',width)
}

;(async()=>{
  const browser = await chromium.launch({channel:'chrome',args:['--ignore-certificate-errors-spki-list='+pin]})
  try {
    for (const width of widths) await check(browser,width)
  } finally { await browser.close() }
})().catch(e=>{
  console.error(e.message.replaceAll(process.env.BV_ADMIN_KEY,'REDACTED').replaceAll(code,'REDACTED').replaceAll(digits,'REDACTED').replaceAll(mobile,'REDACTED'))
  process.exitCode=1
})
