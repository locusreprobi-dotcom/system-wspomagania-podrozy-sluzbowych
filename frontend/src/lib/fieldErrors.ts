import { ApiError } from '../api/client'

export function fieldErrors(error: unknown): Record<string, string> {
  if (!(error instanceof ApiError) || error.status !== 400) return {}
  if (!error.data || typeof error.data !== 'object') return {}
  const result: Record<string, string> = {}
  for (const [field, value] of Object.entries(error.data as Record<string, unknown>)) {
    if (typeof value === 'string') result[field] = value
    else if (Array.isArray(value) && typeof value[0] === 'string') result[field] = value[0]
  }
  return result
}
