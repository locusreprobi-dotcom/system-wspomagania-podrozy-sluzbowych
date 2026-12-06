export type Role = 'admin' | 'employee'

export interface User {
  id: number
  username: string
  first_name: string
  last_name: string
  full_name: string
  role: Role
  role_label: string
}

export const ROLE_LABELS: Record<Role, string> = {
  admin: 'Administrator',
  employee: 'Pracownik',
}
