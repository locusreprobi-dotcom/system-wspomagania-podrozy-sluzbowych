import { SegmentedControl, Switch } from '@mantine/core'
import { useEffect, useMemo, useRef, useState } from 'react'
import { ApiError } from '../../api/client'
import {
  Alert,
  Button,
  Card,
  DescriptionList,
  SelectField,
  TextAreaField,
  TextField,
} from '../../components/ui'
import { fieldErrors } from '../../lib/fieldErrors'
import { errorMessage, useAsync } from '../../lib/useAsync'
import { delegationsApi } from './api'
import { CompactExpenses, DaysEditor, DistanceLegs, ExpenseEditor, LocalTransportDays, NightsEditor, TicketsEditor } from './Editors'
import { invoiceCovers, legsTotal, nightRows, routeLegs, withBudgets } from './expenseStages'
import {
  formatMoney,
  formatPeriod,
  isStayPart,
  needsBorder,
  nightCount,
  nightsLabel,
  requestPartsOptions,
  todayInputDate,
  toInputDateTime,
  tripParts,
  tripPeriod,
} from './format'
import { StagesEditor } from './StagesEditor'
import { ResultView, RouteEnds, StagesView } from './Summaries'
import type {
  ExpenseItem,
  LocalTransportMode,
  LodgingMode,
  SettlementDay,
  TransportMode,
  VehicleType,
  SettlementFormData,
  SettlementFormResponse,
  SettlementPreview,
} from './types'
import styles from './delegations.module.css'

const FALLBACK_CURRENCIES = ['PLN', 'EUR', 'USD', 'GBP', 'CHF', 'CZK']

interface SettlementFormProps {
  data: SettlementFormResponse
  onSaved: (response: SettlementFormResponse, submitted: boolean) => void
  onCancel: () => void
}

function withoutEmpty(items: ExpenseItem[]): ExpenseItem[] {
  return items.filter((item) => item.amount !== '' || item.description.trim() !== '')
}

