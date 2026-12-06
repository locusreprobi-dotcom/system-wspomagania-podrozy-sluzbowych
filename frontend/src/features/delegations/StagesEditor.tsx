import { Input, Switch } from '@mantine/core'
import type { ReactNode } from 'react'
import { Button, Checkbox, SelectField, TextField } from '../../components/ui'
import IconPlus from '@tabler/icons-react/icons/IconPlus'
import IconTrash from '@tabler/icons-react/icons/IconTrash'
import { budgetLabel, formatDateTime, fromInputDateTime, needsBorder, nightCount, nightsLabel, toInputDateTime } from './format'
import type { Budget, Meals, StageInput } from './types'
import styles from './delegations.module.css'

interface StagesEditorProps {
  stages: StageInput[]
  onChange: (stages: StageInput[]) => void
  budgets: Budget[]
  isForeign: boolean
  countries?: string[]
  departureCity?: string
  returnCity?: string
  borderBack?: string
  onBorderBackChange?: (value: string) => void
  showLodging?: boolean
  shared?: ReactNode
  errors: Record<string, string>
}

const NO_MEALS: Meals = { breakfast: false, lunch: false, dinner: false }
const MEAL_FIELDS = [
  ['breakfast', 'Śniadania'],
  ['lunch', 'Obiady'],
  ['dinner', 'Kolacje'],
] as const

function lodgingProvided(stage: StageInput): boolean {
  return stage.lodging_mode !== 'invoice' && stage.lodging_mode !== 'flat'
}

type StageField = 'city' | 'country' | 'border' | 'end' | 'budget' | 'lodging' | 'cost' | 'row'

function stageErrorField(message: string): StageField {
  const text = message.toLowerCase()
  if (text.includes('budżet')) return 'budget'
  if (text.includes('miejscowość')) return 'city'
  if (text.includes('granic')) return 'border'
  if (text.includes('kraj')) return 'country'
  if (text.includes('koszt noclegu')) return 'cost'
  if (text.includes('nocleg') || text.includes('nocy')) return 'lodging'
  if (text.includes('termin') || text.includes('pobytu') || text.includes('etapy')) return 'end'
  return 'row'
}

const emptyStage: StageInput = { city: '', start: '', end: '', budget_id: null, lodging: false, meals: NO_MEALS }

function hasNight(stage: StageInput): boolean {
  return !!stage.start && !!stage.end && nightCount(stage.start, stage.end) > 0
}

