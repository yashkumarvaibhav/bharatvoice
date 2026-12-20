const $ = selector => document.querySelector(selector)
const customer = n => 'Customer ' + String(n).padStart(3,'0')
const masked = ending => '•••• ' + ending
const states = {UNBLOCKED:'Unblocked', TEMPORARY:'Temporarily blocked', PERMANENT:'Permanently blocked'}
const actions = {temporary_block:'Block', permanent_block:'Permanent block', unblock:'Unblock'}
const onOff = value => value ? 'On' : 'Off'
const historyValue = value => typeof value === 'boolean' ? onOff(value)
  : ({TEMPORARY:'Temporary', PERMANENT:'Permanent', UNBLOCKED:'Unblocked'})[value]
const amount = new Intl.NumberFormat('en-IN',{minimumFractionDigits:2,maximumFractionDigits:2})
const rupees = value => 'Rs ' + amount.format(value).replace(/\.00$/,'')
const date = new Intl.DateTimeFormat('en-GB',{day:'2-digit',month:'short',year:'numeric',timeZone:'UTC'})
const day = iso => date.format(new Date(iso+'T00:00:00Z'))
const account = $('#account'), direction = $('#direction'), statusLine = $('[role=status]')
const finder = $('dialog'), query = $('#query')
let selected = 1, current = null, request, lastCheck = 0, lastTime
let directory = [], searchRequest

function element(tag,text,style) {
  const el = document.createElement(tag)
  if (text != null) el.textContent = text
  if (style) el.className = style
  return el
}

function product(title, entries, wide=false) {
  const box = element('article',null,wide?'wide':'')
  box.append(element('h3',title))
  if (!entries.length) {
    box.append(element('p','None on record.'))
    return box
  }
  const list = element('dl')
  for (const [name,...values] of entries) {
    const field = element('dd')
    for (const value of values) field.append(element('span',value))
    list.append(element('dt',name),field)
  }
  box.append(list)
  return box
}

function holdings({savings,fd,loan,cards,credit}) {
  const boxes = [
    product('Savings accounts',savings.map(s=>[masked(s.last4)+'  '+s.type,rupees(s.balance)])),
    product('Fixed deposit',fd ? [
      ['Balance',rupees(fd.balance)],['Interest rate',fd.rate_pct+'%'],['Matures',day(fd.maturity)]
    ] : []),
    product('Loan',loan ? [
      ['Balance',rupees(loan.balance)],['EMI / due',rupees(loan.emi_amount),day(loan.due)],
      ['Paid / remaining',loan.paid,loan.remaining]
    ] : [])
  ]
  if (!cards.length) boxes.push(product('Debit card',[],true))
  for (const card of cards) {
    boxes.push(product('Debit card  '+masked(card.last4),[
      ['Status',states[card.block_state]],
      ['Online / POS / ATM',onOff(card.ecom),onOff(card.pos),onOff(card.atm)]
    ],true))
  }
  const cc = product('Credit card'+(credit?'  '+masked(credit.last4):''),credit ? [
    ['Type',credit.type ?? 'Not recorded'],
    ['Outstanding / limit',rupees(credit.outstanding),rupees(credit.limit)],
    ['Bill / due',day(credit.bill),day(credit.due)]
  ] : [],true)
  if (credit && credit.due < credit.bill) {
    cc.append(element('p','Recorded due date precedes the bill date.','note'))
  }
  boxes.push(cc)
  $('#holdings').replaceChildren(...boxes)
}

function scrollHint() {
  const panel = $('#scroll')
  $('#more').hidden = panel.scrollTop + panel.clientHeight + 1 >= panel.scrollHeight
}
$('#scroll').onscroll = scrollHint
window.addEventListener('resize',scrollHint)

function filterTransactions(resetScroll=true) {
  if (!current) return
  const rows = current.transactions.filter(t =>
    (!account.value || String(t.slot)===account.value) &&
    (!direction.value || t.direction===direction.value))
  const body = document.createDocumentFragment()
  for (const t of rows) {
    const tr = element('tr')
    tr.append(element('td',day(t.date)),element('td',masked(t.last4),'end'),element('td',t.description))
    for (const side of ['Debit','Credit']) {
      const present = side === t.direction
      const cell = element('td',present ? amount.format(t.amount) : '—',present ? 'money' : 'blank')
      if (present) cell.dataset.direction = side
      tr.append(cell)
    }
    body.append(tr)
  }
  $('#transactions tbody').replaceChildren(body)
  $('#empty').hidden = rows.length !== 0
  $('#count').textContent = 'Showing '+rows.length+' of '+current.transactions.length+' stored transactions'
  if (resetScroll) $('#scroll').scrollTop = 0
  scrollHint()
}
account.onchange = direction.onchange = () => filterTransactions()

function historyTable(rows,legacy=false) {
  if (!rows.length) return element('p','No committed changes.')
  const table = element('table')
  const header = table.createTHead().insertRow()
  const titles = ['Time (IST)','Action']
  if (!legacy) titles.push('Before','After')
  for (const title of titles) header.append(element('th',title))
  const body = table.createTBody()
  for (const row of rows) {
    const item = body.insertRow()
    const [recorded,time] = row.at.split('T')
    item.insertCell().textContent = day(recorded)+'  '+time
    const [verb,channel] = row.action.split('_')
    const action = actions[row.action] || (verb==='enable' ? 'Enable ' : 'Disable ')+channel.toUpperCase()
    item.insertCell().append(action+' ',element('span',masked(row.last4),'end'))
    if (!legacy) item.append(element('td',historyValue(row.before)),element('td',historyValue(row.after)))
  }
  return table
}

