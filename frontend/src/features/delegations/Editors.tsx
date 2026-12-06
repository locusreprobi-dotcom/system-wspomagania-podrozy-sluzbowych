import { MultiSelect } from '@mantine/core'
import { Button, Card, Checkbox, SelectField, Table, TextField } from '../../components/ui'
import IconPlus from '@tabler/icons-react/icons/IconPlus'
import IconTrash from '@tabler/icons-react/icons/IconTrash'
import { Fragment } from 'react'
import type { CSSProperties } from 'react'
import {
  dayRows,
  expenseBudgets,
  invoiceCovers,
  legsTotal,
  lodgingPlace,
  nextDay,
  nightRows,
  nightsBetween,
  stageBudgets,
} from './expenseStages'
import type { DayRow } from './expenseStages'
import type { DistanceLeg, ExpenseItem, ExpensePlace, Meals, SettlementDay, StageInput, TripPart } from './types'
import styles from './delegations.module.css'

interface ExpenseEditorProps {
  title?: string
  description?: string
  items: ExpenseItem[]
  onChange: (items: ExpenseItem[]) => void
  currencies: string[]
  defaultCurrency: string
  defaultDate: string
  descriptionPlaceholder?: string
  withNights?: boolean
  withPlace?: boolean
  stages?: StageInput[]
  budgetNames?: Record<number, string>
  bare?: boolean
  parts?: TripPart[]
  itemErrors?: Record<number, string>
  minDate?: string
  maxDate?: string
}

