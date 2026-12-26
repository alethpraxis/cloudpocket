const BASE = import.meta.env.VITE_API_URL || ''
export async function api(path, method = 'GET', body) {
  const res = await fetch(`${BASE}/api${path}`, {
    method,
    headers: { 'x-api-key': localStorage.getItem('token') || '', ...(body && { 'content-type': 'application/json' }) },
    body: body && JSON.stringify(body),
  })
  if (!res.ok) {
    const { detail } = await res.json().catch(() => ({}))
    const message = Array.isArray(detail) ? detail.map(d => `${d.loc.at(-1)}: ${d.msg}`).join(', ') : detail
    throw Object.assign(new Error(message || `Request failed (${res.status})`), { status: res.status })
  }
  return res.status === 204 ? null : res.json()
}
export async function uploadFile(file, category) {
  const { id, upload } = await api('/files', 'POST', { title: file.name, size: file.size, category })
  try {
    const form = new FormData()
    Object.entries(upload.fields).forEach(([k, v]) => form.append(k, v))
    form.append('file', file)
    const res = await fetch(upload.url.startsWith('/') ? BASE + upload.url : upload.url, { method: 'POST', body: form })
    if (!res.ok) throw new Error('Upload failed. Try again.')
    await api(`/files/${id}/complete`, 'POST')
  } catch (e) {
    await api(`/items/${id}`, 'DELETE').catch(() => {})
    throw e
  }
}
