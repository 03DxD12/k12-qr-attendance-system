import { handlePagesDemoRequest } from './pagesDemoFallback'

const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api/v1'
export const IS_STATIC_PREVIEW =
  import.meta.env.VITE_GITHUB_PAGES === 'true' && !import.meta.env.VITE_API_BASE_URL

export class ApiError extends Error {
  status: number
  detail: string

  constructor(status: number, detail: string) {
    super(detail)
    this.status = status
    this.detail = detail
  }
}

export async function apiRequest<T>(path: string, options: RequestInit = {}): Promise<T> {
  if (IS_STATIC_PREVIEW) {
    return handlePagesDemoRequest<T>(path, options)
  }

  const headers = new Headers(options.headers || {})
  if (!(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    credentials: 'include',
  })

  if (!response.ok) {
    let detail = `Request failed (${response.status})`
    try {
      const data = await response.json()
      if (typeof data?.detail === 'string') {
        detail = data.detail
      } else if (Array.isArray(data?.detail)) {
        detail = data.detail.map((d: { msg?: string }) => d.msg || 'Validation error').join('; ')
      }
    } catch {
      // ignore non-JSON error bodies
    }
    throw new ApiError(response.status, detail)
  }

  if (response.status === 204) {
    return undefined as T
  }

  return (await response.json()) as T
}
