import {useState} from 'react'
import {message} from './session'
import type {Order} from './types'

type Summary = Pick<Order,'status'|'order_number'|'version'|'payment_status'|'request_status'|'disputed'> &
  Partial<Pick<Order,'decision'|'payment_method'>>

export default function OrderActions({submitAction,order,refresh}:{
  submitAction:(data:object)=>Promise<unknown>
  order:Summary
  refresh:()=>void
}) {
  const [busy,lock]=useState(false)
  const [error,fail]=useState('')
  const [action,set]=useState('')
  const transit=['dispatched','shipped','delivery_failed'].includes(order.status)
  const received=['received','delivered'].includes(order.status)
  const request=transit||received?'Request return':'Request cancellation'
  async function submit(kind:string,note?:string){
    if(busy||!window.confirm((kind==='receive'?'Confirm receipt':kind==='dispute'?'Report non-receipt':request)+' · '+order.order_number+'?'))return
    lock(true)
    fail('')
    try{
      await submitAction({version:order.version,action:kind,note})
      set('')
      refresh()
    }catch(err){fail(message(err))}
    finally{lock(false)}
  }
  return <>
    <p>{(!order.payment_method||order.payment_method==='cod')?'Cash on Delivery':order.payment_method} · {order.payment_status.replaceAll('_',' ')}</p>
    {order.request_status && <p>Request · {order.request_status.replaceAll('_',' ')} {order.decision}</p>}
    {order.disputed && <p role="status">Non-receipt reported. Under investigation.</p>}
    {error && <p role="alert">{error} <button onClick={refresh}>Refresh orders</button></p>}
    <div className="actions">
      {transit && order.request_status!=='returned' && <button disabled={busy} onClick={()=>submit('receive')}>Confirm receipt</button>}
      {(transit||received)&&!order.disputed && <button disabled={busy} className="outline" onClick={()=>set('dispute')}>Report non-receipt</button>}
      {order.status!=='cancelled'&&!['pending','return_approved','returned'].includes(order.request_status||'') &&
        <button disabled={busy} className="outline" onClick={()=>set('request')}>{request}</button>}
    </div>
    {action && <form key={action} onSubmit={e=>{e.preventDefault();void submit(action,String(new FormData(e.currentTarget).get('note')).trim())}}>
      <label>{action==='dispute'?'What happened?':request+' reason'}<input required name="note" maxLength={500}/></label>
      <p>We’ll review your request. Submission does not automatically cancel an order or issue a refund.</p>
      <div className="actions"><button disabled={busy}>Submit request</button><button type="button" className="quiet" onClick={()=>set('')}>Close</button></div>
    </form>}
  </>
}
