import Inventory from './Inventory'
import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { ArrowUpRight, ChevronLeft, ChevronRight, LockKeyhole, LogOut, PackageOpen, Plus, Search } from 'lucide-react'
import { useResource } from '../useResource'
import type { Category } from '../types'
import { adminClient, login, message, pageSize, type Client, type Filters } from './client'
import { Editor, Photo, Status } from './Editor'
import './admin.css'

type Session = { api: Client; expires: number }

export default function Admin() {
  const [session, setSession] = useState<Session>()
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    document.title = 'Catalogue administration · OKHRENI'
    if (!session) return
    const clear = () => {
      session.api.stop()
      setSession(undefined)
      setNotice('Session ended. Sign in again.')
    }
    const timer = setTimeout(clear, session.expires - Date.now())
    window.addEventListener('pagehide', clear)
    return () => {
      clearTimeout(timer)
      window.removeEventListener('pagehide', clear)
    }
  }, [session])

  async function signIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setBusy(true)
    setNotice('')
    try {
      const {token,expires} = await login(String(form.get('email')).trim(), String(form.get('password')))
      const api = adminClient(token, () => {
        api.stop()
        setSession(undefined)
        setNotice('Session ended. Sign in again.')
      })
      setSession({api,expires})
    } catch (error) {
      setNotice(message(error))
    } finally { setBusy(false) }
  }

  async function signOut() {
    if (!session) return
    session.api.stop()
    setSession(undefined)
    setBusy(true)
    try {
      await session.api.logout()
      setNotice('Signed out.')
    } catch {
      setNotice('Local session cleared. Server logout could not be confirmed.')
    } finally { setBusy(false) }
  }

  if (!session) return <main className="login">
    <div className="landscape"><a className="brand" href="/">OKHRENI</a></div>
    <form onSubmit={signIn}>
      <small><LockKeyhole size={16}/> Catalogue administration</small>
      <h1>Sign in</h1>
      <label>Email address<input name="email" type="email" autoComplete="username" required/></label>
      <label>Password<input name="password" type="password" autoComplete="current-password" required/></label>
      {notice && <p role="status">{notice}</p>}
      <button disabled={busy}>{busy ? 'Please wait…' : 'Sign in'}</button>
      <a href="/">Return to storefront</a>
    </form>
  </main>
  return <>
    <header><span className="brand">OKHRENI</span>
      <nav><a href="/" target="_blank" rel="noopener">Storefront <ArrowUpRight/></a>
        <button className="quiet" onClick={signOut}><LogOut/>Sign out</button></nav>
    </header>
    <main className="dashboard"><Dashboard api={session.api}/></main>
  </>
}

type Selection = number | 'new' | null
const initial = {page:0, q:'', category:'', status:''}

function Dashboard({api}: {api: Client}) {
  const categories = useResource(api.categories)
  const [inventory,showInventory] = useState(false)
  const [selection, select] = useState<Selection>(null)
  const [filters,setFilters] = useState<Filters>(initial)
  const [notice,setNotice] = useState('')
  useEffect(() => { document.querySelector<HTMLElement>('h1')?.focus() }, [selection])
  if (categories.status !== 'ready') return <Loading failed={categories.status==='error'} retry={categories.retry}/>
  if (inventory) return <Inventory api={api} categories={categories.data} back={()=>showInventory(false)}/>
  return selection === null ? <>
    <div className="split">
      <div><small>Admin dashboard</small><h1 tabIndex={-1}>Products</h1></div>
      <div className="actions"><button className="outline" onClick={()=>showInventory(true)}>Inventory</button>
        <button onClick={()=>select('new')}><Plus/>New product</button></div>
    </div>
    {notice && <p role="status">{notice}</p>}
    <form className="filters" onSubmit={event=>{
      event.preventDefault()
      setFilters({...filters,page:0,q:String(new FormData(event.currentTarget).get('search')).trim()})
    }}>
      <label>Product name<div className="search"><input name="search" placeholder="Search products" maxLength={160} defaultValue={filters.q}/>
        <button aria-label="Search"><Search/></button></div></label>
      <label>Category<select value={filters.category} onChange={e=>setFilters({...filters,category:e.target.value,page:0})}>
        <option value="">All categories</option>
        {categories.data.map(c=><option key={c.id} value={c.slug}>{c.name}</option>)}
      </select></label>
      <label>Status<select value={filters.status} onChange={e=>setFilters({...filters,status:e.target.value,page:0})}>
        <option value="">All statuses</option><option value="draft">Draft</option>
        <option value="published">Published</option><option value="archived">Archived</option>
      </select></label>
      <button type="reset" className="quiet" onClick={e=>{
        e.preventDefault()
        const field = e.currentTarget.form!.elements.namedItem('search') as HTMLInputElement
        field.value = ''
        setFilters(initial)
      }}>Clear</button>
    </form>
    <ProductList key={JSON.stringify(filters)} api={api} filters={filters} categories={categories.data}
      open={select} page={page=>setFilters({...filters,page})}/>
  </> : <ProductDetail api={api} id={selection} categories={categories.data} back={(result='')=>{
    select(null)
    setNotice(result)
  }}/>
}

function Loading({failed,retry}:{failed:boolean;retry:()=>void}) {
  return failed ? <p role="alert">Couldn’t load catalogue data. <button onClick={retry}>Try again</button></p>
    : <p role="status">Loading catalogue…</p>
}

function ProductList({api,filters,categories,open,page}: {
  api:Client; filters:Filters; categories:Category[]; open:(id:number)=>void; page:(index:number)=>void
}) {
  const load = useCallback((signal:AbortSignal)=>api.list(filters,signal),[api,filters])
  const rows = useResource(load)
  if (rows.status!=='ready') return <Loading failed={rows.status==='error'} retry={rows.retry}/>
  return <section className="panel list">
    {rows.data.length === 0 ? <div className="empty"><PackageOpen/><h2>No products found</h2>
      <p>Clear the filters or create a new draft.</p></div> :
      <ul>{rows.data.slice(0,pageSize).map(item=><li key={item.id}>
        <button onClick={()=>open(item.id)}>
          <Photo src={item.image_url}/>
          <span><strong>{item.name || 'Unnamed product'}</strong>
            <span className="sub">{categories.find(c=>c.id===item.category_id)?.name || 'Unassigned'} · #{item.id}</span></span>
          <span>NPR {item.price_npr.toLocaleString('en-IN')}</span><Status item={item}/><ChevronRight/>
        </button>
      </li>)}</ul>}
    <div className="pager">
      <button className="quiet" disabled={!filters.page} onClick={()=>page(filters.page-1)}><ChevronLeft/>Previous</button>
      Page {filters.page+1}
      <button className="quiet" disabled={rows.data.length<=pageSize} onClick={()=>page(filters.page+1)}>Next<ChevronRight/></button>
    </div>
  </section>
}

function ProductDetail({api,id,categories,back}:{
  api:Client; id:number|'new'; categories:Category[]; back:(result?:string)=>void
}) {
  const load = useCallback((signal:AbortSignal)=>id==='new'?Promise.resolve(null):api.detail(id,signal),[api,id])
  const detail = useResource(load)
  if (detail.status!=='ready') return <>
    <button className="quiet" onClick={()=>back()}>Back to products</button>
    <Loading failed={detail.status==='error'} retry={detail.retry}/>
  </>
  return <Editor api={api} initial={detail.data} categories={categories} back={back}/>
}
