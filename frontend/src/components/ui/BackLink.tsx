import type { ReactNode } from 'react'
import IconArrowLeft from '@tabler/icons-react/icons/IconArrowLeft'
import styles from './BackLink.module.css'

export function BackLink({ to, children }: { to: string; children: ReactNode }) {
  return (
    <a href={`#${to}`} className={styles.back}>
      <IconArrowLeft stroke={1.8} size={16} />
      {children}
    </a>
  )
}
