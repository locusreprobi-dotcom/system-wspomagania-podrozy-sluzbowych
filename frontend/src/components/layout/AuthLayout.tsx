import type { ReactNode } from 'react'
import styles from './AuthLayout.module.css'

export function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className={styles.layout}>
      <svg className={styles.route} viewBox="0 0 1200 800" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
        <path d="M-40 650 C 180 570, 270 430, 480 460 S 830 330, 950 220 S 1150 120, 1260 130" />
        <circle cx="480" cy="460" r="5" />
        <circle cx="950" cy="220" r="5" />
      </svg>
      <main className={styles.card}>{children}</main>
    </div>
  )
}
