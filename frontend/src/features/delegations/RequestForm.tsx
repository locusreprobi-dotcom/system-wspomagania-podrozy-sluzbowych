import { useEffect, useMemo, useState } from 'react'
import { Input, SegmentedControl, Switch } from '@mantine/core'
import { Alert, Button, Card, SelectField, Spinner, TextAreaField, TextField } from '../../components/ui'
import IconPlus from '@tabler/icons-react/icons/IconPlus'
import IconTrash from '@tabler/icons-react/icons/IconTrash'
import { fieldErrors } from '../../lib/fieldErrors'
import { errorMessage, useAsync } from '../../lib/useAsync'
import { delegationsApi } from './api'
import {
  EMPTY_ESTIMATE,
  formatMoney,
  formatPeriod,
  needsBorder,
  stageCountry,
  tripParts,
  tripPeriod,
} from './format'
import { DistanceLegs } from './Editors'
import { legsTotal, routeLegs } from './expenseStages'
import { StagesEditor } from './StagesEditor'
import { EstimateView } from './Summaries'
import type {
  CountryAllowance,
  Estimate,
  LocalTransportMode,
  LodgingMode,
  Meals,
  DistanceLeg,
  PartCountry,
  PlannedItem,
  RequestPayload,
  StageInput,
  TransportMode,
  TravelRequest,
  TripType,
  VehicleType,
} from './types'
import styles from './delegations.module.css'

interface FormState {
  purpose: string
  departure_city: string
  return_city: string
  trip_type: TripType
  stages: StageInput[]
  planned_border_back: string
  transport_mode: TransportMode
  vehicle_type: VehicleType
  planned_distance_legs: DistanceLeg[]
  vehicle_registration: string
  lodging_mode: LodgingMode
  local_transport_mode: LocalTransportMode
  meals: Meals
  advance_amount: string
  planned_transport_cost: string
  planned_other_items: PlannedItem[]
  notes: string
}

const amount = (value: string | undefined | null) => (Number(value) > 0 ? String(Number(value)) : '')

function defaultStage(): StageInput {
  return { city: '', start: '', end: '', budget_id: null, lodging: false, meals: { breakfast: false, lunch: false, dinner: false } }
}

function notProvided(stage: StageInput): boolean {
  return stage.lodging_mode === 'invoice' || stage.lodging_mode === 'flat'
}

function initialState(request?: TravelRequest): FormState {
  if (!request) {
    return {
      purpose: '',
      departure_city: '',
      return_city: '',
      trip_type: 'domestic',
      stages: [defaultStage()],
      planned_border_back: '',
      transport_mode: 'public',
      vehicle_type: 'car_large',
      planned_distance_legs: [],
      vehicle_registration: '',
      lodging_mode: 'none',
      local_transport_mode: 'none',
      meals: { breakfast: false, lunch: false, dinner: false },
      advance_amount: '',
      planned_transport_cost: '',
      planned_other_items: [],
      notes: '',
    }
  }
  const stages: StageInput[] = request.stages.map((stage) => ({
    city: stage.city,
    start: stage.start,
    end: stage.end,
    budget_id: stage.budget_id,
    country_name: stage.country_name ?? '',
    border_in: stage.border_in ?? null,
    lodging: !!stage.lodging,
    lodging_mode: stage.lodging_mode || '',
    planned_lodging_cost: amount(stage.planned_lodging_cost),
    meals: stage.meals,
  }))
  return {
    purpose: request.purpose,
    departure_city: request.departure_city,
    return_city: request.return_city !== request.departure_city ? request.return_city : '',
    trip_type: request.trip_type,
    stages,
    planned_border_back: request.planned_border_back ?? '',
    transport_mode: request.transport_mode,
    vehicle_type: request.vehicle_type || 'car_large',
    vehicle_registration: request.vehicle_registration ?? '',
    planned_distance_legs: request.planned_distance_legs ?? [],
    lodging_mode: request.lodging_mode,
    local_transport_mode: request.local_transport_mode,
    meals: request.meals,
    advance_amount: amount(request.advance_amount),
    planned_transport_cost: amount(request.planned_transport_cost),
    planned_other_items: (request.planned_other_items ?? []).map((item) => ({
      description: item.description,
      amount: amount(item.amount),
    })),
    notes: request.notes,
  }
}

function routePlaces(departure: string, stages: StageInput[], returnCity: string): string[] {
  return [departure, ...stages.map((stage) => stage.city), returnCity || departure]
}

