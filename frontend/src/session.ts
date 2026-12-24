const base = import.meta.env.VITE_API_URL || (import.meta.env.DEV ? 'http://localhost:8000/api' : '/api')
export class MissingEndpoint extends Error {}
export class Conflict extends Error {}

export function message(error: unknown) {
  return error instanceof Error ? error.message : 'Request failed. Please try again.'
}

export async function request<T>(path: string, options: RequestInit, expire?: () => void): Promise<T> {
  const timeout = AbortSignal.timeout(30000)
  try {
    const response = await fetch(base + path, {
      ...options, cache: 'no-store', credentials: options.credentials ?? 'omit', redirect: 'error',
      signal: options.signal ? AbortSignal.any([options.signal, timeout]) : timeout,
    })
    if (response.ok) return response.status === 204 ? undefined as T : await response.json()
    if (expire && [401,403].includes(response.status)) {
      expire()
      throw Error('Session ended.')
    }
    if(response.status===404 && path.startsWith('/admin/') && !/\/\d+/.test(path.split('?')[0])){
      throw new MissingEndpoint('API route missing (404). Check the backend image and run the approved database upgrade procedure.')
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

export function authenticated(role:"admin" | "customer",expire:()=>void) {
  const session = new AbortController()
  async function send<T>(path: string, method = 'GET', data?: object, signal?: AbortSignal) {
    const headers = new Headers(role === 'admin' ? {'X-Admin-Session':'1'} : {'X-Customer-Session':'1'})
    if (data) headers.set('Content-Type', data instanceof File ? data.type : 'application/json')
    return request<T>(path, {
      method, headers, credentials: 'include', body: data instanceof File ? data : JSON.stringify(data),
      signal: signal ? AbortSignal.any([session.signal,signal]) : session.signal,
    }, expire)
  }
  return {send,stop:()=>session.abort()}
}
