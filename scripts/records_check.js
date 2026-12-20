// Real Chrome and the authenticated loopback SIMULATED viewer.
const assert = require('node:assert/strict')
const fs = require('node:fs')

async function choose(page, number) {
  const label = 'Customer '+String(number).padStart(3,'0')
  await page.click('#find')
  await page.fill('#query',label)
  await page.locator('#results button').filter({hasText:label}).click()
}

async function signIn(page,url,capture=false) {
  const response = await page.goto(url)
  const base = new URL('/admin/',url).href
  assert.equal(page.url(),base)
  assert.equal(response.status(),200)
  assert.equal(response.headers()['cache-control'],'no-store')
  assert.ok(response.headers()['content-security-policy'].includes("frame-ancestors 'none'"))
  assert.equal(response.headers()['www-authenticate'],undefined)
  await page.getByRole('heading',{name:'Bank records'}).waitFor()
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth &&
    [...document.querySelectorAll('input')].every(input=>!input.value)))
  assert.equal(await page.getAttribute('#password','type'),'password')
  if (capture && process.env.CAPTURE) {
    const dir = 'docs/reports/13c-screens/'+page.viewportSize().width
    fs.mkdirSync(dir,{recursive:true})
    await page.screenshot({path:dir+'/sign-in.jpg',quality:92,fullPage:true})
  }
  for (const path of ['customers','records/1']) {
    const denied = await page.evaluate(async path=>{
      const r = await fetch(path)
      return [r.status,r.headers.has('www-authenticate')]
    },path)
    assert.deepEqual(denied,[401,false])
  }
  await page.fill('#user','admin')
  await page.fill('#password','wrong')
  await page.click('button[type=submit]')
  await page.getByRole('alert').getByText(/Incorrect/).waitFor()
  assert.ok(await page.evaluate(()=>!document.querySelector('#password').value))
  assert.equal(page.url(),base)
  const loading = page.waitForResponse(r=>r.url()===base+'records/1' && r.ok())
  await page.fill('#password',process.env.BV_ADMIN_KEY)
  await page.press('#password','Enter')
  const data = await (await loading).json()
  await page.locator('#records').waitFor()
  const cookies = await page.context().cookies()
  assert.ok(cookies.some(c=>c.httpOnly && c.secure && c.sameSite==='Strict' && c.path==='/admin/'))
  assert.equal((await page.context().cookies(new URL('/call',base).href)).length,0)
  await page.reload()
  await page.locator('#records').waitFor()
  assert.ok(await page.evaluate(()=>!document.cookie && !localStorage.length && !sessionStorage.length))
  assert.equal(page.url(),base)
  return data
}

async function signOut(page) {
  await page.getByRole('button',{name:'Sign out'}).click()
  await page.locator('#password').waitFor()
  assert.equal(await page.locator('#records').count(),0)
  for (const path of ['customers','records/1']) {
    assert.equal(await page.evaluate(async path=>(await fetch(path)).status,path),401)
  }
  assert.equal((await page.context().cookies()).length,0)
}

