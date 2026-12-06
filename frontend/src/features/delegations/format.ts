import type { Budget, Estimate, Meals, PartCountry, StageInput, TravelRequest, TripPart } from './types'

const moneyFormat = new Intl.NumberFormat('pl-PL', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const dateTimeFormat = new Intl.DateTimeFormat('pl-PL', {
  day: '2-digit',
  month: '2-digit',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
})
const dateFormat = new Intl.DateTimeFormat('pl-PL', { day: '2-digit', month: '2-digit', year: 'numeric' })

export function formatMoney(value: string | number | null | undefined, currency = 'PLN'): string {
  if (value === null || value === undefined || value === '') return '-'
  const amount = Number(value)
  return Number.isFinite(amount) ? `${moneyFormat.format(amount)} ${currency}` : '-'
}

export function formatDateTime(iso: string | null | undefined): string {
  return iso ? dateTimeFormat.format(new Date(iso)) : '-'
}

export function formatDate(iso: string | null | undefined): string {
  return iso ? dateFormat.format(new Date(iso)) : '-'
}

export function formatPeriod(start: string, end: string): string {
  return `${formatDateTime(start)} - ${formatDateTime(end)}`
}

export function toInputDateTime(iso: string): string {
  const date = new Date(iso)
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60_000)
  return local.toISOString().slice(0, 16)
}

export function fromInputDateTime(value: string): string {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '' : date.toISOString()
}

export function todayInputDate(): string {
  return toInputDateTime(new Date().toISOString()).slice(0, 10)
}

function dayCount(startIso: string, endIso: string): number {
  const duration = new Date(endIso).getTime() - new Date(startIso).getTime()
  return Number.isFinite(duration) && duration > 0 ? Math.ceil(duration / 86_400_000) : 0
}

export function stageCountry(stage: StageInput): PartCountry | null {
  if (!stage.country_name) return null
  return {
    country_name: stage.country_name,
    currency: stage.currency || 'PLN',
    daily_allowance: stage.daily_allowance ?? '0',
    lodging_limit: stage.lodging_limit ?? '0',
  }
}

export function needsBorder(stages: StageInput[], index: number): boolean {
  const previous = index === 0 ? '' : stages[index - 1].country_name || ''
  return (stages[index].country_name || '') !== previous
}

interface TripPartsOptions {
  stages?: StageInput[]
  borderBack?: string | null
  countryOf?: (stage: StageInput) => PartCountry | null
}

export function tripParts(isForeign: boolean, start: string, end: string, options: TripPartsOptions = {}): TripPart[] {
  if (!dayCount(start, end)) return []
  const part = (key: string, label: string, country: PartCountry | null, partStart: string, partEnd: string) => ({
    key,
    label,
    foreign: country !== null,
    country,
    start: partStart,
    end: partEnd,
    days: dayCount(partStart, partEnd),
  })
  if (!isForeign) return [part('trip', '', null, start, end)]

  const { stages = [], borderBack, countryOf = stageCountry } = options
  const crossings: Array<[string, PartCountry | null]> = []
  stages.forEach((stage, index) => {
    if (!needsBorder(stages, index)) return
    if (!stage.border_in) return
    crossings.push([stage.border_in, countryOf(stage)])
  })
  if (stages.length > 0 && stages[stages.length - 1].country_name) {
    if (!borderBack) return []
    crossings.push([borderBack, null])
  }
  const time = (iso: string) => new Date(iso).getTime()
  let previous = time(start)
  for (const [moment] of crossings) {
    if (!(time(moment) >= previous) || time(moment) > time(end)) return []
    previous = time(moment)
  }
  const bounds: Array<[PartCountry | null, string, string]> = []
  let country: PartCountry | null = null
  let moment = start
  for (const [crossing, next] of crossings) {
    bounds.push([country, moment, crossing])
    country = next
    moment = crossing
  }
  bounds.push([country, moment, end])
  const foreignCount = bounds.filter(([item]) => item).length
  const parts: TripPart[] = []
  let abroad = 0
  bounds.forEach(([item, partStart, partEnd], index) => {
    if (item) {
      abroad += 1
      const name = item.country_name
      const label =
        foreignCount > 1 && name ? `Pobyt: ${name}` : name ? `Pobyt za granicą - ${name}` : 'Pobyt za granicą'
      parts.push(part(abroad === 1 ? 'abroad' : `abroad-${abroad}`, label, item, partStart, partEnd))
    } else if (time(partEnd) > time(partStart)) {
      const [key, label] =
        index === 0
          ? ['outbound', 'Dojazd w Polsce']
          : index === bounds.length - 1
            ? ['return', 'Powrót w Polsce']
            : [`domestic-${index}`, 'Przejazd w Polsce']
      parts.push(part(key, label, null, partStart, partEnd))
    }
  })
  return parts
}

