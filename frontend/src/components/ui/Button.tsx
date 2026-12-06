import { Button as MantineButton } from '@mantine/core'
import type { ButtonHTMLAttributes, ReactNode } from 'react'

interface ButtonProps extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'color'> {
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger'
  size?: 'sm' | 'md' | 'lg'
  loading?: boolean
  fullWidth?: boolean
  icon?: ReactNode
}

const VARIANTS = {
  primary: { variant: 'filled', color: 'brand' },
  secondary: { variant: 'default', color: undefined },
  ghost: { variant: 'subtle', color: 'brand' },
  danger: { variant: 'filled', color: '#c4323f' },
} as const

const SIZES = { sm: 'xs', md: 'sm', lg: 'md' } as const

export function Button({
  variant = 'primary',
  size = 'md',
  loading = false,
  fullWidth = false,
  icon,
  type = 'button',
  children,
  ...rest
}: ButtonProps) {
  const look = VARIANTS[variant]
  return (
    <MantineButton
      type={type}
      variant={look.variant}
      color={look.color}
      size={SIZES[size]}
      loading={loading}
      fullWidth={fullWidth}
      leftSection={icon}
      {...rest}
    >
      {children}
    </MantineButton>
  )
}
