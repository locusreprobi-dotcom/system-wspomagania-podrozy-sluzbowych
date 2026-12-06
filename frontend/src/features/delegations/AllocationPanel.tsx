import { useState } from 'react'
import { Alert, Button, Card, SelectField, Table, tableStyles } from '../../components/ui'
import IconTrash from '@tabler/icons-react/icons/IconTrash'
import { errorMessage, useAsync } from '../../lib/useAsync'
import { delegationsApi } from './api'
import { budgetLabel, formatDate, formatMoney } from './format'
import type { Allocation, AllocationItem, Budget, TravelRequest } from './types'
import styles from './delegations.module.css'

const CATEGORY_LABELS: Array<{ key: 'D' | 'P' | 'K' | 'N' | 'W'; label: string }> = [
  { key: 'D', label: 'Dieta' },
  { key: 'P', label: 'Przejazdy' },
  { key: 'K', label: 'Dojazdy środkami komunikacji miejskiej' },
  { key: 'N', label: 'Noclegi' },
  { key: 'W', label: 'Inne wydatki' },
]

export function AllocationSummary({ allocation }: { allocation: Allocation }) {
  return (
    <Table className={styles.fixedTable}>
      <colgroup>
        <col style={{ width: '22%' }} />
        {CATEGORY_LABELS.map(({ key }) => (
          <col key={key} style={{ width: '13%' }} />
        ))}
        <col style={{ width: '13%' }} />
      </colgroup>
      <thead>
        <tr>
          <th>Budżet</th>
          {CATEGORY_LABELS.map(({ key, label }) => (
            <th key={key} className={tableStyles.numeric}>
              {label}
            </th>
          ))}
          <th className={tableStyles.numeric}>Suma</th>
        </tr>
      </thead>
      <tbody>
        {allocation.budgets.map(({ budget, amounts }) => (
          <tr key={budget.id}>
            <td>
              <span className={tableStyles.strong}>{budget.name}</span>
            </td>
            {CATEGORY_LABELS.map(({ key }) => (
              <td key={key} className={tableStyles.numeric}>
                {formatMoney(amounts[key])}
              </td>
            ))}
            <td className={`${tableStyles.numeric} ${tableStyles.strong}`}>{formatMoney(amounts.C)}</td>
          </tr>
        ))}
        {allocation.budgets.length > 1 && (
          <tr>
            <td className={tableStyles.strong}>Suma</td>
            {CATEGORY_LABELS.map(({ key }) => (
              <td key={key} className={tableStyles.numeric}>
                {formatMoney(allocation.totals[key])}
              </td>
            ))}
            <td className={`${tableStyles.numeric} ${tableStyles.strong}`}>{formatMoney(allocation.totals.C)}</td>
          </tr>
        )}
      </tbody>
    </Table>
  )
}

type Shares = Record<string, Record<number, string>>

function initialShares(items: AllocationItem[]): Shares {
  return Object.fromEntries(
    items.map((item) => [item.key, Object.fromEntries(item.parts.map((part) => [part.budget_id, part.percent]))]),
  )
}

const manualKeys = (items: AllocationItem[]) =>
  new Set(items.filter((item) => item.source === 'manual').map((item) => item.key))

const SOURCE_BADGES: Record<Exclude<AllocationItem['source'], 'manual'>, { variant: 'success' | 'neutral'; label: string }> = {
  declared: { variant: 'success', label: 'Wskazane przez pracownika' },
  date: { variant: 'success', label: 'Według daty wydatku' },
  equal: { variant: 'neutral', label: 'Po równo' },
  time: { variant: 'neutral', label: 'Według czasu' },
  route: { variant: 'neutral', label: 'Według dojazdu i powrotu' },
  nights: { variant: 'success', label: 'Według nocy' },
  days: { variant: 'neutral', label: 'Według dób' },
}

interface AllocationPanelProps {
  request: TravelRequest
  allocation: Allocation
  onSaved: (updated: TravelRequest) => void
}

