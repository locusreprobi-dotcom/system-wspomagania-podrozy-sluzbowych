import { Alert as MantineAlert } from '@mantine/core'
import IconAlertCircle from '@tabler/icons-react/icons/IconAlertCircle'
import IconAlertTriangle from '@tabler/icons-react/icons/IconAlertTriangle'
import IconCircleCheck from '@tabler/icons-react/icons/IconCircleCheck'
import IconInfoCircle from '@tabler/icons-react/icons/IconInfoCircle'
import type { ReactNode } from 'react'

interface AlertProps {
  variant?: 'info' | 'success' | 'warning' | 'error'
  title?: string
  children?: ReactNode
  className?: string
}

const LOOK = {
  info: { color: 'brand', Icon: IconInfoCircle },
  success: { color: 'var(--color-success)', Icon: IconCircleCheck },
  warning: { color: 'var(--color-warning)', Icon: IconAlertTriangle },
  error: { color: 'var(--color-danger)', Icon: IconAlertCircle },
}

export function Alert({ variant = 'info', title, children, className }: AlertProps) {
  const { color, Icon } = LOOK[variant]
  return (
    <MantineAlert
      variant="light"
      color={color}
      title={title}
      icon={<Icon size={18} stroke={1.6} />}
      className={className}
      role={variant === 'error' ? 'alert' : 'status'}
    >
      {children}
    </MantineAlert>
  )
}
