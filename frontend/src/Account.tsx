import OrderActions from './OrderActions'
import { importGuest } from './guest'
import Shopping from './Shopping'
import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { authenticated, message, request } from './session'
import type { Order, User } from './types'
import { useResource } from './useResource'
import './admin/admin.css'
import './account.css'

export type Session = ReturnType<typeof authenticated> & {expires:number; logout:()=>Promise<void>}
type Props = {api:Session}
type Submit = FormEvent<HTMLFormElement>
export type Saved = {
  id:number; recipient:string; phone:string; province:string; district:string
  municipality:string; ward:number; locality:string; instructions:string; is_default:boolean
}
const addresses='/customer/addresses'
const profile='/customer/profile'
const browser={credentials:'include',headers:{'X-Customer-Session':'1'}} as const

function NewPassword() {
  return <>
    <label>New password<input required minLength={15} autoComplete="new-password" type="password" name="password"/>
      <span className="sub">At least 15 characters, up to 72 UTF-8 bytes.</span></label>
    <label>Confirm password<input required type="password" autoComplete="new-password" name="confirm"/></label>
  </>
}

function checked(form:FormData) {
  const value=String(form.get('password'))
  if(value!==form.get('confirm')) throw Error('Passwords do not match.')
  if(!value.trim() || [...value].length<15 || new TextEncoder().encode(value).length>72)
    throw Error('Use at least 15 characters and at most 72 UTF-8 bytes.')
  return value
}

export default function Account() {
  const [api,start]=useState<Session>()
  const [register,toggle]=useState(false)
  const [busy,lock]=useState(false)
  const [notice,tell]=useState('')
  const [pending,setPending]=useState(false)
  const checkout=location.hash==='#checkout'
  async function connect(session:Session, restored=false) {
    lock(true)
    tell('')
    try {
      const skipped=await importGuest(session)
      setPending(false)
      if(skipped) tell(skipped+' units could not be added because availability or quantity limits changed. Review your cart.')
      else if(checkout && !restored) {
        try {await session.send('/cart/checkout','POST')}
        catch(err){tell(message(err))}
      }
    } catch {
      setPending(true)
      tell('Could not confirm the cart transfer. Review your account cart before checkout.')
    } finally {lock(false)}
  }
  function clear(session:Session,text:string) {
    setPending(false)
    session.stop()
    start(current=>current===session?undefined:current)
    toggle(false)
    tell(text)
  }
  const [checking,check]=useState(true)
  function restore(remaining:number) {
    if(!(remaining>0)) throw Error('Session ended. Sign in again.')
    const session:Session={
      ...authenticated('customer',()=>clear(session,'Session ended. Sign in again.')),
      expires:Date.now()+remaining*1000,
      logout:()=>request<void>('/customer/logout',{...browser,method:'POST'}),
    }
    start(session)
    return session
  }
  useEffect(()=>{
    document.title='My account · OKHRENI'
    let active=true
    let denied=false
    request<{remaining:number}>('/auth/customer-session',browser,()=>{denied=true})
      .then(({remaining})=>{
        if(active) void connect(restore(remaining),true)
      })
      .catch(()=>{if(active&&!denied) tell('Cannot verify session. Reload to retry.')})
      .finally(()=>{if(active) check(false)})
    const resume=(e:PageTransitionEvent)=>{if(e.persisted) location.reload()}
    window.addEventListener('pageshow',resume)
    return ()=>{active=false;window.removeEventListener('pageshow',resume)}
  },[])
  useEffect(()=>{
    if(!api) return
    const timer=setTimeout(()=>clear(api,'Session ended. Sign in again.'),api.expires-Date.now())
    return ()=>clearTimeout(timer)
  },[api])

  async function enter(e:Submit) {
    e.preventDefault()
    const form=new FormData(e.currentTarget)
    lock(true)
    tell('')
    try {
      const email=String(form.get('email')).trim()
      const data=register?{email,password:checked(form),full_name:form.get('full_name')}:{email,password:form.get('password')}
      const {remaining}=await request<{remaining:number}>(
        register?'/auth/register':'/auth/login?audience=customer',
        {...browser,method:'POST',headers:{...browser.headers,'Content-Type':'application/json'},body:JSON.stringify(data)})
      await connect(restore(remaining))
    } catch(error) {tell(message(error))}
    finally {lock(false)}
  }
  async function logout(session:Session) {
    lock(true)
    clear(session,'Signing out…')
    try {await session.logout();tell('Signed out on all devices.')}
    catch {tell('Local session cleared. Server logout could not be confirmed.')}
    finally {lock(false)}
  }

  if(checking) return <main role="status">Checking session…</main>
  if(!api) return <main className="login">
    <div className="landscape"><a href="/" className="brand">OKHRENI</a></div>
    <form key={String(register)} onSubmit={enter}>
      <small>Customer account</small>
      {checkout && <p>Sign in or register to continue checkout. Your cart will be saved to your account.</p>}<h1>{register?'Create account':'Sign in'}</h1>
      {register && <label>Full name<input name="full_name" required minLength={2} maxLength={120} autoComplete="name"/></label>}
      <label>Email address<input required type="email" name="email" autoComplete="username" maxLength={255}/></label>
      {register?<NewPassword/>:<label>Password<input name="password" required type="password" autoComplete="current-password"/></label>}
      {notice && <p role="status">{notice}</p>}
      <button disabled={busy}>{busy?'Please wait…':register?'Register':'Sign in'}</button>
      <button disabled={busy} type="button" className="outline" onClick={()=>{toggle(!register);tell('')}}>{register?'Already registered? Sign in':'Create account'}</button>
      <a href="/">Return to storefront</a>
    </form>
  </main>
  return <>
    <header><a href="/" className="brand">OKHRENI</a><nav>
      <a href="/#shop" target="_blank" rel="noopener">Storefront</a>
      <button className="quiet" onClick={()=>logout(api)}>Sign out</button>
    </nav></header>
    {busy?<main className="dashboard" role="status">Preparing your cart…</main>:pending?
      <main className="dashboard"><p role="alert">{notice}</p>
        <button onClick={()=>connect(api)}>Retry cart transfer</button>
        <button className="outline" onClick={()=>setPending(false)}>Continue to account</button>
      </main>:
      <>{notice && <p role="status">{notice}</p>}<Overview api={api} changed={()=>clear(api,'Password changed. Sign in again.')}/></>}
  </>
}

