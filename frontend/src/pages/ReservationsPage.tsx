import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { X } from 'lucide-react'
import { api, apiError, type CampusList, type Reservation } from '../lib/api'
import { Button, CampusChip, Card, EmptyState, Input, PartialWarning, Spinner, StatusPill } from '../components/ui'
import { fmtDate, fmtTime } from '../lib/utils'

export function ReservationsPage() {
  const [filter, setFilter] = useState('')
  const qc = useQueryClient()
  const { data, isLoading } = useQuery({
    queryKey: ['reservations', 'mine'],
    queryFn: async () => (await api.get<CampusList<Reservation>>('/reservations')).data,
  })

  const cancel = useMutation({
    mutationFn: async (r: Reservation) => api.post(`/reservations/${r.campus_key}/${r.reservation_id}/cancel`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['reservations'] }),
  })
  const [error, setError] = useState<string | null>(null)

  const rows = (data?.results ?? [])
    .filter((r) => !filter || r.purpose.toLowerCase().includes(filter.toLowerCase()) || r.campus_key.includes(filter.toLowerCase()))
    .sort((a, b) => (b.reservation_date + b.start_time).localeCompare(a.reservation_date + a.start_time))

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-3xl text-ink">My reservations</h1>
          <p className="text-sm text-slate-500">Merged from all ten campus databases.</p>
        </div>
        <div className="w-64">
          <Input placeholder="Filter by purpose or campus…" value={filter} onChange={(e) => setFilter(e.target.value)} aria-label="Filter reservations" />
        </div>
      </header>

      {error && <p role="alert" className="rounded-md border border-clay/20 bg-clay/5 p-3 text-sm text-clay">{error}</p>}
      {data?.partial_failure && <PartialWarning failed={data.failed_campuses} noun="campus databases" />}

      {isLoading ? (
        <Spinner />
      ) : rows.length === 0 ? (
        <EmptyState title="No reservations yet" body="Book a study room or lecture hall to see it here." />
      ) : (
        <Card className="overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-line bg-ice/60 text-left text-xs font-medium text-slate-500">
                <th className="px-4 py-2.5">Campus</th>
                <th className="px-4 py-2.5">Resource</th>
                <th className="px-4 py-2.5">When</th>
                <th className="px-4 py-2.5">Purpose</th>
                <th className="px-4 py-2.5">Status</th>
                <th className="px-4 py-2.5 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {rows.map((r) => (
                <tr key={`${r.campus_key}-${r.reservation_id}`} className="hover:bg-ice/30">
                  <td className="px-4 py-3"><CampusChip campusKey={r.campus_key} label={r.campus_key} /></td>
                  <td className="num px-4 py-3">#{r.resource_id}</td>
                  <td className="num px-4 py-3 text-slate-600">{fmtDate(r.reservation_date)} · {fmtTime(r.start_time)}–{fmtTime(r.end_time)}</td>
                  <td className="max-w-48 truncate px-4 py-3 text-slate-600">{r.purpose || '—'}</td>
                  <td className="px-4 py-3"><StatusPill status={r.status} /></td>
                  <td className="px-4 py-3 text-right">
                    {r.status === 'confirmed' && (
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => {
                          setError(null)
                          cancel.mutate(r, { onError: (e) => setError(apiError(e)) })
                        }}
                      >
                        <X className="size-3.5" aria-hidden="true" /> Cancel
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  )
}
