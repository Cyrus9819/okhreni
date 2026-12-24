import { useCallback, useState, type FormEvent } from 'react'
import { useResource } from '../useResource'
import type { Category, Product } from '../types'
import { message, pageSize, type Client } from './client'
import { Photo } from './Editor'

const states = {in:'In stock',low:'Low stock',out:'Out of stock'}
const kinds = {increase:'Increase', decrease:'Decrease', set:'Set quantity', order:'Order'}
export type Balance = Pick<Product,'id'|'name'|'image_url'|'stock'> & {
  available:number; status:keyof typeof states; publication:string; low_stock_threshold:number; last_adjusted:string|null
}
export type Movement = {
  id:number; product_id:number; before_qty:number; after_qty:number; delta:number
  kind:keyof typeof kinds; actor_id:number|null; reason:string; created_at:string; order_id:number|null
}
const date = (value:string)=>new Date(value).toLocaleString()
const initial = {q:'',category:'',status:''}
type Props = {api:Client;categories:Category[];back:()=>void}

export default function Inventory({api,categories,back}:Props) {
  const [filters,set] = useState(initial)
  const [product,select] = useState<Balance>()
  const [history,show] = useState(false)
  const [notice,tell] = useState('')
  const [page,turn] = useState(0)
  const params = new URLSearchParams({offset:String(page*pageSize),limit:String(pageSize+1)})
  for (const [key,value] of Object.entries(filters)) if(value) params.set(key,value)
  const query=params.toString()
  const load=useCallback((signal:AbortSignal)=>api.balances(query,signal),[api,query])
  const rows=useResource(load)
  function refresh() {
    select(undefined)
    rows.retry()
  }
  if (history || product) return <>
    <button className="quiet" onClick={()=>{show(false);refresh()}}>Back to inventory</button>
    {product && <Adjustment api={api} item={product} saved={text=>{tell(text);refresh()}}/>}
    <History api={api} product={product}/>
  </>
  return <>
    <button className="quiet" onClick={back}>Back to products</button>
    <div className="split"><h1>Inventory</h1><button onClick={()=>show(true)}>Movement history</button></div>
    {notice && <p role="status">{notice}</p>}
    <form className="filters" onSubmit={e=>{
      e.preventDefault()
      const data=new FormData(e.currentTarget)
      set({q:String(data.get('q')).trim(),category:String(data.get('category')),status:String(data.get('status'))})
      turn(0)
      rows.retry()
    }}>
      <label>Product name<input type="search" name="q" maxLength={160} defaultValue={filters.q}/></label>
      <label>Category<select name="category" defaultValue={filters.category}><option value="">All categories</option>
        {categories.map(c=><option key={c.id} value={c.slug}>{c.name}</option>)}</select></label>
      <label>Stock<select name="status" defaultValue={filters.status}><option value="">All products</option>
        {Object.entries(states).map(([key,value])=><option key={key} value={key}>{value}</option>)}</select></label>
      <button>Apply filters</button>
    </form>
    {rows.status!=='ready'?<Loading failed={rows.status==='error'} missing={rows.missing} retry={rows.retry}/>:
      <section className="panel">
        {!rows.data.length && <p className="empty">No products found.</p>}
        <ul>{rows.data.slice(0,pageSize).map(item=><li key={item.id}>
          <button onClick={()=>{tell('');select(item)}}>
            <Photo src={item.image_url}/>
            <span><strong>{item.name}</strong><span className="sub">#{item.id} · {item.publication}</span>
              <span className="sub">Last movement · {item.last_adjusted?date(item.last_adjusted):'None'}</span></span>
            <span>{item.stock} on hand<span className="sub">{item.available} available</span><span className="sub">Threshold {item.low_stock_threshold}</span></span>
            <span className={'status stock-'+item.status}>{states[item.status]}</span>
          </button>
        </li>)}</ul>
        <Pager page={page} next={rows.data.length>pageSize} turn={n=>{turn(n);rows.retry()}}/>
      </section>}
  </>
}

function Loading({failed,retry,missing}:{missing?:string;failed:boolean;retry:()=>void}) {
  return failed?<p role="alert">{missing||'Unable to load inventory. Check your connection and retry.'} <button onClick={retry}>Retry</button></p>:<p role="status">Loading…</p>
}

function Pager({page,next,turn}:{page:number;next:boolean;turn:(n:number)=>void}) {
  return <div className="pager">
    <button className="quiet" disabled={!page} onClick={()=>turn(page-1)}>Previous</button>
    Page {page+1}
    <button className="quiet" disabled={!next} onClick={()=>turn(page+1)}>Next</button>
  </div>
}