async function openRecords(browser,url,width,shot) {
  const page = await browser.newPage({viewport:{width,height:900}})
  page.setDefaultTimeout(9000)
  const data = await signIn(page,url)
  await page.locator('article').getByText('Temporarily blocked',{exact:true}).waitFor()
  await shot(page,width,'04-block')

  // Compare actual cell text on every filter combination. Execute changes in
  // one browser task so the periodic refresh cannot mask a server-side filter.
  const counts = await page.evaluate(data=>{
    const account = document.querySelector('#account')
    const direction = document.querySelector('#direction')
    const start = performance.getEntriesByType('resource').length
    function check() {
      const expected = data.transactions.filter(t=>
        (!account.value || t.slot===Number(account.value)) && (!direction.value || t.direction===direction.value))
      const rows = [...document.querySelectorAll('#transactions tbody tr')]
      if (rows.length !== expected.length) throw Error('Wrong transaction count')
      const count = document.querySelector('#count').textContent
      if (count !== 'Showing '+rows.length+' of '+data.transactions.length+' stored transactions') throw Error('Wrong matched count')
      for (const [i,t] of expected.entries()) {
        const cells = [...rows[i].cells].map(c=>c.textContent)
        const formatted = Number(t.amount).toLocaleString('en-IN',{minimumFractionDigits:2})
        if (cells[1] !== '•••• '+t.last4 || cells[2]!==t.description ||
          cells[3] !== (t.direction==='Debit'?formatted:'—') ||
          cells[4] !== (t.direction==='Credit'?formatted:'—')) throw Error('Wrong ledger row')
      }
    }
    if (account.value || direction.value) throw Error('Initial selection must show all')
    check()
    for (const option of account.options) {
      account.value = option.value
      account.dispatchEvent(new Event('change'))
      check()
      for (const side of direction.options) {
        direction.value = side.value
        direction.dispatchEvent(new Event('change'))
        check()
      }
    }
    return [performance.getEntriesByType('resource').length-start,account.options.length,direction.options.length]
  },data)
  assert.deepEqual(counts,[0,3,3])
  await page.selectOption('#account','1')
  await page.selectOption('#direction','Debit')
  const updated = page.waitForResponse(r=>r.url().endsWith('/records/1') && r.ok())
  await page.click('#refresh')
  await updated
  assert.equal(await page.inputValue('#account'),'1')
  assert.equal(await page.inputValue('#direction'),'Debit')
  await page.evaluate(()=>scrollTo(0,0))
  await shot(page,width,'07-filtered')

  await page.click('#find')
  await page.waitForFunction(()=>document.querySelectorAll('#results button').length===100)
  for (const needle of [data.name,data.mobile_last4,data.cif_last4]) {
    await page.fill('#query',needle)
    assert.ok(await page.locator('#results').getByText(/Customer 001/).count())
  }
  await page.fill('#query','missing-customer')
  assert.equal(await page.locator('#results button').count(),0)
  await page.click('#close')

  // A late response for another customer must never repopulate this screen,
  // even when a transport fails to honour cancellation.
  await page.evaluate(()=>{
    const realFetch = window.fetch
    window.fetch = async (url,options)=>{
      if (url !== 'records/37') return realFetch(url,options)
      const result = await realFetch(url,{cache:'no-store'})
      await new Promise(resolve=>{window.releaseRecords=resolve})
      return result
    }
  })
  await choose(page,37)
  await page.waitForFunction(()=>window.releaseRecords)
  assert.ok(await page.isHidden('#records'))
  assert.equal(await page.locator('#holdings article,#transactions tbody tr,#changes tr,#legacy tr').count(),0)
  assert.ok(!(await page.locator('main').textContent()).includes(data.name))
  await choose(page,11)
  await page.locator('#records').waitFor()
  await page.evaluate(()=>window.releaseRecords())
  await page.waitForFunction(()=>document.querySelector('h1').textContent.startsWith('Customer 011  ·'))
  assert.equal(await page.locator('article p').count(),4)
  assert.equal(await page.inputValue('#account'),'')
  assert.equal(await page.inputValue('#direction'),'')
  await page.evaluate(()=>scrollTo(0,0))
  await shot(page,width,'08-missing')

  // The third account of synthetic customer 023 has debits only.
  await choose(page,23)
  await page.locator('#holdings').getByText('Not recorded',{exact:true}).waitFor()
  await page.selectOption('#account','3')
  await page.selectOption('#direction','Credit')
  await page.locator('#empty').waitFor()
  assert.match(await page.textContent('#count'),/^Showing 0 of [1-9]/)
  assert.equal(await page.locator('#transactions tbody tr').count(),0)
  return page
}

async function checkRefresh(page,number,width,shot) {
  assert.equal(await page.inputValue('#account'),'')
  assert.equal(await page.inputValue('#direction'),'')
  await page.locator('#changes tbody').waitFor()
  await page.locator('#changes').getByText('Off',{exact:true}).waitFor()
  const checked = page.waitForResponse(r=>r.url().endsWith('/records/'+number) && r.ok())
  await page.click('#refresh')
  await checked
  await page.evaluate(()=>scrollTo(0,0))
  await shot(page,width,'05-records')
  await page.route('**/records/*', route=>route.abort())
  await page.click('#refresh')
  await page.getByText(/Stale data/).waitFor()
  await page.evaluate(()=>scrollTo(0,0))
  await shot(page,width,'06-stale')
  await choose(page,100)
  await page.getByText('Database unavailable').waitFor()
  assert.ok(await page.isHidden('#records'))
  const cleared = await page.locator('#summary,#holdings,#transactions tbody,#changes,#legacy').allTextContents()
  assert.equal(cleared.join(''),'')
  await page.unroute('**/records/*')
  await page.click('#refresh')
  await page.locator('#records').waitFor()
  assert.ok((await page.textContent('h1')).startsWith('Customer 100'))
  assert.equal(await page.evaluate(()=>localStorage.length+sessionStorage.length),0)
  await signOut(page)
  await page.close()
}
module.exports = {signIn,signOut,openRecords,choose,checkRefresh}