function toPayload(state: FormState): RequestPayload {
  const isForeign = state.trip_type === 'foreign'
  const { start, end } = tripPeriod(state.stages)
  const lastAbroad = isForeign && !!state.stages[state.stages.length - 1]?.country_name
  return {
    purpose: state.purpose,
    departure_city: state.departure_city,
    return_city: state.return_city || state.departure_city,
    destination_city: state.stages
      .map((stage) => stage.city.trim())
      .filter(Boolean)
      .join(', '),
    trip_type: state.trip_type,
    planned_start: start,
    planned_end: end,
    planned_border_back: lastAbroad ? state.planned_border_back || null : null,
    stages: state.stages.map((stage, index) => ({
      city: stage.city,
      start: stage.start,
      end: stage.end,
      budget_id: stage.budget_id,
      country_name: isForeign ? stage.country_name ?? '' : '',
      border_in:
        isForeign && needsBorder(state.stages, index) ? stage.border_in || null : null,
      lodging: !!stage.lodging,
      lodging_mode: stage.lodging ? (notProvided(stage) ? 'invoice' : 'provided') : '',
      planned_lodging_cost: stage.lodging && notProvided(stage) ? stage.planned_lodging_cost || '0' : '0',
      meals: stage.meals ?? { breakfast: false, lunch: false, dinner: false },
    })),
    transport_mode: state.transport_mode,
    vehicle_type: state.vehicle_type,
    vehicle_registration: state.vehicle_registration,
    planned_distance_legs: routeLegs(
      routePlaces(state.departure_city, state.stages, state.return_city),
      state.planned_distance_legs,
    ),
    planned_distance_km: String(
      legsTotal(routeLegs(routePlaces(state.departure_city, state.stages, state.return_city), state.planned_distance_legs)),
    ),
    lodging_mode: state.stages.some((stage) => stage.lodging) ? 'invoice' : 'none',
    local_transport_mode: state.local_transport_mode,
    meals: {
      breakfast: state.stages.some((stage) => stage.meals?.breakfast),
      lunch: state.stages.some((stage) => stage.meals?.lunch),
      dinner: state.stages.some((stage) => stage.meals?.dinner),
    },
    advance_amount: state.advance_amount || '0',
    planned_transport_cost: state.transport_mode === 'public' ? state.planned_transport_cost || '0' : '0',
    planned_lodging_cost: '0',
    planned_other_items: state.planned_other_items.filter((item) => item.description.trim() || item.amount),
    notes: state.notes,
  }
}

function toCountry(country: CountryAllowance): PartCountry {
  return {
    country_name: country.country_name,
    currency: country.currency,
    daily_allowance: country.daily_allowance,
    lodging_limit: country.lodging_limit,
  }
}

interface RequestFormProps {
  request?: TravelRequest
  onSaved: (request: TravelRequest) => void
  onCancel: () => void
}

