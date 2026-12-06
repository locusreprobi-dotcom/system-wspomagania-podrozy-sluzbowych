export type Stage =
  | 'request_draft'
  | 'request_submitted'
  | 'request_rejected'
  | 'to_settle'
  | 'settlement_draft'
  | 'settlement_submitted'
  | 'settlement_rejected'
  | 'closed'
  | 'cancelled'

export type TripType = 'domestic' | 'foreign'
export type TransportMode = 'public' | 'company_car' | 'private_car'
export type VehicleType = 'car_small' | 'car_large' | 'motorcycle' | 'moped'
export type LodgingMode = 'none' | 'invoice' | 'flat' | 'provided'
export type LocalTransportMode = 'none' | 'flat' | 'documented'
export type ReviewStatus = 'submitted' | 'approved' | 'rejected'

export interface Person {
  id: number
  username: string
  full_name: string
}

export interface Meals {
  breakfast: boolean
  lunch: boolean
  dinner: boolean
}

export interface SettlementDay extends Meals {
  hospital?: boolean
}

export interface Estimate {
  days: number
  nights: number
  diet: string | null
  diet_domestic?: string | null
  diet_foreign?: string | null
  mileage: string | null
  local_transport_flat: string | null
  lodging_flat: string | null
  planned_transport_cost: string
  planned_lodging_cost: string
  planned_other_cost: string
  total: string | null
  advance: string
  warning: string | null
}

export interface ExpenseItem {
  description: string
  amount: string
  currency: string
  expense_date: string
  nights?: number
  check_in?: string
  check_out?: string
  place?: ExpensePlace
  budget_ids?: number[]
  from?: string
  to?: string
  hotel?: string
}

export type ExpensePlace = 'domestic' | 'foreign'

type TripPartKey = string

export interface PartCountry {
  country_name: string
  currency: string
  daily_allowance: string
  lodging_limit: string
}

export interface TripPart {
  key: TripPartKey
  label: string
  foreign: boolean
  country?: PartCountry | null
  start: string
  end: string
  days: number
}

interface DietPart {
  key: TripPartKey
  label: string
  foreign: boolean
  start: string
  end: string
  t_hours: string
  q: number
  n: number
  days: Array<{ day: number; a_j: string; meals: Meals; hospital: boolean }>
}

export interface ExpenseRow {
  group: 'tickets' | 'local_transport' | 'lodging' | 'other'
  label: string
  description: string
  expense_date: string
  amount: string
  currency: string
  nights: number | null
  check_in?: string | null
  check_out?: string | null
  place: ExpensePlace | null
  rate: string | null
  table_number: string | null
  amount_pln: string | null
}

export interface SettlementFormData {
  start: string
  end: string
  border_out: string | null
  border_back: string | null
  transport_mode: TransportMode
  vehicle_type: VehicleType | ''
  lodging_mode: LodgingMode
  local_transport_mode: LocalTransportMode
  local_transport_days?: boolean[]
  stages?: StageInput[]
  days: SettlementDay[]
  tickets: ExpenseItem[]
  distance_km: string
  vehicle_registration?: string
  distance_legs?: DistanceLeg[]
  local_transport: ExpenseItem[]
  lodging: ExpenseItem[]
  lodging_flat_nights: number
  lodging_flat_days?: boolean[]
  other: ExpenseItem[]
  terminal_transfers: number
  notes: string
}

interface SegmentResult {
  type: TripType
  t_hours: string
  n: number
  r_hours: string
  q: number
  days: Array<{ day: number; a_j: string }>
}

export interface SettlementResult {
  totals_pln: Record<string, string>
  balance_status: 'to_pay_employee' | 'to_refund_employer' | 'settled'
  segments?: SegmentResult[]
}

interface FxSnapshot {
  category: string
  currency: string
  expense_date: string
  rate_date: string | null
  table_number: string | null
  rate: string
  source_amount: string
  converted_amount_pln: string
}

export interface SettlementInfo {
  id: number
  status: 'draft' | ReviewStatus
  actual_start: string
  actual_end: string
  totals: Record<string, string> | null
  balance_status: SettlementResult['balance_status'] | null
  submitted_at: string | null
  reviewed_by: Person | null
  reviewed_at: string | null
  review_comment: string
  form?: SettlementFormData
  result?: SettlementResult | null
  fx_snapshot?: FxSnapshot[]
  expenses?: ExpenseRow[]
  lodging_exceeds_limit?: boolean
  diet_parts?: DietPart[]
  modes?: SettlementModes
  stages?: TripStage[]
  allocation?: Allocation | null
}

