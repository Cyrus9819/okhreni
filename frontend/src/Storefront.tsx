import GuestCheckout from './GuestCheckout'
import { Add, GuestCart } from './GuestCart'
import './storefront.css'
import { useCallback, useEffect, useState } from 'react'
import { ArrowRight, ArrowLeft, Search, ImageOff } from 'lucide-react'
import { api } from './api'
import { groups, selectProducts, slug, route, imageUrl, type Sort } from './catalog'
import { useResource } from './useResource'
import type { Category, Product } from './types'

import { Categories, Header, Hero, Story, Footer } from './StorefrontSections'

// Keep rehearsal markers in the API and admin records, outside the public view.
function storefrontProduct(product: Product): Product {
  if (!product.slug.startsWith('demo05-')) return product
  return {
    ...product,
    name: product.name.replace(/ \(Demo\)$/, ''),
    description: product.description.replace(/Provisional demo only\. Photo, price and stock are illustrative\. Not for sale\.$/,
      'Photo, price and stock are illustrative. Not for sale.'),
  }
}

function Photo({ product }: { product: Product }) {
  const [failed,setFailed] = useState(false)
  const url = imageUrl(product.image_url,location.origin)
  return <div className="photo">{url && !failed
    ? <img src={url} alt={product.name} loading="lazy" onError={()=>setFailed(true)}/>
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
  const product = result.data && storefrontProduct(result.data)
  if (!product) return <h1 tabIndex={-1}>Product unavailable.</h1>
  return <article className="detail">
    <Photo product={product}/>
    <div><small>{categories.find(c=>c.id===product.category_id)?.name}</small>
      <h1 tabIndex={-1}>{product.name}</h1>
      <Facts product={product}/><p>{product.description}</p>
      {product.stock>0 && <Add id={product.id}/>}
    </div>
  </article>
}

function ProductCard({ product, group }: { product: Product, group: string }) {
  return <a href={'#product/'+product.id+'/'+group}>
    <Photo product={product}/><h3>{product.name}</h3><Facts product={product}/>
    <span className="text-link">View details <ArrowRight size={16}/></span>
  </a>
}

const loadProducts = async (signal: AbortSignal)=>(await api.products('',signal)).map(storefrontProduct)

function Catalogue({ current, products }: {
  current: ReturnType<typeof route>
  products: ReturnType<typeof useResource<Product[]>>
}) {
  const { group, id, valid } = current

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

    const title = groups.find(g=>slug(g)===group)
    if (!products.data.some(p=>p.is_active)) return <div className="launch">
      <small>{title || 'Featured collection'}</small>
      <h2>{title ? 'Coming soon.' : 'Our first collection is coming soon.'}</h2>
      <p role="status">No equipment is listed{title?' in this category':''} yet. Product photos, prices and availability will appear here at launch.</p>
      <a className="text-link" href={title?'#categories':'#story'}>
        {title?'Browse other categories':'Read our story'} <ArrowRight size={17}/>
      </a>
    </div>
    const featured = current.target!=='shop'
    const matches = selectProducts(products.data,metadata,group,featured?'':query,featured?'':sort)
    return <>
      <div className="row">
        <h2>{title || (featured?'Latest arrivals':'All equipment')}</h2>
        {featured ? <a className="text-link" href="#shop">Shop all <ArrowRight size={17}/></a> : <>
        <label><Search size={18}/><input type="search" aria-label="Search equipment" placeholder="Search equipment" value={query} onChange={e=>setQuery(e.target.value)}/></label>
        <select aria-label="Sort equipment" value={sort} onChange={e=>setSort(e.target.value as Sort)}>
          <option value="">Newest first</option><option value="low">Price ↑</option><option value="high">Price ↓</option>
        </select>
        </>}
      </div>
      {!featured && <p role="status">{matches.length ? matches.length+' results' :
        query.trim()?'No matches. Try another search.':'No equipment listed here yet.'}</p>}
      <div className="cards">{(featured?matches.slice(0,4):matches).map(product=>
        <ProductCard key={product.id} product={product} group={group}/>)}</div>
    </>
  }
  return <section tabIndex={-1} className="wrap" id="shop" aria-label="Equipment">
    {group && !id && <a className="text-link" href="#shop"><ArrowLeft size={16}/> All equipment</a>}
    {valid && categories.status==='error' && <Failure message="Category information unavailable." retry={categories.retry}/>}
    {content()}
  </section>
}

export default function Storefront() {
  const products = useResource(loadProducts)
  const [hash,setHash] = useState(location.hash)
  useEffect(()=>{
    const update = ()=>setHash(location.hash)
    window.addEventListener('hashchange',update)
    return ()=>window.removeEventListener('hashchange',update)
  },[])
  const cart=['#cart','#guest','#receipt'].includes(hash)
  const current = route(cart?'#shop':hash)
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
    <Header target={destination} products={products.status==='ready'?products.data:[]} state={products.status}/>
    <main>{cart?<section id="shop" className="wrap" tabIndex={-1}>{hash==='#cart'?<GuestCart/>:<GuestCheckout key={hash} lookup={hash==='#receipt'}/>}</section>:<>
      {!detail && <Hero/>}
      {!detail && <Categories group={group}/>}
      <Catalogue current={current} products={products}/>
      {detail && <Categories group={group}/>}
      <Story/></>}
    </main>
    <Footer/>
  </>
}
