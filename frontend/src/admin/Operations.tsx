import { useState, useCallback, type FormEvent } from 'react'
import type { Order, User } from '../types'
import { useResource } from '../useResource'
import { message, type Client } from './client'
import './operations.css'

type Customer=Pick<User,'id'|'email'|'phone'|'full_name'>
type Inspected={product_id:number;quantity:number;restock:number;outcome:string}
type Entry={
  id:number; actor_id:number|null; action:string; status:string; payment_status:string
  note:string|null; reference:string|null; amount:number|null; created_at:string
  details:{actor:string} & Record<string,string|number|number[]|Inspected[]>; related_id:number|null
}
type Detail=Order & {
  actions:string[]; customer:Customer|null; guest_name:string|null;guest_email:string|null; events:Entry[]; dispatch_eligible_at:string
  financials:Record<string,number|null>
}
const labels:Record<string,string>={
  prepare:'Confirm delivery fee and prepare', early:'Approve early dispatch', dispatch:'Record actual dispatch',
  attempt:'Record delivery attempt',fail:'Record failed delivery',receive:'Confirm delivery',resolve:'Resolve dispute',
  guest_request:'Record verified guest request',inspect:'Inspect returned items',refund_reconcile:'Reconcile refund',
  note:'Add internal note',approve:'Approve request',reject:'Reject request',return_complete:'Record returned goods',
  report:'Record courier report',verify:'Verify COD collection',reconcile:'Reconcile cash received',
  payment_failed:'Mark collection failed',refund:'Initiate manual refund',refund_sent:'Confirm refund paid',
  refund_cancel:'Cancel pending refund', placed:'Awaiting preparation', live:'Live orders', awaiting_confirmation:'Awaiting delivery confirmation',
  verified:'Verified payments',unreconciled:'Unreconciled reports',requests:'Pending requests',request:'Customer request',dispute:'Non-receipt report',pending_cod:'Pending COD'
}
const label=(s:string)=>labels[s]||s.replaceAll('_',' ').replace(/^./,x=>x.toUpperCase())
const money=(n:number|null)=>n===null?'—':'NPR '+n.toLocaleString('en-IN')
const time=(s:string)=>new Date(s).toLocaleString('en-GB',{timeZone:'Asia/Kathmandu'})
const states=['placed','preparing','dispatched','received','delivery_failed','cancelled','pending_confirmation','confirmed','processing','shipped','delivered']

function Pending({failed,retry,missing}:{missing?:string;failed:boolean;retry:()=>void}){
  return failed?<p role="alert">{missing||'Unable to load operations. Check your connection and retry.'} <button onClick={retry}>Retry</button></p>:<p role="status">Loading…</p>
}

const groups = [
  ['Orders & delivery', ['live','placed','preparing','dispatched','awaiting_confirmation','received_today']],
  ['Needs review', ['requests','disputes','failed_deliveries','low_stock']],
  ['Cash on delivery', ['pending_cod','unreconciled','verified']],
] as const

function Summary({api}:{api:Client}){
  const load=useCallback((signal:AbortSignal)=>api.send<Record<string,number>>('/admin/summary','GET',undefined,signal),[api])
  const rows=useResource(load)
  if(rows.status!=='ready') return <Pending failed={rows.status==='error'} missing={rows.missing} retry={rows.retry}/>
  return <>
    {groups.map(([title,keys])=><section className="metric-group" key={title}>
      <h2>{title}</h2>
      <div className="metrics">{keys.map(key=><article key={key}>
        {label(key)}<strong>{rows.data[key]}</strong>
      </article>)}</div>
    </section>)}
    <p className="sub">Order counts, not revenue. Today follows Nepal time. Verified payments include later refunds. Low stock excludes zero.</p>
    <button className="quiet" onClick={rows.retry}>Refresh summary</button>
  </>
}

const tabs=['Summary','Live orders','Needs attention','History','All orders','Customers']
const scopes=['','live','attention','history','all','']
type Filters={tab:number;query:string;page:number;person?:Customer}
const initial:Filters={tab:0,query:'',page:0}