interface SettlementModes {
  transport_mode: TransportMode
  transport_mode_label: string
  vehicle_type: VehicleType | ''
  vehicle_type_label: string
  km_rate: string
  lodging_mode: LodgingMode
  lodging_mode_label: string
  local_transport_mode: LocalTransportMode
  local_transport_mode_label: string
}

export interface TravelRequest {
  id: number
  number: string
  status: 'draft' | ReviewStatus | 'cancelled'
  stage: Stage
  owner: Person
  purpose: string
  departure_city: string
  return_city: string
  destination_city: string
  trip_type: TripType
  country_name: string
  currency: string
  daily_allowance: string
  lodging_limit: string | null
  planned_start: string
  planned_end: string
  stages: TripStage[]
  planned_border_back: string | null
  domestic_allowance: string | null
  transport_mode: TransportMode
  transport_mode_label: string
  vehicle_type: VehicleType | ''
  vehicle_type_label: string
  vehicle_registration: string
  planned_distance_km: string
  planned_distance_legs: DistanceLeg[]
  km_rate: string
  lodging_mode: LodgingMode
  lodging_over_limit_approved: boolean
  private_vehicle_approved: boolean
  local_transport_documents_approved: boolean
  local_transport_mode: LocalTransportMode
  local_transport_mode_label: string
  meals: Meals
  advance_amount: string
  planned_transport_cost: string
  planned_lodging_cost: string
  planned_other_cost: string
  planned_other_items: PlannedItem[]
  estimate: Estimate | null
  notes: string
  submitted_at: string | null
  reviewed_by: Person | null
  reviewed_at: string | null
  review_comment: string
  cancelled_by: Person | null
  cancelled_at: string | null
  cancel_reason: string
  settlement: SettlementInfo | null
}

export interface RequestPayload {
  purpose: string
  departure_city: string
  return_city: string
  destination_city: string
  trip_type: TripType
  planned_start: string
  planned_end: string
  planned_border_back: string | null
  stages: StageInput[]
  transport_mode: TransportMode
  vehicle_type: VehicleType
  planned_distance_km: string
  planned_distance_legs?: DistanceLeg[]
  vehicle_registration?: string
  lodging_mode: LodgingMode
  local_transport_mode: LocalTransportMode
  meals: Meals
  advance_amount: string
  planned_transport_cost: string
  planned_lodging_cost: string
  planned_other_items: PlannedItem[]
  notes: string
}

export interface DistanceLeg {
  from: string
  to: string
  km: string
  date?: string
}

export interface PlannedItem {
  description: string
  amount: string
}

export interface CountryAllowance {
  id: number
  country_name: string
  currency: string
  daily_allowance: string
  lodging_limit: string
  is_active: boolean
}

export interface SystemSettings {
  company_name: string
  domestic_diet_rate: string
  km_rate_car_small: string
  km_rate_car_large: string
  km_rate_motorcycle: string
  km_rate_moped: string
}

export interface Reference {
  settings: SystemSettings
  countries: CountryAllowance[]
  budgets: Budget[]
}

export type BudgetKind = 'project' | 'own'

export interface Budget {
  id: number
  name: string
  kind: BudgetKind
  kind_label: string
  client_name: string
  client_location: string
  is_active: boolean
}

export type BudgetPayload = Omit<Budget, 'id' | 'kind_label'>

export interface StageInput {
  city: string
  start: string
  end: string
  budget_id: number | null
  country_name?: string
  border_in?: string | null
  lodging?: boolean
  lodging_mode?: LodgingMode | ''
  planned_lodging_cost?: string
  meals?: Meals
  currency?: string
  daily_allowance?: string | null
  lodging_limit?: string | null
}

export interface TripStage extends StageInput {
  budget_id: number
  budget: Budget
}

export interface AllocationItem {
  key: string
  group: ExpenseRow['group'] | 'rule'
  label: string
  description: string
  expense_date: string | null
  amount_pln: string
  source: 'declared' | 'date' | 'equal' | 'time' | 'route' | 'nights' | 'days' | 'manual'
  parts: Array<{ budget_id: number; percent: string; amount: string }>
}

export interface Allocation {
  budgets: Array<{
    budget: Budget
    extra: boolean
    amounts: Record<'D' | 'P' | 'K' | 'N' | 'W' | 'C', string>
  }>
  items: AllocationItem[]
  totals: Record<'D' | 'P' | 'K' | 'N' | 'W' | 'C', string>
}

export interface SettlementFormResponse {
  request: TravelRequest
  settlement: SettlementInfo | null
  form: SettlementFormData
  calculation_error?: string | null
}

export interface SettlementPreview {
  result: SettlementResult
  fx_snapshot: FxSnapshot[]
  form: SettlementFormData
}

export interface Currency {
  code: string
  name: string
}
