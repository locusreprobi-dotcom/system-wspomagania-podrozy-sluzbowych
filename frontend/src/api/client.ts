const API_PREFIX = '/api'
const CSRF_COOKIE = 'csrftoken'

export class ApiError extends Error {
  status: number
  data: unknown

  constructor(message: string, status: number, data: unknown) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.data = data
  }
}

type Method = 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'

export const AUTH_FORBIDDEN_EVENT = 'auth:forbidden'

function getCookie(name: string): string | null {
  const match = document.cookie.split('; ').find((row) => row.startsWith(`${name}=`))
  return match ? decodeURIComponent(match.slice(name.length + 1)) : null
}

async function ensureCsrfToken(): Promise<string> {
  let token = getCookie(CSRF_COOKIE)
  if (!token) {
    await fetch(`${API_PREFIX}/auth/csrf/`, { credentials: 'same-origin' })
    token = getCookie(CSRF_COOKIE)
  }
  return token ?? ''
}

function extractMessage(data: unknown, status: number): string {
  if (data && typeof data === 'object') {
    const record = data as Record<string, unknown>
    if (typeof record.detail === 'string') return record.detail
    for (const value of Object.values(record)) {
      if (Array.isArray(value) && typeof value[0] === 'string') return value[0]
      if (typeof value === 'string') return value
    }
  }
  if (status === 401 || status === 403) return 'Brak uprawnień do wykonania tej operacji.'
  if (status >= 500) return 'Wystąpił błąd serwera. Spróbuj ponownie później.'
  return 'Wystąpił nieoczekiwany błąd.'
}

async function apiRequest<T>(path: string, method: Method = 'GET', body?: unknown): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' }
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (method !== 'GET') headers['X-CSRFToken'] = await ensureCsrfToken()

  const response = await fetch(`${API_PREFIX}${path}`, {
    method,
    headers,
    credentials: 'same-origin',
    body: body === undefined ? undefined : JSON.stringify(body),
  })

  if (response.status === 204) return undefined as T

  const data: unknown = await response.json().catch(() => null)
  if ((response.status === 401 || response.status === 403) && !path.startsWith('/auth/')) {
    window.dispatchEvent(new Event(AUTH_FORBIDDEN_EVENT))
  }
  if (!response.ok) throw new ApiError(extractMessage(data, response.status), response.status, data)
  return data as T
}

export const api = {
  get: <T>(path: string) => apiRequest<T>(path, 'GET'),
  post: <T>(path: string, body?: unknown) => apiRequest<T>(path, 'POST', body),
  put: <T>(path: string, body?: unknown) => apiRequest<T>(path, 'PUT', body),
  patch: <T>(path: string, body?: unknown) => apiRequest<T>(path, 'PATCH', body),
  delete: <T>(path: string) => apiRequest<T>(path, 'DELETE'),
}