function Adjustment({api,item,saved}:{api:Client;item:Balance;saved:(s:string)=>void}) {
  const [busy,lock]=useState(false)
  const [error,fail]=useState('')
  async function submit(e:FormEvent<HTMLFormElement>,threshold=false) {
    e.preventDefault()
    const form=new FormData(e.currentTarget)
    const quantity=Number(form.get('quantity'))
    const reason=String(form.get('reason')).trim()
    const kind=String(form.get('kind'))
    const after=kind==='set'?quantity:item.stock+(kind==='increase'?quantity:-quantity)
    if (!threshold) {
      if (!reason || after===item.stock || after<0 || after>2147483647) return fail('Enter a reason and a change that leaves a valid stock quantity.')
      if (!confirm(item.name+'\n'+kind+' '+quantity+' · '+item.stock+' → '+after+' units\n'+reason+'\nConfirm adjustment?')) return
    }
    lock(true)
    fail('')
    try {
      if (threshold) {
        await api.threshold(item.id,quantity)
        saved('Threshold saved for '+item.name+'.')
      } else {
        const result=await api.adjust(item.id,{kind,quantity,reason,expected_stock:item.stock})
        saved(item.name+' · Stock adjusted from '+result.before_qty+' to '+result.after_qty+'.')
      }
    } catch(err) { fail(message(err)) }
    finally { lock(false) }
  }
  return <>
    <div className="split"><h1>{item.name}</h1><strong>#{item.id} · {item.stock} units</strong></div>
    {error && <p role="alert">{error}</p>}
    {item.publication==='archived'? <p>Archived · Read only</p>:<div className="editor">
      <form onSubmit={e=>submit(e)}><fieldset disabled={busy} className="panel">
        <h2>Adjust stock</h2>
        <label>Action<select name="kind"><option value="increase">Increase</option><option value="decrease">Decrease</option><option value="set">Set quantity</option></select></label>
        <label>Quantity<input name="quantity" type="number" min="0" max="2147483647" required/></label>
        <label>Reason<input name="reason" required maxLength={500}/></label>
        <button>Review adjustment</button>
      </fieldset></form>
      <form onSubmit={e=>submit(e,true)}><fieldset disabled={busy} className="panel">
        <h2>Low stock</h2>
        <label>Threshold<input type="number" min="0" max="2147483647" name="quantity" required defaultValue={item.low_stock_threshold}/></label>
        <p>Positive stock at or below this amount is low. Zero is out of stock.</p>
        <button>Save threshold</button>
      </fieldset></form>
    </div>}
  </>
}

function History({api,product}:{api:Client;product?:Balance}) {
  const [kind,setKind]=useState('')
  const [sort,setSort]=useState('desc')
  const [page,turn]=useState(0)
  const load=useCallback((signal:AbortSignal)=>{
    const params=new URLSearchParams({sort,offset:String(page*pageSize),limit:String(pageSize+1)})
    if(product) params.set('product_id',String(product.id))
    if(kind) params.set('kind',kind)
    return api.history(params.toString(),signal)
  },[api,product,kind,sort,page])
  const rows=useResource(load)
  return <section className="history">
    {product?<h2>Movement history</h2>:<h1>Movement history</h1>}
    <div className="actions">
      <label>Movement<select value={kind} onChange={e=>{setKind(e.target.value);turn(0);rows.retry()}}>
        <option value="">All types</option>{Object.entries(kinds).map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></label>
      <label>Date<select value={sort} onChange={e=>{setSort(e.target.value);turn(0);rows.retry()}}>
        <option value="desc">Newest first</option><option value="asc">Oldest first</option></select></label>
    </div>
    {rows.status!=='ready'?<Loading failed={rows.status==='error'} missing={rows.missing} retry={rows.retry}/>:<>
      {!rows.data.length && <p>No movements found.</p>}
      {rows.data.slice(0,pageSize).map(m=><article key={m.id} className="panel">
        <strong>Product #{m.product_id} · {kinds[m.kind]} · {m.before_qty} → {m.after_qty} ({m.delta>0?'+':''}{m.delta})</strong>
        <p>{m.reason}</p>
        <span className="sub">{date(m.created_at)} · {m.actor_id===null?'System · Order #'+m.order_id:'Admin #'+m.actor_id} · Movement #{m.id}</span>
      </article>)}
      <Pager page={page} next={rows.data.length>pageSize} turn={n=>{turn(n);rows.retry()}}/>
    </>}
  </section>
}