export default function Operations({api,back}:{api:Client;back:()=>void}){
  const [filters,set]=useState(initial)
  const [id,open]=useState<number>()
  if(id) return <OrderPanel api={api} id={id} back={()=>open(undefined)}/>
  return <section className="ops">
    <button className="quiet" onClick={back}>Back to products</button>
    <h1>Operations</h1>
    <div className="actions">{tabs.map((title,tab)=><button key={title} className={tab===filters.tab?'':'outline'}
      aria-pressed={tab===filters.tab} onClick={()=>set({...initial,tab})}>{title}</button>)}</div>
    {filters.tab===0?<Summary api={api}/>:<Directory key={JSON.stringify(filters)} api={api} filters={filters} set={set} open={open}/>}
  </section>
}

function Directory({api,filters,set,open}:{api:Client;filters:Filters;set:(f:Filters)=>void;open:(id:number)=>void}){
  const {tab,page,person,query}=filters
  const people=tab===5
  const params=new URLSearchParams(query)
  if(!people) params.set('scope',scopes[tab])
  if(person) params.set('customer_id',String(person.id))
  params.set('offset',String(page*20))
  const url='/admin/'+(people?'customers':'orders')+'?'+params
  const load=useCallback((signal:AbortSignal)=>api.send<(Customer|Order)[]>(url,'GET',undefined,signal),[url,api])
  const rows=useResource(load)
  return <>
    {person&&<p>{person.full_name} · {person.email} · {person.phone}</p>}
    <form className="find" onSubmit={e=>{
      e.preventDefault()
      const search=new URLSearchParams()
      new FormData(e.currentTarget).forEach((v,k)=>{if(v)search.set(k,String(v).trim())})
      set({...filters,page:0,query:search.toString()})
      rows.retry()
    }}>
      <label>{people?'Name, email or phone':'Order number, name or phone'}<input name="q" maxLength={160} defaultValue={params.get('q')||''}/></label>
      {!people && <>
        <label>Status<select name="status" defaultValue={params.get('status')||''}><option value="">All statuses</option>{states.map(s=><option key={s} value={s}>{label(s)}</option>)}</select></label>
        <label>Payment status<select name="payment_status" defaultValue={params.get('payment_status')||''}>
          <option value="">All payments</option>
          {['unpaid','failed','paid','refund_pending','partially_refunded','refunded'].map(s=><option key={s} value={s}>{label(s)}</option>)}
        </select></label>
        <label>Placed on (Nepal)<input type="date" name="day" defaultValue={params.get('day')||''}/></label>
      </>}
      <button>Search</button>
    </form>
    {rows.status!=='ready'?<Pending failed={rows.status==='error'} missing={rows.missing} retry={rows.retry}/>:<>
      {!rows.data.length&&<p className="empty" role="status">No results found. {people?"Try another name, email or phone.":"Check your filters or choose another order view."}</p>}
      {rows.data.slice(0,20).map(r=>'email' in r?
        <button key={r.id} className="record" onClick={()=>set({...initial,tab:4,person:r})}>
          <strong>{r.full_name}</strong><span>{r.email}</span><span>{r.phone}</span>View orders →</button>:
        <button className="record" key={r.id} onClick={()=>open(r.id)}>
          <span><strong>{r.order_number}</strong><span className="sub">{time(r.created_at)}</span></span>
          <span>{label(r.status)}{r.disputed?' · Disputed':''}{r.request_status?' · '+label(r.request_status):''}</span>
          <span>{money(r.total_npr)}{r.delivery_pending?' + delivery':''}</span><span>{label(r.payment_status)} →</span></button>)}
      <div className="pager"><button className="quiet" disabled={!page} onClick={()=>set({...filters,page:page-1})}>Previous</button>
        Page {page+1}<button className="quiet" disabled={rows.data.length<=20} onClick={()=>set({...filters,page:page+1})}>Next</button></div>
    </>}
  </>
}

function address(raw:string){
  try{
    const a=JSON.parse(raw)
    return a?.recipient?[a.recipient,a.locality,'Ward '+a.ward,a.municipality,a.district,a.province,a.instructions].filter(Boolean).join(' · '):raw
  }catch{return raw}
}

