const form = document.querySelector('form')
const error = form.querySelector('[role=alert]')
const submit = form.querySelector('button')
const user = document.querySelector('#user')
const password = document.querySelector('#password')

form.onsubmit = async event => {
  event.preventDefault()
  if (submit.disabled) return
  submit.disabled = true
  error.textContent = ''
  try {
    const pending = fetch('login', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body:JSON.stringify({user:user.value,password:password.value}),
      cache:'no-store', redirect:'error', signal:AbortSignal.timeout(8000)
    })
    password.value = ''
    const response = await pending
    if (response.status === 204) {
      form.reset()
      location.replace('./')
      return
    }
    if (response.status !== 401) throw Error()
    error.textContent = 'Incorrect user ID or password. Try again.'
  } catch {
    error.textContent = 'Sign-in is unavailable. Please try again.'
  }
  password.value = ''
  submit.disabled = false
  password.focus()
}
window.addEventListener('pagehide',()=>form.reset())
