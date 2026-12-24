import { useEffect, useState } from 'react'
import { ShoppingBag } from 'lucide-react'
import { api } from './api'
import { imageUrl } from './catalog'
import { readGuest,saveGuest } from './guest'
import { useResource } from './useResource'

function saved(){
  try {return readGuest()?.items||[]} catch {return null}
}

function useGuest(){
  const [items,set]=useState(saved)
  useEffect(()=>{
    const sync=()=>set(saved())
    window.addEventListener('storage',sync)
    window.addEventListener('guest-change',sync)
    window.addEventListener('pageshow',sync)
    return ()=>{
      window.removeEventListener('storage',sync)
      window.removeEventListener('guest-change',sync)
      window.removeEventListener('pageshow',sync)
    }
  },[])
  return items
}

export function CartLink(){
  const quantity=useGuest()?.reduce((sum,i)=>sum+i.quantity,0)||0
  return <a className="bag" href="#cart" aria-label={'Cart, '+quantity+' items'}><ShoppingBag size={20}/>{quantity}</a>
}

export function Add({id}:{id:number}){
  const [notice,tell]=useState('')
  const [busy,lock]=useState(false)
  async function add(){
    lock(true)
    try {
      const product=await api.product(id,AbortSignal.timeout(12000))
      if(!product) return tell('This product is no longer available.')
      const items=readGuest()?.items||[]
      const line=items.find(i=>i.product_id===id)
      if((line?.quantity||0)>=Math.min(30,product.stock)) return tell('Stock or quantity limit reached.')
      if(line) line.quantity++
      else items.push({product_id:id,quantity:1})
      saveGuest(items)
      tell('Added to cart.')
    } catch {tell('Unable to add item. Check your connection and browser storage.')}
    finally {lock(false)}
  }
  return <>
    <button className="cta" disabled={busy} onClick={add}>{busy?'Checking stock…':'Add to cart'}</button>
    {notice && <p role="status">{notice} <a href="#cart"><u>View cart</u></a></p>}
  </>
}

const load=(signal:AbortSignal)=>api.products('',signal)
const price=(n:number)=>'NPR '+n.toLocaleString('en-IN')

export function GuestCart(){
  const items=useGuest()
  const products=useResource(load)
  const [error,fail]=useState('')
  if(!items) return <p role="alert">Cart storage unavailable. Enable browser storage and reload.</p>
  if(!items.length) return <><h1>Your cart is empty</h1><a className="text-link" href="#receipt">Find a guest order</a><a className="cta" href="#shop">Continue shopping</a></>
  if(products.status!=='ready') return products.status==='loading'?<p>Checking availability…</p>:
    <button className="cta" onClick={products.retry}>Retry loading cart</button>
  const current=new Map(products.data.filter(p=>p.is_active).map(p=>[p.id,p]))
  const lines=items.map(i=>({...i,product:current.get(i.product_id)}))
  const invalid=lines.some(i=>!i.product || i.quantity>i.product.stock)
  const total=lines.reduce((n,i)=>n+(i.product?.price_npr||0)*i.quantity,0)
  function update(id:number,n:number){
    try {
      saveGuest(items!.map(i=>i.product_id===id?{...i,quantity:n}:i).filter(i=>i.quantity))
      fail('')
    } catch {fail('Could not save cart changes.')}
  }
  return <div className="guest">
    <h1>Shopping cart</h1>
    {lines.map(({product_id:id,product:p,quantity:q})=>{
      const photo=imageUrl(p?.image_url||null,location.origin)
      const name=p?.slug.startsWith('demo05-')?p.name.replace(/ \(Demo\)$/,''):p?.name
      return <article key={id}>
        {photo?<img src={photo} alt=""/>:<span>Image unavailable</span>}
        <div><h3>{name||'Product unavailable'}</h3>
          {p && <p>{price(p.price_npr)} each · {p.stock} available</p>}
          <div className="step">
            <button disabled={q===1} aria-label={'Decrease '+name} onClick={()=>update(id,q-1)}>−</button>
            <strong>{q}</strong>
            <button disabled={!p||q>=Math.min(30,p.stock)} aria-label={'Increase '+name} onClick={()=>update(id,q+1)}>+</button>
            <button onClick={()=>update(id,0)}>Remove</button>
          </div>
        </div>
        {p && <strong>{price(p.price_npr*q)}</strong>}
      </article>
    })}
    {error && <p role="alert">{error}</p>}
    <h2>Subtotal · {price(total)}</h2>
    {invalid?<p role="alert">Remove unavailable items or reduce quantities before checkout.</p>:
      <><h2>Proceed to checkout</h2>
      <a className="cta" href="#guest">Checkout as a guest</a>{' '}
      <a className="cta" href="/account#checkout">Sign in to an existing account</a></>}
    <a className="text-link" href="#receipt">Find a guest order</a>
    <a className="text-link" href="#shop">Continue shopping</a>
  </div>
}
