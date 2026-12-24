import type { Product } from '../types'
import { categories } from '../catalog'

import { authenticated, Conflict, request } from '../session'
export { Conflict, message } from '../session'
import type { Balance, Movement } from './Inventory'
const products = '/admin/products'
export const pageSize = 15
export type Item = Product & {
  archived_at: string | null
  revision: number
  publication_issues: string[]
}
export type Fields = Pick<Product, 'name' | 'slug' | 'description' | 'category_id' | 'price_npr' | 'image_url'>
export type Action = 'publish' | 'unpublish' | 'archive'
export type Filters = { q: string; category: string; status: string; page: number }

const browser = {credentials:'include', headers:{'X-Admin-Session':'1'}} as const
type Lifetime = {remaining:number}

export function login(email:string,password:string) {
  return request<Lifetime>('/auth/login?audience=admin', {
    ...browser, method:'POST', headers:{...browser.headers,'Content-Type':'application/json'},
    body:JSON.stringify({email,password}),
  })
}

export function checkSession(active:boolean, expire:()=>void) {
  return request<Lifetime>('/auth/admin-session',{...browser,method:active?'POST':'GET'},expire)
}

export function adminClient(expire:()=>void) {
  const {send,stop} = authenticated('admin',expire)
  const revision = (item: Item) => "?expected_revision=" + item.revision
  return {
    stop, send,
    balances: (params:string,signal:AbortSignal)=>send<Balance[]>('/admin/inventory?'+params,'GET',undefined,signal),
    history: (params:string,signal:AbortSignal)=>send<Movement[]>('/admin/inventory/movements?'+params,'GET',undefined,signal),
    adjust: (id:number,data:object)=>send<Movement>('/admin/inventory/'+id+'/adjustments','POST',data),
    threshold: (id:number,low_stock_threshold:number)=>send('/admin/inventory/'+id+'/threshold','PUT',{low_stock_threshold}),
    logout: () => request<void>('/auth/logout', {...browser, method:'POST'}),
    categories: async (signal: AbortSignal) => categories(await send('/categories', 'GET', undefined, signal)),
    list(filters: Filters, signal: AbortSignal) {
      const params = new URLSearchParams({offset:String(filters.page * pageSize), limit:String(pageSize+1)})
      for (const key of ['q','status','category'] as const) if (filters[key]) params.set(key, filters[key])
      return send<Item[]>(products + '?' + params, 'GET', undefined, signal)
    },
    detail: (id: number, signal: AbortSignal) => send<Item>(products+'/'+id, 'GET', undefined, signal),
    create: (data: Fields) => send<Item>(products,'POST',data),
    edit: (item: Item, data: Partial<Fields>) =>
      send<Item>(products+'/'+item.id+revision(item),'PATCH',data),
    transition: (item: Item, action: Action) =>
      send<Item | {message:string}>(products+'/'+item.id+'/'+action+revision(item),'POST'),
    async upload(file: File) {
      if (!['image/jpeg','image/webp','image/png'].includes(file.type) || file.size > 5*1024*1024) {
        throw Error('Choose a JPEG, PNG or WebP up to 5 MiB.')
      }
      const data = await send<{image_url:string}>('/admin/media','POST',file)
      if (!/^\/media\/[a-f0-9]{32}\.webp$/.test(data.image_url)) throw Error('Invalid image response.')
      return data.image_url
    },
  }
}

export type Client = ReturnType<typeof adminClient>
