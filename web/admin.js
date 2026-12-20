const $ = selector => document.querySelector(selector)
const select = $('select')
const statusLine = $('[role=status]')
const customer = n => 'Customer ' + String(n).padStart(3,'0')
const states = {UNBLOCKED:'Unblocked',TEMPORARY:'Temporarily blocked',PERMANENT:'Permanently blocked'}
const historyValue = v => ({TEMPORARY:'Temporary', PERMANENT:'Permanent'})[v] || display(v)
const actions = {temporary_block:'Block', permanent_block:'Permanent block', unblock:'Unblock'}
const display = value => typeof value === 'boolean' ? value ? 'On' : 'Off' : states[value]
function element(tag,text) {
  const el = document.createElement(tag)
  if (text != null) el.textContent = text
  return el
}
function cardView(card) {
  const box = element('article')
  const heading = element('div')
  const state = element('b',display(card.block_state))
  state.classList.toggle('blocked',card.block_state !== 'UNBLOCKED')
  heading.append(element('h3','Debit card ending '+card.last4),state)
  const channels = element('dl')
  for (const [name,key] of [['Online payments','ecom'],['Point of sale','pos'],['ATM','atm']]) {
    const entry = element('div')
    entry.append(element('dt',name),element('dd',display(card[key])))
    channels.append(entry)
  }
  box.append(heading,channels)
  return box
}
function historyTable(rows,legacy=false) {
  if (!rows.length) return element('p','No committed changes.')
  const table = element('table')
  const header = table.createTHead().insertRow()
  for (const title of ['Time (IST)','Action',...legacy ? [] : ['Before','After']]) header.append(element('th',title))
  const body = table.createTBody()
  for (const row of rows) {
    const item = body.insertRow()
    const [date,time] = row.at.split('T')
    item.insertCell().append(time,element('small',date))
    const [verb,channel] = row.action.split('_')
    const action = actions[row.action] || (verb==='enable' ? 'Enable ' : 'Disable ')+channel.toUpperCase()
    item.insertCell().append(action+' ',element('span','•••• '+row.last4))
    if (!legacy) item.append(element('td',historyValue(row.before)),element('td',historyValue(row.after)))
  }
  return table
}
function render(data) {
  if (select.length !== data.total) {
    select.replaceChildren(...Array.from({length:data.total}, (_,i)=>new Option(customer(i+1),i+1)))
  }
  select.value = data.number
  select.disabled = false
  $('h1').textContent = customer(data.number)
  const count = data.cards.length
  $('#summary').textContent = data.accounts+' savings account'+(data.accounts===1?'':'s')+'   •   '+count+' debit card'+(count===1?'':'s')
  $('#cards').replaceChildren(...count ? data.cards.map(cardView) : [element('p','No debit card on record.')])
  $('#changes').replaceChildren(historyTable(data.changes))
  $('details').hidden = !data.legacy.length
  $('#legacy').replaceChildren(historyTable(data.legacy,true))
  lastTime = data.checked.split('T')[1]
  statusLine.textContent = 'Database checked at '+lastTime+' IST'
  $('footer').classList.remove('stale')
}
let request, lastTime, lastCheck = 0
function stale() {
  $('footer').classList.add('stale')
  statusLine.textContent = lastCheck ? 'Stale data · Last checked at '+lastTime+' IST' : 'Database unavailable'
}
async function refresh() {
  request?.abort()
  const controller = request = new AbortController()
  const timeout = setTimeout(()=>controller.abort(),4500)
  const number = Number(select.value || 1)
  try {
    const response = await fetch('/records/'+number,{signal:controller.signal,cache:'no-store'})
    if (!response.ok) throw Error()
    const data = await response.json()
    if (controller !== request || data.number !== number) return
    render(data)
    lastCheck = Date.now()
  } catch {
    if (controller === request) stale()
  } finally { clearTimeout(timeout) }
}
select.onchange = () => {
  lastCheck = 0
  $('h1').textContent = customer(select.value)
  for (const id of ['summary','cards','changes','legacy']) $('#'+id).replaceChildren()
  $('details').hidden = true
  $('details').open = false
  statusLine.textContent = 'Checking database…'
  refresh()
}
$('button').onclick = refresh
function poll() {
  if (lastCheck && Date.now()-lastCheck>10000) stale()
  refresh()
}
document.addEventListener('visibilitychange',()=>{ if (!document.hidden) poll() })
setInterval(poll,5000)
refresh()
