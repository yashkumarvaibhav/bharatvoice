'use strict'
const find = selector => document.querySelector(selector)
const menu = find('select')
const languages = {en:'English', hi:'Hindi', hinglish:'Hinglish'}
let calls = [], selected, busy = false, online = false

function node(tag, text, style) {
  const element = document.createElement(tag)
  if (text != null) element.textContent = text
  if (style) element.className = style
  return element
}

function line(left, right) {
  const row = node('div', null, 'line')
  row.append(left, right)
  return row
}

function render() {
  const visible = calls.filter(c => !menu.value || c.team === menu.value)
  const current = visible.find(c => c.ticket === selected) || visible[0]
  const list = find('#list'), detail = find('article'), history = find('ol')
  for (const element of [list, detail, history]) element.replaceChildren()
  if (!current) {
    detail.append(node('h1','No transfers'),node('p','Choose another team or refresh the queue.'))
    return
  }
  selected = current.ticket
  for (const call of visible) {
    const button = node('button')
    button.classList.toggle('active', call === current)
    button.setAttribute('aria-pressed', String(call === current))
    const status = call.received ? call.assignment : 'Receipt pending'
    button.append(line(node('strong',call.team),node('small','#'+call.ref)),
      node('b',call.reason), node('small',languages[call.language]+' · '+status))
    button.onclick = () => {
      selected = call.ticket
      render()
      find('.active').focus({preventScroll:true})
    }
    list.append(button)
  }
  list.scrollLeft = find('.active').offsetLeft - list.offsetLeft
  const {team, language, reason, verified, received, assignment, events} = current
  const identity = verified ? 'Verified at handoff' : 'Verification pending'
  const next = {
    'Card Disputes':'Review the disputed payment with the caller.',
    Cards:'Check the current card state before taking any action.',
    Fraud:'Review the security concern before discussing account details.',
    Loans:'Clarify the loan enquiry with the caller.',
    General:'Confirm which service the caller needs.'
  }[team]
  const decision = events.filter(e => e.event === 'policy_decision').at(-1)
  const summary = node('dl')
  const steps = events.some(e => e.event === 'bank_call' && e.detail === 'RECONCILE')
    ? 'Control checked the bank status after an error. Review the result below.'
    : events.some(e => e.event === 'bank_call')
      ? 'See the bank results in the timeline.'
      : 'No bank call was recorded.'
  const clarifications = events.filter(e => e.event === 'dialogue' && e.detail === 'clarify').length
  if (clarifications) summary.append(line(node('dt','Clarifications'),node('dd',clarifications)))
  if (decision) summary.append(line(node('dt','Control outcome'),node('dd',decision.detail)))
  summary.append(line(node('dt','Queue receipt'),node('dd',received?'Acknowledged':'Pending')),
    line(node('dt','Assigned to'),node('dd',assignment === 'Waiting'?'Unassigned':assignment === 'Assigned to you'?'You':'Another agent')))
  detail.append(line(node('strong','BV-'+current.ref),node('span',identity,verified?'chip ok':'chip')),
    node('h1',reason), node('p',team+' · '+languages[language]),
    node('blockquote',next),node('h3','Redacted handoff'),
    node('p',steps+' '+(verified?'Recheck identity before disclosure. ':'Verify identity before disclosure. ')+
      (received?team+' acknowledged the request.':'Delivery is unconfirmed. Await a receipt before assignment.')),summary)
  if (received && assignment !== 'Assigned to another agent') {
    const mine = assignment === 'Assigned to you'
    const action = node('button',mine?'Return to queue':'Accept transfer','btn btn-primary')
    action.disabled = busy
    action.onclick = () => sync('/queue/'+current.ticket+'/'+(mine?'release':'claim'))
    detail.append(action)
  }
  for (const event of events) {
    const item = node('li')
    const time = node('time',event.at.slice(11,23)+' UTC')
    time.dateTime = event.at
    time.title = event.at
    const title = event.event.replaceAll('_',' ')
    item.append(time,node('b',title[0].toUpperCase()+title.slice(1)))
    if (event.detail) item.append(node('small',event.detail.replaceAll('_',' ')))
    history.append(item)
  }
}

function analytics(rows) {
  const sum = key => rows.reduce((n,row)=>n+row[key],0)
  find('#totals').textContent = 'All teams · '+sum('calls')+' calls · '+sum('unresolved')+
    ' unresolved · '+sum('clarifications')+' clarifications'
  for (const [id,key] of [['#bars','unresolved'],['#friction','high_friction']]) {
    const panel = find(id)
    panel.replaceChildren()
    for (const row of rows.filter(r => r[key])) {
      const label = row.reason+' · '+languages[row.language]
      const bar = node('progress')
      bar.max = sum(key)
      bar.value = row[key]
      bar.setAttribute('aria-label',label)
      panel.append(line(node('span',label),node('b',row[key])),bar)
    }
    if (!panel.children.length) panel.append(node('p','No matching journeys'))
  }
}

async function sync(path) {
  if (busy) return
  busy = true
  find('#refresh').disabled = true
  find('#notice').textContent = ''
  const button = find('article button')
  if (button) button.disabled = true
  try {
    if (path) {
      const change = await fetch(path,{method:'POST',headers:{'X-Console':'1'}})
      if (change.status === 409) find('#notice').textContent = 'Assignment changed. Review the updated queue.'
      else if (!change.ok) throw Error()
    }
    const response = await fetch('/queue')
    if (!response.ok) throw Error()
    const data = await response.json()
    calls = data.calls
    analytics(data.report)
    busy = false
    online = true
    tab(active)
  } catch {
    find('#notice').textContent = 'Queue unavailable. Refresh to check the latest assignment.'
    find('main').hidden = find('#analytics').hidden = true
    online = false
    calls = []
  } finally {
    busy = false
    find('#refresh').disabled = false
  }
}

let active = 0
const tabs = document.querySelectorAll('nav [aria-selected]')
function tab(index) {
  if (!online) return
  active = index
  tabs.forEach((button,i)=>button.setAttribute('aria-selected',String(i===index)))
  find('main').hidden = !!index
  find('#analytics').hidden = !index
  if (!index) render()
}
menu.onchange = render
tabs.forEach((button,i)=>button.onclick=()=>tab(i))
find('#refresh').onclick = () => sync()
sync()