function OrderPanel({api,id,back}:{api:Client;id:number;back:()=>void}){
  const url='/admin/orders/'+id
  const load=useCallback((signal:AbortSignal)=>api.send<Detail>(url,'GET',undefined,signal),[api,url])
  const result=useResource(load)
  const [notice,tell]=useState('')
  const o=result.status==='ready'?result.data:null
  return <section className="ops">
    <div className="split"><button className="quiet" onClick={back}>Back to results</button><button className="quiet" onClick={()=>{tell('');result.retry()}}>Reload order</button></div>
    {notice&&<p role="status">{notice}</p>}
    {!o?<Pending failed={result.status==='error'} missing={result.missing} retry={result.retry}/>:<>
      <small>{time(o.created_at)} · Nepal time</small><h1>{o.order_number}</h1>
      <p>{label(o.status)} · {o.payment_method.toUpperCase()} · {label(o.payment_status)} · Updated {time(o.updated_at||o.created_at)}</p>
      {o.disputed && <p role="alert">Open delivery dispute</p>}
      {o.request_status&&<p role="status">Customer request · {label(o.request_status)} {o.decision}</p>}
      <div className="editor"><article className="panel">
        <h2>Order details</h2>
        <p>{o.customer?.full_name||('Guest · '+o.guest_name)} · {o.customer?.email||o.guest_email||'No email'} · {o.customer_phone}</p><p>{address(o.delivery_address)}</p>
        {o.items.map(i=><p key={i.product_id}>{i.product_name} · {i.quantity} × {money(i.unit_price_npr)} = {money(i.line_total_npr)}</p>)}
        <p>Delivery · {o.delivery_pending?'Pending':money(o.delivery_fee_npr)}</p>
        <strong>{o.delivery_pending?'Subtotal':'Total'} · {money(o.total_npr)}</strong>
        <p>{o.dispatched_at?'Dispatched '+time(o.dispatched_at):'Standard dispatch eligibility '+time(o.dispatch_eligible_at)}</p>
        {o.received_at&&<p>Received {time(o.received_at)}</p>}
        <h2>Cash on delivery</h2>
        {Object.entries(o.financials).map(([k,v])=><div className="split" key={k}>{label(k)} <strong>{money(v)}</strong></div>)}
        {o.financials.reported!==null&&o.financials.reported!==o.financials.expected&&<p role="alert">Collection discrepancy. Investigate before verification.</p>}
      </article>
      <Command api={api} order={o} done={()=>{tell('Order updated.');result.retry()}}/></div>
      <h2>Activity</h2>
      {[...o.events].reverse().map(e=><article className="panel" key={e.id}>
        <small>#{e.id} · {time(e.created_at)} · {e.details.actor}{e.actor_id!==null?' #'+e.actor_id:''}</small>
        <strong>{label(e.action)} {e.amount!==null&&money(e.amount)} {e.reference}</strong>
        <p>{e.note}</p>
        {Object.entries(e.details).filter(([k])=>k!=='actor').map(([k,v])=>k==='inspection'?
          (v as Inspected[]).map(i=><p key={i.product_id}>{o.items.find(line=>line.product_id===i.product_id)?.product_name} · {i.quantity} received · {i.restock} restocked · {i.outcome}</p>):
          <p key={k}>{label(k)} · {String(v)}</p>)}
        <span className="sub">{label(e.status)} · {label(e.payment_status)} {e.related_id?' · Related event #'+e.related_id:''}</span>
      </article>)}
      <p>Placed · {time(o.created_at)}</p>
    </>}
  </section>
}

