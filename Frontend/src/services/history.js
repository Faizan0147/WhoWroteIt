const KEY = 'whowroteit_history'

export function getHistory() {
  try {
    return JSON.parse(localStorage.getItem(KEY)) || []
  } catch {
    return []
  }
}

export function saveToHistory(entry) {
  const list = getHistory()
  list.unshift({ id: Date.now(), date: new Date().toISOString(), ...entry })
  localStorage.setItem(KEY, JSON.stringify(list.slice(0, 50)))
}

export function clearHistory() {
  localStorage.removeItem(KEY)
}