export function RequestForm({ request, onSaved, onCancel }: RequestFormProps) {
  const reference = useAsync(() => delegationsApi.reference(), [])
  const [state, setState] = useState<FormState>(() => initialState(request))
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [busy, setBusy] = useState<'save' | 'submit' | null>(null)
  const [estimate, setEstimate] = useState<Estimate | null>(request?.estimate ?? null)
  const [estimateProblem, setEstimateProblem] = useState<string | null>(null)

  const [otherReturn, setOtherReturn] = useState(
    () => !!request?.return_city && request.return_city !== request.departure_city,
  )

  const setOtherItem = (index: number, patch: Partial<PlannedItem>) =>
    set(
      'planned_other_items',
      state.planned_other_items.map((item, itemIndex) => (itemIndex === index ? { ...item, ...patch } : item)),
    )

  const set = <K extends keyof FormState>(field: K, value: FormState[K]) => {
    setState((previous) => ({ ...previous, [field]: value }))
    const related =
      field === 'stages'
        ? (key: string) =>
            key.startsWith('stages') ||
            ['destination_city', 'planned_start', 'planned_end', 'planned_border_back', 'lodging'].includes(key)
        : (key: string) => key === field
    setErrors((previous) =>
      Object.keys(previous).some(related)
        ? Object.fromEntries(Object.entries(previous).filter(([key]) => !related(key)))
        : previous,
    )
  }

  const countries = reference.data?.countries
  const settings = reference.data?.settings
  const budgetOptions = useMemo(() => {
    const active = reference.data?.budgets ?? []
    const used = (request?.stages ?? []).map((stage) => stage.budget)
    return [...active, ...used.filter((budget) => !active.some((item) => item.id === budget.id))]
  }, [reference.data, request])
  const countryNames = useMemo(() => {
    const names = (countries ?? []).map((country) => country.country_name)
    for (const stage of request?.stages ?? []) {
      if (stage.country_name && !names.includes(stage.country_name)) names.push(stage.country_name)
    }
    return names
  }, [countries, request])

  const payload = useMemo(() => toPayload(state), [state])
  const payloadKey = JSON.stringify(payload)
  const isForeign = state.trip_type === 'foreign'
  const { start, end } = tripPeriod(state.stages)
  const countryOf = (stage: StageInput): PartCountry | null => {
    if (!stage.country_name) return null
    const current = countries?.find((country) => country.country_name === stage.country_name)
    return current ? toCountry(current) : stageCountry(request?.stages.find((item) => item.country_name === stage.country_name) ?? stage)
  }
  const parts = tripParts(isForeign, start, end, {
    stages: payload.stages,
    borderBack: payload.planned_border_back,
    countryOf,
  })
  const days = parts.reduce((sum, part) => sum + part.days, 0)
  const hasForeignPart = parts.some((part) => part.foreign && part.country?.country_name)
  const isPrivateCar = state.transport_mode === 'private_car'

  function changeTripType(type: TripType) {
    setState((previous) => ({
      ...previous,
      trip_type: type,
      stages: previous.stages.map((stage) =>
        type === 'domestic' ? { ...stage, country_name: '', border_in: null } : stage,
      ),
      planned_border_back: type === 'domestic' ? '' : previous.planned_border_back,
    }))
  }

  useEffect(() => {
    if (!days || (isForeign && !hasForeignPart)) {
      setEstimate(null)
      setEstimateProblem(null)
      return
    }
    let cancelled = false
    const timer = window.setTimeout(() => {
      delegationsApi
        .estimate({
          ...payload,
          purpose: payload.purpose || '-',
          departure_city: payload.departure_city || '-',
          destination_city: payload.destination_city || '-',
        })
        .then((data) => {
          if (cancelled) return
          setEstimate(data)
          setEstimateProblem(null)
        })
        .catch((error: unknown) => {
          if (cancelled) return
          setEstimate(null)
          setEstimateProblem(Object.values(fieldErrors(error))[0] ?? errorMessage(error))
        })
    }, 500)
    return () => {
      cancelled = true
      window.clearTimeout(timer)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [payloadKey])

  const advanceLimit = Number(estimate?.total) || 0
  const capAdvance = (value: string) => (Number(value) > advanceLimit ? String(advanceLimit) : value)
  const maxAdvance = estimate?.total != null ? Number(estimate.total) : null
  useEffect(() => {
    if (maxAdvance === null) return
    setState((previous) =>
      Number(previous.advance_amount) > maxAdvance ? { ...previous, advance_amount: String(maxAdvance) } : previous,
    )
  }, [maxAdvance])

  async function save(submit: boolean) {
    setBusy(submit ? 'submit' : 'save')
    setErrors({})
    setFormError(null)
    try {
      let saved = request ? await delegationsApi.update(request.id, payload) : await delegationsApi.create(payload)
      if (submit) saved = await delegationsApi.submit(saved.id)
      onSaved(saved)
    } catch (error) {
      const fields = fieldErrors(error)
      setErrors(fields)
      setFormError(Object.keys(fields).length > 0 ? 'Popraw zaznaczone pola i spróbuj ponownie.' : errorMessage(error))
      setBusy(null)
    }
  }

  if (reference.loading && !reference.data) {
    return (
      <div className={styles.loading}>
        <Spinner size="lg" />
      </div>
    )
  }
  if (reference.error) return <Alert variant="error">{reference.error}</Alert>

  const kmRate = settings ? Number(settings[`km_rate_${state.vehicle_type}`]) : 0

  const advanceError =
    estimate?.total != null && Number(state.advance_amount) > Number(estimate.total)
      ? `Zaliczka nie może być większa niż szacowany koszt podróży (${formatMoney(estimate.total)}).`
      : undefined

  return (
    <form
      className={styles.stack}
      noValidate
      onSubmit={(event) => {
        event.preventDefault()
        void save(true)
      }}
    >
      {request?.status === 'rejected' && request.review_comment && (
        <Alert variant="error" title="Wniosek został odrzucony">
          {request.review_comment}
        </Alert>
      )}

      <Card title="Podróż">
        <SegmentedControl
          className={styles.typeSwitch}
          value={state.trip_type}
          onChange={(value) => changeTripType(value as TripType)}
          data={[
            { value: 'domestic', label: 'Krajowa' },
            { value: 'foreign', label: 'Zagraniczna' },
          ]}
        />
        <div className={styles.grid}>
          <TextAreaField
            className={styles.wide}
            label="Cel podróży"
            value={state.purpose}
            onChange={(event) => set('purpose', event.target.value)}
            error={errors.purpose}
            rows={2}
          />
          <TextField
            label="Miejscowość wyjazdu"
            value={state.departure_city}
            onChange={(event) => set('departure_city', event.target.value)}
            error={errors.departure_city}
          />
          <Input.Wrapper
            label="Powrót"
            description={otherReturn ? undefined : `Do: ${state.departure_city || 'miejscowość wyjazdu'}`}
            inputWrapperOrder={['label', 'input', 'description', 'error']}
          >
            <div className={styles.inlineControl}>
              <Switch
                checked={otherReturn}
                onChange={(event) => {
                  const on = event.currentTarget.checked
                  setOtherReturn(on)
                  if (!on) set('return_city', '')
                }}
                label="Do innej miejscowości"
              />
            </div>
          </Input.Wrapper>
          {otherReturn && (
            <TextField
              label="Miejscowość powrotu"
              value={state.return_city}
              onChange={(event) => set('return_city', event.target.value)}
              error={errors.return_city}
            />
          )}
        </div>
        {isForeign && countries?.length === 0 && (
          <Alert variant="warning">
            Brak stawek diet zagranicznych. Skontaktuj się z administratorem systemu, aby je dodać.
          </Alert>
        )}
        <StagesEditor
          stages={state.stages}
          onChange={(stages) => set('stages', stages)}
          budgets={budgetOptions}
          isForeign={isForeign}
          countries={countryNames}
          borderBack={state.planned_border_back}
          onBorderBackChange={(value) => set('planned_border_back', value)}
          departureCity={state.departure_city}
          returnCity={state.return_city}
          showLodging
          errors={errors}
          shared={
            <div className={styles.legGrid}>
              <SelectField
                label="Środek transportu"
                value={state.transport_mode}
                onChange={(event) => set('transport_mode', event.target.value as TransportMode)}
              >
                <option value="public">Transport publiczny</option>
                <option value="company_car">Samochód służbowy</option>
                <option value="private_car">Pojazd prywatny (kilometrówka)</option>
              </SelectField>
              {isPrivateCar && (
                <>
                  <SelectField
                    label="Rodzaj pojazdu"
                    value={state.vehicle_type}
                    onChange={(event) => set('vehicle_type', event.target.value as VehicleType)}
                    hint={`Stawka ${kmRate.toLocaleString('pl-PL')} PLN / km`}
                  >
                    <option value="car_small">Samochód do 900 cm³</option>
                    <option value="car_large">Samochód powyżej 900 cm³</option>
                    <option value="motorcycle">Motocykl</option>
                    <option value="moped">Motorower</option>
                  </SelectField>
                  <TextField
                    label="Numer rejestracyjny"
                    maxLength={15}
                    value={state.vehicle_registration}
                    onChange={(event) => set('vehicle_registration', event.target.value.toUpperCase())}
                    error={errors.vehicle_registration}
                  />
                </>
              )}
              {state.transport_mode === 'public' && (
                <TextField
                  label="Szacowany koszt biletów (PLN)"
                  type="number"
                  min="0"
                  step="0.01"
                  inputMode="decimal"
                  value={state.planned_transport_cost}
                  onChange={(event) => set('planned_transport_cost', event.target.value)}
                  error={errors.planned_transport_cost}
                />
              )}
              <SelectField
                label="Dojazdy środkami komunikacji miejskiej"
                value={state.local_transport_mode}
                onChange={(event) => set('local_transport_mode', event.target.value as LocalTransportMode)}
                error={errors.local_transport_mode}
                hint={
                  state.local_transport_mode === 'documented'
                    ? 'Zwrot według biletów wymaga zgody administratora.'
                    : state.local_transport_mode === 'flat'
                      ? 'Doby z dojazdami wskażesz w rozliczeniu.'
                      : undefined
                }
              >
                <option value="none">Brak</option>
                <option value="flat">{isForeign ? 'Ryczałt (za granicą)' : 'Ryczałt'}</option>
                <option value="documented">{isForeign ? 'Według biletów (w Polsce)' : 'Według biletów'}</option>
              </SelectField>
              {isPrivateCar && (
                <DistanceLegs
                  className={styles.wide}
                  label="Planowany przebieg"
                  legs={routeLegs(
                    routePlaces(state.departure_city, state.stages, state.return_city),
                    state.planned_distance_legs,
                  )}
                  onChange={(legs) => set('planned_distance_legs', legs)}
                  error={errors.planned_distance_km}
                />
              )}
            </div>
          }
        />
        {start && end && days > 0 && (
          <p className={styles.tripSummary}>
            <span>
              Cała podróż: <strong>{formatPeriod(start, end)}</strong>
            </span>
          </p>
        )}
        {isForeign && start && end && parts.length === 0 && (
          <p className={styles.hint}>
            Uzupełnij chwile przekroczenia granicy - muszą następować po sobie między wyjazdem a powrotem.
          </p>
        )}
        {errors.lodging && <p className={styles.fieldError}>{errors.lodging}</p>}
      </Card>

      <Card
        title="Inne wydatki"
      >
        {state.planned_other_items.length > 0 && (
          <div className={`${styles.plannedRow} ${styles.ticketHead}`} aria-hidden>
            <span>Opis wydatku</span>
            <span>Szacowana kwota (PLN)</span>
            <span />
          </div>
        )}
        {state.planned_other_items.map((item, index) => (
          <div key={index} className={styles.plannedRow}>
            <TextField
              aria-label={`Wydatek ${index + 1}: opis`}
              maxLength={200}
              value={item.description}
              onChange={(event) => setOtherItem(index, { description: event.target.value })}
              error={errors[`planned_other_items[${index}]`]}
            />
            <TextField
              aria-label={`Wydatek ${index + 1}: szacowana kwota (PLN)`}
              type="number"
              min="0"
              step="0.01"
              inputMode="decimal"
              value={item.amount}
              onChange={(event) => setOtherItem(index, { amount: event.target.value })}
            />
            <Button
              variant="ghost"
              className={styles.expenseRemove}
              icon={<IconTrash stroke={1.8} size={18} />}
              aria-label={`Usuń wydatek ${index + 1}`}
              onClick={() =>
                set(
                  'planned_other_items',
                  state.planned_other_items.filter((_, itemIndex) => itemIndex !== index),
                )
              }
            />
          </div>
        ))}
        <div className={styles.actionsStart}>
          <Button
            variant="secondary"
            size="sm"
            icon={<IconPlus stroke={1.8} size={16} />}
            onClick={() => set('planned_other_items', [...state.planned_other_items, { description: '', amount: '' }])}
          >
            Dodaj wydatek
          </Button>
        </div>
      </Card>

      <Card title="Zaliczka (PLN)">
        <div className={styles.grid}>
          <TextField
            type="number"
            min="0"
            step="0.01"
            inputMode="decimal"
            placeholder="0"
            value={state.advance_amount}
            max={advanceLimit}
            disabled={advanceLimit <= 0}
            onChange={(event) => set('advance_amount', capAdvance(event.target.value))}
            error={advanceError ?? errors.advance_amount}
            className={styles.singleLineHint}
            hint={
              advanceLimit > 0
                ? `Zaliczka nie może być większa niż szacowany koszt podróży: ${formatMoney(advanceLimit)}`
                : undefined
            }
          />
        </div>
      </Card>

      <Card title="Uwagi (opcjonalne)">
        <TextAreaField
          value={state.notes}
          onChange={(event) => set('notes', event.target.value)}
          error={errors.notes}
          rows={2}
        />
      </Card>

      <Card title="Szacowany koszt podróży">
        {estimateProblem && (
          <Alert variant="info">Nie można jeszcze oszacować kosztów. {estimateProblem}</Alert>
        )}
        <EstimateView
          estimate={estimate ?? { ...EMPTY_ESTIMATE, advance: state.advance_amount || '0' }}
        />
      </Card>

      {formError && <Alert variant="error">{formError}</Alert>}

      <div className={styles.actions}>
        <Button variant="ghost" onClick={onCancel} disabled={busy !== null}>
          Anuluj
        </Button>
        <Button variant="secondary" onClick={() => void save(false)} loading={busy === 'save'} disabled={busy !== null}>
          Zapisz wersję roboczą
        </Button>
        <Button type="submit" loading={busy === 'submit'} disabled={busy !== null}>
          Złóż wniosek
        </Button>
      </div>
    </form>
  )
}