function Command({api,order,done}:{api:Client;order:Detail;done:()=>void}){
  const [action,set]=useState('')
  const [busy,lock]=useState(false)
  const [error,fail]=useState('')
  async function submit(e:FormEvent<HTMLFormElement>){
    e.preventDefault()
    const data:Record<string,unknown>={action,version:order.version}
    const form=new FormData(e.currentTarget)
    form.forEach((v,k)=>{if(v&&!k.includes(':'))data[k]=k==='amount'?Number(v):String(v).trim()})
    if(action==='inspect'){
      const lines=order.items.map(({product_id})=>({
        product_id,quantity:Number(form.get('qty:'+product_id)),restock:Number(form.get('stock:'+product_id)),
        outcome:String(form.get('outcome:'+product_id)||'').trim()
      }))
      if(!lines.some(i=>i.quantity)||lines.some(i=>i.restock>i.quantity||(i.quantity&&!i.outcome))){
        fail('Enter received quantities, an inspection outcome and no more restock units than received.')
        return
      }
      data.inspection=lines.filter(i=>i.quantity)
    }
    if(!action||busy||!confirm(label(action)+' · '+order.order_number+(data.amount!==undefined?' · '+money(Number(data.amount)):'')+'?'))return
    lock(true)
    fail('')
    try{await api.send('/admin/orders/'+order.id+'/actions','POST',data);done()}
    catch(err){fail(message(err))}
    finally{lock(false)}
  }
  return <form className="panel" onSubmit={submit}>
    <h2>Record action</h2>
    <label>Action<select required disabled={busy} value={action} onChange={e=>{set(e.target.value);fail('')}}>
      <option value="">Choose an action</option>{order.actions.map(a=><option key={a} value={a}>{label(a)}</option>)}
    </select></label>
    {action&&<fieldset key={action} disabled={busy}>
      {action==='guest_request'&&<label>How was identity verified? Do not enter private codes.<input name="verification_method" required maxLength={100}/></label>}
      {action==='return_complete'&&<p>Record only after physical receipt. Inventory does not change until inspection.</p>}
      {action==='inspect'&&<>
        <p>Record all received items together. Only units inspected and approved for resale will be restocked. This action is final.</p>
        {order.items.map(i=><fieldset key={i.product_id}><legend>{i.product_name} · ordered {i.quantity}</legend>
          <label>Received<input name={'qty:'+i.product_id} type="number" required min={0} max={i.quantity} defaultValue={0}/></label>
          <label>Eligible to restock<input name={'stock:'+i.product_id} type="number" required min={0} max={i.quantity} defaultValue={0}/></label>
          <label>Inspection outcome<input name={'outcome:'+i.product_id} maxLength={500}/></label>
        </fieldset>)}
      </>}
      {action==='refund_reconcile'&&<p>Match the original repayment amount and reference to settlement evidence.</p>}
      {action==='early'&&<p>Record the reason for an exception to the configured hold. This does not dispatch the order.</p>}
      {action==='receive'&&<p>Verify receipt with the courier or customer and record who confirmed delivery.</p>}
      {action==='report'&&<p>Enter the total collected so far, including earlier partial amounts. Each report replaces the previous estimate.</p>}
      {action==='reconcile'&&<p>Confirm the gross amount received by the business. Record refunds separately.</p>}
      {action==='refund'&&<p>Initiating a refund records a pending obligation. No money is transferred.</p>}
      {action==='prepare'&&<p>Confirm serviceability, COD and the final fee with the customer first.</p>}
      {action==='dispatch'&&<>
        <p>Record only after the actual handoff.</p>
        <label>Courier<input name="courier" required maxLength={100}/></label>
        <label>Contact<input name="contact" maxLength={100}/></label>
        <label>Estimated delivery<input type="date" name="eta"/></label>
      </>}
      {['prepare','report','verify','reconcile','refund','refund_sent','refund_reconcile'].includes(action)&&
        <label>{action==='prepare'?'Agreed delivery fee':'Amount'} (NPR)<input required name="amount" type="number" min="0" max="2147483647"/></label>}
      {['dispatch','report','verify','reconcile','refund_sent','refund_reconcile'].includes(action)&&
        <label>{action==='dispatch'?'Tracking or delivery reference':'Confirmation reference'}<input name="reference" required maxLength={100}/></label>}
      {action==='approve'&&<p>{order.dispatched_at||['dispatched','shipped','received','delivered','delivery_failed'].includes(order.status)?'Coordinate a return. Stock and payment remain unchanged.':'Cancels this order and restores its stock.'}</p>}
      {action==='refund_sent'&&<p>Confirm only after the customer has actually been repaid.</p>}
      <label>{['approve','reject'].includes(action)?'Decision visible to customer':'Reason or evidence (internal)'}<input name="note" required maxLength={500}/></label>
      <button>{label(action)}</button>
    </fieldset>}
    {error&&<p role="alert">{error}</p>}
  </form>
}
