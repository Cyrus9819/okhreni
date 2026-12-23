import type { Product } from '../types'
import { categories } from '../catalog'

const base = import.meta.env.VITE_API_URL || (import.meta.env.DEV ? 'http://localhost:8000/api' : '/api')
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

export class Conflict extends Error {}

export function message(error: unknown) {
  return error instanceof Error ? error.message : 'Request failed. Please try again.'
}

async function request<T>(path: string, options: RequestInit, expire?: () => void): Promise<T> {
  const timeout = AbortSignal.timeout(30000)
  try {
    const response = await fetch(base + path, {
      ...options, cache: 'no-store', credentials: 'omit', redirect: 'error',
      signal: options.signal ? AbortSignal.any([options.signal, timeout]) : timeout,
    })
    if (response.ok) return response.status === 204 ? undefined as T : await response.json()
    if (expire && [401,403].includes(response.status)) {
      expire()
      throw Error('Session ended.')
    }
    const body = await response.json().catch(() => ({}))
    if (response.status === 409 && body.detail?.startsWith('Product changed')) {
      throw new Conflict('Another edit was saved. Copy your changes before loading the latest version.')
    }
    const invalid = body.fields?.map((f: {location: string[]}) => f.location.at(-1)).join(', ')
    throw new Error(invalid ? 'Check these fields: ' + invalid :
      response.status >= 500 ? 'Service unavailable. Check the saved state before retrying.' :
      body.detail || 'Request failed. Try again.')
  } catch (error) {
    if (error instanceof TypeError || timeout.aborted) {
      throw new Error('Connection interrupted. Check the saved state before retrying.')
    }
    throw error
  }
}

export async function login(email: string, password: string) {
  const { access_token, user } = await request<{access_token: string; user: {role: string}}>('/auth/login', {
    method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({email,password}),
  })
  if (user.role !== 'admin') throw Error('Administrator access required.')
  // Used only to clear idle UI. The server validates the JWT and current grant.
  const payload = access_token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')
  const expires = JSON.parse(atob(payload)).exp * 1000
  if (!Number.isFinite(expires) || expires <= Date.now()) throw Error('Session expired.')
  return { token: access_token, expires }
}

export function adminClient(token: string, expire: () => void) {
  const session = new AbortController()
  async function send<T>(path: string, method = 'GET', data?: object, signal?: AbortSignal) {
    const headers = new Headers({Authorization: 'Bearer ' + token})
    if (data) headers.set('Content-Type', data instanceof File ? data.type : 'application/json')
    return request<T>(path, {
      method, headers, body: data instanceof File ? data : JSON.stringify(data),
      signal: signal ? AbortSignal.any([session.signal,signal]) : session.signal,
    }, expire)
  }
  const revision = (item: Item) => '?expected_revision=' + item.revision
  return {
    stop: () => session.abort(),
    logout: () => request<void>('/auth/logout', {method:'POST', headers:{Authorization:'Bearer '+token}}),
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