function Overview({api,changed}:Props & {changed:()=>void}) {
  const [section,show]=useState(['#cart','#checkout'].includes(location.hash)?'Cart':location.hash.startsWith('#buy/')?'Shop':'Profile')
  const [count,setCount]=useState<number>()
  useEffect(()=>{
    if(section==='Cart'||section==='Shop') return
    const controller=new AbortController()
    api.send<{items:{quantity:number}[]}>('/cart','GET',undefined,controller.signal)
      .then(data=>{if(!controller.signal.aborted)setCount(data.items.reduce((n,i)=>n+i.quantity,0))})
      .catch(()=>{})
    return ()=>controller.abort()
  },[api,section])
  const [saved,tell]=useState(false)
  const load=useCallback((signal:AbortSignal)=>api.send<User>(profile,'GET',undefined,signal),[api])
  const user=useResource(load)
  return <main className="account dashboard">
    <small>My account</small>
    {user.status!=='ready'?<Pending failed={user.status==='error'} retry={user.retry}/>:<>
      <h1>{user.data.full_name}</h1><p>{user.data.email}</p>
      <nav aria-label="Account">{['Shop','Cart','Profile','Saved addresses','Order history','Password'].map(name=>
        <button key={name} className={section===name?'':'outline'} aria-pressed={section===name} onClick={()=>{tell(false);show(name)}}>{name}{name==='Cart' && count!==undefined?' ('+count+')':''}</button>)}</nav>
      {saved && <p role="status">Profile saved.</p>}
      {section==='Shop'||section==='Cart'?<Shopping key={section} api={api} section={section} show={show} count={setCount}/>:section==='Saved addresses'?<Addresses api={api}/>:section==='Order history'?<Orders api={api}/>:
        <Settings key={section} api={api} user={user.data} password={section==='Password'} refresh={()=>{tell(true);user.retry()}} changed={changed}/>}
    </>}
  </main>
}

function Pending({failed,retry}:{failed:boolean;retry:()=>void}) {
  return failed?<p role="alert">Unable to load account data. <button onClick={retry}>Retry</button></p>:<p role="status">Loading…</p>
}

function Settings({api,password,user,refresh,changed}:Props & {password:boolean;user:User;refresh:()=>void;changed:()=>void}) {
  const [busy,lock]=useState(false)
  const [error,fail]=useState('')
  async function submit(e:Submit) {
    e.preventDefault()
    const form=new FormData(e.currentTarget)
    lock(true)
    fail('')
    try {
      if(password) {
        await api.send('/customer/password','POST',{current_password:form.get('current_password'),new_password:checked(form)})
        changed()
      } else {
        await api.send(profile,'PATCH',{full_name:form.get('full_name')})
        refresh()
      }
    } catch(err) {fail(message(err))}
    finally {lock(false)}
  }
  return <form className="panel" onSubmit={submit}>
    <h2>{password?'Change password':'Profile'}</h2>
    {password?<><label>Current password<input required type="password" name="current_password" autoComplete="current-password"/></label>
      <NewPassword/><p>This signs you out on all devices.</p></>:
      <label>Full name<input name="full_name" required minLength={2} maxLength={120} defaultValue={user.full_name}/></label>}
    {error && <p role="alert">{error}</p>}
    <button disabled={busy}>{busy?'Saving…':password?'Change password':'Save profile'}</button>
  </form>
}

