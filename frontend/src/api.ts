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
export const api = {
  products:(q='')=>request<Product[]>(`/products${q?`?q=${encodeURIComponent(q)}`:''}`),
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
