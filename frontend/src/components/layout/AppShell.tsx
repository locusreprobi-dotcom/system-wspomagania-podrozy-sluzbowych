import {
  AppShell as MantineAppShell,
  NavLink,
  Text,
  UnstyledButton,
  useComputedColorScheme,
  useMantineColorScheme,
} from '@mantine/core'
import IconLogout from '@tabler/icons-react/icons/IconLogout'
import IconMoon from '@tabler/icons-react/icons/IconMoon'
import IconSun from '@tabler/icons-react/icons/IconSun'
import type { ReactNode } from 'react'
import { useAuth } from '../../auth/useAuth'
import styles from './AppShell.module.css'
import type { NavItem } from './types'

interface AppShellProps {
  navItems: NavItem[]
  activePath: string
  children: ReactNode
}

export function AppShell({ navItems, activePath, children }: AppShellProps) {
  const { user, logout } = useAuth()
  const { setColorScheme } = useMantineColorScheme()
  const dark = useComputedColorScheme('light') === 'dark'

  return (
    <MantineAppShell
      navbar={{ width: 240, breakpoint: 0 }}
      padding="lg"
      classNames={{ navbar: styles.navbar, main: styles.main }}
    >
      <MantineAppShell.Navbar aria-label="Menu główne">
        {user && (
          <MantineAppShell.Section className={styles.user}>
            <Text size="md" fw={500} c="white" truncate>
              {user.full_name}
            </Text>
            <Text size="xs" className={styles.userRole}>
              {user.role_label}
            </Text>
          </MantineAppShell.Section>
        )}

        <MantineAppShell.Section grow component="nav" className={styles.nav}>
          {navItems.map((item) => (
            <NavLink
              key={item.path}
              component="a"
              href={`#${item.path}`}
              label={item.label}
              leftSection={item.icon}
              active={item.path === activePath}
              aria-current={item.path === activePath ? 'page' : undefined}
              classNames={{ root: styles.navLink, label: styles.navLabel }}
            />
          ))}
        </MantineAppShell.Section>

        <MantineAppShell.Section className={styles.footer}>
          <UnstyledButton className={styles.footerButton} onClick={() => setColorScheme(dark ? 'light' : 'dark')}>
            {dark ? <IconSun size={18} stroke={1.6} /> : <IconMoon size={18} stroke={1.6} />}
            <span>{dark ? 'Tryb jasny' : 'Tryb ciemny'}</span>
          </UnstyledButton>
          <UnstyledButton className={styles.footerButton} onClick={() => void logout()}>
            <IconLogout size={18} stroke={1.6} />
            <span>Wyloguj</span>
          </UnstyledButton>
        </MantineAppShell.Section>
      </MantineAppShell.Navbar>

      <MantineAppShell.Main>{children}</MantineAppShell.Main>
    </MantineAppShell>
  )
}
