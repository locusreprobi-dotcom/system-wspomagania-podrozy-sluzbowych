import { useState } from 'react'
import { PageHeader } from '../../components/layout'
import {
  Alert,
  Badge,
  Button,
  EmptyState,
  LoadState,
  Modal,
  SelectField,
  Table,
  tableStyles,
  TextField,
} from '../../components/ui'
import IconPlus from '@tabler/icons-react/icons/IconPlus'
import { delegationsApi } from '../../features/delegations/api'
import type { Budget, BudgetKind, BudgetPayload } from '../../features/delegations/types'
import { fieldErrors } from '../../lib/fieldErrors'
import { errorMessage, useAsync } from '../../lib/useAsync'
import styles from './admin.module.css'

interface Notice {
  variant: 'success' | 'info'
  text: string
}

interface BudgetDialogProps {
  budget: Budget | null
  onClose: () => void
  onSaved: (notice: Notice) => void
}

function BudgetDialog({ budget, onClose, onSaved }: BudgetDialogProps) {
  const [form, setForm] = useState<BudgetPayload>({
    name: budget?.name ?? '',
    kind: budget?.kind ?? 'project',
    client_name: budget?.client_name ?? '',
    client_location: budget?.client_location ?? '',
    is_active: budget?.is_active ?? true,
  })
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [busy, setBusy] = useState<'save' | 'delete' | 'restore' | null>(null)

  const set = <K extends keyof BudgetPayload>(field: K, value: BudgetPayload[K]) =>
    setForm((previous) => ({ ...previous, [field]: value }))
  const isProject = form.kind === 'project'

  const [confirmDelete, setConfirmDelete] = useState(false)

  async function run(action: 'save' | 'delete' | 'restore') {
    setBusy(action)
    setErrors({})
    setFormError(null)
    try {
      if (action === 'delete' && budget) {
        const result = await delegationsApi.deleteBudget(budget.id)
        onSaved(
          result?.archived
            ? {
                variant: 'info',
                text: `Budżet „${budget.name}” jest używany w delegacjach, więc został zarchiwizowany - zniknął z listy wyboru, ale pozostaje w istniejących delegacjach.`,
              }
            : { variant: 'success', text: `Usunięto budżet „${budget.name}”.` },
        )
        return
      }
      const payload = action === 'restore' ? { ...form, is_active: true } : form
      if (budget) await delegationsApi.updateBudget(budget.id, payload)
      else await delegationsApi.createBudget(payload)
      onSaved({
        variant: 'success',
        text:
          action === 'restore'
            ? `Przywrócono budżet „${form.name}”.`
            : budget
              ? `Zapisano zmiany w budżecie „${form.name}”.`
              : `Dodano budżet „${form.name}”.`,
      })
    } catch (caught) {
      const fields = fieldErrors(caught)
      setErrors(fields)
      if (Object.keys(fields).length === 0) setFormError(errorMessage(caught))
      setBusy(null)
    }
  }

  return (
    <Modal
      title={budget ? `Budżet: ${budget.name}` : 'Nowy budżet'}
      onClose={onClose}
      footer={
        confirmDelete ? (
          <>
            <Button variant="ghost" onClick={() => setConfirmDelete(false)} disabled={busy !== null}>
              Wróć
            </Button>
            <Button variant="danger" loading={busy === 'delete'} onClick={() => void run('delete')}>
              Usuń budżet
            </Button>
          </>
        ) : (
          <>
          {budget && budget.is_active && (
            <Button variant="ghost" disabled={busy !== null} onClick={() => setConfirmDelete(true)}>
              Usuń
            </Button>
          )}
          {budget && !budget.is_active && (
            <Button
              variant="ghost"
              loading={busy === 'restore'}
              disabled={busy !== null}
              onClick={() => void run('restore')}
            >
              Przywróć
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
        <Alert variant="warning" title="Usunąć budżet?">
          Budżet „{budget?.name}” zostanie usunięty. Jeśli jest używany w delegacjach, zostanie tylko zarchiwizowany
          i pozostanie w ich historii.
        </Alert>
      )}
      {formError && <Alert variant="error">{formError}</Alert>}
      <TextField
        label="Nazwa budżetu"
        value={form.name}
        onChange={(event) => set('name', event.target.value)}
        error={errors.name}
      />
      <SelectField
        label="Rodzaj"
        value={form.kind}
        onChange={(event) => set('kind', event.target.value as BudgetKind)}
        error={errors.kind}
      >
        <option value="project">Projekt</option>
        <option value="own">Budżet własny</option>
      </SelectField>
      {isProject && (
        <>
          <TextField
            label="Klient"
            value={form.client_name}
            onChange={(event) => set('client_name', event.target.value)}
            error={errors.client_name}
          />
          <TextField
            label="Lokalizacja klienta"
            value={form.client_location}
            onChange={(event) => set('client_location', event.target.value)}
            error={errors.client_location}
          />
        </>
      )}
    </Modal>
  )
}

export function BudgetsPage() {
  const { data, error, loading, reload } = useAsync(() => delegationsApi.allBudgets(), [])
  const [dialog, setDialog] = useState<{ budget: Budget | null } | null>(null)
  const [notice, setNotice] = useState<Notice | null>(null)

  return (
    <>
      <PageHeader
        title="Budżety"
        description="Projekty dla klientów i budżety własne firmy, z których finansowane są delegacje."
        actions={
          <Button icon={<IconPlus stroke={1.8} size={16} />} onClick={() => setDialog({ budget: null })}>
            Dodaj budżet
          </Button>
        }
      />
      <div className={styles.stack}>
        {notice && <Alert variant={notice.variant}>{notice.text}</Alert>}
        <LoadState loading={loading && !data} error={error} />
        {data &&
          (data.length > 0 ? (
            <Table>
              <thead>
                <tr>
                  <th>Nazwa budżetu</th>
                  <th>Rodzaj</th>
                  <th>Klient</th>
                  <th>Lokalizacja klienta</th>
                  <th>Status</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {data.map((budget) => (
                  <tr key={budget.id}>
                    <td className={tableStyles.strong}>{budget.name}</td>
                    <td>{budget.kind_label}</td>
                    <td>{budget.client_name || '-'}</td>
                    <td>{budget.client_location || '-'}</td>
                    <td>
                      <Badge variant={budget.is_active ? 'success' : 'neutral'}>
                        {budget.is_active ? 'Aktywny' : 'Zarchiwizowany'}
                      </Badge>
                    </td>
                    <td className={tableStyles.actions}>
                      <Button variant="secondary" size="sm" onClick={() => setDialog({ budget })}>
                        Edytuj
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </Table>
          ) : (
            <EmptyState>
              Brak budżetów. Dodaj pierwszy, aby pracownicy mogli wskazać we wniosku, z czego finansowana jest
              delegacja.
            </EmptyState>
          ))}
      </div>

      {dialog && (
        <BudgetDialog
          budget={dialog.budget}
          onClose={() => setDialog(null)}
          onSaved={(message) => {
            setDialog(null)
            setNotice(message ?? null)
            reload()
          }}
        />
      )}
    </>
  )
}
