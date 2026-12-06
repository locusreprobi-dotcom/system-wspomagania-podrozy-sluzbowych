import { useState } from 'react'
import { PageHeader } from '../../components/layout'
import {
  Alert,
  Badge,
  Button,
  Card,
  Checkbox,
  EmptyState,
  LoadState,
  Modal,
  Table,
  tableStyles,
  TextField,
} from '../../components/ui'
import IconPlus from '@tabler/icons-react/icons/IconPlus'
import { delegationsApi } from '../../features/delegations/api'
import { formatMoney } from '../../features/delegations/format'
import type { CountryAllowance, SystemSettings } from '../../features/delegations/types'
import { fieldErrors } from '../../lib/fieldErrors'
import { errorMessage, useAsync } from '../../lib/useAsync'
import styles from './admin.module.css'

const KM_FIELDS: Array<{ field: keyof SystemSettings; label: string }> = [
  { field: 'km_rate_car_small', label: 'Samochód do 900 cm³ (PLN / km)' },
  { field: 'km_rate_car_large', label: 'Samochód powyżej 900 cm³ (PLN / km)' },
  { field: 'km_rate_motorcycle', label: 'Motocykl (PLN / km)' },
  { field: 'km_rate_moped', label: 'Motorower (PLN / km)' },
]

function DomesticRates() {
  const { data, error, loading } = useAsync(() => delegationsApi.reference(), [])
  return (
    <Card title="Stawki krajowe">
      <LoadState loading={loading && !data} error={error} />
      {data && <DomesticRatesForm initial={data.settings} />}
    </Card>
  )
}

function DomesticRatesForm({ initial }: { initial: SystemSettings }) {
  const [form, setForm] = useState<SystemSettings>(initial)
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [status, setStatus] = useState<{ variant: 'success' | 'error'; text: string } | null>(null)
  const [saving, setSaving] = useState(false)

  async function save() {
    setSaving(true)
    setErrors({})
    setStatus(null)
    try {
      setForm(await delegationsApi.saveSettings(form))
      setStatus({ variant: 'success', text: 'Zapisano stawki. Obowiązują dla nowych i edytowanych wniosków.' })
    } catch (caught) {
      const fields = fieldErrors(caught)
      setErrors(fields)
      setStatus({ variant: 'error', text: Object.values(fields)[0] ?? errorMessage(caught) })
    } finally {
      setSaving(false)
    }
  }

  const set = (field: keyof SystemSettings, value: string) =>
    setForm((previous) => ({ ...previous, [field]: value }))

  return (
        <form
          className={styles.stack}
          noValidate
          onSubmit={(event) => {
            event.preventDefault()
            void save()
          }}
        >
          <div className={styles.grid}>
            <TextField
              className={styles.wide}
              label="Nazwa pracodawcy"
              value={form.company_name}
              onChange={(event) => set('company_name', event.target.value)}
              error={errors.company_name}
            />
            <TextField
              label="Dieta krajowa (PLN / doba)"
              type="number"
              min="0"
              step="0.01"
              value={form.domestic_diet_rate}
              onChange={(event) => set('domestic_diet_rate', event.target.value)}
              error={errors.domestic_diet_rate}
            />
            {KM_FIELDS.map(({ field, label }) => (
              <TextField
                key={field}
                label={label}
                type="number"
                min="0"
                step="0.0001"
                value={form[field]}
                onChange={(event) => set(field, event.target.value)}
                error={errors[field]}
              />
            ))}
          </div>
          {status && <Alert variant={status.variant}>{status.text}</Alert>}
          <div className={styles.actions}>
            <Button type="submit" loading={saving}>
              Zapisz stawki
            </Button>
          </div>
        </form>
  )
}

type AllowanceForm = Omit<CountryAllowance, 'id'>

const EMPTY_ALLOWANCE: AllowanceForm = {
  country_name: '',
  currency: 'EUR',
  daily_allowance: '',
  lodging_limit: '',
  is_active: true,
}

interface AllowanceDialogProps {
  allowance: CountryAllowance | null
  onClose: () => void
  onSaved: () => void
}

