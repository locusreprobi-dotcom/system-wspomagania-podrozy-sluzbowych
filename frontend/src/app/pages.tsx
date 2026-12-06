import { lazy } from 'react'

export const AdminHistoryPage = lazy(() => import('../pages/admin/AdminHistoryPage').then((m) => ({ default: m.AdminHistoryPage })))
export const ApprovalsPage = lazy(() => import('../pages/admin/ApprovalsPage').then((m) => ({ default: m.ApprovalsPage })))
export const BudgetsPage = lazy(() => import('../pages/admin/BudgetsPage').then((m) => ({ default: m.BudgetsPage })))
export const EmployeesPage = lazy(() => import('../pages/admin/EmployeesPage').then((m) => ({ default: m.EmployeesPage })))
export const SettingsPage = lazy(() => import('../pages/admin/SettingsPage').then((m) => ({ default: m.SettingsPage })))
export const SettlementApprovalsPage = lazy(() => import('../pages/admin/SettlementApprovalsPage').then((m) => ({ default: m.SettlementApprovalsPage })))
export const HistoryPage = lazy(() => import('../pages/employee/HistoryPage').then((m) => ({ default: m.HistoryPage })))
export const MyTripsPage = lazy(() => import('../pages/employee/MyTripsPage').then((m) => ({ default: m.MyTripsPage })))
export const SettlementsPage = lazy(() => import('../pages/employee/SettlementsPage').then((m) => ({ default: m.SettlementsPage })))