export function ExpenseEditor({
  title,
  description,
  items,
  onChange,
  currencies,
  defaultCurrency,
  defaultDate,
  descriptionPlaceholder,
  withNights = false,
  withPlace = false,
  stages = [],
  budgetNames = {},
  bare = false,
  parts = [],
  itemErrors = {},
  minDate,
  maxDate,
}: ExpenseEditorProps) {
  const Wrapper = bare ? 'div' : Card
  const budgets = stageBudgets(stages)
  const withBudget = budgets.length > 1 && !withNights
  const showPlace = withPlace && stages.length <= 1
  const columns = [
    'minmax(160px, 2fr)',
    'minmax(110px, 1fr)',
    '110px',
    !withNights && '160px',
    withNights && '160px',
    withNights && '160px',
    showPlace && '140px',
    withBudget && '240px',
    'auto',
  ]
    .filter(Boolean)
    .join(' ')
  const rowStyle = { '--expense-columns': columns } as CSSProperties

  const update = (index: number, patch: Partial<ExpenseItem>) =>
    onChange(items.map((item, itemIndex) => (itemIndex === index ? { ...item, ...patch } : item)))
  const placeFromDates = (checkIn?: string, checkOut?: string): Partial<ExpenseItem> => {
    const place = showPlace && withNights ? lodgingPlace(parts, checkIn, checkOut) : undefined
    return place ? { place } : {}
  }
  const headers = [
    ...(withNights ? ['Nazwa hotelu'] : ['Opis']),
    'Kwota',
    'Waluta',
    ...(withNights ? ['Nocleg od', 'Nocleg do'] : ['Data wydatku']),
    ...(withBudget ? ['Budżet'] : []),
    ...(showPlace ? ['Gdzie'] : []),
    '',
  ]

  return (
    <Wrapper>
      <div className={styles.expenseHeader}>
        <div>
          {title && <h3 className={styles.expenseTitle}>{title}</h3>}
          {description && <p className={styles.hint}>{description}</p>}
        </div>
        <Button
          variant="secondary"
          size="sm"
          icon={<IconPlus stroke={1.8} size={16} />}
          onClick={() =>
            onChange([
              ...items,
              {
                description: '',
                amount: '',
                currency: defaultCurrency,
                expense_date: withNights ? nextDay(defaultDate) : defaultDate,
                ...(withNights ? { nights: 1, check_in: defaultDate, check_out: nextDay(defaultDate) } : {}),
                ...(showPlace ? { place: 'foreign' as ExpensePlace } : {}),
                ...(withNights ? placeFromDates(defaultDate, nextDay(defaultDate)) : {}),
              },
            ])
          }
        >
          Dodaj pozycję
        </Button>
      </div>

      <div className={styles.expenseGrid} style={rowStyle}>
        {items.length > 0 && (
          <div className={`${styles.expenseRow} ${styles.expenseHead}`} aria-hidden>
            {headers.map((header, index) => (
              <span key={index}>{header}</span>
            ))}
          </div>
        )}
        {items.map((item, index) => (
          <Fragment key={index}>
          <div className={styles.expenseRow}>
            {withNights ? (
              <TextField
                aria-label={`Rachunek ${index + 1}: nazwa hotelu`}
                maxLength={120}
                value={item.hotel ?? item.description}
                onChange={(event) => update(index, { hotel: event.target.value, description: event.target.value })}
              />
            ) : (
              <TextField
                aria-label={`Pozycja ${index + 1}: opis`}
                placeholder={descriptionPlaceholder}
                maxLength={200}
                value={item.description}
                onChange={(event) => update(index, { description: event.target.value })}
              />
            )}
            <TextField
              aria-label={`Pozycja ${index + 1}: kwota`}
              type="number"
              min="0"
              step="0.01"
              inputMode="decimal"
              required
              value={item.amount}
              onChange={(event) => update(index, { amount: event.target.value })}
            />
            <SelectField
              aria-label={`Pozycja ${index + 1}: waluta`}
              value={item.currency}
              onChange={(event) => update(index, { currency: event.target.value })}
            >
              {currencies.map((code) => (
                <option key={code} value={code}>
                  {code}
                </option>
              ))}
            </SelectField>
            {!withNights && (
              <TextField
                aria-label={`Pozycja ${index + 1}: data wydatku`}
                min={minDate}
                max={maxDate}
                type="date"
                required
                value={item.expense_date}
                onChange={(event) => update(index, { expense_date: event.target.value })}
              />
            )}
            {withNights && (
              <>
                <TextField
                  aria-label={`Pozycja ${index + 1}: nocleg od`}
                  min={minDate}
                  max={maxDate}
                  type="date"
                  required
                  value={item.check_in ?? ''}
                  onChange={(event) =>
                    update(index, {
                      check_in: event.target.value,
                      nights: nightsBetween(event.target.value, item.check_out) ?? item.nights,
                      ...placeFromDates(event.target.value, item.check_out),
                    })
                  }
                />
                <TextField
                  aria-label={`Pozycja ${index + 1}: nocleg do`}
                  type="date"
                  required
                  min={item.check_in ? nextDay(item.check_in) : undefined}
                  max={maxDate ? nextDay(maxDate) : undefined}
                  value={item.check_out ?? ''}
                  onChange={(event) =>
                    update(index, {
                      check_out: event.target.value,
                      ...(event.target.value ? { expense_date: event.target.value } : {}),
                      nights: nightsBetween(item.check_in, event.target.value) ?? item.nights,
                      ...placeFromDates(item.check_in, event.target.value),
                    })
                  }
                />
              </>
            )}
            {withBudget && (
              <BudgetPicker
                label={`Pozycja ${index + 1}: budżet`}
                budgets={budgets}
                names={budgetNames}
                chosen={expenseBudgets(stages, item)}
                onChange={(budget_ids) => update(index, { budget_ids })}
                description={expenseBudgets(stages, item).length > 1 ? 'Podział po równo' : undefined}
              />
            )}
            {showPlace && (
              <SelectField
                aria-label={`Pozycja ${index + 1}: gdzie`}
                value={item.place ?? 'foreign'}
                onChange={(event) => update(index, { place: event.target.value as ExpensePlace })}
              >
                <option value="foreign">Za granicą</option>
                <option value="domestic">W Polsce</option>
              </SelectField>
            )}
            <Button
              variant="ghost"
              className={styles.expenseRemove}
              icon={<IconTrash stroke={1.8} size={18} />}
              aria-label={title ? `Usuń pozycję ${index + 1}: ${title}` : `Usuń pozycję ${index + 1}`}
              onClick={() => onChange(items.filter((_, itemIndex) => itemIndex !== index))}
            />
          </div>
          {itemErrors[index] && <p className={`${styles.fieldError} ${styles.rowError}`}>{itemErrors[index]}</p>}
          </Fragment>
        ))}
      </div>
    </Wrapper>
  )
}

interface BudgetPickerProps {
  label: string
  budgets: number[]
  names: Record<number, string>
  chosen: number[]
  onChange: (budgetIds: number[]) => void
  description?: string
}

