import {useState, type FormEvent} from 'react'
import {request,message} from './session'
import OrderActions from './OrderActions'
import {readGuest,saveGuest} from './guest'

type Delivery={address:Record<string,string|number>;email:string|null}
type Quote=Delivery & {code:string;items:{name:string;quantity:number;price_npr:number}[];expires:number;total_npr:number}
type Receipt={version:number;disputed:boolean;request_status:string|null;order_number:string;status:string;payment_status:string;total_npr:number;delivery_pending:boolean}
const fields={recipient:'Full name',phone:'Phone number',province:'Province',district:'District',municipality:'Municipality or rural municipality',ward:'Ward number',locality:'Street, locality or tole',instructions:'Delivery instructions (optional)'}
const money=(n:number)=>'NPR '+n.toLocaleString('en-IN')

function send<T>(path:string,method:string,code?:string,data?:object){
  const headers=new Headers()
  if(code) headers.set('Authorization','Bearer '+code)
  if(data) headers.set('Content-Type','application/json')
  return request<T>('/guest/'+path,{method,headers,body:data?JSON.stringify(data):undefined})
}

export default function GuestCheckout({lookup}:{lookup:boolean}){
  const [quote,set]=useState<Quote>()
  const [cartId,identify]=useState('')
  const [access,remember]=useState('')
  const [receipt,show]=useState<Receipt>()
  const [busy,lock]=useState(false)
  const [error,fail]=useState('')
  async function run(work:()=>Promise<void>){
    if(busy)return
    lock(true);fail('')
    try{await work(); document.getElementById('shop')?.scrollIntoView()}
    catch(err){fail(message(err))}
    finally{lock(false)}
  }
  function review(event:FormEvent<HTMLFormElement>){
    event.preventDefault()
    const form=new FormData(event.currentTarget)
    void run(async()=>{
      const cart=readGuest()
      if(!cart?.items.length)throw Error('Your cart is empty.')
      const address=Object.fromEntries(Object.keys(fields).map(k=>[k,k==='ward'?Number(form.get(k)):form.get(k)]))
      const data=await send<Quote>('review','POST',undefined,{address,email:form.get('email')||null,items:cart.items,payment_method:'cod'})
      identify(cart.merge_id)
      set(data)
    })
  }
  async function confirm(){
    if(!quote)return
    const {address,email,code}=quote
    const result=await send<Receipt>('confirm','POST',code,{address,email,payment_method:'cod'})
    remember(code)
    show(result)
    try{if(readGuest()?.merge_id===cartId)saveGuest([])}
    catch{fail('Order placed. Check your browser cart before shopping again.')}
  }
  function refresh(){
    void run(async()=>show(await send<Receipt>('receipt','GET',access)))
  }
  return <div className="guest guest-order">
    <h1>{receipt?'Order confirmation':lookup?'Find a guest order':quote?'Review your order':'Guest checkout'}</h1>
    {error&&<p role="alert">{error}</p>}
    {receipt?<section role="status">
      <h2>{receipt.order_number}</h2>
      <p>{receipt.status.replaceAll('_',' ')}</p>
      <OrderActions order={receipt} refresh={refresh}
        submitAction={async data=>show(await send<Receipt>('actions','POST',access,data))}/>
      <button disabled={busy} onClick={refresh}>Refresh status</button>
      <strong>{money(receipt.total_npr)} {receipt.delivery_pending?'plus delivery, pending confirmation':'total'}</strong>
      <a className="text-link" href="#shop">Continue shopping</a>
    </section>:lookup?<form onSubmit={e=>{
      e.preventDefault()
      const code=String(new FormData(e.currentTarget).get('code')).trim()
      void run(async()=>{show(await send<Receipt>('receipt','GET',code));remember(code)})
    }}>
      <label>Private receipt code<input required name="code" type="password" autoComplete="off" maxLength={43}/></label>
      <button disabled={busy}>Find order</button>
    </form>:<>
      <form hidden={!!quote} onSubmit={review}>
        <h2>Delivery in Nepal</h2>
        <div className="guest-fields">
          {Object.entries(fields).map(([k,title])=><label key={k}>{title}
            <input name={k} required={k!=='instructions'} type={k==='ward'?'number':k==='phone'?'tel':'text'}
              min={1} max={99} maxLength={k==='instructions'?500:k==='locality'?200:120}/>
            {k==='phone'&&<small>8–10 digits, optional 0 or +977 prefix. No spaces.</small>}
          </label>)}
          <label>Email (optional)<input name="email" type="email" maxLength={255}/></label>
        </div>
        <fieldset><legend>Payment</legend>
          <label><input type="radio" name="method" defaultChecked required/>Cash on Delivery</label>
          <label><input type="radio" disabled/>eSewa · Coming Soon</label>
          <label><input type="radio" disabled/>Khalti · Coming Soon</label>
        </fieldset>
        <p>Coverage and delivery fee require confirmation. Review reserves stock temporarily.</p>
        <button disabled={busy}>Review order</button>
        <a className="text-link" href="#cart">Back to cart</a>
      </form>
      {quote&&<section>
        {quote.items.map((i,n)=><p key={n}>{i.name.replace(/ \(Demo\)$/,'')} · {i.quantity} × {money(i.price_npr)} = {money(i.quantity*i.price_npr)}</p>)}
        <strong>Subtotal · {money(quote.total_npr)} plus delivery, pending confirmation</strong>
        <h2>Cash on Delivery</h2>
        <p>{Object.values(quote.address).filter(Boolean).join(' · ')} · Nepal {quote.email}</p>
        <p>Reserved until {new Date(quote.expires*1000).toLocaleTimeString()} local time.</p>
        <button disabled={busy} onClick={()=>run(confirm)}>Confirm guest order</button>
        <button disabled={busy} onClick={()=>run(async()=>{await send('review','DELETE',quote.code);set(undefined)})}>Release and edit</button>
      </section>}
    </>}
    {quote&&<aside>Save this private receipt code. Use it under Cart → Find a guest order, including if confirmation is interrupted. Anyone with it can view status and act on your order. Keep it private.
      <code>{quote.code}</code></aside>}
    {busy&&<p role="status">Please wait…</p>}
  </div>
}
