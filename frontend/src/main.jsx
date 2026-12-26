import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { api, uploadFile } from './api'
import { Editor, ItemCard } from './components'
import './index.css'

const VIEWS = { all: 'Dashboard', note: 'Notes', link: 'Links', file: 'Files' }

function App() {
  const [items, setItems] = useState([])
  const [view, setView] = useState('all')
  const [query, setQuery] = useState('')
  const [category, setCategory] = useState('')
  const [editing, setEditing] = useState(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [locked, setLocked] = useState(false)

  async function load() {
    try { setItems(await api('/items')); setError(''); setLocked(false) }
    catch (e) { e.status === 401 ? setLocked(true) : setError(e.message) }
    setLoading(false)
  }
  useEffect(() => { load() }, [])

  async function run(action) {
    setBusy(true); setError('')
    try { await action(); await load() } catch (e) { setError(e.message) }
    setBusy(false)
  }
  async function save({ id, type, title, category, content, url }) {
    await api(id ? `/items/${id}` : '/items', id ? 'PUT' : 'POST', { type, title, category, content, url })
    setEditing(null); await load()
  }
  const remove = item => confirm(`Delete "${item.title}"?`) && run(() => api(`/items/${item.id}`, 'DELETE'))
  const download = item => run(async () => window.location.assign((await api(`/files/${item.id}/download`)).url))
  function upload(e) {
    const file = e.target.files[0]; e.target.value = ''
    if (!file) return
    if (!file.size || file.size > 10 * 1024 * 1024) return setError('Choose a file between 1 byte and 10 MB.')
    run(() => uploadFile(file, category || 'General'))
  }
  const create = type => setEditing({ type, title: '', category: category || 'General', content: '', url: '' })

  if (locked) return (
    <form className="card mx-auto mt-24 max-w-sm space-y-3" onSubmit={e => { e.preventDefault(); localStorage.setItem('token', e.target.token.value.trim()); load() }}>
      <h1 className="text-xl font-bold">CloudPocket</h1>
      <label className="block text-sm">Access token<input name="token" type="password" className="input mt-1" required /></label>
      <p className="text-sm text-slate-500">Enter your API token. For local development it is dev-token.</p>
      <button className="btn">Open workspace</button>
    </form>
  )

  const categories = [...new Set(items.map(i => i.category))].sort()
  const shown = items.filter(i => (view === 'all' || i.type === view) && (!category || i.category === category) &&
    `${i.title} ${i.content || ''} ${i.url || ''}`.toLowerCase().includes(query.toLowerCase()))

  return (
    <div className="min-h-screen md:flex">
      <aside className="border-slate-200 bg-white p-4 max-md:border-b md:w-56 md:border-r">
        <p className="mb-4 text-lg font-bold">CloudPocket</p>
        <nav className="flex gap-1 overflow-x-auto md:flex-col">
          {Object.entries(VIEWS).map(([key, label]) => (
            <button key={key} onClick={() => setView(key)} aria-current={view === key ? 'page' : undefined}
              className={`cursor-pointer rounded-lg px-3 py-2 text-left text-sm ${view === key ? 'bg-slate-100 font-semibold' : ''}`}>{label}</button>
          ))}
          <button className="cursor-pointer px-3 py-2 text-left text-sm text-slate-500" onClick={() => { localStorage.removeItem('token'); setItems([]); setLocked(true) }}>Lock</button>
        </nav>
      </aside>
      <main className="mx-auto w-full max-w-5xl space-y-5 p-4 md:p-8">
        <header className="flex flex-wrap items-center justify-between gap-3">
          <h1 className="text-2xl font-bold">{VIEWS[view]}</h1>
          <div className="flex gap-2">
            <button className="btn" onClick={() => create('note')}>New note</button>
            <button className="btn" onClick={() => create('link')}>Save link</button>
            <label className="btn focus-within:ring-2">{busy ? 'Working…' : 'Upload file'}<input type="file" className="sr-only" onChange={upload} disabled={busy} /></label>
          </div>
        </header>
        <section className="grid grid-cols-3 gap-3">
          {[['note', 'Total notes'], ['file', 'Uploaded files'], ['link', 'Saved links']].map(([type, label]) => (
            <div key={type} className="card"><p className="text-sm text-slate-500">{label}</p><p className="text-2xl font-bold">{loading ? '…' : items.filter(i => i.type === type).length}</p></div>
          ))}
        </section>
        <div className="flex flex-col gap-2 sm:flex-row">
          <input className="input" type="search" placeholder="Search" aria-label="Search" value={query} onChange={e => setQuery(e.target.value)} />
          <select className="input sm:w-48" aria-label="Category" value={category} onChange={e => setCategory(e.target.value)}>
            <option value="">All categories</option>
            {categories.map(c => <option key={c}>{c}</option>)}
          </select>
        </div>
        {error && <div role="alert" className="card flex justify-between gap-3 !border-red-300 text-sm text-red-700">{error}<button className="link" onClick={load}>Reload</button></div>}
        {loading ? <p>Loading your workspace…</p> : shown.length === 0
          ? <p className="card text-center text-sm text-slate-500">{items.length ? 'Nothing matches. Clear the search or filter.' : 'Your workspace is empty. Add a note, link or file.'}</p>
          : <section className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{shown.map(i => <ItemCard key={i.id} item={i} onEdit={setEditing} onDelete={remove} onDownload={download} />)}</section>}
      </main>
      {editing && <Editor item={editing} onSave={save} onClose={() => setEditing(null)} />}
    </div>
  )
}

createRoot(document.getElementById('root')).render(<App />)
