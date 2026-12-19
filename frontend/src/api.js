export const API_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '')

export const STATUSES = ['Daxil oldu', 'Yoxlamada', 'Yönləndirildi', 'İcrada', 'Bağlandı', 'Rədd edildi']
export const REJECTED = 'Rədd edildi'

export class ApiError extends Error {}

async function request(path, options = {}) {
  let res
  try {
    res = await fetch(API_URL + path, options)
  } catch {
    throw new ApiError('Server ilə əlaqə yoxdur')
  }
  let data = null
  try {
    data = await res.json()
  } catch {
    data = null
  }
  if (!res.ok) {
    const detail = data?.detail
    const msg = typeof detail === 'string' ? detail : detail ? JSON.stringify(detail) : `Xəta: ${res.status}`
    throw new ApiError(msg)
  }
  return data
}

function postJson(path, body) {
  return request(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

export const api = {
  departments: () => request('/departments'),
  documents: (params = {}) => {
    const q = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '' && v !== false) q.set(k, String(v))
    })
    const qs = q.toString()
    return request('/documents' + (qs ? `?${qs}` : ''))
  },
  document: (id) => request(`/documents/${id}`),
  upload: (file) => {
    const fd = new FormData()
    fd.append('file', file)
    return request('/documents/upload', { method: 'POST', body: fd })
  },
  batchPrepare: (files) => {
    const fd = new FormData()
    for (const f of files) fd.append('files', f)
    return request('/documents/batch/prepare', { method: 'POST', body: fd })
  },
  batchStart: (batchId) => request(`/documents/batch/${batchId}/start`, { method: 'POST' }),
  batchCancel: (batchId) => request(`/documents/batch/${batchId}`, { method: 'DELETE' }),
  analyze: (id) => request(`/documents/${id}/analyze`, { method: 'POST' }),
  review: (id, department_id, comment, co_departments) =>
    postJson(`/documents/${id}/review`, {
      department_id: Number(department_id),
      comment: comment || null,
      ...(co_departments ? { co_departments } : {}),
    }),
  setStatus: (id, status) => postJson(`/documents/${id}/status`, { status }),
  stats: () => request('/stats'),
  mailStatus: () => request('/mail/status'),
  mailPoll: () => request('/mail/poll', { method: 'POST' }),
}

export const fileUrl = (doc) => (doc?.file_url ? API_URL + doc.file_url : `${API_URL}/documents/${doc?.id}/file`)
