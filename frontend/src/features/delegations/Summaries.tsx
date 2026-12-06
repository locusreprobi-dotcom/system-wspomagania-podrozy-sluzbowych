import type { ReactNode } from 'react'
import { Alert, Card, DescriptionList, Table, tableStyles } from '../../components/ui'
import { cx } from '../../lib/cx'
import {
  durationLabel,
  formatDate,
  formatDateTime,
  formatMoney,
  formatPeriod,
  isStayPart,
  mealsLabel,
  nightsLabel,
  requestPartsOptions,
  tripParts,
} from './format'
import { AllocationSummary } from './AllocationPanel'
import { DaysEditor, LocalTransportDays, NightsEditor } from './Editors'
import type { Estimate, ExpenseRow, SettlementInfo, SettlementResult, TravelRequest, TripPart, TripStage } from './types'
import styles from './delegations.module.css'

const TRIP_LABELS = { domestic: 'Krajowa', foreign: 'Zagraniczna' }

interface TotalRow {
  label: string
  value: string | null | undefined
  note?: string
  sum?: boolean
}

interface Balance {
  label: string
  value: string
  status: SettlementResult['balance_status']
}

const BALANCE_STYLES: Record<Balance['status'], string> = {
  to_pay_employee: styles.balancePay,
  to_refund_employer: styles.balanceRefund,
  settled: styles.balanceSettled,
}

function Totals({ rows, balance }: { rows: TotalRow[]; balance?: Balance }) {
  return (
    <dl className={styles.totals}>
      {rows.map((row) => (
        <div key={row.label} className={cx(styles.totalRow, row.sum && styles.totalSum)}>
          <dt>
            {row.label}
            {row.note && <span className={styles.totalNote}>{row.note}</span>}
          </dt>
          <dd>{formatMoney(row.value)}</dd>
        </div>
      ))}
      {balance && (
        <div className={cx(styles.totalRow, styles.balance, BALANCE_STYLES[balance.status])}>
          <dt>{balance.label}</dt>
          <dd>{formatMoney(balance.value)}</dd>
        </div>
      )}
    </dl>
  )
}

const STAGE_LODGING_LABELS: Record<string, string> = {
  invoice: 'tak',
  flat: 'tak',
  provided: 'zapewniony bezpłatnie',
}

const PLACE_LABELS = { domestic: 'w Polsce', foreign: 'za granicą' }

