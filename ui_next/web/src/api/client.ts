/* Plain access to the API. Components use the queries in queries.ts instead. */

export class ApiError extends Error {
  readonly status: number

  constructor(status: number) {
    super('The server answered with status ' + status)
    this.name = 'ApiError'
    this.status = status
  }
}

type Params = Record<string, string | number | null | undefined>

/** Build an address from segments that may contain any character, and skip empty parameters */
function apiUrl(segments: string[], params: Params = {}): string {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) if (value) query.set(key, String(value))
  const search = query.toString()
  return '/api/' + segments.map(encodeURIComponent).join('/') + (search && '?' + search)
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init)
  if (!response.ok) throw new ApiError(response.status)
  return (await response.json()) as T
}

export function get<T>(segments: string[], params?: Params, signal?: AbortSignal): Promise<T> {
  return request<T>(apiUrl(segments, params), { signal })
}

export function post<T>(segments: string[], body: unknown): Promise<T> {
  return request<T>(apiUrl(segments), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}