function Addresses({api}:Props) {
  const load=useCallback((signal:AbortSignal)=>api.send<Saved[]>(addresses,'GET',undefined,signal),[api])
  const list=useResource(load)
  const [edit,select]=useState<Saved|'new'>()
  const [busy,lock]=useState(false)
  const [error,fail]=useState('')
  const item=edit==='new'?undefined:edit
  async function write(path:string,method:string,data?:object) {
    lock(true)
    fail('')
    try {
      await api.send(path,method,data)
      select(undefined)
      list.retry()
    } catch(err) {fail(message(err))}
    finally {lock(false)}
  }
  function save(e:Submit) {
    e.preventDefault()
    const data=Object.fromEntries(new FormData(e.currentTarget))
    void write(item?addresses+'/'+item.id:addresses,item?'PUT':'POST',{...data,ward:Number(data.ward)})
  }
  const fields={recipient:'Recipient full name',phone:'Contact phone',province:'Province',district:'District',municipality:'Municipality or rural municipality',ward:'Ward number',locality:'Street, locality or tole'}
  if(edit) return <form className="panel" onSubmit={save}>
    <h2>{item?'Edit address':'Add address'} · Nepal</h2>
    <div className="address-fields">{(Object.keys(fields) as (keyof typeof fields)[]).map(key=>
      <label key={key}>{fields[key]}<input required name={key} defaultValue={item?.[key]}
        type={key==='ward'?'number':key==='phone'?'tel':'text'} min={1} max={99}
        maxLength={key==='locality'?200:120} minLength={key==='locality'?1:2}/>
        {key==='phone' && <span className="sub">8–10 digits, optional 0 or +977 prefix. No spaces.</span>}</label>)}</div>
    <label>Delivery instructions (optional)<textarea name="instructions" maxLength={500} defaultValue={item?.instructions}/></label>
    {error && <p role="alert">{error}</p>}
    <div className="actions"><button disabled={busy}>Save address</button>
      <button disabled={busy} type="button" className="quiet" onClick={()=>{select(undefined);fail('')}}>Cancel</button></div>
  </form>
  if(list.status!=='ready') return <Pending failed={list.status==='error'} retry={list.retry}/>
  return <>
    <div className="split"><h2>Saved addresses</h2><button disabled={busy} onClick={()=>{select('new');fail('')}}>Add address</button></div>
    {error && <p role="alert">{error}</p>}
    {!list.data.length && <p>No saved addresses yet.</p>}
    {list.data.map(a=><article className="panel" key={a.id}>
      <h2>{a.recipient}</h2>{a.is_default && <small>Default address</small>}
      <p>{a.phone}<br/>{a.locality}, Ward {a.ward}, {a.municipality}, {a.district}, {a.province}<br/>{a.instructions}</p>
      <div className="actions">
        <button disabled={busy} onClick={()=>{select(a);fail('')}}>Edit</button>
        {!a.is_default && <button disabled={busy} className="outline" onClick={()=>write(addresses+'/'+a.id+'/default','PUT')}>Make default</button>}
        <button disabled={busy} className="quiet" onClick={()=>{if(confirm('Delete this address?')) void write(addresses+'/'+a.id,'DELETE')}}>Delete</button>
      </div>
    </article>)}
  </>
}

function Orders({api}:Props) {
  const [page,turn]=useState(0)
  const load=useCallback((signal:AbortSignal)=>api.send<(Order & {created_at:string})[]>('/orders/mine?limit=11&offset='+page*10,'GET',undefined,signal),[api,page])
  const orders=useResource(load)
  if(orders.status!=='ready') return <Pending failed={orders.status==='error'} retry={orders.retry}/>
  return <>
    <h2>Order history</h2>
    {!orders.data.length && <p>No orders yet.</p>}
    {orders.data.slice(0,10).map(o=><article className="panel" key={o.id}>
      <h2>{o.order_number}</h2><p>{new Date(o.created_at).toLocaleDateString()} · {o.status.replaceAll('_',' ')}</p>
      {o.items.map(i=><p key={i.product_id}>{i.product_name} × {i.quantity}</p>)}
      <strong>{o.delivery_pending?'Subtotal · delivery charge pending':'Total'} · NPR {o.total_npr.toLocaleString('en-IN')}</strong>
    <OrderActions order={o} refresh={orders.retry} submitAction={data=>api.send('/orders/'+o.id+'/actions','POST',data)}/>
    </article>)}
    {(page>0 || orders.data.length>10) && <div className="pager">
      <button disabled={!page} onClick={()=>{turn(page-1);orders.retry()}}>Previous</button>
      <button disabled={orders.data.length<=10} onClick={()=>{turn(page+1);orders.retry()}}>Next</button>
    </div>}
  </>
}
