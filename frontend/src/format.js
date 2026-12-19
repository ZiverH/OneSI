export const dash = (v) => (v === null || v === undefined || v === '' ? '—' : v)

export function fmtDate(value) {
  if (!value) return '—'
  const m = String(value).match(/^(\d{4})-(\d{2})-(\d{2})/)
  if (!m) return String(value)
  return `${m[3]}.${m[2]}.${m[1]}`
}

export function fmtDateTime(value) {
  if (!value) return '—'
  const d = new Date(value)
  if (isNaN(d)) return String(value)
  const p = (n) => String(n).padStart(2, '0')
  return `${p(d.getDate())}.${p(d.getMonth() + 1)}.${d.getFullYear()} ${p(d.getHours())}:${p(d.getMinutes())}`
}

export function fmtAmount(v) {
  if (v === null || v === undefined || v === '') return '—'
  const n = Number(v)
  if (isNaN(n)) return String(v)
  return n.toLocaleString('az-AZ', { maximumFractionDigits: 2 }) + ' AZN'
}

export const pct = (v) => (v === null || v === undefined || isNaN(Number(v)) ? '—' : `${Math.round(Number(v) * 100)}%`)
