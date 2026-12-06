import { TextInput } from '@mantine/core'
import type { InputHTMLAttributes, ReactNode } from 'react'

export interface TextFieldProps extends Omit<InputHTMLAttributes<HTMLInputElement>, 'size'> {
  label?: string
  error?: string
  hint?: string
  endAdornment?: ReactNode
}

export function TextField({ label, error, hint, endAdornment, ...inputProps }: TextFieldProps) {
  return (
    <TextInput
      label={label}
      error={error}
      description={hint}
      inputWrapperOrder={['label', 'input', 'description', 'error']}
      rightSection={endAdornment}
      {...inputProps}
    />
  )
}
