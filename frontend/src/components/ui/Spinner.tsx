import { Loader } from '@mantine/core'

interface SpinnerProps {
  size?: 'sm' | 'md' | 'lg'
  label?: string
  className?: string
}

const SIZES = { sm: 'xs', md: 'sm', lg: 'md' } as const

export function Spinner({ size = 'md', label = 'Ładowanie…', className }: SpinnerProps) {
  return <Loader size={SIZES[size]} className={className} role="status" aria-label={label} />
}
