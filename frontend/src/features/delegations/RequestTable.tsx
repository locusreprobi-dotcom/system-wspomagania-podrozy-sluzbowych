import { Fragment, useState, type ReactNode } from 'react'
import IconChevronDown from '@tabler/icons-react/icons/IconChevronDown'
import { Table, tableStyles } from '../../components/ui'
import { navigate } from '../../lib/useHashRoute'
import { formatDate, formatMoney, monthLabel, numberLabel, routeLabel } from './format'
import { StageBadge } from './StageBadge'
import type { TravelRequest } from './types'
import styles from './delegations.module.css'

interface RequestTableProps {
  requests: TravelRequest[]
  linkTo: (request: TravelRequest) => string
  showOwner?: boolean
  amount?: 'estimate' | 'settlement' | 'auto'
  actions?: (request: TravelRequest) => ReactNode
  order?: 'newest' | 'oldest'
}

const FINISHED: TravelRequest['stage'][] = ['closed', 'cancelled']

function amountOf(request: TravelRequest, kind: 'estimate' | 'settlement' | 'auto'): string {
  if (kind === 'settlement') return formatMoney(request.settlement?.totals?.C)
  if (kind === 'auto') return formatMoney(request.settlement?.totals?.C ?? request.estimate?.total)
  return formatMoney(request.estimate?.total)
}

function startOf(request: TravelRequest): string {
  return request.settlement?.actual_start ?? request.planned_start
}

function monthKey(iso: string): string {
  const date = new Date(iso)
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}`
}

export function RequestTable({
  requests,
  linkTo,
  showOwner = false,
  amount = 'estimate',
  actions,
  order = 'newest',
}: RequestTableProps) {
  const [opened, setOpened] = useState<Map<string, boolean>>(new Map())
  const isOpen = (group: { key: string; rows: TravelRequest[] }) =>
    opened.get(group.key) ?? group.rows.some((request) => !FINISHED.includes(request.stage))
  const toggle = (group: { key: string; rows: TravelRequest[] }) =>
    setOpened((previous) => new Map(previous).set(group.key, !isOpen(group)))
  const sign = order === 'newest' ? -1 : 1
  const sorted = [...requests].sort(
    (a, b) => sign * (new Date(startOf(a)).getTime() - new Date(startOf(b)).getTime()),
  )
  const groups: Array<{ key: string; label: string; rows: TravelRequest[] }> = []
  for (const request of sorted) {
    const key = monthKey(startOf(request))
    const group = groups[groups.length - 1]
    if (group?.key === key) group.rows.push(request)
    else groups.push({ key, label: monthLabel(startOf(request)), rows: [request] })
  }
  const columns = 5 + (showOwner ? 1 : 0) + (actions ? 1 : 0)

  return (
    <Table className={styles.fixedTable}>
      <colgroup>
        <col className={styles.colNumber} />
        {showOwner && <col className={styles.colOwner} />}
        <col />
        <col className={styles.colPeriod} />
        <col className={styles.colStatus} />
        <col className={styles.colAmount} />
        {actions && <col className={styles.colActions} />}
      </colgroup>
      <thead>
        <tr>
          <th>Numer</th>
          {showOwner && <th>Pracownik</th>}
          <th>Trasa</th>
          <th>Termin</th>
          <th>Status</th>
          <th className={tableStyles.numeric}>{amount === 'estimate' ? 'Szacowany koszt' : 'Koszt'}</th>
          {actions && <th />}
        </tr>
      </thead>
      <tbody>
        {groups.map((group) => (
          <Fragment key={group.key}>
            <tr className={styles.monthHeading}>
              <td colSpan={columns}>
                <button
                  type="button"
                  className={styles.monthToggle}
                  aria-expanded={isOpen(group)}
                  onClick={() => toggle(group)}
                >
                  <IconChevronDown stroke={1.8}
                    size={16}
                    className={isOpen(group) ? styles.monthChevron : styles.monthChevronCollapsed}
                  />
                  {group.label}
                  <span className={styles.monthCount}>({group.rows.length})</span>
                </button>
              </td>
            </tr>
            {isOpen(group) && group.rows.map((request) => (
              <tr key={request.id} className={tableStyles.clickable} onClick={() => navigate(linkTo(request))}>
                <td className={tableStyles.nowrap}>{numberLabel(request)}</td>
                {showOwner && <td>{request.owner.full_name}</td>}
                <td>{routeLabel(request)}</td>
                <td className={tableStyles.nowrap}>
                  {formatDate(startOf(request))} - {formatDate(request.settlement?.actual_end ?? request.planned_end)}
                </td>
                <td>
                  <StageBadge stage={request.stage} />
                </td>
                <td className={tableStyles.numeric}>{amountOf(request, amount)}</td>
                {actions && (
                  <td className={tableStyles.actions} onClick={(event) => event.stopPropagation()}>
                    {actions(request)}
                  </td>
                )}
              </tr>
            ))}
          </Fragment>
        ))}
      </tbody>
    </Table>
  )
}
