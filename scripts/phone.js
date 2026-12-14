const { chromium } = require('playwright-core')
const { execFile } = require('node:child_process')
const { promisify } = require('node:util')
const { pathToFileURL } = require('node:url')
const path = require('node:path')

const url = pathToFileURL(path.resolve(__dirname, '../web/softphone.html')).href
async function synthesize(language) {
  if (!['en','hi','mix'].includes(language)) throw Error('Unknown prompt')
  const {stdout} = await promisify(execFile)('python3',
    [path.join(__dirname, '../voice/speak.py'), language], {timeout: 4000})
  return JSON.parse(stdout)
}

async function launch(headless = true) {
  return chromium.launch({channel: 'chrome', headless})
}

async function phone(browser, provider = synthesize, localEvent) {
  const page = await browser.newPage({offline: true, viewport: null})
  if (provider) await page.exposeBinding('stockGreeting', ({frame}, lang) => {
    if (frame !== page.mainFrame() || frame.url() !== url) throw Error('Wrong page')
    return provider(lang)
  })
  if (localEvent) await page.exposeBinding('localEvent', ({frame}, ...args) => {
    if (frame !== page.mainFrame() || frame.url() !== url) throw Error('Wrong page')
    return localEvent(...args)
  })
  await page.goto(url)
  return page
}
module.exports = { launch, phone, synthesize }

if (require.main === module) (async () => {
  const browser = await launch(false)
  const page = await phone(browser)
  page.on('close', () => browser.close())
})()
