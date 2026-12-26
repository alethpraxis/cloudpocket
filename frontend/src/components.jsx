import { useState } from 'react'

export function ItemCard({ item, onEdit, onDelete, onDownload }) {
  return (
    <article className="card flex flex-col gap-2">
      <h3 className="font-semibold break-words">{item.title}</h3>
      <p className="text-xs text-slate-500">{item.type}, {item.category}, {new Date(item.updatedAt).toLocaleDateString()}</p>
      {item.content && <p className="line-clamp-4 whitespace-pre-wrap break-words text-sm">{item.content}</p>}
      {item.type === 'link' && <a className="link break-all" href={item.url} target="_blank" rel="noreferrer">{item.url}</a>}
      {item.type === 'file' && <p className="text-sm">{(item.size / 1024).toFixed(1)} KB</p>}
      <div className="mt-auto flex gap-4 pt-2">
        {item.type === 'file'
          ? <button className="link" onClick={() => onDownload(item)}>Download</button>
          : <button className="link" onClick={() => onEdit(item)}>Edit</button>}
        <button className="link !text-red-700" onClick={() => onDelete(item)}>Delete</button>
      </div>
    </article>
  )
}

export function Editor({ item, onSave, onClose }) {
  const [form, setForm] = useState(item)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const field = name => ({ className: 'input', value: form[name], onChange: e => setForm({ ...form, [name]: e.target.value }) })
  async function submit(e) {
    e.preventDefault(); setBusy(true); setError('')
    try { await onSave(form) } catch (err) { setError(err.message); setBusy(false) }
  }
  return (
    <div className="fixed inset-0 z-10 grid place-items-center bg-slate-900/40 p-4">
      <form onSubmit={submit} className="card max-h-full w-full max-w-lg space-y-3 overflow-auto">
        <h2 className="font-semibold">{form.id ? 'Edit' : 'New'} {form.type}</h2>
        <input {...field('title')} placeholder="Title" aria-label="Title" maxLength={120} required autoFocus />
        {form.type === 'link' && <input {...field('url')} type="url" placeholder="https://example.com" aria-label="URL" required />}
        <input {...field('category')} placeholder="Category" aria-label="Category" maxLength={40} required />
        <textarea {...field('content')} placeholder={form.type === 'link' ? 'Description (optional)' : 'Write your note'} aria-label="Content" rows={6} maxLength={20000} />
        {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
        <div className="flex justify-end gap-4">
          <button type="button" className="link" onClick={onClose}>Cancel</button>
          <button className="btn" disabled={busy}>{busy ? 'Saving…' : 'Save'}</button>
        </div>
      </form>
    </div>
  )
}
