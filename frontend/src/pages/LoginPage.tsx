import { useState } from 'react'
import { ApiError } from '../api/client'
import { useAuth } from '../auth/useAuth'
import { AuthLayout } from '../components/layout'
import { Alert, Button, PasswordField, TextField } from '../components/ui'
import styles from './LoginPage.module.css'

interface FieldErrors {
  username?: string
  password?: string
}

export function LoginPage() {
  const { login } = useAuth()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit() {
    const errors: FieldErrors = {}
    if (!username.trim()) errors.username = 'Podaj login.'
    if (!password) errors.password = 'Podaj hasło.'
    setFieldErrors(errors)
    if (errors.username || errors.password) return

    setFormError(null)
    setSubmitting(true)
    try {
      await login(username.trim(), password)
    } catch (error) {
      setFormError(
        error instanceof ApiError ? error.message : 'Nie udało się połączyć z serwerem.',
      )
      setSubmitting(false)
    }
  }

  return (
    <AuthLayout>
      <form
        className={styles.form}
        noValidate
        onSubmit={(event) => {
          event.preventDefault()
          void handleSubmit()
        }}
      >
        {formError && <Alert variant="error">{formError}</Alert>}

        <TextField
          label="Login"
          name="username"
          autoComplete="username"
          autoFocus
          value={username}
          onChange={(e) => setUsername(e.target.value)}
          error={fieldErrors.username}
        />
        <PasswordField
          label="Hasło"
          name="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          error={fieldErrors.password}
        />

        <Button type="submit" size="lg" fullWidth loading={submitting}>
          Zaloguj się
        </Button>
      </form>
    </AuthLayout>
  )
}