export function AllocationPanel({ request, allocation, onSaved }: AllocationPanelProps) {
  const dictionary = useAsync(() => delegationsApi.allBudgets(), [])
  const [shares, setShares] = useState<Shares>(() => initialShares(allocation.items))
  const [changed, setChanged] = useState<Set<string>>(() => manualKeys(allocation.items))
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [saved, setSaved] = useState(false)
  const [toAdd, setToAdd] = useState('')
  const [shown, setShown] = useState(allocation)
  if (shown !== allocation) {
    setShown(allocation)
    const fresh = initialShares(allocation.items)
    const manual = manualKeys(allocation.items)
    setShares((previous) =>
      Object.fromEntries(
        Object.entries(fresh).map(([key, value]) => [
          key,
          changed.has(key) && !manual.has(key) && previous[key] ? previous[key] : value,
        ]),
      ),
    )
  }

  const stages = request.settlement?.stages ?? []
  const budgets = allocation.budgets.map((entry) => entry.budget)
  const extraBudgets = allocation.budgets.filter((entry) => entry.extra).map((entry) => entry.budget)
  const options: Budget[] = [
    ...(dictionary.data ?? []).filter((budget) => budget.is_active),
    ...budgets.filter((budget) => !(dictionary.data ?? []).some((item) => item.is_active && item.id === budget.id)),
  ]
  const addable = options.filter((budget) => !budgets.some((item) => item.id === budget.id))

  const sum = (key: string) => budgets.reduce((total, budget) => total + (Number(shares[key]?.[budget.id]) || 0), 0)
  const invalid = allocation.items.filter((item) => changed.has(item.key) && Math.abs(sum(item.key) - 100) > 0.001)

  function refresh(updated: TravelRequest) {
    const next = updated.settlement?.allocation
    if (next) {
      setShares(initialShares(next.items))
      setChanged(manualKeys(next.items))
    }
    onSaved(updated)
  }

  async function run(action: () => Promise<TravelRequest>, done = false) {
    setBusy(true)
    setError(null)
    setSaved(false)
    try {
      refresh(await action())
      setSaved(done)
    } catch (caught) {
      setError(errorMessage(caught))
    } finally {
      setBusy(false)
    }
  }

  const changeBudgets = (stageBudgetIds: number[], extraIds: number[]) =>
    run(() =>
      delegationsApi.saveAllocationBudgets(request.id, {
        stage_budget_ids: stageBudgetIds,
        extra_budget_ids: extraIds,
      }),
    )
  const stageIds = stages.map((stage) => stage.budget_id)
  const extraIds = extraBudgets.map((budget) => budget.id)

  function setShare(key: string, budgetId: number, value: string) {
    setSaved(false)
    setShares((previous) => ({ ...previous, [key]: { ...previous[key], [budgetId]: value } }))
    setChanged((previous) => new Set(previous).add(key))
  }

  const saveAssignments = (reset = false) =>
    run(
      () =>
        delegationsApi.saveAllocation(
          request.id,
          reset
            ? {}
            : Object.fromEntries(
                [...changed].map((key) => [
                  key,
                  budgets
                    .filter((budget) => Number(shares[key]?.[budget.id]) > 0)
                    .map((budget) => ({ budget_id: budget.id, percent: String(Number(shares[key][budget.id])) })),
                ]),
              ),
        ),
      true,
    )

  const ruleItems = allocation.items.filter((item) => item.group === 'rule')
  const expenseItems = allocation.items.filter((item) => item.group !== 'rule')
  const editable = budgets.length > 1 && allocation.items.length > 0

  const itemRow = (item: AllocationItem) => {
    const total = sum(item.key)
    const wrong = changed.has(item.key) && Math.abs(total - 100) > 0.001
    return (
      <tr key={item.key}>
        <td>
          <span className={tableStyles.strong}>{item.label}</span>
          <span className={styles.allocationMeta}>
            {[item.group === 'rule' ? null : item.description || null, item.expense_date ? formatDate(item.expense_date) : null]
              .filter(Boolean)
              .join(' · ')}
          </span>
        </td>
        <td className={tableStyles.numeric}>{formatMoney(item.amount_pln)}</td>
        {budgets.map((budget) => (
          <td key={budget.id} className={tableStyles.numeric}>
            <span className={styles.shareField}>
              <input
                className={styles.shareInput}
                type="number"
                min="0"
                max="100"
                step="1"
                aria-label={`${item.label}: udział budżetu ${budget.name} w procentach`}
                value={shares[item.key]?.[budget.id] ?? ''}
                placeholder="0"
                disabled={busy}
                onChange={(event) => setShare(item.key, budget.id, event.target.value)}
              />
              %
            </span>
          </td>
        ))}
        <td>
          {wrong ? (
            <span className={styles.shareWarning}>
              {total < 100
                ? `Brakuje ${Number((100 - total).toFixed(2))}%`
                : `O ${Number((total - 100).toFixed(2))}% za dużo`}
            </span>
          ) : (
            <span className={styles.hint}>
              {changed.has(item.key) || item.source === 'manual' ? 'Ręcznie' : SOURCE_BADGES[item.source].label}
            </span>
          )}
        </td>
      </tr>
    )
  }

  return (
    <Card title="Budżety">
      <div className={styles.allocationSectionFirst}>
        <p className={styles.subheading}>Budżety delegacji</p>
        <div className={styles.legGrid}>
          {stages.map((stage, index) => (
            <SelectField
              key={index}
              label={stages.length > 1 ? stage.city : 'Budżet delegacji'}
              value={String(stage.budget_id)}
              disabled={busy}
              onChange={(event) =>
                void changeBudgets(
                  stageIds.map((id, position) => (position === index ? Number(event.target.value) : id)),
                  extraIds,
                )
              }
            >
              {options.map((budget) => (
                <option key={budget.id} value={budget.id}>
                  {budgetLabel(budget)}
                </option>
              ))}
            </SelectField>
          ))}
          {extraBudgets.map((budget) => (
            <div key={budget.id}>
              <p className={styles.fieldLabel}>Budżet dodatkowy</p>
              <div className={styles.extraBudgetField}>
                <span>{budgetLabel(budget)}</span>
                <button
                  type="button"
                  className={styles.extraBudgetRemove}
                  aria-label={`Usuń budżet dodatkowy ${budget.name}`}
                  disabled={busy}
                  onClick={() => void changeBudgets(stageIds, extraIds.filter((id) => id !== budget.id))}
                >
                  <IconTrash stroke={1.8} size={14} />
                </button>
              </div>
            </div>
          ))}
          <SelectField
            label="Dodaj budżet"
            value={toAdd}
            disabled={busy || addable.length === 0}
            onChange={(event) => {
              const id = Number(event.target.value)
              setToAdd('')
              if (id) void changeBudgets(stageIds, [...extraIds, id])
            }}
          >
            <option value="">{addable.length === 0 ? 'Brak innych budżetów' : 'Wybierz budżet'}</option>
            {addable.map((budget) => (
              <option key={budget.id} value={budget.id}>
                {budgetLabel(budget)}
              </option>
            ))}
          </SelectField>
        </div>
      </div>

      {editable && (
        <div className={styles.allocationSection}>
          <p className={styles.subheading}>Przypisanie kosztów</p>
          <Table className={styles.fixedTable}>
            <colgroup>
              <col style={{ width: '28%' }} />
              <col style={{ width: '14%' }} />
              {budgets.map((budget) => (
                <col key={budget.id} style={{ width: `${40 / budgets.length}%` }} />
              ))}
              <col style={{ width: '18%' }} />
            </colgroup>
            <thead>
              <tr>
                <th>Pozycja</th>
                <th className={tableStyles.numeric}>Kwota</th>
                {budgets.map((budget) => (
                  <th key={budget.id} className={tableStyles.numeric}>
                    {budget.name}
                  </th>
                ))}
                <th>Podział</th>
              </tr>
            </thead>
            <tbody>
              {ruleItems.length > 0 && (
                <tr className={styles.partRow}>
                  <th colSpan={budgets.length + 3} scope="colgroup">
                    Należności bez rachunków
                  </th>
                </tr>
              )}
              {ruleItems.map(itemRow)}
              {expenseItems.length > 0 && (
                <tr className={styles.partRow}>
                  <th colSpan={budgets.length + 3} scope="colgroup">
                    Wydatki z rachunków i biletów
                  </th>
                </tr>
              )}
              {expenseItems.map(itemRow)}
            </tbody>
          </Table>
        </div>
      )}

      {dictionary.error && <Alert variant="error">{dictionary.error}</Alert>}
      {error && <Alert variant="error">{error}</Alert>}
      {saved && <Alert variant="success">Zapisano. Podział kosztów na budżety został przeliczony.</Alert>}
      {editable && (
        <div className={styles.actions}>
          <Button variant="ghost" disabled={busy} onClick={() => void saveAssignments(true)}>
            Przywróć podpowiedzi
          </Button>
          <Button loading={busy} disabled={busy || invalid.length > 0} onClick={() => void saveAssignments()}>
            Zapisz przypisania
          </Button>
        </div>
      )}

      <div className={styles.allocationSection}>
        <AllocationSummary allocation={allocation} />
      </div>
    </Card>
  )
}
