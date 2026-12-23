const base = import.meta.env.VITE_API_URL || (import.meta.env.DEV ? 'http://localhost:8000/api' : '/api')
export class Conflict extends Error {}

export function message(error: unknown) {
  return error instanceof Error ? error.message : 'Request failed. Please try again.'
}

export async function request<T>(path: string, options: RequestInit, expire?: () => void): Promise<T> {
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

export function expiry(access_token:string) {
  // Used only to clear idle UI. The server validates the JWT and current grant.
  const payload = access_token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')
  const expires = JSON.parse(atob(payload)).exp * 1000
  if (!Number.isFinite(expires) || expires <= Date.now()) throw Error('Session expired.')
  return expires
}

export function authenticated(token:string,expire:()=>void) {
  const session = new AbortController()
  async function send<T>(path: string, method = 'GET', data?: object, signal?: AbortSignal) {
    const headers = new Headers({Authorization: 'Bearer ' + token})
    if (data) headers.set('Content-Type', data instanceof File ? data.type : 'application/json')
    return request<T>(path, {
      method, headers, body: data instanceof File ? data : JSON.stringify(data),
      signal: signal ? AbortSignal.any([session.signal,signal]) : session.signal,
    }, expire)
  }
  return {send,stop:()=>session.abort()}
}
