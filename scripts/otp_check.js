// SIMULATED only. Exercise the real keypad without exporting an issued code.
const assert = require('node:assert/strict')

async function checkCard(page,mobile) {
  await page.locator('#otp').waitFor()
  assert.ok(await page.evaluate(last4=>{
    const card = document.querySelector('#otp')
    const code = document.querySelector('#otp-code').textContent
    return /^\d{6}$/.test(code) &&
      card.textContent.includes('SIMULATED SMS to your registered mobile ••••'+last4+':') &&
      card.textContent.includes('In production this one-time code is delivered by SMS to your registered mobile number. It is shown here only for the demo.') &&
      !document.querySelector('.feed').textContent.includes(code) &&
      !document.querySelector('#prompt').textContent.includes(code) &&
      !JSON.stringify(localPhone.current()).includes(code) &&
      !fake.tracks.at(-1).enabled
  },mobile.slice(-4)))
}

async function enterOtp(page) {
  await page.evaluate(()=>{
    for (const d of document.querySelector('#otp-code').textContent) {
      [...document.querySelectorAll('.keys button')].find(b=>b.textContent===d).click()
    }
  })
  assert.equal(await page.locator('.dots .f').count(),6)
}

async function cleared(page) {
  assert.ok(await page.evaluate(()=>document.querySelector('#otp').hidden &&
    !document.querySelector('#otp-code').textContent &&
    !document.querySelector('#otp-mobile').textContent))
}

// Never persist an issued credential in any screenshot or CI artifact.
// Substitute a six-digit visual example just for the capture.
async function screenshot(page,options) {
  const card = page.locator('#otp-code')
  if (!await card.isVisible()) return page.screenshot(options)
  await card.evaluate(node=>{
    const sample = node.cloneNode(false)
    sample.removeAttribute('id')
    sample.textContent = '123456'
    node.hidden = true
    node.after(sample)
  })
  try {
    await page.screenshot(options)
  } finally {
    await card.evaluate(node=>{
      node.nextElementSibling.remove()
      node.hidden = false
    })
  }
}

module.exports = {checkCard,enterOtp,cleared,screenshot}