export function StagesView({
  stages,
  withLodging = false,
  title = 'Trasa - miejsca pobytu i budżety',
}: {
  stages: TripStage[]
  withLodging?: boolean
  title?: string
}) {
  if (stages.length === 0) return null
  return (
    <>
      <h4 className={styles.subheading}>{title}</h4>
      <Table className={styles.wrapTable}>
        <thead>
          <tr>
            <th>Miejsce pobytu</th>
            <th>Termin</th>
            <th>Budżet</th>
            <th>Klient</th>
            {withLodging && <th>Nocleg i posiłki</th>}
          </tr>
        </thead>
        <tbody>
          {stages.map((stage, index) => (
            <tr key={index}>
              <td className={tableStyles.strong}>
                {stage.city}
                {stage.country_name ? ` (${stage.country_name})` : ''}
              </td>
              <td>{formatPeriod(stage.start, stage.end)}</td>
              <td>{stage.budget.name}</td>
              <td>
                {stage.budget.kind === 'own'
                  ? 'Budżet własny firmy'
                  : [stage.budget.client_name, stage.budget.client_location].filter(Boolean).join(', ')}
              </td>
              {withLodging && (
                <td>
                  {stage.lodging
                    ? [
                        STAGE_LODGING_LABELS[stage.lodging_mode || ''] ?? 'tak',
                        Number(stage.planned_lodging_cost) > 0 && `ok. ${formatMoney(stage.planned_lodging_cost)}`,
                      ]
                        .filter(Boolean)
                        .join(', ')
                    : 'nie'}
                  {stage.meals && (stage.meals.breakfast || stage.meals.lunch || stage.meals.dinner) && (
                    <span className={styles.hint}> · zapewnione: {mealsLabel(stage.meals)}</span>
                  )}
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </Table>
    </>
  )
}

const amountOf = (value: string | null | undefined) => Number(value) || 0
const sumOf = (...values: Array<string | null | undefined>) => String(values.reduce((sum, value) => sum + amountOf(value), 0))

export function EstimateView({ estimate }: { estimate: Estimate }) {
  const rows: TotalRow[] = [
    { label: 'Dieta', value: estimate.diet ?? '0' },
    { label: 'Przejazdy', value: sumOf(estimate.planned_transport_cost, estimate.mileage) },
    { label: 'Dojazdy środkami komunikacji miejskiej', value: estimate.local_transport_flat ?? '0' },
    { label: 'Noclegi', value: sumOf(estimate.planned_lodging_cost, estimate.lodging_flat) },
    { label: 'Inne wydatki', value: estimate.planned_other_cost ?? '0' },
    { label: 'Szacowany koszt podróży', value: estimate.total ?? '0', sum: true },
    { label: 'Wnioskowana zaliczka', value: estimate.advance ?? '0' },
  ]

  return (
    <>
      {estimate.warning && <Alert variant="warning">{estimate.warning}</Alert>}
      <Totals rows={rows} />
    </>
  )
}

const BALANCE_LABELS: Record<SettlementResult['balance_status'], string> = {
  to_pay_employee: 'Do wypłaty pracownikowi',
  to_refund_employer: 'Do zwrotu przez pracownika',
  settled: 'Rozliczono bez dopłat',
}

export function ResultView({
  result,
  estimateTotal,
}: {
  result: SettlementResult
  estimateTotal?: string | null
}) {
  const totals = result.totals_pln
  return (
    <Totals
      rows={[
        { label: 'Dieta', value: totals.D },
        { label: 'Przejazdy', value: totals.P },
        { label: 'Dojazdy środkami komunikacji miejskiej', value: totals.K },
        { label: 'Noclegi', value: totals.N },
        { label: 'Inne wydatki', value: totals.W },
        ...(estimateTotal != null ? [{ label: 'Szacowany koszt podróży', value: estimateTotal }] : []),
        { label: 'Suma kosztów podróży', value: totals.C, sum: true },
        { label: 'Pobrana zaliczka', value: totals.Z },
      ]}
      balance={{
        label: BALANCE_LABELS[result.balance_status],
        value: String(Math.abs(Number(totals.R))),
        status: result.balance_status,
      }}
    />
  )
}

interface RequestDetailsProps {
  request: TravelRequest
  showOwner?: boolean
  title?: string
  bare?: boolean
}

export function RouteEnds({ request, extra }: { request: TravelRequest; extra?: string | false | null }) {
  return (
    <p className={styles.tripSummary}>
      <span>
        Wyjazd z: <strong>{request.departure_city}</strong>
      </span>
      <span>
        Powrót do: <strong>{request.return_city || request.departure_city}</strong>
      </span>
      {extra && <span>{extra}</span>}
    </p>
  )
}

function consentLabel(required: boolean, granted: boolean): string {
  if (!required) return '-'
  return granted ? 'udzielona' : 'wymagana'
}

function DietsTable({ parts, isForeign, domesticRate }: { parts: TripPart[]; isForeign: boolean; domesticRate: number }) {
  if (parts.length === 0) return null
  const days = parts.reduce((sum, part) => sum + part.days, 0)
  return (
    <>
      <h4 className={styles.subheading}>Dieta</h4>
      <Table className={styles.wrapTable}>
        <thead>
          <tr>
            <th>Część podróży</th>
            {isForeign && <th>Termin</th>}
            <th>Czas</th>
            <th className={tableStyles.numeric}>Doby</th>
            <th>Dieta</th>
            <th>Limit noclegu</th>
          </tr>
        </thead>
        <tbody>
          {parts.map((part) => (
            <tr key={part.key}>
              <td className={tableStyles.strong}>{part.label || 'Cała podróż'}</td>
              {isForeign && <td>{formatPeriod(part.start, part.end)}</td>}
              <td>{durationLabel(part.start, part.end)}</td>
              <td className={tableStyles.numeric}>{part.days}</td>
              <td>
                {part.foreign && part.country
                  ? `${formatMoney(part.country.daily_allowance, part.country.currency)} / doba`
                  : `${formatMoney(domesticRate)} / doba`}
              </td>
              <td>
                {part.foreign && part.country
                  ? formatMoney(part.country.lodging_limit, part.country.currency)
                  : formatMoney(20 * domesticRate)}
              </td>
            </tr>
          ))}
          <tr>
            <td className={tableStyles.strong}>Suma</td>
            {isForeign && <td />}
            <td />
            <td className={`${tableStyles.numeric} ${tableStyles.strong}`}>{days}</td>
            <td />
            <td />
          </tr>
        </tbody>
      </Table>
    </>
  )
}

export function RequestDetails({ request, showOwner = false, title = 'Dane wniosku', bare = false }: RequestDetailsProps) {
  const Wrapper = bare ? 'div' : Card
  const isForeign = request.trip_type === 'foreign'
  const parts = tripParts(isForeign, request.planned_start, request.planned_end, requestPartsOptions(request))
  const isPrivateCar = request.transport_mode === 'private_car'
  const domesticRate = Number(request.domestic_allowance ?? request.daily_allowance)
  const lodgingConsents =
    request.lodging_mode === 'invoice' ? (request.lodging_over_limit_approved ? 'zwrot ponad limit' : 'brak') : null
  return (
    <Wrapper title={title} className={bare ? styles.stack : undefined}>
      <DescriptionList
        items={[
          showOwner && { label: 'Pracownik', value: request.owner.full_name },
          { label: 'Cel podróży', value: request.purpose },
          { label: 'Rodzaj podróży', value: TRIP_LABELS[request.trip_type] },
          { label: 'Planowany termin', value: formatPeriod(request.planned_start, request.planned_end) },
          { label: 'Złożono', value: formatDateTime(request.submitted_at) },
          (request.status === 'approved' || request.status === 'cancelled') &&
            !!request.reviewed_at && { label: 'Zaakceptowano', value: formatDateTime(request.reviewed_at) },
        ]}
      />
      <StagesView stages={request.stages} withLodging />
      <RouteEnds request={request} extra={lodgingConsents && `Zgody administratora na nocleg: ${lodgingConsents}`} />
      <DietsTable parts={parts} isForeign={isForeign} domesticRate={domesticRate} />
      <h4 className={styles.subheading}>Przejazd i dojazdy</h4>
      <Table className={styles.wrapTable}>
        <thead>
          <tr>
            <th>Pozycja</th>
            <th>Ustalenie</th>
            <th>Zgoda administratora</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td className={tableStyles.strong}>Środek transportu</td>
            <td>
              {isPrivateCar
                ? `${request.vehicle_type_label}${request.vehicle_registration ? ` (${request.vehicle_registration})` : ''}, ${Number(
                    request.planned_distance_km,
                  ).toLocaleString('pl-PL')} km × ${Number(request.km_rate).toLocaleString('pl-PL')} PLN`
                : request.transport_mode_label}
            </td>
            <td>{consentLabel(isPrivateCar, request.private_vehicle_approved)}</td>
          </tr>
          <tr>
            <td className={tableStyles.strong}>Dojazdy środkami komunikacji miejskiej</td>
            <td>{request.local_transport_mode_label}</td>
            <td>
              {consentLabel(request.local_transport_mode === 'documented', request.local_transport_documents_approved)}
            </td>
          </tr>
        </tbody>
      </Table>
      {!!request.notes && <DescriptionList items={[{ label: 'Uwagi', value: request.notes }]} />}
    </Wrapper>
  )
}

function ExpensesTable({ rows, withNights = false }: { rows: ExpenseRow[]; withNights?: boolean }) {
  if (rows.length === 0) return <p className={styles.hint}>Brak pozycji.</p>
  return (
    <Table className={styles.wrapTable}>
      <thead>
        <tr>
          <th>Opis</th>
          {withNights ? <th>Noce</th> : <th>Data</th>}
          <th className={tableStyles.numeric}>Kwota</th>
          <th>Kurs NBP</th>
          <th className={tableStyles.numeric}>PLN</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((item, index) => (
          <tr key={index}>
            <td>
              {item.description || '-'}
              {item.place ? <span className={styles.hint}> · {PLACE_LABELS[item.place]}</span> : null}
            </td>
            <td>
              {withNights
                ? item.check_in && item.check_out
                  ? `${formatDate(item.check_in)} - ${formatDate(item.check_out)} (${nightsLabel(item.nights ?? 1)})`
                  : nightsLabel(item.nights ?? 1)
                : formatDate(item.expense_date)}
            </td>
            <td className={tableStyles.numeric}>{formatMoney(item.amount, item.currency)}</td>
            <td className={tableStyles.muted}>
              {item.table_number && item.rate
                ? Number(item.rate).toLocaleString('pl-PL', { maximumFractionDigits: 4 })
                : '-'}
            </td>
            <td className={tableStyles.numeric}>{formatMoney(item.amount_pln ?? item.amount)}</td>
          </tr>
        ))}
      </tbody>
    </Table>
  )
}

function ConsentNote({ granted, what }: { granted: boolean; what: string }) {
  return (
    <p className={styles.hint}>
      Zgoda administratora na {what}: <strong>{granted ? 'udzielona' : 'brak - nie jest naliczany'}</strong>
    </p>
  )
}

export function SettlementDetails({
  request,
  settlement,
  budgets,
}: {
  request: TravelRequest
  settlement: SettlementInfo
  budgets?: ReactNode
}) {
  const result = settlement.result
  const form = settlement.form
  const modes = settlement.modes
  const expenses = settlement.expenses ?? []
  const isForeign = request.trip_type === 'foreign'
  const stages = form?.stages ?? []
  const parts = form
    ? tripParts(
        isForeign,
        form.start,
        form.end,
        requestPartsOptions(request, stages, form.border_back),
      )
    : []
  const stayDays = parts.filter(isStayPart).reduce((sum, part) => sum + part.days, 0)
  const byGroup = (group: ExpenseRow['group']) => expenses.filter((item) => item.group === group)
  const legs = (form?.distance_legs ?? []).filter((leg) => Number(leg.km) > 0)
  const noop = () => undefined

  return (
    <>
      <Card title="Przebieg podróży">
        <DescriptionList
          items={[
            { label: 'Cel podróży', value: request.purpose },
            { label: 'Rodzaj podróży', value: TRIP_LABELS[request.trip_type] },
            { label: 'Faktyczny termin', value: formatPeriod(settlement.actual_start, settlement.actual_end) },
            { label: 'Złożono', value: formatDateTime(settlement.submitted_at) },
            settlement.status === 'approved' &&
              !!settlement.reviewed_at && { label: 'Zaakceptowano', value: formatDateTime(settlement.reviewed_at) },
          ]}
        />
        {settlement.stages && settlement.stages.length > 0 && <StagesView stages={settlement.stages} />}
        <RouteEnds request={request} />
        {!!form?.notes && <DescriptionList items={[{ label: 'Uwagi pracownika', value: form.notes }]} />}
      </Card>

      {form && form.days.length > 0 && (
        <Card title="Doby i posiłki">
          <DaysEditor days={form.days} onChange={noop} parts={parts} readOnly />
        </Card>
      )}

      {modes && (
        <Card title="Przejazdy">
          <DescriptionList
            items={[
              { label: 'Środek transportu', value: modes.transport_mode_label },
              modes.transport_mode === 'private_car' && {
                label: 'Pojazd',
                value: `${modes.vehicle_type_label}${form?.vehicle_registration ? ` (${form.vehicle_registration})` : ''}, ${Number(
                  modes.km_rate,
                ).toLocaleString('pl-PL')} PLN / km`,
              },
              modes.transport_mode === 'company_car' && { label: 'Zwrot kosztów', value: 'Bez zwrotu kosztów przejazdu' },
              !!form?.terminal_transfers && {
                label: 'Dojazdy z/do dworca lub lotniska',
                value: `${form.terminal_transfers} × ryczałt 50% diety zagranicznej`,
              },
            ]}
          />
          {modes.transport_mode === 'public' && (
            <>
              <p className={styles.fieldLabel}>Bilety na przejazd</p>
              <ExpensesTable rows={byGroup('tickets')} />
            </>
          )}
          {modes.transport_mode === 'private_car' && (
            <>
              <p className={styles.fieldLabel}>Faktyczny przebieg</p>
              <div className={styles.distanceLegs}>
                {legs.map((leg, index) => (
                  <div key={index} className={styles.distanceTotal}>
                    <span>
                      {leg.date ? `${formatDate(leg.date)} · ` : ''}
                      {leg.from} - {leg.to}
                    </span>
                    <span>{Number(leg.km).toLocaleString('pl-PL')} km</span>
                  </div>
                ))}
                <div className={styles.distanceTotal}>
                  <span>Suma</span>
                  <strong>{Number(form?.distance_km ?? 0).toLocaleString('pl-PL')} km</strong>
                </div>
              </div>
              <ConsentNote granted={request.private_vehicle_approved} what="pojazd prywatny" />
            </>
          )}
        </Card>
      )}

      {modes && (
        <Card title="Dojazdy środkami komunikacji miejskiej">
          {modes.local_transport_mode === 'none' && <p className={styles.hint}>Brak dojazdów komunikacją miejską.</p>}
          {modes.local_transport_mode === 'documented' && (
            <>
              <p className={styles.fieldLabel}>Według biletów</p>
              <ExpensesTable rows={byGroup('local_transport')} />
              <ConsentNote granted={request.local_transport_documents_approved} what="zwrot według biletów" />
            </>
          )}
          {modes.local_transport_mode === 'flat' && (
            <>
              <p className={styles.fieldLabel}>Ryczałt</p>
              <LocalTransportDays
                parts={parts}
                flags={Array.from({ length: stayDays }, (_, index) => form?.local_transport_days?.[index] ?? true)}
                onChange={noop}
                readOnly
              />
            </>
          )}
        </Card>
      )}

      {modes && modes.lodging_mode !== 'none' && (
        <Card title="Noclegi">
          {modes.lodging_mode === 'provided' ? (
            <p className={styles.hint}>Nocleg zapewniony bezpłatnie przez pracodawcę lub klienta.</p>
          ) : (
            <>
              <p className={styles.fieldLabel}>Rachunki za nocleg</p>
              <ExpensesTable rows={byGroup('lodging')} withNights />
              {form && (
                <NightsEditor
                  parts={parts}
                  startIso={form.start}
                  endIso={form.end}
                  invoices={form.lodging}
                  allowFlat
                  flags={Array.from({ length: stayDays }, (_, index) => !!form.lodging_flat_days?.[index])}
                  onChange={noop}
                  readOnly
                />
              )}
              {byGroup('lodging').length > 0 && (
                <p className={styles.hint}>
                  Zwrot ponad limit: <strong>{request.lodging_over_limit_approved ? 'zgoda udzielona' : 'bez zgody - do limitu'}</strong>
                </p>
              )}
            </>
          )}
        </Card>
      )}

      {byGroup('other').length > 0 && (
        <Card title="Inne wydatki">
          <ExpensesTable rows={byGroup('other')} />
        </Card>
      )}

      <Card title="Należności">
        {result ? (
          <>
            <ResultView result={result} estimateTotal={request.estimate?.total} />
          </>
        ) : (
          <Alert variant="warning">Rozliczenie nie zostało jeszcze przeliczone.</Alert>
        )}
      </Card>

      {budgets ??
        (settlement.allocation && (
          <Card title="Budżety" description="Koszty w podziale na budżety.">
            <AllocationSummary allocation={settlement.allocation} />
          </Card>
        ))}
    </>
  )
}
