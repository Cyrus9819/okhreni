import Operations from './Operations'
import Inventory from './Inventory'
import { useCallback, useEffect, useState } from 'react'
import { ArrowUpRight, ChevronLeft, ChevronRight, LockKeyhole, LogOut, PackageOpen, Plus, Search } from 'lucide-react'
import { useResource } from '../useResource'
import type { Category } from '../types'
import { pageSize, type Client, type Filters } from './client'
import { Editor, Photo, Status } from './Editor'
import './admin.css'

import { useAdminSession } from './useAdminSession'

function sectionName() {
  return location.hash==='#inventory' ? 'Inventory' : location.hash==='#operations' ? 'Operations' : 'Catalogue'
}

export default function Admin() {
  const {api,checking,notice,busy,signIn,signOut}=useAdminSession()
  const [section,setSection]=useState(sectionName)
  useEffect(()=>{
    const change=()=>{
      if(sectionName()===section) return
      if(document.querySelector('[data-unsaved=true]') && !confirm('Discard unsaved changes?')) {
        history.replaceState(null,'','#'+section.toLowerCase())
        return
      }
      setSection(sectionName())
      window.scrollTo(0,0)
    }
    window.addEventListener('hashchange',change)
    return ()=>window.removeEventListener('hashchange',change)
  },[section])
  if(checking) return <main className="dashboard" role="status">Checking session…</main>
  if (!api) return <main className="login">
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
    <nav className="sections" aria-label="Administration">
      {['Catalogue','Inventory','Operations'].map(name=><button key={name}
        aria-current={name===section?'page':undefined}
        onClick={()=>{location.hash=name.toLowerCase()}}>{name}</button>)}
    </nav>
    <main className="dashboard">{notice && <p role="alert">{notice}</p>}<Dashboard key={section} section={section} api={api}/></main>
    <footer><strong>OKHRENI</strong><span>Admin session expires after 10 minutes of inactivity.</span></footer>
  </>
}

type Selection = number | 'new' | null
const initial = {page:0, q:'', category:'', status:''}

function Dashboard({api,section}: {api: Client;section:string}) {
  const back=()=>{location.hash="catalogue"}
  const categories = useResource(api.categories)
  const [selection, select] = useState<Selection>(null)
  const [filters,setFilters] = useState<Filters>(initial)
  const [notice,setNotice] = useState('')
  useEffect(() => { document.querySelector<HTMLElement>('h1')?.focus() }, [selection])
  if (section==="Operations") return <Operations api={api} back={back}/>
  if (categories.status !== 'ready') return <Loading failed={categories.status==='error'} missing={categories.missing} retry={categories.retry}/>
  if (section==="Inventory") return <Inventory api={api} categories={categories.data} back={back}/>
  return selection === null ? <>
    <div className="split">
      <div><small>Admin dashboard</small><h1 tabIndex={-1}>Products</h1></div>
      <div className="actions"><button onClick={()=>select('new')}><Plus/>New product</button></div>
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

function Loading({failed,retry,missing}:{missing?:string;failed:boolean;retry:()=>void}) {
  return failed ? <p role="alert">{missing||'Couldn’t load catalogue data. Check your connection and retry.'} <button onClick={retry}>Try again</button></p>
    : <p role="status">Loading catalogue…</p>
}

function ProductList({api,filters,categories,open,page}: {
  api:Client; filters:Filters; categories:Category[]; open:(id:number)=>void; page:(index:number)=>void
}) {
  const load = useCallback((signal:AbortSignal)=>api.list(filters,signal),[api,filters])
  const rows = useResource(load)
  if (rows.status!=='ready') return <Loading failed={rows.status==='error'} missing={rows.missing} retry={rows.retry}/>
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
    <Loading failed={detail.status==='error'} missing={detail.missing} retry={detail.retry}/>
  </>
  return <Editor api={api} initial={detail.data} categories={categories} back={back}/>
}
