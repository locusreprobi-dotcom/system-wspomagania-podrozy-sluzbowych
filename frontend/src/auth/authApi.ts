import { api } from '../api/client'
import type { User } from './types'

interface UserResponse {
  user: User | null
}

export async function fetchCurrentUser(): Promise<User | null> {
  const data = await api.get<UserResponse>('/auth/me/')
  return data.user
}

export async function loginRequest(username: string, password: string): Promise<User> {
  const data = await api.post<UserResponse>('/auth/login/', { username, password })
  if (!data.user) throw new Error('Brak danych użytkownika w odpowiedzi serwera.')
  return data.user
}

export async function logoutRequest(): Promise<void> {
  await api.post<void>('/auth/logout/')
}
