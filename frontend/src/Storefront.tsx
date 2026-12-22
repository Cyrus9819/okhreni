import { useCallback, useEffect, useState } from 'react'
import { ArrowRight, ArrowUpRight, ArrowLeft, Search, ImageOff } from 'lucide-react'
import { api } from './api'
import { groups, selectProducts, slug, route, imageUrl, type Sort } from './catalog'
import { useResource } from './useResource'
import type { Category, Product } from './types'

const drawings: Record<typeof groups[number],string> = {
  'Pull-up equipment': 'M10 15h60M16 15v30h10V26h28v19h10V15M12 45h18m20 0h18',
  'Parallettes': 'M7 36l29-16v13M7 36v13m-6 0h13m16-16h12M43 36l29-16v13M43 36v13m-6 0h13m16-16h12',
  'Dip equipment': 'M12 49V20l22-10v28M46 49V20l22-10v28M4 49h16m18 0h16M26 38h16m18 0h16',
  'Resistance training': 'M12 43C-1 20 57 1 66 16S24 65 12 43ZM17 40C10 27 54 10 60 19S25 54 17 40ZM11 40C10 76 84 34 67 17',
  'Gymnastics equipment': 'M22 4v19m36-19v19M22 23a14 14 0 1 0 .1 0M58 23a14 14 0 1 0 .1 0',
  'Accessories': 'M16 13h30l6 34H10ZM14 20h33M22 13q8-20 17 0M49 29h19l6 18H52M55 29v-7h10v7'
}

function Categories({ group }: { group: string }) {
  return <section tabIndex={-1} id="categories" className="wrap">
    <div className="row"><h2>Shop by category</h2><a href="#shop">View all <ArrowRight size={16}/></a></div>
    <div className="groups">{groups.map(name =>
      <a key={name} href={'#shop/'+slug(name)} aria-current={group===slug(name) ? 'true' : undefined}>
        <svg aria-hidden="true" viewBox="0 0 80 60"><path d={drawings[name]}/></svg>
        {name}<ArrowUpRight size={16}/>
      </a>)}</div>
  </section>
}

function Photo({ product }: { product: Product }) {
  const [failed,setFailed] = useState(false)
  const url = imageUrl(product.image_url,location.origin)
  return <div className="photo">{url && !failed
    ? <img src={url} alt="" onError={()=>setFailed(true)}/>
    : <><ImageOff/>Image unavailable</>}</div>
}

function Facts({ product }: { product: Product }) {
  return <><strong>NPR {product.price_npr.toLocaleString('en-IN')}</strong>
    <p>{product.stock > 0 ? 'In stock' : 'Out of stock'}</p></>
}

function Failure({ message, retry }: { message: string, retry: ()=>void }) {
  return <p role="alert">{message} <button onClick={retry}>Try again</button></p>
}

function Detail({ id, categories }: { id: number, categories: Category[] }) {
  const load = useCallback((signal: AbortSignal)=>api.product(id,signal),[id])
  const result = useResource(load)
  useEffect(()=>{
    if (result.status==='ready' && document.activeElement?.id==='shop') {
      document.querySelector<HTMLElement>('#shop h1')?.focus()
    }
  },[result.status])
  if (result.status==='loading') return <p role="status">Loading product…</p>
  if (result.status!=='ready') return <Failure message="Couldn’t load this product." retry={result.retry}/>
  const product = result.data
  if (!product) return <h1 tabIndex={-1}>Product unavailable.</h1>
  return <article className="detail">
    <Photo product={product}/>
    <div>{categories.find(c=>c.id===product.category_id)?.name}
      <h1 tabIndex={-1}>{product.name}</h1>
      <Facts product={product}/><p>{product.description}</p>
    </div>
  </article>
}

function ProductCard({ product, group }: { product: Product, group: string }) {
  return <a href={'#product/'+product.id+'/'+group}>
    <Photo product={product}/><h3>{product.name}</h3><Facts product={product}/>
    View details <ArrowRight size={16}/>
  </a>
}