function BudgetPicker({ label, budgets, names, chosen, onChange, description }: BudgetPickerProps) {
  return (
    <MultiSelect
      aria-label={label}
      data={budgets.map((budget) => ({ value: String(budget), label: names[budget] ?? `Budżet ${budget}` }))}
      value={chosen.map(String)}
      onChange={(values) => onChange(budgets.filter((budget) => values.includes(String(budget))))}
      placeholder={chosen.length === 0 ? 'Wskaż budżet' : undefined}
      error={chosen.length === 0 ? 'Wskaż budżet' : undefined}
      description={description}
      inputWrapperOrder={['label', 'input', 'description', 'error']}
    />
  )
}

const MEALS: Array<{ key: keyof Meals; label: string }> = [
  { key: 'breakfast', label: 'Śniadanie' },
  { key: 'lunch', label: 'Obiad' },
  { key: 'dinner', label: 'Kolacja' },
]

const dayFormat = new Intl.DateTimeFormat('pl-PL', {
  day: '2-digit',
  month: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
})
const shortDate = new Intl.DateTimeFormat('pl-PL', { day: '2-digit', month: '2-digit' })

function dayLabel(row: DayRow): string {
  return `${dayFormat.format(row.start)} - ${dayFormat.format(row.end)}`
}

interface DaysEditorProps {
  days: SettlementDay[]
  onChange: (days: SettlementDay[]) => void
  parts: TripPart[]
  readOnly?: boolean
}

export function DaysEditor({ days, onChange, parts, readOnly = false }: DaysEditorProps) {
  const rows = dayRows(parts)
  const known = rows.length === days.length
  const withHospital = known && rows.some((row) => row.foreign)

  const toggleColumn = (key: keyof Meals) => {
    const allChecked = days.every((day) => day[key])
    onChange(days.map((day) => ({ ...day, [key]: !allChecked })))
  }

  const setDay = (index: number, change: Partial<SettlementDay>) =>
    onChange(days.map((other, otherIndex) => (otherIndex === index ? { ...other, ...change } : other)))

  return (
    <Table>
      <thead>
        <tr>
          <th>Doba</th>
          {MEALS.map(({ key, label }) => (
            <th key={key} className={styles.mealCell}>
              <button
                type="button"
                className={styles.mealToggle}
                title={`Zaznacz lub odznacz: ${label.toLowerCase()} we wszystkich dobach`}
                disabled={readOnly}
                onClick={() => toggleColumn(key)}
              >
                {label}
              </button>
            </th>
          ))}
          {withHospital && <th className={styles.mealCell}>Szpital</th>}
        </tr>
      </thead>
      <tbody>
        {days.map((day, index) => {
          const label = known ? dayLabel(rows[index]) : `Doba ${index + 1}`
          return (
            <tr key={index}>
              <td className={styles.nowrapCell}>{label}</td>
              {MEALS.map(({ key, label: meal }) => (
                <td key={key} className={styles.mealCell}>
                  <input
                    type="checkbox"
                    disabled={readOnly}
                    aria-label={`${meal}, ${label}`}
                    checked={day[key]}
                    onChange={(event) => setDay(index, { [key]: event.target.checked })}
                  />
                </td>
              ))}
              {withHospital && (
                <td className={styles.mealCell}>
                  {rows[index].foreign && (
                    <input
                      type="checkbox"
                      disabled={readOnly}
                      aria-label={`Pobyt w szpitalu, ${label}`}
                      checked={!!day.hospital}
                      onChange={(event) => setDay(index, { hospital: event.target.checked })}
                    />
                  )}
                </td>
              )}
            </tr>
          )
        })}
      </tbody>
    </Table>
  )
}

interface StayDaysProps {
  parts: TripPart[]
  flags: boolean[]
  onChange: (flags: boolean[]) => void
  readOnly?: boolean
}

