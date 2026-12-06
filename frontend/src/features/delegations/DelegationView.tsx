import { useState, type ReactNode } from 'react'
import { PageHeader } from '../../components/layout'
import { Button, Card } from '../../components/ui'
import { CancelledInfo } from './CancelDelegation'
import { ReviewInfo } from './Review'
import { StageBadge } from './StageBadge'
import { EstimateView, RequestDetails, SettlementDetails } from './Summaries'
import type { TravelRequest } from './types'
import styles from './delegations.module.css'

interface DelegationViewProps {
  request: TravelRequest
  showOwner?: boolean
  actions?: ReactNode
  children?: ReactNode
  budgets?: ReactNode
}

export function DelegationView({ request, showOwner = false, actions, children, budgets }: DelegationViewProps) {
  const settlement = request.settlement
  const hasSettlement = !!settlement && settlement.status !== 'draft'
  const [planOpen, setPlanOpen] = useState(false)
  return (
    <>
      <PageHeader
        title={
          <span className={styles.titleRow}>
            {request.number ? `Delegacja ${request.number}` : '-'} <StageBadge stage={request.stage} />
          </span>
        }
        actions={actions}
      />
      <div className={styles.stack}>
        <CancelledInfo request={request} />
        <ReviewInfo
          subject="Wniosek"
          status={request.status}
          reviewedBy={request.reviewed_by}
          reviewedAt={request.reviewed_at}
          comment={request.review_comment}
        />
        {settlement && (
          <ReviewInfo
            subject="Rozliczenie"
            status={settlement.status}
            reviewedBy={settlement.reviewed_by}
            reviewedAt={settlement.reviewed_at}
            comment={settlement.review_comment}
          />
        )}
        {settlement && settlement.status !== 'draft' && (
          <SettlementDetails request={request} settlement={settlement} budgets={budgets} />
        )}
        {settlement?.status === 'approved' ? null : hasSettlement ? (
          <Card
            title={
              <span className={styles.titleRow}>
                Plan z wniosku
                <Button variant="ghost" size="sm" onClick={() => setPlanOpen((open) => !open)}>
                  {planOpen ? 'Zwiń' : 'Pokaż'}
                </Button>
              </span>
            }
          >
            {planOpen && (
              <>
                <RequestDetails request={request} showOwner={showOwner} title="" bare />
                {request.estimate && (
                  <>
                    <h4 className={styles.subheading}>Szacowany koszt podróży</h4>
                    <EstimateView
                      estimate={request.estimate}
                    />
                  </>
                )}
              </>
            )}
          </Card>
        ) : (
          <RequestDetails request={request} showOwner={showOwner} />
        )}
        {(!settlement || settlement.status === 'draft') && request.estimate && (
          <Card title="Szacowany koszt podróży">
            <EstimateView
              estimate={request.estimate}
            />
          </Card>
        )}
        {children}
      </div>
    </>
  )
}