export function SettlementForm({ data, onSaved, onCancel }: SettlementFormProps) {
  const { request, settlement } = data
  const [borderBack, setBorderBack] = useState(() => data.form.border_back ?? '')
  const [form, setForm] = useState<SettlementFormData>(() =>
    data.form.stages && data.form.stages.length > 0
      ? {
          ...data.form,
          stages: data.form.stages.map((stage, index, all) =>
            request.trip_type === 'foreign' && needsBorder(all, index)
              ? stage
              : { ...stage, border_in: null },
          ),
        }
      : {
          ...data.form,
          stages: [{ city: request.destination_city, start: data.form.start, end: data.form.end, budget_id: null }],
        },
  )
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [routeOpen, setRouteOpen] = useState(false)
  const routeErrors = Object.keys(errors).some((key) => key.startsWith('stages') || key === 'start' || key === 'end')
  const [formError, setFormError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [busy, setBusy] = useState<'save' | 'submit' | null>(null)
  const [preview, setPreview] = useState<SettlementPreview | null>(null)
  const [previewError, setPreviewError] = useState<string | null>(null)

  const currencyList = useAsync(() => delegationsApi.currencies(), [])
  const reference = useAsync(() => delegationsApi.reference(), [])
  const currencies = useMemo(() => {
    const codes = currencyList.data?.map((currency) => currency.code) ?? FALLBACK_CURRENCIES
    return codes.includes(request.currency) ? codes : [request.currency, ...codes]
  }, [currencyList.data, request.currency])

  const set = <K extends keyof SettlementFormData>(field: K, value: SettlementFormData[K]) =>
    setForm((previous) => ({ ...previous, [field]: value }))

  const isForeign = request.trip_type === 'foreign'
  const stages = form.stages ?? []
  const { start: startIso, end: endIso } = tripPeriod(stages)
  const start = startIso ? toInputDateTime(startIso) : ''
  const lastAbroad = isForeign && !!stages[stages.length - 1]?.country_name
  const borderBackIso = lastAbroad ? borderBack || null : null
  const countryOf = (stage: (typeof stages)[number]) => {
    if (!stage.country_name) return null
    const declared = request.stages.find((item) => item.country_name === stage.country_name)
    const current = reference.data?.countries.find((item) => item.country_name === stage.country_name)
    if (declared) return { country_name: declared.country_name!, currency: declared.currency || 'PLN', daily_allowance: declared.daily_allowance ?? '0', lodging_limit: declared.lodging_limit ?? '0' }
    if (current) return { country_name: current.country_name, currency: current.currency, daily_allowance: current.daily_allowance, lodging_limit: current.lodging_limit }
    return null
  }
  const stagesKey = JSON.stringify(stages)
  const parts = useMemo(
    () =>
      tripParts(isForeign, startIso, endIso, {
        ...requestPartsOptions(request, stages, borderBackIso),
        countryOf,
      }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [isForeign, stagesKey, borderBackIso, reference.data],
  )
  const borderOutIso = isForeign ? (parts.find((part) => part.foreign)?.start ?? null) : null
  const partsKey = parts.map((part) => `${part.key}:${part.days}`).join(',')
  const days = parts.reduce((sum, part) => sum + part.days, 0)
  const mainDays = parts.filter(isStayPart).reduce((sum, part) => sum + part.days, 0)
  const hasHomePart = parts.some((part) => !isStayPart(part))
  const distanceLegs = routeLegs(
    [request.departure_city, ...stages.map((stage) => stage.city), request.return_city || request.departure_city],
    form.distance_legs ?? [],
  ).map((leg, index) => {
    const arrival = index < stages.length ? stages[index].start : endIso
    return { ...leg, date: leg.date || (arrival ? toInputDateTime(arrival).slice(0, 10) : '') }
  })
  const countryNames = [
    ...new Set([
      ...(reference.data?.countries ?? []).map((country) => country.country_name),
      ...request.stages.map((stage) => stage.country_name).filter((name): name is string => !!name),
    ]),
  ]
  const nights = nightCount(startIso, endIso)
  const noNight = !!startIso && !!endIso && nights === 0
  const lodgingProvided = !['invoice', 'flat'].includes(form.lodging_mode ?? request.lodging_mode)
  const lodgingMode: LodgingMode = noNight ? 'none' : lodgingProvided ? 'provided' : 'invoice'
  const nightList = useMemo(() => nightRows(parts, startIso, endIso), [parts, startIso, endIso])
  const invoicedStays = new Set(
    !lodgingProvided
      ? nightList
          .filter((night) => night.stay !== null && form.lodging.some((item) => invoiceCovers(item, night.date)))
          .map((night) => night.stay)
      : [],
  )
  const flatDays = (form.lodging_flat_days ?? []).map((flag, index) => flag && !invoicedStays.has(index))
  const flatNights = flatDays.filter(Boolean).length
  const invoicedNights = form.lodging
    .filter((item) => item.amount !== '' || item.description.trim() !== '')
    .reduce((sum, item) => sum + (item.nights ?? 1), 0)
  useEffect(() => {
    if (!noNight) return
    setForm((previous) =>
      (previous.lodging_mode ?? request.lodging_mode) === 'none'
        ? previous
        : { ...previous, lodging_mode: 'none', lodging_flat_nights: 0 },
    )
  }, [noNight, request.lodging_mode])

  const previousParts = useRef(parts)
  useEffect(() => {
    const before = previousParts.current
    previousParts.current = parts
    if (parts.length === 0) return
    setForm((previous) => {
      const offsets = new Map<string, number>()
      let offset = 0
      for (const part of before) {
        offsets.set(part.key, offset)
        offset += part.days
      }
      const known = offset === previous.days.length
      const next: SettlementDay[] = []
      for (const part of parts) {
        const isMain = isStayPart(part)
        const size = before.find((item) => item.key === part.key)?.days ?? 0
        for (let position = 0; position < part.days; position += 1) {
          const kept = known && position < size ? previous.days[(offsets.get(part.key) ?? 0) + position] : undefined
          next.push(kept ?? (isMain ? { ...request.meals } : { breakfast: false, lunch: false, dinner: false }))
        }
      }
      const flatDays = Array.from(
        { length: mainDays },
        (_, index) => previous.lodging_flat_days?.[index] ?? index < previous.lodging_flat_nights,
      )
      return {
        ...previous,
        days: next,
        lodging_flat_days: flatDays,
        lodging_flat_nights: flatDays.filter(Boolean).length,
        local_transport_days: Array.from(
          { length: mainDays },
          (_, index) => previous.local_transport_days?.[index] ?? true,
        ),
      }
    })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [partsKey, request.meals])

  const payload = useMemo<SettlementFormData>(
    () => ({
      ...form,
      start: startIso,
      end: endIso,
      border_out: borderOutIso,
      border_back: borderBackIso,
      tickets: withoutEmpty(form.tickets),
      local_transport: withBudgets(withoutEmpty(form.local_transport), stages),
      other: withBudgets(withoutEmpty(form.other), stages),
      lodging_mode: lodgingMode,
      lodging: lodgingMode === 'invoice' ? withBudgets(withoutEmpty(form.lodging), stages, false) : [],
      lodging_flat_days: lodgingMode === 'invoice' ? flatDays : flatDays.map(() => false),
      lodging_flat_nights: lodgingMode === 'invoice' ? flatNights : 0,
      distance_legs: distanceLegs,
    }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [form, startIso, endIso, borderOutIso, borderBackIso],
  )
  const payloadKey = JSON.stringify(payload)

  useEffect(() => {
    if (!days || payload.days.length !== days) {
      setPreview(null)
      return
    }
    let cancelled = false
    const timer = window.setTimeout(() => {
      delegationsApi
        .previewSettlement(request.id, payload)
        .then((result) => {
          if (cancelled) return
          setPreview(result)
          setPreviewError(null)
        })
        .catch((error: unknown) => {
          if (cancelled) return
          setPreview(null)
          setPreviewError(
            Object.values(fieldErrors(error))[0] ?? (error instanceof ApiError && error.status === 400 ? null : errorMessage(error)),
          )
        })
    }, 600)
    return () => {
      cancelled = true
      window.clearTimeout(timer)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [payloadKey, request.id])

  async function save(submit: boolean) {
    setBusy(submit ? 'submit' : 'save')
    setErrors({})
    setFormError(null)
    setNotice(null)
    try {
      const response = submit
        ? await delegationsApi.submitSettlement(request.id, payload)
        : await delegationsApi.saveSettlement(request.id, payload)
      if (!submit) {
        setNotice(
          response.calculation_error
            ? `Zapisano wersję roboczą. Nie udało się jej przeliczyć: ${response.calculation_error}`
            : 'Zapisano wersję roboczą.',
        )
      }
      onSaved(response, submit)
    } catch (error) {
      const fields = fieldErrors(error)
      setErrors(fields)
      setFormError(Object.values(fields)[0] ?? errorMessage(error))
    } finally {
      setBusy(null)
    }
  }

  const defaultCurrency = request.trip_type === 'foreign' ? request.currency : 'PLN'
  const today = todayInputDate()
  const startDate = start.slice(0, 10)
  const defaultDate = startDate && startDate <= today ? startDate : today
  const expenseDefaults = { currencies, defaultCurrency, defaultDate }
  const tripDates = {
    minDate: startDate || undefined,
    maxDate: endIso ? toInputDateTime(endIso).slice(0, 10) : undefined,
  }
  const listErrors = (field: string, items?: ExpenseItem[]): Record<number, string> => {
    const sent = items
      ? items.flatMap((item, index) => (item.amount !== '' || item.description.trim() !== '' ? [index] : []))
      : null
    const result: Record<number, string> = {}
    for (const [key, message] of Object.entries(errors)) {
      if (!key.startsWith(`${field}[`) || !key.endsWith(']')) continue
      const position = Number(key.slice(field.length + 1, -1))
      if (!Number.isInteger(position)) continue
      const row = sent ? sent[position] : position
      if (row !== undefined) result[row] = message.replace(/^(Pozycja|Odcinek) \d+: /, '')
    }
    return result
  }
  const transportMode = form.transport_mode ?? request.transport_mode
  const localMode = form.local_transport_mode ?? request.local_transport_mode
  const vehicleType: VehicleType = form.vehicle_type || request.vehicle_type || 'car_large'
  const isPrivateCar = transportMode === 'private_car'
  const usesVehicle = transportMode !== 'public'
  const showTransfers = isForeign && !usesVehicle
  const settings = reference.data?.settings
  const kmRate =
    vehicleType === request.vehicle_type && Number(request.km_rate) > 0
      ? Number(request.km_rate)
      : settings
        ? Number(settings[`km_rate_${vehicleType}`])
        : null
  const activeBudgets = reference.data?.budgets ?? []
  const budgetOptions = [
    ...activeBudgets,
    ...request.stages
      .map((stage) => stage.budget)
      .filter((budget, index, all) => all.findIndex((item) => item.id === budget.id) === index)
      .filter((budget) => !activeBudgets.some((item) => item.id === budget.id)),
  ]

  const budgetNames = Object.fromEntries(budgetOptions.map((budget) => [budget.id, budget.name]))

  const summaryStages = stages.flatMap((stage) => {
    const budget = budgetOptions.find((item) => item.id === stage.budget_id)
    return budget ? [{ ...stage, budget_id: budget.id, budget }] : []
  })
  return (
    <form
      className={styles.stack}
      noValidate
      onSubmit={(event) => {
        event.preventDefault()
        void save(true)
      }}
    >
      {settlement?.status === 'rejected' && settlement.review_comment && (
        <Alert variant="error" title="Rozliczenie zwrócone do poprawy">
          {settlement.review_comment}
        </Alert>
      )}

      <Card
        title={
          <span className={styles.titleRow}>
            Przebieg podróży
            {!routeErrors && (
              <Button variant="ghost" size="sm" onClick={() => setRouteOpen((open) => !open)}>
                {routeOpen ? 'Zwiń' : 'Zmień'}
              </Button>
            )}
          </span>
        }
      >
        {!routeOpen && !routeErrors ? (
          <>
            <DescriptionList
              items={[
                { label: 'Cel podróży', value: request.purpose },
                { label: 'Rodzaj podróży', value: isForeign ? 'Zagraniczna' : 'Krajowa' },
                !!startIso && !!endIso && { label: 'Termin', value: formatPeriod(startIso, endIso) },
              ]}
            />
            {summaryStages.length > 0 && <StagesView stages={summaryStages} />}
            <RouteEnds request={request} />
          </>
        ) : (
        <>
        <StagesEditor
          stages={stages}
          onChange={(next) => {
            setErrors((previous) =>
              Object.fromEntries(
                Object.entries(previous).filter(
                  ([key]) => !key.startsWith('stages') && !['start', 'end', 'border_back'].includes(key),
                ),
              ),
            )
            setForm((previous) => ({ ...previous, stages: next }))
          }}
          budgets={budgetOptions}
          isForeign={isForeign}
          countries={countryNames}
          borderBack={borderBack}
          onBorderBackChange={setBorderBack}
          departureCity={request.departure_city}
          returnCity={request.return_city}
          errors={{ ...errors, planned_start: errors.start, planned_end: errors.end }}
        />
        {startIso && endIso && days > 0 && (
          <p className={styles.tripSummary}>
            <span>
              Cała podróż: <strong>{formatPeriod(startIso, endIso)}</strong>
            </span>
            <span>Liczba rozpoczętych dób: {days}</span>
          </p>
        )}
        {isForeign && startIso && endIso && parts.length === 0 && (
          <p className={styles.hint}>
            Uzupełnij chwile przekroczenia granicy - muszą następować po sobie między wyjazdem a powrotem.
          </p>
        )}
        </>
        )}
      </Card>

      {days > 0 && form.days.length === days && (
        <Card
          title="Doby i posiłki"
        >
          <DaysEditor days={form.days} onChange={(value) => set('days', value)} parts={parts} />
        </Card>
      )}

      <Card title="Przejazdy">
        <div className={styles.transportLayout}>
          <div className={styles.transportSide}>
            <SelectField
              label="Środek transportu"
              value={transportMode}
              onChange={(event) => {
                const mode = event.target.value as TransportMode
                setForm((previous) => ({
                  ...previous,
                  transport_mode: mode,
                  vehicle_type: mode === 'private_car' ? previous.vehicle_type || request.vehicle_type || 'car_large' : '',
                }))
              }}
              error={errors.transport_mode}
            hint={transportMode === 'company_car' ? 'Bez zwrotu kosztów przejazdu' : undefined}
            >
              <option value="public">Transport publiczny (pociąg, autobus, samolot)</option>
              <option value="company_car">Samochód służbowy</option>
              <option value="private_car">Pojazd prywatny (kilometrówka)</option>
            </SelectField>
            {isPrivateCar && (
              <>
              <SelectField
                label="Rodzaj pojazdu"
                value={vehicleType}
                onChange={(event) => set('vehicle_type', event.target.value as VehicleType)}
                error={errors.vehicle_type}
                hint={kmRate !== null ? `Stawka ${kmRate.toLocaleString('pl-PL')} PLN / km` : undefined}
              >
                <option value="car_small">Samochód osobowy do 900 cm³</option>
                <option value="car_large">Samochód osobowy powyżej 900 cm³</option>
                <option value="motorcycle">Motocykl</option>
                <option value="moped">Motorower</option>
              </SelectField>
              <TextField
                label="Numer rejestracyjny"
                maxLength={15}
                value={form.vehicle_registration ?? ''}
                onChange={(event) => set('vehicle_registration', event.target.value.toUpperCase())}
                error={errors.vehicle_registration}
              />
              </>
            )}
          </div>
          <div className={styles.transportMain}>
            {transportMode === 'public' && (
              <TicketsEditor
                itemErrors={listErrors('tickets', form.tickets)}
                {...tripDates}
                items={form.tickets}
                onChange={(items) => set('tickets', items)}
                legs={distanceLegs}
                currencies={currencies}
                defaultCurrency={defaultCurrency}
                defaultDate={defaultDate}
                error={errors.tickets}
              />
            )}
            {isPrivateCar && (
              <DistanceLegs
                label="Faktyczny przebieg"
                withDate
                itemErrors={listErrors('distance_legs')}
                {...tripDates}
                legs={distanceLegs}
                onChange={(legs) =>
                  setForm((previous) => ({
                    ...previous,
                    distance_legs: legs,
                    distance_km: String(legsTotal(legs)),
                  }))
                }
                error={errors.distance_km ?? errors.distance_legs}
              />
            )}
            {isPrivateCar && (
              <div className={styles.transportAlert}>
                {request.private_vehicle_approved ? (
                  <Alert variant="success">Masz zgodę na użycie pojazdu prywatnego</Alert>
                ) : (
                  <Alert variant="warning">
                    Wymagana zgoda na użycie pojazdu prywatnego.
                  </Alert>
                )}
              </div>
            )}
          </div>
        </div>
      </Card>

      {showTransfers && (
        <Card
          title="Dojazdy z i do dworca lub lotniska"
          description="Ryczałt: 50% diety za każdy przejazd w jedną stronę za granicą."
        >
          <div className={styles.grid}>
            <TextField
              label="Liczba przejazdów"
              type="number"
              min="0"
              max="20"
              step="1"
              value={String(form.terminal_transfers)}
              onChange={(event) => set('terminal_transfers', Number(event.target.value) || 0)}
              error={errors.terminal_transfers}
            />
          </div>
        </Card>
      )}

      <Card title="Dojazdy środkami komunikacji miejskiej">
        <Switch
          checked={localMode === 'none'}
          onChange={(event) =>
            set(
              'local_transport_mode',
              event.currentTarget.checked
                ? 'none'
                : request.local_transport_mode !== 'none'
                  ? request.local_transport_mode
                  : 'documented',
            )
          }
          label="Brak dojazdów komunikacją miejską"
        />
        {localMode !== 'none' && (
          <>
            <SegmentedControl
              className={styles.typeSwitch}
              value={localMode}
              onChange={(value) => set('local_transport_mode', value as LocalTransportMode)}
              data={[
                { value: 'documented', label: isForeign ? 'Według biletów (w Polsce)' : 'Według biletów' },
                { value: 'flat', label: isForeign ? 'Ryczałt (za granicą)' : 'Ryczałt' },
              ]}
            />
            {errors.local_transport_mode && <p className={styles.fieldError}>{errors.local_transport_mode}</p>}
          </>
        )}
        {localMode === 'documented' && (
          <>
            {!request.local_transport_documents_approved && (
              <Alert variant="warning">
                Wymagana zgoda na zwrot kosztów na podstawie dokumentów.
              </Alert>
            )}
            {isForeign && !hasHomePart && (
              <p className={styles.hint}>Bilety można rozliczyć tylko za dojazdy w Polsce.</p>
            )}
            <ExpenseEditor
              bare
              title="Bilety"
              itemErrors={listErrors('local_transport', form.local_transport)}
              {...tripDates}
              descriptionPlaceholder={isForeign ? 'np. taksówka na lotnisko' : 'np. bilet dobowy'}
              stages={stages}
              budgetNames={budgetNames}
              items={form.local_transport}
              onChange={(items) => set('local_transport', items)}
              {...expenseDefaults}
            />
          </>
        )}
        {localMode === 'flat' && (
          <>
            <p className={styles.hint}>
              Odznacz doby, w których nie korzystałeś z komunikacji miejscowej.
            </p>
            <LocalTransportDays
              parts={parts}
              flags={Array.from({ length: mainDays }, (_, index) => form.local_transport_days?.[index] ?? true)}
              onChange={(flags) => set('local_transport_days', flags)}
            />
          </>
        )}
      </Card>

      {!noNight && (
        <Card title="Noclegi">
          <Switch
            checked={lodgingProvided}
            onChange={(event) => set('lodging_mode', event.currentTarget.checked ? 'provided' : 'invoice')}
            label="Nocleg zapewniony bezpłatnie przez pracodawcę lub klienta"
          />
          {!lodgingProvided && (
            <>
              {invoicedNights + flatNights > nights && (
                <Alert variant="warning">
                  W rachunkach i ryczałcie wykazano łącznie {nightsLabel(invoicedNights + flatNights)}, a podróż
                  obejmuje {nightsLabel(nights)}. Każdą noc rozlicz tylko raz.
                </Alert>
              )}
              {errors.lodging && <Alert variant="error">{errors.lodging}</Alert>}
            </>
          )}
              {lodgingMode === 'invoice' && (
        <ExpenseEditor
          title="Rachunki za nocleg"
          itemErrors={listErrors('lodging', form.lodging)}
          {...tripDates}
          description={
            request.lodging_over_limit_approved
              ? 'Rachunki za hotel. Masz zgodę na zwrot kosztów ponad limit.'
              : `Podaj, za które noce jest rachunek (od zameldowania do wymeldowania). Zwrot do limitu ${formatMoney(
                  request.lodging_limit ?? Number(request.daily_allowance) * 20,
                  request.currency,
                )} za nocleg${
                  hasHomePart && request.domestic_allowance !== null
                    ? ` za granicą i ${formatMoney(Number(request.domestic_allowance) * 20)} w Polsce`
                    : ''
                }; więcej - za zgodą administratora.`
          }
          withNights
          withPlace={hasHomePart}
          parts={parts}
          stages={stages}
          budgetNames={budgetNames}
          items={form.lodging}
          onChange={(items) => set('lodging', items)}
          {...expenseDefaults}
        />
      )}
            {lodgingMode === 'invoice' && nightList.length > 0 && (
        <Card title="Noce" description="Noce z rachunku wynikają z dat rachunków. Za noce bez rachunku zaznacz ryczałt.">
          <NightsEditor
            parts={parts}
            startIso={startIso}
            endIso={endIso}
            invoices={withoutEmpty(form.lodging)}
            allowFlat
            flags={Array.from({ length: mainDays }, (_, index) => !!form.lodging_flat_days?.[index])}
            onChange={(flags) =>
              setForm((previous) => ({
                ...previous,
                lodging_flat_days: flags,
                lodging_flat_nights: flags.filter(Boolean).length,
              }))
            }
          />
        </Card>
      )}
        </Card>
      )}
      <Card title="Inne wydatki">
        <CompactExpenses
          withPlace={hasHomePart}
          stages={stages}
          budgetNames={budgetNames}
          items={form.other}
          onChange={(items) => set('other', items)}
          {...expenseDefaults}
        />
      </Card>

      <Card title="Uwagi (opcjonalne)">
        <TextAreaField
          value={form.notes}
          onChange={(event) => set('notes', event.target.value)}
          error={errors.notes}
          rows={2}
        />
      </Card>

      <Card title="Podgląd należności">
        {preview ? (
          <ResultView result={preview.result} />
        ) : (
          <p className={styles.hint}>
            {previewError ?? 'Uzupełnij daty oraz kwoty i daty wydatków, aby zobaczyć wyliczenie.'}
          </p>
        )}
      </Card>

      {notice && <Alert variant="success">{notice}</Alert>}
      {formError && <Alert variant="error">{formError}</Alert>}

      <div className={styles.actions}>
        <Button variant="ghost" onClick={onCancel} disabled={busy !== null}>
          Wróć
        </Button>
        <Button variant="secondary" onClick={() => void save(false)} loading={busy === 'save'} disabled={busy !== null}>
          Zapisz wersję roboczą
        </Button>
        <Button type="submit" loading={busy === 'submit'} disabled={busy !== null}>
          Złóż rozliczenie
        </Button>
      </div>
    </form>
  )
}