export function LocalTransportDays({ parts, flags, onChange, readOnly = false }: StayDaysProps) {
  const rows = dayRows(parts)
  const stays = rows.filter((row) => row.stay !== null).length
  const current = Array.from({ length: stays }, (_, index) => flags[index] ?? true)
  const allChecked = current.every(Boolean)
  return (
    <Table>
      <thead>
        <tr>
          <th>Doba</th>
          <th className={styles.mealCell}>
            <button
              type="button"
              className={styles.mealToggle}
              title="Zaznacz lub odznacz ryczałt we wszystkich dobach"
              disabled={readOnly}
              onClick={() => onChange(current.map(() => !allChecked))}
            >
              Ryczałt
            </button>
          </th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row, index) => {
          const label = dayLabel(row)
          const stay = row.stay
          return (
            <tr key={index}>
              <td className={styles.nowrapCell}>{label}</td>
              <td className={styles.mealCell}>
                {stay !== null ? (
                  <input
                    type="checkbox"
                    disabled={readOnly}
                    aria-label={`Ryczałt na dojazdy, ${label}`}
                    checked={current[stay]}
                    onChange={(event) =>
                      onChange(current.map((flag, position) => (position === stay ? event.target.checked : flag)))
                    }
                  />
                ) : (
                  <span className={styles.hint} title="Ryczałt nie dotyczy przejazdu przez Polskę">
                    -
                  </span>
                )}
              </td>
            </tr>
          )
        })}
      </tbody>
    </Table>
  )
}

interface NightsEditorProps extends StayDaysProps {
  startIso: string
  endIso: string
  invoices: ExpenseItem[]
  allowFlat: boolean
}

export function NightsEditor({
  parts,
  startIso,
  endIso,
  invoices,
  flags,
  onChange,
  allowFlat,
  readOnly = false,
}: NightsEditorProps) {
  const nights = nightRows(parts, startIso, endIso)
  if (nights.length === 0) return null
  const setFlag = (stay: number, value: boolean) =>
    onChange(flags.map((flag, index) => (index === stay ? value : flag)))
  return (
    <Table>
      <thead>
        <tr>
          <th>Noc</th>
          <th className={styles.fillColumn}>Rozliczenie</th>
        </tr>
      </thead>
      <tbody>
        {nights.map((night) => {
          const invoice = invoices.find((item) => invoiceCovers(item, night.date))
          const label = `z ${shortDate.format(new Date(`${night.date}T12:00:00`))} na ${shortDate.format(
            new Date(`${nextDay(night.date)}T12:00:00`),
          )}`
          const stay = night.stay
          return (
            <tr key={night.date}>
              <td className={styles.nowrapCell}>{label}</td>
              <td className={styles.fillColumn}>
                {invoice ? (
                  <span>Rachunek{invoice.description ? ` - ${invoice.description}` : ''}</span>
                ) : allowFlat && stay !== null ? (
                  <Checkbox
                    disabled={readOnly}
                    label="Ryczałt"
                    checked={!!flags[stay]}
                    onChange={(event) => setFlag(stay, event.target.checked)}
                  />
                ) : (
                  <span className={styles.hint}>
                    {allowFlat ? 'Bez ryczałtu (przejazd w Polsce)' : 'Brak rachunku'}
                  </span>
                )}
              </td>
            </tr>
          )
        })}
      </tbody>
    </Table>
  )
}

interface DistanceLegsProps {
  label: string
  legs: DistanceLeg[]
  onChange: (legs: DistanceLeg[]) => void
  error?: string
  className?: string
  withDate?: boolean
  itemErrors?: Record<number, string>
  minDate?: string
  maxDate?: string
}

export function DistanceLegs({
  label,
  legs,
  onChange,
  error,
  className,
  withDate = false,
  itemErrors = {},
  minDate,
  maxDate,
}: DistanceLegsProps) {
  const total = legsTotal(legs)
  const updateLeg = (index: number, patch: Partial<DistanceLeg>) =>
    onChange(legs.map((other, otherIndex) => (otherIndex === index ? { ...other, ...patch } : other)))
  return (
    <div className={className}>
      <p className={styles.legsLabel}>{label}</p>
      <div className={styles.distanceLegs}>
        {legs.map((leg, index) => (
          <Fragment key={index}>
          <div className={`${styles.distanceLeg} ${withDate ? styles.distanceLegDated : ''}`}>
            <span>
              {leg.from || '…'} - {leg.to || '…'}
            </span>
            {withDate && (
              <TextField
                aria-label={`Data przejazdu: ${leg.from} - ${leg.to}`}
                type="date"
                min={minDate}
                max={maxDate}
                value={leg.date ?? ''}
                onChange={(event) => updateLeg(index, { date: event.target.value })}
              />
            )}
            <TextField
              aria-label={`Kilometry: ${leg.from} - ${leg.to}`}
              type="number"
              min="0"
              step="1"
              inputMode="decimal"
              placeholder="0"
              endAdornment="km"
              value={leg.km}
              onChange={(event) => updateLeg(index, { km: event.target.value })}
            />
          </div>
          {itemErrors[index] && <p className={styles.fieldError}>{itemErrors[index]}</p>}
          </Fragment>
        ))}
        <div className={styles.distanceTotal}>
          <span>Suma</span>
          <strong>{total.toLocaleString('pl-PL')} km</strong>
        </div>
      </div>
      {error && <p className={styles.fieldError}>{error}</p>}
    </div>
  )
}

