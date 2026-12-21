import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider, useAuth } from './lib/auth'
import { AppShell } from './components/AppShell'
import { LoginPage } from './pages/LoginPage'
import { DashboardPage } from './pages/DashboardPage'
import { SearchPage } from './pages/SearchPage'
import { ReservationsPage } from './pages/ReservationsPage'
import { SchedulingPage } from './pages/SchedulingPage'
import { AdminPage } from './pages/AdminPage'
import { MonitoringPage } from './pages/MonitoringPage'
import { DatabaseLabPage } from './pages/DatabaseLabPage'
import { RequestsPage } from './pages/RequestsPage'
import { NotFoundPage } from './pages/NotFoundPage'
import { ErrorBoundary } from './components/ErrorBoundary'
import type { ReactNode } from 'react'

const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 10_000, retry: 1 } },
})

function Protected({ children }: { children: ReactNode }) {
  const { user } = useAuth()
  return user ? <>{children}</> : <Navigate to="/login" replace />
}

function RoleRoute({ roles, children }: { roles: string[]; children: ReactNode }) {
  const { user } = useAuth()
  return user && roles.includes(user.role) ? <>{children}</> : <Navigate to="/" replace />
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <ErrorBoundary>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route
              element={
                <Protected>
                  <AppShell />
                </Protected>
              }
            >
              <Route index element={<DashboardPage />} />
              <Route path="search" element={<SearchPage />} />
              <Route path="reservations" element={<ReservationsPage />} />
              <Route path="requests" element={<RoleRoute roles={['lecturer', 'scheduler', 'admin']}><RequestsPage /></RoleRoute>} />
              <Route path="scheduling" element={<RoleRoute roles={['scheduler', 'admin']}><SchedulingPage /></RoleRoute>} />
              <Route path="admin" element={<RoleRoute roles={['admin']}><AdminPage /></RoleRoute>} />
              <Route path="monitoring" element={<MonitoringPage />} />
              <Route path="lab" element={<DatabaseLabPage />} />
              <Route path="*" element={<NotFoundPage />} />
            </Route>
          </Routes>
        </BrowserRouter>
        </ErrorBoundary>
      </AuthProvider>
    </QueryClientProvider>
  )
}
