const KEY = 'onesi_user'

export function getUser() {
  try {
    return JSON.parse(localStorage.getItem(KEY) || 'null')
  } catch {
    return null
  }
}

export function setUser(u) {
  if (u) localStorage.setItem(KEY, JSON.stringify(u))
  else localStorage.removeItem(KEY)
  window.dispatchEvent(new Event('onesi-user'))
}
