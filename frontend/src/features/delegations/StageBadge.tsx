import { Badge } from '../../components/ui'
import type { Stage } from './types'

type BadgeVariant = 'neutral' | 'primary' | 'success' | 'warning' | 'danger'

const STAGE_LABELS: Record<Stage, { label: string; variant: BadgeVariant }> = {
  request_draft: { label: 'Wniosek roboczy', variant: 'neutral' },
  request_submitted: { label: 'Wniosek czeka na akceptację', variant: 'warning' },
  request_rejected: { label: 'Wniosek odrzucony', variant: 'danger' },
  to_settle: { label: 'Do rozliczenia', variant: 'primary' },
  settlement_draft: { label: 'Rozliczenie robocze', variant: 'primary' },
  settlement_submitted: { label: 'Rozliczenie czeka na akceptację', variant: 'warning' },
  settlement_rejected: { label: 'Rozliczenie do poprawy', variant: 'danger' },
  closed: { label: 'Rozliczona', variant: 'success' },
  cancelled: { label: 'Anulowana', variant: 'neutral' },
}

export function StageBadge({ stage }: { stage: Stage }) {
  const { label, variant } = STAGE_LABELS[stage]
  return <Badge variant={variant}>{label}</Badge>
}
