import type { Session } from './Account'

type Line={product_id:number;quantity:number}
type Guest={merge_id:string;items:Line[]}
const guestCartStorageName='okhreni.guest.v1'

export function readGuest():Guest|null {
  const raw=localStorage.getItem(guestCartStorageName)
  if(!raw) return null
  const data=JSON.parse(raw)
  if(!/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/.test(data?.merge_id)
    || !Array.isArray(data.items) || data.items.length>100
    || !data.items.every((i:Line)=>Number.isInteger(i?.product_id)&&i.product_id>0&&i.product_id<=2147483647
      && Number.isInteger(i.quantity)&&i.quantity>0&&i.quantity<=30)
    || new Set(data.items.map((i:Line)=>i.product_id)).size!==data.items.length)
    throw Error('Invalid saved cart')
  return {merge_id:data.merge_id,items:data.items.map(({product_id,quantity}:Line)=>({product_id,quantity}))}
}

export function saveGuest(items:Line[]){
  if(items.length>100) throw Error('Cart full')
  if(items.length) localStorage.setItem(guestCartStorageName,JSON.stringify({merge_id:crypto.randomUUID(),items}))
  else localStorage.removeItem(guestCartStorageName)
  window.dispatchEvent(new Event('guest-change'))
}

export async function importGuest(api:Session) {
  const guest=readGuest()
  if(!guest) return 0
  const result=await api.send<{merge_id:string;skipped:number}>('/cart/merge','POST',guest)
  if(result.merge_id!==guest.merge_id || !Number.isInteger(result.skipped)) throw Error('Import not confirmed')
  if(readGuest()?.merge_id===guest.merge_id) saveGuest([])
  return result.skipped
}
