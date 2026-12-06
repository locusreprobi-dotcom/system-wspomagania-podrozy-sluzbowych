import { Suspense } from 'react'
import { ROUTES } from './app/navigation'
import { AuthProvider } from './auth/AuthProvider'
import { useAuth } from './auth/useAuth'
import { AppShell, FullPageLoader } from './components/layout'
import { useHashRoute } from './lib/useHashRoute'
import { LoginPage } from './pages/LoginPage'

function AppContent() {
  const { status, user } = useAuth()
  const path = useHashRoute()

  if (status === 'loading') return <FullPageLoader />
  if (!user) return <LoginPage />

  const routes = ROUTES[user.role]
  const current =
    routes.find((route) => path === route.path || path.startsWith(`${route.path}/`)) ?? routes[0]
  const subPath = path.startsWith(`${current.path}/`) ? path.slice(current.path.length + 1) : ''
  const Page = current.page

  return (
    <AppShell navItems={routes} activePath={current.path}>
      <Suspense fallback={<FullPageLoader />}>
        <Page key={`${current.path}/${subPath}`} subPath={subPath} />
      </Suspense>
    </AppShell>
  )
}

function App() {
  return (
    <AuthProvider>
      <AppContent />
    </AuthProvider>
  )
}

export default App