interface TicketsEditorProps {
  items: ExpenseItem[]
  onChange: (items: ExpenseItem[]) => void
  currencies: string[]
  defaultCurrency: string
  defaultDate: string
  legs: Array<{ from: string; to: string }>
  error?: string
  itemErrors?: Record<number, string>
  minDate?: string
  maxDate?: string
}

export function TicketsEditor({
  items,
  onChange,
  currencies,
  defaultCurrency,
  defaultDate,
  legs,
  error,
  itemErrors = {},
  minDate,
  maxDate,
}: TicketsEditorProps) {
  const update = (index: number, patch: Partial<ExpenseItem>) =>
    onChange(items.map((item, itemIndex) => (itemIndex === index ? { ...item, ...patch } : item)))
  let legIndex = 0
  for (const item of items) {
    if (legIndex < legs.length && item.to?.trim() === legs[legIndex].to) legIndex += 1
  }
  const lastStop = items[items.length - 1]?.to?.trim()
  const nextLeg = { from: lastStop || legs[legIndex]?.from || '', to: legs[legIndex]?.to ?? '' }
  return (
    <div className={styles.tickets}>
      <p className={styles.fieldLabel}>Bilety na przejazd</p>
      {items.length > 0 && (
        <div className={`${styles.ticketRow} ${styles.ticketHead}`} aria-hidden>
          <span>Skąd</span>
          <span>Dokąd</span>
          <span>Kwota</span>
          <span>Waluta</span>
          <span>Data przejazdu</span>
          <span />
        </div>
      )}
      {items.map((item, index) => (
        <Fragment key={index}>
        <div className={styles.ticketRow}>
          <TextField
            aria-label={`Bilet ${index + 1}: skąd`}
            value={item.from ?? ''}
            onChange={(event) => update(index, { from: event.target.value })}
          />
          <TextField
            aria-label={`Bilet ${index + 1}: dokąd`}
            value={item.to ?? ''}
            onChange={(event) => update(index, { to: event.target.value })}
          />
          <TextField
            aria-label={`Bilet ${index + 1}: kwota`}
            type="number"
            min="0"
            step="0.01"
            inputMode="decimal"
            placeholder="0,00"
            value={item.amount}
            onChange={(event) => update(index, { amount: event.target.value })}
          />
          <SelectField
            aria-label={`Bilet ${index + 1}: waluta`}
            value={item.currency}
            onChange={(event) => update(index, { currency: event.target.value })}
          >
            {currencies.map((code) => (
              <option key={code} value={code}>
                {code}
              </option>
            ))}
          </SelectField>
          <TextField
            aria-label={`Bilet ${index + 1}: data`}
            type="date"
            min={minDate}
            max={maxDate}
            value={item.expense_date}
            onChange={(event) => update(index, { expense_date: event.target.value })}
          />
          <Button
            variant="ghost"
            icon={<IconTrash stroke={1.8} size={18} />}
            aria-label={`Usuń bilet ${index + 1}`}
            onClick={() => onChange(items.filter((_, itemIndex) => itemIndex !== index))}
          />
        </div>
        {itemErrors[index] && <p className={styles.fieldError}>{itemErrors[index]}</p>}
        </Fragment>
      ))}
      {error && <p className={styles.fieldError}>{error}</p>}
      <div className={styles.actionsStart}>
        <Button
          variant="secondary"
          icon={<IconPlus stroke={1.8} size={16} />}
          onClick={() =>
            onChange([
              ...items,
              {
                description: '',
                amount: '',
                currency: defaultCurrency,
                expense_date: defaultDate,
                from: nextLeg.from,
                to: nextLeg.to,
              },
            ])
          }
        >
          Dodaj bilet
        </Button>
      </div>
    </div>
  )
}

