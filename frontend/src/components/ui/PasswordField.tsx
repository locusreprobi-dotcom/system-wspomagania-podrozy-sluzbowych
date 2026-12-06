import { PasswordInput } from '@mantine/core'
import type { TextFieldProps } from './TextField'

type PasswordFieldProps = Omit<TextFieldProps, 'type' | 'endAdornment'>

export function PasswordField({ label, error, hint, ...inputProps }: PasswordFieldProps) {
  return (
    <PasswordInput
      label={label}
      error={error}
      description={hint}
      inputWrapperOrder={['label', 'input', 'description', 'error']}
      {...inputProps}
    />
  )
}
