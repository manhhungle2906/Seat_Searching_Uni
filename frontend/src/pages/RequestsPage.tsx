import { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Send } from 'lucide-react'
import { api, apiError, type BookingRequest, type CampusList, type ResourceSearch } from '../lib/api'
import { Button, CampusChip, Card, Field, Input, PartialWarning, Select, StatusPill, Spinner } from '../components/ui'
import { fmtDate, fmtTime } from '../lib/utils'
import { useCampuses } from '../lib/campuses'

export function RequestsPage() {
  const [campus, setCampus] = useState('helsinki')
  const [resourceId, setResourceId] = useState('')
  const [date, setDate] = useState(new Date(Date.now() + 7 * 86400000).toISOString().slice(0, 10))
  const [start, setStart] = useState('10:00')
  const [end, setEnd] = useState('12:00')
  const [purpose, setPurpose] = useState('')
  const [attendees, setAttendees] = useState('30')
  const [feedback, setFeedback] = useState<{ kind: 'ok' | 'err'; msg: string } | null>(null)
  const campuses = useCampuses()

  const lectureRooms = useQuery({
    queryKey: ['resources', campus, 'lecture'],
    queryFn: async () =>
      (await api.get<ResourceSearch>(`/resources/search?campus=${campus}&resource_type_id=2`)).data.results,
  })
  const mine = useQuery({
    queryKey: ['booking-requests', 'mine'],
    queryFn: async () => (await api.get<CampusList<BookingRequest>>('/booking-requests')).data,
  })

  const submit = useMutation({
    mutationFn: async () =>
      api.post('/booking-requests', {
        resource_ref: `${campus}:${resourceId}`,
        requested_date: date,
        start_time: `${start}:00`,
        end_time: `${end}:00`,
        purpose,
        expected_attendees: Number(attendees) || 0,
      }),
    onSuccess: () => {
      setFeedback({ kind: 'ok', msg: 'Request sent to the scheduling team.' })
      mine.refetch()
    },
    onError: (e) => setFeedback({ kind: 'err', msg: apiError(e) }),
  })

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_1.2fr]">
      <div className="space-y-5">
        <header>
          <h1 className="text-3xl text-ink">Request a lecture room</h1>
          <p className="text-sm text-slate-500">Requests are reviewed by the university scheduling team.</p>
        </header>
        <Card className="p-5">
          <form
            className="space-y-3"
            onSubmit={(e) => {
              e.preventDefault()
              if (!resourceId) {
                setFeedback({ kind: 'err', msg: 'Choose a lecture room first.' })
                return
              }
              submit.mutate()
            }}
          >
            <div className="grid grid-cols-2 gap-3">
              <Field label="Campus">
                <Select value={campus} onChange={(e) => { setCampus(e.target.value); setResourceId('') }}>
                  {(campuses.data ?? []).map((c) => (
                    <option key={c.key} value={c.key}>{c.city}</option>
                  ))}
                </Select>
              </Field>
              <Field label="Lecture room">
                <Select value={resourceId} onChange={(e) => setResourceId(e.target.value)} required>
                  <option value="">Select…</option>
                  {(lectureRooms.data ?? []).map((r) => (
                    <option key={r.resource_id} value={r.resource_id}>{r.resource_name} · {r.capacity} seats</option>
                  ))}
                </Select>
              </Field>
            </div>
            <Field label="Date">
              <Input type="date" value={date} onChange={(e) => setDate(e.target.value)} required />
            </Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Start"><Input type="time" value={start} onChange={(e) => setStart(e.target.value)} required /></Field>
              <Field label="End"><Input type="time" value={end} onChange={(e) => setEnd(e.target.value)} required /></Field>
            </div>
            <Field label="Purpose">
              <Input value={purpose} onChange={(e) => setPurpose(e.target.value)} placeholder="Course code, seminar…" />
            </Field>
            <Field label="Expected attendees" hint="Must fit the room's capacity.">
              <Input type="number" min={0} value={attendees} onChange={(e) => setAttendees(e.target.value)} />
            </Field>
            {feedback && (
              <p role="status" className={feedback.kind === 'ok' ? 'rounded-md border border-moss/20 bg-moss/5 p-2.5 text-sm text-moss' : 'rounded-md border border-clay/20 bg-clay/5 p-2.5 text-sm text-clay'}>
                {feedback.msg}
              </p>
            )}
            <Button type="submit" className="w-full" disabled={submit.isPending}>
              <Send className="size-4" aria-hidden="true" /> {submit.isPending ? 'Sending…' : 'Send request'}
            </Button>
          </form>
        </Card>
      </div>

      <div className="space-y-3">
        <h2 className="text-xl">My requests</h2>
        {mine.data?.partial_failure && <PartialWarning failed={mine.data.failed_campuses} noun="campus databases" />}
        {mine.isLoading ? (
          <Spinner />
        ) : (mine.data?.results ?? []).length === 0 ? (
          <p className="text-sm text-slate-500">You have not submitted any requests yet.</p>
        ) : (
          <ul className="space-y-2">
            {(mine.data?.results ?? []).map((r) => (
              <li key={`${r.campus_key}-${r.request_id}`}>
                <Card className="flex items-center justify-between gap-3 p-3.5">
                  <div className="min-w-0">
                    <p className="flex items-center gap-2 text-sm font-medium">
                      Resource #{r.resource_id} <CampusChip campusKey={r.campus_key} label={r.campus_key} />
                    </p>
                    <p className="num text-xs text-slate-500">
                      {fmtDate(r.requested_date)} · {fmtTime(r.start_time)}–{fmtTime(r.end_time)} · {r.purpose || 'Lecture'}
                    </p>
                  </div>
                  <StatusPill status={r.status} />
                </Card>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}
