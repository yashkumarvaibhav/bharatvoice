// Based on scripts/demo_check.js. Use the actual softphone and queue, no UI overrides.
const {chromium} = require('playwright-core')
const {installMic} = require('../tests/voice-fixture')
const fs = require('node:fs')
const dir = 'docs/reports/08b-screens'
fs.mkdirSync(dir,{recursive:true})
async function run(browser) {
  const p = await browser.newPage({viewport:{width:1600,height:900},reducedMotion:'reduce'})
  p.setDefaultTimeout(10000)
  async function shot(name) {
    await p.waitForFunction(()=>document.body.innerText.includes('SIMULATED'))
    await p.mouse.move(1,1)
    await p.evaluate(()=>document.fonts.ready)
    await p.screenshot({path:dir+'/'+name+'.png',animations:'disabled'})
  }
  if(process.argv[2]==='console'){
    await p.goto('http://127.0.0.1:8056/')
    await p.waitForSelector('article button')
    await shot('queue')
    await p.getByText('Analytics',{exact:true}).click()
    await p.waitForSelector('#bars div')
    await shot('analytics')
    return
  }
  const digits = JSON.parse(fs.readFileSync(0,'utf8'))[0].code
  await p.goto(process.env.DEMO_ORIGINS+'/softphone')
  await installMic(p)
  await p.waitForSelector('#access')
  await shot('idle')
  await p.fill('#access',process.env.DEMO_ACCESS_CODE)
  await p.click('#start')
  await p.waitForSelector('body[data-state="ready"]')
  await shot('call')
  await p.evaluate(()=>{fake.volume.gain.value=.4})
  await p.waitForFunction(()=>document.querySelector('#detail').textContent.includes('Listening…'))
  await p.evaluate(()=>{fake.volume.gain.value=0})
  await p.waitForSelector('body[data-reply="verify"]')
  await shot('keypad')
  for (const digit of digits) await p.evaluate(d=>[...document.querySelectorAll('.keys button')].find(b=>b.textContent===d).click(),digit)
  await p.getByRole('button',{name:'✓'}).click()
  await p.waitForSelector('body[data-reply="confirm"]')
  await shot('confirm')
  await p.click('#action')
  await p.waitForSelector('body[data-reply="applied"]')
  await shot('answer')
  await p.click('#end')
}
chromium.launch({channel:'chrome',args:process.env.DEMO_PIN?['--ignore-certificate-errors-spki-list='+process.env.DEMO_PIN]:[]})
  .then(async browser=>{try{await run(browser)}finally{await browser.close()}})
  .catch(()=>{console.error('Capture failed in '+process.argv[2]);process.exitCode=1})
