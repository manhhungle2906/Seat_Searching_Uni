import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Check, X } from 'lucide-react'
import { api, apiError, type BookingRequest, type CampusList } from '../lib/api'
import { Button, CampusChip, Card, EmptyState, PartialWarning, Spinner, StatusPill } from '../components/ui'
import { fmtDate, fmtTime } from '../lib/utils'
import { useState } from 'react'

export function SchedulingPage() {
  const qc = useQueryClient()
  const [error, setError] = useState<string | null>(null)
  const requests = useQuery({
    queryKey: ['booking-requests'],
    queryFn: async () => (await api.get<CampusList<BookingRequest>>('/booking-requests')).data,
  })

  const decide = useMutation({
    mutationFn: async ({ req, action }: { req: BookingRequest; action: 'approve' | 'reject' }) =>
      api.post(`/booking-requests/${req.campus_key}/${req.request_id}/${action}`),
    onSuccess: () => {
      setError(null)
      qc.invalidateQueries({ queryKey: ['booking-requests'] })
      qc.invalidateQueries({ queryKey: ['reservations'] })
    },
    onError: (e) => setError(apiError(e)),
  })

  const pending = (requests.data?.results ?? []).filter((r) => r.status === 'pending')
  const reviewed = (requests.data?.results ?? []).filter((r) => r.status !== 'pending')

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-3xl text-ink">Scheduling</h1>
        <p className="text-sm text-slate-500">Review lecturer lecture-room requests and allocate rooms.</p>
      </header>

      {error && <p role="alert" className="rounded-md border border-clay/20 bg-clay/5 p-3 text-sm text-clay">{error}</p>}
      {requests.data?.partial_failure && <PartialWarning failed={requests.data.failed_campuses} noun="campus databases" />}

      <section>
        <h2 className="mb-3 text-xl">Pending requests <span className="num text-sm font-normal text-slate-500">({pending.length})</span></h2>
        {requests.isLoading ? (
          <Spinner />
        ) : pending.length === 0 ? (
          <EmptyState title="No pending requests" body="New lecturer requests will appear here." />
        ) : (
          <div className="space-y-2">
            {pending.map((r) => (
              <Card key={`${r.campus_key}-${r.request_id}`} className="flex flex-wrap items-center justify-between gap-3 p-4">
                <div className="min-w-0">
                  <p className="flex items-center gap-2 text-sm font-medium">
                    Resource #{r.resource_id}
                    <CampusChip campusKey={r.campus_key} label={r.campus_key} />
                  </p>
                  <p className="num text-xs text-slate-500">{fmtDate(r.requested_date)} · {fmtTime(r.start_time)}–{fmtTime(r.end_time)} · {r.purpose || 'Lecture'} · {r.expected_attendees} attendees</p>
                </div>
                <div className="flex gap-2">
                  <Button size="sm" onClick={() => decide.mutate({ req: r, action: 'approve' })} disabled={decide.isPending}>
                    <Check className="size-3.5" aria-hidden="true" /> Approve
                  </Button>
                  <Button size="sm" variant="secondary" onClick={() => decide.mutate({ req: r, action: 'reject' })} disabled={decide.isPending}>
                    <X className="size-3.5" aria-hidden="true" /> Reject
                  </Button>
                </div>
              </Card>
            ))}
          </div>
        )}
      </section>

      <section>
        <h2 className="mb-3 text-xl">Recently reviewed</h2>
        <Card className="overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-line bg-ice/60 text-left text-xs font-medium text-slate-500">
                <th className="px-4 py-2.5">Campus</th>
                <th className="px-4 py-2.5">Resource</th>
                <th className="px-4 py-2.5">When</th>
                <th className="px-4 py-2.5">Attendees</th>
                <th className="px-4 py-2.5">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {reviewed.slice(0, 12).map((r) => (
                <tr key={`${r.campus_key}-${r.request_id}`}>
                  <td className="px-4 py-2.5"><CampusChip campusKey={r.campus_key} label={r.campus_key} /></td>
                  <td className="num px-4 py-2.5">#{r.resource_id}</td>
                  <td className="num px-4 py-2.5 text-slate-600">{fmtDate(r.requested_date)}</td>
                  <td className="num px-4 py-2.5">{r.expected_attendees}</td>
                  <td className="px-4 py-2.5"><StatusPill status={r.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      </section>
    </div>
  )
}
