import { Textarea } from '@mantine/core'
import type { TextareaHTMLAttributes } from 'react'

interface TextAreaFieldProps extends TextareaHTMLAttributes<HTMLTextAreaElement> {
  label?: string
  error?: string
  hint?: string
}

export function TextAreaField({ label, error, hint, rows = 3, ...areaProps }: TextAreaFieldProps) {
  return (
    <Textarea
      label={label}
      error={error}
      description={hint}
      inputWrapperOrder={['label', 'input', 'description', 'error']}
      autosize
      minRows={rows}
      {...areaProps}
    />
  )
}
