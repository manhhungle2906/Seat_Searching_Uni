import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Boxes, CheckCircle2, Database, GitBranch, XCircle } from 'lucide-react'
import { api, type DbCampus } from '../lib/api'
import { useAuth } from '../lib/auth'
import { Button, Card, CampusChip, Select, Spinner, StatusPill } from '../components/ui'
import { useCampuses } from '../lib/campuses'

type PartitionProof = {
  probe_id: string
  written_to: string
  found_in: Record<string, number>
  databases_containing_row: number
  horizontally_partitioned: boolean
}

type ReplicationProof = {
  probe_id: string
  campus: string
  visible_on_primary: boolean
  visible_on_replica: boolean
  replication_delay_ms: number | null
  replicated: boolean
}

type Counts = { campus: string; campus_name: string; reachable: boolean; resources?: number; reservations?: number; maintenance?: number; booking_requests?: number }

export function DatabaseLabPage() {
  const [campus, setCampus] = useState('helsinki')
  const campuses = useCampuses()
  const [partition, setPartition] = useState<PartitionProof | null>(null)
  const [replication, setReplication] = useState<ReplicationProof | null>(null)
  const [busy, setBusy] = useState<'partition' | 'replication' | null>(null)
  const [error, setError] = useState<string | null>(null)
  const { user } = useAuth()
  const canRun = user?.role === 'scheduler' || user?.role === 'admin'

  const databases = useQuery({
    queryKey: ['system-databases'],
    queryFn: async () => (await api.get<DbCampus[]>('/system/databases')).data,
  })
  const counts = useQuery({
    queryKey: ['system-counts'],
    queryFn: async () => (await api.get<Counts[]>('/system/counts')).data,
  })

  async function runPartition() {
    setBusy('partition'); setError(null)
    try {
      setPartition((await api.post<PartitionProof>(`/system/partitioning-proof?campus_key=${campus}`)).data)
      counts.refetch()
    } catch { setError('Could not run the partitioning proof. Is the stack running?') }
    finally { setBusy(null) }
  }

  async function runReplication() {
    setBusy('replication'); setError(null)
    try {
      setReplication((await api.post<ReplicationProof>(`/system/replication-proof?campus_key=${campus}`)).data)
    } catch { setError('Could not run the replication proof. Is the stack running?') }
    finally { setBusy(null) }
  }

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-3xl text-ink">Database lab</h1>
        <p className="text-sm text-slate-500">
          Run the architecture live: every check below executes real SQL against the running PostgreSQL instances.
        </p>
      </header>

      <Card className="flex flex-wrap items-end gap-3 p-4">
        <div className="w-44">
          <label className="mb-1.5 block text-sm font-medium" htmlFor="lab-campus">Target campus</label>
          <Select id="lab-campus" value={campus} onChange={(e) => setCampus(e.target.value)}>
            {(campuses.data ?? []).map((c) => <option key={c.key} value={c.key}>{c.city}</option>)}
          </Select>
        </div>
        <Button onClick={runPartition} disabled={busy !== null || !canRun}>
          <Boxes className="size-4" aria-hidden="true" /> {busy === 'partition' ? 'Writing probe…' : 'Run partitioning proof'}
        </Button>
        <Button variant="secondary" onClick={runReplication} disabled={busy !== null || !canRun}>
          <GitBranch className="size-4" aria-hidden="true" /> {busy === 'replication' ? 'Waiting for replica…' : 'Run replication proof'}
        </Button>
        {!canRun && (
          <p className="w-full text-xs text-slate-500">
            Running the proofs writes a probe row, so it is limited to the scheduling team and admins.
            You can still inspect the instances and data ownership below.
          </p>
        )}
      </Card>

      {error && <p role="alert" className="rounded-md border border-clay/20 bg-clay/5 p-3 text-sm text-clay">{error}</p>}

      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="p-5">
          <h2 className="mb-1 flex items-center gap-2 text-xl"><Boxes className="size-4 text-fjord" aria-hidden="true" /> Horizontal partitioning</h2>
          <p className="mb-4 text-sm text-slate-500">Writes one probe row into a single campus database, then counts it in all three.</p>
          {!partition ? (
            <p className="text-sm text-slate-400">Not run yet.</p>
          ) : (
            <div className="space-y-3">
              <p className={`flex items-center gap-2 rounded-md p-2.5 text-sm font-medium ${partition.horizontally_partitioned ? 'bg-moss/5 text-moss' : 'bg-clay/5 text-clay'}`}>
                {partition.horizontally_partitioned ? <CheckCircle2 className="size-4" aria-hidden="true" /> : <XCircle className="size-4" aria-hidden="true" />}
                Row lives in exactly {partition.databases_containing_row} database{partition.databases_containing_row === 1 ? '' : 's'}
              </p>
              <table className="w-full text-sm">
                <thead><tr className="text-left text-xs text-slate-500"><th className="pb-1">Database</th><th className="pb-1 text-right">Rows found</th></tr></thead>
                <tbody className="divide-y divide-line">
                  {Object.entries(partition.found_in).map(([key, n]) => (
                    <tr key={key}>
                      <td className="py-1.5"><CampusChip campusKey={key} label={key} /></td>
                      <td className={`num py-1.5 text-right font-medium ${n > 0 ? 'text-moss' : 'text-slate-400'}`}>{n}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="font-mono text-[11px] text-slate-400">probe {partition.probe_id}</p>
            </div>
          )}
        </Card>

        <Card className="p-5">
          <h2 className="mb-1 flex items-center gap-2 text-xl"><GitBranch className="size-4 text-fjord" aria-hidden="true" /> Asynchronous replication</h2>
          <p className="mb-4 text-sm text-slate-500">Inserts on the primary, then polls the replica until WAL replay makes it visible.</p>
          {!replication ? (
            <p className="text-sm text-slate-400">Not run yet.</p>
          ) : (
            <div className="space-y-3">
              <p className={`flex items-center gap-2 rounded-md p-2.5 text-sm font-medium ${replication.replicated ? 'bg-moss/5 text-moss' : 'bg-clay/5 text-clay'}`}>
                {replication.replicated ? <CheckCircle2 className="size-4" aria-hidden="true" /> : <XCircle className="size-4" aria-hidden="true" />}
                {replication.replicated ? `Replicated in ${replication.replication_delay_ms ?? '?'} ms` : 'Not replicated yet'}
              </p>
              <dl className="grid grid-cols-2 gap-3 text-sm">
                <div><dt className="text-xs text-slate-400">Visible on primary</dt><dd className="font-medium">{replication.visible_on_primary ? 'Yes' : 'No'}</dd></div>
                <div><dt className="text-xs text-slate-400">Visible on replica</dt><dd className="font-medium">{replication.visible_on_replica ? 'Yes' : 'No'}</dd></div>
              </dl>
              <p className="font-mono text-[11px] text-slate-400">probe {replication.probe_id}</p>
            </div>
          )}
        </Card>
      </div>

      <section>
        <h2 className="mb-3 text-xl">Instances & data ownership</h2>
        {databases.isLoading || counts.isLoading ? (
          <Spinner />
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {(databases.data ?? []).map((d) => {
              const key = d.key
              const c = (counts.data ?? []).find((x) => x.campus === key)
              return (
                <Card key={d.campus_id} className="p-4">
                  <div className="mb-3 flex items-center justify-between">
                    <CampusChip campusKey={key} label={d.city} />
                    <span className="font-mono text-[11px] text-slate-400">{d.database}</span>
                  </div>
                  <div className="mb-3 flex items-center justify-between text-sm">
                    <span className="flex items-center gap-1.5"><Database className="size-3.5 text-fjord" aria-hidden="true" /> Primary</span>
                    <StatusPill status={d.primary.status} />
                  </div>
                  <div className="mb-3 flex items-center justify-between text-sm">
                    <span className="flex items-center gap-1.5"><GitBranch className="size-3.5 text-fjord" aria-hidden="true" /> Replica</span>
                    {d.replica ? <StatusPill status={d.replica.status} /> : <span className="text-xs text-slate-400">standalone</span>}
                  </div>
                  {c?.reachable && (
                    <dl className="grid grid-cols-2 gap-2 border-t border-line pt-3 text-xs">
                      <div><dt className="text-slate-400">Resources</dt><dd className="num font-medium">{c.resources}</dd></div>
                      <div><dt className="text-slate-400">Reservations</dt><dd className="num font-medium">{c.reservations}</dd></div>
                      <div><dt className="text-slate-400">Maintenance</dt><dd className="num font-medium">{c.maintenance}</dd></div>
                      <div><dt className="text-slate-400">Requests</dt><dd className="num font-medium">{c.booking_requests}</dd></div>
                    </dl>
                  )}
                </Card>
              )
            })}
          </div>
        )}
      </section>
    </div>
  )
}
