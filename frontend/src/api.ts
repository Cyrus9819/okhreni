import * as catalog from './catalog'
import type { Product, User, Order } from './types'
const API = import.meta.env.VITE_API_URL || 'http://localhost:8000/api'
export function token(){ return localStorage.getItem('okhreni_token') }
async function request<T>(path:string, options:RequestInit = {}):Promise<T>{
  const headers = new Headers(options.headers)
  if(options.body) headers.set('Content-Type','application/json')
  const t = token(); if(t) headers.set('Authorization',`Bearer ${t}`)
  const res = await fetch(`${API}${path}`,{...options,headers})
  if(!res.ok){ let message = `Request failed (${res.status})`; try{message=(await res.json()).detail || message}catch{}; throw new Error(message) }
  if(res.status===204) return undefined as T
  return res.json()
}
const missingProduct = Symbol()
async function publicGet(path: string, signal: AbortSignal): Promise<unknown> {
  const response = await fetch(API + path, { signal, credentials: 'omit', cache: 'no-store' })
  if (response.status === 404 && path.startsWith('/products/')) return missingProduct
  if (!response.ok) throw Error('Catalogue request failed')
  return response.json()
}

export const api = {
  products: async (q='', signal = new AbortController().signal) =>
    catalog.products(await publicGet('/products' + (q ? '?q='+encodeURIComponent(q) : ''), signal)),
  categories: async (signal: AbortSignal) => catalog.categories(await publicGet('/categories', signal)),
  product: async (id: number, signal: AbortSignal) => {
    const value = await publicGet('/products/'+id, signal)
    if (value === missingProduct) return null
    const item = catalog.product(value)
    if (item.id !== id) throw Error('Unexpected product')
    return item.is_active ? item : null
  },
  login:(email:string,password:string)=>request<{access_token:string;user:User}>('/auth/login',{method:'POST',body:JSON.stringify({email,password})}),
  register:(full_name:string,email:string,phone:string,password:string)=>request<{access_token:string;user:User}>('/auth/register',{method:'POST',body:JSON.stringify({full_name,email,phone,password})}),
  me:()=>request<User>('/auth/me'),
  placeOrder:(payload:unknown)=>request<Order>('/orders',{method:'POST',body:JSON.stringify(payload)}),
  mine:()=>request<Order[]>('/orders/mine'),
  adminOrders:()=>request<Order[]>('/orders'),
  updateStatus:(id:number,status:string)=>request(`/orders/${id}/status?status=${status}`,{method:'PATCH'}),
  addProduct:(data:unknown)=>request<Product>('/admin/products',{method:'POST',body:JSON.stringify(data)}),
  updateProduct:(id:number,data:unknown)=>request<Product>(`/admin/products/${id}`,{method:'PUT',body:JSON.stringify(data)}),
  archiveProduct:(id:number)=>request(`/admin/products/${id}`,{method:'DELETE'})
}
