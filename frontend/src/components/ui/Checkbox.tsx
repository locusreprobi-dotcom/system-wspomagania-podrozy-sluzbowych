import { Checkbox as MantineCheckbox } from '@mantine/core'
import type { InputHTMLAttributes, ReactNode } from 'react'

interface CheckboxProps extends Omit<InputHTMLAttributes<HTMLInputElement>, 'type' | 'size'> {
  label: ReactNode
  hint?: ReactNode
}

export function Checkbox({ label, hint, ...inputProps }: CheckboxProps) {
  return <MantineCheckbox label={label} description={hint} {...inputProps} />
}
