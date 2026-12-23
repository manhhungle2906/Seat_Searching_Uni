import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { ArrowRight, CalendarCheck, Database, Search, ShieldCheck } from 'lucide-react'
import { api, type CampusList, type Reservation, type ResourceSearch, type ReplicationEntry } from '../lib/api'
import { useAuth } from '../lib/auth'
import { CampusChip, Card, EmptyState, Spinner, StatusPill } from '../components/ui'
import { fmtDate, fmtTime } from '../lib/utils'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { useCampuses } from '../lib/campuses'

export function DashboardPage() {
  const { user } = useAuth()
  const campuses = useCampuses()
  const reservations = useQuery({
    queryKey: ['reservations', 'mine'],
    queryFn: async () => (await api.get<CampusList<Reservation>>('/reservations')).data,
  })
  const resources = useQuery({
    queryKey: ['resources', 'all'],
    queryFn: async () => (await api.get<ResourceSearch>('/resources/search?campus=all')).data.results,
  })
  const replication = useQuery({
    queryKey: ['replication'],
    queryFn: async () => (await api.get<ReplicationEntry[]>('/system/replication-status')).data,
    refetchInterval: 15_000,
  })

  const upcoming = (reservations.data?.results ?? [])
    .filter((r) => r.status === 'confirmed')
    .sort((a, b) => (a.reservation_date + a.start_time).localeCompare(b.reservation_date + b.start_time))
    .slice(0, 4)

  const byCampus = (resources.data ?? []).reduce<Record<string, number>>((acc, r) => {
    acc[r.campus_key] = (acc[r.campus_key] ?? 0) + 1
    return acc
  }, {})

  const hello = new Date().getHours() < 12 ? 'Good morning' : new Date().getHours() < 18 ? 'Good afternoon' : 'Good evening'

  return (
    <div className="space-y-8">
      <header>
        <p className="text-sm text-slate-500">{hello},</p>
        <h1 className="text-3xl text-ink">{user?.full_name}</h1>
      </header>

      <div className="grid gap-3 sm:grid-cols-3">
        <Link to="/search" className="group flex items-center justify-between rounded-lg border border-line bg-white p-4 hover:border-fjord/40">
          <div className="flex items-center gap-3">
            <span className="grid size-9 place-items-center rounded-md bg-ice text-fjord"><Search className="size-4" aria-hidden="true" /></span>
            <div>
              <p className="font-medium">Find a space</p>
              <p className="text-xs text-slate-500">Book a room across campuses</p>
            </div>
          </div>
          <ArrowRight className="size-4 text-slate-400 transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
        </Link>
        <Link to="/reservations" className="group flex items-center justify-between rounded-lg border border-line bg-white p-4 hover:border-fjord/40">
          <div className="flex items-center gap-3">
            <span className="grid size-9 place-items-center rounded-md bg-ice text-fjord"><CalendarCheck className="size-4" aria-hidden="true" /></span>
            <div>
              <p className="font-medium">My reservations</p>
              <p className="text-xs text-slate-500">{reservations.data?.results.length ?? 0} total</p>
            </div>
          </div>
          <ArrowRight className="size-4 text-slate-400 transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
        </Link>
        <Link to="/monitoring" className="group flex items-center justify-between rounded-lg border border-line bg-white p-4 hover:border-fjord/40">
          <div className="flex items-center gap-3">
            <span className="grid size-9 place-items-center rounded-md bg-ice text-fjord"><Database className="size-4" aria-hidden="true" /></span>
            <div>
              <p className="font-medium">Database health</p>
              <p className="text-xs text-slate-500">{campuses.data?.length ?? 10} campuses, live</p>
            </div>
          </div>
          <ArrowRight className="size-4 text-slate-400 transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
        </Link>
      </div>

      <div className="grid gap-6 lg:grid-cols-[1.4fr_1fr]">
        <Card className="p-5">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-xl">Upcoming reservations</h2>
            <Link to="/reservations" className="text-sm font-medium text-fjord hover:underline">View all</Link>
          </div>
          {reservations.isLoading ? (
            <Spinner />
          ) : upcoming.length === 0 ? (
            <EmptyState title="Nothing booked yet" body="Your next confirmed reservation will appear here." />
          ) : (
            <ul className="divide-y divide-line">
              {upcoming.map((r) => (
                <li key={`${r.campus_key}-${r.reservation_id}`} className="flex items-center justify-between gap-3 py-3">
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium">Resource #{r.resource_id} · {r.purpose || 'Reservation'}</p>
                    <p className="num text-xs text-slate-500">
                      {fmtDate(r.reservation_date)} · {fmtTime(r.start_time)}–{fmtTime(r.end_time)}
                    </p>
                  </div>
                  <CampusChip campusKey={r.campus_key} label={r.campus_key} />
                </li>
              ))}
            </ul>
          )}
        </Card>

        <div className="space-y-6">
          <Card className="p-5">
            <h2 className="mb-3 text-xl">Resources by campus</h2>
            <div className="h-44">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={campuses.data?.map((c) => ({ campus: c.city, count: byCampus[c.key] ?? 0 })) ?? []}>
                  <CartesianGrid vertical={false} stroke="#dde5ea" />
                  <XAxis dataKey="campus" tickLine={false} axisLine={false} fontSize={12} />
                  <YAxis allowDecimals={false} tickLine={false} axisLine={false} fontSize={12} width={24} />
                  <Tooltip cursor={{ fill: '#eaf1f5' }} />
                  <Bar dataKey="count" name="Resources" fill="#1b4d6b" radius={[4, 4, 0, 0]} maxBarSize={44} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>
          <Card className="p-5">
            <h2 className="mb-3 flex items-center gap-1.5 text-xl"><ShieldCheck className="size-4 text-fjord" aria-hidden="true" /> Replication</h2>
            {replication.isLoading ? (
              <Spinner />
            ) : (
              <ul className="space-y-2 text-sm">
                {(replication.data ?? []).map((r) => (
                  <li key={r.campus} className="flex items-center justify-between">
                    <span className="text-slate-600">{r.campus.replace(' Campus', '')}</span>
                    <StatusPill status={r.state === 'streaming' ? 'up' : 'down'} />
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      </div>
    </div>
  )
}
