import { api } from '../../api/client'
import { downloadFile } from '../../api/download'
import type {
  Budget,
  BudgetPayload,
  CountryAllowance,
  Currency,
  Estimate,
  Reference,
  RequestPayload,
  ReviewStatus,
  SettlementFormData,
  SettlementFormResponse,
  SettlementPreview,
  SystemSettings,
  TravelRequest,
} from './types'

interface Decision {
  decision: 'approve' | 'reject'
  comment: string
  lodging_over_limit_approved?: boolean
  private_vehicle_approved?: boolean
  local_transport_documents_approved?: boolean
}

export interface Consents {
  lodging_over_limit_approved?: boolean
  private_vehicle_approved?: boolean
  local_transport_documents_approved?: boolean
}

export const delegationsApi = {
  reference: () => api.get<Reference>('/reference/'),
  currencies: () => api.get<Currency[]>('/currencies/'),

  list: () => api.get<TravelRequest[]>('/requests/'),
  get: (id: number) => api.get<TravelRequest>(`/requests/${id}/`),
  create: (payload: RequestPayload) => api.post<TravelRequest>('/requests/', payload),
  update: (id: number, payload: RequestPayload) => api.put<TravelRequest>(`/requests/${id}/`, payload),
  remove: (id: number) => api.delete<void>(`/requests/${id}/`),
  submit: (id: number) => api.post<TravelRequest>(`/requests/${id}/submit/`),
  withdraw: (id: number) => api.post<TravelRequest>(`/requests/${id}/withdraw/`),
  cancel: (id: number, reason: string) => api.post<TravelRequest>(`/requests/${id}/cancel/`, { reason }),
  estimate: (payload: RequestPayload) => api.post<Estimate>('/requests/estimate/', payload),

  settlementForm: (id: number) => api.get<SettlementFormResponse>(`/requests/${id}/settlement/`),
  saveSettlement: (id: number, form: SettlementFormData) =>
    api.put<SettlementFormResponse>(`/requests/${id}/settlement/`, form),
  previewSettlement: (id: number, form: SettlementFormData) =>
    api.post<SettlementPreview>(`/requests/${id}/settlement/preview/`, form),
  submitSettlement: (id: number, form: SettlementFormData) =>
    api.post<SettlementFormResponse>(`/requests/${id}/settlement/submit/`, form),

  downloadPdf: (id: number) => downloadFile(`/requests/${id}/settlement/pdf/`, `${id}.pdf`),

  adminRequests: (status?: ReviewStatus) =>
    api.get<TravelRequest[]>(status ? `/admin/requests/?status=${status}` : '/admin/requests/'),
  decideRequest: (id: number, decision: Decision) =>
    api.post<TravelRequest>(`/admin/requests/${id}/decision/`, decision),
  adminSettlements: (status: ReviewStatus) => api.get<TravelRequest[]>(`/admin/settlements/?status=${status}`),
  saveAllocation: (id: number, assignments: Record<string, Array<{ budget_id: number; percent: string }>>) =>
    api.post<TravelRequest>(`/admin/settlements/${id}/allocation/`, { assignments }),
  saveAllocationBudgets: (id: number, budgets: { stage_budget_ids: number[]; extra_budget_ids: number[] }) =>
    api.post<TravelRequest>(`/admin/settlements/${id}/budgets/`, budgets),
  settlementConsents: (id: number, consents: Consents) =>
    api.post<TravelRequest>(`/admin/settlements/${id}/consents/`, consents),
  decideSettlement: (id: number, decision: Decision) =>
    api.post<TravelRequest>(`/admin/settlements/${id}/decision/`, decision),

  allBudgets: () => api.get<Budget[]>('/budgets/?all=1'),
  createBudget: (data: BudgetPayload) => api.post<Budget>('/budgets/', data),
  updateBudget: (id: number, data: BudgetPayload) => api.put<Budget>(`/budgets/${id}/`, data),
  deleteBudget: (id: number) => api.delete<(Budget & { archived: boolean }) | undefined>(`/budgets/${id}/`),

  saveSettings: (settings: SystemSettings) => api.put<SystemSettings>('/settings/', settings),
  allowances: () => api.get<CountryAllowance[]>('/country-allowances/?all=1'),
  createAllowance: (data: Omit<CountryAllowance, 'id'>) => api.post<CountryAllowance>('/country-allowances/', data),
  updateAllowance: (id: number, data: Omit<CountryAllowance, 'id'>) =>
    api.put<CountryAllowance>(`/country-allowances/${id}/`, data),
  deleteAllowance: (id: number) => api.delete<void>(`/country-allowances/${id}/`),
}
