import { useQuery } from '@tanstack/react-query'
import { Activity, Database, GitBranch, Server } from 'lucide-react'
import { api, type DbCampus, type ReplicationEntry } from '../lib/api'
import { CampusChip, Card, Spinner, StatusPill } from '../components/ui'

export function MonitoringPage() {
  const databases = useQuery({
    queryKey: ['system-databases'],
    queryFn: async () => (await api.get<DbCampus[]>('/system/databases')).data,
    refetchInterval: 10_000,
  })
  const replication = useQuery({
    queryKey: ['replication'],
    queryFn: async () => (await api.get<ReplicationEntry[]>('/system/replication-status')).data,
    refetchInterval: 10_000,
  })

  const instances =
    (databases.data ?? []).reduce((n, d) => n + 1 + (d.replica ? 1 : 0), 0) || 0

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-3xl text-ink">Database health</h1>
        <p className="text-sm text-slate-500">Live status of every PostgreSQL instance and its replication stream.</p>
      </header>

      <div className="grid gap-3 sm:grid-cols-3">
        <Card className="flex items-center gap-3 p-4">
          <span className="grid size-9 place-items-center rounded-md bg-ice text-fjord"><Server className="size-4" aria-hidden="true" /></span>
          <div><p className="text-xs text-slate-500">Campus instances</p><p className="num font-display text-2xl">{instances}</p></div>
        </Card>
        <Card className="flex items-center gap-3 p-4">
          <span className="grid size-9 place-items-center rounded-md bg-ice text-fjord"><GitBranch className="size-4" aria-hidden="true" /></span>
          <div><p className="text-xs text-slate-500">Streaming pairs</p><p className="num font-display text-2xl">{(replication.data ?? []).filter((r) => r.state === 'streaming').length}/{(replication.data ?? []).filter((r) => r.replicated).length}</p></div>
        </Card>
        <Card className="flex items-center gap-3 p-4">
          <span className="grid size-9 place-items-center rounded-md bg-ice text-fjord"><Activity className="size-4" aria-hidden="true" /></span>
          <div><p className="text-xs text-slate-500">Max replication lag</p><p className="num font-display text-2xl">{Math.max(0, ...(replication.data ?? []).map((r) => r.replay_lag_seconds ?? 0)).toFixed(2)}s</p></div>
        </Card>
      </div>

      {databases.isLoading ? (
        <Spinner />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {(databases.data ?? []).map((d) => {
            const rep = (replication.data ?? []).find((r) => r.campus === d.campus)
            return (
              <Card key={d.campus_id} className="p-4">
                <div className="mb-3 flex items-center justify-between">
                  <CampusChip campusKey={d.key} label={d.city} />
                  <span className="font-mono text-[11px] text-slate-400">{d.database}</span>
                </div>
                <div className="space-y-3">
                  <div className="rounded-md border border-line p-3">
                    <p className="flex items-center justify-between text-sm font-medium">
                      <span className="flex items-center gap-1.5"><Database className="size-3.5 text-fjord" aria-hidden="true" /> Primary</span>
                      <StatusPill status={d.primary.status} />
                    </p>
                    <p className="mt-1 text-xs text-slate-500">Accepts writes</p>
                  </div>
                  <div className="rounded-md border border-line p-3">
                    <p className="flex items-center justify-between text-sm font-medium">
                      <span className="flex items-center gap-1.5"><GitBranch className="size-3.5 text-fjord" aria-hidden="true" /> Replica</span>
                      {d.replica ? <StatusPill status={d.replica.status} /> : <span className="text-xs text-slate-400">standalone</span>}
                    </p>
                    <p className="mt-1 text-xs text-slate-500">{d.replica ? `Read-only · ${d.replica.in_recovery ? 'in recovery' : 'not in recovery'}` : 'No replica - reads use the primary'}</p>
                  </div>
                  <dl className="grid grid-cols-2 gap-2 text-xs">
                    <div><dt className="text-slate-400">WAL state</dt><dd className="font-medium">{rep?.state ?? '—'}</dd></div>
                    <div><dt className="text-slate-400">Sync mode</dt><dd className="font-medium">{rep?.sync_state ?? '—'}</dd></div>
                    <div><dt className="text-slate-400">Replay lag</dt><dd className="num font-medium">{rep?.replay_lag_seconds != null ? `${rep.replay_lag_seconds.toFixed(3)} s` : '—'}</dd></div>
                    <div><dt className="text-slate-400">Last check</dt><dd className="font-medium">just now</dd></div>
                  </dl>
                </div>
              </Card>
            )
          })}
        </div>
      )}

      <Card className="p-5">
        <h2 className="mb-1 text-xl">How routing works</h2>
        <p className="text-sm text-slate-600">
          Writes and availability checks go to the campus <strong>primary</strong> that owns the resource.
          Read-only listings (search, history) use each campus <strong>replica</strong>. If one campus is
          offline, the others keep working and its results are simply missing.
        </p>
      </Card>
    </div>
  )
}
