import type { ComponentType } from 'react'
import type { Role } from '../auth/types'
import IconBriefcase from '@tabler/icons-react/icons/IconBriefcase'
import IconClipboardCheck from '@tabler/icons-react/icons/IconClipboardCheck'
import IconHistory from '@tabler/icons-react/icons/IconHistory'
import IconReceipt from '@tabler/icons-react/icons/IconReceipt'
import IconReportMoney from '@tabler/icons-react/icons/IconReportMoney'
import IconSettings from '@tabler/icons-react/icons/IconSettings'
import IconUsers from '@tabler/icons-react/icons/IconUsers'
import type { NavItem } from '../components/layout'
import {
  AdminHistoryPage,
  ApprovalsPage,
  BudgetsPage,
  EmployeesPage,
  HistoryPage,
  MyTripsPage,
  SettingsPage,
  SettlementApprovalsPage,
  SettlementsPage,
} from './pages'

export interface PageProps {
  subPath: string
}

interface AppRoute extends NavItem {
  page: ComponentType<PageProps>
}

export const ROUTES: Record<Role, AppRoute[]> = {
  employee: [
    { path: '/delegacje', label: 'Wnioski', icon: <IconBriefcase size={18} stroke={1.6} />, page: MyTripsPage },
    { path: '/rozliczenia', label: 'Rozliczenia', icon: <IconReceipt size={18} stroke={1.6} />, page: SettlementsPage },
    { path: '/historia', label: 'Historia', icon: <IconHistory size={18} stroke={1.6} />, page: HistoryPage },
  ],
  admin: [
    { path: '/wnioski', label: 'Wnioski', icon: <IconClipboardCheck size={18} stroke={1.6} />, page: ApprovalsPage },
    { path: '/rozliczenia', label: 'Rozliczenia', icon: <IconReceipt size={18} stroke={1.6} />, page: SettlementApprovalsPage },
    { path: '/historia', label: 'Historia', icon: <IconHistory size={18} stroke={1.6} />, page: AdminHistoryPage },
    { path: '/budzety', label: 'Budżety', icon: <IconReportMoney size={18} stroke={1.6} />, page: BudgetsPage },
    { path: '/pracownicy', label: 'Pracownicy', icon: <IconUsers size={18} stroke={1.6} />, page: EmployeesPage },
    { path: '/ustawienia', label: 'Ustawienia systemu', icon: <IconSettings size={18} stroke={1.6} />, page: SettingsPage },
  ],
}
