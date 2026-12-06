import { Badge as MantineBadge } from '@mantine/core'
import type { ReactNode } from 'react'

interface BadgeProps {
  variant?: 'neutral' | 'primary' | 'success' | 'warning' | 'danger'
  children: ReactNode
  className?: string
}

const COLORS = {
  neutral: 'var(--color-neutral)',
  primary: 'var(--color-primary)',
  success: 'var(--color-success)',
  warning: 'var(--color-warning)',
  danger: 'var(--color-danger)',
}

export function Badge({ variant = 'neutral', children, className }: BadgeProps) {
  return (
    <MantineBadge color={COLORS[variant]} tt="none" fw={500} className={className}>
      {children}
    </MantineBadge>
  )
}