function render(data) {
  const previous = current
  current = data
  $('h1').textContent = customer(data.number)+'  ·  '+data.name
  $('#summary').replaceChildren(element('span','Mobile '+masked(data.mobile_last4)),
    element('span','CIF '+masked(data.cif_last4)),element('span','Illustrative data'))
  holdings(data)
  if (JSON.stringify(previous?.savings)!==JSON.stringify(data.savings)) {
    const slot = account.value
    account.replaceChildren(new Option('All accounts',''),
      ...data.savings.map(s=>new Option(masked(s.last4)+' '+s.type,s.slot)))
    if (data.savings.some(s=>String(s.slot)===slot)) account.value = slot
  }
  $('#records').hidden = false
  filterTransactions(!previous)
  $('#changes').replaceChildren(historyTable(data.changes))
  $('details').hidden = !data.legacy.length
  $('#legacy').replaceChildren(...(data.legacy.length ? [historyTable(data.legacy,true)] : []))
  lastTime = data.checked.split('T')[1]
  lastCheck = Date.now()
  statusLine.textContent = 'Database checked at '+lastTime+' IST'
  $('footer').classList.remove('stale')
}

// Invalidate both the request and all rendered data before switching owners.
function clearRecord() {
  request?.abort()
  request = current = null
  lastCheck = 0
  $('h1').textContent = customer(selected)
  $('#records').hidden = true
  for (const selector of ['#summary','#holdings','#transactions tbody','#count','#changes','#legacy']) {
    $(selector).replaceChildren()
  }
  account.replaceChildren(new Option('All accounts',''))
  direction.value = ''
  $('details').open = false
  $('details').hidden = true
  $('footer').classList.remove('stale')
  statusLine.textContent = 'Checking database…'
}
function stale() {
  $('footer').classList.add('stale')
  statusLine.textContent = lastCheck ? 'Stale data · Last checked at '+lastTime+' IST' : 'Database unavailable'
}
let locked = false
function lockViewer() {
  locked = true
  clearRecord()
  finder.close()
  clearDirectory()
  $('main').hidden = true
}
function signIn() {
  lockViewer()
  location.replace('./')
}
$('#logout').onclick = async () => {
  lockViewer()
  $('#logout').disabled = true
  try {
    const response = await fetch('logout',{
      method:'POST',headers:{'Content-Type':'application/json'},body:'{}',
      cache:'no-store',redirect:'error',signal:AbortSignal.timeout(8000)
    })
    if (response.status !== 204) throw Error()
    location.replace('./')
  } catch {
    $('#logout').disabled = false
    $('#logout').textContent = 'Retry sign out'
  }
}
async function refresh() {
  if (locked) return
  request?.abort()
  const controller = request = new AbortController()
  const timeout = setTimeout(()=>controller.abort(),4500)
  try {
    const response = await fetch('records/'+selected,{signal:controller.signal,cache:'no-store'})
    if (request !== controller) return
    if (response.status===401 || response.status===403) {
      return signIn()
    }
    if (!response.ok) throw Error()
    const data = await response.json()
    if (controller !== request) return
    if (data.number !== selected || data.bank !== 'SIMULATED') throw Error()
    render(data)
  } catch {
    if (controller === request) stale()
  } finally { clearTimeout(timeout) }
}

function search() {
  const needle = query.value.toLowerCase().trim()
  const matches = directory.filter(row=>
    [customer(row.number),row.name,row.mobile_last4,row.cif_last4].some(v=>v.toLowerCase().includes(needle)))
  $('#matches').textContent = matches.length+' of '+directory.length+' customers'
  $('#results').replaceChildren(...matches.map(row=>{
    const button = element('button', customer(row.number)+' · '+row.name)
    button.append(element('span','Mobile '+masked(row.mobile_last4)+'   /   CIF '+masked(row.cif_last4),'meta'))
    button.onclick = () => {
      selected = row.number
      clearRecord()
      finder.close()
      refresh()
    }
    return button
  }))
  $('#results').scrollTop = 0
}
$('#find').onclick = async () => {
  finder.showModal()
  $('#matches').textContent = 'Loading customers…'
  const controller = searchRequest = new AbortController()
  const timeout = setTimeout(()=>controller.abort(),4500)
  try {
    const response = await fetch('customers',{signal:controller.signal,cache:'no-store'})
    if (controller !== searchRequest) return
    if (response.status===401 || response.status===403) {
      return signIn()
    }
    if (!response.ok) throw Error()
    const data = await response.json()
    if (controller !== searchRequest || !finder.open) return
    directory = data.customers
    search()
  } catch {
    if (controller === searchRequest) $('#matches').textContent = 'Customer list unavailable. Reopen to retry.'
  } finally { clearTimeout(timeout) }
}
query.oninput = search
$('#close').onclick = () => finder.close()
function clearDirectory() {
  searchRequest?.abort()
  searchRequest = null
  directory = []
  query.value = ''
  $('#matches').textContent = ''
  $('#results').replaceChildren()
}
finder.onclose = clearDirectory
$('#refresh').onclick = refresh
function poll() {
  if (lastCheck && Date.now()-lastCheck>10000) stale()
  refresh()
}
document.addEventListener('visibilitychange',()=>{ if (!document.hidden) poll() })
window.addEventListener('pagehide',lockViewer)
window.addEventListener('pageshow',event=>{ if (event.persisted) location.reload() })
setInterval(poll,5000)
refresh()
