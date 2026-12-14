// Use the dedicated SIMULATED database from scripts.queue_demo on loopback.
const {launch} = require('./phone')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const url = 'http://127.0.0.1:8056/'
const sizes = [[360,800],[390,844],[768,1024],[1024,768],[1280,720],[1440,900],[1920,1080]]
const errors = []

async function capture(page, name) {
  for (const [width,height] of sizes) {
    await page.setViewportSize({width,height})
    await page.mouse.move(1,1)
    await page.evaluate(() => {
      const active = document.querySelector('.active')
      const list = document.querySelector('#list')
      if (active) list.scrollLeft = active.offsetLeft - list.offsetLeft
      window.scrollTo({top:0,behavior:'instant'})
    })
    const overflow = await page.evaluate(() => Array.from(document.querySelectorAll(
      'body,header,nav,main,article,section,aside,#analytics,button,dd,li,h1'
    )).filter(e => e.clientWidth && e.scrollWidth > e.clientWidth + 1).map(e=>e.tagName))
    assert.deepEqual(overflow,[],name+' '+width+' '+overflow)
    const dir = 'docs/reports/05-screens/'+width
    fs.mkdirSync(dir,{recursive:true})
    await page.screenshot({path:dir+'/'+name+'.png',fullPage:true,animations:'disabled'})
  }
  console.log(name)
}

async function run(browser) {
  const open = async () => {
    const page = await browser.newPage({reducedMotion:'reduce'})
    page.setDefaultTimeout(5000)
    page.on('pageerror',err=>errors.push(err.message))
    page.on('request', req=>{if (!req.url().startsWith(url)) errors.push(req.url())})
    await page.goto(url)
    await page.waitForSelector('article button')
    return page
  }
  const a = await open(), b = await open()
  const action = (p,text) => p.getByRole('button',{name:text,exact:true})
  const refresh = p => p.waitForSelector('#refresh:enabled')
  assert.equal(await a.locator('#list button').count(),7)
  await capture(a,'queue')
  await action(a,'Accept transfer').click()
  await action(a,'Return to queue').waitFor()
  await a.reload()
  await action(a,'Return to queue').waitFor()
  await capture(a,'assigned')
  await action(b,'Accept transfer').click()
  await b.getByText(/Assignment changed/).waitFor()
  await refresh(b)
  assert.equal(await b.locator('article button').count(),0)
  await capture(b,'conflict')
  await action(b,'Refresh').click()
  await refresh(b)
  await capture(b,'other-agent')
  await action(a,'Return to queue').click()
  await action(a,'Accept transfer').waitFor()
  await capture(a,'released')
  for (const [team,name] of [['Cards','reconciliation'],['Fraud','fraud'],['Loans','loans'],
    ['General','confusion'],['Card Disputes','disputes']]) {
    await a.selectOption('select',team)
    await capture(a,name)
  }
  await a.selectOption('select','General')
  await a.locator('#list button').filter({hasText:'Human requested'}).click()
  await capture(a,'human')
  await a.locator('#list button').filter({hasText:'Service unavailable'}).click()
  assert.equal(await a.locator('article button').count(),0)
  await capture(a,'pending')
  await action(a,'Analytics').click()
  assert.match(await a.innerText('#totals'),/7 calls · 7 unresolved/)
  assert.equal(await a.locator('#friction progress').count(),3)
  await capture(a,'analytics')
  await a.route('**/queue',route=>route.abort())
  await action(a,'Refresh').click()
  await a.getByText(/Queue unavailable/).waitFor()
  await capture(a,'offline')
  await a.unroute('**/queue')
  await action(a,'Refresh').click()
  await a.waitForSelector('#totals')
  await action(a,'Call queue').click()
  await a.route('**/queue',route=>route.fulfill({json:{queue:'SIMULATED',calls:[],report:[]}}))
  await action(a,'Refresh').click()
  await a.getByText('No transfers').waitFor()
  await capture(a,'empty')
  await action(a,'Analytics').click()
  await capture(a,'empty-analytics')
  assert.deepEqual(errors,[])
}

;(async()=>{
  const browser=await launch()
  try { await run(browser) } finally { await browser.close() }
})().catch(err=>{console.error(err);process.exitCode=1})
