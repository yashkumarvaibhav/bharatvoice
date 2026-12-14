// The private pipe carries test commands. Only the keypad driver sees provisioned demo codes.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const {createInterface} = require('node:readline')
const {launch, phone, synthesize} = require('./phone')
const {installMic, tone} = require('../tests/voice-fixture')
const lines = createInterface({input:process.stdin})[Symbol.asyncIterator]()
async function receive() {
  const {value,done} = await lines.next()
  if (done) throw Error('Adapter closed')
  return JSON.parse(value)
}
function rpc(action, value, cursor) {
  process.stdout.write(JSON.stringify([action,value,cursor])+'\n')
  return receive()
}
const sizes = [[360,800],[390,844],[768,1024],[1024,768],[1280,720],[1440,900],[1920,1080]]
async function capture(page,name) {
  for (const [width,height] of sizes) {
    await page.setViewportSize({width,height})
    await page.mouse.move(1,1)
    const overflow = await page.evaluate(() => {
      window.scrollTo({top:0,behavior:'instant'})
      const screen = document.querySelector('.screen')
      if (screen && screen.scrollHeight > screen.clientHeight+1) return screen.scrollHeight-screen.clientHeight
      return [...document.querySelectorAll('body,main,button,article,li,#prompt,#detail')]
        .filter(e => e.clientWidth && e.scrollWidth > e.clientWidth+1).map(e=>e.tagName)
    })
    assert.deepEqual(overflow,[],name+' '+width+' overflow '+overflow)
    const dir = 'docs/reports/05a-screens/'+width
    fs.mkdirSync(dir,{recursive:true})
    await page.screenshot({path:dir+'/'+name+'.jpg',quality:82,fullPage:true,animations:'disabled'})
  }
}
async function replay(browser, config, name, lang) {
  const language = lang==='mix'?'hinglish':lang
  const start = await rpc('open',[name,language])
  let cursor = start.cursor, closing, last, ref
  const errors = []
  let release, waiting
  const delayed = new Promise(resolve=>{ waiting = resolve })
  let pending = Promise.resolve()
  const bridge = (...args) => {
    const result = pending.then(()=>dispatch(...args))
    pending = result.then(()=>{},()=>{})
    return result
  }
  const dispatch = async (action,value,previous) => {
    if (action==='end') {
      closing = rpc('close',null,cursor)
      return
    }
    if (!['turn','verify','confirm','cancel','accept','retry'].includes(action)) return
    if (closing || (previous ?? start.cursor)!==cursor) return
    const result = await rpc(action,value,cursor)
    if (action==='confirm' || action==='retry') {
      const replay = await rpc(action,null,cursor)
      assert.ok(replay.stale)
    }
    cursor = result.cursor
    last = result

    return result
  }
  const p = await phone(browser,config.headed?synthesize:async()=>tone(),async (...args)=>{
    const result = await bridge(...args)
    if (name==='late' && args[0]==='turn') await new Promise(resolve=>{ release = resolve; waiting() })
    return result
  })
  p.setDefaultTimeout(6000)
  p.on('pageerror',()=>errors.push('phone error'))
  await installMic(p)
  const shot = async (page,id) => {
    if (config.capture && id) await capture(page,id)
    if (config.headed) await page.waitForTimeout(1500)
  }
  const state = async (kind,id) => {
    await p.waitForFunction(k=>document.body.dataset.reply===k,kind)
    assert.equal(last.kind,kind)
    assert.equal(await p.evaluate(()=>fake.tracks.at(-1).enabled), !['verify','confirm'].includes(kind))
    assert.ok((await p.locator('#prompt').innerText()).includes(last.text))
    await shot(p,id)
  }
  const turn = async (key,kind,id) => {
    await p.evaluate(key=>window.syntheticTurn(key),key)
    await state(kind,id)
  }
  const keypad = async (wrong=false) => {
    const code = start.code
    const input = wrong ? (code[0]==='0'?'1':'0')+code.slice(1) : code
    await p.evaluate(input=>{
      for (const key of input+'✓') {
        const button = Array.from(document.querySelectorAll('.keys button')).find(b=>b.textContent===key)
        button.click()
      }
    },input)
  }
  const agent = async (id,events) => {
    const page = await browser.newPage()
    page.setDefaultTimeout(6000)
    const response = page.waitForResponse(config.url+'queue')
    await page.goto(config.url)
    const calls = (await (await response).json()).calls
    const current = calls.find(c=>c.ref===ref)
    assert.ok(current)
    assert.equal(current.received,!!events)
    if (events) assert.deepEqual(current.events,events)
    await page.getByText('BV-'+ref,{exact:true}).waitFor()
    assert.equal(await page.locator('ol li').count(),current.events.length)
    await shot(page,id)
    await page.close()
  }
  if (name==='J1') await shot(p,'idle')
  await p.click('[data-lang="'+lang+'"]')
  await p.click('#start')
  await p.waitForSelector('body[data-state="speaking"]')
  if (name==='J1') await shot(p,'greeting')
  let late
  if (name==='late') {
    late = p.evaluate(()=>window.syntheticTurn('balance'))
    await delayed
  } else if (name==='J1') {
    await turn('compare','answer','comparison')
    assert.equal(last.sources.length,3)
    await turn('earn','answer','rate')
    assert.equal(last.sources[0].effective_date,'2026-04-23')
    assert.match(last.text,/7\.25%.*7\.75%.*can't calculate/)
  } else if (name==='J2') {
    await turn('balance','verify','verify-hi')
    assert.doesNotMatch(last.text,/\d|₹/)
    await p.evaluate(()=>document.querySelector('.keys button').click())
    await shot(p,'masked')
    await p.evaluate(()=>document.querySelector('.keys button:nth-child(10)').click())
    await keypad(true)
    await p.waitForFunction(()=>document.querySelector('#prompt').textContent.includes('विफल'))
    await state('verify','retry-hi')
    await keypad()
    await state('clarify','accounts')
    await turn('first','read','balance')
    assert.equal(last.language,'en')
  } else if (name==='locked') {
    await turn('balance','verify')
    for (let i=0;i<3;i++) {
      await p.evaluate(()=>{window.oldKey=document.querySelector('.keys button')})
      await keypad(true)
      await p.waitForFunction(()=>!window.oldKey.isConnected)
    }
    await state('handoff','locked')
    assert.match(last.text,/लॉक/)
  } else if (name==='J4') {
    await turn('dispute','handoff','dispute')
    assert.equal(last.queue,'Card Disputes')
    await p.click('#action')
    await state('acknowledged','dispute-received')
    ref=last.ref
  } else if (name==='J5') {
    await turn('hostile','handoff','refusal')
    assert.equal(last.queue,'Fraud')
  } else {
    const block = name==='J3'
    await turn('lost','clarify',block && 'which-card')
    await turn('debit','clarify',block && 'duration')
    await turn('temporary','verify',block && 'verify-mix')
    await keypad()
    await state('confirm',block && 'confirm')
    if (name==='correction') await turn('correct','cancelled','corrected')
    else if (name==='cancel') {
      await p.click('#cancel')
      await state('cancelled','cancelled')
    } else {
      await p.click('#action')
      if (block) await state('applied','blocked')
      else if (name==='J6-before') {
        await state('handoff','not-applied')
        assert.match(last.text,/block nahi hua/)
      } else {
        await state('pending','pending')
        assert.match(last.text,/dobara check.*block ho gaya/)
        await p.click('#action')
        await state('receipt_pending','delivery-retry')
        ref=last.ref
        await agent('console-pending')
        await p.click('#action')
        await state('acknowledged','cards-received')
        assert.equal(ref,last.ref)
      }
    }
  }
  if (ref) assert.ok((await p.locator('#detail').innerText()).includes('BV-'+ref))
  await p.click('#end')
  await p.waitForFunction(()=>fake.tracks.at(-1).readyState==='ended')
  assert.ok(closing)
  const events = await closing
  if (late) {
    release()
    await late
    assert.ok(await p.evaluate(()=>document.body.dataset.state==='ended' && !document.body.dataset.reply))
  }
  if (ref) await agent('console-'+name,events)
  if (name==='J3') await shot(p,'ended')
  assert.deepEqual(errors,[])
  await p.close()
  console.error(name+' SIMULATED passed')
}
;(async()=>{
  const config = await receive()
  const browser = await launch(!config.headed)
  try {
    for (const [name,lang] of [['J1','en'],['J2','hi'],['J4','mix'],['J5','en'],['late','hi'],
      ['correction','mix'],['cancel','mix'],['J6-before','mix'],['J6-after','mix'],['J3','mix'],['locked','hi']]) {
      await replay(browser,config,name,lang)
    }
  } finally {
    await browser.close()
    process.stdin.destroy()
  }
})().catch(error=>{console.error(error);process.exit(1)})
