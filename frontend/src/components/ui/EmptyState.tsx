import IconInbox from '@tabler/icons-react/icons/IconInbox'
import type { ReactNode } from 'react'
import styles from './EmptyState.module.css'

export function EmptyState({ children }: { children: ReactNode }) {
  return (
    <div className={styles.empty} role="status">
      <IconInbox size={18} stroke={1.6} className={styles.icon} aria-hidden="true" />
      <span>{children}</span>
    </div>
  )
}