export function StagesEditor({
  stages,
  onChange,
  budgets,
  isForeign,
  countries = [],
  borderBack = '',
  onBorderBackChange,
  departureCity = '',
  returnCity = '',
  showLodging = false,
  shared,
  errors,
}: StagesEditorProps) {
  const rows = stages.length > 0 ? stages : [emptyStage]
  const combined = rows.length > 1
  const last = rows.length - 1

  function commit(next: StageInput[]) {
    const synced = next.map((stage, index) => {
      if (!isForeign || !needsBorder(next, index)) return { ...stage, border_in: null }
      return stage
    })
    onChange(synced)
    const lastStage = synced[synced.length - 1]
    if (!(isForeign && lastStage.country_name) && borderBack) onBorderBackChange?.('')
  }

  function update(index: number, patch: Partial<StageInput>) {
    const patches = new Map<number, Partial<StageInput>>([[index, patch]])
    if ('end' in patch && index < last) patches.set(index + 1, { start: patch.end })
    commit(
      rows.map((stage, stageIndex) => {
        const own = patches.get(stageIndex)
        if (!own) return stage
        const next = { ...stage, ...own }
        if (showLodging && ('start' in own || 'end' in own)) {
          if (!hasNight(next)) next.lodging = false
          else if (!hasNight(stage)) next.lodging = true
        }
        return next
      }),
    )
  }

  function setCombined(on: boolean) {
    if (on) {
      const first = rows[0]
      commit([
        { ...first, end: '' },
        { ...emptyStage, start: '', end: first.end, country_name: first.country_name, budget_id: first.budget_id },
      ])
    } else {
      commit([{ ...rows[0], end: rows[last].end }])
      if (!rows[0].country_name) onBorderBackChange?.('')
    }
  }

  function addStage() {
    const previous = rows[last]
    commit([
      ...rows.slice(0, last),
      { ...previous, end: '' },
      {
        ...emptyStage,
        start: '',
        end: previous.end,
        country_name: previous.country_name,
        budget_id: previous.budget_id,
      },
    ])
  }

  function removeStage(index: number) {
    const rest = rows.filter((_, stageIndex) => stageIndex !== index)
    if (index === 0) rest[0] = { ...rest[0], start: rows[0].start }
    if (index === last) rest[rest.length - 1] = { ...rest[rest.length - 1], end: rows[last].end }
    if (index > 0 && index < last) rest[index] = { ...rest[index], start: rest[index - 1].end }
    commit(rest)
  }

  const placeName = (city: string, fallback: string) => city.trim() || fallback
  const departure = placeName(departureCity, 'miejscowość wyjazdu')
  const homecoming = placeName(returnCity || departureCity, 'miejscowość powrotu')

  const borderLabel = (index: number, country?: string) => {
    if (index === 0) return 'Granica: wyjazd z Polski'
    return country ? `Granica: wjazd do kraju ${country}` : 'Granica: wjazd do Polski'
  }

  const endLabel = (index: number) =>
    index === last ? `Powrót do: ${homecoming}` : `Wyjazd z: ${placeName(rows[index].city, 'tego miejsca')}`

  const endError = (index: number): string | undefined => {
    const { start, end } = rows[index]
    if (!start || !end || new Date(end).getTime() > new Date(start).getTime()) return undefined
    return index === last
      ? 'Powrót musi być późniejszy niż początek pobytu.'
      : 'Wyjazd musi być późniejszy niż początek pobytu w tym miejscu.'
  }

  return (
    <div className={styles.legs}>
      <div className={styles.legsHeader}>
        <Switch
          checked={combined}
          onChange={(event) => setCombined(event.currentTarget.checked)}
          label={isForeign ? 'Delegacja łączona' : 'Delegacja łączona'}
        />
      </div>
      <p className={styles.hint}>
        Podaj tylko miejsca, w których realizujesz cel podróży (np. siedziba klienta, miejsce spotkania lub szkolenia).
      </p>

      {rows.map((stage, index) => {
        const nightsHere = stage.start && stage.end ? nightCount(stage.start, stage.end) : 0
        const rowMessage = errors[`stages[${index}]`] ?? (!combined ? errors.stages : undefined)
        const message = rowMessage?.replace(/^Etap \d+: /, '')
        const fieldError = (field: StageField) =>
          message && stageErrorField(message) === field
            ? message.charAt(0).toUpperCase() + message.slice(1)
            : undefined
        const error = fieldError('row')
        return (
          <div key={index} className={styles.leg}>
            {combined && (
              <div className={styles.legNumber} aria-hidden>
                {index + 1}
              </div>
            )}
            <div className={styles.legBody}>
              <div className={styles.legGrid}>
                <TextField
                  label={combined ? `Miejsce pobytu ${index + 1}` : 'Miejscowość docelowa'}
                  value={stage.city}
                  onChange={(event) => update(index, { city: event.target.value })}
                  error={fieldError('city') ?? (!combined ? errors.destination_city : undefined)}
                />
                {isForeign && (
                  <SelectField
                    label="Kraj"
                    error={fieldError('country')}
                    value={stage.country_name ?? ''}
                    onChange={(event) => update(index, { country_name: event.target.value })}
                  >
                    <option value="">Polska</option>
                    {countries.map((name) => (
                      <option key={name} value={name}>
                        {name}
                      </option>
                    ))}
                  </SelectField>
                )}
                {index === 0 ? (
                  <TextField
                    label={`Wyjazd z: ${departure}`}
                    type="datetime-local"
                    value={stage.start ? toInputDateTime(stage.start) : ''}
                    onChange={(event) => update(0, { start: fromInputDateTime(event.target.value) })}
                    error={errors.planned_start}
                  />
                ) : (
                  <Input.Wrapper
                    label="Pobyt od"
                    inputWrapperOrder={['label', 'input', 'description', 'error']}
                  >
                    <div className={styles.inlineControl}>{stage.start ? formatDateTime(stage.start) : '-'}</div>
                  </Input.Wrapper>
                )}
                {isForeign && needsBorder(rows, index) && (
                  <TextField
                    label={borderLabel(index, stage.country_name)}
                    type="datetime-local"
                    min={stage.start ? toInputDateTime(stage.start) : undefined}
                    max={stage.end ? toInputDateTime(stage.end) : undefined}
                    value={stage.border_in ? toInputDateTime(stage.border_in) : ''}
                    onChange={(event) => update(index, { border_in: fromInputDateTime(event.target.value) || null })}
                    error={fieldError('border')}
                  />
                )}
                {isForeign && index === last && !!stage.country_name && (
                  <TextField
                    label="Granica: powrót do Polski"
                    type="datetime-local"
                    max={stage.end ? toInputDateTime(stage.end) : undefined}
                    value={borderBack ? toInputDateTime(borderBack) : ''}
                    onChange={(event) => onBorderBackChange?.(fromInputDateTime(event.target.value))}
                    error={errors.planned_border_back ?? errors.border_back}
                  />
                )}
                <TextField
                  label={endLabel(index)}
                  type="datetime-local"
                  min={stage.start ? toInputDateTime(stage.start) : undefined}
                  value={stage.end ? toInputDateTime(stage.end) : ''}
                  onChange={(event) => update(index, { end: fromInputDateTime(event.target.value) })}
                  error={endError(index) ?? fieldError('end') ?? (index === last ? errors.planned_end : undefined)}
                />

                <SelectField
                  label="Budżet"
                  error={fieldError('budget')}
                  value={stage.budget_id === null ? '' : String(stage.budget_id)}
                  onChange={(event) =>
                    update(index, { budget_id: event.target.value ? Number(event.target.value) : null })
                  }
                >
                  <option value="">Wybierz budżet</option>
                  {budgets.map((budget) => (
                    <option key={budget.id} value={budget.id}>
                      {budgetLabel(budget)}
                    </option>
                  ))}
                </SelectField>
                {showLodging && (
                  <Input.Wrapper
                    label="Nocleg"
                    error={fieldError('lodging')}
                    description={nightsHere === 0 ? 'Pobyt bez nocy' : nightsLabel(nightsHere)}
                    inputWrapperOrder={['label', 'input', 'description', 'error']}
                  >
                    <div className={styles.inlineControl}>
                      <Switch
                        checked={!!stage.lodging}
                        disabled={nightsHere === 0}
                        onChange={(event) =>
                          update(index, {
                            lodging: event.currentTarget.checked,
                            lodging_mode: stage.lodging_mode || 'provided',
                          })
                        }
                        label={stage.lodging ? 'Tak' : 'Nie'}
                      />
                    </div>
                  </Input.Wrapper>
                )}
                {showLodging && stage.lodging && (
                  <Input.Wrapper label="Zapewniony bezpłatnie" inputWrapperOrder={['label', 'input', 'description', 'error']}>
                    <div className={styles.inlineControl}>
                      <Switch
                        checked={lodgingProvided(stage)}
                        onChange={(event) =>
                          update(index, { lodging_mode: event.currentTarget.checked ? 'provided' : 'invoice' })
                        }
                        label={lodgingProvided(stage) ? 'Tak, przez pracodawcę lub klienta' : 'Nie'}
                      />
                    </div>
                  </Input.Wrapper>
                )}
                {showLodging && stage.lodging && !lodgingProvided(stage) && (
                  <TextField
                    label="Szacowany koszt noclegu (PLN)"
                    error={fieldError('cost')}
                    type="number"
                    min="0"
                    step="0.01"
                    inputMode="decimal"
                    value={stage.planned_lodging_cost ?? ''}
                    onChange={(event) => update(index, { planned_lodging_cost: event.target.value })}
                  />
                )}
                {showLodging && (
                  <Input.Wrapper
                    label="Zapewnione posiłki"
                    inputWrapperOrder={['label', 'input', 'description', 'error']}
                  >
                    <div className={styles.inlineControl}>
                      {MEAL_FIELDS.map(([key, label]) => (
                        <Checkbox
                          key={key}
                          label={label}
                          checked={!!stage.meals?.[key]}
                          onChange={(event) =>
                            update(index, { meals: { ...NO_MEALS, ...stage.meals, [key]: event.target.checked } })
                          }
                        />
                      ))}
                    </div>
                  </Input.Wrapper>
                )}
              </div>
              {error && <p className={styles.fieldError}>{error}</p>}
              {!combined && shared && <div className={styles.legShared}>{shared}</div>}
            </div>
            {combined && (
              <Button
                variant="ghost"
                className={styles.legRemove}
                icon={<IconTrash stroke={1.8} size={18} />}
                aria-label={`Usuń miejsce pobytu ${index + 1}`}
                onClick={() => removeStage(index)}
              />
            )}
          </div>
        )
      })}
      {combined && errors.stages && <p className={styles.fieldError}>{errors.stages}</p>}

      {combined && shared && (
        <div className={styles.leg}>
          <div className={styles.legBody}>
            <p className={styles.legSharedTitle}>Dla całej podróży</p>
            {shared}
          </div>
        </div>
      )}

      {combined && (
        <div className={styles.actionsStart}>
          <Button variant="secondary" size="sm" icon={<IconPlus stroke={1.8} size={16} />} onClick={addStage}>
            {isForeign ? 'Dodaj kolejne miejsce lub kraj' : 'Dodaj kolejne miejsce'}
          </Button>
        </div>
      )}
    </div>
  )
}
