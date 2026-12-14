// Shared by the local test bridge and live loopback transport.
const localPhone = (() => {
  let view, owner, digits = '', busy = false
  const labels = {
    answer:'Product terms', clarify:'Clarification', verify:'Microphone paused',
    read:'Account details', confirm:'Confirm on keypad', applied:'Bank confirmed',
    cancelled:'Cancelled', handoff:'Help available', pending:'Status pending',
    receipt_pending:'Receipt pending', acknowledged:'Request received'
  }

  async function send(action, value, expected = view) {
    const call = session.call
    if (!call || !session.endpoint || busy || expected !== view) return
    busy = true
    digits = ''
    session.interrupt()
    try {
      const result = await window.localEvent(action, value, expected?.cursor)
      if (call !== session.call || expected !== view) return
      if (window.liveMode) return
      if (!result?.cursor || result.bank !== 'SIMULATED') throw Error()
      apply(result)
    } catch {
      if (call === session.call) session.close('unavailable')
    } finally {
      if (call === session.call) busy = false
    }
  }

  function apply(result) {
      view = result
      session.language = result.language === 'hinglish' ? 'mix' : result.language
      const pause = ['verify','confirm'].includes(result.kind)
      if (window.liveMode) {
        session.endpoint.capture(!pause && session.mic && !session.muted && !['acknowledged','receipt_pending'].includes(result.kind))
        session.show(pause ? 'keypad' : 'ready')
      } else if (pause !== (session.state === 'keypad')) session.keypad()
      else session.show(session.state)
  }

  function paint(current) {
    if (owner !== current.call) {
      if (owner) window.localEvent('end').catch(() => {})
      digits = ''
      view = null
      busy = false
      owner = current.call
    }
    const keys = $('.keys'), action = $('#action')
    keys.replaceChildren()
    $('#pad').hidden = true
    document.body.dataset.reply = view?.kind || ''
    $('.orbx').classList.toggle('small', !!view)
    const row = $('.row2')
    if (row) row.replaceWith(action)
    $('.cardv')?.remove()
    $('.dots')?.remove()
    const cancel = $('#cancel')
    if (cancel) cancel.remove()
    if (!view) return
    const {kind, text, ref, queue, sources} = view
    const expected = view
    const verify = kind === 'verify', confirm = kind === 'confirm'
    $('nav').hidden = true
    $('.status').textContent = labels[kind]
    $('#prompt').textContent = text
    $('#prompt').lang = view.language === 'hi' ? 'hi' : 'en'
    const detail = $('#detail')
    detail.textContent = (ref && ['acknowledged','receipt_pending'].includes(kind) ? 'BV-'+ref+' · ' : '') +
      (verify ? 'Demo only · Never enter a real code.' : confirm ? 'Microphone paused.' :
        current.muted ? 'Muted.' : current.mic ? 'Microphone on.' : 'Listen only.') + (window.liveMode ? '' : ' Live STT unavailable.')
    if (sources.length) {
      detail.textContent = [...new Set(sources.map(p =>
        [p.source, p.section.at(-1), p.page && 'p. '+p.page, p.effective_date].filter(Boolean).join(' · ')
      ))].join(' / ')
    }
    keys.hidden = !verify
    action.hidden = true
    function button(label, event) {
      action.hidden = false
      action.textContent = label
      action.onclick = () => send(event, null, expected)
    }
    if (verify) {
      const prompt = $('#prompt')
      const mask = document.createElement('div')
      mask.className = 'dots'
      prompt.after(mask)
      for (let i=0;i<8;i++) mask.append(document.createElement('i'))
      function dots() {
        Array.from(mask.children).forEach((dot,i)=>dot.classList.toggle('f',i<digits.length))
      }
      dots()
      for (const key of '123456789⌫0✓') {
        const b = document.createElement('button')
        b.textContent = key
        b.onclick = () => {
          if (busy || expected !== view || current.state !== 'keypad') return
          if (key === '✓') {
            if (digits.length === 8) send('verify', digits, expected)
          } else if (key === '⌫') digits = digits.slice(0,-1)
          else if (digits.length < 8) digits += key
          dots()
        }
        keys.append(b)
      }
      button('Cancel','cancel')
    } else if (confirm) {
      button('1 · Confirm','confirm')
      const other = action.cloneNode()
      other.id = 'cancel'
      other.textContent = '2 · Cancel'
      other.onclick = () => send('cancel', null, expected)
      const card = document.createElement('div')
      card.className = 'cardv'
      const caption = document.createElement('span')
      caption.textContent = 'Debit · SIMULATED'
      card.append(caption, '•••• •••• •••• '+view.label)
      $('#prompt').before(card)
      const buttons = document.createElement('div')
      buttons.className = 'row2'
      action.before(buttons)
      buttons.append(action,other)
    } else if (kind === 'receipt_pending') button('Retry delivery','retry')
    else if (queue) button('Send to '+queue,'accept')
  }

  if (window.localEvent && !window.liveMode) window.syntheticTurn = key => send('turn', key)
  return {apply,paint, current:()=>view, label:reply=>labels[reply.kind]}
})()
