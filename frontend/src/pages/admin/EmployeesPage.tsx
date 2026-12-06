import { useState } from 'react'
import { api } from '../../api/client'
import type { Role, User } from '../../auth/types'
import { ROLE_LABELS } from '../../auth/types'
import { useAuth } from '../../auth/useAuth'
import { PageHeader } from '../../components/layout'
import {
  Alert,
  Badge,
  Button,
  Checkbox,
  LoadState,
  Modal,
  PasswordField,
  SelectField,
  Table,
  tableStyles,
  TextField,
} from '../../components/ui'
import IconPlus from '@tabler/icons-react/icons/IconPlus'
import { fieldErrors } from '../../lib/fieldErrors'
import { errorMessage, useAsync } from '../../lib/useAsync'
import styles from './admin.module.css'

interface Account extends User {
  is_active: boolean
}

type Dialog = { kind: 'create' } | { kind: 'edit'; account: Account } | { kind: 'password'; account: Account }

interface AccountDialogProps {
  dialog: Dialog
  isSelf: boolean
  onClose: () => void
  onSaved: (message: string) => void
}

function AccountDialog({ dialog, isSelf, onClose, onSaved }: AccountDialogProps) {
  const account = dialog.kind === 'create' ? null : dialog.account
  const [firstName, setFirstName] = useState(account?.first_name ?? '')
  const [lastName, setLastName] = useState(account?.last_name ?? '')
  const [role, setRole] = useState<Role>(account?.role ?? 'employee')
  const [active, setActive] = useState(account?.is_active ?? true)
  const [password, setPassword] = useState('')
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  async function save() {
    setSaving(true)
    setErrors({})
    setFormError(null)
    const profile = { first_name: firstName, last_name: lastName }
    try {
      if (dialog.kind === 'create') {
        const created = await api.post<Account>('/admin/users/', { ...profile, role, password })
        onSaved(`Dodano pracownika ${created.full_name}. Login do systemu: ${created.username}`)
      } else if (dialog.kind === 'edit') {
        await api.patch(`/admin/users/${dialog.account.id}/`, { ...profile, is_active: active })
        onSaved(`Zapisano zmiany: ${firstName} ${lastName}.`)
      } else {
        await api.post(`/admin/users/${dialog.account.id}/password/`, { password })
        onSaved(`Zmieniono hasło: ${dialog.account.full_name}.`)
      }
    } catch (error) {
      const fields = fieldErrors(error)
      setErrors(fields)
      if (Object.keys(fields).length === 0) setFormError(errorMessage(error))
      setSaving(false)
    }
  }

  const title =
    dialog.kind === 'create'
      ? 'Nowy pracownik'
      : dialog.kind === 'edit'
        ? `Konto: ${dialog.account.full_name}`
        : `Nowe hasło: ${dialog.account.full_name}`

  return (
    <Modal
      title={title}
      onClose={onClose}
      footer={
        <>
          <Button variant="ghost" onClick={onClose} disabled={saving}>
            Anuluj
          </Button>
          <Button loading={saving} onClick={() => void save()}>
            {dialog.kind === 'create' ? 'Dodaj pracownika' : 'Zapisz'}
          </Button>
        </>
      }
    >
      {formError && <Alert variant="error">{formError}</Alert>}

      {dialog.kind !== 'password' && (
        <>
          <TextField
            label="Imię"
            value={firstName}
            onChange={(event) => setFirstName(event.target.value)}
            error={errors.first_name}
          />
          <TextField
            label="Nazwisko"
            value={lastName}
            onChange={(event) => setLastName(event.target.value)}
            error={errors.last_name}
          />
          <SelectField
            label="Poziom dostępu"
            value={role}
            onChange={(event) => setRole(event.target.value as Role)}
            disabled={dialog.kind === 'edit'}
            hint={dialog.kind === 'edit' ? 'Poziomu dostępu nie można zmienić po utworzeniu konta.' : undefined}
            error={errors.role}
          >
            <option value="employee">{ROLE_LABELS.employee}</option>
            <option value="admin">{ROLE_LABELS.admin}</option>
          </SelectField>
        </>
      )}

      {dialog.kind === 'edit' && (
        <Checkbox
          label="Konto aktywne"
          hint={isSelf ? 'Nie możesz zablokować własnego konta.' : 'Zablokowane konto nie może się zalogować.'}
          checked={active}
          disabled={isSelf}
          onChange={(event) => setActive(event.target.checked)}
        />
      )}

      {dialog.kind !== 'edit' && (
        <PasswordField
          label={dialog.kind === 'create' ? 'Hasło' : 'Nowe hasło'}
          autoComplete="new-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          error={errors.password}
          hint="Co najmniej 8 znaków, nie same cyfry."
        />
      )}
    </Modal>
  )
}

export function EmployeesPage() {
  const { user } = useAuth()
  const { data, error, loading, reload } = useAsync(() => api.get<Account[]>('/admin/users/'), [])
  const [dialog, setDialog] = useState<Dialog | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  return (
    <>
      <PageHeader
        title="Pracownicy"
        description="Konta użytkowników i ich poziomy dostępu."
        actions={
          <Button icon={<IconPlus stroke={1.8} size={16} />} onClick={() => setDialog({ kind: 'create' })}>
            Dodaj pracownika
          </Button>
        }
      />
      {notice && (
        <Alert variant="success" className={styles.notice}>
          {notice}
        </Alert>
      )}
      <LoadState loading={loading && !data} error={error} />
      {data && (
        <Table>
          <thead>
            <tr>
              <th>Imię i nazwisko</th>
              <th>Login</th>
              <th>Poziom dostępu</th>
              <th>Status</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {data.map((account) => (
              <tr key={account.id}>
                <td className={tableStyles.strong}>
                  {account.full_name}
                  {account.id === user?.id && <span className={tableStyles.muted}> (Ty)</span>}
                </td>
                <td>{account.username}</td>
                <td>
                  <Badge variant={account.role === 'admin' ? 'primary' : 'neutral'}>{account.role_label}</Badge>
                </td>
                <td>
                  <Badge variant={account.is_active ? 'success' : 'danger'}>
                    {account.is_active ? 'Aktywne' : 'Zablokowane'}
                  </Badge>
                </td>
                <td className={tableStyles.actions}>
                  <Button variant="ghost" size="sm" onClick={() => setDialog({ kind: 'password', account })}>
                    Zmień hasło
                  </Button>
                  <Button variant="secondary" size="sm" onClick={() => setDialog({ kind: 'edit', account })}>
                    Edytuj
                  </Button>
                </td>
              </tr>
            ))}
          </tbody>
        </Table>
      )}

      {dialog && (
        <AccountDialog
          dialog={dialog}
          isSelf={dialog.kind !== 'create' && dialog.account.id === user?.id}
          onClose={() => setDialog(null)}
          onSaved={(message) => {
            setDialog(null)
            setNotice(message)
            reload()
          }}
        />
      )}
    </>
  )
}