export function isStayPart(part: TripPart): boolean {
  return part.key === 'trip' || part.foreign
}

export function tripPeriod(stages: StageInput[]): { start: string; end: string } {
  return { start: stages[0]?.start ?? '', end: stages[stages.length - 1]?.end ?? '' }
}

export function durationLabel(startIso: string, endIso: string): string {
  const minutes = Math.max(0, Math.round((new Date(endIso).getTime() - new Date(startIso).getTime()) / 60_000))
  const hours = Math.floor(minutes / 60)
  const rest = minutes % 60
  if (!hours) return `${rest} min`
  return rest ? `${hours} godz. ${rest} min` : `${hours} godz.`
}

export function nightCount(startIso: string, endIso: string): number {
  const days = dayCount(startIso, endIso)
  if (!days) return 0
  const start = new Date(startIso)
  const end = new Date(endIso)
  const nights = Math.round(
    (Date.UTC(end.getFullYear(), end.getMonth(), end.getDate()) -
      Date.UTC(start.getFullYear(), start.getMonth(), start.getDate())) /
      86_400_000,
  )
  return Math.max(0, Math.min(nights, days))
}

export function nightsLabel(count: number): string {
  if (count === 1) return '1 noc'
  const lastTwo = count % 100
  const last = count % 10
  const few = last >= 2 && last <= 4 && !(lastTwo >= 12 && lastTwo <= 14)
  return `${count} ${few ? 'noce' : 'nocy'}`
}

export function routeLabel(request: TravelRequest): string {
  const stages = request.stages ?? []
  const back = [request.return_city || request.departure_city]
  if (stages.length > 1 || stages.some((stage) => stage.country_name)) {
    const places = stages.map((stage) => (stage.country_name ? `${stage.city} (${stage.country_name})` : stage.city))
    return [request.departure_city, ...places, ...back].join(' - ')
  }
  const destination = request.country_name
    ? `${request.destination_city}, ${request.country_name}`
    : request.destination_city
  return [request.departure_city, destination, ...back].join(' - ')
}

export function requestPartsOptions(
  request: TravelRequest,
  stages: StageInput[] = request.stages,
  borderBack: string | null = request.planned_border_back,
): TripPartsOptions {
  return { stages, borderBack }
}

export function numberLabel(request: TravelRequest): string {
  return request.number || '-'
}

const monthFormat = new Intl.DateTimeFormat('pl-PL', { month: 'long', year: 'numeric' })

export function monthLabel(iso: string): string {
  const text = monthFormat.format(new Date(iso))
  return text.charAt(0).toUpperCase() + text.slice(1)
}

export function mealsLabel(meals: Meals, singleDay = false): string {
  const names = (
    singleDay
      ? [meals.breakfast && 'śniadanie', meals.lunch && 'obiad', meals.dinner && 'kolacja']
      : [meals.breakfast && 'śniadania', meals.lunch && 'obiady', meals.dinner && 'kolacje']
  ).filter(Boolean)
  return names.length ? names.join(', ') : 'brak'
}

export function budgetLabel(budget: Budget): string {
  if (budget.kind === 'own') return `${budget.name} (budżet własny)`
  const client = [budget.client_name, budget.client_location].filter(Boolean).join(', ')
  return client ? `${budget.name} - ${client}` : budget.name
}

export const EMPTY_ESTIMATE: Estimate = {
  days: 0,
  nights: 0,
  diet: '0',
  diet_domestic: '0',
  diet_foreign: '0',
  mileage: '0',
  local_transport_flat: '0',
  lodging_flat: '0',
  planned_transport_cost: '0',
  planned_lodging_cost: '0',
  planned_other_cost: '0',
  total: '0',
  advance: '0',
  warning: null,
}

const EMPLOYEE_STAGES = ['to_settle', 'settlement_draft', 'settlement_rejected']
const ADMIN_STAGES = [...EMPLOYEE_STAGES, 'settlement_submitted']

export function canCancel(request: TravelRequest, asAdmin = false): boolean {
  return (asAdmin ? ADMIN_STAGES : EMPLOYEE_STAGES).includes(request.stage)
}
