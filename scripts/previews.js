// Generate inert HTML from the real UI with a fixed SIMULATED queue, offline.
// No screenshots, live data, executable frame scripts or console endpoints.
const fs = require('node:fs')
const {pathToFileURL} = require('node:url')
const {launch,phone} = require('./phone')

async function render(browser) {
  const agent = await browser.newPage({offline:true})
  await agent.route('**/console.js',route=>route.fulfill({path:'web/console.js'}))
  await agent.addInitScript(()=>{
    window.fetch = async () => ({ok:true,json:()=>({report:[],calls:[{
      team:'Card Disputes',reason:'Unrecognised card payment',language:'hinglish',
      verified:false,received:true,ref:12,ticket:'example',assignment:'Waiting',
      events:['dialogue','offer','delivery_attempt','receipt'].map((event,i)=>({
        event,at:'2026-12-14T13:42:0'+i+'.000Z'
      }))
    }]})})
  })
  await agent.goto(pathToFileURL('web/console.html').href)
  await agent.waitForSelector('#list .active',{timeout:3000})
  const panel = await agent.evaluate(()=>{
    document.querySelector('script').remove()
    document.querySelector('header a').removeAttribute('href')
    return document.body.innerHTML
  })
  const css = await agent.locator('style').textContent()
  const device = await phone(browser, null)
  const screen = await device.evaluate(()=>{
    session.endpoint = {}
    session.mic = true
    session.show('speaking')
    document.querySelector('#detail').textContent = 'Listening · Speak to interrupt.'
    document.querySelector('#pad').hidden = true
    return document.querySelector('.bar').outerHTML+'<div class="page">'+document.querySelector('.device').outerHTML+'</div>'
  })
  const preview = (style,body) => '<!doctype html><meta charset="utf-8">'+
    '<link rel="stylesheet" href="'+style+'"><body inert>'+body+'</body>'
  return {
    '.win':preview('/assets/preview.css',panel),
    '.phone':preview('/web/phone.css',screen),
    css:'@import url("/assets/base.css");\n'+css
  }
}

;(async()=>{
  const browser = await launch()
  try {
    const {css,...screens} = await render(browser)
    fs.writeFileSync('web/assets/preview.css',css)
    fs.writeFileSync('web/assets/previews.js','// SIMULATED DOM from scripts/previews.js\n'+
      Object.entries(screens).map(([target,html])=>
        "document.querySelector('"+target+" iframe').srcdoc = "+JSON.stringify(html)).join('\n')+'\n')
  } finally { await browser.close() }
})()
