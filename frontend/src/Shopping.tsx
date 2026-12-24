import { useCallback, useEffect, useState } from 'react'
import type { Session, Saved } from './Account'
import type { Order, Product } from './types'
import { useResource } from './useResource'
import { products, imageUrl } from './catalog'
import { message } from './session'

type Line = Pick<Product,'name'|'image_url'|'price_npr'> & {
  rehearsal:boolean; product_id:number; quantity:number; available:number; line_total_npr:number
}
type Cart = {
  items:Line[]; subtotal_npr:number; reservation_id:number|null
  expires:number|null; server_time:number
}
type Props={api:Session; section:string; show:(page:string)=>void; count:(n:number)=>void}
const money=(value:number)=>'NPR '+value.toLocaleString('en-IN')
const delivery='Delivery coverage and fee require confirmation. The subtotal excludes delivery. Pay cash on delivery.'

function Picture({src}:{src:string|null}) {
  const url=imageUrl(src,location.origin)
  return url?<img alt="" src={url}/>:<span className="missing">No photo</span>
}

export default function Shopping({api,section,show,count}:Props) {
  const [cart,setCart]=useState<Cart>()
  const [order,complete]=useState<Order>()
  const [busy,lock]=useState(false)
  const [error,fail]=useState('')
  const [remaining,tick]=useState(0)
  const [attempt,retry]=useState(0)
  const [deadline,setDeadline]=useState(0)
  const accept=useCallback((data:Cart)=>{
    const seconds=data.expires?Math.max(0,data.expires-data.server_time):0
    setDeadline(Date.now()+seconds*1000)
    tick(seconds)
    setCart(data)
    count(data.items.reduce((sum,line)=>sum+line.quantity,0))
  },[count])
  useEffect(()=>{
    const controller=new AbortController()
    api.send<Cart>('/cart','GET',undefined,controller.signal).then(data=>{
      if(!controller.signal.aborted) accept(data)
    }).catch(err=>{if(!controller.signal.aborted) fail(message(err))})
    return ()=>controller.abort()
  },[api,accept,attempt])
  useEffect(()=>{
    if(!deadline) return
    const timer=setInterval(()=>tick(Math.max(0,Math.ceil((deadline-Date.now())/1000))),1000)
    return ()=>clearInterval(timer)
  },[deadline])

  async function change(path:string,method:string,body?:number|object) {
    if(busy) return
    lock(true)
    fail('')
    try {
      accept(await api.send<Cart>('/cart'+path,method,typeof body==='number'?{quantity:body}:body))
      show('Cart')
    } catch(err){fail(message(err))}
    finally{lock(false)}
  }
  async function confirm(address:Saved) {
    if(!cart?.reservation_id || busy) return
    lock(true)
    fail('')
    try {
      const {id:address_id,is_default,...reviewed_address}=address
      const result=await api.send<Order>('/orders','POST',{reservation_id:cart.reservation_id,address_id,reviewed_address,payment_method:'cod'})
      setDeadline(0)
      complete(result)
      setCart(undefined)
      count(0)
    } catch(err){fail(message(err))}
    finally{lock(false)}
  }
  if(order && section==='Cart') return <section className="panel" role="status">
    <h2>Order received</h2><strong>{order.order_number}</strong>
    <p>Pending confirmation · Unpaid · Cash on Delivery</p>
    {order.items.map(i=><p key={i.product_id}>{i.product_name} × {i.quantity} · {money(i.line_total_npr)}</p>)}
    <strong>Subtotal · {money(order.subtotal_npr)}</strong><p>{delivery}</p>
    <button onClick={()=>show('Order history')}>View orders</button>
  </section>
  const review=!!cart?.reservation_id && remaining>0
  const refresh=()=>{setCart(undefined);complete(undefined);fail('');retry(n=>n+1)}
  return <section className="shopping" aria-busy={busy}>
    {error && <p role="alert">{error} <button disabled={busy} onClick={refresh}>Refresh cart</button></p>}
    {busy && <p role="status">Please wait…</p>}
    {!cart?!error && <p role="status">Loading cart…</p>:section==='Shop'?
      <Shop api={api} busy={busy} add={id=>change('/items/'+id,'POST',1)}/>:
      !cart.items.length?<div className="panel"><h2>Your cart is empty</h2><button onClick={()=>show('Shop')}>Browse equipment</button></div>:<>
        <h2>{review?'Review your order':'Shopping cart'}</h2>
        {review?<p>Reserved for {Math.floor(remaining/60)}:{String(remaining%60).padStart(2,'0')} · Editing releases your reservation.</p>:
          cart.expires!==null && <p role="status">Reservation expired. Start checkout again to check availability.</p>}
        {cart.items.map(line=>{
          const path='/items/'+line.product_id
          return <article className="panel purchase" key={path}>
            <Picture src={line.image_url}/>
            <div><strong>{line.rehearsal?line.name.replace(/ \(Demo\)$/, ''):line.name}</strong>
              {line.rehearsal && <p>Illustrative item · Rehearsal only</p>}
              <p>{line.price_npr>0?money(line.price_npr)+' × '+line.quantity+' · '+money(line.line_total_npr):'Unavailable · Remove to continue'}</p>
              <span className="sub">{line.available} available {line.quantity>line.available && '· Adjust or remove this item'}</span>
              <div className="actions">
                <button aria-label={'Decrease '+line.name} disabled={busy||line.quantity<=1||line.available===0} onClick={()=>change(path,'PUT',Math.min(line.available,line.quantity-1))}>−</button>
                <strong>{line.quantity}</strong>
                <button aria-label={'Increase '+line.name} disabled={busy||line.quantity>=Math.min(30,line.available)} onClick={()=>change(path,'PUT',line.quantity+1)}>+</button>
                <button className="quiet" disabled={busy} onClick={()=>change(path,'DELETE')}>Remove</button>
              </div>
            </div>
          </article>
        })}
        <h2>Subtotal · {money(cart.subtotal_npr)}</h2><p>{delivery}</p>
        <div className="actions">
          {!review && <button disabled={busy||cart.items.some(i=>i.quantity>i.available)} onClick={()=>change('/checkout','POST')}>Begin checkout</button>}
          {review && remaining<=60 && <button disabled={busy} onClick={()=>change('/checkout/extend','POST',{
            reservation_id:cart.reservation_id,expected_expires:cart.expires
          })}>Extend by 10 minutes</button>}
          {review && <button className="outline" disabled={busy} onClick={()=>change('/checkout?reservation_id='+cart.reservation_id,'DELETE')}>Release reservation</button>}
          <button className="quiet" disabled={busy} onClick={()=>change('','DELETE')}>Clear cart</button>
        </div>
        {review && <Delivery api={api} busy={busy} submit={confirm} manage={()=>show('Saved addresses')}/>}
      </>}
  </section>
}