const loadProducts = (signal: AbortSignal)=>api.products('',signal)

function Catalogue({ current }: { current: ReturnType<typeof route> }) {
  const { group, id, valid } = current
  const products = useResource(loadProducts)
  const categories = useResource(api.categories)
  const [query,setQuery] = useState('')
  const [sort,setSort] = useState<Sort>('')
  const metadata = categories.status==='ready' ? categories.data : []

  function content() {
    if (!valid) return <><h1>Page unavailable</h1><a href="#shop">All equipment</a></>
    if (id) return <>
      <a href={'#shop'+(group?'/'+group:'')}><ArrowLeft size={16}/> Back to collection</a>
      <Detail key={id} id={id} categories={metadata}/>
    </>
    if (products.status==='loading') return <p role="status">Loading equipment…</p>
    if (products.status!=='ready') return <Failure message="We couldn’t load the catalogue." retry={products.retry}/>
    if (group && categories.status!=='ready') return categories.status==='loading'
      ? <p role="status">Loading categories…</p> : <a href="#shop">Browse all equipment</a>

    const matches = selectProducts(products.data,metadata,group,query,sort)
    return <>
      <div className="row">
        <h2>{groups.find(g=>slug(g)===group) || 'All equipment'}</h2>
        <label><Search size={18}/><input type="search" aria-label="Search equipment" placeholder="Search equipment" value={query} onChange={e=>setQuery(e.target.value)}/></label>
        <select aria-label="Sort equipment" value={sort} onChange={e=>setSort(e.target.value as Sort)}>
          <option value="">Newest first</option><option value="low">Price ↑</option><option value="high">Price ↓</option>
        </select>
      </div>
      <p role="status">{matches.length ? matches.length+' results' :
        query.trim()?'No matches. Try another search.':'No equipment listed here yet.'}</p>
      <div className="cards">{matches.map(product=>
        <ProductCard key={product.id} product={product} group={group}/>)}</div>
    </>
  }
  return <section tabIndex={-1} className="wrap" id="shop" aria-label="Equipment">
    <small>Provisional catalogue</small>
    {valid && categories.status==='error' && <Failure message="Category information unavailable." retry={categories.retry}/>}
    {content()}
  </section>
}

export default function Storefront() {
  const [hash,setHash] = useState(location.hash)
  useEffect(()=>{
    const update = ()=>setHash(location.hash)
    window.addEventListener('hashchange',update)
    return ()=>window.removeEventListener('hashchange',update)
  },[])
  const current = route(hash)
  const detail = !!current.id || !current.valid
  const { target: destination, group } = current
  useEffect(()=>{
    const target = document.getElementById(destination)
    target?.focus({preventScroll:true})
    target?.scrollIntoView()
  },[hash,destination])
  return <>
    <a className="skip" href="#shop" onClick={event=>{
      event.preventDefault()
      document.getElementById('shop')?.focus()
    }}>Skip to equipment</a>
    <header id="home" tabIndex={-1}><a className="wordmark" href="#home">OKHRENI</a>
      <nav><a href="#home">Home</a><a href="#categories">Categories</a><a href="#shop">Shop all <ArrowUpRight size={16}/></a></nav>
      <span>Nepal　/　NPR</span>
    </header>
    <main>
      {!detail && <section className="banner">
        <small>Calisthenics · Nepal</small>
        <h1>Strength from<br/><em>the ground up.</em></h1>
        <p>Equipment for bodyweight training in Nepal.</p>
        <a href="#shop">Shop equipment <ArrowRight size={19}/></a>
      </section>}
      {!detail && <Categories group={group}/>}
      <Catalogue current={current}/>
      {detail && <Categories group={group}/>}
    </main>
    <footer><a href="#home" className="wordmark">OKHRENI</a><a href="#categories">Browse categories ↑</a></footer>
  </>
}