function AllowanceDialog({ allowance, onClose, onSaved }: AllowanceDialogProps) {
  const [form, setForm] = useState<AllowanceForm>(allowance ?? EMPTY_ALLOWANCE)
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [busy, setBusy] = useState<'save' | 'delete' | null>(null)

  const set = <K extends keyof AllowanceForm>(field: K, value: AllowanceForm[K]) =>
    setForm((previous) => ({ ...previous, [field]: value }))

  const [confirmDelete, setConfirmDelete] = useState(false)

  async function run(action: 'save' | 'delete') {
    setBusy(action)
    setErrors({})
    setFormError(null)
    try {
      if (action === 'delete' && allowance) await delegationsApi.deleteAllowance(allowance.id)
      else if (allowance) await delegationsApi.updateAllowance(allowance.id, form)
      else await delegationsApi.createAllowance(form)
      onSaved()
    } catch (caught) {
      const fields = fieldErrors(caught)
      setErrors(fields)
      if (Object.keys(fields).length === 0) setFormError(errorMessage(caught))
      setBusy(null)
    }
  }

  return (
    <Modal
      title={allowance ? `Stawka: ${allowance.country_name}` : 'Nowa stawka zagraniczna'}
      onClose={onClose}
      footer={
        confirmDelete ? (
          <>
            <Button variant="ghost" onClick={() => setConfirmDelete(false)} disabled={busy !== null}>
              Wróć
            </Button>
            <Button variant="danger" loading={busy === 'delete'} onClick={() => void run('delete')}>
              Usuń stawkę
            </Button>
          </>
        ) : (
          <>
            {allowance && (
              <Button variant="ghost" disabled={busy !== null} onClick={() => setConfirmDelete(true)}>
                Usuń
              </Button>
            )}
            <Button variant="ghost" onClick={onClose} disabled={busy !== null}>
              Anuluj
            </Button>
            <Button loading={busy === 'save'} disabled={busy !== null} onClick={() => void run('save')}>
              Zapisz
            </Button>
          </>
        )
      }
    >
      {confirmDelete && (
        <Alert variant="warning" title="Usunąć stawkę?">
          Stawka dla kraju „{form.country_name}” zostanie usunięta. Tej operacji nie można cofnąć.
        </Alert>
      )}
      {formError && <Alert variant="error">{formError}</Alert>}
      <TextField
        label="Kraj"
        value={form.country_name}
        onChange={(event) => set('country_name', event.target.value)}
        error={errors.country_name}
      />
      <TextField
        label="Waluta (kod, np. EUR)"
        maxLength={3}
        value={form.currency}
        onChange={(event) => set('currency', event.target.value.toUpperCase())}
        error={errors.currency}
      />
      <TextField
        label="Dieta za dobę (w walucie kraju)"
        type="number"
        min="0"
        step="0.01"
        value={form.daily_allowance}
        onChange={(event) => set('daily_allowance', event.target.value)}
        error={errors.daily_allowance}
      />
      <TextField
        label="Limit noclegu za dobę (w walucie kraju)"
        type="number"
        min="0"
        step="0.01"
        value={form.lodging_limit}
        onChange={(event) => set('lodging_limit', event.target.value)}
        error={errors.lodging_limit}
      />
      <Checkbox
        label="Stawka aktywna"
        hint="Nieaktywnego kraju nie można wybrać w nowym wniosku."
        checked={form.is_active}
        onChange={(event) => set('is_active', event.target.checked)}
      />
    </Modal>
  )
}

function ForeignRates() {
  const { data, error, loading, reload } = useAsync(() => delegationsApi.allowances(), [])
  const [dialog, setDialog] = useState<{ allowance: CountryAllowance | null } | null>(null)

  return (
    <Card>
      <div className={styles.cardHeader}>
        <div>
          <h3 className={styles.cardTitle}>Stawki zagraniczne</h3>
        </div>
        <Button variant="secondary" size="sm" icon={<IconPlus stroke={1.8} size={16} />} onClick={() => setDialog({ allowance: null })}>
          Dodaj kraj
        </Button>
      </div>
      <LoadState loading={loading && !data} error={error} />
      {data &&
        (data.length > 0 ? (
          <Table>
            <thead>
              <tr>
                <th>Kraj</th>
                <th className={tableStyles.numeric}>Dieta / doba</th>
                <th className={tableStyles.numeric}>Limit noclegu</th>
                <th>Status</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {data.map((allowance) => (
                <tr key={allowance.id}>
                  <td className={tableStyles.strong}>{allowance.country_name}</td>
                  <td className={tableStyles.numeric}>{formatMoney(allowance.daily_allowance, allowance.currency)}</td>
                  <td className={tableStyles.numeric}>{formatMoney(allowance.lodging_limit, allowance.currency)}</td>
                  <td>
                    <Badge variant={allowance.is_active ? 'success' : 'neutral'}>
                      {allowance.is_active ? 'Aktywna' : 'Nieaktywna'}
                    </Badge>
                  </td>
                  <td className={tableStyles.actions}>
                    <Button variant="secondary" size="sm" onClick={() => setDialog({ allowance })}>
                      Edytuj
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </Table>
        ) : (
          <EmptyState>
            Brak stawek zagranicznych. Dodaj kraj, aby pracownicy mogli składać wnioski o delegacje zagraniczne.
          </EmptyState>
        ))}

      {dialog && (
        <AllowanceDialog
          allowance={dialog.allowance}
          onClose={() => setDialog(null)}
          onSaved={() => {
            setDialog(null)
            reload()
          }}
        />
      )}
    </Card>
  )
}

export function SettingsPage() {
  return (
    <>
      <PageHeader title="Ustawienia systemu" description="Stawki używane przy wnioskach i rozliczeniach delegacji." />
      <div className={styles.stack}>
        <DomesticRates />
        <ForeignRates />
      </div>
    </>
  )
}
