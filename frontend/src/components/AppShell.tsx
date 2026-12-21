import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import {
  Building2,
  CalendarCheck,
  CalendarClock,
  Database,
  FlaskConical,
  LayoutDashboard,
  LogOut,
  Search,
  Send,
  ShieldCheck,
} from 'lucide-react'
import { useAuth } from '../lib/auth'
import { cn } from '../lib/utils'

const nav = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, roles: ['student', 'lecturer', 'scheduler', 'admin'] },
  { to: '/search', label: 'Find a space', icon: Search, roles: ['student', 'lecturer', 'scheduler', 'admin'] },
  { to: '/reservations', label: 'My reservations', icon: CalendarCheck, roles: ['student', 'lecturer', 'scheduler', 'admin'] },
  { to: '/requests', label: 'Lecture requests', icon: Send, roles: ['lecturer', 'scheduler', 'admin'] },
  { to: '/scheduling', label: 'Scheduling', icon: CalendarClock, roles: ['scheduler', 'admin'] },
  { to: '/admin', label: 'Resources', icon: Building2, roles: ['admin'] },
  { to: '/monitoring', label: 'Database health', icon: Database, roles: ['student', 'lecturer', 'scheduler', 'admin'] },
  { to: '/lab', label: 'Database lab', icon: FlaskConical, roles: ['student', 'lecturer', 'scheduler', 'admin'] },
]

export function AppShell() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const links = nav.filter((n) => user && n.roles.includes(user.role))

  return (
    <div className="min-h-screen bg-paper">
      <header className="border-b border-line bg-white">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4">
          <NavLink to="/" className="flex items-center gap-2.5" aria-label="CampusReserve home">
            <span className="grid size-8 place-items-center rounded-md bg-fjord text-white">
              <Building2 className="size-4" aria-hidden="true" />
            </span>
            <span className="font-display text-lg tracking-tight text-ink">CampusReserve</span>
          </NavLink>
          <div className="flex items-center gap-3">
            <div className="hidden text-right sm:block">
              <p className="text-sm font-medium leading-tight">{user?.full_name}</p>
              <p className="flex items-center justify-end gap-1 text-xs capitalize text-slate-500">
                <ShieldCheck className="size-3" aria-hidden="true" /> {user?.role}
              </p>
            </div>
            <button
              onClick={() => {
                logout()
                navigate('/login')
              }}
              className="grid size-9 place-items-center rounded-md border border-line text-slate-500 hover:bg-ice hover:text-ink"
              aria-label="Sign out"
            >
              <LogOut className="size-4" aria-hidden="true" />
            </button>
          </div>
        </div>
        <nav className="mx-auto flex max-w-6xl gap-1 overflow-x-auto px-2" aria-label="Main">
          {links.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                cn(
                  'flex items-center gap-2 border-b-2 px-3 py-2.5 text-sm font-medium whitespace-nowrap',
                  isActive
                    ? 'border-fjord text-fjord'
                    : 'border-transparent text-slate-500 hover:text-ink',
                )
              }
            >
              <Icon className="size-4" aria-hidden="true" /> {label}
            </NavLink>
          ))}
        </nav>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-8">
        <Outlet />
      </main>
    </div>
  )
}
