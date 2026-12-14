const {launch, phone} = require('./phone')
const {installMic, tone} = require('../tests/voice-fixture')
const fs = require('node:fs')

async function capture(browser, width, height = 960) {
  const page = await phone(browser, tone)
  await page.setViewportSize({width, height})
  await page.emulateMedia({reducedMotion: 'reduce'})
  await installMic(page)
  const dir = 'docs/reports/02-screens/' + width + (height === 720 || height === 900 ? 'x' + height : '')
  fs.mkdirSync(dir, {recursive:true})
  async function shot(state, name = state) {
    await page.waitForSelector('body[data-state="' + state + '"]', {timeout:3000})
    await page.mouse.move(0,0)
    if (await page.evaluate(() => document.documentElement.scrollWidth > innerWidth ||
      document.querySelector('.screen').scrollWidth > document.querySelector('.screen').clientWidth))
      throw Error('Overflow at ' + width + ' in ' + name)
    const problem = await page.evaluate(() => {
      const screen = document.querySelector('.screen')
      if (screen.scrollHeight > screen.clientHeight + 1 || screen.scrollTop || scrollY) return 'phone scroll'
      for (const button of document.querySelectorAll('footer button:not([hidden]), #action:not([hidden])')) {
        const rect = button.getBoundingClientRect()
        if (rect.bottom > innerHeight || !button.contains(document.elementFromPoint(
          rect.x + rect.width/2, rect.bottom - 5))) return button.id
      }
      if (innerWidth > 1000 && document.querySelector('.hood').getBoundingClientRect().bottom > innerHeight)
        return 'panel'
    })
    if (problem) throw Error([width, height, name, problem].join(' '))
    await page.screenshot({path: dir + '/' + name + '.jpg', quality: 89, fullPage:width <= 1000})
  }
  const click = selector => page.click(selector)
  await shot('idle')
  await page.evaluate(() => fake.mode = 'pending')
  await click('#start')
  await shot('connecting')
  await page.evaluate(() => fake.release())
  await page.waitForFunction(() => /^[0-9]+:[0-9]+$/.test(document.querySelector("#elapsed").textContent) && document.querySelector("#elapsed").textContent !== "00:00", null, {timeout:4000})
  await shot('speaking','english')
  await click('[data-lang=hi]')
  await shot('speaking','hindi')
  await click('[data-lang=mix]')
  await shot('speaking','hinglish')
  await click('#mute')
  await shot('speaking','muted')
  await click('#mute')
  await page.evaluate(() => fake.volume.gain.value = 0.5)
  await shot('interrupted')
  await click('#pad')
  await shot('keypad')
  await click('#action')
  await shot('ready')
  await page.evaluate(() => fake.tracks[0].dispatchEvent(new Event('ended')))
  await shot('lost')
  await page.evaluate(() => fake.mode = 'deny')
  await click('#start')
  await shot('denied')
  await click('#action')
  await shot('speaking', 'listen-only')
  await click('#end')
  await shot('ended')
  await page.evaluate(() => session.transport.synthesize = () => new Promise(()=>{}))
  await click('#action')
  await shot('preparing')
  await page.evaluate(() => session.transport.synthesize = () => Promise.reject())
  await click('[data-lang=en]')
  await shot('fallback')
  await click('#end')
  await page.evaluate(() => session.transport.open = () => Promise.reject())
  await click('#action')
  await shot('unavailable')
  await page.close()
}

async function run() {
  const browser = await launch()
  try {
    await capture(browser,1280,720)
    await capture(browser,1440,900)
    await capture(browser,360,800)
    await capture(browser,390,844)
    for (const width of [768,1024,1280,1440,1920]) await capture(browser,width)
  } finally { await browser.close() }
}
run()