function Shop({api,busy,add}:{api:Session;busy:boolean;add:(id:number)=>void}) {
  const load=useCallback(async(signal:AbortSignal)=>products(await api.send('/products','GET',undefined,signal)),[api])
  const list=useResource(load)
  if(list.status!=='ready') return list.status==='loading'?<p>Loading equipment…</p>:<button onClick={list.retry}>Retry catalogue</button>
  const priority=Number(location.hash.split('/')[1])
  return <>
    <h2>Shop equipment</h2>
    {!list.data.length && <p>No products available.</p>}
    {[...list.data].sort((a,b)=>Number(b.id===priority)-Number(a.id===priority)).map(p=>
      <article className="panel purchase" key={p.id}>
        <Picture src={p.image_url}/>
        <div><strong>{p.slug.startsWith('demo05-')?p.name.replace(/ \(Demo\)$/, ''):p.name}</strong>{p.slug.startsWith('demo05-') && <p>Illustrative item · Rehearsal only</p>}<p>{money(p.price_npr)} · {p.stock} available</p>
          <button disabled={busy||!p.stock} onClick={()=>add(p.id)}>{p.stock?'Add to cart':'Out of stock'}</button></div>
      </article>)}
  </>
}

function Delivery({api,busy,submit,manage}:{api:Session;busy:boolean;submit:(address:Saved)=>void;manage:()=>void}) {
  const load=useCallback((signal:AbortSignal)=>api.send<Saved[]>('/customer/addresses','GET',undefined,signal),[api])
  const list=useResource(load)
  const [id,select]=useState<number>()
  if(list.status!=='ready') return list.status==='loading'?<p>Loading addresses…</p>:<button onClick={list.retry}>Retry addresses</button>
  const address=list.data.find(a=>a.id===id)
  return <form className="panel" onSubmit={e=>{e.preventDefault();if(address)submit(address)}}>
    <h2>Delivery in Nepal</h2>
    {!list.data.length?<p>Add a saved address before confirming.</p>:<label>Delivery address
      <select required disabled={busy} value={id||''} onChange={e=>select(Number(e.target.value))}>
        <option value="">Choose an address</option>
        {list.data.map(a=><option key={a.id} value={a.id}>{a.recipient} · {a.locality} · Ward {a.ward}</option>)}
      </select></label>}
    {address && <p>{address.recipient} · {address.phone}<br/>{address.locality}, Ward {address.ward}, {address.municipality}, {address.district}, {address.province}<br/>{address.instructions}</p>}
    <button type="button" className="quiet" disabled={busy} onClick={manage}>Manage addresses</button>
    <fieldset disabled={busy}>
      <legend>Payment method</legend>
      <label className="method"><input type="radio" name="payment" value="cod" required defaultChecked/>Cash on Delivery</label>
      <label className="method"><input type="radio" disabled name="payment"/>eSewa · Coming Soon</label>
      <label className="method"><input type="radio" disabled name="payment"/>Khalti · Coming Soon</label>
    </fieldset>
    <button disabled={busy||!address}>Confirm order</button>
  </form>
}
