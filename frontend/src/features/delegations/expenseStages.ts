import { isStayPart } from './format'
import type { DistanceLeg, ExpenseItem, ExpensePlace, StageInput, TripPart } from './types'

export function nextDay(day: string): string {
  const date = new Date(`${day}T00:00:00Z`)
  if (Number.isNaN(date.getTime())) return ''
  date.setUTCDate(date.getUTCDate() + 1)
  return date.toISOString().slice(0, 10)
}

function at(day: string, hour: number): number {
  return new Date(`${day}T${String(hour).padStart(2, '0')}:00:00`).getTime()
}

export function stageBudgets(stages: StageInput[]): number[] {
  return [...new Set(stages.map((stage) => stage.budget_id).filter((id): id is number => id !== null))]
}

function stageOnDay(stages: StageInput[], day: string): number | null {
  const dayStart = at(day, 0)
  const dayEnd = at(nextDay(day), 0)
  const noon = at(day, 12)
  let best: number | null = null
  let longest = 0
  let nearest: number | null = null
  let distance = Infinity
  stages.forEach((stage, index) => {
    const start = new Date(stage.start).getTime()
    const end = new Date(stage.end).getTime()
    if (!Number.isFinite(start) || !Number.isFinite(end)) return
    const overlap = Math.min(end, dayEnd) - Math.max(start, dayStart)
    if (overlap > longest) {
      longest = overlap
      best = index
    }
    const gap = Math.min(Math.abs(start - noon), Math.abs(end - noon))
    if (gap < distance) {
      distance = gap
      nearest = index
    }
  })
  return best ?? nearest
}

function defaultBudgets(stages: StageInput[], item: ExpenseItem): number[] {
  const all = stageBudgets(stages)
  const index = item.expense_date ? stageOnDay(stages, item.expense_date) : null
  const budget = index === null ? null : stages[index]?.budget_id
  return budget !== null && budget !== undefined ? [budget] : all
}

export function expenseBudgets(stages: StageInput[], item: ExpenseItem): number[] {
  if (!item.budget_ids) return defaultBudgets(stages, item)
  const chosen = stageBudgets(stages).filter((budget) => item.budget_ids?.includes(budget))
  return chosen.length > 0 || item.budget_ids.length === 0 ? chosen : defaultBudgets(stages, item)
}

export function withBudgets(items: ExpenseItem[], stages: StageInput[], withBudget = true): ExpenseItem[] {
  const multi = withBudget && stageBudgets(stages).length > 1
  return items.map(({ budget_ids: _ids, ...item }) =>
    multi ? { ...item, budget_ids: expenseBudgets(stages, { ...item, budget_ids: _ids }) } : item,
  )
}

export function lodgingPlace(parts: TripPart[], checkIn?: string, checkOut?: string): ExpensePlace | undefined {
  if (!checkIn || !checkOut || parts.length === 0) return undefined
  let found = false
  for (let night = checkIn; night && night < checkOut; night = nextDay(night)) {
    const moment = new Date(`${night}T23:00:00`).getTime()
    const part = parts.find((item) => new Date(item.start).getTime() <= moment && moment < new Date(item.end).getTime())
    if (part?.foreign) return 'foreign'
    if (part) found = true
  }
  return found ? 'domestic' : undefined
}

export function nightsBetween(checkIn?: string, checkOut?: string): number | null {
  if (!checkIn || !checkOut) return null
  const nights = Math.round(
    (new Date(`${checkOut}T00:00:00Z`).getTime() - new Date(`${checkIn}T00:00:00Z`).getTime()) / 86_400_000,
  )
  return Number.isFinite(nights) && nights >= 1 ? nights : null
}

export interface DayRow {
  start: number
  end: number
  stay: number | null
  foreign: boolean
}

export function dayRows(parts: TripPart[]): DayRow[] {
  const rows: DayRow[] = []
  let stay = 0
  for (const part of parts) {
    const partStart = new Date(part.start).getTime()
    const partEnd = new Date(part.end).getTime()
    for (let index = 0; index < part.days; index += 1) {
      const start = partStart + index * 86_400_000
      rows.push({
        start,
        end: Math.min(start + 86_400_000, partEnd),
        stay: isStayPart(part) ? stay++ : null,
        foreign: part.foreign,
      })
    }
  }
  return rows
}

interface NightRow {
  date: string
  stay: number | null
}

function localDate(time: number): string {
  const date = new Date(time)
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
}

export function nightRows(parts: TripPart[], startIso: string, endIso: string): NightRow[] {
  if (!startIso || !endIso) return []
  const days = dayRows(parts)
  const last = localDate(new Date(endIso).getTime())
  const nights: NightRow[] = []
  for (let day = localDate(new Date(startIso).getTime()); day && day < last && nights.length < days.length; day = nextDay(day)) {
    const moment = new Date(`${day}T23:00:00`).getTime()
    const row = days.find((item) => item.start <= moment && moment < item.end)
    nights.push({ date: day, stay: row ? row.stay : null })
  }
  return nights
}

export function invoiceCovers(item: ExpenseItem, night: string): boolean {
  return !!item.check_in && !!item.check_out && item.check_in <= night && night < item.check_out
}

export function routeLegs(places: string[], saved: DistanceLeg[] = []): DistanceLeg[] {
  const legs: DistanceLeg[] = []
  for (let index = 0; index + 1 < places.length; index += 1) {
    const from = places[index].trim()
    const to = places[index + 1].trim()
    const same = (leg?: DistanceLeg) => !!leg && leg.from === from && leg.to === to
    const kept = same(saved[index]) ? saved[index] : saved.find(same)
    legs.push({ from, to, km: kept?.km ?? '', ...(kept?.date ? { date: kept.date } : {}) })
  }
  return legs
}

export function legsTotal(legs: DistanceLeg[]): number {
  return legs.reduce((sum, leg) => sum + (Number(leg.km) || 0), 0)
}