interface CompactExpensesProps {
  items: ExpenseItem[]
  onChange: (items: ExpenseItem[]) => void
  currencies: string[]
  defaultCurrency: string
  defaultDate: string
  withPlace?: boolean
  stages?: StageInput[]
  budgetNames?: Record<number, string>
  descriptionPlaceholder?: string
  addLabel?: string
}

export function CompactExpenses({
  items,
  onChange,
  currencies,
  defaultCurrency,
  defaultDate,
  withPlace = false,
  stages = [],
  budgetNames = {},
  descriptionPlaceholder,
  addLabel = 'Dodaj wydatek',
}: CompactExpensesProps) {
  const budgets = stageBudgets(stages)
  const withBudget = budgets.length > 1
  const showPlace = withPlace && stages.length <= 1
  const columns = [
    'minmax(0, 2fr)',
    '110px',
    '90px',
    '150px',
    withBudget && 'minmax(200px, 1fr)',
    showPlace && '130px',
    '36px',
  ]
    .filter(Boolean)
    .join(' ')
  const rowStyle = { gridTemplateColumns: columns } as CSSProperties
  const update = (index: number, patch: Partial<ExpenseItem>) =>
    onChange(items.map((item, itemIndex) => (itemIndex === index ? { ...item, ...patch } : item)))

  return (
    <div className={styles.tickets}>
      {items.length > 0 && (
        <div className={`${styles.compactRow} ${styles.ticketHead}`} style={rowStyle} aria-hidden>
          <span>Opis</span>
          <span>Kwota</span>
          <span>Waluta</span>
          <span>Data</span>
          {withBudget && <span>Budżet</span>}
          {showPlace && <span>Gdzie</span>}
          <span />
        </div>
      )}
      {items.map((item, index) => (
        <div key={index} className={styles.compactRow} style={rowStyle}>
          <TextField
            aria-label={`Wydatek ${index + 1}: Opis`}
            placeholder={descriptionPlaceholder}
            maxLength={200}
            value={item.description}
            onChange={(event) => update(index, { description: event.target.value })}
          />
          <TextField
            aria-label={`Wydatek ${index + 1}: kwota`}
            type="number"
            min="0"
            step="0.01"
            inputMode="decimal"
            placeholder="0,00"
            value={item.amount}
            onChange={(event) => update(index, { amount: event.target.value })}
          />
          <SelectField
            aria-label={`Wydatek ${index + 1}: waluta`}
            value={item.currency}
            onChange={(event) => update(index, { currency: event.target.value })}
          >
            {currencies.map((code) => (
              <option key={code} value={code}>
                {code}
              </option>
            ))}
          </SelectField>
          <TextField
            aria-label={`Wydatek ${index + 1}: data`}
            type="date"
            value={item.expense_date}
            onChange={(event) => update(index, { expense_date: event.target.value })}
          />
          {withBudget && (
            <BudgetPicker
              label={`Wydatek ${index + 1}: budżet`}
              budgets={budgets}
              names={budgetNames}
              chosen={expenseBudgets(stages, item)}
              onChange={(budget_ids) => update(index, { budget_ids })}
              description={expenseBudgets(stages, item).length > 1 ? 'Podział według czasu podróży' : undefined}
            />
          )}
          {showPlace && (
            <SelectField
              aria-label={`Wydatek ${index + 1}: gdzie`}
              value={item.place ?? 'foreign'}
              onChange={(event) => update(index, { place: event.target.value as ExpensePlace })}
            >
              <option value="foreign">Za granicą</option>
              <option value="domestic">W Polsce</option>
            </SelectField>
          )}
          <Button
            variant="ghost"
            icon={<IconTrash stroke={1.8} size={18} />}
            aria-label={`Usuń wydatek ${index + 1}`}
            onClick={() => onChange(items.filter((_, itemIndex) => itemIndex !== index))}
          />
        </div>
      ))}
      <div className={styles.actionsStart}>
        <Button
          variant="secondary"
          icon={<IconPlus stroke={1.8} size={16} />}
          onClick={() =>
            onChange([
              ...items,
              {
                description: '',
                amount: '',
                currency: defaultCurrency,
                expense_date: defaultDate,
                ...(showPlace ? { place: 'foreign' as ExpensePlace } : {}),
              },
            ])
          }
        >
          {addLabel}
        </Button>
      </div>
    </div>
  )
}
